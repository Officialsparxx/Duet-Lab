"""Stereo harmonics for bass. The mono core is never split or delayed.
The channel difference is fed only by a filtered parallel saturation path.
"""
import numpy as np
from scipy import signal

SR = 48000
TAU = 2 * np.pi
C1 = 440 * 2 ** (-45/12)
# Relative side-to-mid dB in the upper bass, softening time, modulation rate.
PRESETS = {
    'B01': (-17, 55, .71), 'B02': (-11, 102, .74), 'B03': (-16, 92, .63),
    'B04': (-10, 181, .49), 'B05': (-12, 53, .85), 'B06': (-13, 42, .88),
    'B07': (-16, 147, .65), 'B08': (-12, 83, .57), 'B09': (-10, 64, .82),
    'B10': (-15, 40, 1.1), 'B11': (-14, 51, 1.04), 'B12': (-11, 105, .82),
    'B13': (-10, 157, .51), 'B14': (-13, 114, .61), 'B15': (-8, 136, .85),
    'B16': (-12, 39, 1.19), 'B17': (-10.5, 272, .38), 'B18': (-7, 90, .92)
}

def level(x):
    return max(1e-10, float(np.mean(x*x))**.5)

def spectral_motion(mono, ident):
    """The four new designs have a second, overtone-only voice even in mono."""
    t = np.arange(len(mono))/SR
    theta = TAU*C1*t
    if ident == 'B15':
        arc = .32 + .68*np.sin(1.16*TAU*t-.68)**2
        bell = (.29*np.sin(6*theta+.8) + .55*np.sin(9*theta+1.6*np.sin(t*4.3))
                + .39*np.sin(12*theta+.42)+.23*np.sin(16*theta))
        veil = .116*arc*bell
    elif ident == 'B16':
        attack = np.exp(-((t-.035)/.017)**2)
        veil = attack*(.17*np.sin(8*theta)+.11*np.sin(13*theta+.8))
        veil += .062*np.sin(7*theta+.33)*np.exp(-6*t)
    elif ident == 'B17':
        rise = np.sin(np.minimum(t/2.55,1)*np.pi)**2
        veil = rise*(.159*np.sin(2*theta+1.2)+.041*np.sin(6*theta)+.043*np.sin(8*theta+.17))
    elif ident == 'B18':
        idx = .53+1.41*np.exp(-((t-.185)/.135)**2)
        veil = (.112*np.sin(7*theta + idx*np.sin(4*theta)) + .058*np.sin(13*theta+.52))
        veil *= np.exp(-(t/.535)**2)
    else:
        return mono
    on = -np.expm1(-np.maximum(t-.012,0)/.019)
    end = np.clip((t[-1]-t)/(.18*t[-1]+.032),0,1)**2
    return mono+on*end*veil*np.max(np.abs(mono))

def filter_audio(x,cut,kind,order):
    return signal.sosfilt(signal.butter(order,cut,btype=kind,fs=SR,output='sos'),x)

def field(dry, ident, amount=1.):
    """Linear width from 0 to 1.5. Each note has an independent phase and speed."""
    if not 0 <= amount <= 1.5:
        raise ValueError("Set amount between 0 and 1.5")
    x = dry if dry.ndim==1 else np.mean(dry,axis=1)
    center = spectral_motion(x,ident)
    contour, rise, speed = PRESETS[ident]
    t = np.arange(len(center))/SR
    pos = np.arange(len(t))
    a = int(ident[1:])*2.39996
    # Distort at twice the source rate, then isolate only the upper partials.
    up = signal.resample_poly(center/np.max(abs(center)),2,1)
    soft = np.tanh((3.8+.65*np.cos(a))*up+.083*np.sin(a))
    hard = np.tanh(8.9*up-.09)
    harmonics = signal.resample_poly(hard-.47*soft,1,2)[:len(t)]
    hi = filter_audio(harmonics,[216,1230+243*np.sin(a)],'bandpass',3)
    # Short, non-coincident, smoothly moving reflections. Do not delay the mid.
    def tap(ms, depth, ratio, phase):
        sec = .001*(ms+depth*np.sin(t*(TAU*speed*ratio)+a+phase))
        return np.interp(pos-sec*SR,pos,hi,left=0.)
    s = (.67*tap(3.8,.48,1.31,.1) - .57*tap(9.2,.65,.63,2.5)
        + .41*tap(15.2,1.11,.87,4.4) - .27*tap(21.3,.95,1.29,1.2))
    # Open after the initial hit. A narrow, high-order crossover protects the bottom.
    ramp = -np.expm1(-np.maximum(0, t-.021)*1000/rise)
    fade = np.sin(np.clip((t[-1]-t)/.036,0,1)*np.pi*.5)**2
    s *= ramp**1.6 * fade
    s = filter_audio(s,201,'highpass',9)
    s *= np.sin(np.clip((t[-1]-t)/.012,0,1)*np.pi*.5)**2
    band = filter_audio(center, [220,1550], 'bandpass',4)
    # Include a small audible floor for rounder voices, then limit the absolute side.
    target = np.clip(level(band)*10**(contour/20),level(center)*.009,level(center)*.071)
    s *= amount*min(target/level(s),.164*np.max(abs(center))/max(1e-9,np.max(abs(s))))
    return np.column_stack((center+s,center-s))
