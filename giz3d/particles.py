"""Offline particle streams, indexed emitter masks and ballistic flashes."""
from random import Random
import math
import struct
from . import illumination


def puff(buf,xx,yy,zz,rad,angle,c,s,*,columns=2,rows=2,side=32,gutter=1):
    """Emit an upright sprite with inset UVs from a regular atlas."""
    if min(columns,rows,side)<1 or not 0<=s<columns*rows or not 0<=gutter<side/2:
        raise ValueError('atlas region')
    for i,k in ((0,0),(1,0),(0,1),(1,1)):
        u=round((s%columns*side+i*(side-2*gutter)+gutter)*65536/(columns*side))
        v=round((s//columns*side+k*(side-2*gutter)+gutter)*65536/(rows*side))
        buf.extend(struct.pack('<4h4Bii',round(xx+rad*(2*i-1)*math.cos(angle)),round(yy+rad*(1-2*k)),round(zz+rad*(2*i-1)*math.sin(angle)),0,*c,u,v))


def fragment(buf,center,angle,color,uv,points,shear=0):
    """Emit a rotating triangle with constant atlas colour and optional depth shear."""
    x,y,z=center
    c,s=math.cos(angle),math.sin(angle)
    if len(points)!=3:raise ValueError('triangle required')
    for u,v in points:
        buf.extend(struct.pack('<4h4Bii',round(x+u*c-v*s),round(y+u*s+v*c),
                               round(z+u*shear),0,*color,*uv))


def mask_table(add,fixed_quads,counts):
    """Pack draw descriptors for each subset of up to eight triangle emitters."""
    if not 0<=len(counts)<=8 or min((fixed_quads,*counts))<0 or 4*fixed_quads+sum(counts)*3>65536:
        raise ValueError('index budget')
    table=bytearray()
    for bits in range(1<<len(counts)):
        ids=[4*i+j for i in range(fixed_quads) for j in (0,1,2,2,1,3)]
        offset=fixed_quads*4
        for bit,n in enumerate(counts):
            if bits&(1<<bit):ids.extend(range(offset,offset+n*3))
            offset+=n*3
        table.extend(struct.pack('<2I',len(ids),add(struct.pack('<%dH'%len(ids),*ids))))
    return add(table)


def burst(*,seed,count,steps,dt,horizontal,vertical,gravity,rgb,flash,
          origin_radius=26,trail=.021,width=(16,14),phase=.35,profile=0):
    """Return additive XYZ/RGBA/UV quads, two perpendicular flash planes per step.

    flash(frame,fade) supplies (half_width,half_height,RGB). Randomness is
    local to this stream, so independent emitters always bake identically.
    """
    if count<1 or steps<1 or dt<=0 or (count+2)*4>65536:raise ValueError('burst dimensions')
    rng=Random(seed)
    paths=[]
    for i in range(count):
        a=(i+rng.random()*.55)*math.tau/count
        paths.append((math.sin(a),math.cos(a),rng.uniform(*horizontal),rng.uniform(*vertical)))
    frames=bytearray()
    for frame in range(steps):
        t=(frame+phase)*dt
        fade=min(1.,(steps-frame)/(steps*.5))**.8
        w=width[0]+width[1]*fade
        for u,v,speed,up in paths:
            x=u*(origin_radius+t*speed)
            z=v*(origin_radius+t*speed)
            y=up*t-(gravity*.5)*t*t
            dx=u*speed*trail
            dz=v*speed*trail
            dy=(up-gravity*t)*trail
            points=[(x+q*dx+h*w*v,y+q*dy+h*w*.55,z+q*dz-h*w*u)
                    for q in (-1,1) for h in (-1,1)]
            illumination.emit_quad(frames,points,tuple(round(c*fade) for c in rgb),profile)
        half_x,half_y,glow=flash(frame,fade)
        for axis in (0,1):illumination.vertical(frames,0,0,0,half_x,half_y,glow,axis,profile)
    return frames
