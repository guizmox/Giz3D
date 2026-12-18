import unittest
import numpy as np
from .panorama import dome_uv


class Panorama(unittest.TestCase):
    def setUp(self):
        t = np.array([-.49,.49,.49,-.49])*2*np.pi
        y = np.array([0,0,.5,.5])
        r = np.sqrt(1-y*y)
        self.dome = np.c_[np.sin(t)*r,y,np.cos(t)*r]
        self.uv = np.c_[y+.01, (.1-t/(2*np.pi))%1]
        self.quad = self.dome.copy()
        self.quad[:2,1] = -.12

    def test_equator_and_angular_seam(self):
        a,b,c,d = out = dome_uv(self.dome,self.uv,self.quad,[[0,1,2,3]])
        self.assertAlmostEqual((.5*a[0]+.12*d[0])/.62,.01)
        self.assertAlmostEqual(np.ptp(out[:,1]),.02)
        np.testing.assert_allclose(out[:,1]%1,self.uv[:,1])

    def test_invalid_groups_and_missing_radius(self):
        for groups in ([],[[0,1,2,3],[1,2,3]],[[0,1,1,3]],[[0,-1,2,3]]):
            with self.assertRaises(ValueError):
                dome_uv(self.dome,self.uv,self.quad,groups)
        with self.assertRaises(ValueError):
            dome_uv(self.dome*0,self.uv,self.quad,[[0,1,2,3]])
