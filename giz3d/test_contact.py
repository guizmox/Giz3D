"""Asset-free contact, navigation, fixed-point and ARM code generation checks."""
import unittest
from dataclasses import replace
import numpy as np
from .contact import (Grid,Raster,polyline_distance,corridor,longest_edge,
                      route,slide,swept_clear,assign_contacts,refine_contact)
from .contact_arm import CollisionArm,bits,segment_box
from .kinetics import TickScale


class Contacts(unittest.TestCase):
    def test_local_cell_edges(self):
        g=Grid(8,8,1)
        for u in (.8,7.8):
            r,c,*_=g.local(u,u,0,0)
            self.assertEqual((r.item(),c.item()),g.cell(u,u))
        for u in (-8,25):
            self.assertEqual(g.local(u,0,0,1)[0].size,0)

    def test_claims_require_free_path(self):
        floor=np.ones((5,5),np.uint8)
        z,x=np.indices(floor.shape,dtype=np.int16)
        blocked=np.zeros_like(floor)
        blocked[:,2]=1
        def claim(seed):
            return assign_contacts(floor,blocked,seed,floor*0,[(4,2)],x,z,0)[1]
        self.assertFalse(claim((2,0)).any())
        with self.assertRaises(ValueError):claim((2,2))
        with self.assertRaises(ValueError):claim((-1,0))
        blocked[0,2]=0
        self.assertEqual(claim((2,0))[2,4],1)

    def test_terrain_edge_coverage(self):
        from .spatial import terrain_indices
        for h,w in ((9,9),(8,9),(9,8),(8,8),(2,2)):
            z,x=np.indices((h,w))
            grid=np.stack((x,x*0,z),axis=-1)
            idx,lo,hi,near,far=terrain_indices(grid,2,20,30)
            for distance in (10,25):
                active=(near<distance)&(distance<=far)
                pts=grid.reshape(-1,3)[idx[active]][:,:,[0,2]]
                self.assertEqual(pts[:,:,0].max(),w-1)
                self.assertEqual(pts[:,:,1].max(),h-1)
                area=np.abs(np.linalg.det(pts[:,1:]-pts[:,:1])).sum()/2
                self.assertAlmostEqual(area,(h-1)*(w-1))

    def test_packed(self):
        g=Grid(10,4,8,(-40,-16))
        mask=np.zeros(g.shape,bool)
        mask[0,[0,7,9]]=True
        self.assertEqual(g.pack(mask),bytes((129,2))+bytes(6))
        np.testing.assert_array_equal(g.unpack(g.pack(mask)),mask)
        self.assertEqual(g.cell(-41,-1),(1,-1))
        r,c,u,v=g.local(-36,-12,90,1)
        self.assertTrue((r>=0).all() and (c>=0).all())
        np.testing.assert_allclose(u,-r*8,atol=1e-8)
        np.testing.assert_allclose(v,c*8,atol=1e-8)

    def test_raster(self):
        g=Grid(32,32,1)
        r=Raster(g)
        tri=np.array([[0.,0.,0.],[8.,8.,0.],[8.,8.,8.]])
        self.assertTrue(np.isinf(r.clearance()).all())
        r.polygon(tri,cutoff=4)
        self.assertEqual(r.clearance()[0,0],4)
        self.assertEqual(r.clearance()[2,6],0)
        edge,length=longest_edge(tri)
        self.assertAlmostEqual(length,np.sqrt(128))
        r.line(edge)
        r.disc(20,20,2)
        self.assertEqual(r.clearance()[0,0],0)
        self.assertEqual(r.clearance()[20,20],0)
        self.assertEqual(polyline_distance(5,3,[(0,0),(0,0),(10,0)]),3)
        self.assertTrue(corridor(5,3,[(0,0),(10,0)],3,3,6))
        self.assertFalse(corridor(5,3,[(0,0),(10,0)],2,3,6))

    def test_sweep(self):
        mask=np.zeros((8,16),bool)
        mask[2,8]=True
        clear=lambda a,b:swept_clear(mask,a,b)
        self.assertFalse(clear((2,6),(2,9)))
        self.assertFalse(clear((2,9),(2,6)))
        self.assertFalse(clear((4,5),(-1,5)))
        self.assertEqual(slide((1,6),(4,9),clear),(1,9))
        mask[1,8]=True
        self.assertEqual(slide((1,6),(4,9),clear),(4,6))
        mask[2,6]=True
        self.assertEqual(slide((1,6),(4,9),clear),(1,6))

    def test_path(self):
        ok=np.ones((5,6),bool)
        ok[0,1]=ok[1,0]=False
        self.assertEqual(route(ok,(0,0),(4,5)),[])
        self.assertEqual(route(ok,(1,0),(2,2)),[])
        self.assertEqual(route(ok,(0,0),(4,5),corner_cut=True)[-1],(4,5))
        ok[:,1]=True
        path=route(ok,(0,0),(4,5))
        self.assertEqual(path[0],(0,0))
        self.assertTrue(all(swept_clear(~ok,a,b) for a,b in zip(path,path[1:])))

    def test_claims(self):
        g=Grid(24,24,1)
        coarse=np.ones((6,6),np.uint8)
        y,x=np.indices(coarse.shape)*4
        blocked=np.zeros_like(coarse,bool)
        blocked[2,2]=True
        lab,owners=assign_contacts(coarse,blocked,(0,0),coarse*0,[(8,8)],x,y,4)
        self.assertEqual(owners.sum(),1)
        self.assertEqual(owners[2,2],0)
        free=np.ones(g.shape,bool)
        free[8,8]=False
        self.assertEqual(refine_contact(g,4,free,lab>0,owners,2,8,8,3,4),1)
        self.assertEqual(owners[2,2],2)
        self.assertEqual(owners.sum(),3)
        self.assertIsNone(refine_contact(g,4,free,lab>0,owners,2,8,8,3,4))

    def test_asm(self):
        arm=CollisionArm(Grid(64,32,8,(-256,-128)),(-128,-64),16,20,24,48)
        self.assertEqual(bits(),bytes((1,2,4,8,16,32,64,128)))
        self.assertIn('blt sweepBox',arm.guard(128,256))
        self.assertIn('asr #19',arm.object_probe(128,256,'end'))
        self.assertIn('add r9,r9,#8',arm.sweep(128,256))
        self.assertIn('b retry',arm.slide({'retryProbe':'retry'}))
        with self.assertRaises(ValueError):arm.slide({'retryProbe':'commitMove'})
        with self.assertRaises(ValueError):replace(arm,max_displacement=57)
        with self.assertRaises(ValueError):replace(arm,grid=Grid(48,32,8))

    def test_segment_box(self):
        # Different extents expose swapped axes. A segment that only
        # touches a face or a corner must take the miss branch.
        code=segment_box(3,7,'outside')
        for start,end,radius in [('r0','r3',3),('r12','lr',7)]:
            self.assertIn(f'cmp {start},#{radius}\n cmpge {end},#{radius}\n bge outside',code)
            self.assertIn(f'cmn {start},#{radius}\n cmnle {end},#{radius}\n ble outside',code)
        # Projection on the segment normal is 7*abs(dx) + 3*abs(dz).
        self.assertIn('mov lr,#7\n mul r0,lr,r0\n mov lr,#3\n mla lr,r12,lr,r0',code)
        self.assertIn('cmpge r3,lr\n bge outside',code)

    def test_segment_extents(self):
        # 16320 fits a rotated ARM immediate, 257 does not.
        self.assertIn('cmp r12,#16320',segment_box(1,16320,'outside'))
        for bad in (0,-1,257,16384,3.5,True):
            for pair in [(bad,7),(3,bad)]:
                with self.assertRaises(ValueError):
                    segment_box(*pair,'outside')

    def test_units(self):
        scale=TickScale(.020)
        self.assertEqual(scale.speed(50),256)
        self.assertEqual(scale.acceleration(2500),256)
        self.assertEqual(scale.turn(180),655)
        self.assertEqual(scale.loss(.25,50,8),64)
        self.assertEqual(scale.split(50,13),(3,3))
        self.assertEqual(scale.split(1000,13,80),(4,13))
        with self.assertRaises(ValueError):TickScale(0)
