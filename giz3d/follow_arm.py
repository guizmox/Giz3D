"""ARMv4T camera response for two packed obstacle layers and a terrain limit.

Inline sweep() followed by ease(). Use distinct label prefixes for each pair.
r0,r2 are world x,z in Q16. r9,r10 are sin,cos in Q16. r8 points to state.
The stack reserves 32 bytes. Supply a terrain limit at sp+24 in Q16 degrees
or store zero there. sp+16 is scratch. Clobbers r0-r3,r12,lr and flags.
"""
def _immediate(n):
 return 0<=n<2**32 and any((n>>k | n<<(32-k)) & 0xffffff00 == 0 for k in range(0,32,2))

def _prefix(label):
 if label and not (label.isascii() and label.isidentifier()):raise ValueError('invalid label')

def sweep(base,bits,plane=None,steps=7,*,width=512,depth=640,cell=64,
          origin=(-16384,-16384),step=80,hold=160,label=''):
 """base holds BarrierGrid.export(), bits holds bytes 1,2,4,...,128."""
 _prefix(label)
 if (any(type(v) is not int for v in (width,depth,cell,step,steps,hold,*origin)) or
     not 8<=width<=16384 or width&(width-1) or not 1<=depth<=16384 or
     not 1<=cell<=16384 or cell&(cell-1) or not 1<=step<=16384 or
     not 1<=steps<=255 or not 1<=hold<=255 or len(origin)!=2 or
     any(v%cell or not _immediate(abs(v//cell)) for v in origin)):
  raise ValueError('invalid barrier grid')
 if plane is None:plane=width*depth//8
 if type(plane) is not int or plane<width*depth//8:raise ValueError('overlapping layers')
 def shift_origin(reg,v):
  return f"{'add' if v<=0 else 'sub'} {reg},{reg},#{abs(v//cell)}"
 xoff,zoff=shift_origin('r3',origin[0]),shift_origin('lr',origin[1])
 stride=width.bit_length()-1
 shift=16+cell.bit_length()-1
 bound=f'cmp lr,#{depth}' if _immediate(depth) else f'ldr r1, ={depth}\n cmp lr,r1'
 addplane=f'add lr,lr,#{plane}' if _immediate(plane) else f'ldr r3, ={plane}\n add lr,lr,r3'
 advance='\n'.join(f' sub r{dst},r{dst},r{src},lsl #{n}' for dst,src in [(0,9),(2,10)]
                     for n in reversed(range(step.bit_length())) if step&(1<<n))
 return f''' mov r12,#{steps}
 mov r3,#0
 str r3,[sp,#16]
{label}checkBehind:
{advance}
 mov r3,r0,asr #{shift}
 {xoff}
 cmp r3,#{width}
 beq {label}nextRay12
 bhi {label}nextRay12
 mov lr,r2,asr #{shift}
 {zoff}
 {bound}
 beq {label}nextRay12
 bhi {label}nextRay12
 add r3,r3,lr,lsl #{stride}
 ldr lr, ={base}
 add lr,lr,r3,lsr #3
 and r3,r3,#7
 ldr r1, ={bits}
 ldrb r1,[r1,r3]
 ldrb r3,[lr]
 tst r1,r3
 beq {label}nextRay12
 {addplane}
 ldrb r3,[lr]
 tst r1,r3
 bne {label}raisePitch
 mov r3,#1
 str r3,[sp,#16]
{label}nextRay12:
 subs r12,r12,#1
 bne {label}checkBehind
 mov r0,#0
 b {label}easePitch
{label}raisePitch:
 mov r0,#{hold}'''

def ease(pitchState,*,elapsed,paused,pitch,cap=128,high_degrees=60,
         low_shift=20,speed_shift=13,label=''):
 """Return pitch in r0. pitchState points to a 16-byte zeroed record.
 elapsed and paused are word offsets in r8. Rise 3x faster than descent.
 low_shift sets the Q16 shift of a partial lift. Terrain wins immediately.
 """
 _prefix(label)
 high=high_degrees*65536
 if (any(type(v) is not int for v in (elapsed,paused,cap,high_degrees,low_shift,speed_shift)) or
     any(not 0<=off<=4092 or off%4 for off in (elapsed,paused)) or
     not 1<=cap<=255 or not 0<=pitch<pitch+high_degrees<90 or
     not 16<=low_shift<=22 or (1<<low_shift)>high or not 8<=speed_shift<=18):
  raise ValueError('invalid pitch response')
 return f'''{label}easePitch:
 ldr r2, ={pitchState}
 ldr r3,[r2]
 ldr r1,[r8,#{elapsed}]
 ldr r12,[r8,#{paused}]
 cmp r12,#0
 movne r1,#0
 cmp r1,#{cap}
 movhi r1,#{cap}
 cmp r0,#0
 ldreq r0,[r2,#12]
 subseq r0,r0,r1
 movlt r0,#0
 str r0,[r2,#12]
 cmp r0,#0
 movgt r0,#{high}
 ble {label}cameraLow12
 b {label}cameraEase12
{label}cameraLow12:
 ldr r0,[sp,#16]
 mov r0,r0,lsl #{low_shift}
{label}cameraEase12:
 sub r12,r3,r1,lsl #{speed_shift}
 add r3,r3,r1,lsl #{speed_shift+1}
 add r3,r3,r1,lsl #{speed_shift}
 cmp r0,r12
 movlt r0,r12
 cmp r0,r3
 movgt r0,r3
 @ Clear the lower frustum immediately, descend with the normal easing.
 ldr r3,[sp,#24]
 cmp r0,r3
 movlt r0,r3
 str r0,[r2]
 ldr r1, ={round(pitch*65536)}
 add r0,r0,r1'''
