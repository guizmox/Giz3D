"""Offline palette skinning, time sampling and quantized rigid or deformable poses.

Matrices use column-vector semantics. The baked pose bank stores frame-major
XYZ shorts. Caller-defined clip names, bindings and inputs stay outside.
"""
import numpy as np
import struct


def skeleton(tracks,order=(0,1,2),*,skin=False):
    """Tracks contain parent, inverse bind, bind, Euler radians or local matrices, translations."""
    if skin:
        tracks=tuple(tracks)  # The inverse binds need a second pass.
    world=[]
    if sorted(order)!=[0,1,2]: raise ValueError('Euler axes')
    for parent,inv,bind,angles,translation in tracks:
        n=len(angles)
        if parent>=len(world) or (world and n!=len(world[0])):
            raise ValueError('parent order or inconsistent sample count')
        if np.shape(translation)!=(n,3) or n==0:
            raise ValueError('track data')
        m=np.tile(np.asarray(bind,float),(n,1,1))
        if np.shape(angles)==(n,3,3):
            # Absolute local basis, already expressed in the parent's frame.
            m[:,:3,:3]=angles
        elif np.shape(angles)==(n,3):
            for j in order:
                c=np.cos(angles[:,j])
                s=np.sin(angles[:,j])
                l,r=(j+1)%3,(j+2)%3
                rotation=np.tile(np.eye(4),(n,1,1))
                rotation[:,l,l]=rotation[:,r,r]=c
                rotation[:,l,r]=-s
                rotation[:,r,l]=s
                m=m@rotation
        else:
            raise ValueError('expected Euler triples or local 3x3 matrices')
        m[:,:3,3]=translation
        world.append(world[parent]@m if parent>=0 else m)
    if not world: raise ValueError('empty skeleton')
    if skin: return np.array([m@track[1] for m,track in zip(world,tracks)])
    return np.array(world)


def deform(xyz,weights,palette,normals=None):
    """Linear blend skinning. Optionally also skin the normals at frame zero."""
    n=len(xyz)
    if weights.shape!=(n,len(palette)) or not np.isfinite(weights).all():
        raise ValueError('incompatible weights')
    if normals is None:
        return np.einsum('nk,kfij,nj->nfi',weights,palette[:,:,:3],
                         np.c_[xyz,np.ones(n)],optimize=True)
    # Sparse evaluation keeps temporaries proportional to active influences.
    positions=np.zeros((n,palette.shape[1],3))
    transformed=np.zeros((n,3))
    for j,w in enumerate(weights.T):
        ix=np.where(w>0)[0]
        if len(ix):
            positions[ix]+=w[ix,None,None]*(np.c_[xyz[ix],np.ones(len(ix))]@palette[j,:,:3,:].transpose(0,2,1)).transpose(1,0,2)
            transformed[ix]+=w[ix,None]*(normals[ix]@palette[j,0,:3,:3].T)
    return positions,transformed


def reversible(rest,enter,loop,exit_clip,bind,joints,samples,window=(.1,.95)):
    """Bake a phase shared by all joints from monotonic displacement samples."""
    if samples<1 or rest.shape[1]!=1 or not 0<=window[0]<window[1]<=1:
        raise ValueError('transition parameters')
    def bones(clip):
        m=clip@bind[:,None]
        return m[list(joints),:,:3,3].transpose(1,0,2)
    neutral=bones(rest)[0]
    delta=bones(loop).mean(0)-neutral
    energy=(delta*delta).sum()
    if not np.isfinite(energy) or energy<=0:raise ValueError('no projected movement')
    def ramp(source):
        pos=((bones(source)-neutral)*delta).sum((1,2))/energy
        take=[j for j in range(len(pos)) if window[0]<pos[j]<window[1] and (not j or pos[j]>max(pos[:j]))]
        if len(take)<2: raise ValueError('insufficient transition samples')
        seq=np.concatenate((rest,source[:,take],loop[:,:1]),axis=1)
        t=np.r_[0,pos[take],1]
        q=(np.arange(samples)+.5)/samples
        b=np.searchsorted(t,q)
        alpha=((q-t[b-1])/(t[b]-t[b-1]))[None,:,None,None]
        return seq[:,b-1]*(1-alpha)+seq[:,b]*alpha
    transition=(ramp(enter)+ramp(exit_clip[:,::-1]))*.5
    return np.concatenate((transition,loop),axis=1)


def sample_loop(poses,samples):
    """Vertex-major samples including both endpoints. Omit repeated last frame."""
    if samples<1 or poses.shape[1]<2: raise ValueError('sample count')
    t=np.arange(samples)*(poses.shape[1]-1)/samples
    a=t.astype(int)
    blend=(t-a)[None,:,None]
    return poses[:,a]*(1-blend)+poses[:,a+1]*blend


def pose_bank(poses,scale):
    xyz=np.rint(poses.transpose(1,0,2)*scale)
    if scale<=0 or xyz.shape[-1]!=3 or not np.isfinite(xyz).all() or np.any((xyz<-32768)|(xyz>32767)):
        raise ValueError('pose range')
    return xyz.astype('<i2').tobytes()


def scale_bank(vertices,pivot,factors):
    """Bake an anchored deformation in the units of the input fixed point XYZ."""
    if len(vertices)==0 or not len(factors):raise ValueError('empty scale bank')
    vertices=np.asarray(vertices,dtype=float)
    samples=np.empty((len(factors),len(vertices),3),dtype='<i4')
    pivot=np.asarray(pivot,dtype=float)
    for j,s in enumerate(factors):
        q=np.rint(pivot+(vertices[:,:3]-pivot)*s)
        if not np.isfinite(q).all() or np.any((q<-(1<<31))|(q>=(1<<31))):raise ValueError('scale range')
        samples[j]=q
    return samples.tobytes()


def arm_interpolate(tracks,label,fraction_bits,*,source='r9',fraction_offset=20):
    """XYZ and roll are interpolated in Q16, other channels must remain static.

    Input shape (groups, frames, nodes, channels). ARM r0-r3 receive results.
    Do not touch the next frame when the fractional time is zero.
    """
    t=np.asarray(tracks,dtype=np.int64)
    if t.ndim!=4 or t.shape[1]<2 or t.shape[3]<4 or not 1<=fraction_bits<=16:
        raise ValueError('track dimensions')
    stride=t.shape[2]*t.shape[3]*4
    if stride+12>4095 or abs(np.diff(t[:,:,:,:4],axis=1)).max()*((1<<fraction_bits)-1)>=2**31:
        raise ValueError('stride or interpolation overflow')
    if not np.all(t[:,:,:,4:]==t[:,:1,:,4:]):raise ValueError('dynamic extra channels')
    out=f""" ldmia {source},{{r0-r3}}
 ldr r12,[sp,#{fraction_offset}]
 cmp r12,#0
 beq {label}"""
    for channel in range(4):
        out+=f"""
 ldr lr,[{source},#{stride+channel*4}]
 sub lr,lr,r{channel}
 mul lr,r12,lr
 add r{channel},r{channel},lr,asr #{fraction_bits}"""
    return out+'\n'+label+':'


def arm_actions(label,stride,*,action,phase,delta,output,idle_frames=48,periods=6,tick_shift=5):
    """Emit a reversible ARMv4T clip selector. r0 is the requested clip ID.

    Clip 0 is idle. Each other clip has as many entry frames as loop frames.
    The loop and idle sample periods are twice the entry period. An elapsed
    tick must not exceed the duration of a complete loop. Fields are byte
    offsets in the caller's r8 block, the output is a frame offset in bytes.
    """
    if periods not in (6,12,24,48) or not 1<=tick_shift<=12 or stride<=0:
        raise ValueError('unsupported clip layout')
    if not 2*periods<=idle_frames<=255:raise ValueError('idle frame count')
    if any(not 0<=off<=4095 or off%4 for off in (action,phase,delta,output)):
        raise ValueError('unaligned state offset')
    shift=(periods//3).bit_length()
    start=periods<<tick_shift
    cycle=start*2
    idle=idle_frames<<(tick_shift+1)
    if not any((idle & ~(255<<j))==0 for j in range(0,32,2)):
        raise ValueError('unencodable duration')
    return f""" ldr r1,[r8,#{action}]
 ldr r2,[r8,#{phase}]
 ldr r3,[r8,#{delta}]
 cmp r1,r0
 addeq r2,r2,r3
 beq {label}Choose
 cmp r1,#0
 moveq r2,r3,lsr #1
 beq {label}New
 cmp r2,#{start}
 movhi r2,#{start}
 subs r2,r2,r3
 bgt {label}Choose
 rsb r2,r2,#0
{label}New:
 mov r1,r0
 str r1,[r8,#{action}]
{label}Choose:
 cmp r1,#0
 beq {label}Idle
 cmp r2,#{start+cycle}
 subge r2,r2,#{cycle}
 cmp r2,#{start}
 movlt r3,r2,lsr #{tick_shift}
 movge r3,r2,lsr #{tick_shift+1}
 addge r3,r3,#{periods//2}
 add r1,r1,r1,lsl #1
 add r3,r3,r1,lsl #{shift}
 add r3,r3,#{idle_frames-2*periods}
 b {label}Set
{label}Idle:
 cmp r2,#{idle}
 subge r2,r2,#{idle}
 mov r3,r2,lsr #{tick_shift+1}
{label}Set:
 str r2,[r8,#{phase}]
 ldr r1, ={stride}
 mul r0,r3,r1
 str r0,[r8,#{output}]"""


def arm_envelope(pattern,*,amplitude,clock,output,levels=8,tick_shift=5,cap_shift=7):
    """Emit asymmetric attack and decay. r0 amplitude, r1 time step, r2 trigger.

    The modulation curve contains levels bytes in [0,levels]. The register
    block is addressed by r8; the selected deformation is in [0,levels).
    """
    if levels not in (2,4,8,16,32,64,128) or not 1<=tick_shift<=16 or not 1<=cap_shift<=8:
        raise ValueError('invalid envelope')
    cap=(1<<cap_shift)*(levels-1)//levels
    return f""" cmp r2,#0
 subeq r0,r0,r1
 addne r0,r0,r1,lsl #1
 cmp r0,#0
 movlt r0,#0
 cmp r0,#{cap}
 movgt r0,#{cap}
 str r0,[r8,#{amplitude}]
 ldr r1,[r8,#{clock}]
 mov r1,r1,lsr #{tick_shift}
 and r1,r1,#{levels-1}
 ldr r2, ={pattern}
 ldrb r1,[r2,r1]
 rsb r1,r1,#{levels}
 mul r2,r0,r1
 mov r2,r2,lsr #{cap_shift}
 str r2,[r8,#{output}]"""


def ballistic(start,displacement,base,height,roll,yaw,steps):
    """Pack a translated and rotating group in XYZ, roll, yaw Q16 records."""
    if steps<2 or not (len(start)==len(displacement)==len(height)==len(roll)==len(yaw)):
        raise ValueError('trajectory shape')
    out=bytearray()
    for step in range(steps):
        t=step/(steps-1)
        for j,(xx,yy,zz) in enumerate(start):
            x=xx+t*displacement[j][0]
            z=zz+t*displacement[j][1]
            y=base+(yy-start[0][1])*(1-t)+height[j]*4*t*(1-t)
            out.extend(struct.pack('<5i',*(int(v*65536) for v in (x,y,z,t*roll[j],yaw[j]))))
    return out


def fixed_matrices(poses):
    """Serialize a transformation track for GLES glLoadMatrixx.

    The host supplies mathematical matrices acting on column vectors.
    GLES consumes each matrix column by column, signed 16.16. One pose
    is exactly 64 bytes, so a sequence can be indexed with a single shift.
    """
    m = np.asarray(poses, dtype=float)
    if m.ndim != 3 or m.shape[1:] != (4, 4) or not len(m):
        raise ValueError('Expected one or more 4x4 matrices')
    raw = np.rint(m * 65536)
    if not np.isfinite(raw).all() or raw.min() < -2**31 or raw.max() >= 2**31:
        raise ValueError('Transform out of 16.16 range')
    return raw.transpose(0, 2, 1).astype('<i4').tobytes()


def clear_surface(poses, height, margin=0.):
    """Raise whole poses only as needed. Vertex-major V x F x XYZ in world space.

    The sampler takes two V x F arrays for the contact surface under the stored
    integer X,Z coordinates. Keep the original root motion for airborne frames.
    """
    points = np.array(poses, dtype=float, copy=True)
    if (points.ndim != 3 or points.shape[2] != 3 or not points.size
            or not np.isfinite(points).all() or not np.isfinite(margin) or margin < 0):
        raise ValueError('world poses and clearance')
    floor = np.asarray(height(np.rint(points[..., 0]), np.rint(points[..., 2])), float)
    if floor.shape != points.shape[:2] or not np.isfinite(floor).all():
        raise ValueError('surface samples')
    points[..., 1] += np.maximum(0., (floor + margin - points[..., 1]).max(axis=0))
    return points
