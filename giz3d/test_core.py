from tempfile import TemporaryDirectory
import unittest,copy
import numpy as np
from pathlib import Path
from . import P,detail
from .config import validate
from .seams import tiers
from .__main__ import bake,sample,read_obj,report
from .camera_volume import BarrierGrid
from .illumination import falloff
from .joined import bounds,reduce_part
class Tests(unittest.TestCase):
 def test_config(self):
  for key,val in [('mesh.axis',3),('mesh.direction',0),('camera.heights',[2,1]),('surface.clip',float('nan')),('mesh.distances',[4,6,9,10]),('mesh.triangles',True),('mesh.bands',[1]),('fake.key',1)]:
   d=copy.deepcopy(P);g,k=key.split('.');d.setdefault(g,{})[k]=val
   with self.assertRaises(ValueError):validate(d)
 def test_portable(self):
  with TemporaryDirectory() as t:
   d=Path(t);bake(*sample(),d)
   for i in range(4):
    p,f=read_obj(d/f'lod{i}.obj')
    self.assertLess(int(f.max()),len(p))
   self.assertEqual((d/'tiers.bin').stat().st_size,72)
   self.assertEqual((d/'camera.bin').stat().st_size,81920)
   self.assertEqual((d/'lights.rgb565').stat().st_size,32768)
 def test_seams(self):
  p,idx=sample();p=p[idx].reshape(-1,3)
  uv=np.repeat(np.where(np.arange(len(idx))%2,.2,.6),3)
  uv=np.c_[uv,uv];idx=np.arange(len(p)).reshape(-1,3)
  a,u,levels=tiers(p,uv,idx,[240,100])
  for f in levels:self.assertFalse(np.ptp((u[f]*8).astype(int),axis=1).any())
  uv[0]=.2
  with self.assertRaises(ValueError):tiers(p,uv,idx,[120])
 def test_join(self):
  p,f=sample();top=p[p[:,1]==1100]
  i=reduce_part(p,f,[top],240)
  self.assertTrue(set(map(tuple,top))<=set(map(tuple,p[i.ravel()])))
  self.assertEqual(bounds([p]),bounds([p[:60],p[60:]]))
 def test_texture(self):
  x=np.random.default_rng(42).normal(size=(32,32))
  y=detail(x,P['surface'])
  self.assertTrue(np.allclose(np.roll(y,5,0),detail(np.roll(x,5,0),P['surface'])))
  self.assertTrue(np.allclose(detail(x,dict(sharpness=0,relief=0,clip=10)),x))
  self.assertTrue(np.isfinite(falloff()).all())
 def test_grid(self):
  grid=BarrierGrid();grid.add(np.array([[0,700,0],[150,700,0],[0,700,140]]),np.array([[0,1,2]]),0)
  a=np.frombuffer(grid.export(),'u1').reshape(2,-1)
  self.assertTrue((a[1]<=a[0]).all() and a[1].any())
 def test_budget(self):
  with TemporaryDirectory() as d:
   f=Path(d)/'view.log';f.write_text('VIEW 1 4 8000 5\nTexture bytes 10\nTour OK\n')
   import io,contextlib
   with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(report([f]),1)
   f.write_text('VIEW 1 4 1 5\n')
   with self.assertRaises(ValueError):report([f])
