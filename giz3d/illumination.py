"""Small fixed-function light patches. World coordinates, linear additive RGB."""
import struct
from giz3d import P
import numpy as np
def falloff(n=64):
 v,u=np.mgrid[:n,:n]/(n-1)
 r=(u*2-1)**2+(v*2-1)**2
 # Compact support with zero slope on each edge. Two profiles in one page.
 a=np.maximum(1-r,0)**3
 cfg=P['lights']
 bulb=cfg['halo']*a+(1-cfg['halo'])*np.exp(-cfg['focus']*r)
 width=cfg['beam_start']+(.97-cfg['beam_start'])*v
 beam=np.maximum(1-((u*2-1)/width)**2,0)**2
 beam*=np.minimum(v*9,1)*(1-v**2)**1.6
 return np.rint(np.hstack((a,bulb,beam,a))*31).astype('<u2')*2113
def emit_quad(dst,xyz,rgb,profile):
 for (x,y,z),(u,v) in zip(xyz,[(0,0),(1,0),(0,1),(1,1)]):
  dst.extend(struct.pack('<4h4Bii',round(x),round(y),round(z),0,*rgb,255,profile*16384+128+16128*u,512+64512*v))
def vertical(b,x,y,z,w,h,color,axis=0,profile=1):
 emit_quad(b,[(x+t*w*(1-axis),y+s*h,z+t*w*axis) for s in (-1,1) for t in (-1,1)],color,profile)
def spot(b,x,y,z,w,d,color,profile=0):
 emit_quad(b,[(x+t*w,y,z+s*d) for s in (-1,1) for t in (-1,1)],color,profile)
def beam(b,x,y,z,w,d,color,near_clearance=0):
 # Raise the near edge only. The far edge stays anchored; depth testing remains enabled.
 assert 0<=near_clearance<=d/16
 emit_quad(b,[(x+t*w,y+(1-v)*near_clearance,z+v*d) for v in (0,1) for t in (-1,1)],color,2)
def split_indices(n):
 return np.array([[4*i+k for k in (0,1,2,2,1,3)] for i in range(n)],'<u2').tobytes()
def emissive(tex,kind):
 h,w=tex.shape
 y,x=np.mgrid[:h,:w]/w
 if kind=='pane':
  mask=(x>.11)&(x<.89)&(abs(y-.5)>.033)
 elif kind=='door':
  mask=(y>.046)&(y<.223)&(abs(y-.13)>.014)&(np.abs((x%.5)-.25)<.151)&(np.abs((x%.5)-.25)>.018)
 else:mask=y<.45
 rgb=np.stack([((tex>>k)&15) for k in (12,8,4)],axis=2)
 level=np.clip((11-rgb.mean(2))/6,0,1)*mask
 level*=.78+.22*y
 return (np.rint(level*15)*4096+np.rint(level*10)*256+np.rint(level*4)*16+15).astype('<u2')

def paired_lights(baseline,spacing,tip,lift,length,width,tail=None,near_clearance=0,*,head,cone,rear,offset):
 data=bytearray()
 for side in (-1,1):
  x=side*spacing
  vertical(data,x,lift,tip,*head)
  beam(data,x,baseline,tip-offset,width,length,cone,near_clearance)
  if tail is not None:vertical(data,x,lift,tail,*rear)
 return bytes(data),len(data)//80*6
