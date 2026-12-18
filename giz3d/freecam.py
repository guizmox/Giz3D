"""Conservative horizontal cone for pitched cinematic cameras. Angle inputs in degrees."""
import math,struct
def coverage(tan_x,tan_y,pitch_max):
 denom=math.cos(math.radians(pitch_max))-tan_y*math.sin(math.radians(pitch_max))
 if denom<=0:raise ValueError("use full visibility at this pitch")
 return math.degrees(math.atan(tan_x/denom))
def table(tan_x,tan_y,pitch_max):
 half=math.ceil(coverage(tan_x,tan_y,pitch_max)+180/64+.5)
 if half>=90:raise ValueError('use full visibility')
 out=bytearray()
 for n in range(64):
  angles=[n*360/64+sign*(90-half) for sign in [1,-1]]
  normals=[round(4096*f(math.radians(a))) for a in angles for f in (math.sin,math.cos)]
  out.extend(struct.pack('<6i',*normals,*[4+round(a/22.5)%16 for a in angles]))
 return out
def arm(ptr,limit,position_slot,directions,sector):
 return f""" ldr r3,[r8,#{position_slot}]
 cmp r3,#0
 beq noShot
 ldr r1,[r3]
 cmp r1,#0
 rsblt r1,r1,#0
 cmp r1,#{limit*65536}
 bgt noShot
 ldr r1,[r3,#4]
 mov r1,r1,asr #8
 mov r3,#182
 mul r12,r1,r3
 add r12,r12,#131072
 mov r1,r12,asr #18
 rsb r1,r1,#32
 and r1,r1,#63
 ldr r0,[r8,#{sector}]
 add r0,r0,#805306368
 add r0,r0,r1,lsl #8
 add r1,r1,r1,lsl #1
 ldr r2, ={ptr}
 add r2,r2,r1,lsl #3
 ldr r1,[r2,#16]
 str r1,[r8,#{directions}]
 ldr r1,[r2,#20]
 str r1,[r8,#{directions+4}]
 b planLoaded
noShot:"""
