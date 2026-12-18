"""Emit ARM frame pacing for clocks in milliseconds, independent of physics."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Pacing:
    target:int
    low:int
    high:int
    window:int

    def __post_init__(self):
        if not (0<=self.target<=255 and 0<=self.low<self.high<=255 and 1<=self.window<=255):
            raise ValueError('Expected ordered byte thresholds and positive window')

    def feedback(self,base,*,counter=0,mode=4,prefix='',on_change=''):
        """r0 is elapsed time, excluding presentation. Clobbers r1-r3.
        counter and mode are distinct word offsets from base. on_change must
        consist of NE-predicated instructions preserving comparison flags.
        """
        if mode==counter or any(i%4 or not 0<=i<=4092 for i in (mode,counter)):
            raise ValueError('Expected separate aligned state fields')
        return f""" ldr r2, ={base}
 ldr r3,[r2,#{counter}]
 cmp r0,#{self.high}
 addhi r3,r3,#1
 cmp r0,#{self.low}
 sublt r3,r3,#1
 cmp r3,#0
 movlt r3,#0
 cmp r3,#{self.window}
 movgt r3,#{self.window}
 str r3,[r2,#{counter}]
 ldr r1,[r2,#{mode}]
 cmp r3,#{self.window}
 moveq r3,#1
 beq {prefix}setPressure
 cmp r3,#0
 bne {prefix}endPressure
{prefix}setPressure:
 cmp r1,r3
 strne r3,[r2,#{mode}]
{on_change}
{prefix}endPressure:"""

    def wait(self,start='r11'):
        """r0 holds the post-presentation clock on entry, sleep time on exit."""
        return f""" sub r0,r0,{start}
 rsb r0,r0,#{self.target}
 cmp r0,#0
 movle r0,#0"""


@dataclass(frozen=True)
class FrameBudget:
    """WinCE ARM frame timer. All parameters are milliseconds or counts.

    One state per active output. The renderer sets r11 to GetTickCount at
    the beginning of simulation. Call before_swap() and after_swap() with
    a fresh GetTickCount in r0. Only after_swap() returns a Sleep duration.
    No clock polling. Positive waits target the next scheduled frame start,
    so pump time and short scheduler overshoots do not accumulate.
    """
    target:int=50
    busy:int=45
    late:int=53
    spare:int=35
    spare_total:int=40
    lower_after:int=4
    raise_after:int=24
    max_tier:int=2

    # Seven DWORDs: scheduled start, pressure, tier, recovery, work,
    # work with swap, valid clock. Zero is a valid tick after wraparound.
    size=28
    tier_offset=8

    def __post_init__(self):
        if not all(type(v) is int and 1<=v<=255 for v in vars(self).values()):
            raise ValueError('positive byte parameters required')
        if not (self.spare<self.busy<=self.target<=self.late
                and self.spare<=self.spare_total<self.target):
            raise ValueError('inconsistent frame thresholds')

    def reset(self,base,*,preserve_tier=False):
        """Clear on entry. After any system dialog discard clock and history."""
        return (f' ldr r1, ={base}\n mov r0,#0\n'+
                '\n'.join(f' str r0,[r1,#{i}]' for i in range(0,self.size,4)
                          if not preserve_tier or i!=self.tier_offset))

    def before_swap(self,base):
        return f' sub r0,r0,r11\n ldr r1, ={base}\n str r0,[r1,#16]'

    def after_swap(self,base,*,on_change='',prefix='budget'):
        """r0 is the clock after swap. Signed differences safely cross DWORD
        wrap. Changes happen only after sustained pressure or spare time.
        on_change may clobber r2, r3 and r12. r0 holds the requested delay.
        """
        p=prefix
        return f''' ldr r1, ={base}
 sub r3,r0,r11
 str r3,[r1,#20]
 ldr r12,[r1,#24]
 cmp r12,#0
 moveq r12,#1
 streq r12,[r1,#24]
 moveq r2,r11
 ldrne r2,[r1]
 sub r12,r11,r2
 cmp r12,#0
 movlt r2,r11
 add r2,r2,#{self.target}
 sub r12,r2,r0
 cmp r12,#0
 movle r2,r0
 movle r12,#0
 str r2,[r1]
 mov r0,r12
 ldr r2,[r1,#16]
 cmp r2,#{self.busy}
 bhi {p}Busy
 cmp r3,#{self.late}
 bhi {p}Busy
 ldr r12,[r1,#4]
 cmp r12,#0
 subne r12,r12,#1
 strne r12,[r1,#4]
 cmp r2,#{self.spare}
 bge {p}Neutral
 cmp r3,#{self.spare_total}
 bhi {p}Neutral
 ldr r2,[r1,#8]
 cmp r2,#0
 beq {p}Done
 ldr r3,[r1,#12]
 add r3,r3,#1
 cmp r3,#{self.raise_after}
 strlt r3,[r1,#12]
 blt {p}Done
 sub r2,r2,#1
 b {p}Change
{p}Neutral:
 mov r3,#0
 str r3,[r1,#12]
 b {p}Done
{p}Busy:
 mov r3,#0
 str r3,[r1,#12]
 ldr r2,[r1,#8]
 cmp r2,#{self.max_tier}
 bge {p}Done
 ldr r3,[r1,#4]
 add r3,r3,#1
 cmp r3,#{self.lower_after}
 strlt r3,[r1,#4]
 blt {p}Done
 add r2,r2,#1
{p}Change:
 str r2,[r1,#8]
 mov r3,#0
 str r3,[r1,#4]
 str r3,[r1,#12]
{on_change}
{p}Done:'''
