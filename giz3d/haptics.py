"""Non-extending Gizmondo vibration pulses. SDK VIB1 uses NLED_SETTINGS_INFO.

The game supplies a single nonzero request word for the current frame. The
first request starts a pulse. Further requests during play or cooldown are
consumed, never queued or added to an active deadline. Stop at the first
frame on or after expiry, or immediately on a modal or scene transition.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Pulse:
    deadline: int
    request: int
    inhibit: tuple
    duration: int=125
    cooldown: int=125

    def __post_init__(self):
        if not (1<=self.duration<=255 and 1<=self.cooldown<=255):
            raise ValueError('Expected pulse and cooldown in 1..255 ms')
        slots=(self.deadline,self.request,*self.inhibit)
        if len(set(slots))!=len(slots) or any(x<0 or x>4092 or x%4 for x in slots):
            raise ValueError('Expected disjoint aligned ARM state slots')

    def emit(self,emit,add,driver,close,command):
        """Inline at end of frame. r8 = game state, r11 = clock in ms.

        b stopMotor from scene teardown with r0 = active deadline, or
        call suspendMotor21 from a blocking pause (preserves r4..r11).
        """
        rest=add(bytes(4))
        d,q=self.deadline,self.request
        emit(f''' ldr r0,[r8,#{d}]
 ldr r1,[r8,#{q}]
 mov r2,#0
 str r2,[r8,#{q}]
 cmp r0,#0
 cmpeq r1,#0
 beq quietMotor''')
        if self.inhibit:
            emit(f' ldr r3,[r8,#{self.inhibit[0]}]')
            for off in self.inhibit[1:]:
                emit(f' ldr r12,[r8,#{off}]\n orr r3,r3,r12')
            emit(' cmp r3,#0\n bne stopMotor')
        emit(f''' cmp r0,#0
 bne motorTimer
 ldr r2, ={rest}
 ldr r3,[r2]
 cmp r3,#0
 beq motorBegin
 subs r3,r11,r3
 bmi quietMotor
 str r0,[r2]
motorBegin:
 ldr r3, ={driver}
 ldr r9,[r3]
 cmp r9,#0
 beq quietMotor
 add r2,r11,#{self.duration}
 cmp r2,#0
 moveq r2,#1
 str r2,[r8,#{d}]
 mov r2,#1
 str r2,[r3,#8]''')
        command(True)
        emit(f''' cmp r0,#0
 bne quietMotor
 b motorFault
motorTimer:
 subs r3,r11,r0
 bmi quietMotor
stopMotor:
 cmp r0,#0
 beq quietMotor
 mov r2,#0
 str r2,[r8,#{d}]
 ldr r3, ={driver}
 ldr r9,[r3]
 cmp r9,#0
 beq quietMotor''')
        command(False)
        emit(f''' cmp r0,#0
 beq motorFault
 ldr r3, ={driver}
 mov r2,#0
 str r2,[r3,#8]
 add r2,r11,#{self.cooldown}
 cmp r2,#0
 moveq r2,#1
 ldr r3, ={rest}
 str r2,[r3]
 b quietMotor
motorFault:
 mov r2,#0
 str r2,[r8,#{d}]''')
        close('Fault')
        emit(f''' b quietMotor
suspendMotor21:
 mov r2,#0
 str r2,[r8,#{q}]
 str r2,[r8,#{d}]
 ldr r3, ={driver}
 ldr r0,[r3,#8]
 cmp r0,#0
 beq suspendedMotor21
 sub sp,sp,#24
 str r9,[sp,#16]
 str lr,[sp,#20]
 ldr r9,[r3]
 cmp r9,#0
 beq motorReturn21''')
        command(False)
        emit(f''' cmp r0,#0
 beq motorClose21
 ldr r3, ={driver}
 mov r2,#0
 str r2,[r3,#8]
 b motorReturn21
motorClose21:''')
        close('Suspend')
        emit('''motorReturn21:
 ldr r9,[sp,#16]
 ldr lr,[sp,#20]
 add sp,sp,#24
suspendedMotor21:
 bx lr
quietMotor:''')
