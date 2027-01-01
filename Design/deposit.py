"""Copy new factory assets without changing or replacing any existing user file."""
from render import *
import shutil,os
LIB=Path(os.environ.get('DUET_ORIGINALS',r'D:\Sounds\Duet Originals'))
DESK=Path(os.environ.get('DUET_DESK',r'D:\Sounds\Duet Sessions\Wildcards'))
HOME=Path(os.environ.get('DUET_USER_BANK',str(Path.home()/'Documents/Duet Lab/Synth')))
def no_link(path):
    for d in [path,*path.parents]:
        if d.is_symlink() or getattr(d,'is_junction',lambda:False)():
            raise ValueError(f'Redirected destination {d}')
def single(f,dst,*,checksum=None):
    if f.is_symlink() or not f.is_file():raise ValueError(f)
    target=digest(f) if checksum is None else checksum
    if not dst.is_file():
        dst.parent.mkdir(parents=True,exist_ok=True)
        if dst.is_symlink() or dst.resolve().parent!=dst.parent.resolve():raise ValueError(dst)
        with f.open('rb')as fin,dst.open('xb')as out:
            shutil.copyfileobj(fin,out,1024*512)
    if dst.is_symlink() or digest(dst)!=target:
        raise ValueError(f'Different file at {dst}')
def create(path,raw):
    blob=raw.encode('utf8')if isinstance(raw,str)else raw
    if not path.is_file():
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb')as file:file.write(blob)
    if path.is_symlink() or path.read_bytes()!=blob:
        raise ValueError(f'Existing copy differs. Kept {path}')
def audio_sources():
    origin=TEMP/'SourceKit/Wildcards'
    files=sorted(f for f in origin.rglob('*')if f.is_file())
    if any(f.suffix not in ('.wav','.duetmap')for f in files):raise ValueError('Unreviewed asset')
    print('originals',len(files),sum(f.stat().st_size for f in files)//1024**2,'MiB',flush=True)
    dests=[SOUND/'Wildcards',LIB/'Wildcards']
    for dst in dests:
        no_link(dst)
    for f in files:
        name=f.relative_to(origin)
        checksum=digest(f)
        for dst in dests:
            out=dst/name
            if not out.resolve().is_relative_to(dst.resolve()):raise ValueError(out)
            single(f,out,checksum=checksum)
    print('Match',*dests,flush=True)
if __name__=='__main__':audio_sources()
