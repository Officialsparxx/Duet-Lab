"""Publish the offline listening desk using only rendered preview data."""
from render import *
from deposit import DESK, no_link
from rehearsal import print_name
from ckeys import root_name
from proof import collection, response
from finish import ALL,LIGHTS
import re
from collections import Counter

# Interleave performance types. Give every collection its own first impression.
LEADS=['Low Tide','Slushy','Side Eye','Swing Arm','Abandoned Pool','Stick Shift','Red Thread',
       'Foam Party','Wrist Action','Ghost Print','Hush Money','Back Heel','Cross Traffic',
       'Still Life','Four Aces','Raindance','Wet Cement','Choir Loft','Rip Current','Moth Bite',
       'Stay Low','Pressure Point','Polar Glass','Lip Read','Molasses','Wide Awake','Dusk License',
       'Zip Tie','Bell Smoke','Storm Door','Side Chapel','Whetstone','No Signal','Splash Damage',
       'Slack Line','White Wall']

def materials(p):
    grains={name:ALL[j].name for j,name,_ in LIGHTS}
    names=[]
    for field in ['sampleMap','grainFile','sampleMapB','grainFileB']:
        if field not in p:continue
        key=Path(p[field][8:]).stem
        if field.startswith('grain'):
            names.append(grains.get(key,key))
        else:
            for entry in read(SOUND/p[field][8:])['zones']:
                name=entry['file'].split('/')[0]
                if name not in names:names.append(name)
    return list(dict.fromkeys(names))

def description(c):
    p=c['patch']
    s=p['description'].removeprefix(c['family']+'. ')
    if c['family'] in ('Cycles','Switches'):
        return s.removesuffix(' / '.join(materials(p))+'.').strip()
    return s.partition(' A '+c['sources'][0]+' (')[0].strip()
def program_rows():
    cues=read(QA/'cues.json')
    bank=collection()
    rows=[]
    for ident,c in bank.items():
        p=c['patch']
        title=c['title']
        audition=response(c)
        q=cues[ident]
        attacks={}
        for key in q['modes']:
            note=next(ev for ev in audition[key]['events']if ev[1]==144)
            attacks[key]=note[2:]
        tags=list(dict.fromkeys(c['tags'][:4]))
        rows.append(dict(id=ident,title=title,family=c['family'],text=description(c),
                         tags=tags,engines=c['engines'],sources=c['sources'],pitch=c['pitch'],
                         materials=materials(p),feature=c['feature'],group=c['design'],
                         level=q['level'],peak=q['peak'],notes=attacks,wav=print_name(c),root=root_name(c),
                         mono=bool(p['values'].get('playMode',0))))
    if set(c['title']for c in rows if c['feature'])!=set(LEADS):raise ValueError('Review pick order')
    rows.sort(key=lambda c: (LEADS.index(c['title']) if c['feature'] else 1000,c['title'].lower()))
    return rows

def catalogue(mock=False):
    rows=program_rows()
    if mock:
        from stems import chain_map, chain_title
        rack=[dict(chain=chain_title(tag),tag=tag,name=n,pitch=60,slots=['FX preview'],generation=1,latency=0,
                   raw=dict(level=-20,peak=-6),rack=dict(level=-20,peak=-6))
              for tag,names in chain_map().items()for n in names]
    else:rack=read(QA/'racklist.json')
    studio={q['name']:dict(q,id='r%05d'%i,uses=[])for i,q in enumerate(rack)}
    for c in rows:
        for n in c['materials']:studio[n]['uses'].append(c['id'])
    if not mock:
        for k in [r['id'] for r in rows]+[s['id']for s in studio.values()]:
            if not (DESK/'Data'/(k+'.js')).is_file():raise ValueError(k)
    print('Patches',len(rows),'FX in source tree',sum(1 for r in rows if r['materials']),'Studio',len(studio))
    print('First cues',[(c['title'],c['materials'])for c in rows[:5]])
    print('Rack returns used',sum(bool(a['uses']) for a in studio.values()))
    return dict(bank=rows,studio=list(studio.values()))

def write_checked(file,data):
    no_link(file)
    record=QA/'desk-build'/(file.name+'.sha')
    if file.exists() and (not record.exists() or digest(file)!=record.read_text()):
        raise ValueError('Export location was modified, kept '+str(file))
    record.parent.mkdir(exist_ok=True,parents=True)
    tmp=file.with_suffix(file.suffix+'.new')
    with tmp.open('xb')as out:out.write(data.encode('utf8'))
    os.replace(tmp,file)
    record.write_text(digest(file))
def build(mock=False):
    payload=catalogue(mock)
    page=(HERE/'Player/index.html').read_text(encoding='utf8')
    data=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    page=page.replace('/*DESK_STYLE*/',(HERE/'Player/desk.css').read_text(encoding='utf8'))
    page=page.replace('/*DESK_APP*/',(HERE/'Player/desk.js').read_text(encoding='utf8'))
    page=page.replace('/*MANIFEST*/',data)
    out=DESK/'Play Wildcards.html'
    if mock:
        out=QA/'mock.html'
        page=page.replace('<head>','<head><base href="'+DESK.as_uri()+'/">')
    write_checked(out,page)
    print('Desk',out,out.stat().st_size,'bytes')
if __name__=='__main__':build('--mock'in sys.argv)
