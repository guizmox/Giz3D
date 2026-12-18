"""Synthetic sound tests. No project data or physical audio device needed."""
import unittest,struct,shutil
import numpy as np
from .audio import pcm_format,normalize,decode_ima36,cue,effect
from . import audio_arm as arm,mas_stream as mas

class Audio(unittest.TestCase):
 def test_format(self):
  self.assertEqual(struct.unpack('<HHIIHHH',pcm_format(16000,16,2)),
                   (1,2,16000,64000,4,16,0))
  with self.assertRaises(ValueError):pcm_format(22050,24)

 @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg required to decode IMA')
 def test_constant(self):
  for channels in [1,2]:
   x=decode_ima36(bytes(channels*36*2),22050,channels)
   self.assertEqual((len(x),float(abs(x).max())),(128,0.))

 def test_signed_unsigned(self):
  x=np.linspace(-1,1,700)
  signed,sd=effect(x,16000,16000,25,block=256)
  self.assertEqual(len(signed),768)
  self.assertEqual(signed[700:],bytes(68))
  self.assertEqual(np.abs(np.frombuffer(signed,'i1')).max(),25)
  unsigned,sd2=effect(x,16000,16000,25,block=256,unsigned=True)
  self.assertEqual(unsigned[700:],bytes([128])*68)
  self.assertAlmostEqual(sd2,sd*2)
  self.assertEqual(cue(x*0,16000,8000,4000),bytes([128])*350)

 def test_loop(self):
  x=np.linspace(-100,100,300)
  buf,_=effect(x,22050,22050,24,block=128,stretch=True,seam=24)
  y=np.frombuffer(buf,'i1').astype(int)
  self.assertEqual(len(y),256)
  self.assertLessEqual(abs(y[0]-y[-1]),1)
  with self.assertRaises(ValueError):effect(x,22050,22050,120,unsigned=True)
  with self.assertRaises(ValueError):effect(x,22050,22050,32,seam=64)
  with self.assertRaises(ValueError):normalize([],2,1,1)
  with self.assertRaises(ValueError):decode_ima36(bytes(34),8000,1)

 def test_waveout(self):
  cfg=arm.PCM(4,8,12,16,8192,frames=256,slots=8,fade=32)
  self.assertEqual(cfg.nbytes,4096)
  self.assertEqual(cfg.allocate(len),(256,4))
  with self.assertRaises(ValueError):arm.PCM(4,8,12,16,8192,slots=3)
  lines=[];calls=[]
  emit=lines.append
  call=lambda *a:calls.append(a[0])
  arm.prime(emit,call,cfg,2048,8192,3024,resume='run')
  arm.service(emit,call,cfg,2048,2304,2400,resume='nextFrame')
  arm.loop(emit,cfg,3000,20,24,28,bank=32,blend=True)
  arm.loop(emit,cfg,3000,36,40,44,bank=32,blend=False)
  arm.mix(emit,cfg,3000,4000,bank=32,trigger=48,first=28,second=44)
  arm.submit(emit,call,lambda:None,cfg)
  arm.release(emit,call,cfg,2048)
  src='\n'.join(lines)
  for fragment in ('mov r10,#64','mov r3,#32','mov r0,#512','and r1,r1,#7','b nextFrame'):
   self.assertIn(fragment,src)
  self.assertEqual(calls,['waveOutOpen','waveOutUnprepareHeader','waveOutPrepareHeader',
                         'waveOutWrite','waveOutReset','waveOutUnprepareHeader','waveOutClose'])

 def test_stream(self):
  cfg=mas.Stream(12,32768,16,2,20,block=16384)
  with self.assertRaises(ValueError):mas.Stream(12,32768,16,2,20,block=300)
  reads=[];calls=[];lines=[]
  emit=lines.append
  call=lambda *args:calls.append(args)
  ioctl=mas.control(emit,call,4096)
  mas.feed(emit,call,lambda:None,lambda a,b,n:reads.append(n),4096,1024,cfg,ioctl,resume='next')
  self.assertEqual(reads,[16384]*2)
  self.assertEqual(calls[0],('WaitForSingleObject','r0',0))
  self.assertIn('add r9,r9,r1,lsl #14','\n'.join(lines))
  self.assertEqual(calls[-1][2],(29<<16)+4*1021)

if __name__=='__main__':unittest.main()
