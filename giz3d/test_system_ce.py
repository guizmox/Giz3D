"""Integration checks for a standalone 320x240 scene, without game assets."""
import ctypes
import unittest
from hashlib import sha256
from . import wince
from .scene import build, ColorMesh, ONE
from .preview_ce import run


class GizmondoServicesTest(unittest.TestCase):
    def test_api_ordinals(self):
        ordinals = wince.ordinals()
        self.assertEqual(len(set(ordinals.values())), len(ordinals))
        for api, ordinal in (('GetModuleFileNameW', 537), ('EventModify', 494),
                             ('SendMessageW', 868), ('RegQueryValueExW', 463),
                             ('RegSetValueExW', 464)):
            self.assertEqual(ordinals[api], ordinal)

    def test_scene_interruptions(self):
        try:
            for lib in ('libLLVM-17.so', 'libEGL.so.1', 'libGL.so.1'):
                ctypes.CDLL(lib)
        except OSError:
            self.skipTest('Integration test requires LLVM 17 and desktop EGL/Mesa')
        triangle = ColorMesh.from_faces(
            [[(-180, -140, 0), (180, -140, 0), (0, 140, 0)]],
            [(235, 181, 35)])

        def draw(image, call, _):
            call('glTranslatex', 0, 0, -800*ONE)
            triangle.draw(image, call)

        binary = bytes(build('Triangle', draw, publisher='Studio', version=(0, 2, 21, 0))[0])
        for name in ('CompanyName', 'Studio', 'FileDescription', 'Triangle', 'FileVersion', '0.2.21.0'):
            self.assertIn(name.encode('utf-16le'), binary)
        # Frame numbers count swaps, including the panels. The two acknowledgments
        # must work on consecutive alerts, even if key-up goes to the main pump.
        events = {8:'LOWBATERY_MSG', 10:'CRITICALBATERY_MSG',
                  12:'SDMMC_REMOVE_EVENT', 15:'SDMMC_INSERT_EVENT', 16:'SMS_MSG'}
        keys = {1:114, 2:39, 3:37, 4:37, 5:37, 6:37, 7:162,
                9:13, 11:13, 13:162, 14:13, 17:112, 18:40, 19:40,
                20:13, 21:162, 22:122, 23:112, 24:162}
        frames = {}
        def capture(n, picture):
            frames[n] = sha256(picture.tobytes()).digest()
        result = run(binary, 26, dt=100, keys=keys, notifications=events, callback=capture)
        self.assertEqual(result['brightness'], [31, 21, 11, 1])
        self.assertEqual(result['shell'], [1, 0])  # Inbox followed by Power
        self.assertNotEqual(frames[8], frames[10])  # Low and critical are distinct.
        self.assertNotEqual(frames[12], frames[13])  # Stop asks for confirmation.
        self.assertEqual(frames[12], frames[14])  # Default No still awaits SD.
        self.assertNotEqual(frames[17], frames[20])  # Read option disappears.
        self.assertEqual(frames[20], frames[23])
        for n in (7, 9, 11, 15, 16, 21, 22, 24, 25):
            self.assertEqual(frames[n], frames[0], f'scene restoration at frame {n}')
