"""Fixed-step iris data and ARM emission contracts."""
import struct
import unittest
from .iris_arm import Iris


class IrisTests(unittest.TestCase):
    def test_mask(self):
        iris=Iris(32)
        coords=iris.coords(.375,.28125,.1)
        self.assertEqual(len(coords),33*32)
        self.assertEqual(coords[:128],bytes(128))
        start=struct.unpack_from('<8i',coords,32*32)
        self.assertEqual(start,(8192,14336,57344,14336,8192,51200,57344,51200))
        self.assertLess(struct.unpack_from('<i',coords,16*32)[0],0)
        calls=[]
        iris.upload(lambda *v:calls.append(v),len,17,8,bytes([255])*64)
        self.assertEqual(calls[-1][-3:],(6406,5121,64))
        self.assertEqual([x[-1] for x in calls[3:5]],[33071]*2)

    def test_guards(self):
        for slot,steps in [(1,32),(0,0),(-8,8),(4096,2),(4,3),(8,64.0)]:
            with self.assertRaises(ValueError):
                Iris(slot,steps)
        iris=Iris(4,64)
        with self.assertRaises(ValueError):
            iris.coords(0,.5,.1)
        with self.assertRaises(ValueError):
            iris.upload(None,None,0,8,bytes(64))
