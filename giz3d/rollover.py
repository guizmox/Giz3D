"""Fixed-step body rotation and ground contact for ArenaDrivers (ARMv4T)."""
import math
import struct
from .hog import asset
from .scene import ONE


class Rollover:
    # Each record starts with active and roof damage. Quaternion xyzw is
    # Q14. Body rates are radians per half step in Q14. Heights are Q12 m.
    # A step is 20 ms. State is part of the reset image.
    size=64
    def __init__(self,image,driver,threshold):
        self.player=driver.first-self.size
        self.slots=[self.player+i*driver.stride for i in range(driver.count+1)]
        self.threshold=threshold
        self.stride=driver.stride
        self.scratch=image.add(bytes(44))
        # Non-uniform samples close to identity avoid the singular derivative
        # of acos at 1. Angles are in GL fixed degrees.
        angles=[round(math.degrees(2*math.acos(1-i/16384))*ONE) for i in range(256)]
        angles.extend(round(math.degrees(2*math.acos(i/1024))*ONE) for i in range(1025))
        self.angles=asset(image,'axis.bin',struct.pack('<1281i',*angles))
        # Reciprocal effective mass of the ground contact (mass factored out).
        self.impulses=asset(image,'contact.bin',struct.pack('<513i',*(
            round(4096/(1+i/32)) for i in range(513))))

    def _angle(self,base=None):
        # abs(w) is bounded before indexing. q and -q are equivalent.
        return (f" ldr r0,[{base},#20]\n" if base else "")+f""" cmp r0,#0
 rsblt r0,r0,#0
 cmp r0,#16384
 movgt r0,#16384
 rsb r1,r0,#16384
 cmp r1,#256
 movge r1,r0,lsr #4
 addge r1,r1,#256
 ldr r0, ={self.angles}
 ldr r0,[r0,r1,lsl #2]"""

    def advance(self,image):
        e=image.emit
        # r4 walks the records. The outer loop has already saved r4-r7,
        # r9-r11, and computes its round-robin clock after this pass.
        e(f""" add r4,r8,#{self.player}
bodyStep:
 ldr r0,[r4]
 cmp r0,#0
 beq bodyNext
 add r12,r4,#8
 ldmia r12,{{r0-r3,r5-r7}}""")
        # q' = q + q*(omega*dt/2,0). Round symmetrically before
        # the normalization pass. No angle decomposition or Euler poles.
        for i,terms in enumerate((((3,5,1),(1,7,1),(2,6,-1)),
                                  ((3,6,1),(2,5,1),(0,7,-1)),
                                  ((3,7,1),(0,6,1),(1,5,-1)),
                                  ((0,5,-1),(1,6,-1),(2,7,-1)))):
            e(' mov r9,#8192')
            for a,b,sign in terms:
                e(f' mul lr,r{a},r{b}\n {"add" if sign>0 else "sub"} r9,r9,lr')
            e(f' add lr,r{i},r9,asr #14\n str lr,[r4,#{8+i*4}]')
        e(""" ldmia r12,{r0-r3}
 mul r5,r0,r0
 mla r5,r1,r1,r5
 mla r5,r2,r2,r5
 mla r5,r3,r3,r5
 @ One Newton inverse-length correction at unit length.
 mov r5,r5,asr #15
 rsb r5,r5,#24576""")
        for i in range(4):
            e(f""" mul r6,r{i},r5
 add r6,r6,#8192
 mov r{i},r6,asr #14
 str r{i},[r4,#{8+4*i}]""")
        e(""" @ World up in body coordinates, Q10, from row 1 of R(q).
 mul r5,r0,r1
 mla r5,r3,r2,r5
 mul r6,r0,r0
 mla r6,r2,r2,r6
 mul r7,r1,r2
 mul r9,r3,r0
 sub r7,r7,r9
 add r5,r5,#65536
 add r6,r6,#65536
 add r7,r7,#65536
 mov r5,r5,asr #17
 mov r6,r6,asr #17
 rsb r6,r6,#1024
 mov r7,r7,asr #17
 str r6,[r4,#60]
 @ Lowest support corner of the local box. r0..2 are Q8 metres.
 mov r3,#0""")
        for i,half in enumerate((266,190,554)):
            e(f""" ldr r{i}, ={half}
 cmp r{5+i},#0
 rsbgt r{i},r{i},#0
 mla r3,r{i},r{5+i},r3
 @ Use the centre of a nearly level edge to suppress corner chatter.
 cmp r{5+i},#0
 rsblt lr,r{5+i},#0
 movge lr,r{5+i}
 cmp lr,#24
 movle r{i},#0""")
        e(""" rsb r3,r3,#0
 mov r3,r3,asr #6
 ldr r10,[r4,#56]
 add r10,r10,#1
 str r10,[r4,#56]
 ldr r9,[r4]
 cmp r9,#2
 streq r3,[r4,#36]
 beq bodyAssist
 ldr r9,[r4,#40]
 sub r9,r9,#16
 ldr r10,[r4,#36]
 add r10,r10,r9
 cmp r10,r3
 strgt r10,[r4,#36]
 strgt r9,[r4,#40]
 bgt bodyNext
 str r3,[r4,#36]
 @ Contact Jacobian L = r cross up. Normal speed includes angular velocity.
 mov r10,r9,lsl #9
 mov r11,#0""")
        for i,inv in enumerate((141,124,453)):
            j,k=(i+1)%3,(i+2)%3
            e(f""" mul r3,r{j},r{5+k}
 mul lr,r{k},r{5+j}
 sub r3,r3,lr
 mov r3,r3,asr #10
 ldr lr,[r4,#{24+i*4}]
 mla r10,r3,lr,r10
 ldr lr, ={inv}
 mul r12,r3,lr
 mov r12,r12,asr #8
 mla r11,r12,r3,r11
 ldr lr, ={self.scratch}
 str r12,[lr,#{i*4}]""")
        e(f""" mov r10,r10,asr #9
 mov r11,r11,asr #11
 cmp r11,#512
 movgt r11,#512
 ldr r12, ={self.impulses}
 ldr r11,[r12,r11,lsl #2]
 cmp r10,#0
 movgt r10,#0
 rsb r10,r10,#0
 cmp r10,#256
 addgt r10,r10,r10,asr #3
 mul r0,r10,r11
 mov r0,r0,asr #12
 add r9,r9,r0
 cmp r9,#512
 movgt r9,#512
 str r9,[r4,#40]
 mov r7,#0""")
        for i in range(3):
            off=24+4*i
            e(f""" ldr lr, ={self.scratch}
 ldr r1,[lr,#{4*i}]
 mul r2,r0,r1
 ldr r1,[r4,#{off}]
 add r1,r1,r2,asr #7
 sub r1,r1,r1,asr #3
 cmp r1,#1472
 movgt r1,#1472
 cmn r1,#1472
 ldrlt r1, =-1472
 str r1,[r4,#{off}]
 cmp r1,#0
 rsblt r1,r1,#0
 add r7,r7,r1""")
        e(""" @ Count roof contact once per inversion, never on a clock.
 cmp r6,#0
 movgt r0,#0
 strgt r0,[r4,#52]
 cmn r6,#704
 bgt bodyFloor
 ldr r0,[r4,#52]
 cmp r0,#0
 bne bodyFloor
 mov r0,#1
 str r0,[r4,#52]
 str r0,[r4,#48]
 ldr r0,[r4,#4]
 add r0,r0,#1
 str r0,[r4,#4]
bodyFloor:
 cmp r10,#288
 movgt r0,#1
 strgt r0,[r4,#48]
 @ Recover only in contact. Timeout also handles persistent corner chatter.
 ldr r0,[r4,#56]
 cmp r0,#175
 bge bodyAssist
 cmp r7,#190
 bgt bodyMoving
 cmp r9,#84
 bgt bodyMoving
 cmp r6,#1020
 bge bodyLand
 ldr r0,[r4,#44]
 add r0,r0,#1
 str r0,[r4,#44]
 cmp r0,#62
 blt bodyNext
bodyAssist:
 cmp r6,#1020
 bge bodyLand
 mov r0,#2
 str r0,[r4]
 mov r0,#0
 str r0,[r4,#28]
 str r0,[r4,#40]
 @ Align body up with world up. Pick a side at the inverted singularity.
 mov r1,r7
 rsb r2,r5,#0
 cmn r6,#984
 bgt assistRate
 cmp r2,#0
 movge r2,#640
 ldrlt r2, =-640
assistRate:
 str r1,[r4,#24]
 str r2,[r4,#32]
 b bodyNext
bodyMoving:
 mov r0,#0
 str r0,[r4,#44]
 b bodyNext
bodyLand:""")
        # Convert the remaining twist into a persistent heading, using
        # atan2(y,w) in the near-upright pose (acos of the half angle).
        # Normalize the (y,w) twist to first order before looking up acos.
        e(""" ldr r0,[r4,#8]
 ldr r1,[r4,#16]
 mul r2,r0,r0
 mla r2,r1,r1,r2
 mov r2,r2,lsr #15
 ldr r1,[r4,#20]
 mul r0,r1,r2
 add r0,r1,r0,asr #14""")
        e(self._angle())
        e(f""" ldr r1,[r4,#12]
 ldr r2,[r4,#20]
 eor r1,r1,r2
 cmp r1,#0
 rsblt r0,r0,#0
 mov r1,#182
 mov r0,r0,asr #8
 mul r2,r0,r1
 add r1,r8,#{self.player}
 cmp r1,r4
 moveq r1,r8
 subne r1,r4,#80
 ldr r0,[r1,#8]
 sub r0,r0,r2
 mov r0,r0,lsl #8
 mov r0,r0,lsr #8
 str r0,[r1,#8]
 mov r0,#0
 str r0,[r4]
 str r0,[r4,#44]
 str r0,[r4,#52]
 str r0,[r4,#56]
bodyNext:
 add r4,r4,#{self.stride}
 add r0,r8,#{self.slots[-1]}
 cmp r4,r0
 ble bodyStep""")
        image.pool()

    def impact(self,image,table):
        # The pair solver has split closing velocity by mass. r0/r1 are
        # the Q8 normal, r3/r7 the two delta speeds, r12 the first yaw kick.
        e=image.emit
        e(f""" cmp r2,#4096
 blt skipTumble
 ldr lr, ={self.scratch}
 stmia lr,{{r0-r7,r9,r10,r12}}""")
        for reg,share in ((4,3),(5,7)):
            e(f""" ldr lr, ={self.scratch}
 ldmia lr,{{r0-r7,r9,r10,r12}}
 mov r9,r{reg}
 mov r10,r{share}
 cmp r9,r8
 addeq r11,r8,#{self.player}
 addne r11,r9,#80
 cmp r9,r8
 ldr r2,[r9,#8]
 subeq r2,r2,r12,lsl #2
 add r2,r2,#32768
 mov r2,r2,lsr #16
 and r2,r2,#255
 ldr r3, ={table}
 add r3,r3,r2,lsl #3
 ldmia r3,{{r4,r5}}
 @ Resolve the impulse in the vehicle frame before applying inverse inertia.
 mul r2,r1,r4
 mul r3,r0,r5
 sub r2,r2,r3
 mul r3,r0,r4
 mla r6,r1,r5,r3
 rsb r6,r6,#0
 mov r2,r2,asr #14
 mov r6,r6,asr #14
 mul r4,r2,r10
 mul r5,r6,r10
 mov r4,r4,asr #8
 mov r5,r5,asr #8""")
            if reg==4:
                e(' rsb r4,r4,#0\n rsb r5,r5,#0')
            else:
                e(' ldr r12,[r9,#44]')
            e(f""" cmp r4,#0
 rsblt r0,r4,#0
 movge r0,r4
 cmp r5,#0
 rsblt r1,r5,#0
 movge r1,r5
 @ A side strike has a shorter tipping arm than an end-over-end flip.
 add r0,r0,r1,asr #2
 ldr r1,[r11]
 cmp r1,#0
 beq qualify{reg}
 @ Adjacent contact samples must not repeatedly launch a rolling car.
 ldr r1,[r11,#56]
 cmp r1,#18
 blt absorb{reg}
qualify{reg}:
 ldr r1, ={self.threshold//10}
 cmp r0,r1
 blt endHit{reg}
 ldr r1,[r11]
 cmp r1,#0
 bne rehit{reg}
 mov r1,#1
 str r1,[r11]
 mov r1,#0
 str r1,[r11,#8]
 str r1,[r11,#12]
 str r1,[r11,#16]
 str r1,[r11,#24]
 str r1,[r11,#28]
 str r1,[r11,#32]
 str r1,[r11,#40]
 mov r1,#16384
 str r1,[r11,#20]
 ldr r1, =3040
 str r1,[r11,#36]
rehit{reg}:
 mov r1,#0
 str r1,[r11,#44]
 str r1,[r11,#56]
 mov r1,#1
 str r1,[r11]
 @ Lift and body rates accumulate on subsequent impacts.
 ldr r1,[r11,#40]
 add r1,r1,r0,asr #5
 add r1,r1,r0,asr #6
 cmp r1,#416
 movgt r1,#416
 str r1,[r11,#40]
 rsb r5,r5,#0
 rsb r3,r12,#0
 add r4,r4,r4,asr #1""")
            for src,shift,field in [(5,4,24),(3,7,28),(4,3,32)]:
                e(f""" ldr r1,[r11,#{field}]
 add r1,r1,r{src},asr #{shift}
 cmp r1,#1472
 movgt r1,#1472
 cmn r1,#1472
 ldrlt r1, =-1472
 str r1,[r11,#{field}]""")
            e(f"""absorb{reg}:
 rsb r12,r12,#0
 cmp r9,r8
 movne r1,#0
 strne r1,[r9,#44]
 ldreq r1,[r9,#8]
 addeq r1,r1,r12,lsl #2
 streq r1,[r9,#8]
endHit{reg}:""")
        e(f""" ldr lr, ={self.scratch}
 ldmia lr,{{r0-r7,r9,r10,r12}}
skipTumble:""")

    def transform(self,image,call,k):
        tag=len(image.lines)
        slot=self.slots[k+1]
        image.emit(f""" ldr r0,[r8,#{slot}]
 cmp r0,#0
 beq uprightCar{tag}
 ldr r1,[r8,#{slot+36}]
 mov r1,r1,lsl #10""")
        call('glTranslatex',0,'r1',0)
        image.emit(f' add r12,r8,#{slot}')
        image.emit(self._angle('r12'))
        image.emit(f""" cmp r0,#0
 beq noAxis{tag}
 ldr r1,[r12,#8]
 ldr r2,[r12,#12]
 ldr r3,[r12,#16]
 ldr lr,[r12,#20]
 cmp lr,#0
 rsblt r0,r0,#0
 mov r1,r1,lsl #2
 mov r2,r2,lsl #2
 mov r3,r3,lsl #2""")
        call('glRotatex','r0','r1','r2','r3')
        image.emit(f'noAxis{tag}:')
        call('glTranslatex',0,-3040*1024,0)
        image.emit(f'uprightCar{tag}:')
