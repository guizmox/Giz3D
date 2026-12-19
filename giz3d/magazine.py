"""Optional fixed-step first-person trigger control."""
from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class Magazine:
    """Shot interval and automatic reload duration use 10 ms ticks."""
    capacity: int=20
    interval: int=10
    reload: int=160

    def __post_init__(self):
        if not (all(type(v) is int for v in (self.capacity,self.interval,self.reload))
                and 1<=self.capacity<=99 and 10<=self.interval<=self.reload<=255):
            raise ValueError('Expected 1..99 rounds and 10 <= interval <= reload <= 255 ticks')

    def bind(self,start):
        base=len(start)
        start.extend(struct.pack('<ii',self.capacity,0))
        return _Magazine(base,self)


class _Magazine:
    def __init__(self,base,control):
        self.base,self.control=base,control

    def tick(self,image):
        # The edge latch survives a press and release between two frames.
        # Mark held repeats with 2. Carry elapsed ticks beyond a deadline
        # through to the next shot so a 40 ms frame does not turn 100 into 120 ms.
        b=self.base
        image.emit(f""" ldr r0,[r8,#{b+4}]
 cmp r0,#0
 ble magazineIdle
 subs r0,r0,#1
 str r0,[r8,#{b+4}]
 bne magazineWait
 ldr r1,[r8,#{b}]
 cmp r1,#0
 moveq r1,#{self.control.capacity}
 streq r1,[r8,#{b}]
 ldrb r1,[r9,#13]
 cmp r1,#0
 movne r1,#2
 strne r1,[r8,#32]
 b magazineWait
magazineIdle:
 ldr r1,[r8,#32]
 cmp r1,#2
 subeq r0,r0,#1
 streq r0,[r8,#{b+4}]
magazineWait:""")

    def shot(self,image):
        # Called after clearing the edge latch and before recoil or ray tests.
        b=self.base
        image.emit(f""" ldr r0,[r8,#{b+4}]
 cmp r0,#0
 bgt gameRender
 ldr r1,[r8,#{b}]
 subs r1,r1,#1
 str r1,[r8,#{b}]
 addeq r0,r0,#{self.control.reload}
 addne r0,r0,#{self.control.interval}
 str r0,[r8,#{b+4}]""")
