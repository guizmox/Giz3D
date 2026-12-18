"""Small synthetic crossings, independent of any game or asset loader."""
import struct
import unittest
import numpy as np
from .elevated import Grid, Lane, Lookup, Span, Support


class ElevatedTests(unittest.TestCase):
    def setUp(self):
        points = [(x,y,z) for x in (-8,8) for z,y in ((8,2),(0,6),(-8,2))]
        self.span = Span.from_vertices(points).translated(10)
        self.support = Support(self.span, half_wheelbase=1, offset=0)
        self.lane = Lane(self.span, Grid(-16,-16,2), Grid(-16,-16,4),
                         clearance=3, padding=1, apron=1)

    def test_profile(self):
        self.assertEqual(self.span, Span(-8,8,(-8,0,8),(12,16,12)))
        np.testing.assert_array_equal(self.span.profile([-12,-1,0,1,13]), [12,15.5,16,15.5,12])
        self.assertEqual(self.support.seats(0), (15.5,0))
        centre,slope = Support(self.span,1,10).seats(4)
        self.assertEqual(slope, -.5)
        self.assertAlmostEqual(centre, 14 + 10*(np.sqrt(1.25)-1))

    def test_masks(self):
        for initial in (False, True):
            blocked = np.full((16,16), initial)
            surface = np.full((8,8), 3, 'u1')
            self.lane.masks(blocked,surface,material=7)
            expected = np.full_like(blocked,initial)
            expected[3:13,4:12] = True
            expected[2:14,6:10] = False
            np.testing.assert_array_equal(blocked,expected)
            expected = np.full_like(surface,3)
            expected[2:7,3:6] = 7
            np.testing.assert_array_equal(surface,expected)

    def test_bounds(self):
        grid = np.zeros((8,8),'u1')
        self.lane.heights(grid, self.support)
        expected = np.zeros_like(grid)
        expected[2:7,3:6] = np.array([13,15,16,15,13])[:,None]
        np.testing.assert_array_equal(grid,expected)

    def test_invalid_span(self):
        with self.assertRaises(ValueError):
            Span.from_vertices([(-2,1,-1),(2,2,-1),(2,3,1)])
        with self.assertRaises(ValueError):
            Lane(self.span,self.lane.fine,self.lane.coarse,8,0,0)
        with self.assertRaises(ValueError):
            Support(self.span,0,4)

    def test_no_negative_wrap_or_partial_write(self):
        blocked = np.zeros((16,16),bool)
        surface = np.zeros((8,8),'u1')
        for fine,coarse in [(Grid(-16,-8,2),self.lane.coarse),
                            (self.lane.fine,Grid(-16,-4,4))]:
            with self.assertRaises(ValueError):
                Lane(self.span,fine,coarse,3,1,1).masks(blocked,surface,7)
            self.assertFalse(blocked.any() or surface.any())

    def test_packed(self):
        lut = Lookup(self.support,-8,6,2)
        words = list(struct.iter_unpack('<BBh',lut.table()))
        self.assertEqual(words,[(12,12,256),(14,14,256),(14,14,256),(16,16,256),
                                (16,16,-256),(14,14,-256),(14,14,-256),(12,12,-256)])
        self.assertIn('add r3,r3,#524288',lut.probe(4096,'test'))
        self.assertIn('lsr #17',lut.probe(4096,'test'))
        self.assertIn('asr #16',lut.probe(4096,'test',chassis=True))
        self.assertIn('cmp r3,#7',lut.probe(4096,'test'))

    def test_encoding_limits(self):
        for span in (self.span.translated(-100),self.span.translated(250),
                     Span(-8,8,(-8,0,8),(0,8,0))):
            with self.assertRaises(ValueError):
                Lookup(Support(span,1,0),-8,6,2).table()
        for start,end,step,base in [(0,9,3,4),(257,260,1,4),(0,257,1,4),
                                    (0,2,1,7),(0,2,1,2**32-4),(0,32768,8,4)]:
            with self.assertRaises(ValueError):
                Lookup(self.support,start,end,step).probe(base,'case')
        with self.assertRaises(ValueError):
            Lookup(self.support,-8,6,2).probe(4,'bad tag')
