"""Contract of the optional half-rate mixer, no game-specific assets."""
from types import SimpleNamespace
import unittest
from .layers import pair
from .armv4t import assemble

class Layers(unittest.TestCase):
    def test_alignment(self):
        for sources in ([],[(0,512)],[(0,512),(512,10)],[(0,512),(512,257)]):
            with self.assertRaises(ValueError):
                pair(lambda s:None,SimpleNamespace(frames=512),268,0x10000,sources)

    def test_pair(self):
        for frames in (32,256,512,1024,8192):
            lines=[]
            pair(lines.append,SimpleNamespace(frames=frames),268,0x10000,[(0,frames),(frames,2*frames)])
            self.assertTrue(assemble('.syntax unified\n.arm\n'+'\n'.join(lines)))
