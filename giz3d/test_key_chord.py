"""Portable checks of the generic ARM hold-and-chord emitter."""
import ctypes
import unittest
from .ce_image import Image
from .key_chord import HoldChord


class TestHoldChord(unittest.TestCase):
    def test_validation(self):
        for hold, partner, delay, tag in [
                (0, 32, 500, 'Key'), (42, 42, 500, 'Key'), (42, 300, 500, 'Key'),
                (13, 17, -1, 'Key'), (13, 17, 0x80000000, 'Key'), (13, 17, 500, 'xx:')]:
            with self.assertRaises(ValueError):
                HoldChord(lambda _: 0, 0, hold=hold, partner=partner, delay_ms=delay, tag=tag)

    def test_emitter(self):
        image = Image(65536, 65536, {})
        image.emit('.syntax unified\n.arm\n.text')
        msg = image.add(bytes(40))
        for i in range(2):
            keys = HoldChord(image.add, msg, hold=9+i, partner=27, delay_ms=750, tag=f'Shot{i}')
            image.emit(keys.reset())
            image.emit(keys.press(chord=' mov r9,#1', handled='done',
                                  enabled=' cmp r8,#0' if i else ''))
            image.emit(keys.release(' mov r9,#2'))
            image.emit(keys.tick(' mov r9,#2'))
        image.emit('done:\n bx lr')
        image.pool()
        self.assertEqual(len(image.data), 56)
        self.assertFalse(image.calls)
        try:
            ctypes.CDLL('libLLVM-17.so')
        except OSError:
            self.skipTest('Optional ARM backend requires LLVM 17')
        from .armv4t import assemble
        self.assertGreater(len(assemble('\n'.join(image.lines))), 0)
