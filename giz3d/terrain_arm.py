"""ARMv4T reader for terrain_camera.ProbeSet. No mesh pointers or scene globals."""
from dataclasses import dataclass
import struct
import numpy as np
from .terrain_camera import ProbeSet

@dataclass(frozen=True)
class ByteField:
    width:int
    depth:int
    spacing:int
    x_stride:int
    z_stride:int
    def __post_init__(self):
        if (min(self.width,self.depth)<2 or self.width%8 or self.width>256
            or self.depth>256 or not 1<=self.x_stride<self.z_stride or self.z_stride+self.x_stride>4095
            or self.z_stride<self.x_stride*self.width
            or any(t<=0 or t&(t-1) for t in (self.width,self.spacing,self.x_stride,self.z_stride))
            or not 2<=self.spacing<=32768):
            raise ValueError('expected power-of-two pitch, strides and grid width')

def arm_probes(add,field,spec,grid,label='Terrain'):
    """Inline with r0/r2 = local X/Z in integer units, r9/r10 = heading
    sin/cos in Q16, r1 = grid address. Result r0 in Q16 degrees.
    Preserves r4..r11, uses sp[0:24]. Supply a byte allocator returning addresses.
    """
    if not label.isidentifier() or not label.isascii():raise ValueError('invalid label')
    if grid.shape!=(field.depth,field.width):raise ValueError('grid dimensions')
    if len(spec.curves)>128 or not len(spec.probes):raise ValueError('probe count')
    # ProbeSet.minimum clamps non-positive deltas to column zero. Even
    # level ground may need lift when the lens has a low vertical offset.
    baseline=int(spec.curves[spec.probes[:,2],0].max())
    mask=add(spec.mask(grid,field.spacing).tobytes())
    curves=add(spec.curves.tobytes())
    data=[(0,0,-1),*spec.probes.tolist()]
    points=add(b''.join(struct.pack('<hhHH',d,s,max(0,c)*256,i==len(data)-1)
                         for i,(d,s,c) in enumerate(data)))
    n=field.spacing
    a,b=field.x_stride,field.z_stride
    shift=lambda t:t.bit_length()-1
    xs,zs=shift(a),shift(b)
    sh=shift(n)
    # Negatives or beyond the last grid cell take the fully clamped path.
    return f""" mov r3,r0,asr #{sh}
 cmp r3,#{field.width-1}
 bhi {label}Start
 mov r12,r2,asr #{sh}
 cmp r12,#{field.depth-1}
 bhi {label}Start
 add r3,r3,r12,lsl #{shift(field.width)}
 ldr lr, ={mask}
 add lr,lr,r3,lsr #3
 ldrb lr,[lr]
 and r3,r3,#7
 @ Read a byte-table bit mask, no register-controlled shift required.
 ldr r12, ={add(bytes([1<<i for i in range(8)]))}
 ldrb r3,[r12,r3]
 tst lr,r3
 moveq r0,#0
 beq {label}Done
{label}Start:
 stmia sp,{{r4-r7,r11}}
 mov r4,r0
 mov r5,r2
 mov r6,r1
 ldr r7, ={points}
 mov r3,#{baseline}
 str r3,[sp,#20]
 b {label}Sample
{label}Next:
 ldrsh r1,[r7]
 ldrsh r3,[r7,#2]
 mul r12,r1,r9
 mul r0,r3,r10
 sub r0,r0,r12
 add r0,r4,r0,asr #16
 mul lr,r1,r10
 mla r2,r3,r9,lr
 sub r2,r5,r2,asr #16
{label}Sample:
 @ At the far edge keep the last vertex and use the preceding cell
 @ with local coordinate n. Match sample_grid on the upper triangle.
 cmp r0,#0
 movlt r0,#0
 ldr r12, ={(field.width-1)*n}
 cmp r0,r12
 movge r0,r12
 movge r1,#{field.width-2}
 movlt r1,r0,lsr #{sh}
 cmp r2,#0
 movlt r2,#0
 ldr r12, ={(field.depth-1)*n}
 cmp r2,r12
 movge r2,r12
 movge r3,#{field.depth-2}
 movlt r3,r2,lsr #{sh}
 sub r0,r0,r1,lsl #{sh}
 sub r2,r2,r3,lsl #{sh}
 add r1,r6,r1,lsl #{xs}
 add r1,r1,r3,lsl #{zs}
 add r3,r0,r2
 cmp r3,#{n}
 bgt {label}Upper
 ldrb r3,[r1]
 ldrb r12,[r1,#{a}]
 ldrb lr,[r1,#{b}]
 b {label}Interpolate
{label}Upper:
 rsb r0,r0,#{n}
 rsb r2,r2,#{n}
 ldrb r3,[r1,#{a+b}]
 ldrb r12,[r1,#{b}]
 ldrb lr,[r1,#{a}]
{label}Interpolate:
 sub r12,r12,r3
 sub lr,lr,r3
 mov r3,r3,lsl #{sh}
 mla r1,r0,r12,r3
 mla r3,r2,lr,r1
 ldr r1, ={points}
 cmp r7,r1
 moveq r11,r3
 beq {label}Continue
 sub r3,r3,r11
 cmp r3,#0
 ble {label}Continue
 add r3,r3,#{n}
 sub r3,r3,#1
 ldrh r1,[r7,#4]
 add r1,r1,r3,lsr #{sh}
 ldr r12, ={curves}
 ldrb r1,[r12,r1]
 ldr r3,[sp,#20]
 cmp r1,r3
 strgt r1,[sp,#20]
{label}Continue:
 ldrh r3,[r7,#6]
 add r7,r7,#8
 cmp r3,#0
 beq {label}Next
 ldr r0,[sp,#20]
 mov r0,r0,lsl #15
 ldmia sp,{{r4-r7,r11}}
{label}Done:"""
