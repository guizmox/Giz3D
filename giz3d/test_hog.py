"""Replay a native image with only its public card files available."""
from pathlib import Path
import tempfile
import unittest
from .test_game import scene
from .project import create
from .preview_ce import run
from .wart3 import records


class HogTests(unittest.TestCase):
    def test_external_only(self):
        with tempfile.TemporaryDirectory() as root:
            project=Path(root)/'game'
            create(project,template='derby',product='GZGA211123')
            g=scene()
            g.hog='LEVEL.HOG'
            exe,layout,_,info=g.compile('Demo',profile=project/'gcr.json')
            key='GZGA211123/LEVEL.HOG'
            bank=info['card'][key]
            self.assertEqual(list(info['card']),[key])
            data={name:raw for i,name,packed,raw in records(bank,check_crc=True)}
            self.assertTrue(any(k.endswith('world.vtx') for k in data))
            self.assertNotIn(max(data.values(),key=len),exe)
            self.assertGreater(layout['.data']['virtual'],layout['.data']['raw'])
            self.assertEqual(run(bytes(exe),2,files=info['card'])['frames'],2)
            damaged=bytearray(bank)
            damaged[24+24*len(data)+20]^=1
            for card in ({},{key:bank[:-1]},{key:damaged},{'GZGA211124/LEVEL.HOG':bank}):
                with self.assertRaisesRegex(ValueError,'No frames'):
                    run(bytes(exe),2,files=card)

    def test_invalid_product(self):
        g=scene()
        g.hog='BAD.HOG'
        with self.assertRaises(ValueError):g.compile('Demo')
