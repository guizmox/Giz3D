"""Public API and native simulation regressions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .game import (Game, Character, Vehicle, Track, Mesh, Object3D,
                   FirstPersonCamera, ChaseCamera, Trigger, BoxCollider)
from .preview_ce import run


def scene(actor=None):
    if actor is None:
        actor = Character()
    camera = ChaseCamera if isinstance(actor, Vehicle) else FirstPersonCamera
    return Game().add(Track.box((48,.2,48), (35,80,40), position=(0,-.1,0)),
                      actor, camera(actor))


def marker(z):
    return Object3D.box((1,1,1), (255,20,20), position=(0,1.5,z))


def replay(game, keys, frames=6, dt=50):
    binary, _, _, report = game.compile('Test')
    base = report['game']['address']
    states = []

    def observe(i, rd):
        states.append(tuple(rd(base+offset) for offset in (0,4,8,12,40)))

    run(bytes(binary), frames, dt=dt, inputs=keys, observe=observe)
    return states


class GameTests(unittest.TestCase):
    def test_obj(self):
        with TemporaryDirectory() as d:
            obj = Path(d)/'floor.obj'
            obj.write_text('v 0 0 0\nv 1 0 0\nv 1 0 1\nv 0 0 1\nf -4/1 -3/2 -2/3 -1/4\n')
            mesh = Track.load(obj, scale=2).mesh
            self.assertEqual(mesh.triangles.shape, (2,3,3))
            self.assertEqual(mesh.triangles.max(), 2)
            obj.write_text('v 0 0 0\nf 0 1 2\n')
            with self.assertRaises(ValueError):
                Mesh.load(obj)

    def test_clock(self):
        states = [replay(scene(), {1:[38,39]}, 1000//dt+1, dt)[-1]
                  for dt in (20,50,100)]
        self.assertNotEqual(states[0][0], 0)
        self.assertEqual(len(set(states)), 1)

    def test_pause(self):
        self.assertEqual(replay(scene(), {1:[38]}, 2, 600)[1][1], 0)

    def test_fire(self):
        g = scene().add(*(Trigger(marker(z), event='shoot') for z in (-4,-8)))
        states = replay(g, {1:[13],2:[13],3:[-13],4:[13],5:[17]})
        self.assertEqual([s[-1] for s in states], [0,1,1,1,2,0])

    def test_wall(self):
        wall = marker(-2)
        wall.solid = True
        g = scene().add(wall, Trigger(marker(-5), event='shoot'))
        last = replay(g, {1:[38],12:[13]}, 20)[-1]
        self.assertEqual(last[-1], 0)
        self.assertTrue(0 < 2**32-last[1] <= 1.5*65536)

    def test_vehicle(self):
        car = Vehicle.box((1,1,2), (20,50,200), max_speed=180,
                          acceleration=80, radius=.25)
        g = scene(car).add(Trigger(marker(-3)), BoxCollider(-5,-7,5,-6.99))
        last = replay(g, {1:[13]}, 30)[-1]
        self.assertEqual(last[-1], 1)
        self.assertTrue(4*65536 < 2**32-last[1] < 7*65536)

    def test_overlap(self):
        with self.assertRaises(ValueError):
            scene().add(Trigger(marker(-4)), Trigger(marker(-4))).compile('Test')

    def test_bad_spawn(self):
        with self.assertRaises(ValueError):
            scene().add(BoxCollider(-1,-1,1,1)).compile('Test')

    def test_camera(self):
        with self.assertRaises(ValueError):
            Game().add(Character(), FirstPersonCamera(Character())).compile('Test')

    def test_duplicate(self):
        actor = Character()
        with self.assertRaises(ValueError):
            scene(actor).add(actor)
