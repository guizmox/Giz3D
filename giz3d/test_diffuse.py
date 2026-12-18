import unittest
import numpy as np
from .diffuse import Directional, diffuse


class DiffuseTests(unittest.TestCase):
    def setUp(self):
        self.normals = np.array([[0, 3, 0], [1, 0, 0], [0, -1, 0]])
        self.sun = Directional((0, 2, 0), (1, .5, 0))

    def test_lambert(self):
        rgb = diffuse(self.normals, (.1, .2, .3), [self.sun])
        np.testing.assert_allclose(rgb, [[1, .7, .3], [.1, .2, .3], [.1, .2, .3]])

    def test_wrapped_bands(self):
        n = [[0, 1, 0], [1, .2, 0], [1, -.2, 0], [0, -1, 0]]
        lamp = Directional(self.sun.towards, self.sun.colour, 3)
        rgb = diffuse(n, (0, 0, 0), [lamp], wrap=1, gamma=2, white=2)
        np.testing.assert_allclose(rgb[:, 0]**2, [.5, .25, .25, 0])
        self.assertTrue((rgb[:, 2] == 0).all())

    def test_additive_before_compression(self):
        split = Directional((0, 1, 0), (.5, .25, 0))
        def shade(lights):
            return diffuse(self.normals, (.2, .3, .4), lights, wrap=.5, gamma=2.2)
        np.testing.assert_allclose(shade([split, split]), shade([self.sun]))

    def test_reject_invalid_inputs(self):
        for normal in ([[0, 0, 0]], [[0, 1]], [[0, np.inf, 1]]):
            with self.assertRaises(ValueError):
                diffuse(normal, (1, 1, 1), [])
        for kw in (dict(wrap=-.1), dict(gamma=0), dict(white=0)):
            with self.assertRaises(ValueError):
                diffuse(self.normals, (1, 1, 1), [], **kw)
        with self.assertRaises(ValueError):
            diffuse(self.normals, (0, 0, 0), [Directional((0, 1, 0), (1, 1, 1), 1)])

    def test_merge_colour_only(self):
        from .diffuse import harmonize_rgb8
        keys = [[1, 4], [1, 4], [1, 4], [1, 5], [2, 4], [2, 4]]
        colors = np.array([[253, 2, 5], [255, 0, 5], [255, 1, 6],
                           [255, 1, 4], [2, 1, 4], [2, 1, 7]], dtype='u1')
        aligned = harmonize_rgb8(keys, colors)
        np.testing.assert_array_equal(aligned[:3], [[254, 1, 6]] * 3)
        np.testing.assert_array_equal(aligned[3:], colors[3:])
        self.assertLessEqual(np.abs(aligned.astype(int) - colors).max(), 1)
        np.testing.assert_array_equal(harmonize_rgb8(keys, colors, max_error=0), colors)
        np.testing.assert_array_equal(harmonize_rgb8(keys[::-1], colors[::-1]), aligned[::-1])
