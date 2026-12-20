import unittest
from . import GuardAI
from .preview_ce import run


class GuardTests(unittest.TestCase):
    def test_move_cover_hit_restart(self):
        from .templates.tactical import game
        binary,_,_,report=game.compile('GuardTest')
        b=report['game']['address']
        team=b+report['game']['guards']['offset']
        history=[]
        def observe(i,r):
            x=r(team)
            if x>=2**31:
                x-=2**32
            history.append((x/65536,r(b+48)&255,r(b+120),r(team+20)))
        # Fire down the empty lane, then catch the first sentry crossing it.
        run(bytes(binary),115,dt=50,files=report['card'],observe=observe,
            inputs={32:[13],33:[-13],103:[13],104:[-13],112:[17],113:[-17]})
        self.assertEqual(history[10][2],0)
        self.assertTrue(any(row[3] for row in history[11:16]))
        self.assertTrue(all(abs(x+2.2)<.01 and not dead and damage==1
                            for x,dead,damage,_ in history[65:85]))
        self.assertEqual(history[102][1],0)
        self.assertEqual(history[105][1],1)
        self.assertNotEqual(history[105][0],0)
        self.assertEqual(history[105][0],history[110][0])
        self.assertEqual(history[-1],history[0])

    def test_lane_validation(self):
        from .templates.tactical import lanes
        from types import SimpleNamespace
        t=SimpleNamespace(marker=SimpleNamespace(position=(0,0,0)),
                          event='shoot',face_player=True,radius=.5)
        cells=bytearray(256*256)
        with self.assertRaises(ValueError):
            lanes.prepare(bytearray(),cells,256,[t])
        with self.assertRaisesRegex(ValueError,'Overlapping'):
            GuardAI(((-1,1),(-1,1))).prepare(bytearray(),cells,256,[t,t])
        cells[128*256+130]=192
        with self.assertRaisesRegex(ValueError,'solid'):
            GuardAI(((-1,1),)).prepare(bytearray(),cells,256,[t])

    def test_wall_blocks_both_rays(self):
        from .test_game import scene,marker,BoxCollider,Trigger
        game=scene().add(Trigger(marker(-6),.5,'shoot',face_player=True),
                         BoxCollider(-3,-4,3,-3))
        game.guards=GuardAI(((-1,1),))
        binary,_,_,report=game.compile('Wall')
        base=report['game']['address']
        team=base+report['game']['guards']['offset']
        history=[]
        run(bytes(binary),91,dt=50,inputs={1:[13],2:[-13]},
            observe=lambda i,r:history.append((r(base+40),r(team+20),r(team+24),r(team))))
        self.assertFalse(any(any(row[:3]) for row in history))
        self.assertTrue(any(row[3] for row in history))

    def test_only_close_miss_suppresses(self):
        from .test_game import scene,marker,Trigger
        near,other=marker(-4),marker(-8)
        near.position=(.75,1.5,-4)
        other.position=(-3,1.5,-8)
        game=scene().add(Trigger(near,.43,'shoot',face_player=True),
                         Trigger(other,.43,'shoot',face_player=True))
        game.guards=GuardAI(((1.8,.25),(-4,-2)),slopes=(.5,0))
        binary,_,_,report=game.compile('Graze')
        base=report['game']['address']
        team=base+report['game']['guards']['offset']
        history=[]
        run(bytes(binary),6,dt=50,inputs={1:[13],2:[-13]},
            observe=lambda i,r:history.append(tuple(r(team+a) for a in (0,4,24,28,32+24,16))+(r(base+40),)))
        x,goal,aim,z,other_aim,gait,score=history[-1]
        distance=((x-history[0][0])**2+(z-history[0][3])**2)**.5/65536
        self.assertEqual(gait,int(distance*32/1.65))
        self.assertEqual((score,aim,other_aim),(0,0,1))
        self.assertGreater(x,history[0][0])
        self.assertEqual(goal,round(1.8*65536))
        self.assertGreater(z,history[0][3])

    def test_live_body_blocks_then_releases(self):
        from .test_game import scene,marker,Trigger
        game=scene().add(Trigger(marker(-1.25),.43,'shoot',face_player=True))
        game.guards=GuardAI(((0,0),))
        binary,_,_,report=game.compile('Block')
        base=report['game']['address']
        history=[]
        run(bytes(binary),18,dt=50,inputs={1:[38],9:[13],10:[-13]},
            observe=lambda i,r:history.append(((r(base+4)-2**32)/65536,r(base+40))))
        self.assertGreater(history[8][0],-.70)
        self.assertEqual(history[8][1],0)
        self.assertLess(history[-1][0],-1.6)
        self.assertEqual(history[-1][1],1)

    def test_suppressed_guard_selects_hidden_exit(self):
        from .test_game import scene,marker,BoxCollider,Trigger
        actor=marker(-6)
        actor.position=(.75,1.5,-6)
        game=scene().add(Trigger(actor,.43,'shoot',face_player=True),
                         BoxCollider(-2.6,-4,-1.6,-2.5))
        game.guards=GuardAI(((2.1,-4),))
        binary,_,_,report=game.compile('Flank')
        team=report['game']['address']+report['game']['guards']['offset']
        history=[]
        run(bytes(binary),9,dt=50,inputs={1:[13],2:[-13]},
            observe=lambda i,r:history.append(r(team+4)))
        # Cover on the right is exposed from this approach. The left exit
        # has a wall between it and the player.
        self.assertEqual(history[-1],(-4*65536)&0xffffffff)

    def test_hold_fire_behind_teammate(self):
        from .test_game import scene,marker,Trigger
        game=scene().add(Trigger(marker(-4),.43,'shoot',face_player=True),
                         Trigger(marker(-9),.43,'shoot',face_player=True))
        game.guards=GuardAI(((0,0),(0,0)),cooldown=30)
        binary,_,_,report=game.compile('Ally')
        base=report['game']['address']
        rear=base+report['game']['guards']['offset']+32
        history=[]
        run(bytes(binary),98,dt=50,inputs={29:[13],30:[-13]},
            observe=lambda i,r:history.append((r(base+40),r(rear+24),r(rear+20))))
        self.assertFalse(any(aim or flash for _,aim,flash in history[:29]))
        self.assertEqual(history[-1][0],1)
        self.assertTrue(any(flash for _,_,flash in history[30:]))

    def test_diagonal_recovery_alternates_exits(self):
        from .test_game import scene,marker,Trigger
        game=scene().add(Trigger(marker(-6),.43,'shoot',face_player=True))
        game.guards=GuardAI(((-1,1),),slopes=(.5,),pressure=(0,))
        binary,_,_,report=game.compile('Patrol')
        team=report['game']['address']+report['game']['guards']['offset']
        goals=[]
        def observe(i,r):
            goal=r(team+4)
            if not goals or goals[-1]!=goal:
                goals.append(goal)
        run(bytes(binary),166,dt=50,observe=observe)
        self.assertEqual(goals[:5],[0,2**32-65536,65536,2**32-65536,0])
