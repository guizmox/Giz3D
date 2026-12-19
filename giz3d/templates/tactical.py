"""Cold Relay. Engage the six guards before they breach your armour."""
import struct
import math
from giz3d import Game, Character, FirstPersonCamera, BoxCollider, Object3D, Trigger
from giz3d.game_arm import _lookup, ONE
from giz3d.templates.workshop import Model, Mission, build, atlas, light, horizon, ground
from giz3d.templates.score import compose
from giz3d.grade import Grade
from giz3d.burst import Burst
from giz3d.motion import WalkMotion

grade=Grade([(-32,1.6),(-16,1.6),(-10,0),(7,0),(14,1.6),(32,1.6)])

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


def infantry(low):
    m=Model()
    t=m.tube
    uniform=(238,232,206)
    kit=(181,181,160)
    h=.18 if low else 0
    # Elbows forward, knees flexed, staggered stance and shoulder-mounted carbine.
    for s in (-1,1):
        x=.19*s
        knee=(x,.51-h*.52,.24 if s==1 else -.07)
        ankle=(s*.24,.12,.17*s-.11)
        t((s*.106,.91-h,0),knee,.128,.097,uniform,7,5,False)
        t(knee,ankle,.11,.08,uniform,7,5,False)
        t(ankle,(ankle[0],.075,ankle[2]+.18),.097,.083,(58,52,43),None,5)
        elbow=(s*.288,1.14-h,.19)
        t((s*.204,1.404-h,.05),elbow,.103,.08,uniform,7,5,False)
        t(elbow,(-.092,1.35-h,.45+.12*s),.085,.06,uniform,7,5,False)
    t((0,.81-h,0),(0,1.45-h,.08),.188,.239,uniform,7,7)
    t((0,.93-h,.02),(0,1.31-h,.08),.204,.219,kit,7,6,False)
    t((0,1.438-h,.145),(0,1.702-h,.17),.106,.13,(175,130,96),None,6)
    t((0,1.625-h,.147),(0,1.798-h,.151),.156,.117,kit,7,8)
    m.box(0,1.589-h,.262,.211,.065,.047,(36,33,28))
    m.box(-.101,1.41-h,.383,.092,.128,.64,(145,153,167),tile=6)
    t((-.1,1.432-h,.64),(-.1,1.432-h,.96),.036,.028,(37,39,39),None,5)
    for x in (-.08,.104):
        m.quad((x-.078,.965-h,.26),(x+.078,.965-h,.26),
               (x+.078,1.125-h,.26),(x-.078,1.125-h,.26),(115,99,69),7)
    mesh=m.mesh()
    mesh.triangles*=(.86,1.075,.92)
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
            b(x,3,21.32*s,.4,6.6,.6,black)
            b(x,4.7,21.32*s,5.6,2.1,.5,(228,198,147),tile=14)
            b(18.34*s,3,x,.35,6.5,.5,black)
            b(18.26*s,4.9,x, .5,1.8,5,(210,183,148),tile=14)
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

    for x,z in [(-3,9),(5,7),(-6,-9),(2,-13),(-13,5),(13,-5)]:
        wall(x,z,2.1,2,2.15,(198,192,185),3)
    wall(-2.28,12,1.78,1.6,1.74,(213,203,182),3)
    b(-2.38,2.42,12,1.52,1.45,1.44,(173,173,165),tile=3)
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
    initial=bytes(100)
    title='GUARDS' 
    goal=6
    win='  RELAY SECURED'
    loss='  SIGNAL LOST'
    accent=blue

    def setup(self,image,call):
        super().setup(image,call)
        self.spray=Burst(image,seed=59,count=18,frames=7,colors=[(141,19,16),(193,36,25),(112,12,8)],
                         speed=3.45,up=(-.45,2.8),width=.041,length=.031)
        # One shared rotation curve for all guards. A small lift keeps the torso above ground.
        self.fall=image.add(b''.join(struct.pack('<ii',round(-90*ONE*t*t*(3-2*t)),
                                       round(64*ONE*.259*t)) for t in (j/60 for j in range(61))))


    def marker_pose(self,image,call,i,trigger):
        # Capture heading once. The downed guard no longer turns towards the player.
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
 streq r0,[r8,#{off+4}]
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
        e(f' b poseDone{i}\nupright{i}:')
        call('glRotatex','r0',0,ONE,0)
        e(f'poseDone{i}:')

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
        image.emit(' ldr r2,[r8,#144]\n cmp r2,#0\n subgt r2,r2,#1\n str r2,[r8,#144]')
        image.emit(" ldr r1,[r8,#32]\n cmp r1,#0\n strne r1,[r8,#148]")
        # One sentry checks its line of sight every 0.64 s, in rotation.
        e(""" ldr r2,[r8,#40]
 cmp r2,#6
 bne raidActive
 ldr r2,[r8,#208]
 add r2,r2,#1
 str r2,[r8,#208]
 cmp r2,#75
 movge r2,#1
 strge r2,[r8,#124]
 b raidDone
raidActive:
 tst r0,#63
 bne raidDone
 ldr r2,[r8,#132]
 add r3,r2,#1
 cmp r3,#6
 moveq r3,#0
 str r3,[r8,#132]
 add r3,r2,#48
 ldrb r3,[r8,r3]
 cmp r3,#0
 bne raidDone""")
        table=image.add(b''.join(struct.pack('<ii',x*ONE,z*ONE) for x,_,z in
                                  (t.marker.position for t in triggers)))
        e(f""" ldr r3, ={table}
 add r2,r3,r2,lsl #3
 ldr r0,[r8]
 ldr r1,[r8,#4]
 ldr r12,[r2]
 ldr lr,[r2,#4]
 sub r12,r12,r0
 sub lr,lr,r1
 mov r2,r12,asr #16
 mov r3,lr,asr #16
 mul r12,r2,r2
 mla lr,r3,r3,r12
 cmp lr,#400
 bgt raidDone
 ldr r2,[r8,#132]
 cmp r2,#0
 moveq r2,#6
 sub r2,r2,#1
 ldr r3, ={table}
 add r2,r3,r2,lsl #3
 ldr r12,[r2]
 ldr lr,[r2,#4]
 sub r12,r12,r0
 sub lr,lr,r1
 mov r2,#128
 str r2,[r8,#136]
raidTrace:
 add r0,r0,r12,asr #7
 add r1,r1,lr,asr #7
{_lookup(grid,'r0','r1')}
 tst r3,#64
 bne raidDone
 ldr r2,[r8,#136]
 subs r2,r2,#1
 str r2,[r8,#136]
 bne raidTrace
 mov r0,#18
 str r0,[r8,#128]
 ldr r0,[r8,#120]
 add r0,r0,#1
 str r0,[r8,#120]
 cmp r0,#12
 movge r0,#2
 strge r0,[r8,#124]""")
        image.sound.cue(image,'alarm')
        e('raidDone:')

    def world(self,image,call):
        ground(image,call,grade)
        image.emit(" ldr r0,[r8,#148]\n cmp r0,#0\n beq noShot\n mov r0,#0\n str r0,[r8,#148]\n mov r0,#8\n str r0,[r8,#116]")
        image.sound.cue(image,"shot")
        image.emit("noShot:")
        e=image.emit
        light.draw(image,call,self.lights)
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
        p.box(8,212,72,18,(9,16,24,199))
        p.color(white)
        p.variants(tuple(' + %3d%%'%round(100*(12-i)/12) for i in range(13)),self.state+120,214,16)
        e(' ldr r0,[r8,#144]\n cmp r0,#0\n beq noConfirm')
        p.color(amber)
        p.text('CLEAR',36)
        e('noConfirm:')
        p.box(152,119,5,2,white)
        p.box(163,119,5,2,white)
        p.box(159,112,2,5,white)
        p.box(159,123,2,5,white)
        e(' ldr r0,[r8,#128]\n cmp r0,#0\n beq noDamage')
        p.box(0,0,320,4,(245,51,26))
        p.color((255,118,87))
        p.text('INCOMING',35)
        e('noDamage:')


game=Game(motion=WalkMotion(),grid_size=256,atlas=atlas,grade=grade,background=(31,52,79),sound=compose(),extension=Raid())
game.extension.lights=depot(game)
player=Character(position=(0,0,16),speed=5.8,turn_rate=81)
game.add(player,FirstPersonCamera(player,height=1.54,view_model=rifle(),zoom=1.19))
for x,z in [(0,10),(-7,6),(8,3),(-12,-7),(12,-9),(0,-18)]:
    game.add(Trigger(Object3D(infantry(x<0),(x,grade.height(z),z)),.52,'shoot',face_player=True))

if __name__=='__main__':
    build(game,'ColdRelay',__file__)
