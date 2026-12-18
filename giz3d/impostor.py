"""Offline tree impostors. Rasterise a shared elevation of each source mesh, with the original alpha cutouts."""
import numpy as np
from PIL import Image
def cards(atlas,triangles,base,dy,index,*,tile_size=(32,42),supersample=4,threshold=96,coverage=2,lighting=None):
 """Each input batch holds float positions (F,3,3), UV (F,3,2) and RGBA8 texture or solid RGBA.
 The pivot is in source coordinates. Return two crossed quads with a common base."""
 tw,th=tile_size
 ah,aw,channels=atlas.shape
 assert channels==4 and atlas.dtype==np.uint8 and min(tw,th)>=6
 assert 0<=index<(aw//tw)*(ah//th) and supersample>0
 tris=[(pos-base,uv,np.asarray(tex)) for pos,uv,tex in triangles]
 xyz=np.vstack([ts.reshape(-1,3) for ts,_,_ in tris])
 radius=max(abs(xyz[:,[0,2]]).max(),1)
 h=xyz[:,1].max()
 assert h>0
 n=supersample
 im=np.zeros((th*n,tw*n,4),'u1')
 z=np.full(im.shape[:2],-np.inf)
 for batch,(ts,uv,tex) in enumerate(tris):
  loc=np.stack([tw/2+ts[...,0]*(tw/2-2)/radius,th-2-ts[...,1]*(th-4)/h],-1)*n
  for face,(p,t,f) in enumerate(zip(loc,ts,uv)):
   u,v=np.maximum(0,np.floor(p.min(0)).astype(int))
   r,b=np.minimum([tw*n-1,th*n-1],np.ceil(p.max(0)).astype(int))
   if r<u or b<v:continue
   mat=(p[1:]-p[0]).T
   if abs(np.linalg.det(mat))<1e-5:continue
   y,x=np.mgrid[v:b+1,u:r+1].reshape(2,-1)
   a,c=np.linalg.solve(mat,[x+.5-p[0,0],y+.5-p[0,1]])
   w=np.stack([1-a-c,a,c],1)
   d=w@t[:,2]
   ok=(w.min(1)>=0)&(d>z[y,x])
   if not ok.any():continue
   yy,xx=y[ok],x[ok]
   if tex.ndim==1:
    im[yy,xx]=tex;z[yy,xx]=d[ok]
   else:
    tx,ty=np.floor((w[ok]@f)*tex.shape[:2][::-1]).astype(int).T
    color=tex[ty%tex.shape[0],tx%tex.shape[1]]
    if lighting is not None:
     shade=w[ok]@lighting[batch][face]
     color[:,:3]=np.clip(color[:,:3]*shade/255,0,255)
    keep=color[:,3]>threshold
    im[yy[keep],xx[keep]]=color[keep]
    z[yy[keep],xx[keep]]=d[ok][keep]
 tile=np.array(Image.fromarray(im).resize((tw,th),Image.Resampling.LANCZOS))
 tile[:,:,3]=np.minimum(255,tile[:,:,3].astype(int)*coverage)
 tile[:,[0,-1]]=0;tile[[0,-1]]=0
 y,x=divmod(index,aw//tw);x*=tw;y*=th
 atlas[y:y+th,x:x+tw]=tile
 out=[];coords=[];faces=[]
 for axis in (0,2):
  quad=np.zeros((4,3))
  quad[:,axis]=np.array([-1,1,-1,1])*radius*(tw/2-.5)/(tw/2-2)
  quad[:,1]=np.array([th-2.5,th-2.5,-1.5,-1.5])*h/(th-4)
  coords.extend((np.array([[.5,.5],[tw-.5,.5],[.5,th-.5],[tw-.5,th-.5]])+[x,y])/[aw,ah])
  faces.extend(np.array([[0,1,2],[1,2,3]])+len(out))
  out.extend(quad+base+[0,dy,0])
 return np.array(out),np.array(coords),np.array(faces)

class CutoutSlots:
 """Disjoint rectangular pools for mixed-resolution cutouts in an existing atlas."""
 def __init__(self,atlas,pools,reserved):
  used=np.zeros(atlas.shape[:2],bool)
  self.atlas=atlas
  self.free={k:list(reversed(v)) for k,v in pools.items()}
  for x,y,w,h in reserved+sum(pools.values(),[]):
   region=used[y:y+h,x:x+w]
   assert region.shape==(h,w) and not region.any()
   region[:]=True
 def take(self,key):
  x,y,w,h=self.free[key].pop()
  return self.atlas[y:y+h,x:x+w],np.array([x,y])
