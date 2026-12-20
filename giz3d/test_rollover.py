"""Controlled impacts on the generated ARM code, on level ground."""
import math
import unittest
from .test_motion import car
from .drivers import ArenaDrivers
from .preview_ce import run


class Strike(ArenaDrivers):
    def prepare(self,start,grid_size,grade=None):
        import struct
        super().prepare(start,grid_size,grade)
        yaw=math.radians(self.spawns[0][2])
        speed=round(self.velocity*65536/100)
        record=len(start)-(144 if self.roll_threshold else 80)
        if self.corner_damage:record-=32
        struct.pack_into('<iii',start,record+12,speed,
                         round(speed*math.sin(yaw)),round(-speed*math.cos(yaw)))


def strike(speed,yaw=90):
    g=car()
    t=math.radians(yaw)
    g.contacts=Strike(((-3*math.sin(t),-1+3*math.cos(t),yaw),),
                      limit=10,roll_threshold=55000)
    object.__setattr__(g.contacts,'velocity',speed)
    binary,_,_,report=g.compile('Strike')
    meta=report['game']
    slot=meta['address']+meta['drivers']['roll'][0]
    rows=[]
    def record(i,rd):
        rows.append(tuple((rd(slot+j)+2**31)%2**32-2**31 for j in range(0,64,4)))
    run(bytes(binary),251,dt=20,observe=record)
    return rows


class BodyTests(unittest.TestCase):
    def test_corner_selection(self):
        for yaw,expected in [(90,(1,0)),(-90,(0,1)),(180,(1,1))]:
            t=math.radians(yaw)
            game=car()
            game.contacts=Strike(((-3*math.sin(t),-1+3*math.cos(t),yaw),),
                                 limit=10,corner_damage=True)
            object.__setattr__(game.contacts,'velocity',16)
            binary,_,_,report=game.compile('Corner')
            meta=report['game']
            slot=meta['address']+meta['drivers']['corners'][0]
            rows=[]
            run(bytes(binary),2,dt=20,observe=lambda i,rd:rows.append(
                tuple(rd(slot+j) for j in range(0,16,4))))
            self.assertEqual(rows[1],expected+(0,0))

    def test_strike_direction_and_speed(self):
        def launch(speed,angle):
            return strike(speed,angle)[1]
        self.assertFalse(launch(13,90)[0])
        self.assertFalse(launch(20,180)[0])
        side=launch(20,90)
        mirrored=launch(20,-90)
        self.assertGreater(side[8],launch(16,90)[8])
        self.assertAlmostEqual(side[8],-mirrored[8],delta=8)
        diagonal=launch(20,135)
        self.assertGreater(abs(diagonal[6]),abs(side[6]))
        self.assertLess(abs(diagonal[8]),abs(side[8]))
        self.assertTrue(all(diagonal[6:9]))

    def test_ground_and_assist(self):
        for angle,roof in ((135,1),(90,0)):
            rows=strike(20,angle)
            self.assertEqual(rows[-1][:2],(0,roof))
            for row in rows:
                if row[0]:
                    self.assertLess(abs(math.hypot(*row[2:6])-16384),80)
                    self.assertGreaterEqual(row[9],3000)
                if row[1]:
                    self.assertTrue(any(r[15]<=-704 for r in rows))
            if roof:
                self.assertTrue(any(row[0]==2 for row in rows))
            if not roof:
                self.assertFalse(any(row[0]==2 for row in rows))
