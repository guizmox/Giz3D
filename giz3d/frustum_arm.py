"""ARMv4T frustum refinement of two indexed streams after LOD selection.
r8 = state, r9 = primary stream, r10 = scene base. Supply 32 stack bytes,
20 bytes of zeroed cache, Q16 yaw records (16 bytes), and lift in Q16.
Clear cache on every plan, heading, layout, or source geometry change.
Geometry uses XYZ signed shorts and 16-bit indices. Only static triangles
fully behind a shared plane can be dropped. Emits once per executable.
"""
from math import sin,cos,radians,ceil,isfinite
from dataclasses import dataclass
import struct
import numpy as np
Q=1<<14

@dataclass(frozen=True)
class FollowLens:
 horizontal: float
 vertical: float
 pitch: float
 max_lift: int
 distance: int
 offset: int
 guard: int
 reuse: int
 lift_shift: int=1

 def __post_init__(self):
  if not (0<self.horizontal<1 and 0<self.vertical<1 and isfinite(self.pitch)
          and 0<=self.max_lift<=90 and self.distance>0 and self.guard>=0
          and 0<=self.reuse<=127 and 1<=self.lift_shift<=16):
   raise ValueError("Invalid chase lens")

@dataclass(frozen=True)
class ClipState:
 rail: int
 reverse: int
 top: int
 dirty: int
 second: int
 yaw: int
 translation: int

@dataclass(frozen=True)
class StreamLayout:
 scratch: int
 span: int
 bank1: int
 aux: int
 first_aux: int
 stride: int
 aux_stride: int
 header: int=1024

 def __post_init__(self):
  if (min(self.scratch,self.bank1,self.aux)<0 or min(self.stride,self.aux_stride)<6
      or self.header<8 or self.span<=self.header or self.first_aux<=0
      or any(n%4 for n in (self.scratch,self.span,self.header))):
   raise ValueError("Invalid stream layout")

def pitch_table(lens):
 return b''.join(struct.pack('<hh',round(cos(a)*Q),round(sin(a)*Q))
                 for k in range(lens.max_lift*8+1)
                 for a in [radians(lens.pitch+k/8)])

def emit_clip(emit,add,layout,trig,pitch,cache,*,lens,state):
 # The input stream is retained in the lower half. If it overflows that
 # half, the original stream is used, without updating the clip cache.
 work=layout.scratch+layout.span
 slopes=add(pitch_table(lens))
 planes=add(bytes(68))
 emit(f''' ldr r0,[r8,#{state.rail}]
 cmp r0,#0
 bne clip17Done
 ldr r0,[r8,#{state.reverse}]
 cmp r0,#0
 ldreq r0,[r8,#{state.top}]
 movne r0,#0
 cmp r0,#0
 bne clip17Done
 ldr r1, ={cache}
 ldr r2,[r8,#{state.dirty}]
 cmp r2,#0
 bne clip17New
 ldr r0,[r1]
 cmp r0,#0
 beq clip17New
 ldr r2, ={pitch}
 ldr r2,[r2]
 ldr r3,[r1,#4]
 cmp r2,r3
 bne clip17New''')
 # Plan rebuilds invalidate the cache, including on heading or LOD changes.
 # Changing vertices disable reuse until the caller clears the dirty flag.
 # The plan key includes yaw. Pitch was checked above, so all four normals
 # are unchanged. Cache is safe if translation only decreases plane bias.
 # Any rejected vertex had negative distance and stays outside that plane.
 for j in range(3):
  emit(f''' ldr r2,[r8,#{state.translation+4*j}]
 ldr r3,[r1,#{8+4*j}]
 cmp r2,r3
 bne clip18Move''')
 emit(f'''clip18Reuse:
 ldr r9, ={work}
 add r9,r9,r10
 str r0,[r8,#{state.second}]
 b clip17Done
clip18Move:
 stmia sp,{{r4-r7}}''')
 for j in range(3):
  emit(f''' ldr r{j+2},[r8,#{state.translation+4*j}]
 ldr r5,[r1,#{8+4*j}]
 mov r{j+2},r{j+2},asr #16
 sub r{j+2},r{j+2},r5,asr #16''')
 # A conservative result can include now invisible triangles. Bound the
 # distance to the cached pose to keep stale work and cold pages short-lived.
 for reg in (2,4):
  emit(f''' add r5,r{reg},#{lens.reuse}
 cmp r5,#{lens.reuse*2}
 bhi clip18Stale''')
 emit(f' ldr r1, ={planes}')
 for j in range(4):
  emit(''' ldmia r1!,{r5-r7,r12}
 mul r12,r2,r5
 mla r12,r3,r6,r12
 mla r12,r4,r7,r12
 cmp r12,#0
 bgt clip18Stale''')
 emit(f''' ldmia sp,{{r4-r7}}
 b clip18Reuse
clip18Stale:
 ldmia sp,{{r4-r7}}
 ldr r1, ={cache}
clip17New:
 mov r0,#0
 str r0,[r1]
 ldr r2, ={work}
 mov r0,r9
 mov r1,#0
clip17Space:
 ldr r3,[r0]
 cmp r3,#0
 beq clip17EndSpace
 ldr r3,[r0,#4]
 ldr r12,[r0,#8]
 add r12,r12,r3,lsl #1
 cmp r12,r2
 bgt clip17Done
 add r0,r0,#12
 b clip17Space
clip17EndSpace:
 cmp r1,#0
 ldreq r0,[r8,#{state.second}]
 moveq r1,#1
 beq clip17Space
 ldr r0, ={pitch}
 ldr r0,[r0]
 cmp r0,#{lens.max_lift*65536}
 bhi clip17Done
 ldr r1, =8191
 tst r0,r1
 bne clip17Done
 ldr r1, ={cache}
 str r0,[r1,#4]
 add r1,r1,#8
 add lr,r8,#{state.translation}
 ldmia lr,{{r2,r3,r12}}
 stmia r1,{{r2,r3,r12}}
 stmia sp,{{r4-r8,r10-r11}}
 ldr r1,[r8,#{state.yaw}]
 mov r1,r1,lsr #8
 ldr r2,[r8,#{state.reverse}]
 cmp r2,#0
 eorne r1,r1,#128
 ldr r2, ={trig}
 add r2,r2,r1,lsl #4
 ldmia r2,{{r4,r5}}
 ldr r1, ={slopes}
 mov r12,r0,lsr #11
 ldr r1,[r1,r12]
 mov r2,r1,lsl #16
 mov r2,r2,asr #16
 mov r1,r1,asr #16
 ldr r6,[r8,#{state.translation}]
 ldr r7,[r8,#{state.translation+4}]
 ldr r8,[r8,#{state.translation+8}]
 mov r6,r6,asr #16
 mov r7,r7,asr #16
 mov r8,r8,asr #16
 ldr r3, ={planes}''')
 # r1,r2 = sin and cos of pitch in Q14; r4,r5 = sin and cos of yaw
 # in Q16. Planes expressed as F*forward + S*side + Y*height + bias.
 # Screen-space Y offset is -offset + (4 / 2**lift_shift)*lift.
 for side,vert in ((1,0),(-1,0),(0,1),(0,-1)):
  if side!=-1:
   emit(f''' ldr r12, ={round((lens.horizontal if side else lens.vertical)*Q)}
 mul r10,r2,r12
 mul r11,r1,r12
 mov r10,r10,asr #14
 mov r11,r11,asr #14
 rsb r11,r11,#0''')
   if vert:
    op='sub' if vert==1 else 'add'
    emit(f''' {op} r10,r10,r1
 {op} r11,r11,r2''')
  emit(f''' mul r12,r10,r4
 mul lr,r10,r5''')
  if side:
   a,b=('add','sub') if side==1 else ('sub','add')
   emit(f''' {a} r12,r12,r5,lsl #14
 {b} lr,lr,r4,lsl #14''')
  emit(f''' mov r12,r12,asr #16
 mov lr,lr,asr #16
 str r12,[r3],#4
 str r11,[r3],#4
 str lr,[r3],#4''')
  # Preserve r9, current descriptor. Fold the camera translation into bias.
  emit(f''' mul r12,r6,r12
 mla r12,r7,r11,r12
 mla r12,r8,lr,r12
 ldr lr, ={round((lens.distance*(lens.horizontal if side else lens.vertical)+lens.offset*vert+lens.guard)*Q)}
 add r12,r12,lr''')
  if vert:emit(f" {'sub' if vert==1 else 'add'} r12,r12,r0,lsr #{lens.lift_shift}")
  emit(' str r12,[r3],#4')
 emit(f''' mov r7,r9
 ldr r5, ={work}
 ldr r10,[sp,#20]
 add r5,r5,r10
 add r1,r5,#{layout.header}
clip17Material:
 ldr r6,[r7]
 str r6,[r5]
 cmp r6,#0
 beq clip17EndBank
 str r5,[sp,#28]
 ldr r8,[sp,#16]
 ldr r10,[sp,#20]
 ldr r3,[r8,#{state.second}]
 cmp r7,r3
 movlt r3,#0
 ldrge r3, ={layout.bank1}
 cmp r6,#{layout.first_aux}
 ldrge r3, ={layout.aux}
 movge r4,#{layout.aux_stride}
 movlt r4,#{layout.stride}
 add r3,r3,r10
 ldr r2,[r7,#4]
 ldr r0,[r7,#8]
 add r7,r7,#12
 str r7,[r5,#4]
 add r0,r0,r10
 add r2,r0,r2,lsl #1
 sub r12,r1,r10
 str r12,[r5,#8]
clip17Triangle:
 ldrh r11,[r0]
 ldrh r12,[r0,#2]
 cmp r11,r12
 beq clip17Skip''')
 def vertex():
  emit(''' mla r10,r11,r4,r3
 ldrsh r11,[r10,#2]
 ldrsh r12,[r10,#4]
 ldrsh r10,[r10]''')
 def signed_distance():
  emit(''' mla lr,r10,r6,r9
 mla lr,r11,r7,lr
 mlas lr,r12,r8,lr''')
 vertex()
 emit(f' ldr r5, ={planes}')
 for i in range(4):
  emit(' ldmia r5!,{r6-r9}')
  signed_distance()
  emit(' bmi clip17Outside')
 emit('''clip17Keep:
 ldrh r10,[r0]
 ldrh r11,[r0,#2]
 ldrh r12,[r0,#4]
 strh r10,[r1],#2
 strh r11,[r1],#2
 strh r12,[r1],#2
clip17Skip:
 add r0,r0,#6
 cmp r0,r2
 blt clip17Triangle
 ldr r5,[sp,#28]
 ldr r7,[r5,#4]
 ldr r10,[sp,#20]
 ldr r3,[r5,#8]
 sub r2,r1,r10
 subs r2,r2,r3
 beq clip17Material
 mov r2,r2,lsr #1
 str r2,[r5,#4]
 add r5,r5,#12
 b clip17Material
clip17Outside:''')
 # Rejection requires a separating plane for all three corners. A missed
 # rejection only adds work; it never creates a replacement or partial face.
 for offset in (2,4):
  emit(f' ldrh r11,[r0,#{offset}]')
  vertex()
  signed_distance()
  emit(' bpl clip17Keep')
 emit(f''' b clip17Skip
clip17EndBank:
 ldr r8,[sp,#16]
 ldr r3,[r8,#{state.second}]
 ldr r12, ={planes+64}
 cmp r7,r3
 addlt r5,r5,#4
 strlt r5,[r12]
 movlt r7,r3
 blt clip17Material
 ldmia sp,{{r4-r8,r10-r11}}
 ldr r9, ={work}
 add r9,r9,r10
 ldr r0,[r12]
 str r0,[r8,#{state.second}]
 ldr r1, ={cache}
 ldr r2,[r8,#{state.dirty}]
 cmp r2,#0
 streq r0,[r1]
clip17Done:''')

 return planes

def sphere(points,origin=None,*,margin,normal_bound):
 """Q14 sphere covering every supplied pose, including projection slack."""
 p=np.asarray(points,float)
 if p.ndim!=2 or p.shape[1]!=3 or not len(p) or margin<0 or normal_bound<1:
  raise ValueError("Invalid sphere input")
 centre=np.rint((p.max(0)+p.min(0))/2 if origin is None else origin)
 r=np.linalg.norm(p-centre,axis=1).max()
 return tuple(map(int,centre)),ceil((r+margin)*normal_bound*Q)

def reject_sphere(emit,planes,label,skip,*,scratch,scene_slot,stream_slot,bound=None,actors=None,actor_base=None,position_slot=None):
 if planes is None:return
 # The clipped list address also covers cache hits. On a hit each
 # cached plane is at least as permissive as its current counterpart.
 emit(f''' ldr r0,[r8,#{scene_slot}]
 ldr r1, ={scratch}
 add r0,r0,r1
 ldr r1,[r8,#{stream_slot}]
 cmp r0,r1
 bne keep18{label}''')
 if actors is None:
  centre,radius=bound
  for i,val in enumerate([*centre,radius]):emit(f' ldr r{i}, ={val}')
 else:
  emit(f''' ldr r0, ={actor_base}
 add r0,r0,r10
 sub r0,r9,r0
 ldr r1, ={actors}
 add r1,r1,r0,lsr #1
 ldr r12,[r1]
 ldr r3,[r1,#4]
 ldr lr,[r8,#{position_slot}]
 ldmia lr,{{r0-r2}}
 mov r0,r0,asr #16
 add r1,r12,r1,asr #16
 mov r2,r2,asr #16''')
 emit(f''' stmia sp,{{r4-r7}}
 ldr r12, ={planes}''')
 for j in range(4):
  emit(f''' ldmia r12!,{{r4-r7}}
 mla lr,r0,r4,r7
 mla lr,r1,r5,lr
 mla lr,r2,r6,lr
 cmn lr,r3
 blt reject18{label}''')
 emit(f''' ldmia sp,{{r4-r7}}
 b keep18{label}
reject18{label}:
 ldmia sp,{{r4-r7}}
 b {skip}
keep18{label}:''')
