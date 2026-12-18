"""Small synthetic cutout and contact grids. No game assets needed."""
import unittest
import numpy as np
from .contact import Grid
from .shoreline import surface,projected_cover,sparse_offsets
from .atlas import RegionAtlas


class TestShoreline(unittest.TestCase):
    def test_alignment(self):
        points=np.array([[0,10,0],[64,10,0],[64,10,64],[0,10,64]])
        faces=np.array([[0,1,2],[0,2,3]])
        land=points.copy()
        land[:,0]=np.where(land[:,0]==0,-8,32)
        land[:,2]=np.where(land[:,2]==0,-8,72)
        tile,uv=surface((32,32),points,land[faces],np.full((4,4,4),255,'u1'),
                        deep=[80,80,80],bank=[80,80,80],width=9,period=40)
        atlas=RegionAtlas((64,64))
        atlas.insert('test',tile,(32,0,32,32))
        grid=Grid(19,19,4,(-4,-4))
        cover=projected_cover(grid,points,faces,atlas.image,atlas.coords('test',uv))
        self.assertFalse(cover[:,:9].any())
        self.assertTrue(cover[1:-1,10:-1].all())
        self.assertFalse(cover[[0,-1]].any() or cover[:,[0,-1]].any())
        rgb=np.array(tile)[16,:,:3]
        self.assertLess(float(rgb[17].mean()),float(rgb[24].mean()))

    def test_tiles(self):
        allowed=np.ones((8,16),bool)
        wet=np.zeros((16,32),bool)
        self.assertEqual(sparse_offsets(wet,allowed,3),bytes(2))
        wet[7,9]=wet[7,25]=True
        data=sparse_offsets(wet,allowed,3)
        self.assertEqual(data[:2],b'\1\1')
        self.assertEqual(len(data),66)
        table=np.frombuffer(data,'u1',64,2).reshape(8,8)
        self.assertEqual(table[3,4],0x88)
        self.assertEqual(table[3,3],0x8a)
        self.assertEqual(table[4,4],0x68)
        self.assertEqual(table[1,4],0)
        allowed[:,:8]=False
        self.assertEqual(sparse_offsets(wet,allowed,3)[:2],b'\0\1')
        for q,a,r in [(wet,allowed,8),(wet[:8],allowed,3),(wet[:12],allowed[:6],1)]:
            with self.assertRaises(ValueError):sparse_offsets(q,a,r)


if __name__=='__main__':unittest.main()
