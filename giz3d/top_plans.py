"""Pack a conservative orthographic cell rejection tag in an aligned plan reference.
Negative skip headers, material IDs, geometry, LOD records and plan sizes stay unchanged.
Each plan must belong to a single guarded camera cell or use no rejection flags.
"""
import struct
FLAG=1<<30
def encode(plan,buf,origin,half,extent,fallback):
 p=0
 for bank in range(2):
  while plan[p]:
   p+=1
   while plan[p]:
    off=plan[p]
    if off<1<<31:
     assert off%4==0 and 0<off<1<<31
     x,z,rad=struct.unpack_from('<iii',buf,off)
     limit=fallback if not struct.unpack_from("<I",buf,off+12)[0] else extent
     reject=origin is not None and any(abs(c-o)>h+half+(rad>>12) for c,o,h in zip((x,z),origin,limit))
     plan[p]=(off>>2)|(FLAG if reject else 0)
    p+=1
   p+=1
  p+=1
 assert p==len(plan)
 return plan
def tag_plans(buf,wide,local,half,extent,fallback):
 # Migration for an existing untagged two-bank level. Shared plans use no tags.
 import numpy as np,collections
 u=np.frombuffer(buf,'<u4')
 refs=collections.defaultdict(list)
 for o in wide:refs[int(o)].append(None)
 for o,origin in local:refs[int(o)].append(origin)
 for o,v in refs.items():
  a=p=o//4
  for _ in range(2):
   while u[p]:
    while u[p]:p+=1
    p+=1
   p+=1
  u[a:p]=encode(u[a:p].tolist(),buf,v[0] if len(v)==1 else None,half,extent,fallback)


def refine(buf,refs,wide,origins,half,geom,eye,slopes,guard):
 """Add tags only to immutable geometry in private sector lists."""
 from .visibility_core import overhead_limits
 import numpy as np
 u=np.frombuffer(buf,'<u4')
 assert len(set(refs))==len(refs)==len(origins)
 assert not set(refs).intersection(wide)
 limits={};extra=0
 for cell,ptr in enumerate(refs):
  p=ptr//4;ox,oz=origins[cell]
  for bank in range(2):
   while u[p]:
    mat=int(u[p]);p+=1
    while u[p]:
     w=int(u[p]);p+=1
     if w>=1<<30:continue
     off=w<<2
     if not u[off//4+3]:continue
     key=(bank,mat,off)
     if key not in limits:
      pts=geom(*key)
      if pts is None:limits[key]=None
      else:
       x,z=overhead_limits(eye,int(pts[:,1].min()),slopes,guard)
       limits[key]=(int(pts[:,0].min())-x-half,int(pts[:,0].max())+x+half,int(pts[:,2].min())-z-half,int(pts[:,2].max())+z+half)
     box=limits[key]
     if box and not (box[0]<=ox<=box[1] and box[2]<=oz<=box[3]):
      u[p-1]=w|(1<<30);extra+=1
    p+=1
   p+=1
 return extra
