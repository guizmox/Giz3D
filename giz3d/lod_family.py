"""Offline representation contracts. Engine-only code, no game IDs or world axes beyond Y up."""
from dataclasses import dataclass
import numpy as np
from PIL import Image,ImageDraw

@dataclass(frozen=True)
class Frame:
 anchor:tuple
 centre:tuple
 radius:int
 distances:tuple

 @classmethod
 def enclose(cls,anchor,source,proxy,distances,pad=12):
  p=np.asarray(source)[:,[0,2]]
  c=np.rint((p.min(0)+p.max(0))*.5).astype(int)
  extent=np.linalg.norm(np.ptp(p,axis=0)*.5)
  radius=int(np.ceil(max(extent,np.linalg.norm(proxy[:,[0,2]]-c,axis=1).max())))+pad
  if len(distances)<2 or np.any(np.diff(distances)<=0):raise ValueError('Unordered distances')
  return cls(tuple(anchor),tuple(c),radius,tuple(distances))

class LayeredLOD:
 """A single silhouette at all distances. Extra opaque/alpha patches are nested.
 Shared distances, centre and initial state keep per-material selectors synchronized."""
 def __init__(self,frame,material,base,proxy,visible_origin):
  self.frame=frame
  if not np.allclose(visible_origin,frame.anchor,atol=.51,rtol=0):raise ValueError('Proxy anchor drift')
  if not len(base):raise ValueError('Empty silhouette')
  self.validate_vertices(proxy)
  self.streams=[self.record(material,[base]*len(frame.distances))]
 def record(self,key,chain):
  f=self.frame
  return key,np.asarray(f.centre),f.radius,chain,[f.radius+d for d in f.distances]
 def validate_vertices(self,xyz):
  delta=xyz[:,[0,2]]-self.frame.centre
  if not np.isfinite(xyz).all() or np.linalg.norm(delta,axis=1).max()>self.frame.radius+1:
   raise ValueError('Outside common envelope')
 def detail(self,key,chain,xyz,anchor):
  if not np.allclose(anchor,self.frame.anchor,atol=.51,rtol=0):raise ValueError('Detail anchor drift')
  self.validate_vertices(xyz)
  if len(chain)!=len(self.frame.distances) or len(chain[-1]):raise ValueError('Invalid detail levels')
  for a,b in zip(chain,chain[1:]):
   if not set(map(tuple,b)).issubset(set(map(tuple,a))):raise ValueError('Non-nested geometry')
  self.streams.append(self.record(key,chain))

def check_silhouettes(name,meshes,minimum=.8,views=8,size=80):
 """Orthographic opaque masks in one common coordinate frame. Reject a broken step."""
 ratios=[]
 for yaw in np.arange(views)*np.pi/views:
  basis=np.array([[np.cos(yaw),0],[0,1],[np.sin(yaw),0]])
  points=meshes[0][0]@basis
  origin=points.min(0)
  scale=(size-5)/max(np.ptp(points,axis=0).max(),1.)
  prev=None
  for vertices,faces in meshes:
   pixels=np.rint((vertices@basis-origin)*scale+2).astype(int)
   im=Image.new('1',(size,size));brush=ImageDraw.Draw(im)
   for tri in pixels[faces].reshape(-1,6).tolist():brush.polygon(tri,fill=1)
   curr=np.array(im)
   if not curr.any():raise ValueError((name,'empty'))
   if prev is not None:
    overlap=(prev&curr).sum()/(prev|curr).sum()
    if overlap<minimum:raise ValueError((name,yaw,overlap))
    ratios.append(overlap)
   prev=curr
 return min(ratios)
