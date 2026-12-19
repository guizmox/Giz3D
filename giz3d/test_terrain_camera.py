import unittest
import numpy as np
from .terrain_camera import ChaseLens, bake, sample_grid
from .terrain_arm import ByteField, arm_probes
from .scene import ColorMesh

class CameraTests(unittest.TestCase):
    def setUp(self):
        self.spec=bake(ChaseLens(80,16,6,12,.75,.55,10,42,clearance=4),1,5,3,8)

    def test_triangles(self):
        h=np.array([[0,10],[20,40]],'u1')
        np.testing.assert_allclose(sample_grid(h,np.array([1,3,-2,99]),np.array([1,3,0,9]),4,2),[15,55,0,80])

    def test_orientation(self):
        g=np.zeros((32,32),'u1')
        self.assertFalse(self.spec.mask(g,8).any())
        g[:12]=70
        sample=lambda x,z:sample_grid(g,x,z,8,1)
        self.assertGreater(self.spec.minimum(128,128,0,1,sample),0)
        self.assertEqual(self.spec.minimum(128,128,0,-1,sample),0)
        self.assertTrue(self.spec.mask(g,8)[16,2]&1)

    def test_layout(self):
        data=[]
        def add(block):
            data.append(block)
            return 0x10000+sum(map(len,data[:-1]))
        field=ByteField(32,32,8,1,32)
        arm=arm_probes(add,field,self.spec,np.zeros((32,32),'u1'),label='Hill')
        self.assertIn('HillStart',arm)
        self.assertEqual(list(map(len,data)),[128,9*256,24*8,8])
        with self.assertRaises(ValueError): ByteField(32,32,8,1,16)
        with self.assertRaises(ValueError): arm_probes(add,field,self.spec,np.zeros((32,8),'u1'))

    def test_native_inclusive_edges_and_flat_lift(self):
        from .terrain_camera import ProbeSet
        from .scene import build
        from .preview_ce import run
        field=ByteField(8,4,4,1,8)
        grid=np.zeros((4,8),'u1')
        grid[-1,-1]=80
        spec=ProbeSet(np.array([[-2,2,0]],'<i2'),np.arange(256,dtype='u1')[None,:],1)
        low=bake(ChaseLens(80,16,-16,12,.75,.55,0,42,clearance=4),1,5,3,8)
        flat=np.zeros_like(grid)
        inputs=[(25,9),(26,10),(27,11),(28,12),(27,16),(40,30),(-4,-3)]
        addresses=[]
        def draw(image,call,context):
            output=image.add(bytes(8))
            addresses.append(output)
            samples=image.add(np.asarray(inputs,'<i4').tobytes())
            image.emit(f' sub sp,sp,#24\n mov r9,#0\n mov r10,#65536')
            for name,terrain,probes,offset in [('Edge',grid,spec,0),('Flat',flat,low,4)]:
                image.emit(f''' ldr r1, ={samples}
 add r1,r1,r8,lsl #3
 ldr r0,[r1]
 ldr r2,[r1,#4]
 ldr r1, ={image.add(terrain.tobytes())}''')
                image.emit(arm_probes(image.add,field,probes,terrain,label=name))
                image.emit(f' ldr r1, ={output+offset}\n str r0,[r1]')
            image.emit(' add r8,r8,#1\n add sp,sp,#24')
            context.draw(image,call)
        def setup(image,call):
            image.emit(' mov r8,#0')
            return ColorMesh.from_faces([[(0,0,-500),(5,0,-500),(0,5,-500)]],[[1,2,3]])
        binary=build('Edges',draw,setup=setup)[0]
        results=[]
        run(bytes(binary),len(inputs),observe=lambda i,r:results.append(
            (r(addresses[-1])/65536,r(addresses[-1]+4)/65536)))
        expected=[(spec.minimum(x,z,0,1,lambda u,v:sample_grid(grid,u,v,4,1)),
                   low.minimum(x,z,0,1,lambda u,v:sample_grid(flat,u,v,4,1)))
                  for x,z in inputs]
        self.assertEqual(expected[1],(40.,9.))
        self.assertEqual(results,expected)

    def test_indexed_mesh(self):
        face=[[0,0,0],[1,0,0],[1,1,1]]
        a=ColorMesh.from_faces([face,face],[[1,2,3]]*2)
        b=ColorMesh.from_faces([face,face],[[1,2,3],[2,2,3]])
        self.assertEqual((len(a.vertices),len(a.indices),len(b.vertices)),(36,12,72))
        with self.assertRaises(ValueError): ColorMesh.from_faces([face],[[260,2,3]])
