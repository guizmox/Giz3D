"""Portable tie handling for asset conversion."""
import hashlib
import unittest
import numpy as np
from .order16 import legacy_order

class EdgeOrder(unittest.TestCase):
    def test_equal_costs(self):
        for size, index_hash in [
            (255, 'dcdb68cfd6ba53baa3524981afb06b7a6233dd387b550fff5301be8b05426314'),
            (257, '3067c594ea018df11f60978c7bbce741700f2a1fd2d15f47fa24fe2e29051a74'),
            (800, 'c7a0de1ac035032803430a7e0817a194defde45c3fd2fcb3c38788a1efb96131'),
        ]:
            costs = ((np.arange(size)*3+np.arange(size)//9)%7).astype(float)
            ids = legacy_order(costs)
            self.assertEqual(hashlib.sha256(ids.astype('<u4').tobytes()).hexdigest(),index_hash)

    def test_permutation(self):
        rng = np.random.default_rng(42)
        for size in (0,1,7,8,9,16,31,255,256,257,511,512,513,1536):
            for costs in (rng.integers(0,7,size),rng.normal(size=size),np.arange(size)[::-1],np.ones(size)):
                ids = legacy_order(costs)
                np.testing.assert_array_equal(np.sort(ids),np.arange(size))
                np.testing.assert_array_equal(costs[ids],np.sort(costs))

    def test_invalid(self):
        for costs in ([np.nan], [np.inf], [[1,2]]):
            with self.assertRaises(ValueError):
                legacy_order(costs)
