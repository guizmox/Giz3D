"""Integration checks with the compiled Cold Relay code and a raw key stream."""
import unittest
from .motion import WalkMotion
from .preview_ce import run


class Walk47Tests(unittest.TestCase):
    def test_bad_buttons(self):
        for opts in (dict(strafe_keys=(16,16)),dict(stance_keys=(-1,32)),
                     dict(strafe_key=16,strafe_keys=(16,18)),dict(strafe_keys=(9,27),stance_keys=(9,32))):
            with self.assertRaises(ValueError):
                WalkMotion(**opts)

    def test_stance_and_pad(self):
        from .templates.tactical import game
        binary,_,_,report=game.compile('Keys')
        info=report['game']
        s=info['address']
        m=info['motion']
        stance=m['stance']
        log=[]
        def sample(i,rd):
            def read(off):
                return (rd(s+off)+2**31)%2**32-2**31
            log.append((read(0),read(8),read(stance),read(stance+12),read(244)))
        run(bytes(binary),110,dt=50,files=report['card'],observe=sample,
            inputs={1:[9],10:[-9,27],20:[-27,160],41:[-160,32],
                    60:[-32,9,27],75:[-9,-27],86:[27,16,39],
                    97:[-27,-16,-39],100:[162],101:[-162]})
        self.assertEqual(len(log),110)
        self.assertLess(log[9][0],-40000)
        self.assertGreater(log[19][0],log[12][0])
        self.assertFalse(any(row[1] for row in log[:80]))
        self.assertTrue(34000<max(row[2] for row in log[:41])<37000)
        self.assertTrue(all(row[2]==0 for row in log[34:41]))
        self.assertEqual(log[58][3],38912)
        self.assertGreater(log[70][4],65000)
        self.assertGreater(log[91][0],log[86][0])
        self.assertGreater(log[91][1],0)
        self.assertGreater(log[91][2],30000)
        self.assertEqual(log[100][:5],log[0][:5])
