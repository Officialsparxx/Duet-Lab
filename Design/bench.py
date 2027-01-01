"""Compare two installations with identical prepared user and embedded instruments."""
from render import *
from deposit import LIB
from proof import collection

PICKS=['Low Tide','Side Eye','Stick Shift','Raindance','Red Thread','Abandoned Pool','Swing Arm','Four Aces',
       'Slushy','Wrist Action','Ghost Print','Foam Party','Pressure Point','Molasses','Polar Glass','Wide Awake']
def measure(plugin,runid):
    desk=TEMP/'runtime'
    desk.mkdir(exist_ok=True,parents=True)
    bank={c['title']:c for c in collection().values()}
    file=desk/(runid+'.json')
    settings=[]
    for i,name in enumerate(PICKS):
        row=bank[name]
        patch=local(row['patch'],LIB)if plugin==PLUGIN else row['patch']
        f=desk/f'{runid}-{i}.vstpreset'
        f.write_bytes(preset(patch))
        settings.append(dict(name=name,key=row['focus'],preset=str(f)))
    save(file,dict(plugin=str(plugin),presets=settings))
    out=sp.run([str(HOST.with_name('DuetBench.exe')),str(file)],capture_output=True,text=True,
               creationflags=sp.CREATE_NO_WINDOW,timeout=180)
    print(runid,out.returncode,out.stdout,out.stderr,flush=True)
    out.check_returncode()
if __name__=='__main__':
    alternate=Path(sys.argv[1]).resolve(strict=True)
    measure(PLUGIN,'user070')
    measure(alternate,'factory071')
