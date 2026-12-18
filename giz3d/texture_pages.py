"""Offline resource budget and ARM page pool for fixed-function renderers.
Static resources are resident. Mutable layers share a template until written.
No eviction of modified textures. The last writer may own the template.
"""
from dataclasses import dataclass
import numpy as np
@dataclass(frozen=True)
class PagePool:
 first:int
 count:int
 ready:int                 # includes shared template
 side:int
 stride:int
 def __post_init__(self):
  if not (1<=self.ready<=self.count and self.side>0 and self.stride>0 and self.first>0):
   raise ValueError('invalid texture page pool')
 @property
 def initial_bytes(self):return self.ready*self.side**2*self.stride
 def bind(self,emit,offset):
  from .texture_arm import bind_shared
  bind_shared(emit,self.first,offset)
 def acquire(self,emit,offset,cursor,bind,define):
  from .texture_arm import claim
  claim(emit,self.first,self.count,self.ready-1,offset,cursor,bind,define)
 def clear(self,emit,offset,skip):
  # r1 contains logical name. Clear all ownership, but initialise only
  # pre-reserved physical pages. Remaining pages are lazy on first write.
  emit(f""" sub r2,r1,#{self.first}
 add r3,r8,#{offset}
 add r3,r3,r2,lsl #2
 mov r0,#0
 str r0,[r3]
 cmp r2,#{self.ready-1}
 bgt {skip}""")
def shape(size):
 w,h=(size,size) if isinstance(size,int) else size
 if any(n<=0 or n>256 or n&(n-1) for n in (w,h)):raise ValueError(size)
 return w,h
def area(size):
 w,h=shape(size)
 return w*h
class Residency:
 def __init__(self,capacity):
  self.capacity=capacity;self.used=0;self.assets={}
 def request(self,name,minimum,preferred,bpp=2):
  if name in self.assets or bpp<=0 or area(minimum)>area(preferred):
   raise ValueError('invalid texture reservation')
  self.assets[name]=(minimum,preferred,bpp)
 def commit(self,priority):
  # Never lower baseline resolution. Whole upgrades in stable priority order.
  sizes={k:v[0] for k,v in self.assets.items()}
  self.used=sum(area(d)*b for d,_,b in self.assets.values())
  if self.used>self.capacity:raise ValueError("insufficient base texture budget")
  for k in dict.fromkeys(priority):
   if k not in sizes:continue
   low,high,b=self.assets[k];more=(area(high)-area(low))*b
   if self.used+more<=self.capacity:sizes[k]=high;self.used+=more
  return sizes

def intern_vertices(data,stride):
 """Only immutable banks. One mapping for all tiers. Preserve UV and normal seams."""
 src=np.frombuffer(data,dtype=f'V{stride}')
 _,first,inv=np.unique(src,return_index=True,return_inverse=True)
 order=np.argsort(first)
 packed=src[first[order]]
 remap=np.argsort(order)[inv.ravel()]
 assert packed[remap].tobytes()==data
 return bytearray(packed.tobytes()),remap

class TextureSlots:
 """Build-time aliasing for non-overlapping scenes with full redefinition.
 Reuse only slots with identical dimensions and GLES format. The caller must
 upload the new image before the first draw after each scene transition.
 """
 def __init__(self):
  self.slots={}
 def assign(self,logical,phases,layout,preferred=None):
  phases=frozenset(phases)
  if not phases:raise ValueError('no active phase')
  for slot,(used,desc,owners) in self.slots.items():
   if preferred not in (None,slot):continue
   if layout==desc and phases.isdisjoint(used):
    self.slots[slot]=(used|phases,desc,owners+[logical])
    return slot
  if preferred is None or preferred in self.slots:raise ValueError('no safe texture slot for '+logical)
  self.slots[preferred]=(phases,layout,[logical])
  return preferred

def stage_static(textures,sizes,pixels,limit,keep=()):
 """Partition immutable pages into resident and transient banks. No runtime unpack."""
 resident=bytearray(); transient=bytearray(); offsets={}
 for name,row in textures.items():
  n=area(sizes[name])*2
  data=pixels[row[2]:row[2]+n]
  assert len(data)==n
  if name not in keep and len(transient)+n<=limit:
   offsets[name]=len(transient);transient.extend(data)
  else:
   row[2]=len(resident);resident.extend(data)
 assert len(resident)+len(transient)==len(pixels)
 return resident,transient,offsets

def tiled_quads(first,x_edges,y_edges,step,side,origin,scale):
 """Build seven-word upload descriptors and packed XYZ/UV strips per page."""
 import struct
 if (side<2 or side&(side-1) or side>256 or min(step)<=0 or
     len(x_edges)<2 or len(y_edges)<2 or first<1):
  raise ValueError('invalid tile grid')
 pages=[];vertices=[]
 for j,(z0,z1) in enumerate(zip(y_edges,y_edges[1:])):
  for i,(x0,x1) in enumerate(zip(x_edges,x_edges[1:])):
   ox=i*step[0];oz=j*step[1]
   if not (ox<x0<x1<ox+side and oz<z0<z1<oz+side):
    raise ValueError('tile requires an extra texel on all edges')
   pages.append(struct.pack('<7I',first+len(pages),ox,oz,x0-1,x1+1,z0-1,z1+1))
   for x,z in [(x0,z0),(x1,z0),(x0,z1),(x1,z1)]:
    vertices.append(struct.pack('<4h2i',origin[0]+(x-x_edges[0])*scale,origin[1],
                        origin[2]+(z-y_edges[0])*scale,0,(x-ox)*65536//side,(z-oz)*65536//side))
 return pages,vertices

def periodic_uv(tile,full,uv,side,offset=(0,0)):
 """Check exact repetition and remap signed Q16 coordinates to a shared period.

 offset is the source texel phase, per island or uniform for the full input.
 For heterogeneous offsets the caller verifies the underlying sheet separately.
 """
 ph,pw=tile.shape
 if side%ph or side%pw or 65536%ph or 65536%pw:raise ValueError('incompatible period')
 if full is not None:
  h,w=full.shape
  if (h%ph or w%pw or
      not np.array_equal(full,np.tile(np.roll(tile,(-offset[1],-offset[0]),axis=(0,1)),(h//ph,w//pw)))):
   raise ValueError('the texture is not an exact repetition')
 period=np.array([pw,ph])
 result=(uv.astype(np.int64)*(side//period)+(np.asarray(offset)%period)*(65536//period))
 if result.min()<-(1<<31) or result.max()>=(1<<31):raise OverflowError('Q16 coordinates')
 return result.astype('<i4')
