"""Contract checks for the optional supported landing emitter."""
import unittest
from .contact import Grid
from .contact_arm import CollisionArm
from .landing import SupportedLanding


def vehicle(**overrides):
    options = dict(offset=64, remaining=3, extra=4, max_pitch=15, prefix='bike')
    return SupportedLanding([10,22,30,40,30,18,0], **(options | overrides))


class LandingTests(unittest.TestCase):
    def test_timing(self):
        flight = vehicle()
        self.assertEqual((flight.launch,flight.stationary,flight.fork),(11,0,7))
        self.assertEqual(flight.contacts[:5],bytes([0,2,2,2,2]))
        self.assertEqual(flight.heights[flight.fork],30)
        self.assertEqual(flight.tail[:2],bytes(2))
        self.assertEqual(flight.tail[-2:],bytes([30,1]))
        self.assertEqual(len(flight.tail),16)
        self.assertTrue(all(0 < angle <= 15 for angle in flight.tail[3::2]))

    def test_stationary_and_resampling(self):
        flight = SupportedLanding([2,4,8,7,0],[3,5,0],offset=12,
                                  remaining=2,extra=12,max_pitch=8)
        self.assertEqual(flight.stationary,20)
        self.assertEqual(flight.heights[flight.launch:],bytes([0,3,5,0]))
        self.assertEqual(flight.tail[-2:],bytes([4,1]))
        self.assertEqual(max(flight.tail[1::2]),8)

    def test_generation(self):
        flight = vehicle()
        probe = CollisionArm(Grid(64,32,8,(0,0)),(0,0),12,16,20,16)
        tables = []
        def add(data):
            tables.append(data)
            return 4096*len(tables)
        self.assertIn('bikeDone:',flight.tick(add))
        code = flight.guard(probe,512,add,128,1024,names={'testSurface':'road'})
        self.assertIn(' b road',code)
        self.assertIn('strbeq lr,[r8,#66]',code)
        self.assertEqual(tables,[flight.heights,flight.tail,flight.contacts])
        calls = []
        flight.shadow(calls.append,lambda: calls.append('shadow'))
        flight.transform(calls.append,lambda name,*args: calls.append(name))
        self.assertEqual(calls[1],'shadow')
        self.assertEqual([x for x in calls if x.startswith('gl')],['glTranslatex','glRotatex'])

    def test_invalid_profiles(self):
        for bad in (dict(offset=3),dict(extra=0),dict(extra=250),dict(remaining=6),
                    dict(max_pitch=0),dict(prefix='bad!'),dict(still=[2,1])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                vehicle(**bad)
