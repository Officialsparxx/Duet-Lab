"""Print dry and processed takes separately. Never overwrite a musician's patch."""
from render import TEMP,ROOT,QA
from objects import *
from outboard import render_rack
from concurrent.futures import ProcessPoolExecutor
import itertools

RAW=TEMP/'Raw'
PROCESSED=TEMP/'Reamped'
MASTERS=TEMP/'SourceKit'
def fx(name,**settings):
    return dict(name=name+' Stereo',controls={k.replace('_',' '):v for k,v in settings.items()})
def slot(name,changes):
    return dict(name=name+' Stereo',controls=changes)
FLOOR=[
    fx('J37',Speed=0,Formula=.5,Bias=.5,Saturation=.43,WOW_Depth=.68,Flutter_Depth=.52,Input_Level=.44,Level_Link=0,Output_Level=.49,Noise_Level=0),
    fx('Enigma',Rate=.502,Min_Freq=.448,Max_Freq=.783,Notches=.59,Depth=.187,FB_Decay_Time=.517,FB_Delay=.69,FB_Density=.58,Stereo=.917,Mix=.558)]
LUSTRE=[
    fx('Doubler2',Voice1_Gain=.769,Voice2_Gain=.819,Voice1_Delay=.118,Voice2_Delay=.194,Voice1_Detune=.539,Voice2_Detune=.452,Voice1_Depth=.51,Voice2_Depth=.492,EQHighGain=.865),
    slot('Abbey Road Plates',{'Plate Selector':.667,'Dry/Wet':.276,'Damper':.22,'BassCut':.67,'Treble':.44,'Drive':.21,'Predelay':.096,'Analog':0})]
CURL=[
    fx('MannyM Distortion',Input=.518,Drive=.686,Direct_LVL=.775,Dist_LVL=.752,Mid=.573,Mid_Freq=.58,LP=.722,Treble=.303,Output=.448),
    fx('MondoMod',Rate_Hz=.602,FM_Depth=.186,AM_Depth=.4,Pan_Range=.182,Mix=.614,Waveform=1.)]
CHROME=[
    fx('Saphira',Edge_Send=.576,Edge_Return=.605,Warmth_Send=.628,Warmth_Return=.63,Tape_Depth=.618,Harmonics_Modes=.37),
    fx('MetaFlanger',Delay=.25,Depth=.61,Rate=.48,Mix=.333,FeedBack=.623,Stereo=.73)]
CORNERS=[
    fx('Kramer Tape',Record_Level=.624,Speed=0,Flux=.54,Wow_and_Flutter=.619,Noise=0,Delay_Level=0),
    fx('H-Delay',Analog=0,Sync=0,Delay_Sec=.073,PingPong=1,Rate=.31,Depth=.172,HiPass=.347,LoPass=.722,LoFi=1,Mix=.26,Feedback=.235)]
CHAINS={'GroundFloor':FLOOR,'Lustre':LUSTRE,'Curl':CURL,'Chromed':CHROME,'Corners':CORNERS}
DESK={'GroundFloor':[0,3],'Lustre':[4,6],'Curl':[2,5],'Chromed':[1],'Corners':[7]}
def pathof(m,k,j):
    return Path(m.name)/('%03d-%d.npy'%(k,j))
def keys(m):
    for k in m.roots:
        for j,v in enumerate({1:[.85],2:[.45,.963],3:[.32,.686,.99]}[m.nvel]):
            yield (m,k,j,v)
def raw(task):
    m,k,j,v=task
    name=RAW/pathof(m,k,j)
    if not name.exists():
        name.parent.mkdir(parents=True,exist_ok=True)
        y=m.key(k,v)
        assert y.shape==(2,sec(m.seconds))and np.isfinite(y).all()
        np.save(name,y.astype('f'))
    return name
def prepare(makers,threads=3):
    with ProcessPoolExecutor(max_workers=threads)as p:
        for i,_ in enumerate(p.map(raw,itertools.chain.from_iterable(map(keys,makers)),chunksize=3)):
            if i%100==0:print('raw',i,flush=True)
def tag_path(name,file):
    return PROCESSED/name/file.relative_to(RAW)
def print_bank(name,chains,makers,post=.82,pre=.31):
    batch=[RAW/pathof(m,k,j)for m in makers for m,k,j,v in keys(m)]
    if all(tag_path(name,f).is_file() for f in batch):return
    batch=[f for f in batch if not tag_path(name,f).is_file()]
    # Reset, latency compensation and room for tails on every take.
    x=[np.pad(np.load(p)*.72,((0,0),(sec(pre),sec(post))))for p in batch]
    ys,info=render_rack(name,chains,x)
    errors=[];peaks=[];correlations=[]
    for p,dry,y in zip(batch,x,ys):
        y=y[:,sec(pre):]
        d=dry[:,sec(pre):]
        relative=rms(y-d)/rms(d)
        assert peak(y)>1.e-4 and peak(y)<12 and .0004<relative<45,(name,p,stats(y),relative)
        errors.append(float(relative));peaks.append(float(peak(y)));correlations.append(float(np.corrcoef(y)[0,1]))
        out=tag_path(name,p)
        out.parent.mkdir(exist_ok=True,parents=True)
        np.save(out,y.astype('f'))
    stats_=dict(takes=len(ys),peak=max(peaks),deltaMedian=np.median(errors),correlationMedian=np.median(correlations),
                latency=info['latency'])
    save(QA/'rack'/name/'print.json',stats_)
    print(name,stats_,flush=True)
def stage():
    prepare(PICKS)
    for name,makers in DESK.items():
        print_bank(name,CHAINS[name],[PICKS[i]for i in makers])
if __name__=='__main__':stage()
