"""Offline screen blockers, independent from physical padding.
Layer 0 means no response, 1 means partial lift, 2 means a tall blocker.
"""
from PIL import Image,ImageDraw
import numpy as np
from giz3d import P
class BarrierGrid:
 def __init__(self,origin=(-16384,-16384),cell=64,shape=(512,640),limits=P['camera']['heights'],margin=P['camera']['margin']):
  self.origin=np.array(origin)
  self.margin=margin;self.cell=cell;self.shape=shape;self.limits=limits
  self.images=[Image.new('1',shape) for _ in limits]
 def add(self,xyz,faces,ground):
  pos=xyz[:,[0,2]]
  coords=(pos-self.origin)/self.cell
  height=xyz[:,1]-ground
  for limit,image in zip(self.limits,self.images):
   pen=ImageDraw.Draw(image)
   for tri in faces[height[faces].max(1)>=limit]:
    # Clip each face to the selected minimum height before rasterizing it.
    points=[]
    for a,b in zip(tri,tri[[1,2,0]]):
     if height[a]>=limit:points.append(coords[a])
     if (height[a]>=limit)!=(height[b]>=limit):
      points.append(coords[a]+(coords[b]-coords[a])*((limit-height[a])/(height[b]-height[a])))
    if len(points)>=3:pen.polygon([tuple(p) for p in points],1)
 def export(self):
  from scipy.ndimage import maximum_filter
  # One cell of lateral clearance for wide walls, no physical vehicle radius.
  return b''.join(np.packbits(maximum_filter(np.array(im),size=2*self.margin+1),bitorder='little').tobytes() for im in self.images)
