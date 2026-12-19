"""Public motion API in standalone scenes with no demo imports."""
import unittest
from . import DriveMotion, WalkMotion, Vehicle, Mesh, PathContacts
from .test_game import scene
from .preview_ce import run


def trace(game,events,n,dt=50):
    binary,_,_,report=game.compile('Dynamics')
    info=report['game']
    states=[]
    def record(i,rd):
        def read(off):
            return (rd(info['address']+off)+2**31)%2**32-2**31
        row={key:read(off) for key,off in info['fields'].items()}
        row.update({key:read(off) for key,off in info.get('contacts',{}).items()})
        states.append(row)
    run(bytes(binary),n,dt=dt,inputs=events,observe=record)
    return states


def car():
    g=scene(Vehicle(Mesh.box((1,1,2),(80,90,100))))
    g.motion=DriveMotion()
    return g


class MotionTests(unittest.TestCase):
    def test_pedals(self):
        rows=trace(car(),{1:[13],12:[-13],17:[13],23:[-13,40]},60)
        v=[s['speed'] for s in rows]
        self.assertTrue(0<v[1]<v[11] and 0<v[16]<v[11] and v[22]>v[16])
        self.assertGreater(v[22]-v[23],v[11]-v[12])
        self.assertIn(0,v[23:])
        self.assertLess(v[-1],0)
        self.assertFalse(any(s['heading'] for s in rows))

    def test_slide_and_turn(self):
        rows=trace(car(),{1:[13],20:[39],28:[-39]},38)
        self.assertTrue(0<rows[20]['heading']<rows[27]['heading']<rows[29]['heading'])
        self.assertGreater(rows[27]['dx'],0)
        self.assertLess(rows[27]['dz'],0)

    def test_walking(self):
        rows=trace(scene_with_walk(),{1:[38,37],10:[-38,-37]},32)
        self.assertTrue(0<rows[1]['speed']<rows[9]['speed'])
        self.assertGreater(rows[9]['heading'],rows[10]['heading'])
        self.assertEqual(rows[-1]['speed'],0)

    def test_simulation_cadence(self):
        for g,key in ((scene_with_walk(),38),(car(),13)):
            a=trace(g,{1:[key,39]},21,50)
            b=trace(g,{1:[key,39]},26,40)
            for field in ('x','z','heading','speed'):
                self.assertEqual(a[-1][field],b[-1][field])

    def test_contact_and_recovery(self):
        game=car()
        game.contacts=PathContacts(([(0,-4,0,0)]*2,),distance=2)
        rows=trace(game,{1:[13],17:[-13]},50)
        self.assertTrue(any(r['timer'] and r['strength'] for r in rows))
        self.assertEqual(rows[-1]['timer'],0)

    def test_configuration(self):
        with self.assertRaises(ValueError):DriveMotion(radius=0)
        with self.assertRaises(ValueError):WalkMotion(stride=0)
        g=scene()
        g.motion=DriveMotion()
        with self.assertRaises(ValueError):g.compile('Bad')
        g=car()
        g.contacts=PathContacts(([(0,0,0,0)]*3,))
        with self.assertRaises(ValueError):g.compile('Bad')


def scene_with_walk():
    g=scene()
    g.motion=WalkMotion()
    return g
