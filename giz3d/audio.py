"""Offline mono PCM processing. No asset paths or run-time decoder."""
import struct
import numpy as np

def pcm_format(rate,bits,channels=1):
 """Little-endian uncompressed WAVEFORMATEX, including cbSize=0."""
 if bits not in (8,16) or not 1<=channels<=2 or not 1<=rate<=384000:
  raise ValueError('Invalid PCM format')
 width=channels*bits//8
 return struct.pack('<HHIIHHH',1,channels,rate,rate*width,width,bits,0)

def decode_ima36(raw,rate,channels,*,keep=64):
 """Decode 36-byte-per-channel IMA blocks. Input is just the ADPCM payload.
 Each block yields predictor + 64 deltas, with optional tail truncation.
 """
 import subprocess
 if (channels not in (1,2) or not 1<=keep<=65 or not 1<=rate<=384000 or
     not raw or len(raw)%(36*channels) or
     any(max(raw[j*4+2::36*channels])>88 for j in range(channels))):
  raise ValueError("Invalid IMA block stream")
 width=36*channels
 fmt=struct.pack('<HHIIHHHH',17,channels,rate,rate*width//65,width,4,2,65)
 wave=b'RIFF'+struct.pack('<I',40+len(raw))+b'WAVEfmt '+struct.pack('<I',20)+fmt+b'data'+struct.pack('<I',len(raw))+raw
 data=subprocess.check_output(['ffmpeg','-loglevel','error','-i','-','-f','s16le','-'],input=wave)
 if len(data)!=len(raw)//width*65*channels*2:raise ValueError("Truncated IMA decode")
 return np.frombuffer(data,'<i2').reshape(-1,65,channels)[:,:keep].mean(axis=2).ravel()

def normalize(samples,source_rate,target_rate,peak,percentile=99.8):
 from scipy.signal import resample_poly
 x=np.asarray(samples,dtype=float)
 if (x.ndim!=1 or not x.size or not np.isfinite(x).all() or
     min(source_rate,target_rate,peak)<=0 or not 0<percentile<=100):
  raise ValueError("Invalid source or volume")
 x=resample_poly(x,target_rate,source_rate)
 return x*peak/max(1,np.percentile(abs(x),percentile))

def effect(samples,source_rate,target_rate,peak,*,block=512,stretch=False,seam=0,unsigned=False):
 """One signed 8-bit voice or an unsigned standalone cue. Return padded
 bytes and RMS deviation before padding. Fade loops before quantisation to U8.
 """
 if not 1<=peak<=(63 if unsigned else 127) or block<1 or seam<0:
  raise ValueError("Invalid block length, seam or headroom")
 x=normalize(samples,source_rate,target_rate,peak)
 x=np.clip(np.rint(x),-peak,peak).astype('i1')
 count=max(1,round(len(x)/block)) if stretch else (len(x)+block-1)//block
 if stretch:
  from scipy.signal import resample
  x=resample(x.astype(float),count*block).round().clip(-peak,peak).astype('i1')
 if seam:
  if len(x)<2*seam or len(x)%block:raise ValueError('Loop needs two complete ramps and no padding')
  tail=x[-seam:].astype(float)
  head=x[:seam].astype(float)
  correction=(head[0]-tail[-1])*.5*(.5+.5*np.cos(np.linspace(0,np.pi,seam)))
  x[-seam:]=np.rint(tail+correction[::-1]).clip(-peak,peak)
  x[:seam]=np.rint(head-correction).clip(-peak,peak)
 if unsigned:x=(128+x.astype('i2')*2).astype('u1')
 return x.tobytes().ljust(count*block,bytes([128 if unsigned else 0])),float(x.std())

def cue(samples,source_rate,target_rate,peak,limit=24000):
 """Unsigned mono PCM for separate playback, not passed through the mixer."""
 if not 1<=limit<=32767:raise ValueError('Invalid amplitude limit')
 x=normalize(samples,source_rate,target_rate,peak)
 return (x.clip(-limit,limit).astype('<i2').astype('i4')//256+128).astype('u1').tobytes()
