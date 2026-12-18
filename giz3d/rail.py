"""Sector lists for fixed camera paths. Positions are signed XYZ shorts."""
from .visibility_core import View,VisibilityPass
import numpy as np, struct, collections

def pose(v,slopes,near,far):
 pitch,yaw,*neg=v
 p,h=np.radians([pitch,yaw])
 c,s=np.cos(h),np.sin(h)
 a,b=np.cos(p),np.sin(p)
 return View(-np.array(neg),np.array([[c,0,s],[s*b,a,-b*c],[a*s,-b,-a*c]]),slopes,near,far)

def pack(buf,parts,source,geom,table,*,panels=(),link=None):
 """Append plans for grouped poses. Share a plan by sector with link(sector,offset)
 or store offsets by frame in table. Never retain a view on the growable buffer.
 """
 u=lambda off:struct.unpack_from('<I',buf,off)[0]
 shared=link is not None
 if shared and panels:raise ValueError("Shared plans require frustum-only selection")
 cache={};stats=collections.Counter()
 for (sector,heading),items in parts.items():
  views=[v for i,v in items]
  selection=VisibilityPass(views) if shared else VisibilityPass(views,method="hull",panels=panels)
  pos=source(sector);out=[]
  for bank in range(2):
   while u(pos):
    mat=u(pos);pos+=4;out.append(mat)
    while u(pos):
     word=u(pos);pos+=4
     if word>>31:raise ValueError('wide list must not have skip markers')
     off=word<<2;size=u(off+12)
     if not size:out.append(word);continue
     key=(bank,mat,off)
     if key not in cache:
      cache[key]=geom(bank,mat,off)
     r=selection.reason(cache[key])
     stats[r or 'keep']+=size//6
     if not r:out.append(word)
    pos+=4
    if out[-1]==mat:out.pop()
    else:out.append(0)
   pos+=4;out.append(0)
  if not shared:
   for i,_ in items:table[i]=len(buf)
  else:
   link(sector,len(buf))
  buf.extend(np.array(out,'<u4').tobytes())
 return stats

def vertices(buf,banks,main_stride,*,aux=0,aux_stride=16,materials=(),dynamic=(),header=32):
 """Return static points or None for any command touching a mutable vertex."""
 dynamic=set(dynamic)
 def get(bank,mat,off):
  ix=np.unique(np.frombuffer(buf,'<u2',struct.unpack_from("<I",buf,off+12)[0]//2,off+header))
  terrain=mat in materials
  stride=aux_stride if terrain else main_stride
  vb=aux if terrain else banks[bank]
  pts=np.ndarray((int(ix.max())+1,3),'<i2',buf,vb,(stride,2))[ix].copy()
  return None if not terrain and dynamic.intersection(vb+ix.astype(int)*main_stride) else pts
 return get
