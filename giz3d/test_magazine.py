import unittest
from . import Magazine, Trigger
from .preview_ce import run
from .test_game import scene,marker


class MagazineTests(unittest.TestCase):
    def run_trigger(self,buttons,frames,dt=50):
        game=scene().add(Trigger(marker(-6),.5,'shoot'))
        game.magazine=Magazine()
        binary,_,_,report=game.compile('Trigger')
        meta=report['game']
        state=meta['address']
        field=meta['magazine']
        history=[]
        run(bytes(binary),frames,dt=dt,inputs=buttons,observe=lambda i,r:history.append(
            (r(state+field['rounds']),r(state+field['delay']),r(state+40))))
        return history

    def test_press_and_release(self):
        rows=self.run_trigger({1:[13,-13],2:[13,-13],5:[13],6:[-13],9:[17],10:[-17]},12)
        self.assertEqual(rows[1],(19,10,1))
        self.assertEqual(rows[4],(19,0,1))
        self.assertEqual(rows[8],(18,0,1))
        self.assertEqual(rows[-1],(20,0,0))

    def test_hold_reload_resume(self):
        rows=self.run_trigger({1:[13],72:[-13]},77)
        self.assertEqual(rows[39],(0,160,1))
        self.assertEqual(rows[70],(0,5,1))
        self.assertEqual(rows[71],(19,10,1))
        self.assertEqual(rows[-1],(19,0,1))

    def test_cadence_20_and_25_fps(self):
        for dt in (40,50):
            rows=self.run_trigger({1:[13]},1000//dt+2,dt=dt)
            self.assertEqual(rows[-1],(9,10,1))

    def test_reject_invalid(self):
        with self.assertRaises(ValueError):
            Magazine(capacity=0)
        with self.assertRaises(ValueError):
            Magazine(interval=9)
        game=scene()
        game.magazine=Magazine()
        with self.assertRaisesRegex(ValueError,'shoot'):
            game.compile('Invalid')
