"""Offline vehicle support above an existing ground plane, Y up.

This is a contact layer, independent of the blocking mask. Heights are
positive offsets in world units. The caller supplies surfaces relative to
the ground at each vertex. Keep multi-level crossings on a separate layer.
"""
from dataclasses import dataclass
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import maximum_filter, gaussian_filter
from .contact import Grid
from .clearance import pack, unpack


@dataclass(frozen=True)
class Chassis:
    half_width: int
    front: int
    rear: int
    reach: int
    highest: bool = False

    def __post_init__(self):
        if type(self.highest) is not bool:
            raise ValueError('Expected a boolean contact setting')
        if not all(type(v) is int and 0 < v <= 8192 for v in
                   (self.half_width, self.front, self.rear, self.reach)) or self.reach > 255:
            raise ValueError('Invalid chassis dimensions or byte height')

    def contacts(self, yaw):
        """Centre, rear, left and right. Positive yaw turns +Z toward +X."""
        s,c = math.sin(yaw),math.cos(yaw)
        return tuple((round(x*c+z*s), round(z*c-x*s)) for x,z in
                     ((0,0),(0,-self.rear),(-self.half_width,self.front),
                      (self.half_width,self.front)))

    def pose(self, centre, rear, left, right):
        """Return lift, local X rotation and local Z rotation in degrees."""
        rear = int(rear)
        mean = (int(left)+int(right))/2
        y = (mean*self.rear + rear*self.front)/(self.front+self.rear)
        # Stylized vehicles can follow the tallest contact while retaining
        # the same local slopes. The physical mask is always independent.
        lift = max(int(centre),rear,int(left),int(right)) if self.highest else max(float(centre),y)
        return (float(lift),
                math.degrees(math.atan2(rear-mean,self.front+self.rear)),
                math.degrees(math.atan2(int(right)-int(left),2*self.half_width)))


def _clip(vertices, y, above):
    result=[]
    prev=vertices[-1]
    for v in vertices:
        inside = v[1]>=y if above else v[1]<=y
        old = prev[1]>=y if above else prev[1]<=y
        if inside != old:
            result.append(prev+(v-prev)*((y-prev[1])/(v[1]-prev[1])))
        if inside:
            result.append(v)
        prev=v
    return result


def raster(grid: Grid, chassis: Chassis, triangles, *, patch=0, quantum=2, min_normal=0.001):
    """Clip at reachable heights before XZ projection. Ignore upright faces.

    A finite contact patch covers the gap between the collision solver's
    clearance and the chassis probes. Soften its outer edge during baking.
    """
    if not 0 <= patch <= 16*grid.step or not 1 <= quantum <= chassis.reach or not 0 < min_normal <= 1:
        raise ValueError('Invalid support raster parameters')
    faces=np.asarray(triangles,dtype=float)
    if faces.ndim!=3 or faces.shape[1:]!=(3,3) or not np.isfinite(faces).all():
        raise ValueError('Expected finite triangles')
    normal=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
    keep=abs(normal[:,1])>=np.maximum(1e-8,np.linalg.norm(normal,axis=1)*min_normal)
    keep &= (faces[:,:,1].min(1)<=chassis.reach) & (faces[:,:,1].max(1)>=quantum)
    image=Image.new('L',(grid.width,grid.height))
    draw=ImageDraw.Draw(image)
    # Paint low to high. Clipping both ends prevents the top of a tall
    # obstacle extending over the whole obstacle footprint.
    bands={}
    for tri in faces[keep]:
        poly=_clip(tri,chassis.reach,False)
        if len(poly)<3:continue
        for height in range(quantum, chassis.reach+1, quantum):
            poly=_clip(poly,height,True)
            if len(poly)<3:break
            points=[(math.floor((x-grid.origin[0])/grid.step),
                     math.floor((z-grid.origin[1])/grid.step)) for x,y,z in poly]
            bands.setdefault(height,[]).append(points)
    for height in sorted(bands):
        for points in bands[height]:
            draw.polygon(points,fill=height)
    field=np.asarray(image)
    if patch:
        n=math.ceil(patch/grid.step)
        z,x=np.ogrid[-n:n+1,-n:n+1]
        disk=(x*x+z*z)*grid.step**2 <= patch*patch
        field=maximum_filter(field,footprint=disk,mode='constant')
        field=gaussian_filter(field.astype('f'),sigma=0.9,mode='constant',truncate=2)
        field=(np.rint(field/quantum)*quantum).astype('u1')
    return field


def encode(grid, chassis, field):
    """Tag tiles within probe distance in the high bit of the tile ID."""
    if field.shape!=grid.shape or field.dtype!=np.uint8 or field.max()>chassis.reach:
        raise ValueError('Invalid support heights')
    blob=bytearray(pack(field))
    rows,cols=grid.height//16,grid.width//16
    ids=np.frombuffer(blob,'<u2',rows*cols).reshape(rows,cols)
    if ids.max()>=32768:
        raise ValueError('Support tile index overflow')
    radius=max(chassis.rear, math.hypot(chassis.front,chassis.half_width))
    pad=math.ceil((radius+1)/(grid.step*16))
    active=field.reshape(rows,16,cols,16).any(axis=(1,3))
    ids[maximum_filter(active, size=pad*2+1, mode='constant')] |= 0x8000
    return bytes(blob)


def decode(grid, blob):
    plain=bytearray(blob)
    ids=np.frombuffer(plain,'<u2',grid.height*grid.width//256)
    ids &= 0x7fff
    return unpack(plain,grid.shape)
