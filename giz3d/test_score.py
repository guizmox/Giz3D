"""Offline demo audio stays within the original ARM mixer and bank budgets."""
import unittest
import numpy as np
from .soundtrack import BLOCK
from .templates.score import compose


class ScoreTests(unittest.TestCase):
    def test_mix_and_seams(self):
        for derby,blocks in ((False,477),(True,430)):
            tracks=compose(derby).tracks
            self.assertEqual(tracks,compose(derby).tracks)
            self.assertEqual(sum(map(len,tracks.values())),blocks*BLOCK)
            for name,data in tracks.items():
                with self.subTest(track=name):
                    self.assertEqual(len(data)%BLOCK,0)
                    a=np.frombuffer(data,'u1').astype(float)-128
                    self.assertLess(abs(a.mean()),1)
                    self.assertGreater(a.std(),15)
                    self.assertLess(np.abs(a).max(),127)
                    self.assertLessEqual(max(abs(a[0]),abs(a[-1])),2)

    def test_hit_preserves_shot(self):
        # The hit cue replaces the shot in the single effect channel.
        sounds=compose().tracks
        self.assertEqual(sounds['shot'][:BLOCK],sounds['hit'][:BLOCK])
        self.assertNotEqual(sounds['shot'][BLOCK:],sounds['hit'][BLOCK:])

    def test_motor_changes_at_next_block_without_cutting_crash(self):
        from .scene import build,ColorMesh
        from .preview_ce import run
        sound=compose(True)
        names=('idle','pull','fast')
        for k in names:
            a=np.frombuffer(sound.tracks[k],'u1').reshape(-1,BLOCK)
            self.assertTrue((a[:,[0,-1]]==128).all())

        def setup(image,call):
            image.sound=sound
            sound.start(image)
            return image.add(bytes(4))

        def draw(image,call,frame):
            # Select idle, pull, trigger a crash, then select fast while the
            # one-shot is active. The motor must resume at the new speed.
            image.emit(f""" ldr r1, ={frame}
 ldr r0,[r1]
 add r2,r0,#1
 str r2,[r1]
 cmp r0,#2
 bne noCrash""")
            sound.cue(image,'crash')
            image.emit(""" mov r0,#1
noCrash:
 cmp r0,#2
 movgt r0,#2""")
            sound.idle_voice(image,names)
            sound.pump(image)
            ColorMesh.from_faces([((0,0,0),(1,0,0),(0,1,0))],[(0,0,0)]).draw(image,call)

        binary,*_=build('Motor',draw,setup=setup)
        trace=[]
        run(bytes(binary),20,dt=50,observe=lambda i,r:trace.append(r(sound.base+16)))
        self.assertEqual(trace[:4],[sound.data[k][1] for k in ('idle','pull','crash','crash')])
        self.assertEqual(trace[-1],sound.data['fast'][1])
