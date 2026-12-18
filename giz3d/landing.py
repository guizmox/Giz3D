"""Bake supported landings and emit ARM code for a constant-speed jumping body."""
import re
from .clearance import contact_arc
from .clearance_arm import airborne

# Normalized easing curves sampled from touchdown back to first support.
# Lift slows near contact. Pitch peaks near the middle of the descent.
_LIFT = (0,6,12,19,27,35,43,52,61,70,79,88,97,105,112,118,123,126)
_PITCH = (0,2,4,7,10,13,16,19,21,22,21,19,16,13,10,7,4,1)


def _sample(curve, tick, duration, scale):
    index, rem = divmod(tick * (len(curve)-1), duration)
    a = curve[index]
    b = curve[min(index+1, len(curve)-1)]
    return round(((duration-rem)*a + rem*b)*scale/(duration*max(curve)))


class SupportedLanding:
    """One aligned word at r8 + offset stores countdown, lift and local X pitch.

    Pass byte heights in countdown order, ending in zero at launch. The
    moving arc and optional stationary arc share a grounded state. Use a
    unique label prefix per emitter. All curve sampling runs on the host.
    """
    def __init__(self, moving, still=b'', *, offset, remaining, extra,
                 max_pitch, tolerance=0, max_extra=0, prefix='flight'):
        if not all(type(v) is int for v in (offset,remaining,extra,max_pitch)):
            raise ValueError('Integer offsets, ticks and degrees required')
        if not 0 <= offset <= 4092 or offset%4 or not re.fullmatch(r'[A-Za-z_]\w*',prefix):
            raise ValueError('Invalid state word or label prefix')
        if not (1 < remaining < len(moving) and extra > 0 and 1 <= max_pitch <= 90):
            raise ValueError('Invalid descent parameters')
        if len(moving)+len(still)+extra > 255:
            raise ValueError('Countdown exceeds one byte')
        moving, still = bytes(moving), bytes(still)
        if moving[-1] or (still and still[-1]) or 0 in moving[:-1] or 0 in still[:-1]:
            raise ValueError('Only the launch sample may be zero')
        if remaining > moving.index(max(moving))+1:
            raise ValueError('Support must begin during descent')
        self.prefix, self.offset = prefix, offset
        self.remaining, self.fork = remaining, remaining+extra
        self.launch = len(moving)+extra
        self.stationary = self.launch+len(still) if still else 0
        cut = remaining-1
        self.heights = bytes(1)+moving[:cut]+bytes(extra)+moving[cut:]+still
        arc = contact_arc(bytes(1)+moving, tolerance, max_extra)
        # Clearance 2 admits a buffer of height 1, never a higher obstacle.
        self.contacts = bytes(1)+bytes([2])*extra+arc[1:]
        tail = bytearray([0,0])
        for i in range(1,self.fork+1):
            lift = _sample(_LIFT,i,self.fork,moving[cut])
            angle = _sample(_PITCH,i,self.fork,max_pitch)
            # A nonzero angle also identifies the supported path.
            tail.extend((max(1,lift), 1 if i==self.fork else max(1,angle)))
        self.tail = bytes(tail)

    def tick(self, add):
        """Emit one simulation step. The ordinary arc skips the extension."""
        table, tail = add(self.heights), add(self.tail)
        p, off = self.prefix, self.offset
        return f""" ldrb r0,[r8,#{off}]
 cmp r0,#0
 beq {p}Done
 ldrb r1,[r8,#{off+2}]
 cmp r1,#0
 bne {p}Supported
 cmp r0,#{self.fork}
 moveq r0,#{self.remaining}
 sub r0,r0,#1
 cmp r0,#{self.launch}
 moveq r0,#0
 ldr r1, ={table}
 ldrb r1,[r1,r0]
 orr r0,r0,r1,lsl #8
 b {p}Write
{p}Supported:
 sub r0,r0,#1
 ldr r1, ={tail}
 add r1,r1,r0,lsl #1
 ldrh r1,[r1]
 orr r0,r0,r1,lsl #8
{p}Write:
 str r0,[r8,#{off}]
{p}Done:"""

    def guard(self, probe, atlas, add, mask, bitbase, on_hit='', names=None):
        """Latch pitch only after a successful sweep at the descent fork."""
        names = names or {}
        p, off = self.prefix, self.offset
        permit = airborne(probe, atlas, add(self.contacts), off, self.launch-1,
                          p+'Contact', prefix=p+'Air')
        entry = names.get('startProbe','startProbe')
        surface = names.get('testSurface','testSurface')
        return f""" b {entry}
{p}Contact:
 ldrb lr,[r8,#{off}]
 cmp lr,#{self.fork}
 moveq lr,#1
 strbeq lr,[r8,#{off+2}]
 b {surface}
""" + probe.guard(mask,bitbase,permit+'\n'+on_hit,names)

    def shadow(self, emit, draw):
        """Wrap only the projected shadow draw, leaving state setup intact."""
        label = self.prefix+'SkipShadow'
        emit(f' ldrb r0,[r8,#{self.offset+2}]\n cmp r0,#0\n bne {label}')
        draw()
        emit(label+':')

    def transform(self, emit, call):
        """Apply local lift and nose-down pitch after yaw, with +Z forward."""
        label = self.prefix+'Grounded'
        emit(f' ldrb r1,[r8,#{self.offset+1}]\n cmp r1,#0\n beq {label}\n mov r1,r1,lsl #16')
        call('glTranslatex',0,'r1',0)
        emit(f' ldrb r0,[r8,#{self.offset+2}]\n cmp r0,#0\n beq {label}\n mov r0,r0,lsl #16')
        call('glRotatex','r0',65536,0,0)
        emit(label+':')
