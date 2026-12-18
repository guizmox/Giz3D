"""Portable checks of the WinCE data resolver and ARMv4T emission."""
import ctypes
import unittest

from .ce_image import Image
from .discovery import DataFiles
from .wince import ordinals


class DataTests(unittest.TestCase):
    def setUp(self):
        self.img = Image(65536, 65536, ordinals())
        self.img.emit('.syntax unified\n.arm\n.text')

    def make(self, product='GZGA211111', marker='INDEX.DAT', names=('ÉTÉ.SFX',), **kw):
        return DataFiles(self.img, self.img.call, product, marker, names, **kw)

    def test_tokens(self):
        data = self.make()
        self.assertIn('ÉTÉ.SFX\0'.encode('utf-16le'), self.img.data)
        self.assertEqual(data.path('INDEX.DAT'), data.path('INDEX.DAT'))
        with self.assertRaises(KeyError):
            data.path('UNKNOWN.DAT')
        for p in (0x1234, 'r6'):
            with self.assertRaises(ValueError):
                data.open(p)
        self.assertEqual(data.fallback, '\\SD Card\\GZGA211111\\')

    def test_validation(self):
        for bad in ('', 'GZGA10001', 'GZGA1000011', '123456789/', 'ABCDEF012 '):
            with self.assertRaises(ValueError):
                self.make(product=bad)
        for bad in ('', 'X\0Y', 'a:disk', 'a/b', 'a\\b', 'X.', 'X ', 'ÉTÉ.sfx',
                    'X'*240, '🚲'*120):
            with self.assertRaises(ValueError):
                self.make(marker=bad)
        self.make(marker='X'*239)
        with self.assertRaises(ValueError):
            self.make(prefix=b'bad')

    def test_emitter(self):
        try:
            ctypes.CDLL('libLLVM-17.so')
        except OSError:
            self.skipTest('Optional ARM backend requires LLVM 17')
        from .armv4t import assemble
        for prefix in (b'', bytes(range(64))):
            self.setUp()
            img = self.img
            bank = self.make(prefix=prefix)
            bank.discover()
            bank.check('fail')
            bank.open(bank.path('ÉTÉ.SFX'))
            bank.reopen_at(img.add(bytes(4)), 'fail')
            img.emit('fail:\n bx lr')
            img.pool()
            img.bind()
            self.assertEqual(img.calls['GetModuleFileNameW'], 1)
            self.assertEqual(img.calls.get('ReadFile', 0), int(bool(prefix)))
            self.assertNotIn('WriteFile', img.calls)
            self.assertLess(len(assemble('\n'.join(img.lines))), 1200)


if __name__ == '__main__':
    unittest.main()
