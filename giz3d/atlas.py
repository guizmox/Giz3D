"""Fixed-function texture composition. No content database or game asset names."""
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt
from .surface_atlas import SurfaceAtlas

class TilePages(SurfaceAtlas):
 """Keep stable source UVs for LOD generation, then repack whole tiles per page.

 page_for(model) returns one of the supplied page names. All sizes are in
 pixels. The tile and page scales must be exactly representable in Q16.
 """
 def __init__(self,source,page_names,page_for,side=256,tile=32,page_side=128):
  if not (tile>=4 and tile<=min(side,page_side) and side%tile==page_side%tile==0
          and 65536%side==65536%page_side==0):
   raise ValueError('incompatible atlas scales')
  super().__init__(source,side,tile)
  self.page_for=page_for
  self.page_side=page_side
  self.pages={k:np.zeros((page_side,page_side,4),'u1') for k in page_names}
  self.slots={k:{} for k in self.pages}
  self.used={}
 def corners(self,name,bank):
  coords=super().corners(name,bank)
  self.remap(name,coords)
  return coords
 def remap(self,name,coords):
  page=self.page_for(name)
  target=self.pages[page];slots=self.slots[page]
  t=self.tile;n=self.side//t;m=self.page_side//t
  unit=65536//self.side;span=unit*t
  uv=np.rint(coords*65536).astype('<i4')
  cells=uv//span
  ids=cells[:,0]+n*cells[:,1]
  if not (np.all((uv%span>=1.5*unit)&(uv%span<=span-1.5*unit)) and
          np.all((cells>=0)&(cells<n))):raise ValueError('UV outside guarded atlas tile')
  dest=np.empty_like(uv)
  lookup={(y//t)*n+x//t:key for key,(x,y) in self.names.items()}
  for i in np.unique(ids):
   key=lookup[i]
   if key not in slots:
    if len(slots)>=m*m:raise ValueError(f'{page} would overflow at {name}/{key}')
    y,x=divmod(len(slots),m)
    slots[key]=(x*t,y*t)
    ox,oy=self.names[key]
    target[y*t:y*t+t,x*t:x*t+t]=self.data[oy:oy+t,ox:ox+t]
    self.used[key]=(page,x*t,y*t)
   mask=ids==i
   dest[mask]=(np.rint((uv[mask]%span).astype(float)*self.side/self.page_side)
                +np.asarray(slots[key])*(65536//self.page_side))
  return dest/65536


class FootprintAtlas:
 """Pack precisely the reachable bilinear texels of fixed-point UV islands.

 load(name) returns width, height, little-endian 16-bit pixel buffer.
 Shapes are array dimensions (height,width). Regions must not overlap unless
 their pixels are identical. Periodic axes must span whole source repeats.
 """
 def __init__(self,load,shapes):
  self.load=load
  self.pages={name:np.zeros(shape,'<u2') for name,shape in shapes.items()}
  self.src={}
  self.used={key:np.zeros(page.shape,bool) for key,page in self.pages.items()}
 def source(self,name):
  if name not in self.src:
   w,h,raw=self.load(name)
   self.src[name]=np.frombuffer(raw,'<u2').reshape(h,w)
  return self.src[name]
 def pixels(self,key):
  if key not in self.pages:return self.load(key)
  page=self.pages[key]
  return page.shape[1],page.shape[0],page.tobytes()
 def tile(self,key,mat,vb,origin,periodic='',constant='',stride=6,uv_start=4):
  if stride<2 or not (0<=uv_start<=stride-2) or set(periodic+constant)-set('xy'):
   raise ValueError('invalid Q16 vertex layout or repeat axis')
  v=np.frombuffer(vb,'<i4').reshape(-1,stride).copy()
  src=self.source(mat);page=self.pages[key]
  size=np.array(src.shape[::-1]);target=np.array(page.shape[::-1])
  uv=v[:,uv_start:uv_start+2]
  tex=uv.astype('i8')*size
  for i,axis in enumerate('xy'):
   if axis in constant:
    if not np.all(src==np.take(src,[0],axis=1-i)):raise ValueError('nonconstant texture axis')
    tex[:,i]=65536
  lo=(tex.min(0)-32768)//65536
  hi=(tex.max(0)-32768)//65536+2
  for i,axis in enumerate('xy'):
   if axis in periodic:
    if target[i]%size[i] or origin[i]:raise ValueError('periodic texture misaligned')
    lo[i]=0;hi[i]=target[i]
  dx,dy=origin
  w,h=hi-lo
  if not (0<=dx<=dx+w<=target[0] and 0<=dy<=dy+h<=target[1]):
   raise ValueError(f'{mat} would overflow {key} at {origin}')
  mapped=tex+(np.array(origin)-lo)*65536
  uv[:]=np.rint(mapped/target).astype('<i4')
  if np.max(abs(uv*target-mapped))>target.max()*.5:raise ValueError('UV precision loss')
  data=src[np.arange(lo[1],hi[1])[:,None]%size[1],np.arange(lo[0],hi[0])%size[0]]
  slot=np.s_[dy:dy+h,dx:dx+w]
  overlap=self.used[key][slot]
  if not np.array_equal(page[slot][overlap],data[overlap]):raise ValueError('texture overlap')
  page[slot]=data
  self.used[key][slot]=True
  return v.tobytes()


class RegionAtlas:
 """Explicit rectangles for decals. The inset is measured in texels."""
 def __init__(self,size,inset=.75):
  self.image=Image.new('RGBA',size);self.uv={};self.inset=inset
  self.occupied=np.zeros(size[::-1],bool)
 def insert(self,key,img,rect):
  x,y,w,h=rect
  if (key in self.uv or min(w,h)<=2*self.inset or min(x,y)<0 or
      x+w>self.image.width or y+h>self.image.height or self.occupied[y:y+h,x:x+w].any()):
   raise ValueError(f'invalid or occupied rectangle for {key}')
  self.image.paste(img.resize((w,h),Image.Resampling.LANCZOS),(x,y))
  self.occupied[y:y+h,x:x+w]=True
  self.uv[key]=(np.array([x+self.inset,y+self.inset]),np.array([w-2*self.inset,h-2*self.inset]))
 def coords(self,key,uv):
  origin,size=self.uv[key]
  return (origin+uv*size)/np.array(self.image.size)


def masked_surface(size,points,triangles,source,colour,edge_colour,contrast=.53,
                   edge_width=11.,scale=3):
 """Project occluder triangles in XZ and blend a tiled surface into its border."""
 w,h=size
 lo=points[:,[0,2]].min(0);span=np.ptp(points[:,[0,2]],axis=0)
 if (span<=0).any() or scale<1 or edge_width<=0:raise ValueError('invalid projection')
 alpha=Image.new('L',(w,h),255);draw=ImageDraw.Draw(alpha)
 for tri in triangles:
  q=(tri[:,[0,2]]-lo)/span
  if (q.max(0)<0).any() or (q.min(0)>1).any():continue
  draw.polygon([tuple(t) for t in (q*[w,h]).round().astype(int)],0)
 z,x=np.indices((h,w))
 rgb=source[(z//scale)%source.shape[0],(x//scale)%source.shape[1],:3].astype(float)
 rgb=np.clip((rgb-rgb.mean((0,1)))*contrast+colour,0,255).astype('u1')
 edge=np.clip(distance_transform_edt(np.asarray(alpha)>0)/edge_width,0,1)[...,None]
 rgb=np.rint(rgb*edge+(1-edge)*edge_colour).astype('u1')
 img=Image.fromarray(rgb);img.putalpha(alpha)
 return img,(points[:,[0,2]]-lo)/span
