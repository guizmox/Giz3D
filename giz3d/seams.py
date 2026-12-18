"""Reindex reduced meshes without crossing a material boundary."""
import numpy as np
from .lod import simplify
def tiers(points,uv,faces,goals,tiles=8,guard=None):
 p=np.asarray(points)
 if p.ndim==2:p=p[:,None,:]
 coords=np.asarray(uv)
 if len(p)!=len(coords) or len(p)>=65536 or not np.isfinite(coords).all():raise ValueError('vertex data')
 if np.any(coords<0) or np.any(coords>=1):raise ValueError('atlas coordinates')
 def tile(c):return tuple(np.floor(c*tiles).astype(int))
 def validate(c,idx):
  if np.ptp((c*tiles).astype(int)[idx],axis=1).any():raise ValueError('triangle crosses atlas tiles')
 validate(coords,faces)
 mapped={};verts=list(p);corners=list(coords);levels=[]
 for i,(v,c) in enumerate(zip(p,coords)):mapped.setdefault((v.tobytes(),tile(c)),[]).append(i)
 buf=np.zeros((len(p),6),'<i4');buf[:,0]=buf[:,4]=np.arange(len(p))
 for count in goals:
  if len(faces)<=count:levels.append(faces);continue
  out,ib,new=simplify(buf,faces.astype('<u2').tobytes(),count,p,importance=guard)
  remap=[]
  for v,c in zip(new,coords[out[:,4]]):
   key=(v.tobytes(),tile(c))
   opts=mapped.get(key,[])
   if opts:
    i=min(opts,key=lambda k:float(np.sum((corners[k]-c)**2)))
   else:
    i=len(verts);mapped[key]=[i];verts.append(v);corners.append(c)
   remap.append(i)
  idx=np.asarray(remap)[np.frombuffer(ib,'<u2').reshape(-1,3)]
  validate(np.asarray(corners),idx)
  levels.append(idx)
 if len(verts)>65535:raise ValueError('16-bit vertex limit')
 return np.asarray(verts),np.asarray(corners),levels
