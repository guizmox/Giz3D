"""Optional fixed-step motion emitters. All offsets are relative to the game state."""
import math
import struct
from .scene import ONE
from .grade import Grade


def follow(e,reg,slot,shift):
    """First-order response with symmetric rounding and an exact stop."""
    e(f""" ldr r12,[r8,#{slot}]
 sub r3,{reg},r12
 cmp r3,#0
 addgt r3,r3,#{(1<<shift)-1}
 add {reg},r12,r3,asr #{shift}
 str {reg},[r8,#{slot}]""")


class WalkMotion:
    """Filtered turn, stride and view-model inertia."""
    size=28

    def __init__(self,*,stride=3.2,turn_smoothing=2,walk_smoothing=3):
        if not 1<=stride<=5 or turn_smoothing not in range(1,6) or walk_smoothing not in range(1,6):
            raise ValueError("Expected 1..5 metre stride and smoothing shifts 1..5")
        self.stride=stride
        self.turn=int(turn_smoothing)
        self.walk=int(walk_smoothing)

    def begin(self,image):
        # One stride per 3.2 m. Separate head and weapon amplitude.
        self.steps=image.add(b''.join(struct.pack('<ii',round(math.sin(a)*ONE*4.8),
            round(math.sin(2*a)*ONE*3.9)) for a in (i*math.tau/64 for i in range(64))))

    def controls(self,image):
        e,b=image.emit,self.b
        follow(e,'r2',b,self.turn)
        follow(e,'r1',b+4,self.walk)
        e(f""" mov r0,r2
 ldr r2,[r8,#{b+8}]
 sub r3,r0,r2
 add r2,r2,r3,asr #3
 str r2,[r8,#{b+8}]
 mov r2,r0
 ldr r0,[r8]
 str r0,[r8,#{b+12}]
 ldr r0,[r8,#4]
 str r0,[r8,#{b+16}]
 ldr r0,[r8,#{b+24}]
 sub r0,r0,r0,asr #3
 str r0,[r8,#{b+24}]""")

    def moved(self,image):
        b=self.b
        # max + 3/8 min approximates distance within 7%, even along a wall.
        image.emit(f""" ldr r2,[r8,#{b+12}]
 sub r2,r0,r2
 cmp r2,#0
 rsblt r2,r2,#0
 ldr r3,[r8,#{b+16}]
 sub r3,r1,r3
 cmp r3,#0
 rsblt r3,r3,#0
 cmp r2,r3
 movgt r12,r3
 movle r12,r2
 movlt r2,r3
 add r2,r2,r12,lsr #2
 add r2,r2,r12,lsr #3
 ldr r3,[r8,#{b+20}]
 ldr r12, ={round(4096/self.stride)}
 mul lr,r12,r2
 add r3,r3,lr,lsr #10
 str r3,[r8,#{b+20}]
 ldr r3,[r8,#16]
 sub r2,r2,r3
 add r3,r3,r2,asr #2
 str r3,[r8,#16]""")

    def bank(self,image,call):
        image.emit(f' ldr r0,[r8,#{self.b+8}]\n add r0,r0,r0,asr #1')
        call('glRotatex','r0',0,0,ONE)

    def head(self,image,call):
        b=self.b
        image.emit(f""" ldr r0,[r8,#{b+20}]
 mov r0,r0,lsr #12
 and r0,r0,#63
 ldr r1, ={self.steps}
 add r1,r1,r0,lsl #3
 ldr r2,[r8,#16]
 ldr r0,[r1]
 mov r0,r0,asr #12
 mul r3,r0,r2
 str r3,[r8,#20]
 ldr r0,[r1,#4]
 mov r0,r0,asr #12
 mul r1,r0,r2
 str r1,[r8,#{b+12}]
 mov r1,r1,asr #1""")
        call('glTranslatex',0,'r1',0)

    def hands(self,image,call):
        b=self.b
        image.emit(f""" ldr r0,[r8,#20]
 ldr r2,[r8,#{b+8}]
 sub r0,r0,r2,lsl #4
 ldr r1,[r8,#{b+12}]
 ldr r3,[r8,#{b+4}]
 sub r1,r1,r3,lsl #6
 ldr r2,[r8,#{b+24}]
 add r1,r1,r2
 add r2,r2,r2,asr #1""")
        call('glTranslatex','r0','r1','r2')
        image.emit(f' ldr r0,[r8,#{b+8}]\n mov r0,r0,lsl #2')
        call('glRotatex','r0',0,0,ONE)


class DriveMotion:
    """Axle suspension, drive and lateral tyre response."""
    size=72

    def __init__(self,*,wheelbase=2.88,radius=.38,braking=10.5,coast=1.5,axle=None,shadow=None):
        if not (.8<=wheelbase<=6 and .15<=radius<=1.2 and 1<=braking<=25 and .1<=coast<=8):
            raise ValueError('Invalid drive dimensions or deceleration')
        self.wheelbase,self.radius=wheelbase,radius
        self.braking,self.coast=braking,coast
        self.axle,self.shadow=axle,shadow

    def begin(self,image):
        self.lag=self.b+4

    def engine(self,image,actor,speed):
        # Input r0 is the signed pedal request, r2 holds steering.
        e,b=image.emit,self.b
        accel=max(1,round(actor.acceleration*ONE/10000))
        self.traction=max(1,round(220*actor.grip))
        e(f""" ldr r1,[r8,#12]
 ldr r3,[r8,#{b+32}]
 cmp r3,#524288
 bgt driveLimit
 cmp r0,#0
 beq coasting
 mul r3,r0,r1
 cmp r3,#0
 blt braking
 ldr r3,[r8,#{b+64}]
 cmp r3,#0
 subgt r3,r3,#1
 strgt r3,[r8,#{b+64}]
 bgt driveLimit
 @ Throttle opens over several ticks and closes at once under braking.
 ldr r3,[r8,#{b+60}]
 rsb r12,r3,#256
 add r3,r3,r12,asr #3
 str r3,[r8,#{b+60}]
 ldr r12, ={accel}
 mul lr,r12,r3
 mov lr,lr,asr #8
 cmp r0,#0
 blt driveReverse
 ldr r12, ={round(accel*.68*65536/speed)}
 mul r3,r12,r1
 sub lr,lr,r3,asr #16
 cmp lr,#1
 movlt lr,#1
 add r1,r1,lr
 b slopeForce
driveReverse:
 sub r1,r1,lr,asr #1
 b slopeForce
braking:
 mov r3,#0
 str r3,[r8,#{b+60}]
 mov r3,#14
 str r3,[r8,#{b+64}]
 ldr r3, ={round(self.braking*ONE/10000)}
 b retard
coasting:
 mov r3,#0
 str r3,[r8,#{b+60}]
 str r3,[r8,#{b+64}]
 ldr r3, ={round(self.coast*ONE/10000)}
 cmp r1,#0
 rsblt lr,r1,#0
 movge lr,r1
 add r3,r3,lr,lsr #11
retard:
 cmp r1,#0
 beq driveLimit
 blt retardReverse
 subs r1,r1,r3
 movlt r1,#0
 b slopeForce
retardReverse:
 adds r1,r1,r3
 movpl r1,#0
slopeForce:
 cmp r1,#0
 beq driveLimit
 ldr r3,[r8,#{b+48}]
 add r3,r3,#32768
 sub r1,r1,r3,asr #16
driveLimit:
 ldr r3, ={speed}
 cmp r1,r3
 movgt r1,r3
 ldr r3, ={-speed//3}
 cmp r1,r3
 movlt r1,r3
 cmp r1,#0
 rsblt r2,r2,#0
 moveq r2,#0""")

        # Integrate wheel angle from signed travel and rolling radius.
        e(f""" ldr r0,[r8,#12]
 ldr r3, ={round(180/math.pi/self.radius)}
 ldr r12,[r8,#{b+68}]
 mla lr,r0,r3,r12
 ldr r3, =23592960
 cmp lr,r3
 subge lr,lr,r3
 cmp lr,#0
 addlt lr,lr,r3
 str lr,[r8,#{b+68}]""")
    def running_gear(self,image,call,pack,atlas):
        b=self.b
        if self.axle is None and self.shadow is None:return
        for part in (self.axle,self.shadow):
            if part is not None and (part.uv is None)!=(atlas is None):
                raise ValueError("Running gear must use the same material format as the body")
        call('glPushMatrix')
        image.emit(f' ldr r1,[r8,#{b+56}]')
        call('glTranslatex',0,'r1',0)
        image.emit(f' ldr r0,[r8,#{b+48}]')
        call('glRotatex','r0',ONE,0,0)
        if self.shadow is not None:pack(self.shadow).draw(image,call)
        image.emit(f""" ldr r1,[r8,#{b+32}]
 subs r1,r1,#393216
 movlt r1,#0""")
        call('glTranslatex',0,'r1',0)
        for z in (-self.wheelbase/2,self.wheelbase/2) if self.axle is not None else ():
            call('glPushMatrix')
            call('glTranslatex',0,round(self.radius*64)*ONE,round(z*64)*ONE)
            image.emit(f' ldr r0,[r8,#{b+68}]\n rsb r0,r0,#0')
            call('glRotatex','r0',ONE,0,0)
            pack(self.axle).draw(image,call)
            call('glPopMatrix')
        call('glPopMatrix')

    def controls(self,image):
        e,b=image.emit,self.b
        # Avoid full steering lock while parking. Fade in lateral load with speed.
        e(""" cmp r1,#0
 rsblt r0,r1,#0
 movge r0,r1
 cmp r0,#4096
 movlt r0,r0,lsl #2
 blt steeringGain
 sub r0,r0,#4096
 rsb r0,r0,#24576
 cmp r0,#16384
 movgt r0,#16384
 cmp r0,#6144
 movlt r0,#6144
steeringGain:
 mul r3,r2,r0
 mov r2,r3,asr #14""")
        e(f""" ldr r0,[r8,#{b+32}]
 cmp r0,#524288
 movgt r2,#0""")
        follow(e,'r2',b,3)
        e(f""" cmp r1,#0
 moveq r2,#0
 streq r2,[r8,#{b}]
 ldr r0,[r8,#{b+4}]
 sub r0,r0,r0,asr #4
 add r0,r0,r2
 str r0,[r8,#{b+4}]
 mov r0,r1,asr #6
 mov r3,r2,asr #5
 mul r12,r0,r3
 mov r0,r12,asr #1""")
        follow(e,'r0',b+8,3)
        e(f""" ldr r0,[r8,#{b+12}]
 str r1,[r8,#{b+12}]
 sub r0,r1,r0
 cmp r0,#512
 movgt r0,#512
 cmn r0,#512
 ldrlt r0, =-512
 mov r0,r0,lsl #9""")
        follow(e,'r0',b+16,3)

    def tyres(self,image):
        # Resolve velocity into body axes. The projected lateral component
        # survives a turn until the available tyre force can remove it.
        b=self.b
        image.emit(f""" ldr r0,[r12]
 ldr r2,[r12,#4]
 mov r3,#{round(8*self.wheelbase)}
 mul lr,r3,r2
 mov lr,lr,asr #14
 str lr,[r8,#{b+44}]
 @ Reproject the last displacement, retaining only this tick's engine input.
 ldr r3,[r8,#16]
 mul lr,r3,r0
 ldr r3,[r8,#20]
 mla r12,r3,r2,lr
 mov r12,r12,asr #14
 ldr r3,[r8,#{b+12}]
 ldr lr,[r8,#{b+52}]
 sub r3,r3,lr
 add r12,r12,r3
 cmp r1,#0
 beq noProjection
 blt reversing
 cmp r12,r1
 movlt r1,r12
 cmp r1,#0
 movlt r1,#0
 b noProjection
reversing:
 cmp r12,r1
 movgt r1,r12
 cmp r1,#0
 movgt r1,#0
noProjection:
 str r1,[r8,#12]
 str r1,[r8,#{b+52}]
 ldr r3,[r8,#16]
 mul lr,r3,r2
 ldr r3,[r8,#20]
 mul r12,r3,r0
 sub r3,lr,r12
 mov r3,r3,asr #14
 mov lr,r3,asr #3
 cmp lr,#{self.traction}
 movgt lr,#{self.traction}
 cmn lr,#{self.traction}
 mvnlt lr,#{self.traction-1}
 ldr r12,[r8,#{b+32}]
 cmp r12,#524288
 movgt lr,#0
 sub r3,r3,lr
 suble r3,r3,r3,asr #6
 cmp r1,#0
 moveq r3,r3,asr #1
 str r3,[r8,#{b+40}]
 mul lr,r0,r1
 mla r12,r2,r3,lr
 mul lr,r2,r1
 mul r1,r0,r3
 sub r1,lr,r1
 mov r0,r12,asr #14
 mov r1,r1,asr #14
 ldr r3,[r8,#{b+32}]
 cmp r3,#524288
 ldrgt r0,[r8,#16]
 ldrgt r1,[r8,#20]
 str r0,[r8,#16]
 str r1,[r8,#20]""")

    def wall(self,image,axis):
        # Reflect only the blocked component. Energy loss is stronger on dirt.
        off=16+4*axis
        label='noBounce'+str(axis)
        image.emit(f""" beq {label}
 ldr r2,[r8,#{off}]
 rsb r2,r2,#0
 mov r2,r2,asr #2
 str r2,[r8,#{off}]
{label}:""")

    def suspension(self,image,table):
        # Two axle samples 2.88 m apart along the body axis. Store mean
        # ground and local pitch. Downward acceleration is limited to gravity.
        b=self.b
        e=image.emit
        e(f""" ldr r0,[r8,#4]
 mov r0,r0,asr #12
 add r0,r0,#1024
 ldr r1,[r8,#{b+44}]
 add r2,r0,r1
 sub r3,r0,r1
 cmp r2,#0
 movlt r2,#0
 cmp r3,#0
 movlt r3,#0
 cmp r2,#2048
 ldrge r2, =2047
 cmp r3,#2048
 ldrge r3, =2047
 ldr r0, ={table}
 ldr r1,[r0,r2,lsl #3]
 ldr r2,[r0,r3,lsl #3]
 sub r3,r1,r2
 mov r3,r3,asr #8
 ldr r12, ={round(4*180/math.pi/self.wheelbase)}
 mul lr,r3,r12
 mov r3,lr
 str r3,[r8,#{b+48}]
 add r0,r1,r2
 mov r0,r0,asr #1
 str r0,[r8,#{b+56}]
 ldr r1,[r8,#{b+20}]
 ldr r2,[r8,#{b+24}]
 ldr r3,[r8,#{b+28}]
 cmp r3,#0
 moveq r1,r0
 mov r3,#1
 str r3,[r8,#{b+28}]
 sub r3,r0,r1
 mov r12,r3,asr #4
 sub r12,r12,r2,asr #2
 cmn r12,#4096
 ldrlt r12, =-4096
 add r2,r2,r12
 add r1,r1,r2
 sub r3,r1,r0
 cmn r3,#262144
 sublt r1,r0,#262144
 cmp r3,#4194304
 addgt r1,r0,#4194304
 movgt r2,#0
 str r1,[r8,#{b+20}]
 str r2,[r8,#{b+24}]
 sub r1,r1,r0
 str r1,[r8,#{b+32}]
 ldr r0,[r8,#{b+48}]""")
        follow(e,'r0',b+36,3)
        Grade.load(image,table,'r0')
        e(f""" ldr r1,[r8,#{b+56}]
 sub r1,r1,r0
 str r1,[r8,#{b+56}]""")

    def camera(self,image,call):
        image.emit(f""" ldr r0,[r8,#{self.lag}]
 mov r0,r0,asr #6
 mvn r1,#89
 mul r2,r0,r1""")
        call('glRotatex','r2',0,ONE,0)

    def chassis(self,image,call):
        b=self.b
        image.emit(f""" ldr r1,[r8,#{b+32}]
 ldr r2,[r8,#{b+56}]
 add r1,r1,r2
 ldr r0,[r8,#{b+8}]
 cmp r0,#0
 rsblt r0,r0,#0
 add r1,r1,r0""")
        call('glTranslatex',0,'r1',0)
        image.emit(f""" ldr r0,[r8,#{b+16}]
 ldr r1,[r8,#{b+36}]
 add r0,r0,r1""")
        call('glRotatex','r0',ONE,0,0)
        image.emit(f' ldr r0,[r8,#{b+8}]')
        call('glRotatex','r0',0,0,ONE)
