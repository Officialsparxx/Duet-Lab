"""Rebuild an edited copy of Carbon C in a new folder using Python, NumPy and SciPy.
Native patches also require the separately installed Duet.exe console tool.
"""
from pathlib import Path
import argparse
import csv
import importlib.util
import subprocess
import sys
import wave
from Width import field
import numpy as np

BASE=Path(__file__).resolve().parent
RATE=48000
FAMILIES=['bass','snare','kick','tops','metal','strings']
PREFIX=dict(zip(['808s','Snares','Kicks','Hats','Claps','Rims','Percussion','Melodic'],'BSKHCRPM'))

def read24(path):
    with wave.open(str(path),'rb') as fp:
        assert fp.getnchannels()==2 and fp.getsampwidth()==3 and fp.getframerate()==RATE
        samples=np.frombuffer(fp.readframes(fp.getnframes()),dtype=np.uint8).reshape(-1,3)
    return np.pad(samples,((0,0),(1,0))).view('<i4').reshape(-1,2)/2147483648.

def native_render(program, patch, performance, tmp):
    subprocess.run([program,'render',patch,performance,tmp],check=True,stdout=subprocess.DEVNULL)
    samples=read24(tmp)
    cut=np.flatnonzero(np.max(abs(samples),axis=1)>np.max(abs(samples))*.0001)[-1]+900
    result=samples[:cut].copy()
    result[-710:]*=np.linspace(1,0,710)[:,None]
    return result

def save(path, samples):
    x=np.array(samples,dtype=float,copy=True)
    if x.ndim==1:
        x=x[:,None]
    if x.ndim!=2 or x.shape[1] not in [1,2] or not np.all(np.isfinite(x)) or np.max(abs(x))<1e-8:
        raise ValueError('Invalid audio for '+str(path))
    if x.shape[1]==2 and np.array_equal(x[:,0],x[:,1]):
        x=x[:,:1]
    x[0]=0
    x[-1]=0
    x*=10**(-1.5/20)/np.max(abs(x))
    v=np.ascontiguousarray(np.round(x*8388607),dtype='<i4')
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():raise FileExistsError(path)
    with wave.open(str(path),'wb') as w:
        w.setparams((x.shape[1],3,RATE,0,'NONE','PCM'))
        w.writeframes(v.view('u1').reshape(-1,4)[:,:3].tobytes())

def bank(family):
    filename=BASE/'Recipes'/(family+'.py')
    spec=importlib.util.spec_from_file_location('carbon_'+family,filename)
    voice=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=voice
    spec.loader.exec_module(voice)
    return voice.bank()

def render(out,duet,width=1.):
    if out.exists():raise FileExistsError('Choose a fresh output folder.')
    with (BASE/'Carbon.csv').open(encoding='utf-8-sig') as fp:
        records=list(csv.DictReader(fp))
    out.mkdir(parents=True)
    patches={family:bank(family) for family in FAMILIES}
    for item in records:
        family=item['Engine']
        if family=='Duet':
            if duet is None:continue
            waveform=native_render(duet, BASE/item['Preset'], BASE/item['MIDI'],out/(item['ID']+' raw.wav'))
        else:
            waveform=patches[family][int(item['Program'])]['audio']
        if item['Category']=='808s':
            waveform=field(waveform,item['ID'],width)
        save(out/item['WAV'],waveform)
        print(item['ID'],item['Name'])
    if duet is None:
        print('Skipped the eight native presets. Add --duet and the path to Duet.exe to include them.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--duet',type=Path)
    ap.add_argument('--width',type=float,default=1.,help='Side gain multiplier, 0.0 to 1.5. Use 0 for mono 808s.')
    args=ap.parse_args()
    render(args.out,args.duet,args.width)
