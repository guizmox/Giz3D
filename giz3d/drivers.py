"""Fixed-step pursuit drivers for a closed, unobstructed arena."""
from dataclasses import dataclass
import math
import struct
from .scene import ONE
from .hog import asset
from .grade import Grade


@dataclass(frozen=True)
class ArenaDrivers:
    """Spawn tuples use world X, Z and clockwise degrees from -Z."""
    spawns: tuple
    masses: tuple = ()
    limit: float = 23.0
    speed: float = 15.5
    recovery: int = 48
    roll_threshold: int = 0
    octagon: bool = False
    knockout: int = 0
    corner_damage: bool = False

    def prepare(self,start,grid_size,grade=None):
        if type(self.roll_threshold)!=int or not 0<=self.roll_threshold<=200000:
            raise ValueError('Expected nonnegative roll threshold up to 200000')
        if type(self.knockout)!=int or not 0<=self.knockout<=255:
            raise ValueError("Invalid knockout damage")
        n=len(self.spawns)
        if not (1<=n<=4 and 8<=self.limit<grid_size/8-2 and 8<=self.speed<=20
                and type(self.recovery) is int and 20<=self.recovery<=64):
            raise ValueError('Expected 1..4 drivers, valid centre limit, speed 8..20 and recovery 20..64')
        masses=self.masses or (1450,)*n
        if not (len(masses)==n and all(800<=m<=2600 for m in masses)):
            raise ValueError('Expected one mass per driver in 800..2600 kg')
        start.extend(bytes(128 if self.roll_threshold else 64))
        for i,((x,z,yaw),mass) in enumerate(zip(self.spawns,masses)):
            if not (abs(x)<=self.limit and abs(z)<=self.limit and math.isfinite(yaw)):
                raise ValueError('Driver outside arena')
            if self.octagon and abs(x)+abs(z)>self.limit*math.sqrt(2):
                raise ValueError("Driver outside diagonal boundary")
            # Same position, yaw, signed speed and velocity layout as the player.
            # Then steering, reverse ticks, power train, lead, yaw impulse,
            # steer and speed requests, front and rear damage counters.
            start.extend(struct.pack('<16i',round(x*ONE),round(z*ONE),
                         round(yaw%360*256*ONE/360),0,0,0,0,0,
                         round(self.speed*ONE/100*(1-.05*i)),round(95*1450/mass),
                         (31,56,19,44)[i],0,0,0,0,0))
            # Absolute chassis height, vertical velocity, ground and pitch.
            y=round(grade.height(z)*64*ONE) if grade else 0
            angle=round(grade.slope(z)*ONE) if grade else 0
            start.extend(struct.pack('<4i',y,0,y,angle))
            if self.roll_threshold: start.extend(bytes(64))

        if self.corner_damage:start.extend(bytes(16*(n+1)))

    def bind(self,image,base):
        return _Drivers(self,image,base)


class _Drivers:
    stride=80

    def __init__(self,config,image,base):
        self.base=self.clock=base
        self.timer,self.index,self.strength,self.point,self.kick=(
            base+i for i in (4,8,12,16,28))
        self.octagon=config.octagon
        self.knockout=config.knockout
        self.recovery=config.recovery
        if config.roll_threshold: self.stride=144
        self.first=base+(128 if config.roll_threshold else 64)
        self.count=len(config.spawns)
        self.end=self.first+self.stride*self.count
        self.corners=[self.end+i*16 for i in range(self.count+1)] if config.corner_damage else []
        self.roll=None
        if config.roll_threshold:
            from .rollover import Rollover
            self.roll=Rollover(image,self,config.roll_threshold)
        self.bound=round(config.limit*ONE)
        # One record per unordered pair, with mass fractions including restitution.
        masses=(image.motion.mass,)+(config.masses or (1450,)*self.count)
        offsets=[0]+[self.first+i*self.stride for i in range(self.count)]
        pairs=bytearray()
        for i,a in enumerate(masses):
            for j in range(i+1,len(masses)):
                share=round(300*masses[j]/(a+masses[j]))
                pairs+=struct.pack('<4i',offsets[i],offsets[j],share,j-1)
                if self.corners:
                    pairs+=struct.pack('<2i',self.corners[i],self.corners[j])
        self.pairs=asset(image,'pairs.bin',pairs)
        self.stop=self.pairs+len(pairs)
        # Squared centre distance in Q6 indexes a common 1/r and
        # penetration table for two 1.16 metre circles per vehicle.
        table=bytearray()
        for i in range(345):
            length=math.sqrt((i+.5)/64)
            table+=struct.pack('<2i',round(ONE/max(.125,length)),
                               round(max(0,2.32-length)*256))
        self.normal=asset(image,'discs.bin',table)

    def damage(self,k,end):
        if not -1<=k<self.count or end not in (0,1):raise ValueError("Invalid vehicle or end")
        return (self.base+56 if k==-1 else self.first+k*self.stride+56)+end*4

    def clip_corner(self,image,player=False):
        # Resolve penetration along the diagonal normal. Leave tangential
        # motion unchanged and reflect a quarter of the outgoing normal speed.
        if not self.octagon:return
        base='r8' if player else 'r4'
        tag='player' if player else 'driver'
        e=image.emit
        e(f""" ldr r0,[{base}]
 ldr r1,[{base},#4]
 cmp r0,#0
 movge r2,r0
 rsblt r2,r0,#0
 cmp r1,#0
 addge r2,r2,r1
 sublt r2,r2,r1
 ldr r3, ={round(self.bound*math.sqrt(2))}
 subs r2,r2,r3
 ble {tag}Inside
 add r2,r2,#1
 mov r2,r2,asr #1
 cmp r0,#0
 subge r0,r0,r2
 addlt r0,r0,r2
 cmp r1,#0
 subge r1,r1,r2
 addlt r1,r1,r2
 str r0,[{base}]
 str r1,[{base},#4]
 ldr r2,[{base},#16]
 ldr r3,[{base},#20]
 cmp r0,#0
 rsblt r2,r2,#0
 cmp r1,#0
 rsblt r3,r3,#0
 adds lr,r2,r3
 ble {tag}Inside
 add lr,lr,lr,lsl #2
 sub r2,r2,lr,asr #3
 sub r3,r3,lr,asr #3
 cmp r0,#0
 rsblt r2,r2,#0
 cmp r1,#0
 rsblt r3,r3,#0
 str r2,[{base},#16]
 str r3,[{base},#20]""")
        if not player:
            e(""" mov r2,#36
 str r2,[r4,#28]
 mov r2,#0
 str r2,[r4,#12]""")
        e(f'{tag}Inside:')

    def _target(self):
        if not self.knockout or self.count<2:return ' mov r7,r8'
        # Alternate pressure on the player with an intercept of the next
        # rival when active. Only reconsider when steering is sampled.
        return f""" mov r7,r8
 sub r0,r4,r8
 mov r0,r0,lsr #4
 add r0,r0,r10,lsr #7
 tst r0,#1
 beq targetReady
 add r7,r4,#{self.stride}
 add r0,r8,#{self.end}
 cmp r7,r0
 addge r7,r8,#{self.first}
 ldr r0,[r7,#56]
 ldr r1,[r7,#60]
 add r0,r0,r1
 cmp r0,#{self.knockout}
 movge r7,r8
targetReady:"""

    def _disabled(self):
        if not self.knockout:return ''
        return f""" ldr r0,[r4,#56]
 ldr r1,[r4,#60]
 add r0,r0,r1
 cmp r0,#{self.knockout}
 blt stillRunning
 mov r1,#0
 str r1,[r4,#12]
 mov r7,#0
 b driverTraction
stillRunning:"""

    def tick(self,image,extension,grade):
        e=image.emit
        # Preserve frame context in the spare outgoing argument area.
        # No calls or stack pointer adjustments until registers are restored.
        e(f""" ldr r0,[r8,#{self.timer}]
 cmp r0,#0
 subgt r0,r0,#1
 strgt r0,[r8,#{self.timer}]
 ldr r0,[r8,#{self.clock}]
 add r0,r0,#1
 str r0,[r8,#{self.clock}]
 tst r0,#1
 bne arenaExit
 stmia sp,{{r4-r7,r9-r11}}
""")
        if self.roll:
            self.roll.advance(image)
            # Decaying yaw momentum keeps the camera looking along the old
            # path as the body turns. The camera damper catches up at 100 Hz.
            e(f""" ldr r0,[r8,#{self.base+48}]
 ldr r1,[r8,#{self.roll.player}]
 cmp r1,#0
 movne r0,#0
 cmp r0,#0
 beq noSpin
 ldr r1,[r8,#8]
 add r1,r1,r0
 str r1,[r8,#8]
 ldr r1,[r8,#{image.motion.b+4}]
 add r1,r1,r0
 str r1,[r8,#{image.motion.b+4}]
 sub r0,r0,r0,asr #4
 add r1,r0,#512
 cmp r1,#0
 blt noSpin
 cmp r1,#1024
 movle r0,#0
noSpin:
 str r0,[r8,#{self.base+48}]""")
        e(f" ldr r0,[r8,#{self.clock}]\n mov r10,r0,lsr #1")
        e(f"""
 add r4,r8,#{self.first}
 ldr r11, ={self.table}
 mov r0,#0
 str r0,[r8,#{self.base+44}]
driverStep:
 ldr r7,[r4,#8]
 add r0,r7,#32768
 mov r0,r0,lsr #16
 and r0,r0,#255
 add r0,r11,r0,lsl #3
 ldmia r0,{{r5,r6}}
 sub r0,r4,r8
 mov r0,r0,lsr #4
 add r0,r0,r10
 tst r0,#3
 bne driverControl
 @ Predict the target's position over the driver's individual lead time.
{self._target()}
 ldr r12,[r4,#40]
 ldr r0,[r7]
 ldr r1,[r7,#4]
 ldr r2,[r7,#16]
 ldr r3,[r7,#20]
 ldr r7,[r4,#8]
 mla r0,r2,r12,r0
 mla r1,r3,r12,r1
 ldr r2,[r4]
 ldr r3,[r4,#4]
 sub r0,r0,r2
 sub r1,r1,r3
 mov r0,r0,asr #10
 mov r1,r1,asr #10
 mul r2,r0,r5
 mla r3,r1,r6,r2
 mul r2,r1,r5
 mul r12,r0,r6
 sub r2,r2,r12
 @ Steering proportional to lateral miss, with full lock if behind.
 cmp r3,#0
 bge driverAhead
 cmp r2,#0
 movge r2,#65536
 ldrlt r2, =-65536
 b driverTurn
driverAhead:
 mov r2,r2,asr #6
 cmp r2,#65536
 movgt r2,#65536
 cmn r2,#65536
 ldrlt r2, =-65536
driverTurn:
 ldr r0,[r4,#32]
 cmp r3,#5242880
 movlt r0,#4096
 str r0,[r4,#52]
 str r2,[r4,#48]
driverControl:
{self._airborne()}
{self._disabled()}
 ldr r2,[r4,#64]
 ldr r3,[r4,#72]
 sub r2,r2,r3
 cmp r2,#262144
 movgt r7,#1
 bgt driverCoast
 ldr r2,[r4,#48]
 ldr r1,[r4,#12]
 ldr r0,[r4,#52]
 ldr r3,[r4,#28]
 cmp r3,#0
 subgt r3,r3,#1
 strgt r3,[r4,#28]
 ldrgt r0, =-3456
 sub r0,r0,r1
 ldr r3,[r4,#36]
 cmp r0,r3
 movgt r0,r3
 cmn r0,#140
 mvnlt r0,#139
 add r1,r1,r0
 str r1,[r4,#12]
 @ Ease to full lock above walking pace, limit rate at speed.
 cmp r1,#0
 movge r3,r1
 rsblt r3,r1,#0
 mov r0,r3,lsl #4
 cmp r0,#65536
 movgt r0,#65536
 cmp r3,#6144
 subgt r0,r0,r3,lsl #1
 cmp r2,r0
 movgt r2,r0
 rsb r0,r0,#0
 cmp r2,r0
 movlt r2,r0
 ldr r0,[r4,#24]
 sub r2,r2,r0
 add r0,r0,r2,asr #2
 str r0,[r4,#24]
 ldr r2,[r4,#44]
 add r7,r7,r0
 add r7,r7,r2
 str r7,[r4,#8]
 sub r2,r2,r2,asr #3
 str r2,[r4,#44]
 mov r7,#0
 b driverTraction
driverCoast:
 @ With the wheels off the ground preserve momentum, no steering.
 mov r1,#0
driverTraction:""")
        for axis in (0,1):
            # Limit lateral force while the engine still changes forward speed.
            e(f""" mul r0,r{5+axis},r1
 ldr r2,[r4,#{16+4*axis}]
 rsb r0,r2,r0,asr #14
 cmp r7,#0
 movne r0,#0
 cmp r0,#160
 movgt r0,#160
 cmn r0,#160
 mvnlt r0,#159
 add r2,r2,r0
 str r2,[r4,#{16+4*axis}]
 ldr r0,[r4,#{4*axis}]
 add r0,r0,r2,lsl #1
 str r0,[r4,#{4*axis}]""")
        e(f""" add r4,r4,#{self.stride}
 add r0,r8,#{self.end}
 cmp r4,r0
 blt driverStep""")
        self.pair_pass(image)
        # Keep bounds after both acceleration and separation.
        e(f""" add r4,r8,#{self.first}
 ldr r5, ={self.bound}
 rsb r6,r5,#0
driverBounds:""")
        for axis in (0,1):
            e(f""" ldr r0,[r4,#{4*axis}]
 cmp r0,r5
 movgt r0,r5
 bgt wallDriver{axis}
 cmp r0,r6
 bge wallEnd{axis}
 mov r0,r6
wallDriver{axis}:
 str r0,[r4,#{4*axis}]
 ldr r1,[r4,#{16+4*axis}]
 rsb r1,r1,#0
 mov r1,r1,asr #2
 str r1,[r4,#{16+4*axis}]
 ldr r1,[r4,#28]
 cmp r1,#0
 moveq r1,#58
 streq r1,[r4,#28]
 moveq r1,#0
 streq r1,[r4,#12]
wallEnd{axis}:""")
        self.clip_corner(image)
        # Linear interpolation over neighbouring grade samples prevents the
        # 1/16 m sample boundaries from injecting vertical acceleration.
        e(f""" ldr r0,[r4,#4]
 mov r1,r0,asr #12
 add r1,r1,#1024
 ldr r2, ={grade}
 add r2,r2,r1,lsl #3
 ldr r3,[r2]
 ldr r1,[r2,#8]
 sub r1,r1,r3
 mov r0,r0,lsl #20
 mov r0,r0,lsr #24
 mul r7,r1,r0
 add r3,r3,r7,asr #8
 ldr r0,[r4,#64]
 ldr r1,[r4,#68]
 @ g * (20 ms)^2 in 64 GL units per metre, Q16.
 sub r1,r1,#16384
 add r0,r0,r1
 ldr r7,[r4,#72]
 str r3,[r4,#72]
 cmp r0,r3
 bgt driverAir
 mov r0,r3
 sub r1,r3,r7
 @ A separating contact on a slope should not act as a jump ramp.
 cmp r1,#327680
 movgt r1,#327680
driverAir:
 str r0,[r4,#64]
 str r1,[r4,#68]
 sub r0,r0,r3
 ldr r1,[r2,#4]
 ldr r2,[r4,#76]
 sub r1,r1,r2
 cmp r0,#262144
 addgt r2,r2,r1,asr #4
 addle r2,r2,r1,asr #1
 str r2,[r4,#76]
 add r4,r4,#{self.stride}
 add r0,r8,#{self.end}
 cmp r4,r0
 blt driverBounds
 ldmia sp,{{r4-r7,r9-r11}}
 ldr r0,[r8,#{self.base+44}]
 cmp r0,#0
 beq arenaExit
 ldr r1,[r8,#{self.base+36}]""")
        Grade.load(image,grade,'r0')
        e(f' add r0,r0,#3145728\n str r0,[r8,#{self.point+4}]')
        if hasattr(extension,'on_contact'):
            extension.on_contact(image,self)
        e('arenaExit:')
        image.pool()

    def _airborne(self):
        if not self.roll: return ''
        return """ ldr r0,[r4,#80]
 cmp r0,#0
 movne r7,#1
 bne driverCoast"""

    def _corner_hits(self):
        if not self.corners:return ''
        # The axle vector reverses for the rear disc. Project the signed
        # normal onto body right, inverting it for the second participant.
        code=[]
        for k in (0,1):
            code.append(f""" mul lr,r1,r{9+2*k}
 mul r3,r0,r{10+2*k}
 sub lr,lr,r3
 tst r7,#{1<<k}
 rsb{'eq' if k else 'ne'} lr,lr,#0
 ldr r3,[r6,#{16+k*4}]
 add r3,r8,r3
 addne r3,r3,#8
 @ A central hit compresses both rails. Oblique hits load just one.
 cmp lr,#1179648
 bgt rightRail{k}
 ldr r12,[r3]
 cmp r12,#2
 addlt r12,r12,#1
 strlt r12,[r3]
rightRail{k}:
 cmn lr,#1179648
 blt railsDone{k}
 ldr r12,[r3,#4]
 cmp r12,#2
 addlt r12,r12,#1
 strlt r12,[r3,#4]
railsDone{k}:""")
        return f" str r12,[r8,#{self.base+52}]\n" + (
            code[0]+f"\n ldr r12,[r8,#{self.base+52}]\n"+code[1]+f"\n ldr r12,[r8,#{self.base+52}]")

    def pair_pass(self,image):
        e=image.emit
        b=self.base
        e(f""" ldr r6, ={self.pairs}
driverPair:
 ldmia r6,{{r4,r5}}
 add r4,r8,r4
 add r5,r8,r5
 ldmia r4,{{r0,r1}}
 ldmia r5,{{r2,r3}}
 sub r0,r2,r0
 sub r1,r3,r1
 mov r0,r0,asr #8
 mov r1,r1,asr #8
 mul r2,r0,r0
 mla r3,r1,r1,r2
 cmp r3,#1327104
 bgt pairNext""")
        # Use the closest of the four axle combinations. Unit direction
        # times 1.0625 m, in Q8. Skip the narrow phase for distant pairs.
        for car,x,z in [(4,9,10),(5,11,12)]:
            e(f""" ldr r2,[r{car},#8]
 add r2,r2,#32768
 mov r2,r2,lsr #16
 and r2,r2,#255
 ldr r3, ={self.table}
 add r2,r3,r2,lsl #3
 ldmia r2,{{r{x},r{z}}}
 add r{x},r{x},r{x},asr #4
 add r{z},r{z},r{z},asr #4""")
        e(' ldr lr, =353280')
        for k in range(4):
            a,c=('sub' if not k&1 else 'add'),('add' if not k&2 else 'sub')
            e(f""" {a} r2,r0,r9,asr #6
 {a} r3,r1,r10,asr #6
 {c} r2,r2,r11,asr #6
 {c} r3,r3,r12,asr #6
 mul r7,r2,r2
 mla r2,r3,r3,r7
 cmp r2,lr
 movlt lr,r2
 movlt r3,#{k}
 strlt r3,[r8,#{b+40}]""")
        e(f""" ldr r7,[r8,#{b+40}]
 cmp lr,#352256
 bge pairNext
 tst r7,#1
 rsbne r9,r9,#0
 rsbne r10,r10,#0
 tst r7,#2
 rsbne r11,r11,#0
 rsbne r12,r12,#0
 sub r0,r0,r9,asr #6
 sub r1,r1,r10,asr #6
 add r0,r0,r11,asr #6
 add r1,r1,r12,asr #6
 mov r2,lr,lsr #10
 ldr lr, ={self.normal}
 add lr,lr,r2,lsl #3
 ldmia lr,{{r2,r3}}
 mul lr,r0,r2
 mov r0,lr,asr #16
 mul lr,r1,r2
 mov r1,lr,asr #16
 @ Increase separation along the normal. Leave player wall handling to DriveMotion.
 cmp r4,r8
 movne r3,r3,asr #1""")
        for axis in (0,1):
            e(f""" mul lr,r{axis},r3
 ldr r2,[r5,#{axis*4}]
 add r2,r2,lr
 str r2,[r5,#{axis*4}]
 ldrne r2,[r4,#{axis*4}]
 subne r2,r2,lr
 strne r2,[r4,#{axis*4}]""")
        # Relative closing speed Q16. Low-speed pushes separate quietly.
        e(f""" ldr r2,[r4,#16]
 ldr r3,[r4,#20]
 ldr lr,[r5,#16]
 sub r2,r2,lr
 ldr lr,[r5,#20]
 sub r3,r3,lr
 mul lr,r0,r2
 mla r2,r1,r3,lr
 mov r2,r2,asr #8
 cmp r2,#0
 ble pairNext
 cmp r2,#24576
 movgt r2,#24576
 cmp r2,#4096
 blt minorContact
 cmp r4,r8
 addeq r3,r8,#{b}
 movne r3,r4
 and lr,r7,#1
 add r3,r3,lr,lsl #2
 ldr lr,[r3,#56]
 cmp lr,#255
 addlt lr,lr,#1
 strlt lr,[r3,#56]
 and lr,r7,#2
 add r3,r5,lr,lsl #1
 ldr lr,[r3,#56]
 cmp lr,#255
 addlt lr,lr,#1
 strlt lr,[r3,#56]
{self._corner_hits()}
 @ A hard strike briefly unloads the suspension. Bound launch
 @ velocity to 1.56 m/s regardless of any simultaneous contacts.
 mov lr,r2,lsl #3
 cmp lr,#131072
 movgt lr,#131072
 ldr r3,[r5,#68]
 cmp r3,lr
 strlt lr,[r5,#68]
 cmp r4,r8
 beq minorContact
 ldr r3,[r4,#68]
 cmp r3,lr
 strlt lr,[r4,#68]
minorContact:
 ldr lr,[r6,#8]
 mul r3,r2,lr
 mov r3,r3,asr #8
 mov lr,#300
 mul r7,r2,lr
 rsb r7,r3,r7,asr #8
 @ Arm from each centre crossed with the normal gives yaw impulse.
 mul lr,r11,r1
 mul r11,r12,r0
 sub r11,lr,r11
 mov r11,r11,asr #11
 mul lr,r11,r7
 mov lr,lr,asr #8
 rsb lr,lr,#0
 str lr,[r5,#44]

 mul lr,r9,r1
 mul r12,r10,r0
 sub lr,lr,r12
 mov lr,lr,asr #11
 mul r12,lr,r3
 mov r12,r12,asr #8
 cmp r4,r8
 strne r12,[r4,#44]
 ldreq lr,[r8,#8]
 addeq lr,lr,r12,lsl #2
 streq lr,[r8,#8]
""")
        if self.roll:
            self.roll.impact(image,self.table)
            e(f""" cmp r4,r8
 bne noPlayerSpin
 ldr lr,[r8,#{self.roll.player}]
 cmp lr,#0
 bne noPlayerSpin
 ldr lr,[r8,#{self.base+48}]
 add lr,lr,r12
 cmp lr,#139264
 movgt lr,#139264
 cmn lr,#139264
 ldrlt lr, =-139264
 str lr,[r8,#{self.base+48}]
noPlayerSpin:""")
        e(f"""
 cmp r2,#1024
 blt respondPair
 mov lr,#44
 str lr,[r5,#28]
 cmp r4,r8
 strne lr,[r4,#28]
 bne respondPair
 ldr lr,[r8,#{self.timer}]
 cmp lr,#0
 bne respondPair
 ldr lr,[r6,#12]
 str lr,[r8,#{self.index}]
 mov lr,#{self.recovery}
 str lr,[r8,#{self.timer}]
 str r2,[r8,#{self.strength}]
 @ A strike from behind must never score for a retreating player.
 ldr lr,[r8,#16]
 mul r11,lr,r0
 ldr lr,[r8,#20]
 mla r12,r1,lr,r11
 ldr lr,[r8,#12]
 cmp r12,#262144
 movlt lr,#0
 cmp lr,#0
 movlt lr,#0
 str lr,[r8,#{b+36}]
 mov lr,#1
 str lr,[r8,#{b+44}]""")
        for axis in (0,1):
            e(f""" ldr lr,[r8,#{4*axis}]
 mov lr,lr,lsl #6
 add lr,lr,r{9+axis},lsl #8
 add lr,lr,r{axis},lsl #14
 str lr,[r8,#{self.point+8*axis}]""")
        e('respondPair:')
        for axis in (0,1):
            e(f""" mul lr,r{axis},r7
 ldr r12,[r5,#{16+4*axis}]
 add r12,r12,lr,asr #8
 str r12,[r5,#{16+4*axis}]
 mul lr,r{axis},r3
 cmp r4,r8
 ldrne r12,[r4,#{16+4*axis}]
 subne r12,r12,lr,asr #8
 strne r12,[r4,#{16+4*axis}]
 rsbeq lr,lr,#0
 moveq lr,lr,asr #8
 streq lr,[r8,#{self.kick+axis*4}]""")
        # Reduce commanded speed on hard impacts. Preserve lateral deflection.
        e(f""" cmp r2,#1024
 blt pairNext
 ldr r0,[r5,#12]
 mov r0,r0,asr #2
 str r0,[r5,#12]
 ldr r0,[r4,#12]
 cmp r4,r8
 movne r0,r0,asr #2
 bne scaledContactSpeed
 @ Preserve speed on side swipes, bleed it on head-on strikes.
 ldr lr,[r4,#8]
 add lr,lr,#32768
 mov lr,lr,lsr #16
 and lr,lr,#255
 ldr r12, ={self.table}
 add lr,r12,lr,lsl #3
 ldmia lr,{{r9,r10}}
 ldr r1,[r8,#{self.kick}]
 ldr r2,[r8,#{self.kick+4}]
 mul lr,r1,r9
 mla r3,r2,r10,lr
 mov r3,r3,asr #15
 cmp r0,#0
 blt scaledContactSpeed
 cmp r3,#0
 addlt r0,r0,r3
 cmp r0,#0
 movlt r0,#0
scaledContactSpeed:
 str r0,[r4,#12]
pairNext:
 add r6,r6,#{24 if self.corners else 16}
 ldr r0, ={self.stop}
 cmp r6,r0
 blt driverPair""")

    def impulse(self,image):
        for axis in (0,1):
            image.emit(f""" ldr r2,[r8,#{self.kick+4*axis}]
 add r{axis},r{axis},r2
 cmp r2,#0
 addgt r3,r2,#15
 movle r3,r2
 sub r2,r2,r3,asr #4
 str r2,[r8,#{self.kick+4*axis}]""")

    def transform(self,image,call,k,ground=False):
        if not 0<=k<self.count:raise ValueError('Unknown driver')
        off=self.first+self.stride*k
        image.emit(f""" add r9,r8,#{off}
 ldr r0,[r9]
 ldr r2,[r9,#4]
 ldr r1,[r9,#72]
 mov r0,r0,lsl #6
 mov r2,r2,lsl #6""")
        call('glTranslatex','r0','r1','r2')
        image.emit(' ldr r0,[r9,#76]')
        call('glRotatex','r0',ONE,0,0)
        image.emit(f""" ldr r0,[r8,#{off+8}]
 mov r0,r0,lsl #8
 mov r0,r0,lsr #14
 mvn r1,#89
 mul r0,r1,r0""")
        call('glRotatex','r0',0,ONE,0)
        if not ground:
            self.chassis(image,call,k)

    def chassis(self,image,call,k):
        if not 0<=k<self.count:raise ValueError('Unknown driver')
        off=self.first+self.stride*k
        if self.roll: self.roll.transform(image,call,k)
        image.emit(f""" ldr r1,[r8,#{off+64}]
 ldr r2,[r8,#{off+72}]
 sub r1,r1,r2""")
        call('glTranslatex',0,'r1',0)
        image.emit(f""" ldr r0,[r8,#{off+24}]
 ldr r1,[r8,#{off+12}]
 mov r0,r0,asr #8
 mov r1,r1,asr #4
 mul r2,r0,r1
 mov r0,r2""")
        call('glRotatex','r0',0,0,ONE)
