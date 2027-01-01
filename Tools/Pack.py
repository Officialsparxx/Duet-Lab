"""Compile the curated factory tree into read-only Windows resources.

Only relative, explicitly referenced assets are accepted. A clean checkout must
build without Documents, a DAW, Waves, or a particular drive letter.
"""
from pathlib import Path, PurePosixPath
import json, hashlib, os, re, wave

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'Instrument/generated'
SOURCE=ROOT/'Factory'
AUDIO=SOURCE/'Audio'
FIELDS={'oneShotFile':'.wav','grainFile':'.wav','grainFileB':'.wav','sampleMap':'.duetmap','sampleMapB':'.duetmap'}
CHUNK=120*1024**2

def read(f:Path):
    return json.loads(f.read_text(encoding='utf-8-sig'))
def sha(f:Path):
    with f.open('rb')as fh:return hashlib.file_digest(fh,'sha256').hexdigest()
def update(name:str,body:str):
    f=OUT/name
    blob=body.encode('utf-8')
    if not f.is_file() or f.read_bytes()!=blob:
        tmp=f.with_suffix('.writing')
        tmp.write_bytes(blob)
        os.replace(tmp,f)
def require(ok,detail):
    if not ok:raise ValueError(detail)
def asset(rel:str,suffix:str):
    path=PurePosixPath(rel)
    require(re.fullmatch(r"[A-Za-z0-9 ._()/+-]+",rel) and rel==path.as_posix() and
            not path.is_absolute() and path.suffix==suffix and not ('..' in path.parts),rel)
    full=AUDIO/path
    require(full.resolve(strict=True).is_relative_to(AUDIO.resolve()) and full.is_file() and not full.is_symlink(),rel)
    return full
def include(rel,suffix,refs):
    if rel in refs:
        require(Path(rel).suffix==suffix,rel)
        return
    f=asset(rel,suffix)
    refs[rel]=f
    if suffix=='.duetmap':
        data=read(f)
        require(data['duetmap']==1 and 1<=len(data['zones'])<=512,f)
        for z in data['zones']:
            require('/' not in z['file'][:1],z)
            name=(PurePosixPath(rel).parent/z['file']).as_posix()
            include(name,'.wav',refs)
    else:
        with wave.open(str(f),'rb') as stream:
            require(stream.getnchannels() in (1,2) and stream.getnframes()>3 and stream.getsampwidth() in (2,3,4),f)
def catalog():
    seen=set()
    rows=[]; refs={}
    for f in sorted((SOURCE/'Programs').rglob('*.json')):
        data=read(f)
        title=data['name']
        require(title.casefold() not in seen and 0<len(title)<=90 and len(data.get('description',''))<=300,title)
        seen.add(title.casefold())
        require(data.get('duet')==1 and data['kind']=='synth' and data['values'] and 'waves' not in data,f)
        for field,ext in FIELDS.items():
            if field in data:
                loc=data[field]
                require(loc.startswith('factory:'),f'Unportable path in {f}: {loc}')
                include(loc[8:],ext,refs)
        # Install the display family independently from the stable program name.
        parts=f.relative_to(SOURCE/'Programs').parts
        menu,section=(parts[0],parts[1]) if len(parts)==3 else ('Collections',parts[0])
        text=json.dumps(data,ensure_ascii=True,separators=(',',':'),allow_nan=False)
        require(')bank"' not in text and len(text)<60000 and ':\\\\' not in text,f)
        code=' '.join('R"bank('+text[i:i+8000]+')bank"' for i in range(0,len(text),8000))
        rows.append('    {'+json.dumps(menu)+','+json.dumps(section)+','+code+'},')
    actual={f.relative_to(AUDIO).as_posix() for f in AUDIO.rglob('*') if f.is_file()}
    require(bool(rows) and set(refs)==actual,('Unexpected library files',actual-set(refs)))
    return rows,refs
def compile_chunks(refs):
    chunks=[]; indices=[]; checks={}
    size=0; files=[]
    for name,f in sorted(refs.items()):
        length=f.stat().st_size
        require(0<length<CHUNK,name)
        if size+length>CHUNK:
            chunks.append(files);files=[];size=0
        indices.append(f'    {{"factory:{name}", {245+len(chunks)}, {size}, {length}}},')
        size+=length
        files.append(f)
        checks[name]=sha(f)
    if files:chunks.append(files)
    entries=[]
    for i,files in enumerate(chunks,245):
        filename='Library'+str(i)+'.bin'
        out=OUT/filename
        tmp=out.with_suffix('.writing')
        with tmp.open('wb')as stream:
            for f in files:
                with f.open('rb')as source:
                    while data:=source.read(1024*1024):
                        stream.write(data)
        if out.exists() and sha(out)==sha(tmp):tmp.unlink()
        else:os.replace(tmp,out)
        # Included by Carbon.rc. CMake adds this directory to the resource search path.
        entries.append(f'{i} RCDATA "{filename}"')
    index=('#pragma once\nnamespace stock {\n'
           'struct Record { const char* key; unsigned id, offset, bytes; };\n'
           'inline constexpr Record records[] = {\n'+'\n'.join(indices)+'\n};\n}\n')
    update('AudioIndex.h',index)
    update('Library.rcinc','\n'.join(entries)+'\n')
    update('AudioChecks.json',json.dumps(checks,indent=2)+'\n')
    return len(chunks)
def browser_metadata():
    """Keep the audition range and search terms outside saved host states."""
    data=read(SOURCE/'Wildcards.json')
    rows={}
    paths=set()
    held={'Voices','Strings','Pads','Dark beds','Textures','Flutter','Transitions','Pulses','Stretched','Stacks'}
    for item in data:
        title='Wildcards / '+item['title']
        family=item['family']
        path=SOURCE/'Programs'/'Wildcards'/family/(item['title']+'.json')
        require(title not in rows and path.is_file() and read(path)['name']==title,title)
        paths.add(path)
        length=3190 if family in held else 2370 if family in ('Bass','Subs') else 1820
        pitch=item['pitch']
        require(isinstance(pitch,int) and 24<=pitch<=96 and type(item['feature'])==bool,title)
        tags=' '.join(item['tags']+item['sources']+item['engines']).lower()
        require(tags.isascii() and len(tags)<400,title)
        rows[title]='    {'+', '.join([json.dumps(title),json.dumps(tags),str(pitch),str(length),json.dumps(item['feature'])])+'},'
    require(paths==set((SOURCE/'Programs'/'Wildcards').rglob('*.json')),'Incomplete browser metadata')
    update('Explore.h',"""#pragma once
#include <algorithm>
#include <iterator>
#include <string_view>
namespace stock {
struct Audition { const char* name; const char* tags; int pitch, length; bool picked; };
inline constexpr Audition auditions[] = {
"""+'\n'.join(rows[name] for name in sorted(rows))+"""
};
inline const Audition* auditionFor(std::string_view name) noexcept {
    const auto* it=std::lower_bound(std::begin(auditions),std::end(auditions),name,
        [](const Audition& item, std::string_view s){return item.name<s;});
    return it!=std::end(auditions) && it->name==name ? it : nullptr;
}
}
""")

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    browser_metadata()
    rows,refs=catalog()
    chunks=compile_chunks(refs)
    update('Catalog.h','#pragma once\nnamespace stock {\n'
           'struct Program { const char* menu; const char* section; const char* json; };\n'
           'inline constexpr Program programs[] = {\n'+'\n'.join(rows)+'\n};\n}\n')
    print(f'Duet factory: {len(rows)} extra patches, {len(refs)} source assets, {chunks} embedded audio resources.')
if __name__=='__main__':build()
