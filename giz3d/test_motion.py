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
        if isinstance(game.motion,DriveMotion):
            base=info['motion']['offset']
            for field,off in (('yaw_rate',0),('slip',40),('bank',44),('grade',48)):
                row[field]=read(base+off)
        states.append(row)
    run(bytes(binary),n,dt=dt,inputs=events,observe=record)
    return states


def car():
    g=scene(Vehicle(Mesh.box((1,1,2),(80,90,100))))
    g.motion=DriveMotion()
    return g


class MotionTests(unittest.TestCase):
    def test_enter_uses_live_position_after_motion(self):
        from . import Character, Object3D, Trigger
        start=(3,0,8)
        for actor,motion,key in (
            (Vehicle(Mesh.box((1,1,2),(80,90,100)),position=start),DriveMotion(),13),
            (Character(position=start),WalkMotion(),38)):
            with self.subTest(motion=type(motion).__name__):
                game=scene(actor)
                game.motion=motion
                # The origin is a decoy. Hit only the start and the next gate.
                for pos in ((0,0,0),start,(3,0,6)):
                    marker=Object3D.box((.5,.5,.5),(95,120,165),position=pos)
                    game.add(Trigger(marker,.5,'enter'))
                rows=trace(game,{3:[key]},22)
                self.assertEqual((rows[2]['count'],rows[2]['flags']),(1,0x100))
                self.assertEqual((rows[-1]['count'],rows[-1]['flags']),(2,0x10100))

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


class InertiaTests(unittest.TestCase):
    def test_mass_response(self):
        def hit(mass):
            g=car()
            g.contacts=PathContacts(([(0,-8,0,0)]*2,),distance=3.35,masses=(mass,))
            rows=trace(g,{1:[13]},36)
            return next(r for r in rows if r['timer'])
        light,heavy=hit(1270),hit(1840)
        self.assertEqual(light['strength'],heavy['strength'])
        self.assertGreater(light['speed'],heavy['speed'])

    def test_arms_and_head(self):
        def samples(bob):
            g=scene()
            g.motion=WalkMotion(head_bob=bob)
            binary,_,_,report=g.compile('Walking')
            state=report['game']['address']+report['game']['motion']['offset']
            frames=[]
            def read(i,r):
                frames.append(tuple((r(state+o)+2**31)%2**32-2**31 for o in (0,8,40)))
            run(bytes(binary),45,dt=50,inputs={1:[38,39],12:[-38,-39]},observe=read)
            return frames
        moving=samples(.18)
        self.assertTrue(any(r[2] for r in moving))
        self.assertFalse(any(r[2] for r in samples(0)))
        self.assertGreater(moving[1][0],moving[1][1])
        self.assertGreater(moving[13][1],moving[13][0])
        self.assertLess(abs(moving[-1][1]),40)

    def test_tuning_limits(self):
        from . import Spring
        with self.assertRaises(ValueError):Spring(0,200,30)
        with self.assertRaises(ValueError):Spring(2,40000,5)
        with self.assertRaises(ValueError):DriveMotion(mass=0)
        with self.assertRaises(ValueError):WalkMotion(head_bob=-1)


class LoadTransferTests(unittest.TestCase):
    def test_walking_thrust_and_braking(self):
        rows=trace(scene_with_walk(),{1:[38],15:[-38,40]},34)
        self.assertEqual(rows[1]['speed'],5*round(13*65536/10000))
        self.assertEqual(rows[14]['speed']-rows[15]['speed'],5*round(18*65536/10000))
        self.assertLess(rows[-1]['speed'],0)
        self.assertLess(abs(rows[-1]['speed']),rows[14]['speed']*.8)
        with self.assertRaises(ValueError):WalkMotion(acceleration=0)
        with self.assertRaises(ValueError):WalkMotion(braking=0)

    def test_speed_reduces_steering_lock(self):
        def turn(frame):
            g=scene(Vehicle(Mesh.box((1,1,2),(80,90,100)),position=(0,0,45),
                            grip=.58,turn_rate=91))
            g.motion=DriveMotion()
            return trace(g,{1:[13],frame:[39]},frame+6)[-1]
        slow,fast=turn(16),turn(60)
        self.assertGreater(fast['speed'],slow['speed']*2)
        self.assertLess(fast['yaw_rate'],slow['yaw_rate']*.7)
        self.assertGreater(abs(fast['slip']),abs(slow['slip']))

    def test_cross_slope(self):
        from .grade import Grade
        def tilt(heading):
            g=scene(Vehicle(Mesh.box((1,1,2),(80,90,100)),yaw=heading))
            g.motion=DriveMotion()
            g.grade=Grade([(-5,-1),(5,1)])
            return trace(g,{},2)[-1]
        right,left,down=tilt(90),tilt(270),tilt(0)
        self.assertAlmostEqual(right['bank']/65536,11.31,delta=.1)
        self.assertEqual(right['bank'],-left['bank'])
        self.assertEqual(right['grade'],0)
        self.assertEqual(down['bank'],0)
        self.assertLess(down['grade'],0)
