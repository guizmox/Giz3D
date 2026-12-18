"""Offline contact shadows for Y-up meshes. No additional render passes."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def projected_shadow(parts, *, bounds, ground, size, layers, color=(0,0,0), bake_size=None):
    """Return a straight RGBA8 texture with a transparent one-pixel border.

    Pass (vertices, triangles) pairs and (xmin, zmin, xmax, zmax) bounds.
    Layers specify X and Z displacement per unit of height, Gaussian blur
    in supersampled pixels and opacity in the range 0..255.
    """
    x,z,right,far = bounds
    w,h = size
    if right<=x or far<=z or min(w,h)<3:
        raise ValueError('Invalid projection bounds, size or scale')
    parts = [(np.asarray(v,dtype=float),np.asarray(f)) for v,f in parts]
    pixels = bake_size or (4*w,4*h)
    ratio = np.array(pixels)/[right-x,far-z]
    alpha = np.zeros((h,w),float)
    for dx,dz,blur,opacity in layers:
        if blur<0 or not 0<=opacity<=255:
            raise ValueError('Invalid shadow layer')
        image = Image.new('L',pixels)
        pen = ImageDraw.Draw(image)
        for vertices,faces in parts:
            points = vertices[:,[0,2]].copy()
            points += (vertices[:,1:2]-ground)*[dx,dz]
            points = (points-[x,z])*ratio
            for face in faces:
                pen.polygon([tuple(pt) for pt in points[face]],fill=opacity)
        layer = np.asarray(image.filter(ImageFilter.GaussianBlur(blur)).resize(
            size,Image.Resampling.LANCZOS),float)
        alpha = alpha+layer-alpha*layer/255
    out = np.zeros((h,w,4),'u1')
    out[:,:,:3] = color
    out[1:-1,1:-1,3] = np.rint(alpha[1:-1,1:-1])
    return out
