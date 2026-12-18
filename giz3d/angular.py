"""Conservative 16-sector skip words. No changes to child order or index payload."""
import numpy as np
def masks16(center,radius,origin,half_cell,angle,pad):
 # Each bucket covers +/- 11.25 degrees. Maximize the dot product over the cell.
 yaw=np.arange(16)*np.pi/8
 a=yaw[:,None]+np.array([1,-1])*(np.pi/2-np.radians(angle)-np.pi/16)
 axes=np.stack((np.sin(a),np.cos(a)),2)
 dist=(center-origin)@axes.reshape(-1,2).T
 slack=half_cell*np.abs(axes).sum(2)+pad+16
 visible=(dist.reshape(len(center),16,2)+slack+radius[:,None,None]>=0).all(2)
 return visible.astype(int)@(1<<np.arange(16))
def skip_words(masks):
 # Greedy union over neighboring runs, never reorder material or draw order.
 j=0
 while j<len(masks):
  m=int(masks[j]);k=j+1
  while k<min(len(masks),j+32):
   v=int(masks[k])
   if (m|v).bit_count()>min(14,max(m.bit_count(),v.bit_count())+1) or (m^v).bit_count()>3:break
   m|=v;k+=1
  if k-j>=3 and m.bit_count()<14:yield j,0x80000000|((k-j)<<16)|m
  j=k

def sky_sectors(xz,triangles,half_angle=40):
 """16 guarded heading slices of a camera-centred panorama, full mesh on cutscenes."""
 for a in np.arange(16)*np.pi/8:
  axis=a+np.array([-1,1])*(np.pi/2-np.radians(half_angle))
  support=xz[triangles]@np.stack([np.sin(axis),np.cos(axis)])
  yield triangles[(support.max(1)>=-2).all(1)]

def directional_insets(points,starts,mid,radius):
 """Maximum inward adjustment of circle support in each 22.5-degree sector.
 The dot variation over the half-sector is bounded by parallel and perpendicular components.
 Stored in multiples of four world units, always rounded toward the conservative side.
 """
 a=np.arange(16)*np.pi/8
 n=np.stack((np.sin(a),np.cos(a)))
 d=points@n
 t=points@(n[::-1]*np.array([[1],[-1]]))
 upper=d+abs(t)*np.sin(np.pi/16)+abs(d)*(1-np.cos(np.pi/16))
 bound=np.maximum.reduceat(upper.max(1),starts,axis=0)
 return np.clip(np.floor((radius[:,None]-bound-2)/4),0,255).astype('u1')


def heading_tables(half_angle):
 """256 camera headings, two Q12 normals, one 16-sector mask, two inset indices."""
 import math
 if not 0<half_angle<90:raise ValueError("Horizontal half-angle outside (0,90)")
 delta=90-half_angle
 axes=[]
 for k in range(256):
  a=k*math.pi/128
  for angle in [a+math.radians(delta),a-math.radians(delta)]:
   axes.extend([round(4096*math.sin(angle)),round(4096*math.cos(angle))])
 masks=np.array([1<<(((i+8)//16)%16) for i in range(256)],'<u2').tobytes()
 bounds=bytes(4+int(round((i+sign*delta*256/360)/16))%16 for i in range(256) for sign in (1,-1))
 return masks,bounds,np.array(axes,'<i4').tobytes()
