"""Bake mono effects at authoring time. The handheld only mixes two PCM voices."""
import math
from pathlib import Path
import numpy as np
from scipy import signal
from giz3d.soundtrack import Soundtrack, RATE, BLOCK


def _band(a,low,high,periodic=False):
    filt=signal.butter(2,[low,high],btype='bandpass',fs=RATE,output='sos')
    # Run a full pre-roll for motors, including the filter state at the seam.
    b=signal.sosfilt(filt,np.tile(a,2) if periodic else a)[-len(a):]
    return b/max(.001,b.std())


def _pcm(a,drive):
    # Remove subsonic content, leave enough peak headroom for the music bed.
    a=signal.sosfilt(signal.butter(2,75,btype='highpass',fs=RATE,output='sos'),a)
    a=np.tanh(a*drive)
    a[:8]*=np.linspace(0,1,8)
    a[-120:]*=np.linspace(1,0,120)
    return (128+np.rint(a*116)).astype('u1').tobytes()


def _motor(rng,cycles,load):
    """Eight unequal exhaust pulses over two crank turns, with intake rasp."""
    n=8*BLOCK
    t=np.arange(n)/n
    # Whole numbers of cycles keep the timing continuous across loop seams.
    phase=cycles*t+(.034+.021*load)*np.sin(2*np.pi*t)+.009*np.sin(6*np.pi*t)
    order=np.array([1.,.38,.67,.95,.43,.91,.74,.36])
    fuel=order[np.floor(8*phase).astype(int)%8]
    pulse=(8*phase)%1
    pressure=fuel*pulse*np.exp(-pulse*15)
    pressure+=.47*np.roll(pressure,37)
    low=_band(pressure,78,325,True)
    high=_band(pressure,320,1270,True)
    hiss=_band(rng.standard_normal(n),245,2020,True)
    # Exhaust rasp and a load-dependent intake resonance survive small speakers.
    bark=_band(np.tanh(pressure*61),175,630,True)
    gear=np.sin(math.tau*phase*19+.65*np.sin(math.tau*phase*2))
    a=1.08*low+(.40+.23*load)*high+(.09+9*pressure)*hiss
    a+=(.32+.24*load)*bark+.16*gear*load
    a=np.tanh(a*(.36+.17*load))
    # Fade to the PCM midpoint over 0.73 ms at each block boundary.
    # This lets the mixer change RPM on any block without an extra voice.
    a-=a.mean()
    edge=.5-.5*np.cos(np.linspace(0,np.pi,9))
    blocks=a.reshape(-1,BLOCK)
    blocks[:,:len(edge)]*=edge
    blocks[:,-len(edge):]*=edge[::-1]
    return (128+np.rint(a*106)).astype('u1').tobytes()


def compose(derby=False):
    music=Path(__file__).with_name('iron.u8' if derby else 'relay.u8').read_bytes()
    # Reserve the midrange on the single speaker for action cues.
    bed=(np.frombuffer(music,'u1').astype(float)-128)*(.68 if derby else .85)
    music=(128+np.rint(bed)).astype('u1').tobytes()
    rng=np.random.default_rng(77)
    t=np.arange(15*BLOCK)/RATE

    def noise(low,high):
        return _band(rng.standard_normal(len(t)),low,high)

    def burst(delay,decay):
        x=np.maximum(t-delay,0)
        return (1-np.exp(-x*2300))*np.exp(-x/decay)

    def yard(a):
        # Sparse early reflections from sheet metal, followed by a diffuse tail.
        out=a.copy()
        for delay,gain in ((.024,.34),(.061,-.27),(.089,.21),(.145,.14),(.226,-.08)):
            n=round(delay*RATE)
            out[n:]+=a[:-n]*gain
        return out+noise(190,1600)*burst(.048,.175)*.23

    if not derby:
        crack=noise(1180,4550)*burst(0,.009)
        blast=noise(160,750)*burst(.003,.051)
        # Integrate the decaying frequency so the pitch never reverses.
        thump=np.sin(2*np.pi*(98*t+3.1*(1-np.exp(-65*t))))*burst(.001,.065)
        report=yard(1.7*crack+blast+.83*thump)
        bolt=noise(1250,3800)*(.38*burst(.043,.008)+.45*burst(.105,.014))
        shot=report+bolt
        # A hit replaces the shot voice. Keep the muzzle transient identical.
        impact=noise(175,510)*burst(.068,.056)+.5*noise(830,2350)*burst(.07,.025)
        incoming=yard(noise(370,1840)*burst(.021,.055)+.44*noise(125,360)*burst(.026,.079))
        incoming+=1.38*noise(1770,4650)*burst(0,.012)
        incoming+=.84*noise(373,1120)*burst(.17,.032)+.43*noise(1000,2200)*burst(.195,.023)
        return Soundtrack(music,shot=_pcm(shot,1.66),hit=_pcm(shot+.74*impact,1.66),
                          alarm=_pcm(incoming,1.15))

    motors={k:_motor(rng,c,load) for k,c,load in
            [('idle',3,0.),('pull',4,.72),('fast',8,1.)]}
    # The effect voice interrupts the motor. Bake a low engine bed directly
    # into the impact and tyre sounds, keeping runtime mixing unchanged.
    bed=np.resize((np.frombuffer(motors['pull'],'u1').astype(float)-128)/106,len(t))
    crash=1.35*noise(82,350)*burst(0,.085)+noise(640,3500)*burst(.001,.024)
    for delay,level in ((.03,.83),(.061,.59),(.146,.48),(.27,.29),(.395,.15)):
        modes=sum(np.sin(2*np.pi*t*f) for f in rng.uniform(455,2850,7))
        crash+=level*(.65*noise(540,4050)*burst(delay,.038)
                      +.115*modes*burst(delay,.082))
    crash+=.42*noise(265,830)*burst(.083,.184)
    # Debris bounces off the floor pan well after the main crunch.
    for delay,level in ((.22,.25),(.245,.16),(.33,.19),(.393,.14),(.52,.105)):
        crash+=noise(2350,4300)*burst(delay,.038)*level
    # Initial engine-block knock, buckling sheet metal and safety glass.
    knock=np.sin(math.tau*(122*t+3.4*(1-np.exp(-84*t))))*burst(0,.086)
    tear=noise(410,1970)*(.56+.44*np.cos(197*t+2*np.sin(t*60)))*burst(.036,.105)
    glass=np.zeros_like(t)
    for delay in rng.uniform(.048,.365,30):
        glass+=noise(2450,4830)*burst(delay,rng.uniform(.004,.019))*rng.uniform(.09,.27)
    crash=yard(.90*crash+1.7*knock+1.24*tear+.78*glass)
    scrape=noise(255,1180)*burst(.003,.084)+.66*noise(1550,3910)*burst(.024,.047)
    def clip(a,blocks,drive):
        return _pcm(a[:blocks*BLOCK],drive)
    # A short, irregular scrub on the loose surface, with a resonant tyre band.
    drag=.79*noise(205,1090)+.36*noise(1450,3290)+.45*noise(830,975)
    flex=820*t+155*t*t+1.9*np.sin(t*41)+.31*np.sin(t*96)
    drag+=.65*np.sin(2*np.pi*flex)+.31*np.sin(4*np.pi*flex+.7)
    skid=drag*np.sin(np.pi*t/t[-1])**1.5*(.93+.15*np.sin(97*t)+.12*np.sin(48*t))
    return Soundtrack(music,crash=_pcm(crash+.38*bed,1.31),
                      skid=clip(.72*skid+.72*bed,8,.75),
                      scrape=clip(.87*scrape+.38*bed,4,1.05),
                      slam=clip(knock+.6*tear+.36*bed,3,1.24),**motors)
