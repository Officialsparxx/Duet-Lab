"""Listening cuts and carefully gain-staged 24-bit copies of the desk recordings."""
from rehearsal import *
from listen import amp
from craft import fades
from collections import Counter

def matched(rows):
    def make(item):
        row,kind=item
        info=row[kind.lower()]
        gain=min(-2.5-info['peak'],-21.5-info['level'])
        source=DESK/'Studio'/kind/(row['name']+'.wav')
        x,rate=sf.read(source,dtype='float64',always_2d=True)
        x*=amp(gain)
        if rate!=SR or peak(x)>.76:raise ValueError(row['name'])
        file=DESK/'Studio/Matched'/kind/source.name
        if not file.is_file():
            buf=io.BytesIO()
            sf.write(buf,x,rate,format='WAV',subtype='PCM_24')
            create(file,buf.getvalue())
        y,rate=sf.read(file,always_2d=True)
        if rate!=SR or peak(x-y)>1.22e-7:raise ValueError(file)
        return (kind,row['name'],round(gain,3))
    with ThreadPoolExecutor(max_workers=2)as pool:
        recorded=list(pool.map(make,[(c,k)for c in rows for k in ['Raw','Rack']]))
    body='Stage\tInput\tTrim dB\n'+''.join('%s\t%s\t%.3f\n'%t for t in recorded)
    create(DESK/'Studio/Matched/Levels.tsv',body)
    print('Verified matched WAVs',len(recorded),flush=True)

DEMO=[('Low Tide','Low Tide',2.46,0),('Slushy','Slushy',1.42,109),('Swing Arm','Swing Arm',1.94,26),
      ('Stick Shift','Stick Shift',2.09,89),('Side Chapel','Side Chapel',3.38,78),
      ('Undertow','Rip Current',2.34,44)]
def demo(rows,plugin):
    byname={c['title']:c for c in collection().values()}
    source={x['name']:x for x in rows}
    jobs=[]
    for i,(name,title,secs,wheel)in enumerate(DEMO):
        row=source[name]
        p=byname[title]['patch']
        jobs.append((f'd{i}',p,note(row['pitch'],113,secs*.79,secs*.21,wheel)))
    out=run(jobs,TEMP/'Signal','signal',plugin=plugin,threads=1)
    pieces=[];markers=['Wildcards / Signal path','Each group plays a dry input, the Duet Rack FX return and the finished instrument.','Each take is level matched and shortened. The last take also includes live synth layers.','','Start    MIDI    Wheel on final    Instrument and effects']
    def append(signal,duration,space):
        y=np.asarray(signal[:,:round(duration*SR)],'d')
        y=fades(y,0,.092)
        gain=min(.801/peak(y),amp(-17.6-check(y)['loud']))
        pieces.append(np.pad(y*gain,((0,0),(0,round(SR*space)))))
    for i,(name,title,secs,wheel)in enumerate(DEMO):
        row=source[name]
        start=sum(p.shape[1]for p in pieces)/SR
        markers.append(f"{start:05.2f}    {row['pitch']}       {wheel:3d}             {title}    {' > '.join(row['slots'])}")
        for kind in ('Raw','Rack'):
            x,rate=sf.read(DESK/'Studio'/kind/(name+'.wav'),always_2d=True)
            if rate!=SR:raise ValueError(rate)
            append(x.T,secs,.19)
        append(audio(out/f'd{i}'),secs,.57)
    print('\n'.join(markers),flush=True)
    data=np.hstack(pieces)
    target=TEMP/'Signal/Signal path.wav'
    sf.write(target,data.T,SR,subtype='PCM_24')
    mp3=sp.check_output(['ffmpeg','-v','error','-i',str(target),'-map_metadata','-1','-metadata','title=Wildcards - Signal path',
                         '-metadata','artist=Duet Lab','-b:a','256k','-f','mp3','pipe:1'],creationflags=sp.CREATE_NO_WINDOW)
    create(DESK/'Signal path.mp3',mp3)
    create(DESK/'Signal path.txt','\n'.join(markers)+'\n')
if __name__=='__main__':
    info=read(QA/'racklist.json')
    matched(info)
    if len(sys.argv)>1:demo(info,Path(sys.argv[1]))
