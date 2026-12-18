"""Offline material filtering and light baking. No runtime texture switches per LOD."""
import numpy as np
from PIL import Image,ImageFilter
from scipy.ndimage import gaussian_filter

def prefilter_periodic(data, *, u=0., v=0.):
    """Band-limit tiling colour along one or both UV axes at build time.
    The alpha channel is unchanged. Input is a uint8 RGB or RGBA array.
    """
    src=np.asarray(data)
    if src.ndim!=3 or src.shape[2] not in (3,4) or src.dtype!=np.uint8:
        raise ValueError('expected RGB(A) bytes')
    if not np.all(np.isfinite([u,v])) or min(u,v)<0:
        raise ValueError('expected nonnegative filter widths')
    out=src.copy()
    smooth=gaussian_filter(src[:,:,:3].astype(float),(v,u,0.),mode='wrap')
    out[:,:,:3]=np.rint(smooth).clip(0,255).astype('u1')
    return out

def reduce_texture(data,size,amount):
 dims=(size,size) if isinstance(size,int) else size
 image=Image.fromarray(data).resize(dims,Image.Resampling.LANCZOS)
 # Soft local contrast after reduction; keep alpha intact.
 if not amount:return image
 rgb=image.convert('RGB').filter(ImageFilter.UnsharpMask(radius=1.05,percent=amount,threshold=4))
 if 'A' in image.getbands():rgb.putalpha(image.getchannel('A'))
 return rgb

def sample(im,uv):
 h,w=im.shape[:2]
 u,v=(uv*[w,h]-.5).T
 x=np.floor(u).astype(int);y=np.floor(v).astype(int)
 a=(u-x)[:,None];b=(v-y)[:,None]
 return ((1-a)*im[y%h,x%w]+a*im[y%h,(x+1)%w])*(1-b)+((1-a)*im[(y+1)%h,x%w]+a*im[(y+1)%h,(x+1)%w])*b

def detail_tint(fine_image,wide_image,uv,bias=56,limits=(.78,1.15)):
 # Retain low frequencies of the source on collapsed faces. Bounded gain
 # relative to the parent mip avoids double modulation of the albedo.
 fine=sample(fine_image,uv)
 wide=sample(wide_image,uv)
 return np.clip((fine+bias)/(wide+bias),*limits)-1

def architectural(points,colors,falloff=250,shadow=.12,tint=(1,.996,.984)):
 h=points[:,1]-points[:,1].min()
 # Ground contact attenuates lower vertices; normals already supply sun term.
 return colors*(1-shadow*np.clip(1-h/falloff,0,1))[:,None]*tint

def transport(albedo,src,uv,norm,mix=.52,sky_tint=(8,9,10)):
 # Project texture colour onto the existing vertex stream. Keep body tint,
 # preserving fine contrast at the windows, tyres and hubs.
 avg=src.mean((0,1))
 modulation=np.clip((sample(src,uv)+32)/(avg+32),.58,1.42)
 sky=np.clip(norm[:,1:2],0,1)
 return albedo*(1-mix+mix*modulation)+sky**3*sky_tint

def foliage_light(rgb,gain,minimum=.32):
 # Keep the source vertex lighting, with a bounded exposure for fixed-function modulation.
 return np.clip(rgb[:,:3]*gain,minimum,1.)*255

def dilate_rgb(image,threshold=16):
 # Only RGB outside the cutout is extended. Bilinear taps near a transparent edge
 # receive the colour of the nearest leaf without widening the alpha silhouette.
 from scipy.ndimage import distance_transform_edt
 tex=np.array(image)
 gap=tex[:,:,3]<threshold
 if gap.any() and not gap.all():
  y,x=distance_transform_edt(gap,return_distances=False,return_indices=True)
  tex[gap,:3]=tex[y[gap],x[gap],:3]
 return Image.fromarray(tex)

def vertex_irradiance(xyz, uv, light, white, precision=10.):
    """Sample a periodic RGB lightmap. Average seam duplicates in position bins."""
    xyz,uv,white = np.asarray(xyz), np.asarray(uv), np.asarray(white)
    if (xyz.ndim!=2 or xyz.shape[1]!=3 or len(xyz)==0 or uv.shape!=(len(xyz),2)
        or np.ndim(light)!=3 or light.shape[2]!=3 or precision<=0 or np.any(white<=0)):
        raise ValueError("invalid lightmap or vertex data")
    level = np.clip(sample(light,uv)/white,0,1)
    _,inv = np.unique(np.rint(xyz*precision).astype(int),axis=0,return_inverse=True)
    inv = inv.ravel()
    sums = np.zeros((inv.max()+1,3))
    np.add.at(sums,inv,level)
    return np.rint(255*(sums/np.bincount(inv)[:,None])[inv])

def expose(image,gain,blur=0.):
    """Bake a diffuse gain into RGB only. Blur wraps around a repeated texture."""
    a = np.array(image,dtype=float)
    if a.ndim!=3 or a.shape[-1] not in (3,4) or blur<0:raise ValueError('RGB(A) expected')
    if blur:a[:,:,:3] = gaussian_filter(a[:,:,:3],(blur,blur,0),mode='wrap')
    a[:,:,:3] *= gain
    return Image.fromarray(np.rint(a).clip(0,255).astype('u1'))

def rgb565(image,dither=False):
    """Opaque 16-bit little-endian texels with optional stationary 8x8 Bayer dither."""
    data=np.asarray(image)
    if data.ndim!=3 or data.shape[2] not in (3,4) or data.dtype!=np.uint8:
        raise ValueError('expected 8-bit RGB(A) pixels')
    if data.shape[2]==4 and not (data[:,:,3]==255).all():
        raise ValueError('translucent RGB565 texture')
    v = data[:,:,:3].astype(float)*[31,63,31]/255
    if dither:
        b = np.array([[0.]])
        for i in range(3):b = np.block([[4*b,4*b+2],[4*b+3,4*b+1]])
        y,x = np.indices(v.shape[:2])
        v += ((b[y%8,x%8]+.5)/64-.5)[:,:,None]
    r,g,b = np.rint(v).astype('<u2').transpose(2,0,1)
    return ((r<<11)|(g<<5)|b).astype('<u2',copy=False).tobytes()

def rgba4444(image):
    """Four high-order nibbles per little-endian texel. R occupies bits 15:12."""
    a=np.asarray(image)
    if a.ndim!=3 or a.shape[2]!=4:raise ValueError('RGBA expected')
    r,g,b,alpha=(a.astype('<u2')>>4).transpose(2,0,1)
    return ((r<<12)|(g<<8)|(b<<4)|alpha).astype('<u2',copy=False).tobytes()

def pack16(image,dither=False):
    """Return layout and payload. Transparent texels never lose their alpha."""
    a=np.asarray(image)
    if a.ndim!=3 or a.shape[2] not in (3,4) or a.dtype!=np.uint8:
        raise ValueError('expected 8-bit RGB(A) pixels')
    if a.shape[2]==4 and not (a[:,:,3]==255).all():return 'RGBA4444',rgba4444(a)
    return 'RGB565',rgb565(a,dither)


def cutout_edges4444(image):
    """Extend adjacent RGB into texels that pack to zero alpha on a repeat page.

    Bilinear filtering samples RGB before the alpha test. Weight axial neighbours
    more than diagonals and favour solid colours over noisy low-alpha taps.
    Never change alpha or a texel with nonzero packed alpha.
    """
    from scipy.ndimage import convolve
    a=np.array(image)
    if a.ndim!=3 or a.shape[-1]!=4 or a.dtype!=np.uint8:raise ValueError('RGBA bytes expected')
    opacity=(a[:,:,3:]>>4).astype(float)
    if opacity.min()>0:return image
    kernel=np.array([[1.,4.,1.],[4.,0.,4.],[1.,4.,1.]])[:,:,None]
    weight=convolve(opacity**3,kernel,mode="wrap")
    rgb=convolve(a[:,:,:3]*opacity**3,kernel,mode="wrap")
    gap=(opacity[:,:,0]==0)&(weight[:,:,0]>0)
    a[gap,:3]=np.rint(rgb[gap]/weight[gap])
    return Image.fromarray(a)
