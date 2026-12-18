"""Offline geometry only. World units, row-vector input, positive camera depth.
A group is removable only when every permitted camera rejects its entire hull.
"""
import numpy as np
from dataclasses import dataclass
@dataclass(frozen=True)
class View:
 eye: object
 axes: object
 slopes: tuple
 near: float
 far: float
 def __post_init__(self):
  assert np.asarray(self.axes).shape==(3,3) and np.allclose(self.axes@np.asarray(self.axes).T,np.eye(3))
  assert 0<self.near<self.far and min(self.slopes)>0
 def local(self,pts):
  return (pts-self.eye)@self.axes.T
 def outside(self,pts,margin):
  x,y,d=self.local(pts).T
  w,h=self.slopes
  for i,s in enumerate((h*d-y,h*d+y,d-self.near,self.far-d,w*d-x,w*d+x)):
   if np.all(s < -margin):return 'vertical' if i<2 else 'depth' if i<4 else 'horizontal'
  return None

class Panel:
 """A certified continuous, opaque and depth-writing convex polygon.
 Split walls with openings into separate panels. Never infer solidity from bounds.
 """
 def __init__(self,vertices):
  p=np.asarray(vertices,float)
  assert len(p)>=3 and p.shape[1]==3
  self.vertices=p
  n=np.cross(p[1]-p[0],p[2]-p[0])
  assert np.linalg.norm(n)>1e-8
  self.n=n/np.linalg.norm(n)
  assert np.max(abs((p-p[0])@self.n))<1e-5
  edges=np.roll(p,-1,0)-p
  norms=np.cross(self.n,edges)
  lengths=np.linalg.norm(norms,axis=1)
  assert min(lengths)>1e-8
  self.edges=norms/lengths[:,None]
  self.bias=(p*self.edges).sum(1)
  assert np.min(p@self.edges.T-self.bias)>-1e-6
 def hides(self,view,pts,margin,gap):
  # Intersections with one plane form a convex perspective image.
  # Require both depth separation and strict containment on every edge.
  a=(view.eye-self.vertices[0])@self.n
  b=(pts-self.vertices[0])@self.n
  if abs(a)<=gap or not np.all(np.sign(a)*b < -gap):return False
  hits=view.eye+(pts-view.eye)*(a/(a-b))[:,None]
  d=view.local(hits)[:,2]
  return bool(np.all(d>view.near+margin) and np.all(d<view.far-margin) and np.all(hits@self.edges.T-self.bias>margin))
def reject(views,points,panels=(),*,margin=16,gap=4):
 if not views or points is None or len(points)==0:return None
 assert margin>=0 and gap>0
 pts=np.asarray(points,float)
 if not np.isfinite(pts).all():return None
 reasons=set()
 for v in views:
  r=v.outside(pts,margin)
  if not r and any(p.hides(v,pts,margin,gap) for p in panels):r='occlusion'
  if not r:return None
  reasons.add(r)
 return next(k for k in ('occlusion','vertical','depth','horizontal') if k in reasons)
def overhead_limits(eye_max,y_min,slopes,guard,step=16):
 return tuple(int(np.ceil(((eye_max-y_min)*s+guard)/step)*step) for s in slopes)

class ViewUnion:
 """Vectorised six-plane test over all sampled poses in a shared cache entry.
 An AABB may be discarded when each pose has at least one separating plane.
 The separating plane need not be the same throughout the interval.
 """
 def __init__(self,views):
  self.planes=None
  if len(views)==0:return
  x,y,d=np.array([v.axes for v in views]).transpose(1,0,2)
  w,h=np.array([v.slopes for v in views]).T[:,:,None]
  eyes=np.array([v.eye for v in views])
  normals=np.stack([d*h+y,d*h-y,d,-d,d*w+x,d*w-x],axis=1)
  bias=-(normals*eyes[:,None,:]).sum(2)
  bias[:,2]-=[v.near for v in views]
  bias[:,3]+=[v.far for v in views]
  self.planes=(normals.reshape(-1,3),abs(normals).reshape(-1,3),bias.ravel())
 def excludes(self,points,margin=32):
  if self.planes is None or points is None or not len(points):return False
  assert margin>=0
  corners=np.asarray(points,float)
  lo,hi=corners.min(0),corners.max(0)
  n,an,b=self.planes
  maximum=n@((lo+hi)*.5)+an@((hi-lo)*.5)+b
  return bool(np.all(np.any(maximum.reshape(-1,6)<-margin,axis=1)))

class VisibilityPass:
 """Prepare once for each set of cameras sharing a command-list cache key.
 'union' uses a conservative box and no occluders, 'hull' uses vertex tests.
 Keep source order, camera-dependent objects and all stateful LOD selectors.
 """
 def __init__(self,views,*,method='union',panels=(),margin=32,gap=4):
  if method not in ('union','hull') or (panels and method!='hull'):
   raise ValueError('Opaque panels require hull mode')
  if margin<0 or gap<=0:raise ValueError('Invalid guard')
  self.views=tuple(views)
  self.panels=tuple(panels)
  self.margin=margin
  self.gap=gap
  self.union=ViewUnion(self.views) if method=='union' else None
 def reason(self,points,*,mutable=False):
  if mutable:return None
  if self.union is not None:
   return 'frustum' if self.union.excludes(points,self.margin) else None
  return reject(self.views,points,self.panels,margin=self.margin,gap=self.gap)
 def visible(self,commands,static_points):
  for command in commands:
   if not self.reason(static_points(command)):yield command
