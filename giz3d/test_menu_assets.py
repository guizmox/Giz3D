"""Resident UI and transformation banks do not depend on game assets."""
import unittest
import struct
import numpy as np
from PIL import Image
from .ce_image import Image as Binary
from .animation import fixed_matrices
from .panels import ProportionalPanels

class Banks(unittest.TestCase):
 def test_matrix_order(self):
  a=np.eye(4);a[:3,3]=[1,-1,.5]
  raw=fixed_matrices([a,np.eye(4)])
  self.assertEqual(len(raw),128)
  self.assertEqual(struct.unpack_from('<4i',raw,48),(65536,-65536,32768,65536))
  self.assertEqual(struct.unpack_from('<i',raw,64),(65536,))
 def test_matrix_range(self):
  for m in ([],np.eye(3)[None],(np.eye(4)*32768)[None],np.full((1,4,4),np.nan)):
   with self.assertRaises(ValueError):fixed_matrices(m)
 def test_advance(self):
  img=Binary(65536,8192,{})
  p=ProportionalPanels(img,401,{'I':Image.new('L',(2,14),255),'W':Image.new('L',(9,15),255)})
  off=p.string('WI')-img.start
  self.assertEqual(img.data[off:off+2],bytes([2,11]))
  self.assertEqual(off,p.string('WI')-img.start)
  for line in ('','I'*39,'W'*29):
   with self.assertRaises(ValueError):p.string(line)
 def test_atlas_bounds(self):
  for size in [(9,16),(128,8)]:
   with self.assertRaises(ValueError):
    ProportionalPanels(Binary(65536,8192,{}),401,{'a':Image.new('L',size)})
