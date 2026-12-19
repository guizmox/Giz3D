"""Offline compiler for two indexed streams and an ARM fixed-point visibility pass."""
import struct
import numpy as np

class SharedPlacements:
 """Resolve exact aliases before creating any mesh, LOD or contact records.

 The caller opts in only for instances that can share activation and lifetime.
 Supply the complete rendered transform, asset (including material variants)
 and an interaction key. Never reuse an XZ location alone as the identity.
 """
 def __init__(self):
  self._first={}
  self.aliases={}
  self._seen=set()

 def owner(self,name,*,asset,transform,interaction):
  if name in self._seen:
   raise ValueError(f"Duplicate instance name {name!r}")
  first=self._first.setdefault((asset,tuple(transform),interaction),name)
  self._seen.add(name)
  if first!=name:self.aliases[name]=first
  return first

def unique_faces(vertices,faces):
 """Opaque, double-sided triangles only. Call within one object and material."""
 v=np.ascontiguousarray(vertices)
 _,inv=np.unique(v.view(np.dtype((np.void,v.strides[0]))).ravel(),return_inverse=True)
 ids=np.sort(inv.ravel()[faces],axis=1)
 _,first=np.unique(ids,axis=0,return_index=True)
 return np.sort(first)

def bounded_subdivision(original,parts,height,tolerance):
 """Retain subdivision if any corner diverges from the original affine surface."""
 if len(parts)<=1:return parts
 corners=np.vstack(parts)[:,:2]
 xy=original[:,:2]
 h=height(xy[:,0],xy[:,1])
 slope=np.linalg.solve(xy[1:]-xy[0],h[1:]-h[0])
 error=height(corners[:,0],corners[:,1])-(h[0]+(corners-xy[0])@slope)
 return [original] if np.max(np.abs(error))<=tolerance else parts

def terrain_indices(grid,step,split,far):
 """Regular XZ grid, height in column 1, affine UVs. Return two exclusive distance bands."""
 h,w=grid.shape[:2]
 assert w*h<=65536 and step>=1 and far>split>0
 rows,cols=(h-1)//step,(w-1)//step
 def cells(scale):
  y,x=np.indices((rows//scale,cols//scale))
  return ((y*w+x)*step*scale).ravel()
 def triangles(a,d):
  return np.stack([a,a+d,a+w*d,a+w*d,a+d,a+d+w*d],1).reshape(-1,3)
 if (h-1)%step or (w-1)%step:
  # Include a short strip at each non-divisible edge. Only complete
  # pairs of full-size cells below can be replaced by a coarse parent.
  y,x=np.mgrid[0:h-1:step,0:w-1:step]
  xx,yy=np.minimum(x+step,w-1),np.minimum(y+step,h-1)
  a,b,c,d=y*w+x,y*w+xx,yy*w+x,yy*w+xx
  gi=np.stack([a,b,c,c,b,d],axis=-1).reshape(-1,3)
 else:
  gi=triangles(cells(1),step)
 a=cells(2)
 vertices=grid.reshape(h*w,-1)
 checks=np.array([i*w+j for i in range(3) for j in range(3)])*step
 a=a[np.ptp(vertices[a[:,None]+checks,1],axis=1)==0]
 parents=triangles(a,2*step)
 block=np.full(w*h,-1)
 block[(a[:,None]+checks[[0,1,3,4]]).ravel()]=a.repeat(4)
 roots=block[gi[::2,0]].repeat(2)
 fine=np.where(roots<0,far,split)
 gi=np.vstack([gi,parents])
 gpos=vertices[gi][:,:,[0,2]]
 glow,ghigh=gpos.min(1),gpos.max(1)
 anchors=np.r_[roots,a.repeat(2)]
 for edge,offset in [(glow,0),(ghigh,checks[-1])]:
  edge[anchors>=0]=vertices[anchors[anchors>=0]+offset][:,[0,2]]
 return gi,glow,ghigh,np.r_[np.full(len(fine),-1),np.full(len(parents),split)],np.r_[fine,np.full(len(parents),far)]

def batch(tid,xyz,ii,lo,hi,near,far,bank=False,limits=(675,475),origin=(-21000,-21000),bucket=64):
 """One material. Object-level LOD uses common lo/hi for every component."""
 assert tid>0 and len(ii) and ii.min()>=0 and ii.max()<min(len(xyz),65536)
 near,far=[np.broadcast_to(v,len(ii)) for v in (near,far)]
 assert np.all(near<far)
 tri=xyz[ii].astype(float)
 def spread(a):return sum(((a>>k)&1)<<(k*2) for k in range(10))
 xy=np.clip((tri.mean(1)-origin)/bucket,0,1023).astype(int)
 order=np.argsort(spread(xy[:,0])+2*spread(xy[:,1]),kind='stable')
 return tid,ii[order],lo[order],hi[order],near[order],far[order],bank,tri[order],limits

def compiler(packed,put,max_triangles=16000,directional=False,details=None,omit=None):
 """Create a plan builder. put(bytes) must return nonzero aligned byte offsets."""
 packed=list(packed)
 assert all(a[6]<=b[6] for a,b in zip(packed,packed[1:])), "Order by vertex stream"
 cache={}
 def shared(b):
  if b not in cache:
   off=put(b)
   assert off and off%4==0
   cache[b]=off
  return cache[b]
 def compilePlan(origin,guard=None,guard_only=None):
  cone=guard_only if guard_only is not None else (origin,*guard) if guard is not None else None
  plan=[];extra=[];total=0;last=None;draws=0
  for tid,ii,lo,hi,near,far,more,tri,limits in packed:
   delta=np.maximum(0,np.maximum(lo-origin,origin-hi))
   dsq=np.sum(delta**2,1)
   sel=((near<0)|(dsq>near*near))&(dsq<=far*far)
   if omit is not None and guard is not None and sel.any():
    sel&=~omit(tid,ii,tri,origin,guard[0])
   if not sel.any():continue
   dest=extra if more else plan
   if last==(more,tid):dest.pop()
   else:dest.append(tid);last=(more,tid);draws+=1
   # Keep each Morton block intact across inactive faces. Refit bounds below.
   # Subdivide clusters spanning different objects or streets, never split a face.
   selected=np.flatnonzero(sel)
   cuts=np.flatnonzero(np.diff(selected//8)>0)+1
   starts=np.r_[0,cuts]
   ids=ii[sel];pts=tri[sel]
   for limit in limits:
    vmin=np.minimum.reduceat(pts.min(1),starts,axis=0)
    vmax=np.maximum.reduceat(pts.max(1),starts,axis=0)
    widths=np.diff(np.r_[starts,len(ids)])
    bad=(widths>=4)&(np.linalg.norm(vmax-vmin,axis=1)>2*limit)
    starts=np.sort(np.r_[starts,starts[bad]+2*((widths[bad]+2)//4)])
   vmin=np.minimum.reduceat(pts.min(1),starts,axis=0)
   vmax=np.maximum.reduceat(pts.max(1),starts,axis=0)
   mid=np.rint((vmin+vmax)*.5).astype(int)
   offsets=pts-np.repeat(mid,np.diff(np.r_[starts,len(ids)]),axis=0)[:,None,:]
   radius=np.ceil(np.sqrt(np.maximum.reduceat(np.max(np.sum(offsets**2,axis=2),axis=1),starts))+2).astype(int)
   if directional:
    from .angular import directional_insets
    insets=directional_insets(offsets,starts,mid,radius)
   markers={}
   if cone is not None:
    from .angular import masks16,skip_words
    markers=dict(skip_words(masks16(mid,radius,*cone)))
   for j,(a,b,(x,z),rad) in enumerate(zip(starts,np.r_[starts[1:],len(ids)],mid,radius)):
    if j in markers:dest.append(markers[j])
    idx=ids[a:b].astype('<u2')
    data=idx.tobytes()
    if len(idx)%2:data+=data[-2:]*3
    total+=len(data)//6
    dest.append(shared(struct.pack('<iiiI',x,z,int(rad)*4096,len(data))+(insets[j].tobytes() if directional else b"")+data))
   dest.append(0)
  if details is not None:
   nt,nd=details.append((plan,extra),origin,guard[0] if guard else 2048,cone)
   total+=nt;draws+=nd
  assert 12*draws+8<=1024 and total<=max_triangles, "Increase scratch space or simplify the scene"
  return shared(np.array(plan+[0]+extra+[0],'<u4').tobytes()),total,draws
 return compilePlan,cache
