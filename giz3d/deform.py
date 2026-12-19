"""Sparse, event-driven vertex poses for native indexed meshes."""
import struct
import numpy as np
from .hog import asset


def stages(mesh, poses):
    """Bake two alternate positions per vertex. Units match the packed mesh.

    Rows store a byte offset followed by the original and both replacement
    halfwords. No index, colour or UV needs to change at runtime.
    """
    raw=np.frombuffer(mesh.vertices,'<i2').reshape(-1,mesh.stride//2)
    xyz=raw[:,:3].astype(float)
    frames=[xyz]
    for pose in poses:
        points=np.rint(pose(xyz.copy()))
        if (points.shape!=xyz.shape or not np.isfinite(points).all()
                or points.min()<-32768 or points.max()>32767):
            raise ValueError('Pose must preserve vertex count and signed short range')
        frames.append(points)
    if len(frames)!=3:
        raise ValueError('Supply two alternate poses')
    data=bytearray()
    for i,axis in np.argwhere(np.any(np.array(frames)!=xyz,axis=0)):
        offset=i*mesh.stride+axis*2
        if offset>65534:
            raise ValueError('Split large deformable meshes into 64 KiB parts')
        data.extend(struct.pack('<Hhhh',offset,*(int(v[i,axis]) for v in frames)))
    return bytes(data)


def draw_staged(image,call,mesh,channels):
    """Draw a private instance. Channels map state offsets to sparse pose data."""
    vertex=asset(image,'shell.vtx',mesh.vertices)
    seen=set()
    for field,rows in channels:
        if not rows or len(rows)%8 or field%4 or not 0<=field<4096:
            raise ValueError('Expected non-empty pose data and aligned field')
        for off,orig,_,_ in struct.iter_unpack('<Hhhh',rows):
            if (off in seen or off%2 or off%mesh.stride>=6 or off>=len(mesh.vertices)
                    or struct.unpack_from('<h',mesh.vertices,off)[0]!=orig):
                raise ValueError('Invalid or overlapping vertex channel')
            seen.add(off)
        start=asset(image,'pose.bin',rows)
        cached=image.add(bytes(4))
        # Persist the last applied stage outside the resettable state. A restart
        # therefore also restores the original values in the writable vertex array.
        image.emit(f""" ldr r0,[r8,#{field}]
 cmp r0,#2
 movgt r0,#2
 ldr r1, ={cached}
 ldr r2,[r1]
 cmp r2,r0
 beq poseDone{cached}
 str r0,[r1]
 add r0,r0,#1
 mov r0,r0,lsl #1
 ldr r1, ={start}
 ldr r2, ={vertex}
 ldr r3, ={start+len(rows)}
poseStep{cached}:
 ldrh lr,[r1,r0]
 ldrh r12,[r1]
 strh lr,[r2,r12]
 add r1,r1,#8
 cmp r1,r3
 blt poseStep{cached}
poseDone{cached}:""")
    mesh.bind(call,vertex)
    call('glDrawElements',4,len(mesh.indices)//2,5123,asset(image,'shell.idx',mesh.indices))
