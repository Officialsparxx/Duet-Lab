"""Check map coverage, audio format, levels, tuning and round-robins on disk."""
import json
import wave
import numpy as np
from scipy.io import wavfile
from scipy import signal
from black_silk import HERE, NAME, SR, ROOTS, TOUCH, pitch, rms


def db(x):
    return 20*np.log10(max(1.e-15,float(x)))


def fundamental(mono, hz, lo, hi):
    """Estimate the peak near the intended fundamental. Parabolic log refinement."""
    segment = mono[round(SR*lo):round(SR*hi)]
    step = SR/(1<<18)
    a = abs(np.fft.rfft(np.hanning(segment.size)*segment,1<<18))
    first = round(.9*hz/step)
    b = first + int(np.argmax(a[first:round(1.10*hz/step)]))
    x, y, z = np.log(a[b-1:b+2])
    freq = step*(b+.5*(x-z)/(x-2*y+z))
    return 1200*np.log2(freq/hz), db(a[b]/np.max(a))


def main():
    manifest = json.loads((HERE/f"{NAME}.duetmap").read_text(encoding="utf8"))
    assert manifest["duetmap"]==1 and manifest["name"]==NAME
    zones = manifest["zones"]
    assert len(zones)==len(set(z["file"] for z in zones))==len(ROOTS)*6
    sizes = 0
    stats = []
    previous = None
    for index,z in enumerate(zones):
        root = ROOTS[index//6]
        touch = TOUCH[index//2%3]
        assert (z["root"],z["velLo"],z["velHi"])==(root,touch[1],touch[2])
        path = HERE/z["file"]
        assert path.resolve().is_relative_to(HERE/NAME)
        sizes += path.stat().st_size
        with wave.open(str(path),"rb") as f:
            assert (f.getnchannels(),f.getframerate(),f.getsampwidth())==(2,SR,3)
        rate,data = wavfile.read(path)
        y = data.astype(float)/(2**31)
        assert rate==SR and np.isfinite(y).all() and abs(y).max()<1
        mono = y.mean(1)
        assert abs(y[:1]).max()<1.e-5 and abs(y[-100:]).max()<.00003
        cents,rel = fundamental(mono,pitch(root),.035,.39)
        sustain,_ = fundamental(mono,pitch(root),.11,.64)
        corr = np.corrcoef(y.T)[0,1]
        energy = db(rms(y[:round(SR*.215)]))
        side = db(rms(y[:,0])/rms(y[:,1]))
        top = signal.sosfilt(signal.butter(3,3000,"highpass",fs=rate,output="sos"),
                             mono[:round(SR*.09)])
        top = db(rms(top)/rms(mono[:len(top)]))
        if index%2:
            assert not np.array_equal(previous,mono)
        previous = mono
        stats.append((cents,sustain,rel,energy,db(abs(y).max()),corr,side,top))
    a = np.asarray(stats)
    labels = ("attack cents","body cents","f0/peak dB","level dB","peak dB","LR corr","LR diff dB","3k/total dB")
    print(len(zones),"samples",sizes,"bytes")
    for i,label in enumerate(labels):
        print(f"{label:15} low {a[:,i].min():6.2f} avg {a[:,i].mean():6.2f} high {a[:,i].max():6.2f}")
    for i,art in enumerate(TOUCH):
        v = a.reshape(len(ROOTS),3,2,-1)[:,i,:,:]
        print(f"{art[0]:10} rms {np.mean(v[:,:,3]):.1f} dB   3k+ {np.mean(v[:,:,7]):.1f} dB")
    for i,row in enumerate(a):
        if abs(row[0])>3 or abs(row[1])>4 or row[2]<-12 or row[5]<.38:
            print(zones[i]["file"],row.round(2))
    assert sizes<100000000
    assert abs(a[:,0]).max()<4 and abs(a[:,1]).max()<5
    assert a[:,5].min()>.3 and abs(a[:,6]).max()<1.7


if __name__=="__main__":
    main()
