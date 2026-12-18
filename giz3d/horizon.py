import numpy as np
def underlay(elevation,origin,scale,base,stride=32):
 """For each tile use a conservative lower envelope of all adjoining ground.
 Starts beneath the overlap band, never replaces the playable surface."""
 h,w=elevation.shape
 assert not (h%stride or w%stride)
 z,x=np.mgrid[0:h+1:stride,0:w+1:stride]
 p=[]
 for i,j in zip(z.flat,x.flat):
  low=elevation[max(0,i-stride):i+stride+1,max(0,j-stride):j+stride+1].min()
  p.append([origin[0]+j*scale,base+low-24,origin[1]+i*scale])
 a=np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
 d=x.shape[1]
 return np.array(p),np.vstack([np.stack([a,a+1,a+d],1),np.stack([a+d,a+1,a+d+1],1)])

def relief(elevation,origin,scale,base,stride=24,extra=120,platforms=()):
 """Continuous background terrain built offline from the simulation grid.
 Prioritise summits and depressions. Never modify gameplay elevation."""
 from scipy.spatial import Delaunay
 h,w=elevation.shape
 e=np.pad(elevation.astype(float),((0,1),(0,1)),mode='edge')
 z,x=np.mgrid[:h+1:4,:w+1:4]
 samples=np.stack([x.ravel(),z.ravel()],1)
 ids=np.flatnonzero(((x%stride==0)|(x==w))&((z%stride==0)|(z==h))).tolist()
 for x0,z0,x1,z1 in platforms:
  if not e[z0:z1+1,x0:x1+1].any():continue
  # Anchor plateau edges before fitting the surrounding hills.
  for a,b in [(x0,x1),(z0,z1)]:assert a%4==b%4==0
  step=12
  for i in sorted(set(range(x0,x1,step))|{x1}):
   for j in sorted(set(range(z0,z1,step))|{z1}):
    if i not in (x0,x1) and j not in (z0,z1):continue
    for dx,dz in ((0,0),(4 if i==x1 else -4,0),(0,4 if j==z1 else -4)):
     if (dx and i not in (x0,x1)) or (dz and j not in (z0,z1)):continue
     if 0<=i+dx<=w and 0<=j+dz<=h:ids.append((j+dz)//4*(w//4+1)+(i+dx)//4)
 ids=sorted(set(ids))
 def evaluate(mesh,xy):
  s=mesh.find_simplex(xy)
  assert s.min()>=0
  trans=mesh.transform[s]
  uv=np.einsum('ijk,ik->ij',trans[:,:2],xy-trans[:,2])
  weights=np.c_[uv,1-uv.sum(1)]
  f=mesh.simplices[s]
  return f,weights,(height[f]*weights).sum(1)-e[xy[:,1],xy[:,0]]
 for _ in range(extra+1):
  xy=samples[ids]
  height=e[xy[:,1],xy[:,0]]
  mesh=Delaunay(xy)
  if _==extra:break
  _,_,err=evaluate(mesh,samples)
  if abs(err).max()<25:break
  ids.append(abs(err).argmax())
 # All intersections of background edges with the 3 families of edges on
 # the regular fine grid. Linear functions reach their extrema there.
 edges=np.unique(np.sort(mesh.simplices[:,[[0,1],[1,2],[0,2]]].reshape(-1,2),1),axis=0)
 points=[samples]
 for norm in ([1,0],[0,1],[1,1]):
  a,b=xy[edges].transpose(1,0,2)
  u,v=a@norm,b@norm
  for i in np.flatnonzero(u!=v):
   t=(np.arange(min(u[i],v[i])+4,max(u[i],v[i]),4)-u[i])/(v[i]-u[i])
   if len(t):points.append(a[i]+t[:,None]*(b[i]-a[i]))
 q=np.vstack(points)
 x,z=q.T
 ix=np.minimum(x.astype(int)//4*4,w-4);iz=np.minimum(z.astype(int)//4*4,h-4)
 u=(x-ix)/4;v=(z-iz)/4
 A,B,C,D=e[iz,ix],e[iz,ix+4],e[iz+4,ix],e[iz+4,ix+4]
 real=np.where(u+v<=1,A+(B-A)*u+(C-A)*v,D+(C-D)*(1-u)+(B-D)*(1-v))
 s=mesh.find_simplex(q,tol=1e-8)
 assert s.min()>=0
 f=mesh.simplices[s]
 tr=mesh.transform[s]
 uv=np.einsum('ijk,ik->ij',tr[:,:2],q-tr[:,2])
 weights=np.c_[uv,1-uv.sum(1)]
 lift=(height[f]*weights).sum(1)-real
 # Preserve plateaus. Lower only vertices that stand above the local surface.
 drop=np.zeros(len(height))
 pinned=np.zeros(len(height),bool)
 for x0,z0,x1,z1 in platforms:
  pinned|=(xy[:,0]>=x0)&(xy[:,0]<=x1)&(xy[:,1]>=z0)&(xy[:,1]<=z1)
 # Prefer lowering the outer foot of a slope rather than a plateau.
 movable=(~pinned[f])*(height[f]>0)*weights
 fraction=movable.sum(1)
 for j in range(3):
  valid=(weights[:,j]>1e-8)&(lift>1e-6)
  fall=np.maximum(0,height[f]-real[:,None])
  correction=lift*fall[:,j]/np.maximum((weights*fall).sum(1),1e-10)
  eligible=(fraction>1e-5)&(lift<=fraction*360)
  correction[eligible]=lift[eligible]*(~pinned[f[eligible,j]])*(height[f[eligible,j]]>0)/fraction[eligible]
  np.maximum.at(drop,f[valid,j],correction[valid])
 final=height-np.ceil(drop-1e-6)-6
 gap=real-(final[f]*weights).sum(1)
 assert gap.min()>5.99
 print('relief',len(mesh.simplices),'clearance',np.percentile(gap,[0,50,95,100]))
 return np.c_[origin[0]+xy[:,0]*scale,base+final,origin[1]+xy[:,1]*scale],mesh.simplices[:,[0,2,1]]
