"""Offline cutout surfaces and sparse XZ contacts for fixed-function renderers.

Bake a source texture over two substrate colours instead of drawing another
translucent layer. Source alpha controls the mix, geometry controls coverage.
The same atlas coordinates drive the optional contact mask after quantisation.
"""
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt
from .materials import sample,dilate_rgb


def surface(size,points,occluders,source,*,deep,bank,width,period,inset=.75,ss=5):
    """Return one RGBA tile and normalised XZ coordinates. Distances are world units."""
    w,h=size
    xz=np.asarray(points)[:,[0,2]]
    lo=xz.min(0)
    span=np.ptp(xz,axis=0)
    if (span<=0).any() or min(w,h)<=2*inset or inset<.5 or min(period,width,ss)<=0:
        raise ValueError('invalid surface projection')
    if source.ndim!=3 or source.shape[-1]!=4:
        raise ValueError('RGBA source required')
    scale=(np.array(size)-2*inset)*ss/span
    # Compensate for the atlas inset at rasterisation time. Using the full
    # rectangle here displaces the bank by up to one texel after remapping.
    mask=Image.new('L',(w*ss,h*ss),255)
    pen=ImageDraw.Draw(mask)
    for tri in occluders:
        q=(tri[:,[0,2]]-lo)*scale+inset*ss-.5
        if (q.max(0)<0).any() or (q.min(0)>np.array(size)*ss).any():continue
        pen.polygon([tuple(t) for t in np.rint(q).astype(int)],0)
    z,x=np.indices((h*ss,w*ss))
    world=(np.stack((x,z),axis=-1)+.5-inset*ss)/scale+lo
    texel=sample(source.astype(float),world.reshape(-1,2)/period).reshape(h*ss,w*ss,4)
    d=distance_transform_edt(np.asarray(mask)>0,sampling=1/scale[::-1])
    weight=np.clip(d/width,0,1)[...,None]
    opacity=texel[...,3:]/255*(.52+.48*weight)
    substrate=(1-weight)*bank+weight*deep
    col=substrate*(1-opacity)+texel[...,:3]*opacity
    image=Image.fromarray(np.rint(col).clip(0,255).astype('u1'))
    image.putalpha(mask)
    tile=image.resize(size,Image.Resampling.LANCZOS)
    return dilate_rgb(tile), (xz-lo)/span


def projected_cover(grid,points,triangles,atlas,uv,threshold=.375):
    """Sample a planar XZ cutout at grid nodes using 4444 alpha and linear UVs."""
    if not 0<=threshold<=1:raise ValueError('alpha threshold')
    xz=np.asarray(points)[:,[0,2]]
    lo=xz.min(0)
    span=np.ptp(xz,axis=0)
    if (span<=0).any():raise ValueError('empty projection')
    scale=np.ptp(uv,axis=0)/span
    if not np.allclose((xz-lo)*scale+uv.min(0),uv):
        raise ValueError('non-affine UVs')
    z,x=np.indices(grid.shape)
    p=np.stack((x,z),axis=-1)*grid.step+grid.origin
    alpha=((np.asarray(atlas)[...,3]>>4)/15)[...,None]
    coverage=np.zeros(grid.shape,bool)
    for a,b,c in xz[triangles]:
        mat=np.array([b-a,c-a]).T
        if abs(np.linalg.det(mat))<1e-8:continue
        ij=np.array([a,b,c])
        region=((p>=ij.min(0))&(p<=ij.max(0))).all(-1)
        u,v=np.linalg.inv(mat)@(p[region]-a).T
        coverage[region]|=(u>=0)&(v>=0)&(u+v<=1)
    tc=uv.min(0)+(p[coverage]-lo)*scale
    coverage[coverage]=sample(alpha,tc)[:,0]>threshold
    return coverage


def sparse_offsets(wet,allowed,radius):
    """Compress deltas to the nearest visible surface at 2:1 resolution.

    wet is the fine grid. allowed marks coarse cell centres at odd fine
    coordinates. Each output byte stores signed X and Z in excess-8 nibbles.
    Empty 8x8 tiles cost one byte. Zero is reserved for an empty cell.
    """
    if np.any(np.array(wet.shape)!=np.array(allowed.shape)*2) or not 0<radius<=7:
        raise ValueError('incompatible grid or radius')
    h,w=allowed.shape
    if w%8 or h%8:raise ValueError('whole 8x8 tiles required')
    values=np.zeros(allowed.shape,'u1')
    if np.any(wet):
        dist,where=distance_transform_edt(~wet,return_indices=True)
        rows,cols=np.nonzero(allowed&(dist[1::2,1::2]<=radius))
        z,x=rows*2+1,cols*2+1
        dz,dx=where[:,z,x]-[z,x]
        values[rows,cols]=(dx+8)+16*(dz+8)
    tiles=values.reshape(h//8,8,w//8,8).transpose(0,2,1,3).reshape(-1,64)
    index=np.zeros(len(tiles),'u1')
    keys={}
    for i,tile in enumerate(tiles):
        if not tile.any():continue
        key=tile.tobytes()
        if key not in keys:
            if len(keys)>=255:raise ValueError('tile table overflow')
            keys[key]=len(keys)+1
        index[i]=keys[key]
    return index.tobytes()+b''.join(keys)
