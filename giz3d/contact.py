"""Static XZ collision maps and offline route/contact queries.

World coordinates are (x, z), array indices (row, column). Solid cells are
True. Rasterization is offline. The packed form is shared by the ARM emitter.
"""
from dataclasses import dataclass
import heapq
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, label


@dataclass(frozen=True)
class Grid:
    width: int
    height: int
    step: int
    origin: tuple = (0, 0)

    def __post_init__(self):
        if any(not isinstance(n,int) or n<=0 for n in (self.width,self.height,self.step)):
            raise ValueError('grid dimensions and step must be positive integers')
        if len(self.origin)!=2 or not all(isinstance(n,int) for n in self.origin):
            raise ValueError('origin must be an integer XZ pair')

    @property
    def shape(self):
        return self.height, self.width

    def project(self,x,z):
        return (x-self.origin[0])/self.step, (z-self.origin[1])/self.step

    def cell(self,x,z):
        u,v=self.project(x,z)
        return math.floor(v), math.floor(u)

    def pack(self,solid):
        mask=np.asarray(solid,bool)
        if mask.shape!=self.shape:
            raise ValueError('unexpected grid shape')
        return np.packbits(mask,axis=1,bitorder='little').tobytes()

    def unpack(self,data):
        raw=np.frombuffer(data,'u1').reshape(self.height,(self.width+7)//8)
        return np.unpackbits(raw,axis=1,count=self.width,bitorder='little').astype(bool)

    def local(self,x,z,yaw,radius):
        """Valid cells in a square, with centre coordinates relative to a rotated frame."""
        if not isinstance(radius,(int,np.integer)) or radius<0:
            raise ValueError('expected a nonnegative cell radius')
        j,i=self.cell(x,z)
        # A query completely outside the grid has an empty intersection.
        rows=np.arange(max(0,j-radius),min(self.height,j+radius+1))
        cols=np.arange(max(0,i-radius),min(self.width,i+radius+1))
        r,c=np.meshgrid(rows,cols,indexing='ij')
        dx=c*self.step+self.step/2+self.origin[0]-x
        dz=r*self.step+self.step/2+self.origin[1]-z
        a=np.radians(yaw)
        return r,c,dx*np.cos(a)-dz*np.sin(a),dx*np.sin(a)+dz*np.cos(a)


class Raster:
    """Independent projected triangles, edges and discs. Buffer only after union."""
    def __init__(self,grid):
        self.grid=grid
        self.image=Image.new('L',(grid.width,grid.height))
        self.pen=ImageDraw.Draw(self.image)

    def line(self,xz):
        self.pen.line([self.grid.project(x,z) for x,z in xz],1,width=1)

    def disc(self,x,z,r):
        if r<0: raise ValueError('negative radius')
        self.pen.ellipse((*self.grid.project(x-r,z-r),*self.grid.project(x+r,z+r)),1)

    def polygon(self,xyz,cutoff=None):
        """Clip to y >= cutoff before projection, keeping crossing edges."""
        if cutoff is not None:
            result=[]
            for a,b in zip(xyz,np.roll(xyz,-1,axis=0)):
                if a[1]>=cutoff: result.append(a)
                if (a[1]<cutoff)!=(b[1]<cutoff):
                    result.append(a+(b-a)*((cutoff-a[1])/(b[1]-a[1])))
            xyz=result
        if len(xyz)>=3:
            self.pen.polygon([self.grid.project(x,z) for x,y,z in xyz],1)

    def clearance(self):
        if self.image.getbbox() is None:
            return np.full(self.grid.shape,np.inf)
        return distance_transform_edt(np.asarray(self.image)==0)*self.grid.step


def longest_edge(triangle):
    p=triangle[:,[0,2]]
    length=np.linalg.norm(p-np.roll(p,1,axis=0),axis=1)
    i=length.argmax()
    return (p[i-1],p[i]),length[i]


def polyline_distance(x,z,points,closed=False):
    """Minimum distance to non-degenerate segments in an XZ polyline."""
    points=np.asarray(points)
    d=np.full(np.broadcast(x,z).shape,np.inf)
    for (a,b),(c,e) in zip(points,np.roll(points,-1,axis=0) if closed else points[1:]):
        dx=c-a
        dz=e-b
        if not (dx or dz):continue
        t=np.clip(((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz),0,1)
        d=np.minimum(d,np.hypot(x-a-dx*t,z-b-dz*t))
    return d


def corridor(x,z,polygon,opposite,clearance,max_gap):
    """Retain centres clear of both walls where two broad padding masks overlap."""
    d=polyline_distance(x,z,polygon,closed=True)
    return (d+opposite<=max_gap)&(d>=clearance)&(opposite>=clearance)


def swept_clear(solid,start,end):
    """Conservative inclusive rectangle. Arguments are cells, not world coordinates."""
    y0,y1=sorted((start[0],end[0]))
    x0,x1=sorted((start[1],end[1]))
    return (0<=y0<=y1<solid.shape[0] and 0<=x0<=x1<solid.shape[1]
            and not solid[y0:y1+1,x0:x1+1].any())


def slide(start,end,clear):
    """Try full motion then X then Z. The predicate controls sweep and material."""
    for q in (end,(start[0],end[1]),(end[0],start[1])):
        if q!=start and clear(start,q): return q
    return start


def route(walkable,start,goal,weight=10,diagonal=True,corner_cut=False):
    """Dijkstra route in row/column space, penalizing cells near obstacles.

    The default rejects diagonal moves through blocked corners. Returns an
    empty list when there is no route. This is a build-time planning helper.
    """
    walk=np.asarray(walkable,bool)
    h,w=walk.shape
    if weight<0 or not math.isfinite(weight):
        raise ValueError('weight must be finite and nonnegative')
    if not all(0<=r<h and 0<=c<w and walk[r,c] for r,c in (start,goal)):
        return []
    clearance=distance_transform_edt(walk) if not walk.all() else np.full(walk.shape,np.inf)
    q=[(0,start)]
    best={start:0}
    prev={}
    while q:
        cost,u=heapq.heappop(q)
        if cost>best[u]: continue
        if u==goal:
            path=[u]
            while u!=start:
                u=prev[u]
                path.append(u)
            return path[::-1]
        for di in (-1,0,1):
            for dj in (-1,0,1):
                if not (di or dj) or (di*dj and not diagonal): continue
                i,j=u[0]+di,u[1]+dj
                if not (0<=i<h and 0<=j<w and walk[i,j]): continue
                if di*dj and not corner_cut and not (walk[u[0],j] and walk[i,u[1]]): continue
                step=(1.414 if di*dj else 1)*(1+weight/clearance[i,j]**2)
                if cost+step<best.get((i,j),math.inf):
                    best[i,j]=cost+step
                    prev[i,j]=u
                    heapq.heappush(q,(cost+step,(i,j)))
    return []


def assign_contacts(surface,solid,seed,claims,positions,wx,wz,radius,attempts=12):
    """Find a free sample for targets on the seed's four-connected surface.

    Solid is already sampled at the coarse grid centres. Never overwrite the
    last reachable contact of a target. Zero denotes an unclaimed sample.
    Return surface labels separately because a blocked coarse centre can
    still contain free subcells for a subsequent fine-grid query.
    """
    if any(v.shape!=surface.shape for v in (solid,claims,wx,wz)):
        raise ValueError('incompatible contact grids')
    if len(seed)!=2 or not all(isinstance(v,(int,np.integer)) and 0<=v<n
                               for v,n in zip(seed,surface.shape)):
        raise ValueError('seed is outside the grid')
    seed=tuple(seed)
    lab=label(surface>0)[0]
    walk=label((surface>0)&~np.asarray(solid,bool))[0]
    if walk[seed]==0: raise ValueError('seed is outside the walkable surface')
    main=walk==walk[seed]
    wx,wz=np.asarray(wx,float),np.asarray(wz,float)
    taken=np.array(claims)
    for i,(x,z) in enumerate(positions,1):
        if np.any((taken==i)&main): continue
        d2=(wx-x)**2+(wz-z)**2
        valid=main&(d2<=radius**2)
        candidates=np.flatnonzero(valid)
        for j in candidates[np.argsort(d2.ravel()[candidates])[:attempts]]:
            k=taken.flat[j]
            if k and np.sum((taken==k)&main)<2:continue
            taken.flat[j]=i
            break
    return lab,taken


def refine_contact(grid,ratio,free,reachable,taken,target,x,z,radius,coarse_radius):
    """Assign one unclaimed neighbour if the fine cells of the old one are blocked."""
    if ratio<2 or ratio%2 or free.shape!=grid.shape or taken.shape!=reachable.shape:
        raise ValueError('require a fine grid and an even sampling ratio')
    if (grid.height,grid.width)!=tuple(size*ratio for size in taken.shape):
        raise ValueError('incompatible sample counts')
    u,v=(round(a/ratio) for a in grid.project(x,z))
    if u<2 or v<2 or u>=taken.shape[1]-2 or v>=taken.shape[0]-2:return
    h=ratio//2
    a,b=np.mgrid[(v-1)*ratio-h:(v+2)*ratio-h,(u-1)*ratio-h:(u+2)*ratio-h]
    j,k=(a+h)//ratio,(b+h)//ratio
    def distance(row,col):
        return np.hypot(row*grid.step+grid.origin[1]-z,col*grid.step+grid.origin[0]-x)
    dist=distance(a,b)
    allowed=free[a,b]&reachable[j,k]
    if np.any(allowed&(taken[j,k]==target)&(dist<=radius)):return
    valid=allowed&(taken[j,k]==0)&(dist<=radius)&(distance(j*ratio,k*ratio)<=coarse_radius)
    if valid.any():
        n=np.where(valid,dist,1e9).argmin()
        taken[j.flat[n],k.flat[n]]=target
        return float(dist.flat[n])
