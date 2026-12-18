import ctypes
import struct
import unittest
import numpy as np
from .loading import geometry,Progress
from .ce_image import Image

class LoadingTests(unittest.TestCase):
    def test_mask_and_steps(self):
        a,b = geometry(np.array([[255,0,86,85],[255,255,255,0]],'u1'))
        self.assertEqual(len(a),3*24)
        self.assertEqual(len(b),17*24)
        self.assertEqual(struct.unpack_from('<hh',a),(-2,-23))
        for i in range(17):
            x,y,right,_ = struct.unpack_from('<4h',b,i*24)
            self.assertEqual((x,y,right),(-80,-30,-80+10*i))

    def test_limits(self):
        valid=np.array([[100]],'u1')
        for bad in [np.zeros((2,2),'u1'),np.ones(8),np.zeros((1,1,1),'u1')]:
            with self.assertRaises(ValueError):geometry(bad)
        for kw in [dict(y=239),dict(bar_width=319),dict(steps=0),dict(steps=256)]:
            with self.assertRaises(ValueError):geometry(valid,**kw)

    def test_shared_body(self):
        img=Image(65536,65536,{'Sleep':1})
        img.emit('.syntax unified\n.arm\n.text')
        bar=Progress(img,img.call,np.array([[255]],'u1'))
        n=len(img.data)
        for step in (0,4,8,12,16,None):bar.show(step)
        self.assertEqual(img.calls['eglSwapBuffers'],1)
        self.assertEqual(img.calls['glDrawArrays'],3)
        self.assertEqual(len(img.data),n)
        for invalid in (-1,17,0.5):
            with self.assertRaises(ValueError):bar.show(invalid)
        img.emit('fail:\n bx lr')
        img.pool()
        img.bind()
        try:ctypes.CDLL('libLLVM-17.so')
        except OSError:self.skipTest('Optional ARM backend requires LLVM 17')
        from .armv4t import assemble
        self.assertGreater(len(assemble('\n'.join(img.lines))),160)
