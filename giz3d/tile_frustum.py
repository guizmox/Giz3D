"""Conservative AABB-plane support, four vertices per static ground page.
The cached normals must be inward, in Q12. Bias absorbs rounding and ground slope.
The caller bypasses this for cameras without a horizontal pair of planes.
"""
import numpy as np
def bounds(buf):
 xz=np.frombuffer(buf,'<i2').reshape(-1,4,8)[:,:,[0,2]].astype('<i4')
 return np.concatenate([xz.min(1),xz.max(1)],axis=1).astype('<i4').tobytes()
def reject(table,planes,skip,guard=128):
 # r10 = four times the tile number. No persistent registers clobbered.
 s=f''' ldr r12, ={table}
 add r12,r12,r10,lsl #2'''
 for i in [0,4]:
  s+=f'''
 ldr r2,[r8,#{planes+i}]
 ldr r3,[r8,#{planes+8+2*i}]
 cmp r3,#0
 ldrlt r0,[r12]
 ldrge r0,[r12,#8]
 mla r2,r0,r3,r2
 ldr r3,[r8,#{planes+12+2*i}]
 cmp r3,#0
 ldrlt r0,[r12,#4]
 ldrge r0,[r12,#12]
 mla r2,r0,r3,r2
 cmn r2,#{guard*4096}
 blt {skip}'''
 return s
