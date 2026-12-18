"""Partition a regular field across fixed-point atlas pages, with seam duplication."""
import numpy as np


def page_mesh(ground,triangles,first_page,shape,cells,step,padding,side=256):
 """Partition an indexed XYZUV grid. The last row/column absorbs the remainder."""
 if min(*shape,cells,step,side)<1 or padding<0 or 65536%side: raise ValueError('page layout')
 h,w=ground.shape[:2]
 if ground.shape[2]<5 or np.any((triangles<0)|(triangles>=w*h)): raise ValueError('field indices')
 flat=ground.reshape(h*w,-1)
 group=np.minimum(np.stack(((triangles%w).min(1),triangles.min(1)//w),1)//cells,np.array(shape)-1)
 key=group[:,0]+shape[0]*group[:,1]
 vertices=[];ranges=[];pages=[];offset=0
 for j in range(shape[0]*shape[1]):
  pick=key==j
  if not pick.any():continue
  ids,inv=np.unique(triangles[pick].ravel(),return_inverse=True)
  ox,oz=(j%shape[0])*step*cells-padding,(j//shape[0])*step*cells-padding
  uv=flat[ids,3:5]*step-[ox,oz]
  if uv.min()<padding or uv.max()>side-padding:raise ValueError('page overflow')
  if offset+len(ids)>65536 or np.any((flat[ids,:3]<-32768)|(flat[ids,:3]>32767)):raise ValueError('geometry overflow')
  v=np.zeros((len(ids),8),'<i2')
  v[:,:3]=flat[ids,:3]
  v.view('<i4')[:,2:]=uv*(65536//side)
  vertices.append(v);ranges.append((first_page+j,inv.reshape(-1,3)+offset,pick))
  pages.append((first_page+j,ox,oz))
  offset+=len(ids)
 return np.vstack(vertices),ranges,pages
