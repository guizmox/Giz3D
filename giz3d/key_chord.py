"""Generate an ARMv4T hold gesture with a mutually exclusive two-key chord.

Input is the normalised VK in r0. Feed only debounced key-down edges, and
all key-up events. press() consumes a recognised chord and the hold key.
The other key retains its usual action unless the chord fires. Call reset()
on input focus changes. No OS polling. MSG.time and the frame clock use
the same millisecond time base. Simulators with zero MSG.time start the
timer on the first frame after the press.
"""
import re


class HoldChord:
    def __init__(self, add, msg, *, hold, partner, delay_ms, tag):
        if (type(hold) is not int or type(partner) is not int
            or not 0 < hold < 256 or not 0 < partner < 256 or hold == partner
            or type(delay_ms) is not int or not 0 < delay_ms < 2**31
            or not isinstance(tag, str) or not re.fullmatch('[A-Za-z][A-Za-z0-9_]*', tag)):
            raise ValueError('invalid hold/chord configuration')
        self.hold, self.partner, self.delay, self.tag = hold, partner, delay_ms, tag
        self.msg = msg
        # Byte 0: idle/consumed 0, pending 1, deferred 2. Byte 1: partner
        # pressed in this context. Second word: press time, modulo 2**32.
        self.state = add(bytes(8))

    def reset(self):
        """Clear pending gestures. Only r3/r12 are scratch throughout."""
        return f''' ldr r3, ={self.state}
 mov r12,#0
 str r12,[r3]'''

    def press(self, *, chord, handled, enabled=''):
        """Emit once per context. Optional enabled code leaves Z set if
        this chord is available. The caller provides chord action code
        and a handled branch target. All unhandled keys fall through.
        """
        p = self.tag
        guard = f'{enabled}\n bne {p}Ordinary' if enabled else ''
        return f''' cmp r0,#{self.hold}
 bne {p}Partner
 ldr r3, ={self.state}
 ldr r12, ={self.msg}
 ldr r12,[r12,#16]
 str r12,[r3,#4]
 cmp r12,#0
 moveq r12,#2
 movne r12,#1
 strb r12,[r3]
 ldrb r12,[r3,#1]
 cmp r12,#0
 beq {handled}
 b {p}Check
{p}Partner:
 cmp r0,#{self.partner}
 bne {p}Pass
 ldr r3, ={self.state}
 mov r12,#1
 strb r12,[r3,#1]
 ldrb r12,[r3]
 cmp r12,#0
 beq {p}Pass
{p}Check:
{guard}
{self.reset()}
{chord}
 b {handled}
{p}Ordinary:
 cmp r0,#{self.hold}
 beq {handled}
{p}Pass:'''

    def release(self, action):
        """Check release time as well, even if a long frame spans the threshold."""
        p = self.tag
        return f''' cmp r0,#{self.partner}
 ldreq r3, ={self.state}
 moveq r12,#0
 strbeq r12,[r3,#1]
 cmp r0,#{self.hold}
 bne {p}Released
 ldr r3, ={self.state}
 ldrb r12,[r3]
 cmp r12,#1
 mov r12,#0
 strb r12,[r3]
 bne {p}Released
 ldr r3,[r3,#4]
 ldr r12, ={self.msg}
 ldr r12,[r12,#16]
 cmp r12,#0
 beq {p}Released
 sub r12,r12,r3
 ldr r3, ={self.delay}
 cmp r12,r3
 blt {p}Released
{action}
{p}Released:'''

    def tick(self, action):
        """Emit once per live frame, with GetTickCount in r11. A signed
        delta handles timer wrap and messages queued after the sample.
        """
        p = self.tag
        return f''' ldr r3, ={self.state}
 ldrb r12,[r3]
 cmp r12,#0
 beq {p}TickDone
 cmp r12,#2
 streq r11,[r3,#4]
 moveq r12,#1
 strbeq r12,[r3]
 beq {p}TickDone
 ldr r3,[r3,#4]
 sub r12,r11,r3
 ldr r3, ={self.delay}
 cmp r12,r3
 blt {p}TickDone
 ldr r3, ={self.state}
 mov r12,#0
 strb r12,[r3]
{action}
{p}TickDone:'''
