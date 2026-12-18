"""Sprite tail packing and animation tests. No game assets required."""
import math
import struct
import unittest
from .particle_tail import Sprite, bake


class ParticleTailTests(unittest.TestCase):
    def test_motion_spin_fade(self):
        p = Sprite(0, (20,-10,0), 2, 0, math.pi, (1,1,1,1))
        data = bake([p], life=1, frames=2, color_rate=(0,-1,0,0))
        self.assertEqual(len(data), 32)
        self.assertEqual(struct.unpack_from('<3b',data), (-2,2,0))
        self.assertEqual(struct.unpack_from('<3b',data,16), (8,-7,0))
        self.assertEqual(tuple(data[28:]), (255,128,255,128))

    def test_expiry(self):
        def sample(t):
            return Sprite(t, (0,0,0), 3, 0, 0, (0,0,1,1))
        data = bake([sample(0), sample(.3)], life=.4, frames=4)
        self.assertEqual(len(data), 4*2*16)
        self.assertEqual(data[31], 64)
        for frame in (1,2,3):
            offset = frame*32
            self.assertGreater(data[offset+15], 0)
            self.assertEqual(data[offset+16:offset+32], bytes(16))

    def test_invalid_packet(self):
        for age, speed in ((-1,0),(1,0),(0,600)):
            with self.assertRaises(ValueError):
                bake([Sprite(age, (speed,0,0), 1, 0, 0, (1,1,1,1))],life=1,frames=4)
