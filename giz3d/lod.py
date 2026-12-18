"""Offline shortest-edge collapses. Weld positions across UV seams but keep per-corner attributes."""
import numpy as np
from .order16 import legacy_order
def simplify(vb,ib,goal,poses=None,importance=None,fix_uv=False,protected=None):
 v=np.frombuffer(vb,'<i4').reshape(-1,6).copy()
 idx=np.frombuffer(ib,'<u2').reshape(-1,3)
 points=(v[:,:3]/65536 if poses is None else poses[:,0])
 p,rep,labels=np.unique(np.round(points,3),axis=0,return_inverse=True,return_index=True)
 labels=labels.ravel()
 original=labels.copy()
 locked=set() if protected is None else set(original[protected])
 if importance is not None:
  weights=np.zeros(len(p));np.maximum.at(weights,labels,importance)
 for step in range(80):
  f=labels[idx]
  if len(f)<=goal:break
  a,b,c=p[f].transpose(1,0,2)
  norms=np.cross(b-a,c-a)
  norms/=np.maximum(1e-8,np.linalg.norm(norms,axis=1))[:,None]
  q=np.zeros((len(p),3,3))
  for col in f.T:np.add.at(q,col,norms[:,:,None]*norms[:,None,:])
  edges=np.unique(np.sort(np.vstack((f[:,[0,1]],f[:,[1,2]],f[:,[0,2]])),axis=1),axis=0)
  x,y=edges.T
  dif=p[x]-p[y]
  def cost(i):return np.einsum('ij,ijk,ik->i',dif,q[i],dif)
  cx,cy=cost(x),cost(y)
  costval=np.minimum(cx,cy)+.18*(dif*dif).sum(1)
  if importance is not None:costval*=np.maximum(weights[x],weights[y])
  used=set();remap=np.arange(len(p))
  for e in legacy_order(costval):
   i,j=x[e],y[e]
   if i in used or j in used or i==j or (i in locked and j in locked):continue
   if i in locked or (j not in locked and cy[e]<cx[e]):i,j=j,i
   remap[i]=j;used.update((i,j))
   if len(used)>=max(2,min(len(f)-goal,len(f)//6)):break
  if not used:break
  labels=remap[labels]
  f=np.sort(labels[idx],axis=1)
  idx=idx[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])]
 keep,compact=np.unique(idx.ravel(),return_inverse=True)
 src=rep[labels[keep]]
 out=v[keep].copy()
 out[:,:3]=v[src,:3]
 if fix_uv:
  # Select the closest original UV corner at the destination of each collapse.
  for j,old in enumerate(keep):
   if original[old]==labels[old]:continue
   candidates=np.flatnonzero(original==labels[old])
   diff=np.linalg.norm(v[candidates,4:].astype(float)-v[old,4:],axis=1)
   if diff.min()<15000:out[j,4:]=v[candidates[diff.argmin()],4:]
 return out,compact.astype('<u2').tobytes(),None if poses is None else poses[src]
