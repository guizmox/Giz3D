"""Offline instrument scores and deterministic layered effects for the mono speaker."""
from pathlib import Path
import numpy as np
from scipy import signal
from giz3d.soundtrack import Soundtrack, RATE, BLOCK


def compose(derby=False):
    music=Path(__file__).with_name('iron.u8' if derby else 'relay.u8').read_bytes()
    rng=np.random.default_rng(77)

    def noise(t,low,high):
        filt=signal.butter(2,[low,high],btype='bandpass',fs=RATE,output='sos')
        a=signal.sosfilt(filt,rng.standard_normal(len(t)))
        return a/max(.001,a.std())

    def tone(t,hz):
        return np.sin(2*np.pi*t*hz)

    def pcm(x,drive=1):
        a=np.tanh(x*drive)
        a[:8]*=np.linspace(0,1,8)
        a[-120:]*=np.linspace(1,0,120)
        return (128+np.rint(a*121)).astype('u1').tobytes()

    def echo(a,*taps):
        out=a.copy()
        for delay,gain in taps:
            n=round(delay*RATE)
            out[n:]+=a[:-n]*gain
        return out

    t=np.arange(15*BLOCK)/RATE
    if not derby:
        body=(noise(t,100,380)+.73*tone(t,83+145*np.exp(-25*t)))*np.exp(-15*t)
        crack=noise(t,950,4700)*np.exp(-84*t)
        report=echo(body+1.6*crack,(.053,.44),(.119,.26),(.201,.14),(.32,.08))
        action=noise(t,1100,3400)*np.exp(-abs(t-.141)*115)
        shot=pcm(report+.27*action,2.4)
        hit=pcm(report+.43*noise(t,280,1610)*np.exp(-abs(t-.085)*45),2.3)
        incoming=pcm(echo(noise(t,250,1950)*np.exp(-14*t),(.09,.49),(.15,.23))
                     +.65*noise(t,90,280)*np.exp(-abs(t-.098)*20),1.46)
        return Soundtrack(music,shot=shot,hit=hit,alarm=incoming)

    slam=noise(t,65,215)*np.exp(-9*t)*1.8
    for delay in (.004,.039,.096,.235,.358):
        x=np.maximum(t-delay,0)
        ring=sum(tone(x,f) for f in rng.uniform(340,2100,6))*.104
        slam+=(ring+noise(t,440,4030)*.62)*np.exp(-x*16)*(t>delay)*(1-delay*2)
    gravel=noise(t,240,1260)+.4*noise(t,1150,4000)
    skid=pcm(gravel*np.sin(np.pi*t/t[-1])**2,.52)
    # Continuous four-stroke exhaust and mechanical noise in three speed ranges.
    engines={}
    for name,cycles in [('idle',17),('pull',31),('fast',47)]:
        n=8*BLOCK
        phase=np.arange(n)*2*np.pi/n
        rotation=phase*cycles+.24*np.sin(phase*3)
        wave=sum(np.sin(rotation*k+rng.uniform(-1,1))/k**.64 for k in range(1,12))
        wave+=.25*noise(phase,125,1100)
        wave*=.8+.17*np.sin(phase)
        engines[name]=pcm(wave,.42)
    return Soundtrack(music,crash=pcm(slam,1.66),skid=skid,**engines)
