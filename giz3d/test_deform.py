"""Check the pose data and the generated ARM code, including restart."""
import unittest
from .deform import stages,draw_staged
from .scene import build,ColorMesh
from .preview_ce import run


class StageTests(unittest.TestCase):
    def setUp(self):
        self.mesh=ColorMesh.from_faces([[(0,0,-1),(0,2,0),(2,0,1)]],[(25,41,97)])
        self.rows=stages(self.mesh,(lambda p:p+(0,0,4),lambda p:p+(0,0,-3)))

    def test_positions_only(self):
        self.assertEqual(len(self.rows),24)
        with self.assertRaises(ValueError):
            stages(self.mesh,(lambda p:p,lambda p:p+32768))

    def test_restore_and_isolation(self):
        locations=[]
        def draw(image,call,context):
            field=image.add(bytes(8))
            image.emit(f""" ldr r8, ={field}
 ldr r0,[r8]
 add r0,r0,#1
 and r0,r0,#3
 str r0,[r8]""")
            locations.clear()
            for off in (0,4):
                locations.append(image.add(b''))
                draw_staged(image,call,self.mesh,[(off,self.rows)])
        exe,*_=build('Fold',draw)
        actual=[]
        def read(i,r):
            actual.append(tuple((r(v+4)&65535) for v in locations))
        run(bytes(exe),4,observe=read)
        self.assertEqual(actual,[(3,65535),(65532,65535),(65532,65535),(65535,65535)])

    def test_overlapping_stages(self):
        with self.assertRaisesRegex(ValueError,'overlapping'):
            build('Overlap',lambda i,c,_:draw_staged(i,c,self.mesh,
                                                    [(0,self.rows),(4,self.rows)]))
