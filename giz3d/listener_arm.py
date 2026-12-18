"""Fixed point camera listener and pair of distance gains for layers.pair.

Use an active rail record or the latest completed chase / overhead camera.
The CPU evaluates gains once per PCM buffer. No operations per pixel, sample
or render call. Coordinates and signed translations are Q16, right handed in
the horizontal plane, 0 heading along +Z. One emitter per application.
"""
import math
import struct


def pitch_offsets(lens):
    """Integer rear distance and elevation, sampled every quarter degree."""
    if not 0 <= lens.max_lift <= 90:
        raise ValueError('Listener pitch outside table range')
    data = bytearray()
    for i in range(lens.max_lift * 4 + 1):
        a = math.radians(lens.pitch + i / 4)
        h = lens.offset - (1 << lens.lift_shift) * (i / 4)
        back = round(lens.distance * math.cos(a) - h * math.sin(a))
        above = round(lens.distance * math.sin(a) + h * math.cos(a))
        data.extend(struct.pack('<hh', back, above))
    return data


def camera(emit, add, *, lens, trig, pitch, snapshot, origin, chase_yaw,
           top_yaw, speed, height, limit, gain, skip):
    """Return negative eye translation in r4-r6. Clobber r0-r3,r10,r12,lr.

    snapshot has four words (valid, top, reverse, rail). The rail has two
    angles then three Q16 translations. origin is a byte offset in r8 and
    addresses the three Q16 translations at the vehicle, including height.
    trig contains 256 records, 16 bytes each beginning in Q16 sin/cos.
    Skip must target a point AFTER all of the listener/attenuation code.
    """
    if any(n % 4 or not 0 <= n <= 4092 for n in
           (origin, origin + 8, chase_yaw, top_yaw, speed)):
        raise ValueError('Unaligned listener state or offset out of range')
    if not (0 < height < 32768 and 0 < limit and 0 < gain and
            limit * gain < 2**31):
        raise ValueError('Unsafe overhead camera')
    offsets = add(pitch_offsets(lens))
    emit(f'''cameraListener:
 ldr r3, ={snapshot}
 ldr r0,[r3]
 cmp r0,#0
 beq {skip}
 stmia sp,{{r4-r6}}
 ldr r2,[r3,#12]
 cmp r2,#0
 addne r2,r2,#8
 ldmiane r2,{{r4-r6}}
 bne listenerReady
 ldr r0,[r3,#8]
 cmp r0,#0
 bne listenerChase
 ldr r1,[r3,#4]
 cmp r1,#0
 beq listenerChase
 @ Signed top-camera lead gets the opposite sign to the chase arm.
 ldr r2,[r8,#{top_yaw}]
 ldr r0,[r8,#{speed}]
 ldr r3, ={limit}
 cmp r0,r3
 movgt r0,r3
 rsb r3,r3,#0
 cmp r0,r3
 movlt r0,r3
 ldr r1, ={gain}
 mul r3,r1,r0
 rsb r3,r3,#0
 mov r3,r3,asr #16
 ldr r1, ={height}
 b listenerOffset
listenerChase:
 ldr r2,[r8,#{chase_yaw}]
 mov r2,r2,lsr #8
 cmp r0,#0
 eorne r2,r2,#128
 ldr r0, ={pitch}
 ldr r0,[r0]
 add r0,r0,#8192
 mov r0,r0,lsr #14
 ldr r3, ={lens.max_lift*4}
 cmp r0,r3
 movhi r0,r3
 ldr r1, ={offsets}
 add r0,r1,r0,lsl #2
 ldrsh r3,[r0]
 ldrsh r1,[r0,#2]
listenerOffset:
 ldr r12, ={trig}
 and r2,r2,#255
 add r12,r12,r2,lsl #4
 ldr r0,[r12]
 ldr r2,[r12,#4]
 ldr r10,[r8,#{origin}]
 mla r4,r0,r3,r10
 ldr r5,[r8,#{origin+4}]
 sub r5,r5,r1,lsl #16
 ldr r10,[r8,#{origin+8}]
 mla r6,r2,r3,r10
listenerReady:''')


def gains(emit, add, positions, *, minimum, listener):
    """One global + one summed local bus, clamped to full scale (256).

    Positions are (x,y,z,outer radius) in world units. Listener emits
    stmia sp,{r4-r6} before loading r4-r6. Provide 12 scratch bytes at sp.
    Output in r0,r1. Clobbers r2,r3,r10,r12,lr,flags. Use world bounds where
    squared 3D distances fit unsigned 32-bit words. No floating point on ARM.
    """
    if len(positions) < 2 or not 0 <= minimum < 32767:
        raise ValueError('One ambient bed and at least one local source required')
    table = bytearray()
    for x, y, z, radius in positions:
        if not minimum < radius <= 32767:
            raise ValueError('Invalid gain distance interval')
        table.extend(struct.pack('<4hI',round(x),round(y),round(z),radius,
                                 round((1<<24)/(radius-minimum))))
    base = add(table)
    # Start digit-by-digit square root at the highest required power of 4.
    def first_bit(group):
        return 1 << (2 * (max(row[3] for row in group).bit_length() - 1))
    listener()
    emit(f''' mvn r0,#0
 mov r1,#0
 ldr r2, ={base}
listenerSource:
 ldrsh r10,[r2]
 add r10,r10,r4,asr #16
 mul r3,r10,r10
 ldrsh r10,[r2,#2]
 add r10,r10,r5,asr #16
 mla r3,r10,r10,r3
 ldrsh r10,[r2,#4]
 add r10,r10,r6,asr #16
 mla r3,r10,r10,r3
 ldrh r10,[r2,#6]
 mul r12,r10,r10
 cmp r3,r12
 movhs r12,#0
 bhs listenerSum
 cmp r0,#0
 movlt lr,#{first_bit(positions[:1])}
 movge lr,#{first_bit(positions[1:])}
 mov r12,#0
listenerRoot:
 add r10,r12,lr
 cmp r3,r10
 subhs r3,r3,r10
 mov r12,r12,lsr #1
 addhs r12,r12,lr
 movs lr,lr,lsr #2
 bne listenerRoot
 ldr r10, ={minimum}
 cmp r12,r10
 movls r12,#256
 bls listenerSum
 ldrh r3,[r2,#6]
 sub r3,r3,r12
 ldr r10,[r2,#8]
 mul r12,r10,r3
 add r12,r12,#32768
 mov r12,r12,lsr #16
 cmp r12,#256
 movhi r12,#256
listenerSum:
 cmp r0,#0
 addge r1,r1,r12
 movlt r0,r12
 cmp r1,#256
 movge r1,#256
 bge listenerDone
 add r2,r2,#12
 ldr r3, ={base+len(table)}
 cmp r2,r3
 blo listenerSource
listenerDone:
 ldmia sp,{{r4-r6}}''')
