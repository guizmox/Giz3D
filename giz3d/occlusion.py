"""Conservative offline triangle occluders, tested over complete camera cells."""
import numpy as np
def occluded(origin,triangles,centers,half,yrange=(310,510),clearance=1000,*,cell=512,min_area2=480000,margin=12):
 if cell<=0 or margin<0 or min_area2<=0:raise ValueError("Invalid occlusion cell")
 triangles=np.asarray(triangles,float)
 y,z,x=np.indices((2,9,9))
 eye=np.stack((origin[0]+cell*(x-4),np.array(yrange)[y],origin[1]+cell*(z-4)),axis=-1).reshape(-1,3)
 out=np.zeros((8,8,len(centers)),bool)
 for a,b,c in triangles:
  n=np.cross(b-a,c-a);length=np.linalg.norm(n)
  if length<min_area2:continue
  n/=length
  for sign in (-1,1):
   dist=(eye-a)@(n*sign)
   if dist.max()<=clearance:continue
   ids=np.flatnonzero(((centers-a)@(n*sign)+half@abs(n))<-margin)
   if not len(ids):continue
   ok=np.broadcast_to(dist[:,None]>clearance,(len(dist),len(ids))).copy()
   for v,w in [(a,b),(b,c),(c,a)]:
    edge=np.cross(v-eye,w-eye)*(-sign)
    edge/=np.maximum(1e-8,np.linalg.norm(edge,axis=1)[:,None])
    # Strictly inside the three edge planes at all AABB corners.
    ok &= edge@centers[ids].T-abs(edge)@half[ids].T>(edge*eye).sum(1)[:,None]+margin
    if not ok.any():break
   if ok.any():
    good=ok.reshape(2,9,9,-1).all(0)
    out[:,:,ids]|=good[:-1,:-1]&good[1:,:-1]&good[:-1,1:]&good[1:,1:]
 return np.packbits(out.reshape(64,-1).T,axis=1,bitorder='little').copy().view('<u8').ravel()
