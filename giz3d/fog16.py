"""Conservative eye-depth limit for additive RGB under black linear fog.
The eye translates by -back after rotation. Input is a whole source group.
Only valid for the specified chase pitch, unit Z scale and a yaw in Q16.
"""
from math import hypot,cos,sin,radians,ceil
def limit(end,back,pitch,vertices,centres,translate_y_max):
 assert 0<=pitch<85 and end>back
 a=radians(pitch)
 reach=max(hypot(x-cx,z-cz)+(y+translate_y_max)*sin(a)/cos(a)
           for vs,(cx,cz) in zip(vertices,centres,strict=True) for x,y,z in vs)
 # Extra 64 units cover snapped XZ, Q16 sin/cos and fixed-point fog rounding.
 return ceil((end-back)/cos(a)+reach+64)
def reject(threshold,skip):
 assert 0<threshold<16384
 return f""" cmp r12,#0
 beq copySource16
 ldr r2,[r12]
 mul r3,r0,r2
 ldr r2,[r12,#4]
 mla r3,r1,r2,r3
 ldr r2, ={threshold<<16}
 cmp r3,r2
 bgt {skip}
copySource16:"""
