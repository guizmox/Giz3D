import unittest
from .game_arm import _map
from .game import Vehicle, BoxCollider
from .preview_ce import run


class ArenaTests(unittest.TestCase):
    def test_coarse_cells(self):
        car=Vehicle(None,radius=2.15)
        grid=_map([BoxCollider(36.5,-39,37.5,39)],[],car,None,256,coarse=True)
        self.assertEqual(len(grid),65536)
        self.assertFalse(grid[128*256+195]&128)
        self.assertTrue(grid[128*256+196]&128)
        self.assertTrue(grid[128*256+201]&64)

    def test_shoulder_and_cover(self):
        from .templates.tactical import game
        binary,_,_,report=game.compile('Patrol')
        meta=report['game']
        base=meta['address']
        agent=base+meta['guards']['offset']
        pose=base+game.motion.aim_offset
        hist=[]
        run(bytes(binary),58,dt=50,files=report['card'],inputs={3:[9,27],31:[-9,-27]},
            observe=lambda i,rd:hist.append((rd(pose),rd(agent+28))))
        self.assertTrue(0<hist[3][0]<hist[20][0]<=65536)
        self.assertLess(hist[-1][0],32)
        self.assertGreater(hist[0][1]-hist[50][1],3*65536)
