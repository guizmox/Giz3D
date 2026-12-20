import json
from pathlib import Path
import tempfile
import unittest
from . import gcr
from .grade import Grade
from .scene import build
from .project import export
from .soundtrack import Soundtrack
from .preview_ce import run


class ReviewTests(unittest.TestCase):
    def test_identity(self):
        with tempfile.TemporaryDirectory() as d:
            config=Path(d)/'profile.json'
            cfg=dict(gcr.defaults('Night Scene'),publisher='Example Studio',
                     product='GZGA200040',strict_identity=True,save_title='Night')
            config.write_text(json.dumps(cfg))
            result=build('Other',lambda *args:None,profile=config)
            self.assertIn('Example Studio'.encode('utf-16le'),result[0])
            self.assertIn('Night Scene'.encode('utf-16le'),result[0])
            self.assertTrue(any('FlashPair' in msg for msg in result[3]['gcr']['warnings']))
            with self.assertRaises(ValueError):
                export(d,'Example',result,product='OTHER')
            changed=bytearray(result[0])
            changed[changed.index('Example Studio'.encode('utf-16le'))]=0
            with self.assertRaises(ValueError):
                gcr.inspect(result[3]['gcr'],changed,*result[1:3])
            for bad in (dict(version=[0,2,True,0]),dict(product='BAD'),dict(typo=1),
                        dict(publisher=''),dict(publisher='Independent'),dict(save_title='../a')):
                config.write_text(json.dumps(dict(cfg,**bad)))
                with self.assertRaises(ValueError):
                    gcr.preflight('Demo','Publisher',(0,1,1,0),config)

    def test_audio_grade(self):
        with self.assertRaises(ValueError):Soundtrack(bytes(7))
        with self.assertRaises(ValueError):Grade([(0,3),(-1,1)])
        grade=Grade([(-5,0),(5,2)])
        self.assertAlmostEqual(grade.height(0),1)
        self.assertLess(grade.slope(0),0)

    def test_power_and_restart(self):
        from .templates.tactical import game
        binary,_,_,report=game.compile('Patrol')
        addr=report['game']['address']
        history=[]
        audio=[]
        result=run(bytes(binary),10,dt=50,files=report["card"],inputs={1:[13],2:[-13],6:[17],7:[-17]},
                   keys={4:122},observe=lambda i,r:history.append(r(addr+40)),audio=audio.append)
        self.assertIn(1,history)
        self.assertEqual(history[-1],0)
        self.assertTrue(result['shell'] and audio)

    def test_guard_drops_once(self):
        from .templates.tactical import game
        binary,_,_,report=game.compile('Patrol')
        addr=report['game']['address']
        history=[]
        run(bytes(binary),30,dt=50,files=report["card"],inputs={1:[13],2:[-13],17:[39],22:[-39],26:[17],27:[-17]},
            observe=lambda i,r:history.append(tuple(r(addr+j) for j in (40,112,160,164))))
        self.assertEqual(history[25][0],1)
        self.assertGreater(history[25][1]-history[25][2],60)
        self.assertGreater(history[2][2],0)
        self.assertEqual(history[2][2:],history[25][2:])
        self.assertEqual(history[26][2:],history[0][2:])
        self.assertEqual(history[-1][2],0)

    def test_impact_recovery(self):
        from .templates.derby import game
        binary,_,_,report=game.compile('Oval')
        addr=report['game']['address']
        fields=report['game']['contacts']
        kick=fields['kick']
        history=[]
        events={1:[13],19:[37],23:[-13],43:[13],59:[-37],68:[37,-13],89:[13],144:[-37,-13]}
        run(bytes(binary),146,dt=50,files=report["card"],inputs=events,
            observe=lambda i,r:history.append(tuple(r(addr+j) for j in (40,fields['timer'],kick,kick+4))))
        hit=next(i for i,row in enumerate(history) if row[0])
        self.assertGreater(history[hit][1],0)
        self.assertTrue(any(history[hit][2:]))
        # A pursuing opponent can score several distinct contacts on this route.
        self.assertTrue(any(row[1:]==(0,0,0) for row in history[hit+1:]))
        self.assertGreaterEqual(history[-1][0],1)

    def test_six_falls_and_result(self):
        from copy import deepcopy
        from .templates.tactical import game,Raid

        class SixHits(Raid):
            # Stress the draw path by starting one new fall every frame.
            def tick(self,image,grid,triggers):
                super().tick(image,grid,triggers)
                image.emit(""" ldr r0,[r8,#112]
 ldr r1,[r8,#40]
 cmp r1,#6
 bge hitsDone
 add r2,r1,r1,lsl #2
 cmp r0,r2
 ble hitsDone
 add r2,r1,#48
 mov r3,#1
 strb r3,[r8,r2]
 add r1,r1,#1
 str r1,[r8,#40]
hitsDone:""")

        level=deepcopy(game)
        level.extension=SixHits()
        level.extension.lights=game.extension.lights
        binary,_,_,report=level.compile('Six')
        addr=report['game']['address']
        history=[]
        totals=[0]*26
        def draw(i,mode,n):
            totals[i]+=n//3 if mode==4 else n-2
        run(bytes(binary),26,dt=50,files=report["card"],draw_stats=draw,
            observe=lambda i,r:history.append(tuple(r(addr+j) for j in (40,124,112,200))))
        self.assertEqual(history[6][:2],(6,0))
        self.assertEqual(history[-1][:2],(6,1))
        self.assertGreaterEqual(history[-1][2]-history[-1][3],60)
        self.assertLessEqual(max(totals),3800)
        self.assertGreaterEqual(totals[-1],totals[0])

    def test_downhill_burst_stops_at_floor(self):
        from .templates.tactical import game
        binary,_,_,report=game.compile('Slope')
        addr=report['game']['address']
        history=[]
        run(bytes(binary),10,dt=50,files=report['card'],inputs={1:[13],7:[-13]},
            observe=lambda i,r:history.append((r(addr+40),r(addr+132),r(addr+156))))
        self.assertEqual(history[1][0],1)
        self.assertEqual(history[3][1],25)
        self.assertLess(history[3][2],4*65536)
        self.assertEqual(history[-1][0],1)
