"""Optional host-only score renderer. Requires libfluidsynth.so.3 and TimGM6mb.sf2."""
import ctypes as C
from pathlib import Path
import math
import sys
import numpy as np
from scipy import signal

ROOT=Path(__file__).resolve().parents[1]/'giz3d/templates'
RATE=44100
SF=sys.argv[1] if len(sys.argv)>1 else '/usr/share/sounds/sf2/TimGM6mb.sf2'
lib=C.CDLL('libfluidsynth.so.3')
P,I,S=C.c_void_p,C.c_int,C.c_char_p


def api(name,ret,*args):
    f=getattr(lib,name)
    f.argtypes=args
    f.restype=ret
    return f


def render(rock):
    settings=api('new_fluid_settings',P)()
    api('fluid_settings_setnum',I,P,S,C.c_double)(settings,b'synth.sample-rate',RATE)
    synth=api('new_fluid_synth',P,P)(settings)
    if api('fluid_synth_sfload',I,P,S,I)(synth,SF.encode(),1)<0:
        raise RuntimeError('Cannot load soundfont')
    program=api('fluid_synth_program_change',I,P,I,I)
    on=api('fluid_synth_noteon',I,P,I,I,I)
    off=api('fluid_synth_noteoff',I,P,I,I)
    write=api('fluid_synth_write_float',I,P,I,P,I,I,P,I,I)
    bars=10 if rock else 8
    length=(376 if rock else 432)*512*4
    beat=length/(4*bars)
    events=[]
    rng=np.random.default_rng(312)
    def note(ch,start,n,duration,velocity):
        pos=round(beat*start)
        events.append((pos,1,ch,n,int(np.clip(velocity+rng.integers(-4,5),1,126))))
        events.append((pos+round(duration*beat),0,ch,n,0))
    def drum(t,n,v):
        note(9,t,n,.14,v)
    for ch,preset in enumerate([30,34,29,48,60,61,42,47,49]):
        program(synth,ch,preset)
    if rock:
        for i,root in enumerate((40,40,43,38,40,40,45,43,38,35)):
            b=i*4
            for j in range(8):
                t=b+j*.5
                drum(t,46 if j==7 else 42,83 if j%2==0 else 65)
                note(1,t,root-12 if j!=7 else root-5,.43,109)
            for j in (0,1.5,2,2.75,3.5):
                drum(b+j,36,118)
            for j in (1,3):
                drum(b+j,38,116)
            if i%4==0:drum(b,49,102)
            if i%4==3:
                for j,k in enumerate([48,47,45,41]):drum(b+3+j*.25,k,102)
            for j,d,shift in [(0,.72,0),(1,.19,0),(1.5,.4,0),(2,.31,0),(2.75,.41,3),(3.5,.41,2)]:
                for n in (root,root+7,root+12):
                    note(0,b+j,n+shift,d,91)
                note(2,b+j+.035,root+shift+7,d,75)
            if i>3:
                for j,n in enumerate([64,67,62,59] if i%2==0 else [57,59,62,55]):
                    note(2,b+j,n,.82,80)
    else:
        # A low D pedal, staggered string entries and a restrained horn response.
        for i,root in enumerate((38,38,34,36,38,41,34,33)):
            b=4*i
            for n in (root,root+7,root+12):
                note(8,b,n,3.96,64)
            for j in (0,.75,1.5,2,2.75,3.5):
                note(6,b+j,root+(7 if j==2.75 else 0),.38,88)
                note(3,b+j,root+12,.28,52)
            for j in (0,2):
                drum(b+j,36,107)
                note(7,b+j,root,.84,100)
            for j in (1,3):
                drum(b+j-.043,40,51)
                drum(b+j,38,100)
            for j in (0,.5,1.5,1.75,2.5,3.5,3.75):
                drum(b+j,38,62 if j%1 else 84)
            if i%2:
                for j in range(7):drum(b+3.1+j*.124,40,47+8*j)
            for j,n,d in ((0,[50,53,55,52,57,60,58,52][i],2.42),
                          (2.5,[57,52,53,48,62,57,53,49][i],1.4)):
                note(4,b+j,n,d,84)
                note(3,b+j,n+12,d,49)
            if i in (0,4,7):
                drum(b,49,65)
                note(5,b,root+12,1.55,63)
    # Render twice and take the second pass to retain the reverb tail.
    a=np.zeros(2*length,dtype='f')
    right=np.zeros_like(a)
    cursor=0
    for pos,active,ch,n,v in sorted([(t+o,k,c,n,v) for t,k,c,n,v in events for o in (0,length)]
                                   +[(len(a),0,0,0,0)]):
        if pos>len(a):break
        if pos>cursor:
            if write(synth,pos-cursor,a.ctypes.data,cursor,1,right.ctypes.data,cursor,1)!=0:
                raise RuntimeError('render failed')
            cursor=pos
        if active:on(synth,ch,n,v)
        else:off(synth,ch,n)
    api('delete_fluid_synth',None,P)(synth)
    api('delete_fluid_settings',None,P)(settings)
    mono=(a+right)[length:].astype(float)
    mono=signal.sosfilt(signal.butter(2,62,fs=RATE,btype='highpass',output='sos'),mono)
    mono=signal.resample_poly(mono,1,4)
    mono=np.tanh(mono/(3.2*mono.std()))
    mono[:72]*=np.linspace(0,1,72)
    mono[-72:]*=np.linspace(1,0,72)
    (ROOT/('iron.u8' if rock else 'relay.u8')).write_bytes((128+mono*82).round().astype('u1').tobytes())


if __name__=='__main__':
    render(False)
    render(True)
