"""Smoke-test generic listener, bounds and decoder stream selection."""
import unittest
from .listener_arm import gains,camera,pitch_offsets
from .frustum_arm import FollowLens
from .mas_stream import Playlist
from .armv4t import assemble
from .ce_image import Image


class AudioListener(unittest.TestCase):
    def test_listener(self):
        lens=FollowLens(.4,.3,7,60,860,102,40,40)
        self.assertEqual(len(pitch_offsets(lens)),241*4)
        img=Image(65536,65536,{})
        img.emit('.syntax unified\n.arm\n.text')
        gains(img.emit,img.add,[(0,0,0,18000),(200,300,0,1500)],minimum=100,
              listener=lambda:camera(img.emit,img.add,lens=lens,trig=0x34000,
                                     pitch=0x38000,snapshot=0x38100,origin=400,
                                     chase_yaw=72,top_yaw=32,speed=96,height=3400,
                                     limit=2048,gain=1800,skip='endScene'))
        img.emit('endScene:\n bx lr')
        img.pool()
        self.assertTrue(assemble('\n'.join(img.lines)))

    def test_bounds(self):
        for positions in ([],[(1,1,1,10)],[(0,0,0,8),(1,1,1,10)],[(0,0,0,11),(0,0,0,32768)]):
            with self.assertRaises(ValueError):
                gains(print,len,positions,minimum=10,listener=lambda:None)
        for count,offset in ((1,0),(256,0),(2,-4),(2,2),(2,4096)):
            with self.assertRaises(ValueError):
                Playlist(0x20000,count,offset,0x30000)

    def test_choose(self):
        lines=['.syntax unified','.arm','.text']
        Playlist(0x20000,255,128,0x30000).choose(lines.append,lambda *args:None)
        self.assertTrue(assemble('\n'.join(lines+[' .ltorg',''])))


if __name__=='__main__':unittest.main()
