"""SDK driver contracts on a fresh game with no assets."""
import ctypes,struct,unittest
from .ce_image import Image,words
from . import giz_audio as audio,mas_stream,gizmondo,haptics,wince

class GizAudioTest(unittest.TestCase):
    def test_levels(self):
        for i in range(6):
            cfg=audio.settings(lambda x:x,i,5-i)
            self.assertEqual(struct.unpack('<6I',cfg),(i,5-i,0x33333333*i,0x33333333*(5-i),0,0))
        for value in (1.5,-1,6):
            with self.assertRaises(ValueError):audio.settings(bytes,value)

    def test_haptics(self):
        for args in ((1,4,()),(4,4,()),(4,8,(8,)),(4,8,(),0),(4,8,(),50,300)):
            with self.assertRaises(ValueError):haptics.Pulse(*args)

    def test_controls(self):
        img=Image(65536,65536,wince.ordinals())
        img.emit('.syntax unified\n.arm\n.text')
        levels=audio.settings(img.add)
        m=img.add(words(0,0,0,0))
        ctl=mas_stream.control(img.emit,img.call,m)
        pulse=haptics.Pulse(4,8,(12,16,20))
        d,op,close,cmd=gizmondo.vibration_driver(img.emit,img.call,img.add,img.pool,lambda s:0x12000)
        pulse.emit(img.emit,img.add,d,close,cmd)
        mute=img.add(words(0))
        audio.controls(img.emit,img.call,img.pool,levels=levels,mute=mute,mas=m,ioctl=ctl,
                       pcm=img.add(words(0)),ui=img.add(words(0)),on_suspend='suspendMotor21')
        img.bind()
        src='\n'.join(img.lines)
        for io in (1024,1026,1034):self.assertIn('='+str((29<<16)+io*4),src)
        self.assertEqual(img.calls['waveOutSetVolume'],2)
        self.assertEqual(img.calls['waveOutPause'],2)
        self.assertEqual(img.calls['waveOutRestart'],2)
        try:ctypes.CDLL('libLLVM-17.so')
        except OSError:self.skipTest('Optional ARM backend requires LLVM 17')
        from .armv4t import assemble
        self.assertGreater(len(assemble(src)),400)
