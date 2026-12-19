"""Conservative horizontal frustum planes for fixed-pitch, yaw-only cameras."""
from giz3d.hog import asset
import math
import struct
import numpy as np
from .game import ChaseCamera

Q = 16384


def groups(mesh, camera):
    """Group quantized triangles by centroid. Coordinate bounds include all corners."""
    pitch = math.radians(camera.pitch if isinstance(camera,ChaseCamera) else 0)
    distance = getattr(camera, 'distance', 0)
    k = .75 * math.cos(pitch)
    s = .75 * math.sin(pitch)
    yaw = np.arange(256)*math.tau/256
    dx,dz = np.sin(yaw),-np.cos(yaw)
    # Visible points satisfy both dot products + vertical and distance terms >= 0.
    planes = np.rint(Q*np.stack([k*dx-dz,k*dz+dx,k*dx+dz,k*dz-dx],axis=1)).astype('<i4')
    xyz = np.frombuffer(mesh.vertices,'<i2').reshape(-1,mesh.stride//2)[:,:3].astype(float)/64
    faces = np.frombuffer(mesh.indices,'<u2').reshape(-1,3)
    coords = xyz[faces]
    tiles = np.floor(coords.mean(axis=1)[:,[0,2]]/24)
    tiles[np.ptp(coords[:,:,[0,2]],axis=1).max(axis=1)>18] = -100
    _,ids = np.unique(tiles,axis=0,return_inverse=True)
    ids = ids.ravel()
    clusters=[]
    for i in range(ids.max()+1):
        chosen = ids==i
        points = coords[chosen].reshape(-1,3)
        flat = points[:,[0,2]]
        center = np.rint((flat.max(0)+flat.min(0))/2).astype(int)
        radius = np.linalg.norm(flat-center,axis=1).max()
        height = camera.height+camera.target.position[1]-points[:,1]
        # Three meters cover floor rounding of the actor and Q14 plane error.
        pad = math.ceil(Q*(math.hypot(1,k)*radius + k*distance + max(s*height) + 3))
        clusters.append((int(center[0]),int(center[1]),pad,faces[chosen].tobytes()))
    return planes,clusters


def draw_static(image, call, mesh, camera, enabled, lag=None):
    planes,clusters = groups(mesh,camera)
    vertex=asset(image,'world.vtx',mesh.vertices)
    mesh.bind(call,vertex)
    if not enabled:
        data=b''.join(g[-1] for g in clusters)
        call('glDrawElements',4,len(data)//2,5123,asset(image,'world.idx',data))
        return 1
    table=image.add(planes.tobytes())
    records=b''.join(struct.pack('<iiiII',x,z,pad,len(indices)//2,asset(image,'world.idx',indices))
                     for x,z,pad,indices in clusters)
    first=image.add(records)
    # r9 addresses two normals and r10 a 20-byte record. WinCE preserves both.
    image.emit(' ldr r0,[r8,#8]')
    if lag is not None:
        image.emit(f' ldr r1,[r8,#{lag}]\n sub r0,r0,r1')
    image.emit(f""" add r0,r0,#32768
 mov r0,r0,lsr #16
 and r0,r0,#255
 ldr r9, ={table}
 add r9,r9,r0,lsl #4
 ldr r10, ={first}
gameTile:
 ldr r0,[r8]
 ldr r1,[r8,#4]
 ldr r2,[r10]
 ldr r3,[r10,#4]
 sub r0,r2,r0,asr #16
 sub r1,r3,r1,asr #16""")
    for off in (0,8):
        image.emit(f""" ldr r2,[r9,#{off}]
 ldr r3,[r9,#{off+4}]
 mul r12,r0,r2
 mla r2,r1,r3,r12
 ldr r3,[r10,#8]
 adds r2,r2,r3
 bmi gameNextTile""")
    image.emit(" ldr r1,[r10,#12]\n ldr r3,[r10,#16]")
    call('glDrawElements',4,'r1',5123,'r3')
    image.emit(f"""gameNextTile:
 add r10,r10,#20
 ldr r0, ={first+len(records)}
 cmp r10,r0
 blt gameTile""")
    return len(clusters)
