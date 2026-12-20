"""Regression cases for spatial search, rollover and directional movement."""
import unittest
import numpy as np
from .game import Vehicle, BoxCollider
from .game_arm import _map, _share_rows
from .navigation import PatrolGraph
from .preview_ce import run


class NativeTests(unittest.TestCase):
    def test_all_arena_cells(self):
        from .templates.derby import game,car
        walls=[o for o in game.scene.objects if isinstance(o,BoxCollider)]
        raw=_map(walls,[],car,None,256,coarse=True)
        data,shared=_share_rows(raw)
        self.assertTrue(shared)
        self.assertEqual(len(data),2304)
        self.assertEqual(raw,b''.join(data[256+y*256:512+y*256] for y in data[:256]))
        unique=b''.join(bytes([i])*256 for i in range(256))
        self.assertEqual(_share_rows(unique),(unique,False))

    def test_graph_edges(self):
        cells=np.zeros((256,256),'u1')
        cells[124:132,127:129]=192
        anchors=((-2,0),(2,0),(3,0))
        with self.assertRaisesRegex(ValueError,'Disconnected'):
            PatrolGraph().bake(anchors,cells,3)
        data,_=PatrolGraph(((0,3),)).bake(anchors,cells,3)
        self.assertEqual(data[0],8)
        self.assertTrue(data[16]&8)
        self.assertFalse(data[16]&1)

    def test_detour_strafe_and_reset(self):
        from .templates.tactical import game
        binary,_,_,report=game.compile('Patrol')
        meta=report['game']
        s=meta['address']
        guard=s+meta['guards']['offset']
        hist=[]
        def sample(i,rd):
            def value(address):
                return ((rd(address)+2**31)%2**32-2**31)/65536
            hist.append((value(guard),value(guard+28),value(s),value(s+8)))
        run(bytes(binary),99,dt=50,files=report['card'],observe=sample,
            inputs={70:[27],84:[-27],96:[17],97:[-17]})
        # The crate cuts the straight line. Turn right first to reach left cover.
        self.assertGreater(hist[30][0],1)
        self.assertAlmostEqual(hist[66][0],-2.2,places=2)
        self.assertLess(hist[66][1],7)
        self.assertGreater(hist[84][2],1)
        self.assertEqual(hist[84][3],0)
        self.assertEqual(hist[0],hist[-1])

    def test_roof_hit_and_reset(self):
        from .templates.derby import game
        binary,_,_,report=game.compile('Impact')
        meta=report['game']
        s=meta['address']
        slot=s+meta['drivers']['roll'][3]
        hist=[]
        run(bytes(binary),154,dt=50,files=report['card'],inputs={1:[13],19:[37],23:[-13],43:[13],59:[-37],68:[37,-13],89:[13],144:[-37,-13],151:[17],152:[-17]},
            observe=lambda i,rd:hist.append((abs((rd(slot)+2**31)%2**32-2**31),
                                             rd(slot+4),rd(s+40))))
        self.assertIn(1,[row[0] for row in hist])
        self.assertEqual(hist[60][1],0)
        self.assertEqual(hist[118][:2],(1,1))
        self.assertEqual(hist[149][:2],(0,1))
        self.assertEqual(hist[-1],(0,0,0))
