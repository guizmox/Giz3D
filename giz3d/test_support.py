"""Static contact geometry, sampled pose and range guards."""
import math
import unittest
import numpy as np
from .contact import Grid
from .support import Chassis, raster, encode, decode
from .support_arm import transform


class SupportTests(unittest.TestCase):
    def setUp(self):
        self.body=Chassis(12,24,16,50)
        self.grid=Grid(128,96,2,(-128,-96))

    def test_plane(self):
        pose=self.body.pose
        self.assertEqual(pose(0,0,0,0),(0,0,0))
        self.assertEqual(pose(12,4,4,4),(12,0,0))
        self.assertEqual(pose(0,8,8,8),(8,0,0))
        self.assertEqual(pose(*np.array([0,48,48,48],'u1')),(48,0,0))
        a,b=pose(0,0,12,0),pose(0,0,0,12)
        self.assertAlmostEqual(a[0],2.4)
        self.assertEqual(a[:2],b[:2])
        self.assertLess(a[1],0)
        self.assertAlmostEqual(a[2],-b[2])
        self.assertGreater(pose(0,12,0,0)[1],0)
        self.assertEqual(self.body.contacts(math.pi/2),((0,0),(-16,0),(24,12),(24,-12)))

    def test_highest_contact(self):
        raised=Chassis(12,24,16,50,highest=True)
        for point in range(4):
            heights=[0]*4
            heights[point]=48
            self.assertEqual(raised.pose(*heights)[0],48)
            self.assertEqual(raised.pose(*heights)[1:],self.body.pose(*heights)[1:])
        self.assertEqual(raised.pose(0,0,0,0),(0,0,0))
        with self.assertRaises(ValueError):
            Chassis(12,24,16,50,highest=2)

    def test_vertical_high_and_degenerate(self):
        faces=np.array([[[0,0,0],[0,20,0],[0,0,12]],
                        [[0,80,0],[40,80,2],[0,60,8]],[[0,0,0]]*3])
        self.assertFalse(raster(self.grid,self.body,faces,patch=4).any())

    def test_flank(self):
        field=raster(self.grid,self.body,[[[0,0,0],[80,80,0],[0,0,80]]])
        self.assertEqual(field[self.grid.cell(20,8)],20)
        self.assertEqual(field[self.grid.cell(60,8)],0)
        self.assertEqual(field[self.grid.cell(-4,8)],0)

    def test_tile_edges(self):
        field=np.zeros(self.grid.shape,'u1')
        field[32,32]=24
        packed=encode(self.grid,self.body,field)
        np.testing.assert_array_equal(decode(self.grid,packed),field)
        tags=np.frombuffer(packed,'<u2',48).reshape(6,8)>>15
        self.assertEqual(tags[1,1],1)
        self.assertEqual(tags[2,2],1)
        self.assertEqual(tags[-1,-1],0)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Chassis(0,1,1,40)
        with self.assertRaises(ValueError):
            encode(self.grid,self.body,np.full(self.grid.shape,100,'u1'))
        with self.assertRaises(ValueError):
            transform(None,None,None,Grid(48,64,16,(0,0)),self.body)
