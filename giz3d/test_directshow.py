"""Portable checks of the optional CE COM / video emitters, without media."""
import ctypes
import math
import unittest

from .ce_image import Image
from .com_ce import Com
from .directshow import DirectShow, GAINS, CLSID_FILTER_GRAPH
from .wince import ordinals


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.img = Image(65536, 65536, ordinals())
        self.img.emit('.syntax unified\n.arm\n.text')

    def test_guid_and_calls(self):
        com = Com(self.img)
        at = com.guid(CLSID_FILTER_GRAPH)
        self.assertEqual(self.img.data[at-self.img.start:],
                         bytes.fromhex('b3eb36e44f52ce119f530020af0ba770'))
        self.assertEqual(at, com.guid(CLSID_FILTER_GRAPH.upper()))
        with self.assertRaises(ValueError):
            com.invoke(at, -1)
        with self.assertRaises(ValueError):
            com.invoke(at, 1, *range(12))
        with self.assertRaises(ValueError):
            com.invoke(at, 1, 'r2')
        com.invoke(at, 39, 0, 0, 320, 240)
        code = '\n'.join(self.img.lines)
        self.assertIn(' ldr r12, =240\n str r12,[sp,#0]', code)
        self.assertIn(' ldr r12,[r12,#156]\n mov lr,pc\n bx r12', code)

    def test_inputs(self):
        for args in ({'width':0}, {'height':-1}, {'mute':1}, {'level':0}):
            with self.assertRaises(ValueError):
                DirectShow(self.img, **args)
        m = DirectShow(self.img)
        for arg in (None, 0, 3, 'r3'):
            with self.assertRaises(ValueError):
                m.open(arg)
        self.assertEqual(GAINS[0], -10000)
        self.assertEqual(GAINS[1:], tuple(round(2000*math.log10(i/5)) for i in range(1,6)))

    def test_optional_imports(self):
        for name, value in (('LoadLibraryW',528), ('FreeLibrary',529),
                            ('GetProcAddressW',530)):
            self.assertEqual(self.img.ordinals[name], value)
        try:
            ctypes.CDLL('libLLVM-17.so')
        except OSError:
            self.skipTest('Optional ARM backend requires LLVM 17')
        from .armv4t import assemble
        for options in ({}, {'mute':0x34000, 'level':0x34004}):
            img = Image(65536, 65536, ordinals())
            img.emit('.syntax unified\n.arm\n.text')
            movie = DirectShow(img, **options)
            movie.open(0x35000)
            movie.open('r0')
            movie.poll()
            movie.volume()
            movie.pause()
            movie.resume()
            movie.close()
            movie.routines()
            img.bind()
            self.assertEqual(img.calls, {'LoadLibraryW':1, 'GetProcAddressW':3,
                                         'SetFocus':1, 'FreeLibrary':1})
            for name in ('ole32.dll', 'CoInitializeEx', 'CoCreateInstance', 'CoUninitialize'):
                self.assertIn((name + '\0').encode('utf-16le'), img.data)
            self.assertNotIn(b'ole32.dll', img.data.lower())
            payload = assemble('\n'.join(img.lines)+'\n')
            self.assertLess(len(payload) + len(img.data), 4096)


if __name__ == '__main__':
    unittest.main()
