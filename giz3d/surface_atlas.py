"""One fixed-function material for many articulated meshes. UVs shared between poses."""
import numpy as np
from PIL import Image
class SurfaceAtlas:
 def __init__(self,source,side=256,tile=32):
  self.source=source;self.side=side;self.tile=tile;self.names={}
  self.data=np.zeros((side,side,4),'u1')
 def map(self,key,uv):
  n=self.side//self.tile;t=self.tile
  if key not in self.names:
   a=self.source(key)
   assert min(a.shape[:2])>1,key
   k=len(self.names);assert k<n*n
   y,x=divmod(k,n);y*=t;x*=t
   tile=Image.fromarray(a.astype('u1')).resize((t-2,t-2),Image.Resampling.LANCZOS)
   self.data[y:y+t,x:x+t,:3]=np.pad(np.asarray(tile),((1,1),(1,1),(0,0)),mode='edge')
   self.data[y:y+t,x:x+t,3]=255
   self.names[key]=(x,y)
  # Whole UV islands only. Retain the endpoint at 1 on non-repeating maps.
  lo=uv.min(0);hi=uv.max(0)
  base=np.floor(lo+.005)
  uv=np.where(hi-lo<=1.01,uv-base,(uv-lo)/np.maximum(hi-lo,.001))
  return (np.array(self.names[key])+1.5+np.clip(uv,0,1)*(t-3))/self.side
 def corners(self,model,bank):
  maps,order=bank[model]
  return np.vstack([self.map(key,uv) for key,uv in maps])[order]
