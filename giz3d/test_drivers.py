"""Native pursuit and pair contacts without demo rendering dependencies."""
import unittest
from . import ArenaDrivers
from .test_motion import car
from .preview_ce import run


def trace(spawns,inputs,frames,dt=50,limit=20,grade=None):
    game=car()
    game.grade=grade
    game.contacts=ArenaDrivers(spawns,limit=limit)
    binary,_,_,report=game.compile('Ring')
    info=report['game']
    address=info['address']
    contacts=info['contacts']
    d=info['drivers']
    rows=[]
    def record(i,r):
        def read(off):
            return (r(address+off)+2**31)%2**32-2**31
        row=[read(0),read(4),read(contacts['timer']),read(contacts['strength'])]
        for k in range(d['count']):
            base=d['offset']+k*d['stride']
            row.append(tuple(read(base+o) for o in (0,4,8,12,28,56,60,64,68,72)))
        rows.append(row)
    run(bytes(binary),frames,dt=dt,inputs=inputs,observe=record)
    return rows


class DriverTests(unittest.TestCase):
    def test_octagon_and_knockout(self):
        for config in (ArenaDrivers(((18,18,0),),limit=20,octagon=True),
                       ArenaDrivers(((0,2,0),),knockout=256)):
            with self.assertRaises(ValueError):
                config.prepare(bytearray(),512)
        game=car()
        game.contacts=ArenaDrivers(((12,12,225),),limit=18,octagon=True)
        binary,_,_,report=game.compile("Corner")
        info=report["game"]
        pos=[]
        def sample(i,rd):
            def value(j):
                return ((rd(info["address"]+j)+2**31)%2**32-2**31)/65536
            pos.append(abs(value(0))+abs(value(4)))
        run(bytes(binary),65,dt=50,inputs={1:[13,39],12:[-39]},observe=sample)
        self.assertAlmostEqual(max(pos),18*2**.5,places=3)

    def test_intercept_and_restart(self):
        rows=trace(((0,-14,180),),{85:[17],86:[-17]},87)
        hit=next(i for i,row in enumerate(rows) if row[2])
        self.assertGreater(rows[hit][3],4096)
        self.assertGreater(rows[hit][4][5],0)
        self.assertTrue(any(row[4][3]<0 for row in rows[hit:85]))
        self.assertGreater(rows[hit+4][1],0)
        self.assertEqual(rows[85],rows[0])

    def test_player_input_changes_rival_course(self):
        spawns=((12,-16,220),)
        a=trace(spawns,{1:[13,37]},32)
        b=trace(spawns,{1:[13,39]},32)
        self.assertNotEqual(a[-1][4][2],b[-1][4][2])
        self.assertNotEqual(a[-1][4][0],b[-1][4][0])

    def test_equal_sim_time(self):
        spawns=((-9,9,25),(5,-10,160))
        self.assertEqual(trace(spawns,{},21)[-1],trace(spawns,{},26,40)[-1])

    def test_rivals_collide_and_obey_bounds(self):
        rows=trace(((-2.8,-7,90),(2.8,-7,270)),{},35,limit=8)
        self.assertTrue(any(a[4] and b[4] for *_,a,b in rows))
        self.assertFalse(any(row[2] for row in rows))
        self.assertTrue(all(abs(p)<=8*65536 for row in rows
                            for actor in row[4:] for p in actor[:2]))

    def test_crest_and_settle(self):
        from .grade import Grade
        road=Grade([(-20,0),(-13,0),(-10,1.05),(-6,0),(20,0)])
        rows=trace(((0,-19,180),),{},65,grade=road)
        gap=[row[4][7]-row[4][9] for row in rows]
        self.assertGreater(max(gap),.1*64*65536)
        self.assertGreaterEqual(min(gap),0)
        self.assertIn(0,gap[gap.index(max(gap))+1:])

    def test_bad_configuration(self):
        for config in (ArenaDrivers(()),ArenaDrivers(((25,0,90),)),
                       ArenaDrivers(((3,4,45),),masses=(0,))):
            with self.assertRaises(ValueError):
                config.prepare(bytearray(),256)
