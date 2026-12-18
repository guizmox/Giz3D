"""Offline registration for crossed alpha cutouts with a solid lower stem.
Each card preserves both top corners. Locate the uninterrupted stalk in the
quantised alpha mask, stop below the first fork and centre only the lower edge.
"""
import numpy as np

def register(points,uv,alpha,anchor):
 h,w=alpha.shape
 x0,y0=uv[0]*[w,h]-.5
 x1,y1=uv[3]*[w,h]-.5
 left,right=max(0,round(x0)),min(w-1,round(x1))
 assert right>left and y1>y0
 mask=(alpha>>4)>=6
 rows=[]
 centre=(x0+x1)/2
 for y in range(min(h-1,round(y1)),max(0,round(y0))-1,-1):
  xx=np.flatnonzero(mask[y,left:right+1])+left
  if not len(xx):
   if rows:break
   continue
  if not rows and (len(xx)<2 or y>y1-.01*(y1-y0)):continue
  if np.max(np.diff(xx),initial=1)>1:break
  c=(xx[0]+xx[-1])/2
  if abs(c-centre)>(x1-x0)*.18:break
  if rows and (len(xx)>max(rows[0][2]*1.75,rows[0][2]+1) or abs(c-rows[-1][1])>max(1.6,len(xx)*.55)):break
  if (y1-y)/(y1-y0)>.42:break
  rows.append((y,c,len(xx)))
 assert rows,(x0,y0,x1,y1)
 # Prefer a narrow row with coverage on both sides vertically.
 pick=max(0,len(rows)-2)
 # A narrow antialias fringe can precede the true bottom. Only accept
 # an edge above ground, even when the foliage begins on the lowest ring.
 while pick<len(rows)-1 and (y1-rows[pick][0])/(y1-y0)<.085:pick+=1
 def fit(row,clip):
  y,c,width=row
  out=points.copy();tc=uv.copy()
  f=(y1-y)/(y1-y0)
  for a in (0,4):
   span=points[a+1]-points[a]
   delta=(centre-c)/(x1-x0)*span
   for b in (a+2,a+3):
    if clip:
     out[b]+=f*(points[b-2]-points[b])+delta
     tc[b]+=f*(uv[b-2]-uv[b])
    else:
     out[b]+=delta/(1-f)
     # Align the lower alpha boundary with the shared ground anchor.
     edge=(y1-min(y1,y+.5))/(y1-y0)
     out[b,1]=(anchor[1]-edge*points[b-2,1])/(1-edge)
  return out,tc
 far,_=fit(rows[0],False)
 near,tex=fit(rows[pick],True)
 radius=rows[pick][2]*np.linalg.norm(points[1]-points[0])/(2*(x1-x0))
 return far,near,tex,float(radius),len(rows)

def join_stem(xyz,anchor,edge,radius):
 # Keep the original root and footprint. The two upper rings cover the
 # measured cutout seam and overlap the silhouette by a short taper.
 rings=xyz.reshape(3,-1,3)
 root=np.linalg.norm(rings[0,0,[0,2]]-anchor[[0,2]])
 height=max(1.,edge-anchor[1])
 ground=min(1.13*root,max(root,1.15*radius))
 rings[0][:,[0,2]]=anchor[[0,2]]+(rings[0][:,[0,2]]-anchor[[0,2]])*ground/root
 mid=np.clip(1.12*radius,.78*ground,.99*ground)
 for ring,t,r in [(rings[1],.97,mid),(rings[2],1.28,.6*mid)]:
  ring[:,1]=anchor[1]+t*height
  v=ring[:,[0,2]]-anchor[[0,2]]
  ring[:,[0,2]]=anchor[[0,2]]+v*r/np.linalg.norm(v,axis=1)[:,None]
 return xyz

def support_canopy(tile,side,wood):
 """Conservative support for detail patches protruding on the hidden side.
 Use opposite views only in the crown. Never mirror the lower trunk."""
 from scipy.ndimage import label,binary_closing
 h,w=tile.shape[:2]
 options=np.stack((tile.copy(),side,side[:,::-1],tile[:,::-1]))
 # Retain original visible colours, then fill missing coverage from the side views.
 # Reject the stem layer of secondary projections below the first fork.
 # Otherwise a leaning trunk plus its reflection creates a doubled stump.
 a=options[:,:,:,3].copy()
 bark=np.max(abs(options[1:,:,:,:3].astype(int)-wood),axis=-1)<24
 a[1:][bark&(np.arange(h)[None,:,None]>h*.43)]=0
 best=(a>=96).argmax(0)
 y,x=np.indices((h,w))
 crown=(y<h*.8)&(a.max(0)>=96)
 # Limit support to connected regions. Avoid baking isolated opaque specks.
 mask=(tile[:,:,3]>=96)|crown
 solid=binary_closing(mask,structure=np.ones((3,3)))|mask
 ids,n=label(solid,np.ones((3,3)))
 group=np.bincount(ids[mask])[1:].argmax()+1
 add=crown&(ids==group)&(tile[:,:,3]<96)
 tile[add]=options[best[add],y[add],x[add]]
 # Drop detached additions, preserving all authored pixels.
 groups,_=label(tile[:,:,3]>=96,np.ones((3,3)))
 root=np.bincount(groups[(~add)&(groups!=0)])[1:].argmax()+1
 tile[add&(groups!=root)]=0
