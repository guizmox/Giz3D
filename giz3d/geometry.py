"""Reusable Y-up geometry, GLES indexed streams and connected components."""
import math
import numpy as np
from .lod import simplify
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
def components(p,i):
 if not len(i):return
 _,u=np.unique(np.rint(p),axis=0,return_inverse=True);u=u.ravel()
 e=u[i];a=e.flatten();b=np.roll(e,1,1).flatten()
 _,c=connected_components(coo_matrix((np.ones(len(a)),(a,b)),shape=(max(a)+1,)*2),directed=False)
 for n in np.unique(c[a]):yield i[c[e[:,0]]==n]

def compact_surface(xyz,uv,ii,goal,protected=None):
 v=np.zeros((len(xyz),6),'<i4')
 v[:,:3]=np.rint(xyz*65536)
 v[:,4:]=np.rint(uv*65536)
 out,idx,_=simplify(v.tobytes(),ii.astype('<u2').tobytes(),goal,fix_uv=True,protected=protected)
 return out[:,:3]/65536,out[:,4:]/65536,np.frombuffer(idx,'<u2').reshape(-1,3)

def wheel(mesh,pivot,sides,tread,shade,hub_ratio=.57):
 if sides<3 or 2*sides>65536:raise ValueError("sides")
 pivot=np.asarray(pivot)
 xyz=np.frombuffer(mesh,'<i4').reshape(-1,6)[:,:3]/65536-pivot
 half=np.abs(xyz[:,0]).max()
 radius=np.linalg.norm(xyz[:,1:],axis=1).max()
 if not tread:radius*=hub_ratio
 # One drum with capped flanks and small metal disks outside the end caps.
 points=[];tri=[]
 for side in (-1,1):
  offset=len(points)
  for j in range(sides):
   a=j*2*np.pi/sides
   c,s=np.cos(a),np.sin(a)
   pos=pivot+[side*half,c*radius,s*radius]
   tint=round(np.clip(.78+.18*c+.08*s,.48,1)*255)
   uv=(.1 if side<0 else .9,2*j/sides) if tread else shade
   points.append([*np.rint(pos*65536).astype(int),tint*0x10101-0x1000000,*np.rint(np.array(uv)*65536).astype(int)])
  for j in range(1,sides-1):
   face=[offset,offset+j,offset+j+1]
   tri.append(face if side>0 else face[::-1])
 if tread:
  for j in range(sides):
   k=(j+1)%sides
   tri.extend([[j,k,j+sides],[j+sides,k,k+sides]])
 return np.array(points,'<i4'),np.array(tri,'<u2').tobytes()

def revolve(m,bands,n=16):
 if n<3:raise ValueError("sides")
 v,i=m
 for row,(radius,y,color) in enumerate(bands):
  first=len(v)
  for j in range(n):
   a=math.tau*j/n
   v.append((round(radius*math.sin(a)),y,round(radius*math.cos(a)),*color))
   if row:
    l=first+j;r=first+(j+1)%n
    i.extend([l-n,l,r-n,r-n,l,r])

def cuboid(lo,hi,brightness=(255,)*6):
 """Return 24 independent corners with Q16 XYZ, packed RGBA8 and Q16 UV."""
 lo,hi=np.asarray(lo),np.asarray(hi)
 if lo.shape!=(3,) or hi.shape!=(3,) or np.any(lo>hi) or np.any(np.abs([lo,hi])>=32768):raise ValueError('bounds')
 if len(brightness)!=6 or any(not 0<=b<=255 for b in brightness):raise ValueError('brightness')
 ONE=65536
 verts=np.zeros((24,6),'<i4');faces=[]
 for k in range(6):
  axis=k//2
  for j,(a,b) in enumerate([(0,0),(0,1),(1,0),(1,1)]):
   sign=np.roll(np.array([k%2,a,b]),axis)
   v=verts[k*4+j];v[:3]=np.rint((lo+(hi-lo)*sign)*ONE)
   v[3]=int(brightness[k])*0x10101-0x1000000
   v[4:]=[a*ONE,b*ONE]
  # Positive faces reverse winding while retaining their original UVs.
  order=(0,2,1,2,3,1) if k%2 else (0,1,2,2,1,3)
  faces.extend([4*k+j for j in order])
 return verts,faces
