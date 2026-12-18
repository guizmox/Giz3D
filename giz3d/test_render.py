"""Synthetic ARM/GLES fixtures. No game modules or game data required."""
import ctypes
import functools
import struct
import unittest
import numpy as np
from .ce_image import Image,link,version_resource,words
from .depth import ONE,Projection,symmetric
from .gles import State
from .illumination import paired_lights
from .atmosphere import Atmosphere,switch
from .arm_passes import save_terrain,begin_terrain,background,end_terrain
from .pacing import Pacing
from .gizmondo import shell_open,vibration_driver

class Recorder:
    def __init__(self):
        self.lines=[]
    def call(self,*args):
        self.lines.append(args)

class RendererTests(unittest.TestCase):
    def test_state_boundaries(self):
        sink=Recorder()
        state=State(sink,alpha=(516,32768),blend=(770,771))
        state.init()
        for _ in range(3):
            state.call('glEnable',1)
            state.call('glAlphaFuncx',516,32768)
            state.call('glBlendFunc',770,771)
        self.assertEqual(len(sink.lines),3)
        sink.lines.append('branch_target:')
        state.call('glEnable',1)
        state.call('glDisable','r9')
        state.call('glEnable',1)
        state.call('glEnable',1)
        state.call('glBlendFunc',770,1)
        state.call('glBlendFunc',770,771)
        self.assertEqual(len(sink.lines),9)
        self.assertFalse(state.additive)
        with self.assertRaises(ValueError):state.call('glAlphaFuncx',516,1)
        with self.assertRaises(ValueError):state.init()

    def test_depth_interval(self):
        sink=Recorder()
        change=Projection(sink.call,lambda:sink.call('restore'))
        change.begin(1024,63500)
        with self.assertRaises(ValueError):change.begin(0,ONE)
        change.end()
        self.assertEqual(sink.lines.count(('restore',)),2)
        self.assertEqual(sink.lines[2],('glTranslatex',0,0,-1012))
        self.assertEqual(sink.lines[3],('glScalex',ONE,ONE,62476))
        self.assertEqual(sink.lines[-1],('glMatrixMode',0x1700))
        with self.assertRaises(ValueError):change.end()
        with self.assertRaises(ValueError):change.begin(199,180)

    def test_lighting(self):
        a=Atmosphere(100,3000,(201,160,40),1)
        b=Atmosphere(20,750,(10,20,30),.8)
        np.testing.assert_array_equal(a.horizon_rgb([2,4,8],np.array([0.,1.])),
                                      [[2,201],[4,160],[8,40]])
        chunks=[]
        sink=Recorder()
        a.init(sink.call,chunks.append,words)
        code=[]
        switch(code.append,sink.call,chunks.append,words,a,b,256,512,2,'example')
        self.assertIn(('glFogx',0xb64,6000<<16),sink.lines)
        self.assertEqual(len(chunks),3)
        data,indices=paired_lights(3,10,5,8,90,25,tail=-8,head=(4,6,(20,30,40)),
                                 cone=(3,4,6),rear=(3,5,(5,6,9)),offset=2)
        self.assertEqual((len(data),indices),(480,36))
        with self.assertRaises(ValueError):Atmosphere(1000,120,(1,1,1),.7)

    def test_intervals(self):
        tune=Pacing(42,44,55,3)
        self.assertIn('rsb r0,r0,#42',tune.wait())
        self.assertIn('cmp r0,#55',tune.feedback(65536))
        with self.assertRaises(ValueError):Pacing(20,40,40,5)
        with self.assertRaises(ValueError):tune.feedback(0,counter=4,mode=4)

    def test_arm_backend(self):
        try:ctypes.CDLL('libLLVM-17.so')
        except OSError:self.skipTest('Optional ARM backend requires LLVM 17')
        from .armv4t import assemble
        code=['.syntax unified','.arm','.text']
        sink=Recorder()
        buffers=[]
        def add(d):
            buffers.append(d)
            return 0x30000+len(buffers)*256
        depth=Projection.dual_arm(code.append,sink.call,add,symmetric(200,100,75),
                                  symmetric(240,120,90),10000*ONE,register='r7',offset=12)
        self.assertEqual(struct.unpack_from('<i',buffers[0],36)[0],240*ONE)
        save_terrain(code.append,32,12)
        begin_terrain(code.append,sink.call,32)
        background(code.append,sink.call,64,96,'sky',depth)
        end_terrain(sink.call)
        code+=['sky:',Pacing(50,56,66,8).feedback(0x20000),Pacing(50,56,66,8).wait(),' bx lr',' .ltorg']
        self.assertGreater(len(assemble('\n'.join(code))),100)
        self.assertNotIn('glDepthRangex',[a[0] for a in sink.lines])
        def generate(img):
            img.emit('.syntax unified\n.arm\n.text\n bx lr')
            def wide(s):return img.add((s+chr(0)).encode('utf-16le'))
            args=(img.emit,img.call,img.add,img.pool,wide)
            saved,events=shell_open(*args,'ExampleMutex','done')
            motor,open_device,close_device,command=vibration_driver(*args)
            open_device()
            command(True)
            close_device()
            img.call('glEnable',2929)
            img.emit('done:\nfail:\n bx lr\n .ltorg')
            return saved,events,motor
        imports={name:i+1 for i,name in enumerate(('CreateMutexW','GetLastError',
                 'RegisterWindowMessageW','CreateFileW','DeviceIoControl','CloseHandle'))}
        resource=functools.partial(version_resource,version=(1,3,7,5),strings={'ProductName':'Example'})
        pe,layout,source,meta=link(generate,imports,limit=0x50000,resource=resource)
        self.assertEqual(pe[:2],b'MZ')
        self.assertEqual(pe[128:132],b'PE\0\0')
        self.assertIn('Example'.encode('utf-16le'),pe)
        self.assertIn(b'glEnable\0',pe)
        self.assertEqual(meta[0],layout['base']+layout['.data']['rva'])
        self.assertGreater(meta[2],meta[1])
        self.assertLessEqual(layout['end'],0x50000)
        with self.assertRaises(ValueError):link(generate,imports,limit=0x12000)
        with self.assertRaises(ValueError):version_resource(0,(0,0,1,-1),{})

if __name__=='__main__':unittest.main()
