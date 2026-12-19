import unittest
import numpy as np
from .game import Mesh, Character, FirstPersonCamera, Trigger, Object3D
from .game_arm import _map, _pack
from .rgb_page import Page


class MaterialsTests(unittest.TestCase):
    def test_seams(self):
        pts=[(0,0,0),(1,0,0),(0,1,0)]
        a=Mesh([pts,pts],[(255,255,255)]*2,
               [[(0,0),(1,0),(0,1)],[(.75,0),(1,0),(0,1)]])
        b=a.moved((2,0,1),90)
        np.testing.assert_equal(b.uv,a.uv)
        packed=_pack(a)
        self.assertEqual(len(packed.vertices),4*20)
        self.assertEqual(_pack(Mesh.box((1,1,1),(255,255,255))).stride,12)
        with self.assertRaises(ValueError):
            Mesh([pts],[(1,2,3)],[[[0,0],[1,1],[0,np.nan]]])

    def test_mips(self):
        rgb=np.zeros((128,128,3),dtype='u1')
        rgb[::2,:,0]=255
        data=[]
        class Sink:
            def add(self,payload):
                data.append(payload)
                return 0
        Page.from_rgb(rgb).upload(Sink(),lambda *args:None,mipmaps=True)
        self.assertEqual([len(d) for d in data],[32768,8192,2048,512,128,32,8,2])
        self.assertEqual(int.from_bytes(data[-1],'little'),16<<11)

    def test_grid(self):
        actor=Character()
        camera=FirstPersonCamera(actor)
        for side in (256,512):
            grid=_map([],[],actor,camera,side)
            self.assertEqual(len(grid),side*side)
            self.assertTrue(all(v&64 for v in grid[:side]))
            self.assertFalse(grid[(side+1)*side//2])
        actor.position=(32,0,0)
        with self.assertRaises(ValueError):_map([],[],actor,camera,256)
        with self.assertRaises(ValueError):_map([],[],actor,camera,300)
