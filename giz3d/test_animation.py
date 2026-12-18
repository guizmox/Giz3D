"""Small procedural clips for the standalone package."""
import unittest
import numpy as np
from .animation import (clear_surface,skeleton,deform,sample_loop,pose_bank,scale_bank,reversible,
                        arm_interpolate,arm_actions,arm_envelope,ballistic)
from .particles import burst,mask_table,puff,fragment
from .smooth import spline,segment,samples_ms

class Animations(unittest.TestCase):
    def test_clear_surface(self):
        src=np.array([[[0,1,1],[0,20,1]],[[2,2,1],[2,19,1]]])
        out=clear_surface(src,lambda x,z: x+z,1)
        np.testing.assert_array_equal(out[:,0,1],[3,4])
        np.testing.assert_array_equal(out[:,1],src[:,1])
        np.testing.assert_array_equal(out[:,:,[0,2]],src[:,:,[0,2]])
        with self.assertRaises(ValueError):clear_surface(src,lambda x,z: x[0])
        with self.assertRaises(ValueError):clear_surface(src,lambda x,z: x+np.nan)

    def test_skeleton(self):
        eye=np.eye(4)
        angles=np.zeros((2,3))
        tracks=[(-1,eye,eye,angles,np.array([[0,0,0],[4,0,0]])),
                (0,eye,eye,angles,np.array([[0,0,0],[0,2,0]]))]
        palette=skeleton(tracks,skin=True)
        xyz=np.array([[0.,0.,1.]])
        w=np.array([[.25,.75]])
        p=deform(xyz,w,palette)
        np.testing.assert_allclose(p[0],[[0,0,1],[4,1.5,1]])
        q,n=deform(xyz,w,palette,xyz)
        np.testing.assert_array_equal(q,p)
        np.testing.assert_array_equal(n,xyz)
        with self.assertRaises(ValueError):skeleton(tracks[::-1])

    def test_reversible(self):
        def clip(path):
            q=np.tile(np.eye(4),(1,len(path),1,1))
            q[0,:,0,3]=path
            return q
        a=clip([0,.2,.1,.25,.5,.75,1,1])
        transition=reversible(clip([0]),a,clip([1]),a[:,::-1],np.eye(4)[None],[0],4)
        np.testing.assert_allclose(transition[0,:,0,3],[.125,.375,.625,.875,1])
        with self.assertRaises(ValueError):
            reversible(clip([0]),a,clip([0]),a,np.eye(4)[None],[0],4)

    def test_poses(self):
        mesh=np.arange(18,dtype=float).reshape(2,3,3)
        loop=sample_loop(mesh,4)
        np.testing.assert_allclose(loop[:,1],(mesh[:,0]+mesh[:,1])*.5)
        packed=np.frombuffer(pose_bank(loop,2),'<i2').reshape(4,2,3)
        np.testing.assert_array_equal(packed[2],mesh[:,1]*2)
        with self.assertRaises(ValueError):pose_bank(loop,1e6)
        np.testing.assert_array_equal(np.frombuffer(scale_bank(mesh[:,0],[0,1,2],[1,2]),'<i4').reshape(2,2,3)[1],[[0,1,2],[18,19,20]])

    def test_tracks(self):
        raw=ballistic([[1.,2.,3.]],[(10,-8)],2,[5],[60],[40],3)
        t=np.frombuffer(raw,'<i4').reshape(1,3,1,5)
        np.testing.assert_array_equal(t[0,1,0]/65536,[6,7,-1,30,40])
        code=arm_interpolate(t,'done',6)
        self.assertIn('beq done',code)
        self.assertIn('[r9,#32]',code)
        with self.assertRaises(ValueError):arm_interpolate(t,'done',15)
        self.assertIn('#3072',arm_actions('Action',36,action=0,phase=4,delta=8,output=12))
        self.assertIn('#112',arm_envelope(16,amplitude=0,clock=4,output=8))

    def test_camera(self):
        y=spline([[2.,3.],[6.,5.]],[0,.5,1])
        np.testing.assert_allclose(y,[[2,3],[4,4],[6,5]])
        raw=segment(100,0,lambda t: np.column_stack((t,179+2*t,t,t,t)))
        poses=np.array(list(samples_ms(raw)))/65536
        np.testing.assert_allclose(poses[:,1],179+np.arange(100)*.02,atol=.0011)

    def test_particles(self):
        def bake():
            return burst(seed=42,count=3,steps=8,dt=.03,horizontal=(1,3),
                         vertical=(3,8),gravity=10,rgb=(255,128,0),
                         flash=lambda i,k:(10,20,(25,20,5)))
        self.assertEqual(len(bake()),8*5*4*20)
        self.assertEqual(bake(),bake())
        vb=bytearray()
        puff(vb,0,1,2,4,0,[255]*4,1)
        fragment(vb,[0]*3,0,[255]*4,[0]*2,[(1,0),(0,1),(0,0)])
        self.assertEqual(len(vb),7*20)
        data=[]
        mask_table(lambda raw:data.append(raw) or len(data),1,[1,2])
        self.assertEqual([len(b)//2 for b in data[:-1]],[6,9,12,15])
