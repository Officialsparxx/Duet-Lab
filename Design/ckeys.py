"""Portable C-key captures. Render the actual instrument, no pitch shifting."""
from rehearsal import *
from listen import amp
from trial import LONG
from collections import Counter
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
import wave

KEYS=DESK/'C keys'
TAKES=TEMP/'roots'
def pitch(c):
    return min((36,48,60,72),key=lambda k:(abs(k-c['pitch']),abs(k-60)))

def root_name(c):
    return c['title']+' - C MIDI '+str(pitch(c))+'.wav'

def event(c):
    held=3.34 if c['family']in LONG else 2.4 if c['family']in ['Bass','Subs','Leads']else 1.92
    return note(pitch(c),108,held,3.46)

def render(pack,plugin,threads,skip):
    jobs=[(k,c['patch'],event(c)) for k,c in pack.items()]
    run(jobs,TAKES,'cnotes',plugin=plugin,threads=threads,chunk=50,skip=skip)

def smpl(c,x):
    file=io.BytesIO()
    sf.write(file,x.T,SR,format='WAV',subtype='PCM_24')
    base=file.getvalue()
    if not base.startswith(b'RIFF')or base[8:12]!=b'WAVE':raise ValueError('RIFF')
    offset=12
    while offset+8<=len(base) and base[offset:offset+4]!=b'data':
        n=struct.unpack_from('<I',base,offset+4)[0]
        offset+=8+n+n%2
    if offset+8>=len(base):raise ValueError('Missing PCM')
    root=struct.pack('<4s10I',b'smpl',36,0,0,round(1e9/SR),pitch(c),0,0,0,0,0)
    return b'RIFF'+struct.pack('<I',len(base)+len(root)-8)+base[8:offset]+root+base[offset:]

def shape(x,limit):
    # End only after the last active frame, including any delay taps.
    # Preserve front timing for reversing sounds, rhythm gates and transitions.
    size=480
    env=np.max(abs(x[:,:x.shape[-1]//size*size].reshape(2,-1,size)),axis=(0,2))
    on=np.where(env>max(.000016,peak(x)*.00042))[0]
    if not len(on):raise ValueError('Empty take')
    end=min(x.shape[-1],(on[-1]+10)*size)
    signal=x[:,:end].copy().astype('d')
    fade=min(end//3,round(SR*(.185 if end==x.shape[1] and limit else .074)))
    signal[:,-fade:]*=np.cos(np.linspace(0.,np.pi*.5,fade))**2
    signal[:,-1]=0.
    n=round(SR*.00038)
    signal[:,:n]*=np.sin(np.linspace(0.,np.pi*.5,n))**2
    gain=min(.794/peak(signal),amp(-20.5-check(signal)['loud']))
    return signal*gain

def publish(pair):
    k,c=pair
    x=shape(audio(TAKES/k),c['family']in LONG)
    name=root_name(c)
    path=KEYS/c['family']/name
    create(path,smpl(c,x))
    with wave.open(str(path),'rb')as f:
        if f.getframerate()!=SR or f.getnchannels()!=2 or f.getsampwidth()!=3 or f.getnframes()!=x.shape[1]:
            raise ValueError(path)
    with path.open('rb')as f:header=f.read(120)
    off=header.index(b'smpl')
    if struct.unpack_from('<I',header,off+20)[0]!=pitch(c):raise ValueError('Wrong root')
    loaded,rate=sf.read(path,dtype='float64',always_2d=True)
    if peak(loaded.T-x)>1.22e-7 or peak(loaded[-1])>1.e-7 or rate!=SR:raise ValueError(path)
    return (k,name,pitch(c),round(float(db(peak(loaded))),3),round(len(loaded)/rate,3))

if __name__=='__main__':
    opts=argparse.ArgumentParser()
    opts.add_argument('--plugin',type=Path,required=True)
    opts.add_argument('--resume',action='store_true')
    opts.add_argument('--threads',type=int,default=3)
    a=opts.parse_args()
    no_link(KEYS)
    bank=collection()
    render(bank,a.plugin,a.threads,a.resume)
    with ThreadPoolExecutor(max_workers=2)as pool:rows=list(pool.map(publish,bank.items()))
    save(QA/'ckeys.json',rows)
    print('WAV files',len(rows),'roots',dict(Counter(t[2]for t in rows)),'peak',max(t[3]for t in rows),'duration',sum(t[4]for t in rows),flush=True)
