"""Portable checks of the paced presentation and offline mesh generators."""
import ctypes
import struct
import unittest

import numpy as np
from .materials import prefilter_periodic
from .pacing import FrameBudget
from .strip_lod import strips


class FrameTests(unittest.TestCase):
    def test_thresholds(self):
        for kw in (dict(target=0),dict(raise_after=256),dict(lower_after=-1),
                   dict(spare=45),dict(spare_total=50),dict(busy=52),
                   dict(late=49),dict(raise_after=1.5)):
            with self.assertRaises(ValueError):
                FrameBudget(**kw)

    def test_assembly(self):
        try:ctypes.CDLL('libLLVM-17.so')
        except OSError:self.skipTest('LLVM 17 required for ARM')
        from .armv4t import assemble
        timing=FrameBudget()
        script=['.syntax unified','.arm','.text']
        for i,base in enumerate((0x20000,0x31000)):
            script.extend([timing.reset(base),timing.before_swap(base),
                           timing.after_swap(base,prefix='frame%d'%i),
                           timing.reset(base,preserve_tier=True)])
        self.assertIn('str r0,[r1,#8]',script[3])
        self.assertNotIn('str r0,[r1,#8]',script[-1])
        self.assertLess(len(assemble('\n'.join(script+[' bx lr',' .ltorg','']))),1024)

    def test_seams(self):
        for count,segs,inc in [(4,32,1),(4,24,1),(4,24,2),(1,8,2)]:
            indices=np.frombuffer(strips(count,segs,inc),'<u2').astype(int)
            expected=[]
            for j in range(count):
                ids=[(segs+1)*2*j+2*k+b for k in range(0,segs+1,inc) for b in (0,1)]
                expected.extend([tuple(ids[k:k+3]) for k in range(len(ids)-2)])
            actual=[tuple(indices[k:k+3]) for k in range(len(indices)-2)]
            self.assertEqual([tri for tri in actual if len(set(tri))==3],expected)
        for args in [(0,1),(2,5,0),(2,5,2),(1,32768)]:
            with self.assertRaises(ValueError):strips(*args)

    def test_periodic(self):
        tile=np.zeros((32,8,4),'u1')
        tile[0,:,:3]=200
        tile[:,:,3]=np.arange(32)[:,None]
        tile[:,1,0]=255
        smooth=prefilter_periodic(tile,v=2.5)
        self.assertTrue(np.all(smooth[:,1,0]==255))
        self.assertTrue(np.array_equal(smooth[:,:,3],tile[:,:,3]))
        self.assertEqual(smooth[-1,0,0],smooth[1,0,0])
        self.assertTrue(0<smooth[0,0,0]<tile[0,0,0])
        self.assertTrue(np.array_equal(prefilter_periodic(tile),tile))
        with self.assertRaises(ValueError):prefilter_periodic(tile,u=-1)
