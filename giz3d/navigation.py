"""Small visibility graphs for fixed-step ARM actors, in the horizontal plane."""
from dataclasses import dataclass
import math
import struct
import numpy as np


@dataclass(frozen=True)
class PatrolGraph:
    """Optional waypoints between spawn, shelter and alternate firing point."""
    via: tuple = ()
    reach: float = 6.5

    def bake(self, anchors, cells, speed):
        nodes=tuple(anchors)+tuple(self.via)
        n=len(nodes)
        if not (3<=n<=8 and 1<=self.reach<=30 and .85<=speed<=6):
            raise ValueError('Use 3..8 nodes, reach 1..30 and speed 1..6')
        xy=np.rint(np.asarray(nodes,float)*65536)/65536
        if xy.shape!=(n,2) or not np.all(abs(xy)<len(cells)/8-1.125):
            raise ValueError('Navigation node outside map')
        # Check each edge against the expanded collision mask before shipping.
        mask=[0]*n
        record=bytearray(n*256)
        for i,(x,z) in enumerate(xy):
            for j,(u,v) in enumerate(xy):
                if i==j: continue
                dx,dz=u-x,v-z
                length=math.hypot(dx,dz)
                if length<.1: raise ValueError('Duplicate navigation node')
                if length>self.reach: continue
                samples=np.linspace((x,z),(u,v),math.ceil(length*64)+1)
                # A 2 cm margin covers quantization, sample spacing and step drift.
                if any(np.any(cells[tuple(np.floor((samples+(a,b))*4+len(cells)/2).astype(int).T[::-1])]&128)
                       for a in (-.02,.02) for b in (-.02,.02)): continue
                mask[i]|=1<<j
                ticks=math.ceil(length*50/speed)
                # Symmetric eight-tick ramps. Normalize the full leg at bake
                # time so endpoints and reverse traversal keep the same clock.
                weight=sum(min(k+1,ticks-k,8) for k in range(ticks))
                struct.pack_into('<8i',record,32*(8*i+j),
                     round(dx*65536*8/weight),round(dz*65536*8/weight),ticks,
                     round(math.degrees(math.atan2(dx,dz))%360*65536),
                     round(u*65536),round(v*65536),round(length*32*2**22/(1.65*weight)),j)
        reached=1
        for _ in range(n):
            for i,bits in enumerate(mask):
                if reached>>i&1: reached|=bits
        if reached!=(1<<n)-1: raise ValueError(f'Disconnected patrol graph {anchors} {mask}')
        header=bytearray(128)
        for i,(x,z) in enumerate(xy):
            struct.pack_into('<iii',header,16*i,mask[i],round(x*65536),round(z*65536))
        return bytes(header+record),xy


def travel(extra):
    # The decision pass sets a destination bit. Each leg starts with a
    # fresh reverse BFS. Never allocate a queue or recurse on the device.
    return f""" ldr r0,[r9,#{extra+4}]
 cmp r0,#0
 beq guardRest
 ldr r1,[r9,#{extra+8}]
 cmp r1,#0
 bne navAdvance
 ldr r2,[lr,#24]
 ldr r1,[r9,#{extra}]
 add r3,r2,r1,lsl #4
 ldr r3,[r3]
 @ Exclude the last obstructed node for this search only.
 ldr r1,[r9,#{extra+24}]
 tst r0,r1
 bne navStop
 bic r3,r3,r1
 str r3,[r9,#{extra+12}]
navWave:
 ldr r3,[r9,#{extra+12}]
 and r3,r0,r3
 cmp r3,#0
 bne navChoose
 mov r3,r0
""" + ''.join(f""" tst r0,#{1<<i}
 ldrne r1,[r2,#{16*i}]
 orrne r3,r3,r1
""" for i in range(8)) + f""" ldr r1,[r9,#{extra+24}]
 bic r3,r3,r1
 cmp r3,r0
 beq navStop
 mov r0,r3
 b navWave
navChoose:
 mov r0,#0
navFirst:
 tst r3,#1
 addne r1,r2,#128
 bne navLeg
 mov r3,r3,lsr #1
 add r0,r0,#1
 b navFirst
navLeg:
 ldr r2,[r9,#{extra}]
 add r3,r1,r2,lsl #8
 add r3,r3,r0,lsl #5
 str r3,[r9,#{extra+12}]
 ldr r1,[r3,#8]
 ldr r2,[r3,#12]
 str r2,[r9,#{extra+16}]
navAdvance:
 ldr r3,[r9,#{extra+12}]
 ldr r0,[r3,#8]
 sub r0,r0,r1
 add r0,r0,#1
 cmp r0,r1
 movgt r0,r1
 cmp r0,#8
 movgt r0,#8
 str r0,[r9,#8]
 ldr r2,[r3]
 mul r12,r2,r0
 ldr r2,[r3,#4]
 mul r3,r2,r0
 ldr r0,[r9]
 ldr r2,[r9,#28]
 add r12,r12,#4
 add r3,r3,#4
 add r0,r0,r12,asr #3
 add r2,r2,r3,asr #3
 ldr r12,[r9,#{extra+20}]
 ldr r3,[r8]
 sub r3,r0,r3
 add r3,r3,#40960
 cmp r3,#81920
 bhi navFree
 ldr r3,[r8,#4]
 sub r3,r2,r3
 add r3,r3,#40960
 cmp r3,#81920
 bhi navFree
 @ Backtrack the travelled part of a blocked leg. Replan at the junction.
 ldr r3,[r9,#{extra+12}]
 ldr r0,[r3,#8]
 sub r1,r0,r1
 ldr r0,[r3,#28]
 mov r2,#1
 mov r2,r2,lsl r0
 str r2,[r9,#{extra+24}]
 ldr r2,[lr,#24]
 add r2,r2,#128
 add r2,r2,r0,lsl #8
 ldr r0,[r9,#{extra}]
 add r3,r2,r0,lsl #5
 str r3,[r9,#{extra+12}]
 ldr r0,[r3,#12]
 str r0,[r9,#{extra+16}]
 str r1,[r9,#{extra+8}]
 b guardNext
navFree:
 ldr r3,[r9,#{extra+12}]
 ldr r12,[r3,#24]
 ldr r3,[r9,#8]
 mul r12,r3,r12
 ldr r3,[r9,#{extra+28}]
 add r3,r3,r12
 str r3,[r9,#{extra+28}]
 mov r3,r3,lsr #22
 and r3,r3,#31
 str r3,[r9,#16]
 ldr r12,[r9,#{extra+20}]
 subs r1,r1,#1
 str r1,[r9,#{extra+8}]
 bne navStore
 ldr r3,[r9,#{extra+12}]
 ldr r0,[r3,#16]
 ldr r2,[r3,#20]
 ldr r3,[r3,#28]
 str r3,[r9,#{extra}]
 mov r1,#1
 mov r1,r1,lsl r3
 ldr r3,[r9,#{extra+4}]
 cmp r3,r1
 beq navArrived
navStore:
 str r0,[r9]
 str r2,[r9,#28]
 add r0,r0,#1
 str r0,[r9,#4]
 b guardNext
navArrived:
 str r0,[r9]
 str r2,[r9,#28]
navStop:
 mov r0,#0
 str r0,[r9,#{extra+4}]
 str r0,[r9,#{extra+24}]
 ldr r0,[r9]
 str r0,[r9,#4]
 b guardNext"""
