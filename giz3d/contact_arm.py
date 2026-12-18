"""Generate ARMv4T point, swept rectangle and slide probes on collision grids.

r8 holds state, r0 the signed speed, r1/r2 the proposed X,Z in fixed point.
r3 survives the player probe. Sweep uses [sp,sp+16) and preserves r4-r7.
Tags can be remapped to an existing control flow. World probes take r3/lr
and clobber r1,r3,lr. The caller allocates the lookup bytes returned by bits().
"""
from dataclasses import dataclass
import re
from .contact import Grid


def bits():
    return bytes(1<<j for j in range(8))


def immediate(n):
    """Check that the value is expressible as an ARM rotated 8-bit immediate."""
    if not 0<=n<=0xffffffff: return False
    return any(((n>>k | n<<(32-k))&0xffffffff)<256 for k in range(0,32,2))


@dataclass(frozen=True)
class CollisionArm:
    grid: Grid
    state_origin: tuple
    bank_slot: int
    retry_slot: int
    saved_z: int
    max_displacement: int
    threshold: int = 0
    position_bits: int = 16
    speed_bits: int = 8
    forward_only: bool = False

    def __post_init__(self):
        g=self.grid
        if g.step&(g.step-1) or g.width<16 or g.width&(g.width-1):
            raise ValueError('power-of-two step and width, at least 16 columns')
        if any(v%4 or not 8<=v<4096 for v in (self.bank_slot,self.retry_slot,self.saved_z)):
            raise ValueError('state offsets must be aligned ARM word offsets')
        if len(set((self.bank_slot,self.retry_slot,self.saved_z)))!=3:
            raise ValueError('state fields overlap')
        if not (0<=self.position_bits<31 and 0<=self.speed_bits<31 and 0<self.shift<32):
            raise ValueError('unsupported fixed-point scale')
        if not 0<self.max_displacement<=7*g.step:
            raise ValueError('sweep covers at most eight cells per axis')
        if len(self.state_origin)!=2 or not all(isinstance(v,int) for v in self.state_origin):
            raise ValueError('invalid state origin')
        if any(v%g.step for v in g.origin):
            raise ValueError('world origin must be aligned to a cell')
        if max(g.shape)<<self.shift > 1<<32:
            raise ValueError('grid exceeds position range')
        constants=(g.width,g.height,g.width//8,self.threshold,*self.bias,*self.world)
        if not all(immediate(v) for v in constants):
            raise ValueError('invalid or unencodable ARM immediate')

    @property
    def shift(self):
        return self.position_bits+self.grid.step.bit_length()-1

    @property
    def stride_shift(self):
        return self.grid.width.bit_length()-4

    @property
    def bias(self):
        return tuple((v-o)<<self.position_bits for v,o in zip(self.state_origin,self.grid.origin))

    @property
    def world(self):
        return tuple(-o//self.grid.step for o in self.grid.origin)

    @staticmethod
    def labels(template,names):
        """Map whole labels. Preserve r0-r15 and instruction spellings."""
        if not names: return template
        allowed={'startProbe','retryProbe','blockedHit','testSurface','nextAxis','tryZ',
                 'sweepBox','blockedSweep','scanRow','commitMove','blockedMove'}
        if not set(names)<=allowed or any(not re.fullmatch(r'[A-Za-z_]\w*',v) for v in names.values()):
            raise ValueError('invalid branch labels')
        if len({names.get(v,v) for v in allowed})!=len(allowed):
            raise ValueError('label collision')
        return re.sub(r'\b[A-Za-z_]\w*\b',lambda m:names.get(m[0],m[0]),template)

    def guard(self,mask_offset,bitbase,on_hit="",names=None):
        # If reverse speed can exceed the cutoff, test its magnitude too.
        reverse='' if self.forward_only else f'\n cmn r0,#{self.threshold}\n blt sweepBox'
        return self.labels(f'''startProbe:
 mov r12,#0
 str r12,[r8,#{self.retry_slot}]
 str r2,[r8,#{self.saved_z}]
retryProbe:
 add r12,r1,#{self.bias[0]}
 mov r12,r12,lsr #{self.shift}
 cmp r12,#{self.grid.width}
 bge blockedHit
 add lr,r2,#{self.bias[1]}
 mov lr,lr,lsr #{self.shift}
 cmp lr,#{self.grid.height}
 bge blockedHit
 cmp r0,#{self.threshold}
 bgt sweepBox{reverse}
 and r9,r12,#7
 mov r12,r12,lsr #3
 add r12,r12,lr,lsl #{self.stride_shift}
 ldr lr,[r8,#{self.bank_slot}]
 add r12,r12,lr
 ldr lr, ={mask_offset}
 ldrb lr,[lr,r12]
 ldr r12, ={bitbase}
 ldrb r9,[r12,r9]
 and lr,lr,r9
 cmp lr,#0
 beq testSurface
blockedHit:
{on_hit}
 mov lr,#0
 b nextAxis
{self.sweep(mask_offset,bitbase)}
testSurface:''',names)

    def sweep(self,mask_offset,bitbase,names=None):
        return self.labels(f'''sweepBox:
 stmia sp,{{r4-r7}}
 ldr r4,[r8]
 add r4,r4,#{self.bias[0]}
 mov r4,r4,lsr #{self.shift}
 cmp r4,#{self.grid.width}
 bge blockedSweep
 ldr r5,[r8,#4]
 add r5,r5,#{self.bias[1]}
 mov r5,r5,lsr #{self.shift}
 cmp r5,#{self.grid.height}
 bge blockedSweep
 cmp r4,r12
 movgt r9,r4
 movgt r4,r12
 movgt r12,r9
 cmp r5,lr
 movgt r9,r5
 movgt r5,lr
 movgt lr,r9
 ldr r6, ={bitbase}
 and r9,r4,#7
 ldrb r7,[r6,r9]
 and r9,r12,#7
 ldrb r6,[r6,r9]
 mov r4,r4,lsr #3
 cmp r4,r12,lsr #3
 movne r6,r6,lsl #8
 rsb r7,r7,r6,lsl #1
 ldr r9,[r8,#{self.bank_slot}]
 ldr r12, ={mask_offset}
 add r9,r9,r12
 add r9,r9,r4
 add r9,r9,r5,lsl #{self.stride_shift}
scanRow:
 ldrb r4,[r9]
 cmp r7,#256
 ldrbge r6,[r9,#1]
 addge r4,r4,r6,lsl #8
 tst r4,r7
 bne blockedSweep
 add r9,r9,#{self.grid.width//8}
 add r5,r5,#1
 cmp r5,lr
 ble scanRow
 ldmia sp,{{r4-r7}}
 b testSurface
blockedSweep:
 ldmia sp,{{r4-r7}}
 b blockedHit''',names)

    def slide(self,names=None):
        return self.labels(f'''nextAxis:
 cmp lr,#0
 bne commitMove
 ldr r9,[r8,#{self.retry_slot}]
 cmp r9,#2
 beq blockedMove
 cmp r9,#1
 beq tryZ
 ldr r12,[r8]
 cmp r1,r12
 beq tryZ
 ldr r2,[r8,#4]
 mov r9,#1
 str r9,[r8,#{self.retry_slot}]
 b retryProbe
tryZ:
 ldr r2,[r8,#{self.saved_z}]
 ldr r12,[r8,#4]
 cmp r2,r12
 beq blockedMove
 ldr r1,[r8]
 mov r9,#2
 str r9,[r8,#{self.retry_slot}]
 b retryProbe''',names)

    def object_probe(self,mask_offset,bitbase,blocked,names=None):
        return self.labels(f''' mov r3,r3,asr #{self.shift}
 add r3,r3,#{self.world[0]}
 cmp r3,#{self.grid.width}
 bge {blocked}
 cmp r3,#0
 blt {blocked}
 mov lr,lr,asr #{self.shift}
 add lr,lr,#{self.world[1]}
 cmp lr,#{self.grid.height}
 bge {blocked}
 cmp lr,#0
 blt {blocked}
 and r1,r3,#7
 mov r3,r3,lsr #3
 add r3,r3,lr,lsl #{self.stride_shift}
 ldr lr,[r8,#{self.bank_slot}]
 add r3,r3,lr
 ldr lr, ={mask_offset}
 ldrb lr,[lr,r3]
 ldr r3, ={bitbase}
 ldrb r1,[r3,r1]
 and lr,lr,r1
 cmp lr,#0
 bne {blocked}''',names)


def segment_box(half_x, half_z, miss):
    """Emit a strict 2D segment test in a box's local coordinates.

    r0,r12 and r3,lr are the endpoints. All four are scratch. Hits fall
    through. Restrict coordinates and half-extents to ±16383 so signed
    products and the sum of both projected radii fit in 32 bits.
    """
    if any(type(n) is not int or not 1<=n<=16383 or not immediate(n)
           for n in (half_x,half_z)):
        raise ValueError('Expected positive ARM immediate half-extents up to 16383')
    # Separating axes are the box axes and the segment normal. Early outs
    # cover the common case of motion entirely on one side of the box.
    return f""" cmp r0,#{half_x}
 cmpge r3,#{half_x}
 bge {miss}
 cmn r0,#{half_x}
 cmnle r3,#{half_x}
 ble {miss}
 cmp r12,#{half_z}
 cmpge lr,#{half_z}
 bge {miss}
 cmn r12,#{half_z}
 cmnle lr,#{half_z}
 ble {miss}
 sub r0,r0,r3
 sub r12,r12,lr
 mul r3,r12,r3
 rsb r3,r3,#0
 mla r3,r0,lr,r3
 cmp r3,#0
 rsblt r3,r3,#0
 cmp r0,#0
 rsblt r0,r0,#0
 cmp r12,#0
 rsblt r12,r12,#0
 mov lr,#{half_z}
 mul r0,lr,r0
 mov lr,#{half_x}
 mla lr,r12,lr,r0
 @ A point inside the box already passed both axis tests.
 cmp lr,#1
 cmpge r3,lr
 bge {miss}"""
