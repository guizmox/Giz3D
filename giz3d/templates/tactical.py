"""Cold Relay. Engage the six guards before they breach your armour."""
from giz3d.hog import asset
import struct
import math
from giz3d import Game, Character, FirstPersonCamera, BoxCollider, Object3D, Trigger
from giz3d.game_arm import _pack, ONE
from giz3d.navigation import PatrolGraph
from giz3d import GuardAI, Magazine
from giz3d.templates.workshop import Model, Mission, build, atlas, light, horizon, ground
from giz3d.templates.score import compose
from giz3d.grade import Grade
from giz3d.burst import Burst
from giz3d.motion import WalkMotion, Spring
from giz3d.wince import GizKeys

grade=Grade([(-32,1.6),(-16,1.6),(-10,0),(10,0),(16,1.6),(32,1.6)])

amber=(219,154,83)
blue=(122,163,193)
steel=(58,72,86)
black=(18,25,32)
white=(211,220,205)


def rifle():
    m=Model()
    b,t=m.box,m.tube
    metal=(214,222,238)
    dark=(116,121,130)
    cloth=(190,184,158)
    # First-person geometry uses an enlarged camera-space scale to retain fine edges.
    t((.127,-.127,-.32),(.127,-.127,-.68),.086,.072,metal,6,8)
    b(.127,-.132,-.46,.136,.122,.31,metal,tile=6)
    b(.06,-.147,-.426,.018,.071,.136,metal,tile=6)
    t((.127,-.127,-.62),(.127,-.127,-.913),.072,.049,metal,6,10)
    for j in range(0,7,2):
        r=.074-j*.003
        z=-.652-j*.035
        t((.127,-.127,z),(.127,-.127,z-.015),r,r,dark,6,8,False)
    t((.127,-.127,-.9),(.127,-.127,-1.18),.027,.023,metal,6,8)
    t((.127,-.127,-1.12),(.127,-.127,-1.215),.036,.036,dark,6,8)
    b(.127,-.056,-.525,.094,.035,.28,metal,tile=6)
    for j in range(0,7,2):
        b(.127,-.032,-.52-j*.021,.091,.012,.011,dark,tile=6)
    for s in (-1,1):
        b(.127+s*.044,-.021,-.45,.013,.067,.071,metal,tile=6)
        b(.127+s*.024,-.042,-.966,.01,.055,.022,metal,tile=6)
    b(.127,-.048,-.965,.015,.065,.016,dark,tile=6)
    b(.127,-.006,-.461,.061,.019,.02,dark,tile=6)
    t((-.076,-.407,-.37),(.024,-.208,-.736),.123,.081,cloth,7,9)
    t((.019,-.214,-.714),(.063,-.151,-.801),.084,.071,(109,105,89),7,8)
    for j in range(4):
        z=-.744-j*.031
        t((.046,-.186,z),(.064,-.127,z-.009),.021,.019,(142,130,103),7,6)
    t((.031,-.155,-.689),(.073,-.099,-.772),.029,.025,(164,152,119),7,7)
    mesh=m.mesh()
    mesh.triangles+=[.039,-.023,-.067]
    mesh.triangles*=8
    return mesh


legs={}
boots={}
weapons={}

def infantry(low):
    m=Model()
    t=m.tube
    weapon=Model()
    uniform=(201,213,185) if low else (230,223,203)
    kit=(142,151,134)
    h=.18 if low else 0
    # Elbows forward, knees flexed, staggered stance and shoulder-mounted carbine.
    for s in (-1,1):
        x=.158*s
        knee=(x,.51-h*.52,.15 if s==1 else .08)
        ankle=(s*.182,.12,.076*s-.045)
        leg=Model()
        leg.tube((s*.106,.91-h,0),knee,.128,.097,uniform,7,5,False)
        shin=Model()
        shin.tube(knee,ankle,.11,.08,uniform,7,5,False)
        shin.tube(ankle,(ankle[0],.075,ankle[2]+.18),.097,.083,(58,52,43),None,5)
        ky=knee[1]
        shin.quad((x-.083,ky-.09,knee[2]+.096),(x+.083,ky-.09,knee[2]+.096),
                 (x+.072,ky+.083,knee[2]+.113),(x-.072,ky+.083,knee[2]+.113),(66,67,55))
        part=shin.mesh()
        part.triangles-=knee
        part.triangles*=(.97,1.034,.96)
        pivot=(x*.97,(ky-.91+h)*1.034,knee[2]*.96)
        boots[low,s]=(_pack(part),tuple(round(v*64*ONE) for v in pivot))
        part=leg.mesh()
        part.triangles*=(.97,1.034,.96)
        part.triangles[:,:,1]-=(.91-h)*1.034
        legs[low,s]=_pack(part)
        elbow=(s*.288,1.14-h,.19)
        weapon.tube((s*.204,1.404-h,.05),elbow,.103,.08,uniform,7,5,False)
        weapon.tube(elbow,(-.092,1.35-h,.45+.12*s),.085,.06,uniform,7,5,False)
    t((0,.81-h,0),(0,1.45-h,.08),.188,.239,uniform,7,7)
    t((0,.93-h,.02),(0,1.36-h,.08),.212,.253,kit,7,6,False)
    for sign in (-1,1):
        x=.144*sign
        m.quad((x-.038,.93-h,.203),(x+.038,.93-h,.203),(x+.038,1.425-h,.295),
               (x-.038,1.425-h,.295),(60,66,55))
    t((0,1.438-h,.145),(0,1.702-h,.17),.114,.13,(135,106,82),None,6)
    t((0,1.625-h,.147),(0,1.798-h,.151),.174,.116,kit,7,8)
    t((0,1.62-h,.157),(0,1.673-h,.157),.18,.168,(80,84,66),None,7,False)
    m.box(0,1.589-h,.262,.211,.065,.047,(36,33,28))
    # Goggles, cloth face covering and a helmet rim visible at close range.
    m.quad((-.106,1.543-h,.286),(.106,1.543-h,.286),(.078,1.613-h,.291),(-.078,1.613-h,.291),(31,38,38))
    m.quad((-.091,1.457-h,.252),(.091,1.457-h,.252),(.114,1.55-h,.288),(-.114,1.55-h,.288),(115,114,97),7)
    m.quad((-.106,1.612-h,.296),(.106,1.612-h,.296),(.082,1.638-h,.301),(-.082,1.638-h,.301),(119,139,145))
    weapon.box(-.101,1.41-h,.383,.092,.128,.64,(145,153,167),tile=6)
    weapon.tube((-.1,1.432-h,.64),(-.1,1.432-h,.96),.036,.028,(37,39,39),None,5)
    weapon.box(-.101,1.30-h,.393,.073,.154,.103,(40,44,40))
    gun=weapon.mesh()
    gun.triangles[:,:,1]-=1.41-h
    gun.triangles*=(.97,1.034,.96)
    weapons[low]=_pack(gun)
    for x in (-.08,.104):
        m.quad((x-.078,.965-h,.26),(x+.078,.965-h,.26),
               (x+.078,1.125-h,.26),(x-.078,1.125-h,.26),(115,99,69),7)
    mesh=m.mesh()
    mesh.triangles*=(.97,1.034,.96)
    return mesh


def depot(game):
    m=Model()
    b=m.box
    lights=bytearray()
    horizon(m,True)
    def wall(x,z,w,d,h,c,tile=0):
        b(x,h/2,z,w,h,d,c,tile=tile)
        game.add(BoxCollider(x-w/2,z-d/2,x+w/2,z+d/2))
    for s in (-1,1):
        game.add(BoxCollider(19*s-.5,-22,19*s+.5,22))
        for a,d in zip(grade.z,grade.z[1:]):
            a,d=max(a,-22),min(d,22)
            b(19*s,2.4,(a+d)/2,1,8,d-a,(134,150,178),tile=0)
        game.add(BoxCollider(-19.5,22*s-.5,19.5,22*s+.5))
        b(0,2.65,22*s,39,7.5,1,(130,148,174),tile=0)
        for i in range(-2,3):
            x=i*7
            # Inset facades face into the yard. No hidden backs or side caps.
            pane=(224,188,135) if (i+s)%3 else (101,124,145)
            for axis,wall_z in ((0,21.13*s),(1,18.12*s)):
                def panel(width,y0,y1,offset,color,tile=None):
                    v=wall_z-offset*s
                    corners=[(u,y,v) if not axis else (v,y,u)
                             for u,y in ((x-width,y0),(x+width,y0),(x+width,y1),(x-width,y1))]
                    m.quad(*corners,color,tile)
                panel(.21,-.32,6.5,0,black)
                panel(2.76,3.8,5.86,.13,pane,14)
                panel(2.86,3.66,3.8,.14,steel,2)
            b(x,5,30*s,6,12+(i*7+s)%9,6,(28,43,61))
        for x in (2.65,10):
            for a,d in zip(grade.z,grade.z[1:]):
                a,d=max(a,-21),min(d,21)
                m.floor(x*s,(a+d)/2,.08,d-a,(161,148,104),.046)
        for i in range(-5,6) if s==1 else ():
            m.floor(0,i*3.6,.13,1.6,(129,144,152))
        for z in (-12,0,12):
            x=s*(6 if z==0 else 12)
            c=(182,176,154) if s==1 else (118,161,182)
            wall(x,z,5.6,3,3.2,c,1)
            if s==1:
                b(x,4.78,z,5.6,3.12,3,c,tile=1)


            x-=s*3.55
            b(x,2.4,z,.15,4.8,.15,black)
            b(x,4.8,z,.32,.16,1.8,steel)
            b(x,4.71,z+.67,.42,.13,.47,white)
            tint=amber if (z==0)==(s==1) else blue
            # Split the light pool at grade breaks, preserving its UV range.
            low,high=(z+1)*64-410,(z+1)*64+410
            cuts=[low]+[v*64 for v in grade.z if low<v*64<high]+[high]
            for a,d in zip(cuts,cuts[1:]):
                for v in (a,d):
                    for side in (-1,1):
                        lights.extend(struct.pack('<4h4Bii',round(x*64)+side*330,4,round(v),0,
                                      *tint,255,8192+side*8064,512+round(64512*(v-low)/820)))
            light.vertical(lights,x*64,300,z*64+62,170,155,tint)
            light.vertical(lights,x*64,300,z*64-12,120,115,tint)
    for start,end in ((7,14),(-16,-10)):
        for x in (-2.32,2.32):
            for j in range(10):
                m.floor(x,start+.35+j*(end-start)/10,.37,.31,amber,.05)
    for z in (-17,6):
        for y in (5.8,6.8):
            b(0,y,z,35,.13,.32,black)
        for k in range(-10,11):
            a=k*1.6
            q,r=(5.8,6.8) if k%2 else (6.8,5.8)
            m.quad((a,q,z),(a+.16,q,z),(a+1.76,r,z),(a+1.6,r,z),black)

        for x in (-15,15):
            wall(x,z,.6,.6,6,(87,90,90))

    for x,z in [(-3.85,9),(5,7),(-6,-9),(2,-13),(-13,5),(13,-5)]:
        wall(x,z,2.1,2,2.15,(198,192,185),3)
    wall(-1.65,8.35,1.22,1.03,1.85,(158,137,112),3)
    wall(-1.85,12,1.78,1.6,1.74,(213,203,182),3)
    b(-1.95,2.42,12,1.52,1.45,1.44,(173,173,165),tile=3)
    # Extend solid crate and container bases through the pavement at grade breaks.
    for part in m.parts:
        pts=part.triangles
        if pts[:,:,1].min()==0 and pts[:,:,1].max()>1:
            pts[:,:,1][pts[:,:,1]==0]=-.52
    m.drape(grade)
    game.add(Object3D(m.mesh()))
    # Move projected lights onto the same ramps as the meshes.
    for i in range(0,len(lights),20):
        y,z=struct.unpack_from('<hh',lights,i+2)
        struct.pack_into('<h',lights,i+2,round(y+grade.height(z/64)*64))
    return lights


class Raid(Mission):
    guard_bounds=True
    initial=bytes(136)
    title='GUARDS' 
    goal=6
    win='  RELAY SECURED'
    loss='  SIGNAL LOST'
    accent=blue

    def setup(self,image,call):
        super().setup(image,call)
        # Each sample is a 32-byte pose. The two legs alternate support
        # and recovery. Blend all joint amplitudes by the same speed ramp.
        gait=bytearray()
        for level in range(9):
            for j in range(32):
                t=math.tau*j/32
                w=level/8
                hip=24*math.sin(t)*w
                left=34*max(0,math.cos(t-.28))**2*w
                right=34*max(0,-math.cos(t-.28))**2*w
                drop=-.045*math.sin(t)**2*w
                values=(hip,-hip,left,right,drop*64,3.8*math.sin(t+.5)*w,
                        -4.5*w+1.6*math.cos(2*t)*w,1.8*math.cos(t)*w)
                gait.extend(struct.pack('<8i',*(round(v*ONE) for v in values)))
        self.stride=asset(image,'footwork.bin',gait)
        self.breath=asset(image,'breath.bin',b''.join(
            struct.pack('<i',round(ONE*.77*math.sin(math.tau*j/64))) for j in range(64)))
        self.chips=Burst(image,seed=5,count=10,frames=5,
                         colors=[(213,190,143),(122,109,91),(188,158,109)],
                         speed=1.42,up=(.68,1.9),width=.014,length=.009)
        self.spray=Burst(image,seed=59,count=18,frames=7,colors=[(141,19,16),(193,36,25),(112,12,8)],
                         speed=3.45,up=(-.45,2.8),width=.041,length=.031)
        # One shared rotation curve for all guards. A small lift keeps the torso above ground.
        self.fall=asset(image,'fall.bin',b''.join(struct.pack('<ii',round(-90*ONE*t*t*(3-2*t)),
                                       round(64*ONE*.259*t)) for t in (j/60 for j in range(61))))


    def marker_pose(self,image,call,i,trigger):
        # Keep the last displayed heading as the body falls.
        off=160+i*8
        e=image.emit
        e(f""" ldrb r1,[r8,#{48+i}]
 cmp r1,#0
 beq upright{i}
 ldr r1,[r8,#{off}]
 cmp r1,#0
 ldr r2,[r8,#112]
 moveq r1,r2
 streq r1,[r8,#{off}]
 @ Retain the last visible facing through the hit.
 sub r10,r2,r1""")
        slope=grade.slope(trigger.marker.position[2])
        if slope:
            call('glRotatex',round(slope*ONE),ONE,0,0)
        e(f' ldr r0,[r8,#{off+4}]')
        call('glRotatex','r0',0,ONE,0)
        e(f""" cmp r10,#35
 bge noSpray{i}""")
        call('glPushMatrix')
        call('glTranslatex',0,83*ONE,25*ONE)
        atlas.end(call)
        e(' mov r0,r10')
        self.spray.draw(image,call)
        atlas.begin(call)
        call('glPopMatrix')
        e(f"""noSpray{i}:
 cmp r10,#60
 movgt r10,#60
 ldr r0, ={self.fall}
 add r9,r0,r10,lsl #3
 ldr r1,[r9,#4]""")
        call('glTranslatex',0,'r1',0)
        e(' ldr r0,[r9]')
        call('glRotatex','r0',ONE,0,0)
        # Roll onto one shoulder late in the fall so the rifle settles sideways.
        e(' ldr r0,[r9]\n add r0,r0,#3145728\n cmp r0,#0\n movgt r0,#0\n mov r0,r0,lsl #1')
        call('glRotatex','r0',0,ONE,0)
        # Follow the current leg of the route, then reacquire the last sighting.
        # Cache yaw in the death record until the first hit freezes the pose.
        pos=image.guards.base+32*i
        nav=image.guards.nav+32*i
        e(f""" b fallenPose{i}
upright{i}:
 ldr r1,[r8,#{pos}]
 ldr r2,[r8,#{pos+4}]
 cmp r1,r2
 beq faceTarget{i}
 ldr r0,[r8,#{nav+16}]
faceTarget{i}:
 ldr r2,[r8,#{off+4}]
 sub r1,r0,r2
 cmp r1,#11796480
 subgt r1,r1,#23592960
 cmn r1,#11796480
 addlt r1,r1,#23592960
 @ Bound a turn to 18 degrees per rendered frame at 20 Hz.
 cmp r1,#2359296
 movgt r1,#2359296
 cmn r1,#2359296
 ldrlt r1, =-2359296
 add r0,r2,r1,asr #1
 cmp r0,#0
 addlt r0,r0,#23592960
 cmp r0,#23592960
 subge r0,r0,#23592960
 str r0,[r8,#{off+4}]""")
        call('glRotatex','r0',0,ONE,0)
        # R9 points at the pose through the mesh draws (callee-saved).
        e(f""" ldr r9, ={self.stride}
 ldr r0,[r8,#{nav+8}]
 cmp r0,#0
 beq breathe{i}
 ldr r0,[r8,#{pos+8}]
 cmp r0,#8
 movgt r0,#8
 add r9,r9,r0,lsl #10
 ldr r0,[r8,#{pos+16}]
 and r0,r0,#31
 add r9,r9,r0,lsl #5
 ldr r1,[r9,#16]
 ldr r10,[r9,#20]
 b shiftWeight{i}
breathe{i}:
 ldr r0,[r8,#112]
 mov r0,r0,lsr #2
 add r0,r0,#{i*11}
 and r0,r0,#63
 ldr r1, ={self.breath}
 ldr r10,[r1,r0,lsl #2]
 mov r1,r10,asr #1
shiftWeight{i}:""")
        call('glTranslatex',0,'r1',0)
        # Weight shifts over the planted boot. Tilt the upper body about
        # the pelvis, including the weapon, independently of both legs.
        call('glPushMatrix')
        waist=round((.73 if trigger.marker.position[0]<0 else .91)*1.034*64*ONE)
        call('glTranslatex',0,waist,0)
        e(' ldr r0,[r9,#28]\n add r0,r0,r10,asr #1')
        call('glRotatex','r0',0,0,ONE)
        e(' ldr r0,[r9,#24]\n rsb r0,r0,#0')
        call('glRotatex','r0',ONE,0,0)
        call('glTranslatex',0,-waist,0)
        e(f""" b poseDone{i}
fallenPose{i}:
 mov r10,#0""")
        call('glPushMatrix')
        e(f""" ldr r9, ={self.stride}
poseDone{i}:""")

    def guard_parts(self,image,call,i,trigger):
        off=image.guards.base+32*i
        low=trigger.marker.position[0]<0
        e=image.emit
        call('glTranslatex',0,round((1.23 if low else 1.41)*1.034*64*ONE),0)
        call('glRotatex','r10',0,ONE,0)
        e(f' ldr r0,[r8,#{212+4*i}]')
        call('glRotatex','r0',ONE,0,0)
        weapons[low].draw(image,call)
        e(f""" ldrb r0,[r8,#{48+i}]
 cmp r0,#0
 bne endFlash{i}
 ldr r0,[r8,#{off+20}]
 cmp r0,#0
 beq endFlash{i}""")
        flash=bytearray()
        light.vertical(flash,-6,2,60,29,25,(255,195,102))
        atlas.end(call)
        light.draw(image,call,flash)
        atlas.begin(call)
        e(f'endFlash{i}:')

        call('glPopMatrix')
        call('glPushMatrix')
        call('glTranslatex',0,round((.73 if low else .91)*1.034*64*ONE),0)
        for side in (-1,1):
            call('glPushMatrix')
            e(f' ldr r0,[r9,#{0 if side==-1 else 4}]')
            call('glRotatex','r0',ONE,0,0)
            legs[low,side].draw(image,call)
            boot,pivot=boots[low,side]
            call('glTranslatex',*pivot)
            # Fold the recovering shin under the thigh on the forward swing.
            e(f' ldr r0,[r9,#{8 if side==-1 else 12}]')
            call('glRotatex','r0',ONE,0,0)
            boot.draw(image,call)
            call('glPopMatrix')
        call('glPopMatrix')

    def look(self,image,call):
        # Gently look into the yard from a raised walkway.
        image.emit(f''' ldr r0,[r8,#4]
 mov r0,r0,asr #12
 add r0,r0,#1024
 ldr r1, ={self.grade_table}
 ldr r0,[r1,r0,lsl #3]
 mov r0,r0,asr #3''')
        call('glRotatex','r0',ONE,0,0)

    def tick(self,image,grid,triggers):
        e=image.emit
        self.clock(image)
        # Opposite shoulders cancel lateral input and raise the sights.
        e(f"""{image.motion.button('r0',0)}
{image.motion.button('r1',1)}
 and r0,r0,r1
 ldr r1,[r8,#244]
 rsb r0,r1,r0,lsl #16
 add r1,r1,r0,asr #3
 str r1,[r8,#244]""")
        # One shared shadow draw. Each lane stays on a constant ground profile.
        self.prints=bytearray()
        self.slots=[]
        for i,t in enumerate(triggers):
            off=image.guards.base+32*i
            z=t.marker.position[2]
            light.emit_quad(self.prints,[(u,round(grade.height(z+v/64)*64)+3,v)
                             for v in (-34,34) for u in (-43,43)],(182,178,171),0)
            self.slots.append((off,off+28,43,34))
        e(' ldr r0,[r8,#132]\n cmp r0,#0\n subgt r0,r0,#1\n strgt r0,[r8,#132]')
        # Raise to the shoulder while tracking. Hold for the muzzle flash.
        e(f""" add r12,r8,#{image.guards.base}
 add lr,r8,#212
rifles:
 ldr r0,[r12,#24]
 ldr r1,[r12,#20]
 orrs r0,r0,r1
 moveq r0,#1376256
 movne r0,#0
 ldr r1,[lr]
 sub r0,r0,r1
 add r1,r1,r0,asr #3
 str r1,[lr],#4
 add r12,r12,#32
 sub r0,lr,r8
 cmp r0,#236
 blt rifles""")
        image.emit(' ldr r2,[r8,#144]\n cmp r2,#0\n subgt r2,r2,#1\n str r2,[r8,#144]')
        e(""" ldr r2,[r8,#40]
 cmp r2,#6
 bne raidDone
 ldr r2,[r8,#208]
 add r2,r2,#1
 str r2,[r8,#208]
 cmp r2,#75
 movge r2,#1
 strge r2,[r8,#124]
raidDone:""")

    def on_shot(self,image):
        # Look pitch is 8 degrees per metre of elevation. Convert the small
        # angle to a fall per eighth-metre horizontal step (1/57.3).
        grade.load(image,self.grade_table,'r0')
        image.emit(""" mov r1,#1
 str r1,[r8,#148]
 mov r1,r0,asr #6
 add r1,r1,r1,asr #3
 str r1,[r8,#240]
 add r0,r0,#6815744
 str r0,[r8,#236]""")

    def ray_step(self,image):
        # Clip against the same 1/16 m terrain samples used by the camera.
        return f""" ldr r2,[r8,#236]
 ldr r3,[r8,#240]
 sub r2,r2,r3
 str r2,[r8,#236]
 mov r3,r1,asr #12
 add r3,r3,#1024
 ldr lr, ={self.grade_table}
 ldr r3,[lr,r3,lsl #3]
 cmp r2,r3
 ble shotWall"""

    def on_wall_shot(self,image):
        # Pull the first blocked sample back towards the shooter by 25 cm.
        image.emit(""" sub r0,r0,r9
 sub r1,r1,r10
 mov r2,r0,lsl #6
 str r2,[r8,#136]
 mov r2,r1,lsl #6
 str r2,[r8,#152]
 ldr r1,[r8,#236]
 add r1,r1,#196608
 str r1,[r8,#156]
 mov r0,#25
 str r0,[r8,#132]""")

    def on_guard_miss(self,image):
        image.sound.cue(image,'alarm')

    def on_guard_fire(self,image):
        image.emit(""" mov r0,#18
 str r0,[r8,#128]
 ldr r0,[r8,#120]
 add r0,r0,#1
 str r0,[r8,#120]
 cmp r0,#12
 movge r0,#2
 strge r0,[r8,#124]""")
        image.sound.cue(image,'alarm')


    def world(self,image,call):
        ground(image,call,grade,stations=(-16,-8,-3,3,8,16),
               tint=lambda x,z: (119,137,156) if abs(x)<8 else (77,92,115))
        image.emit(" ldr r0,[r8,#148]\n cmp r0,#0\n beq noShot\n mov r0,#0\n str r0,[r8,#148]\n mov r0,#4\n str r0,[r8,#116]")
        image.sound.cue(image,"shot")
        image.emit("noShot:")
        e=image.emit
        light.draw(image,call,self.lights)
        light.draw(image,call,self.prints,shadow=True,follow=self.slots)
        e(' ldr r0,[r8,#132]\n cmp r0,#0\n beq noChips')
        Burst.reject_near(image,136,152,1.18,'noChips')
        call('glPushMatrix')
        e(' ldr r0,[r8,#136]\n ldr r1,[r8,#156]\n ldr r2,[r8,#152]')
        call('glTranslatex','r0','r1','r2')
        e(' ldr r0,[r8,#132]\n rsb r0,r0,#25')
        self.chips.draw(image,call)
        call('glPopMatrix')
        e('noChips:')
        call('glLoadIdentity')
        beam=bytearray()
        light.emit_quad(beam,[(x,-100,z) for z in (-12,-737) for x in (-235,235)],(86,99,104),2)
        light.draw(image,call,beam)
        e(""" ldr r0,[r8,#140]
 ldr r1,[r8,#40]
 str r1,[r8,#140]
 cmp r0,r1
 beq noKill
 mov r0,#15
 str r0,[r8,#144]""")
        image.sound.cue(image,'hit')
        e('noKill:')

    def view(self,image,call):
        # Use the same transform for the front sight and the muzzle flash.
        breath=asset(image,'breath.bin',b''.join(struct.pack('<i',round(ONE*1.65*math.sin(math.tau*j/64))) for j in range(64)))
        image.emit(f""" ldr r3,[r8,#244]
 mov r0,#85
 mul r1,r0,r3
 rsb r0,r1,#0
 mov r2,#25
 mul r1,r2,r3
 ldr r2,[r8,#112]
 mov r2,r2,lsr #2
 and r2,r2,#63
 ldr r12, ={breath}
 ldr r2,[r12,r2,lsl #2]
 add r1,r1,r2
 mov r2,r3,lsl #5""")
        call('glTranslatex','r0','r1','r2')
        # A squared parabola eases the rifle down and back up while reloading.
        mag=image.magazine
        image.emit(f""" ldr r0,[r8,#{mag.base}]
 cmp r0,#0
 bne rifleReady
 ldr r0,[r8,#{mag.base+4}]
 rsb r1,r0,#{mag.control.reload}
 mul r2,r0,r1
 mul r1,r2,r2
 mov r0,r1,lsr #5
 rsb r0,r0,#0""")
        call('glRotatex','r0',ONE,0,0)
        image.emit('rifleReady:')

    def after_view(self,image,call):
        # The transformed muzzle is at (85,-77,-656) in the scaled weapon mesh.
        e=image.emit
        e(' ldr r0,[r8,#116]\n cmp r0,#0\n beq afterFlash')
        flash=bytearray()
        for w,h,color in [(145,132,(203,90,25)),(51,67,(255,213,94)),
                          (104,13,(255,171,44)),(11,97,(255,174,51)),(28,30,(255,255,246))]:
            light.vertical(flash,85,-77,-656,w,h,color,profile=0)
        call('glDisable',0xb71)
        light.draw(image,call,flash)
        call('glEnable',0xb71)
        e('afterFlash:')

    def overlay(self,image,p):
        e=image.emit
        mag=image.magazine
        p.rectangles([(278,212,34,18,(9,16,24,199)),(8,212,72,18,(9,16,24,199))])
        p.color(white)
        p.variants(('--',)+tuple(f'{i:02}' for i in range(1,mag.control.capacity+1)),
                   self.state+mag.base,214,288)
        p.variants(tuple(' + %3d%%'%round(100*(12-i)/12) for i in range(13)),self.state+120,214,16)
        e(' ldr r0,[r8,#144]\n cmp r0,#0\n beq noConfirm')
        p.rectangles([(160+dx,120+dy,2,2,amber) for dx in (-9,7) for dy in (-9,7)])
        e('noConfirm:')
        p.rectangles([(152,119,5,2,white),(163,119,5,2,white),
                      (159,112,2,5,white),(159,123,2,5,white)])
        e(' ldr r0,[r8,#128]\n cmp r0,#0\n beq noDamage')
        p.rectangles([(0,y,320,3,(153,37,22,148-46*i))
                      for i in range(3) for y in (i*3,237-i*3)])
        e('noDamage:')


lanes=GuardAI(((-2.2,1.86),(-5.5,-9.2),(6.6,10.8),(-15.8,-9.6),(14.6,9.7),(2.6,-4.1)),
              graphs=(PatrolGraph(((.25,7.03),(-.32,6.23)),4.1),
                      PatrolGraph(((-7.4,3.35),),3.7),
                      PatrolGraph(((9.2,4.7),),3.35),
                      PatrolGraph(((-12.2,-4.05),(-14.55,-4.62)),4.1),
                      PatrolGraph(((10.7,-5.7),),3.3),
                      PatrolGraph(((0,-16.3),),4.8)),
              folded=True, speed=3.21, slopes=(-1.5,-1.45,.81,1.14,.39,.42), pressure=(0,70,45,75,25,55),cooldown=51)
game=Game(guards=lanes,magazine=Magazine(),product='GZGA200070',hog='RELAY.HOG',motion=WalkMotion(aim_offset=244,strafe_keys=(GizKeys.LEFT_SHOULDER,GizKeys.RIGHT_SHOULDER),
                   stance_keys=(GizKeys.FORWARD,GizKeys.REWIND),stride=3.12,turn_smoothing=4,walk_smoothing=3,arms=Spring(7,830,115),head_bob=.13,acceleration=13.6,braking=17),grid_size=256,atlas=atlas,grade=grade,background=(31,52,79),sound=compose(),extension=Raid())
game.extension.lights=depot(game)
player=Character(position=(0,0,16),speed=5.45,turn_rate=116)
game.add(player,FirstPersonCamera(player,height=1.62,view_model=rifle(),zoom=1.15))
for x,z in [(0,10),(-7,5.5),(8,3),(-12,-7),(12,-8),(0,-18)]:
    game.add(Trigger(Object3D(infantry(x<0),(x,grade.height(z),z)),.43,'shoot',face_player=True))

if __name__=='__main__':
    build(game,'ColdRelay',__file__)
