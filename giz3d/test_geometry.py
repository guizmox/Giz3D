"""Procedural meshes only, no game assets or shared state."""
import unittest
import numpy as np
from .geometry import cuboid,components,revolve
from .vertex_layout import ordered
from .weld import remap_vertices,weld_stream
from .rigid_batch import merge
from .rigid_static import rest_stream
from .native_lod import levels
from .lod_family import Frame,LayeredLOD
from .forest_lod import foliage
from .distance_lod import DetailSet
from .fieldmesh import page_mesh
from .impostor import cards
from .horizon import underlay

class Geometry(unittest.TestCase):
    def test_weld(self):
        v=np.array([[1,2,3,0],[1,2,3,0],[2,2,3,0]],'<i2')
        ids=remap_vertices(v,np.array([2,3,3]))
        self.assertEqual(ids.tolist(),[0,1,2])
        reordered,remap,idx=ordered(v.tobytes(),8,[(1,[1,2])],[(0,2)],ids)
        self.assertEqual(idx[1],idx[0]+1)
        np.testing.assert_array_equal(np.frombuffer(reordered,'<i2').reshape(3,4)[remap],v)
        vb,ib=weld_stream(v,np.array([0,1,2],'<u2'),8)
        self.assertEqual(len(vb),16)
        self.assertEqual(np.frombuffer(ib,'<u2').tolist(),[0,0,1])
        _,joined=merge([(vb,ib),(vb,ib)],8)
        self.assertEqual(np.frombuffer(joined,'<u2').tolist(),[0,0,1,2,2,3])

    def test_rigid(self):
        v,f=cuboid((-2,-4,-1),(2,4,1))
        a,b,c=(v[:,:3].astype(float)/65536)[np.reshape(f,(-1,3))].transpose(1,0,2)
        self.assertTrue(((np.cross(b-a,c-a)*a).sum(axis=1)>0).all())
        t=np.zeros((1,2,5),'<i4')
        t[0,1,0]=10*65536
        _,p,a,i,_=rest_stream(v,f,t)
        self.assertEqual((len(p[0]),len(a),len(i)),(48*6,48*12,72*2))
        verts,idx=[],[]
        revolve((verts,idx),[(2,0,(1,1,1,1)),(2,4,(1,1,1,1))],8)
        self.assertEqual((len(verts),len(idx)),(16,48))

    def test_lod(self):
        x=np.array([[0,0,0],[12,0,0],[0,12,1],[40,0,0],[41,0,0],[40,1,0]],float)
        f=np.arange(6).reshape(2,3)
        self.assertEqual(len(list(components(x,f))),2)
        self.assertEqual(list(levels(x,f,[2]))[0][1].tolist(),[True,False])
        frame=Frame.enclose((0,0,0),x,x,(50,150))
        tree=LayeredLOD(frame,3,f,x,(0,0,0))
        tree.detail(4,[f,f[:0]],x,(0,0,0))
        self.assertEqual(len(tree.streams),2)
        self.assertEqual(len(foliage(f,x)),3)
        blocks=[]
        detail=DetailSet()
        detail.add(0,3,x[:,[0,2]],f,f[:1],50,150,20,lambda b:blocks.append(b) or 4)
        self.assertEqual(detail.states,[36])

    def test_preserve_near(self):
        # A short upright edge, a neighbouring face on another UV seam
        # and a separate, unprotected copy of the upright.
        x=np.array([[0,0,0],[0,2,0],[12,0,0],
                    [0,2,0],[0,0,0],[0,0,12],
                    [40,0,0],[40,2,0],[52,0,0]],float)
        f=np.arange(9).reshape(3,3)
        ordinary=list(levels(x,f,[3,5,8]))
        revised=list(levels(x,f,[3,5,8],preserve_near=[True,False,False]))
        self.assertEqual(ordinary[0][1].tolist(),[False,False,False])
        self.assertEqual(revised[0][1].tolist(),[True,True,False])
        np.testing.assert_array_equal(revised[0][0][:6],x[:6])
        for normal,protected in zip(ordinary[1:],revised[1:]):
            for a,b in zip(normal,protected):
                np.testing.assert_array_equal(a,b)
        for mask in ([True],[0,0,1]):
            with self.assertRaises(ValueError):
                list(levels(x,f,[3],preserve_near=mask))

    def test_prevent_foldover(self):
        # A short edge links a thin triangle to a larger one. Collapsing
        # it pulls the thin apex through the base, reversing its normal.
        x=np.array([[0,0,0],[100,0,0],[50,2,0],
                    [50,-2,0],[10,-50,0],[80,-50,0]],float)
        f=np.array([[0,1,2],[2,3,4],[3,4,5]])
        ordinary=list(levels(x,f,[5,10]))
        revised=list(levels(x,f,[5,10],prevent_foldover=True))
        self.assertEqual(ordinary[0][0][2,1],-2)
        self.assertEqual(ordinary[0][1].tolist(),[True,False,True])
        np.testing.assert_array_equal(revised[0][0],x)
        self.assertTrue(revised[0][1].all())
        for a,b in zip(ordinary[1],revised[1]):
            np.testing.assert_array_equal(a,b)

    def test_terrain(self):
        z,x=np.indices((5,5))
        grid=np.stack([x,z*0,z,x,z],axis=2)
        v,r,p=page_mesh(grid,np.array([[0,1,5],[2,3,7]]),4,(2,1),2,8,2,32)
        self.assertEqual(len(v),6)
        self.assertEqual(p,[(4,-2,-2),(5,14,-2)])
        self.assertEqual(len(r),2)
        v,f=underlay(np.zeros((8,8)),(0,0),1,25,4)
        self.assertTrue(np.all(v[:,1]==1))

    def test_crossed_cards(self):
        atlas=np.zeros((40,32,4),'u1')
        p=np.array([[[0.,0.,0.],[8.,0.,0.],[4.,20.,0.]]])
        v,uv,f=cards(atlas,[(p,np.zeros((1,3,2)),[255]*4)],np.array([4.,0.,0.]),5,0,tile_size=(32,40))
        self.assertTrue(atlas.max()==255 and uv.min()>0 and uv.max()<1 and len(f)==4)
