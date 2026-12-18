"""Small synthetic assets for the offline geometry and animation tools."""
import unittest
import numpy as np
from .animation import skeleton
from .shadow import projected_shadow
from .smooth import segment_times


class BakingTests(unittest.TestCase):
    def test_mixed_basis(self):
        eye = np.eye(4)
        bind = eye.copy()
        bind[:2,:2] *= -1
        matrix = np.array([[[1,0,0],[0,0,-1],[0,1,0]]])
        root = (-1,eye,eye,np.array([[0,0,np.pi/2]]),np.zeros((1,3)))
        child = (0,eye,bind,matrix,np.array([[2,0,0]]))
        pose = skeleton([root,child],skin=True)
        np.testing.assert_allclose(pose[1,0,:3,3],[0,2,0],atol=1e-12)
        np.testing.assert_allclose(pose[1,0,:3,:3],pose[0,0,:3,:3]@matrix[0])

    def test_open_segment_time(self):
        nodes = [[0,0],[1,0],[3,0]]
        np.testing.assert_allclose(segment_times(nodes),[0,1/3,1])
        half = segment_times(nodes,samples=2,include_end=False)
        np.testing.assert_allclose(half,[0,.375/(.375+1.0625),1])
        with self.assertRaises(ValueError):
            segment_times([[1,2],[1,2]])

    def test_projection(self):
        mesh = ([[0,1,1],[4,1,1],[0,1,5]],[[0,1,2]])
        image = projected_shadow([mesh],bounds=(0,0,8,8),ground=0,
                                 layers=[(2,0,0,128)]*2,size=(8,8),bake_size=(8,8))
        self.assertEqual(image.dtype,np.uint8)
        self.assertEqual(image[2,3,3],192)
        self.assertEqual(image[2,1,3],0)
        self.assertFalse(image[[0,-1],:,3].any())
        self.assertFalse(image[:,[0,-1],3].any())
