"""One volume per assembly. Preserve the vertices shared by adjacent materials."""
import numpy as np
from .lod import simplify
def bounds(parts):
 p=np.vstack(parts)[:,[0,2]]
 c=np.rint((p.max(0)+p.min(0))/2).astype(int)
 return tuple(c),int(np.ceil(np.linalg.norm(p-c,axis=1).max()))+5
def reduce_part(xyz,faces,others,goal):
 if len(faces)<=goal:return faces
 shared={tuple(x) for a in others for x in np.round(a,3)}
 pin=np.array([tuple(x) in shared for x in np.round(xyz,3)])
 # Keep support on the ground even when the upper seam is expensive.
 lower=np.flatnonzero(xyz[:,1]<=xyz[:,1].min()+np.ptp(xyz[:,1])*.16)
 if len(lower):
  for col in (0,2):
   for fn in (np.argmin,np.argmax):pin[lower[fn(xyz[lower,col])]]=True
 v=np.zeros((len(xyz),6),'<i4');v[:,0]=np.arange(len(v))
 reduced,ib,_=simplify(v,faces.astype('<u2').tobytes(),goal,xyz[:,None,:],protected=pin)
 out=reduced[:,0][np.frombuffer(ib,'<u2').reshape(-1,3)]
 if not len(out):return faces
 used={tuple(x) for x in np.round(xyz[out.ravel()],3)}
 if not all(tuple(x) in used for x in np.round(xyz[pin],3)):return faces
 return out
