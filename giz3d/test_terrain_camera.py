import unittest
import numpy as np
from .terrain_camera import ChaseLens, bake, sample_grid
from .terrain_arm import ByteField, arm_probes
from .scene import ColorMesh

class CameraTests(unittest.TestCase):
    def setUp(self):
        self.spec=bake(ChaseLens(80,16,6,12,.75,.55,10,42,clearance=4),1,5,3,8)

    def test_triangles(self):
        h=np.array([[0,10],[20,40]],'u1')
        np.testing.assert_allclose(sample_grid(h,np.array([1,3,-2,99]),np.array([1,3,0,9]),4,2),[15,55,0,80])

    def test_orientation(self):
        g=np.zeros((32,32),'u1')
        self.assertFalse(self.spec.mask(g,8).any())
        g[:12]=70
        sample=lambda x,z:sample_grid(g,x,z,8,1)
        self.assertGreater(self.spec.minimum(128,128,0,1,sample),0)
        self.assertEqual(self.spec.minimum(128,128,0,-1,sample),0)
        self.assertTrue(self.spec.mask(g,8)[16,2]&1)

    def test_layout(self):
        data=[]
        def add(block):
            data.append(block)
            return 0x10000+sum(map(len,data[:-1]))
        field=ByteField(32,32,8,1,32)
        arm=arm_probes(add,field,self.spec,np.zeros((32,32),'u1'),label='Hill')
        self.assertIn('HillStart',arm)
        self.assertEqual(list(map(len,data)),[128,9*256,24*8,8])
        with self.assertRaises(ValueError): ByteField(32,32,8,1,16)
        with self.assertRaises(ValueError): arm_probes(add,field,self.spec,np.zeros((32,8),'u1'))

    def test_indexed_mesh(self):
        face=[[0,0,0],[1,0,0],[1,1,1]]
        a=ColorMesh.from_faces([face,face],[[1,2,3]]*2)
        b=ColorMesh.from_faces([face,face],[[1,2,3],[2,2,3]])
        self.assertEqual((len(a.vertices),len(a.indices),len(b.vertices)),(36,12,72))
        with self.assertRaises(ValueError): ColorMesh.from_faces([face],[[260,2,3]])
