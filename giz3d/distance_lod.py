"""Asset-independent, indexed, dual-detail objects. One state per object, no draw per object."""
import struct
import numpy as np
from collections import defaultdict

def coarse_indices(points,faces,goal):
 # Endpoints stay in the original stream, including animated poses.
 from .lod import simplify
 p=np.asarray(points)
 if p.ndim==2:p=p[:,None,:]
 if len(faces)<=goal:return faces
 v=np.zeros((len(p),6),'<i4')
 v[:,0]=np.arange(len(v))
 # Positions returned by simplify are from original vertices, use the same positions for all frames.
 _,ib,q=simplify(v,faces.astype('<u2').tobytes(),goal,p)
 lookup={a.tobytes():k for k,a in enumerate(p)}
 ids=np.array([lookup[a.tobytes()] for a in q],int)
 out=ids[np.frombuffer(ib,'<u2').reshape(-1,3)]
 return out if len(out) else faces

def indices(a):
 d=np.ascontiguousarray(a,'<u2').tobytes()
 assert d and len(d)%6==0
 if len(d)%12:d+=d[-2:]*3
 return struct.pack('<I',len(d))+d

class DetailSet:
 def __init__(self):
  self.entries=defaultdict(list)
  self.states=[];self.bands={};self.radii={}
 def add(self,bank,tid,xyz,hi,lo,split,end,band,put):
  assert 0<split<split+band<end<end+band<32000
  q=xyz[np.r_[hi.ravel(),lo.ravel()]].astype(float)
  x,z=np.rint((q.min(0)+q.max(0))/2).astype(int)
  radius=int(np.ceil(np.linalg.norm(q-[x,z],axis=1).max()))+4
  from .more_lod import add_tiers
  add_tiers(self,bank,tid,(x,z),radius,[hi,lo],[split,end],band,put)
 def append(self,plans,origin,half,cone=None):
  extra=draws=0
  for (bank,tid),entries in self.entries.items():
   out=[];bounds=[]
   for off,x,z,end,cost in entries:
    dx=max(0,abs(x-origin[0])-half);dz=max(0,abs(z-origin[1])-half)
    if dx*dx+dz*dz<=end*end:
     if off in self.bands:
      limits,costs=self.bands[off]
      cost=max((v for limit,v in zip(limits,costs) if dx*dx+dz*dz<=limit*limit),default=0)
     if cone is not None:bounds.append((x,z,self.radii[off]))
     out.append(off);extra+=cost
   if out:
    if cone is not None:
     from .angular import masks16,skip_words
     q=np.asarray(bounds)
     masks=masks16(q[:,:2],q[:,2],*cone)
     for j,word in reversed(list(skip_words(masks))):out.insert(j,word)
    dest=plans[bank]
    # Append to an existing material run. Skip headers describe only their original child runs.
    j=0
    while j<len(dest):
     finish=dest.index(0,j+1)
     if dest[j]==tid:
      dest[finish:finish]=out
      break
     j=finish+1
    else:
     dest.extend([tid,*out,0]);draws+=1
  return extra,draws

def coloured_tiers(points,colours,faces,goals):
 # Keep separate corners for coincident paint, glass, metal and tyre vertices.
 p=np.asarray(points)
 v=np.zeros((len(p),6),'<i4')
 v[:,0]=v[:,4]=np.arange(len(v))
 indices=[];positions=list(p);palette=list(colours)
 from .lod import simplify
 def key(a,c):return a.tobytes(),c.tobytes()
 by_corner={key(a,c):k for k,(a,c) in enumerate(zip(p,colours))}
 for goal in goals:
  from . import anchors,P
  guard=np.where(anchors(p[:,0],P['mesh']),6.,1.)
  out,ib,poses=simplify(v,faces.astype('<u2').tobytes(),goal,p,importance=guard)
  ids=[]
  for a,c in zip(poses,colours[out[:,4]]):
   k=key(a,c)
   if k not in by_corner:
    by_corner[k]=len(positions);positions.append(a);palette.append(c)
   ids.append(by_corner[k])
  indices.append(np.asarray(ids)[np.frombuffer(ib,'<u2').reshape(-1,3)])
 assert len(positions)<65536
 return np.array(positions),np.array(palette),indices
