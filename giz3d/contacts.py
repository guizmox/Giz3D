"""Sampled kinematic bodies and native player contacts in the XZ plane."""
from giz3d.hog import asset
from dataclasses import dataclass
import struct
import math
from .grade import Grade
from .scene import ONE


@dataclass(frozen=True)
class PathContacts:
    """Looping records (x, z, GL yaw in degrees, ground height in metres) at 50 Hz."""
    paths: tuple
    distance: float = 3.35
    recovery: int = 55
    masses: tuple = ()
    body_motion: bool = False

    def bind(self,image,base):
        return _Contacts(self,image,base)


def bake_load(path,mass):
    """Resolve acceleration in the body frame and settle across the loop seam."""
    n=len(path)
    angles=bytearray()
    position=[0.,0.]
    speed=[0.,0.]
    for j in range(n*2):
        i=j%n
        x,z,yaw,_=path[i]
        a,c=path[i-1],path[(i+1)%n]
        dx=(a[0]-2*x+c[0])*2500
        dz=(a[1]-2*z+c[1])*2500
        sn,cs=math.sin(math.radians(yaw)),math.cos(math.radians(yaw))
        for axis,load in enumerate((dx*cs-dz*sn,-dx*sn-dz*cs)):
            target=min(2.4,max(-2.4,load*.19))
            speed[axis]+=((target-position[axis])*245000/mass
                          -speed[axis]*18*math.sqrt(1450/mass))*.02
            position[axis]+=speed[axis]*.02
        if j>=n:
            angles+=struct.pack('<hh',*(round(v*4096) for v in position))
    return angles


class _Contacts:
    size=48

    def __init__(self,config,image,base):
        if not (1<=len(config.paths)<=8 and .5<=config.distance<=4 and
                type(config.recovery) is int and 1<=config.recovery<=64):
            raise ValueError('Expected 1..8 paths, 0.5..4 m separation and 1..64 recovery ticks')
        masses=config.masses or (image.motion.mass,)*len(config.paths)
        if len(masses)!=len(config.paths) or not all(400<=m<=4000 for m in masses):
            raise ValueError("Provide one mass per path in 400..4000 kg")
        self.shares=[round(256*m/(image.motion.mass+m)) for m in masses]
        self.paths=[]
        self.angles=[]
        self.distance=config.distance
        self.recovery=config.recovery
        self.clock,self.timer,self.index,self.twist,self.point,self.kick,self.shift,self.strength=(
            base+i for i in (0,4,8,12,16,28,36,44))
        for path,mass in zip(config.paths,masses):
            n=len(path)
            if not 2<=n<=4096 or n&(n-1):
                raise ValueError("Path sample count must be a power of two in 2..4096")
            data=bytearray()
            for i,(x,z,yaw,height) in enumerate(path):
                if (path[i-1][0]-x)**2+(path[i-1][1]-z)**2>4:
                    raise ValueError('Samples including wrap must stay within two metres')
                if max(abs(x),abs(z))>=64 or abs(height)>=32 or abs(yaw)>360:
                    raise ValueError("Sample outside the native world")
                data+=struct.pack('<4i',*(round(v*ONE) for v in (x,z,yaw,height*64)))
            if config.body_motion:
                self.angles.append(asset(image,'suspension.bin',bake_load(path,mass)))
            self.paths.append((asset(image,'path.bin',data+data[:16]),32-(n.bit_length()-1)))

    def position(self,e,k,shift):
        address,bits=self.paths[k]
        e(f""" ldr r0,[r8,#{self.clock}]
 mov r0,r0,lsr #1
 mov r0,r0,lsl #{bits}
 mov r0,r0,lsr #{bits}
 ldr r1, ={address}
 add r2,r1,r0,lsl #4
 ldr r0,[r2]
 ldr r1,[r2,#4]
 mov r0,r0,{shift}
 mov r1,r1,{shift}""")

    def tick(self,image,extension,grade):
        e=image.emit
        self.grade_table=grade
        e(f""" ldr r0,[r8,#{self.clock}]
 add r0,r0,#1
 str r0,[r8,#{self.clock}]
 ldr r0,[r8,#{self.timer}]
 cmp r0,#0
 subgt r0,r0,#1
 strgt r0,[r8,#{self.timer}]
 bgt contactDone""")
        # Broad phase in Q8. Compute relative motion only inside the contact radius.
        for k in range(len(self.paths)):
            if k%3==0:image.pool()
            self.position(e,k,'asr #8')
            e(f""" ldr r3,[r8]
 sub r0,r0,r3,asr #8
 ldr r3,[r8,#4]
 sub r1,r1,r3,asr #8
 mul r3,r0,r0
 mla r12,r1,r1,r3
 ldr r3, ={round(self.distance**2*65536)}
 cmp r12,r3
 bgt miss{k}""")
            for axis in (0,1):
                e(f""" ldr r3,[r2,#{16+4*axis}]
 ldr r12,[r2,#{4*axis}]
 sub r3,r3,r12
 ldr r12,[r8,#{16+4*axis}]
 sub r3,r12,r3,asr #1""")
                e(' mul lr,r3,r0' if not axis else ' mla r12,r3,r1,lr')
            e(f""" mov r3,r12,asr #10
 cmp r3,#0
 ble miss{k}
 mov r2,#{k}
 str r2,[r8,#{self.index}]
 mov lr,#{self.shares[k]}
 b impact
miss{k}:""")
        e(f""" b contactDone
impact:
 cmp r3,#12288
 movgt r3,#12288
 mov r2,#{self.recovery}
 str r2,[r8,#{self.timer}]
 str r3,[r8,#{self.strength}]
 mul r2,r3,lr
 mov r3,r2,asr #7
""")
        # Store world midpoint in GL units, then apply bounded normal recoil.
        for axis in (0,1):
            e(f""" ldr r2,[r8,#{axis*4}]
 mov r2,r2,lsl #6
 add r2,r2,r{axis},lsl #13
 str r2,[r8,#{self.point+8*axis}]
 ldr r2,[r8,#{self.strength}]
 mov r2,r2,lsl #1
 sub r2,r2,r3
 mul r12,r{axis},r2
 mov r12,r12,asr #10
 str r12,[r8,#{self.shift+axis*4}]
 mul r2,r{axis},r3
 mov r2,r2,asr #10
 rsb r2,r2,#0
 str r2,[r8,#{self.kick+axis*4}]""")
        e(f""" ldr r2,[r8,#16]
 mul r12,r2,r1
 ldr r2,[r8,#20]
 mul r2,r0,r2
 cmp r12,r2
 movge r0,#1
 mvnlt r0,#0
 mul r1,r0,r3
 str r1,[r8,#{self.twist}]
 ldr r2,[r8,#8]
 add r2,r2,r1,lsl #5
 str r2,[r8,#8]

 ldr r3,[r8,#{self.strength}]
 ldr r1,[r8,#12]
 mul r2,r1,lr
 cmp r3,#3072
 subge r0,r1,r2,asr #8
 strge r0,[r8,#12]""")
        Grade.load(image,grade,'r0')
        e(f' add r0,r0,#4194304\n str r0,[r8,#{self.point+4}]')
        if hasattr(extension,'on_contact'):
            extension.on_contact(image,self)
        e('contactDone:')

    def impulse(self,image):
        # Apply before wall tests. Symmetric decay to zero on the fixed tick.
        for axis in (0,1):
            image.emit(f""" ldr r2,[r8,#{self.kick+axis*4}]
 add r{axis},r{axis},r2
 cmp r2,#0
 addgt r2,r2,#7
 mov r3,r2,asr #3
 ldr r2,[r8,#{self.kick+axis*4}]
 sub r2,r2,r3
 str r2,[r8,#{self.kick+axis*4}]""")

    def transform(self,image,call,k):
        """Apply the sampled transform and transient displacement once per body."""
        e=image.emit
        self.position(e,k,'lsl #6')
        # A bounded displacement peaks at mid-recovery and rejoins the path.
        e(f""" mov r9,r2
 ldr r2,[r8,#{self.index}]
 cmp r2,#{k}
 bne unshifted{k}
 ldr r2,[r8,#{self.timer}]
 rsb r3,r2,#{self.recovery}
 mul r12,r2,r3
 ldr r3,[r8,#{self.shift}]
 mla r0,r3,r12,r0
 ldr r3,[r8,#{self.shift+4}]
 mla r1,r3,r12,r1
unshifted{k}:
 mov r3,r1
 ldr r1,[r9,#12]
 mov r2,r3""")
        call('glTranslatex','r0','r1','r2')
        e(f""" ldr r0,[r9,#4]
 mov r0,r0,asr #12
 add r0,r0,#1024
 ldr r1, ={self.grade_table+4}
 ldr r0,[r1,r0,lsl #3]""")
        call('glRotatex','r0',ONE,0,0)
        e(f""" ldr r0,[r9,#8]
 ldr r1,[r8,#{self.index}]
 cmp r1,#{k}
 bne flat{k}
 ldr r1,[r8,#{self.timer}]
 rsb r2,r1,#{self.recovery}
 mul r3,r2,r1
 ldr r1,[r8,#{self.twist}]
 mul r2,r3,r1
 add r0,r0,r2,asr #2
flat{k}:""")
        call('glRotatex','r0',0,ONE,0)

        if self.angles:
            e(f""" ldr r0, ={self.paths[k][0]}
 sub r1,r9,r0
 mov r1,r1,lsr #2
 ldr r0, ={self.angles[k]}
 ldr r9,[r0,r1]
 mov r0,r9,lsl #16
 mov r0,r0,asr #12""")
            call('glRotatex','r0',0,0,ONE)
            e(' mov r0,r9,asr #16\n mov r0,r0,lsl #4')
            call('glRotatex','r0',ONE,0,0)
