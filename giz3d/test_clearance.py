"""Contract checks for the optional height layer."""
import unittest
import numpy as np
from .contact import Grid
from .clearance import Clearance,pack,unpack
from .clearance_arm import airborne
from .contact_arm import CollisionArm


class TestClearance(unittest.TestCase):
    def test_roundtrip(self):
        field = np.random.default_rng(42).integers(0,256,(64,128),dtype='u1')
        field[16:32] = field[32:48]
        np.testing.assert_array_equal(field, unpack(pack(field),field.shape))

    def test_overlap(self):
        floor = Clearance(Grid(64,64,2,(0,0)))
        floor.add([(32,8),(32,64)],None,line=True)
        floor.add([(16,32),(48,32)],72.2,line=True)
        field = floor.expand(4)
        self.assertEqual(field[16,16],255)
        self.assertEqual(field[17,11],73)
        self.assertEqual(field[18,11],0)

    def test_repeated_tiles(self):
        field = np.full((128,128),97,dtype='u1')
        self.assertLess(len(pack(field)),256)
        np.testing.assert_array_equal(unpack(pack(field),field.shape),field)

    def test_grid_contract(self):
        with self.assertRaises(ValueError):
            Clearance(Grid(17,32,1,(0,0)))
        with self.assertRaises(ValueError):
            pack(np.zeros((16,16),dtype=float))

    def test_emitter(self):
        probe = CollisionArm(Grid(64,32,8,(0,0)),(0,0),12,16,20,16)
        program = airborne(probe,512,8192,24,31,'freeMove',prefix='bike')
        self.assertIn('bikeStep:',program)
        self.assertIn('b freeMove',program)
        with self.assertRaises(ValueError):
            airborne(probe,512,8192,24,256,'freeMove')

    def test_landing_buffer(self):
        floor = Clearance(Grid(64,64,1,(0,0)))
        for x,h in [(10,171),(30,180),(50,None)]:
            floor.add([(x,4),(x,40)],h,line=True)
        field = floor.flight_field(6,2,180)
        np.testing.assert_array_equal(field>0,floor.expand(6)>0)
        self.assertEqual(list(field[16,[11,14,34,54]]),[171,1,180,255])
        with self.assertRaises(ValueError):
            floor.flight_field(4,6,180)

    def test_contact_arc(self):
        from .clearance import contact_arc
        arc = bytes([0,24,94,180,165,20,0])
        self.assertEqual(contact_arc(arc,0,16),arc)
        self.assertEqual(list(contact_arc(arc,1,16)),[0,40,110,180,180,36,0])
        with self.assertRaises(ValueError):
            contact_arc(arc,-1,16)
