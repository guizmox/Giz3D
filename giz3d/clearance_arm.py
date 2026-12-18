"""Optional constant-velocity jump probe for CollisionArm.

Enter from blockedHit with the proposed horizontal move in r1/r2. Scan
the swept cell rectangles through the next free step before allowing the
first overlap. A zero-height landing must be outside the expanded solids.
The ground path never enters the scan. Restores every register on both exits.
"""
from .contact_arm import immediate


def airborne(probe, atlas, arc, phase_offset, moving_count, clear, prefix="air"):
    grid=probe.grid
    if not (0 < moving_count <= 255 and 0 <= phase_offset < 4096):
        raise ValueError("Invalid byte countdown")
    stride=(grid.width//16).bit_length()-1
    header=grid.width*grid.height//128
    if grid.height%16 or not immediate(header):
        raise ValueError("Invalid tile directory")
    # r5 counts down to zero. r6 low byte is clearance, bit 8 marks contact.
    # Each launch uses a fixed signed velocity. Check both ends of each step.
    return f""" ldrb lr,[r8,#{phase_offset}]
 cmp lr,#0
 beq {prefix}Reject
 cmp lr,#{moving_count}
 bhi {prefix}Reject
 sub sp,sp,#56
 stmia sp,{{r0-r12,lr}}
 mov r5,lr
 ldr r0,[r8,#{probe.bank_slot}]
 ldr r12, ={atlas}
 add r0,r0,r12
 ldr r7,[r8]
 ldr r9,[r8,#4]
 sub r3,r1,r7
 sub r4,r2,r9
 add r1,r7,#{probe.bias[0]}
 add r2,r9,#{probe.bias[1]}
{prefix}Step:
 ldr lr, ={arc}
 ldrb r6,[lr,r5]
 add lr,lr,#1
 ldrb lr,[lr,r5]
 cmp lr,r6
 movlo r6,lr
 mov r7,r1,lsr #{probe.shift}
 mov r9,r2,lsr #{probe.shift}
 add r1,r1,r3
 add r2,r2,r4
 mov r8,r1,lsr #{probe.shift}
 mov r10,r2,lsr #{probe.shift}
 cmp r7,r8
 movhi lr,r7
 movhi r7,r8
 movhi r8,lr
 cmp r9,r10
 movhi lr,r9
 movhi r9,r10
 movhi r10,lr
 cmp r8,#{grid.width}
 bhs {prefix}Stop
 cmp r10,#{grid.height}
 bhs {prefix}Stop
 mov r11,r7
{prefix}Row:
 mov r7,r11
{prefix}Cell:
 mov lr,r9,lsr #4
 mov r12,r7,lsr #4
 add r12,r12,lr,lsl #{stride}
 add r12,r0,r12,lsl #1
 ldrh lr,[r12]
 add r12,r0,#{header}
 add lr,r12,lr,lsl #5
 and r12,r9,#15
 add lr,lr,r12,lsl #1
 ldrh lr,[lr]
 add lr,r0,lr,lsl #4
 add lr,lr,#{header}
 and r12,r7,#15
 ldrb lr,[lr,r12]
 cmp lr,#0
 beq {prefix}Next
 and r12,r6,#255
 cmp lr,r12
 bhs {prefix}Stop
 orr r6,r6,#256
{prefix}Next:
 add r7,r7,#1
 cmp r7,r8
 bls {prefix}Cell
 add r9,r9,#1
 cmp r9,r10
 bls {prefix}Row
 tst r6,#256
 beq {prefix}Pass
 subs r5,r5,#1
 bne {prefix}Step
{prefix}Stop:
 ldmia sp,{{r0-r12,lr}}
 add sp,sp,#56
 b {prefix}Reject
{prefix}Pass:
 ldmia sp,{{r0-r12,lr}}
 add sp,sp,#56
 b {clear}
{prefix}Reject:"""
