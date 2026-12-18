"""Follow-camera clearance on a triangular heightfield.

Y up, heading 0 points along +Z. This module has no game or asset imports.
The same probe records drive the portable solver and the ARM code generator.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.ndimage import maximum_filter,minimum_filter

@dataclass(frozen=True)
class ChaseLens:
    distance:float
    target_height:float
    vertical_offset:float
    near:float
    half_width:float          # horizontal tangent of half the field of view
    half_height:float
    pitch:float               # degrees
    lift_limit:float
    offset_per_degree:float=0.
    clearance:float=20.

    def __post_init__(self):
        if not (0 < self.near < self.distance and self.half_width>0 and self.half_height>0
                and self.target_height>self.clearance>=0 and 0.5<=self.lift_limit<=90
                and 0<=self.pitch<self.pitch+self.lift_limit<90):
            raise ValueError('invalid follow camera')

    def sections(self, lift):
        a = np.deg2rad(self.pitch+np.asarray(lift))
        c,s = np.cos(a),np.sin(a)
        h = self.vertical_offset-self.offset_per_degree*np.asarray(lift)
        depth = self.distance-self.near
        low = h-self.near*self.half_height
        return (depth*c-low*s, self.target_height+depth*s+low*c,
                self.distance*c-h*s, self.target_height+self.distance*s+h*c)

@dataclass(frozen=True)
class ProbeSet:
    probes:np.ndarray         # backward, right, response curve index
    curves:np.ndarray         # half-degree increments for 8-bit height deltas
    quantum:float

    def minimum(self,x,z,sine,cosine,sample):
        """sample(x,z) returns world height, accepting NumPy arrays."""
        back,right,curve = self.probes.T
        px = x-back*sine+right*cosine
        pz = z-back*cosine-right*sine
        delta = np.asarray(sample(px,pz),float)-sample(x,z)
        rows = np.ceil(delta/self.quantum).clip(0,255).astype(int)
        return .5*int(self.curves[curve,rows].max())

    def mask(self,grid,spacing):
        """Coarse skip bits. A bit is clear only if no probe can raise the camera."""
        h=np.asarray(grid)
        if h.ndim!=2 or h.dtype!=np.uint8 or spacing<=0:
            raise ValueError('unsigned byte heights and positive spacing required')
        flag=np.zeros_like(h,bool)
        # Each cell is bounded by four vertices. Include the full radial
        # footprint of the sample, independently of heading. No region IDs.
        low=minimum_filter(h,2,origin=-1,mode='nearest').astype(np.int16)
        for k,curve in enumerate(self.curves):
            points=self.probes[self.probes[:,2]==k,:2]
            if not len(points) or not np.any(curve):continue
            n=math.ceil((np.hypot(*points.T).max()+2)/spacing)
            high=maximum_filter(h,2*n+2,origin=-1,mode='nearest')
            flag|=(high-low)>=np.argmax(curve>0)
        return np.packbits(flag,axis=1,bitorder='little')

def bake(lens,quantum,side_count=9,depth_count=3,ray_count=4):
    """Sample the lower edge across the pitch range and the central eye ray."""
    if not (quantum>0 and side_count>=3 and side_count%2 and depth_count>=2 and ray_count>=2):
        raise ValueError('invalid terrain camera sampling')
    lifts=np.arange(math.floor(lens.lift_limit*2)+1)*.5
    rear,y,reach,eye = lens.sections(lifts)
    if np.min(reach)<=0 or np.min(rear)<=0 or np.min(np.diff(y))<=0:
        raise ValueError('camera lift must increase lower-edge clearance')
    targets = np.arange(256)*quantum+lens.clearance
    def curve(height):
        if np.any(np.diff(height)<0):
            raise ValueError('camera lift must increase visibility')
        return np.minimum(len(lifts)-1,np.searchsorted(height,targets)).astype('u1')
    curves=[curve(y)]
    half=math.ceil(lens.near*lens.half_width)
    probes=[]
    for d in np.linspace(rear.max(),rear.min(),depth_count):
        for s in np.linspace(-half,half,side_count):
            probes.append((round(d),round(s),0))
    # Probe the line to the eye too, e.g. a distant ridge behind a flat lip.
    for d in np.linspace(reach.max()/ray_count,reach.max(),ray_count):
        height=lens.target_height+(eye-lens.target_height)*d/reach
        probes.append((round(d),0,len(curves)))
        curves.append(curve(height))
    return ProbeSet(np.asarray(probes,dtype='<i2'),np.asarray(curves),quantum)

def sample_grid(grid,x,z,spacing,quantum):
    """Sample the diagonal joining the upper right and lower left corners."""
    g=np.asarray(grid)
    if g.ndim!=2 or min(g.shape)<2 or spacing<=0 or quantum<=0:raise ValueError('invalid grid')
    x,z=np.clip(x,0,(g.shape[1]-1)*spacing),np.clip(z,0,(g.shape[0]-1)*spacing)
    i=np.minimum((x//spacing).astype(int),g.shape[1]-2)
    j=np.minimum((z//spacing).astype(int),g.shape[0]-2)
    u=x/spacing-i
    v=z/spacing-j
    a,b,c,d=[g[j+dj,i+di].astype(float) for dj,di in ((0,0),(0,1),(1,0),(1,1))]
    return np.where(u+v<=1,a+(b-a)*u+(c-a)*v,d+(c-d)*(1-u)+(b-d)*(1-v))*quantum
