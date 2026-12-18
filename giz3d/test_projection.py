"""Fixed point headroom and perspective division."""
import struct
import unittest
from .depth import ONE, perspective_q16, symmetric

class PerspectiveTests(unittest.TestCase):
    def test_depth_and_divide(self):
        for shift in (0, 2):
            for lo,hi in [(0,ONE),(ONE,ONE),(0,62500)]:
                data=perspective_q16(symmetric(576,396,297),28000*ONE,
                                     shift=shift,depth=(lo,hi))
                m=[x/ONE for x in struct.unpack('<16i',data)]
                for d,z in ((576,lo),(28000,hi)):
                    w=-d*m[11]
                    self.assertAlmostEqual(m[0]*396*d/576/w,1,delta=.00004)
                    self.assertAlmostEqual(m[5]*297*d/576/w,1,delta=.00004)
                    self.assertAlmostEqual(((-d*m[10]+m[14])/w+1)/2,z/ONE,delta=.00002)
                    if lo==hi: self.assertEqual(-d*m[10]+m[14],w)

    def test_bounds(self):
        lens=symmetric(576,396,297)
        def clip(shift):
            m=struct.unpack('<16i',perspective_q16(lens,28000*ONE,shift=shift))
            return m[0]*1.68*15000/ONE
        self.assertGreater(clip(0),32768)
        self.assertLess(clip(2),32768)
        for opts in [dict(shift=-1),dict(depth=(3,2)),dict(shift=17)]:
            with self.assertRaises(ValueError):
                perspective_q16(lens,28000*ONE,**opts)

    def test_zoom_preserves_depth_and_optical_centre(self):
        lens=(-3*ONE, 5*ONE, -2*ONE, 4*ONE, 6*ONE)
        for shift in (0, 2):
            for depth in ((0, ONE), (ONE, ONE), (100, 62000)):
                def bake(**kw):
                    return perspective_q16(lens, 100*ONE, shift=shift, depth=depth, **kw)
                self.assertEqual(bake(), bake(zoom_q16=ONE))
                base=struct.unpack('<16i', bake())
                for zoom in (ONE//2, 110100, 2*ONE):
                    actual=struct.unpack('<16i', bake(zoom_q16=zoom))
                    for i,value in enumerate(actual):
                        if i in (0,5):
                            self.assertEqual(value, round(base[i]*zoom/ONE))
                        else:
                            self.assertEqual(value, base[i])

    def test_invalid_zoom(self):
        for zoom in (0, -1, True, 1.5, 2**31, 2**31-1, 1):
            with self.assertRaises(ValueError):
                perspective_q16(symmetric(6,3,2), 100*ONE, shift=0 if zoom!=1 else 16,
                                zoom_q16=zoom)
