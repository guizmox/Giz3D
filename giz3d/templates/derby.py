"""Iron Oval. Land six high-speed impacts in one minute."""
import numpy as np
from giz3d.deform import draw_staged, stages
from giz3d.rgb_page import Page
from giz3d.templates.workshop import page
from giz3d import ArenaDrivers
from giz3d import Game, Vehicle, ChaseCamera, BoxCollider, Object3D
from giz3d.game_arm import _pack, ONE
from giz3d.templates.workshop import Model, Mission, build, light, horizon, ground
from giz3d.templates.score import compose
from giz3d.grade import Grade
from giz3d.burst import Burst
from giz3d.motion import DriveMotion

grade=Grade([(-32,2),(-24,2),(-16,0),(-11,0),(-5,1.35),(1,0),(9,0),(16,.85),(19,.85),(25,2),(32,2)])

rubber=(28,25,30)
chrome=(156,154,143)
cream=(243,231,184)
rust=(139,66,34)
gold=(255,185,43)


blue=(115,156,165)


def livery_atlas():
    # Three slanted, worn door numbers. Reuse tiles not sampled in the bowl.
    materials=page.copy()
    y,x=np.mgrid[:64,:64]
    u=x+(y-32)*.22
    wear=page[128:192,64:128].astype(float)
    masks={1:('010','110','010','010','111'),2:('111','001','111','100','111'),
           3:('111','001','011','001','111'),5:('111','100','111','001','111'),
           6:('111','100','111','101','111'),8:('111','101','111','101','111')}
    for tile,number in ((3,18),(4,53),(7,26)):
        ink=np.zeros(x.shape,bool)
        for pos,digit in enumerate(divmod(number,10)):
            for j,row in enumerate(masks[digit]):
                for i,bit in enumerate(row):
                    if bit=='1':
                        ink|=(abs(u-(13+22*pos+8*i))<4.2)&(abs(y-(16+8*j))<4.2)
        ink|=(y<7)|(y>56)
        rgb=wear*np.where(ink,.16,1.26)[:,:,None]
        rgb[wear.mean(2)<72]=wear[wear.mean(2)<72]
        a,b=tile//4*64,tile%4*64
        materials[a:a+64,b:b+64]=rgb.clip(0,255)
    return Page.from_rgb(materials)


atlas=livery_atlas()


def crush(mesh,side):
    # Quantized in 1/64 m. Fold sheet metal, keeping the cabin and axles rigid.
    def bend(xyz,stage):
        x,y,z=xyz.T
        edge=np.clip((side*z-109)/34,0,1)
        edge[y<17]=0
        edge[y>65]=0
        fold=edge*(.86+.14*np.sin(x*.063+side))
        z-=np.rint(side*stage*12*fold)
        y+=np.rint((np.sin(x*.048)-.24)*stage*3*edge)
        return xyz
    return stages(mesh,(lambda xyz:bend(xyz,1),lambda xyz:bend(xyz,2)))


def bank_color(x,z):
    # Floodlights fall off towards the stands. Keep the centre a cooler tone.
    shade=min(1.,max(0.,(max(abs(x),abs(z))-17)/9))
    return tuple(round(c*(1-.38*shade)) for c in (177,169,161))


def stock(paint,wagon=False,gear=None,number=8):
    """Folded sheet-metal shell, with separate pillars, cage and wheel faces."""
    m=Model()
    q=m.quad
    steel=(189,179,164)
    dark=(66,63,61)
    glass=(82,80,74)
    tail=1.86 if wagon else .85
    # Longitudinal stations give the wings a crown and taper both bumpers.
    ribs=[(-2.31,.84,.71),(-1.87,.99,.87),(-1.01,1.02,.92),
          (1.24,1.00,.91),(1.98,.96,.85),(2.24,.88,.82)]
    for (z,w,h),(v,d,k) in zip(ribs,ribs[1:]):
        q((-w,h,z),(w,h,z),(d,k,v),(-d,k,v),paint,9)
        for side in (-1,1):
            q((side*w,.29,z),(side*d,.29,v),(side*d,k,v),(side*w,h,z),
              (222,212,191) if z==-1.01 else paint,number if z==-1.01 else 9,
              ((1,1),(0,1),(0,0),(1,0)) if side==1 else ((0,1),(1,1),(1,0),(0,0)))
            q((side*w,h,z),(side*d,k,v),(side*(d+.023),k-.055,v),
              (side*(w+.023),h-.055,z),steel,2)
    for z,w,h in (ribs[0],ribs[-1]):
        q((-w,.3,z),(w,.3,z),(w,h,z),(-w,h,z),paint,9)
        m.box(0,.39,z,w*2.08,.16,.17,steel,tile=9)
        for s in (-1,1):
            x=s*.631
            m.box(x,.642,z,.42,.18,.072,rubber)
            q((x-.19,.58,z*1.027),(x+.19,.58,z*1.027),
              (x+.19,.70,z*1.027),(x-.19,.70,z*1.027),
              (142,34,18) if z>0 else (215,205,158))
    m.box(0,.61,2.252,.39,.148,.05,dark,tile=2)
    m.box(0,.62,-2.337,.77,.15,.041,steel,tile=6)
    q((-.90,.924,-1.07),(.90,.924,-1.07),(.731,1.42,-.45),(-.731,1.42,-.45),glass,10)
    rz=2.04 if wagon else 1.49
    q((-.88,.92,rz),(.88,.92,rz),(.72,1.42,tail),(-.72,1.42,tail),glass,10)
    for s in (-1,1):
        x=.92*s
        y=.748*s
        q((x,.919,-1.07),(x,.919,rz),(y,1.42,tail),(y,1.42,-.45),glass,10)
        for foot,roof,width in ((-1.11,-.49,.084),(.27,.27,.078),(rz-.18,tail-.19,.23)):
            q((x,.91,foot),(x,.91,foot+width),(y,1.435,roof+width),(y,1.435,roof),paint,9)
        q((.86*s,.91,rz+.04),(.96*s,.91,rz+.04),(.77*s,1.455,tail),(.68*s,1.455,tail),paint,9)
        q((-.62*s,.942,rz+.03),(-.54*s,.942,rz+.03),(.59*s,1.41,tail+.026),(.51*s,1.41,tail+.026),steel,2)
        wheels=m if gear is None else gear
        for z in ((-1.463,1.435) if gear is None else (0,)):
            y=.374 if gear is None else 0
            wheels.tube((.84*s,y,z),(1.075*s,y,z),.38,.38,rubber,n=10,caps=False)
            if gear is not None:
                wheels.tube((.813*s,y,z),(.842*s,y,z),.37,.37,rubber,n=8,caps=True)
            x=1.078*s
            wheels.quad((x,y-.37,z-.37),(x,y-.37,z+.37),(x,y+.37,z+.37),(x,y+.37,z-.37),steel,11)
    q((-.758,1.453,-.49),(.758,1.453,-.49),(.758,1.453,tail+.03),(-.758,1.453,tail+.03),
      (185,181,165) if paint==blue else paint,8 if paint==blue else 9,((0,0),(1,0),(1,1),(0,1)))
    # Dark contact patch and rear tyres are visible beneath the bumper.
    # Stamped seam beneath the windows and sill protectors.
    for sign in (-1,1):
        for y,w,c in ((.33,1.03,rubber),(.884,1.025,steel)):
            q((sign*w,y,-1.2),(sign*w,y,1.25),(sign*w,y+.038,1.25),
              (sign*w,y+.038,-1.2),c,2)
    for side in (-1,1):
        if gear is None:m.box(side*.86,.235,1.77,.305,.412,.402,rubber,tile=6)
        m.box(side*.644,.65,2.312,.022,.132,.025,(58,41,33))
        m.box(side*.537,.65,2.312,.022,.132,.025,(58,41,33))
        q((side*.442,.337,2.34),(side*.793,.337,2.34),
          (side*.793,.38,2.34),(side*.442,.38,2.34),steel,2)
    m.box(0,.82,2.22,1.78,.05,.083,(154,142,129),tile=2)
    m.box(.024,.68,2.286,.23,.033,.026,steel,tile=9)
    m.box(0,.274,0,1.56,.135,3.54,(37,35,32),tile=2)
    for sign in (-1,1):
        m.box(sign*.89,.41,1.53,.28,.51,.44,rubber,tile=6)
        q((sign*.73,.92,rz+.035),(sign*.05,1.425,tail+.025),
          (sign*.12,1.425,tail+.025),(sign*.80,.92,rz+.035),steel,2)
    return m.mesh()


def stadium(game):
    m=Model()
    horizon(m,False)
    for j in range(4):
        side=Model()
        for i in range(-6,7):
            x=i*4
            side.quad((x-2,0,-25.5),(x+2,0,-25.5),(x+2,.98,-25.5),(x-2,.98,-25.5),
                      (197,183,150) if i%3==0 else (151,144,135),13 if i%3==0 else 0)
            side.quad((x-2,.98,-25.5),(x+2,.98,-25.5),(x+2,.98,-26.5),(x-2,.98,-26.5),chrome,0)
            side.quad((x-.07,0,-27),(x+.07,0,-27),(x+.07,4,-27),(x-.07,4,-27),rubber)
            if j%2 or abs(i)>1:
                side.quad((x-2,.1,-29),(x+2,.1,-29),(x+2,6.6,-36),(x-2,6.6,-36),(147,149,149),12)
                side.quad((x-2,6.6,-36),(x+2,6.6,-36),(x+2,7.2,-36),(x-2,7.2,-36),chrome,2)
        # Continuous corner grandstands. Corner supports fill the open gaps.
        side.quad((26,.1,-29),(29,.1,-26),(36,6.6,-26),(26,6.6,-36),(126,129,133),12)
        side.quad((26,6.6,-36),(36,6.6,-26),(36,7.2,-26),(26,7.2,-36),chrome,2)
        for t in (25,29):
            side.box(t,4,-30,.21,8,.21,rubber)
        if not j%2:
            side.box(0,3,-32,12.4,6,3,(169,157,138),tile=0)
            side.box(0,6.6,-32,10,2.4,3.68,(183,163,132),tile=14)
            side.box(0,7.95,-32,11,.33,4.05,rubber)
            side.box(0,1.9,-30,6.5,4,.13,(72,70,69),tile=1)
        for y in (1.3,2.43,3.8):
            side.quad((-27,y,-27),(27,y,-27),(27,y+.063,-27),(-27,y+.063,-27),rubber)
        for x in (-19,19):
            for d in (-.42,.42):
                side.box(x+d,6,-36,.167,12,.15,rubber)
            for k in range(8):
                y=1.5*k
                a,b=(x-.42,x+.42) if k%2 else (x+.42,x-.42)
                side.quad((a,y,-36),(a+.09,y,-36),(b+.09,y+1.5,-36),(b,y+1.5,-36),rubber)
            side.box(x,12,-36,3.5,1.8,.46,rubber)
            side.quad((x-2.8,6.45,-35),(x+2.8,6.45,-35),(x+2.8,7.44,-35),(x-2.8,7.44,-35),
                      (185,168,139),13)
            for y in (11.59,12.41):
                for i in range(-2,3):
                    a=x+i*.65
                    side.quad((a-.25,y-.23,-35.7),(a+.25,y-.23,-35.7),
                              (a+.25,y+.23,-35.7),(a-.25,y+.23,-35.7),(255,241,198))
        m.parts.append(side.mesh().moved((0,0,0),90*j))
    for s in (-1,1):
        game.add(BoxCollider(-28,26*s-.5,28,26*s+.5),BoxCollider(26*s-.5,-28,26*s+.5,28))
    m.drape(grade)
    game.add(Object3D(m.mesh()))


class Arena(Mission):
    initial=bytes(44)
    title='IMPACTS'
    goal=6
    win='   EVENT WON'
    loss='   TIME EXPIRED'
    accent=gold

    def setup(self,image,call):
        super().setup(image,call)

        self.debris=Burst(image,seed=79,count=13,frames=13,
                          colors=[(94,103,112),(63,52,43),(101,75,37),(160,158,142)],
                          speed=5.8,up=(1.2,4.7),width=.073,length=.022)
        self.sparks=Burst(image,seed=423,count=18,frames=10,
                          colors=[(255,235,154),(253,146,37),(255,202,88)],
                          speed=7.6,up=(1.7,5.6),width=.034,length=.029)
        self.shade=bytearray()
        for z in (-65,60):
            light.spot(self.shade,0,5,z,122,167,(158,155,150))
        self.lamps=bytearray()
        self.cones=bytearray()
        self.smoke=bytearray()
        self.dust=bytearray()
        # Two short wakes, with darker centres and a softer trailing edge.
        for side in (-1,1):
            for j in range(5):
                light.vertical(self.dust,side*(61+8*j),14+6*j,108+j*22,
                               29+j*5,22+j*4,(17,14,9),profile=0)
        for j in range(4):
            light.vertical(self.smoke,-14+6*j,67+15*j,-85+j*16,
                           26+6*j,34+j*4,(50,48,46),profile=0)
        for x in (-40,40):
            light.vertical(self.lamps,x,41,-154,54,38,(255,231,173))
            light.vertical(self.lamps,x,41,151,35,22,(157,22,6))
            light.emit_quad(self.cones,[(x+t*w,y,z) for z,y,w in
                            ((-147,6,47),(-399,9,119)) for t in (-1,1)],(109,97,74),2)

        self.lights=bytearray()
        for x in (-19,19):
            for z in (-35,35):
                light.vertical(self.lights,x*64,14*64,z*64,330,225,(230,206,171))
                light.vertical(self.lights,z*64,14*64,x*64,330,225,(230,206,171),axis=1)

    def wall_contact(self,image,axis):
        # Called only on a blocked axis. Preserve r0/r1/r12 until both axes settle.
        image.emit(f""" ldr r2,[r8,#{16+4*axis}]
 cmp r2,#0
 rsblt r3,r2,#0
 movge r3,r2
 cmp r3,#4096
 strge r2,[r8,#144]
 movge r3,#{axis}
 strge r3,[r8,#148]""")

    def tick(self,image,grid,triggers):
        e=image.emit
        self.clock(image)
        e(""" ldr r2,[r8,#40]
 cmp r2,#6
 blt arenaLive
 cmp r1,#0
 moveq r2,#1
 streq r2,[r8,#124]
 b arenaDone
arenaLive:
 ldr r2, =6000
 cmp r0,r2
 movge r2,#2
 strge r2,[r8,#124]
""")
        e('arenaDone:')
        c=image.contacts
        front,rear=c.damage(-1,0),c.damage(-1,1)
        e(f""" ldr r0,[r8,#144]
 cmp r0,#0
 beq noWallHit
 mov r1,#0
 str r1,[r8,#144]
 ldr r1,[r8,#128]
 cmp r1,#0
 bne noWallHit
 ldr r1,[r8,#40]
 cmp r1,#6
 bge noWallHit
 cmp r0,#0
 movge r3,#128
 mvnlt r3,#127
 ldr r1,[r8,#148]
 ldr r0,[r8]
 ldr r2,[r8,#4]
 mov r0,r0,lsl #6
 mov r2,r2,lsl #6
 cmp r1,#0
 addeq r0,r0,r3,lsl #16
 addne r2,r2,r3,lsl #16
 str r0,[r8,#{c.point}]
 str r2,[r8,#{c.point+8}]
 ldr r1,[r8,#12]
 cmp r1,#0
 ldrge r2,[r8,#{front}]
 ldrlt r2,[r8,#{rear}]
 add r2,r2,#1
 strge r2,[r8,#{front}]
 strlt r2,[r8,#{rear}]
 mov r0,#0
 str r0,[r8,#152]
 mov r0,#50
 str r0,[r8,#116]
 str r0,[r8,#128]
 mov r0,#4096
 str r0,[r8,#{c.strength}]""")
        grade.load(image,self.grade_table,'r0')
        e(f' add r0,r0,#3145728\n str r0,[r8,#{c.point+4}]')
        image.sound.cue(image,'crash')
        e('noWallHit:')

    def on_contact(self,image,contact):
        # Game rules decide how much speed merits a point.
        e=image.emit
        e(f""" ldr r0,[r8,#40]
 cmp r0,#6
 bge endImpact
 ldr r3,[r8,#{contact.strength}]
 cmp r3,#2048
 blt endImpact
 mov r2,#{contact.recovery}
 str r2,[r8,#128]
 mov r2,#50
 str r2,[r8,#116]
 mov r0,#0
 str r0,[r8,#152]
 cmp r3,#4096
 blt crashSound
 @ A severe hit feeds the vertical spring and momentarily pitches the nose.
 ldr r0,[r8,#{image.motion.b+24}]
 mov r2,r3,lsl #2
 cmp r2,#65536
 movgt r2,#65536
 cmp r0,r2
 strlt r2,[r8,#{image.motion.b+24}]
 ldr r0,[r8,#120]
 cmp r0,#255
 addlt r0,r0,#1
 strlt r0,[r8,#120]
 cmp r1,#4096
 blt crashSound
 ldr r0,[r8,#40]
 cmp r0,#6
 bge crashSound
 mov r0,#1
 str r0,[r8,#152]
 ldr r0,[r8,#40]
 add r0,r0,#1
 str r0,[r8,#40]
crashSound:""")
        image.sound.cue(image,'crash')
        e('endImpact:')

    def draw_body(self,image,call,mesh,index):
        draw_staged(image,call,mesh,[(image.contacts.damage(index,i),crush(mesh,side))
                                     for i,side in enumerate((-1,1))])

    def body_lights(self,image,call,k):
        # The headlight housings buckle with the shell. Disable their flare
        # on crushed bodywork. Let severe engine damage vent under the hood.
        e=image.emit
        tag=k+1
        e(f""" ldr r0,[r8,#{image.contacts.damage(k,0)}]
 cmp r0,#2
 bge smoke{tag}
 ldr r0,[r8,#{image.contacts.damage(k,1)}]
 cmp r0,#1
 bge lampsEnd{tag}""")
        light.draw(image,call,self.lamps)
        e(f""" b lampsEnd{tag}
smoke{tag}:
 ldr r0,[r8,#112]
 and r0,r0,#31
 mov r1,r0,lsl #16
 mov r2,r0,lsl #17""")
        call('glTranslatex',0,'r1','r2')
        light.draw(image,call,self.smoke,shadow=True)
        e(f'lampsEnd{tag}:')

    def footprints(self,image,call,k):
        light.draw(image,call,self.shade,shadow=True)
        image.emit(f""" ldr r0,[r8,#{image.contacts.damage(k,0)}]
 cmp r0,#2
 bge conesEnd{k+1}""")
        light.draw(image,call,self.cones)
        image.emit(f'conesEnd{k+1}:')

    def world(self,image,call):
        ground(image,call,grade,stations=(-24,-16,0,16,24),tint=bank_color)
        e=image.emit
        e(""" mov r0,#0
 str r0,[r8,#32]
 ldr r1,[r8,#12]
 cmp r1,#0
 rsblt r1,r1,#0
 cmp r1,#2048
 movge r0,#1
 cmp r1,#9216
 movge r0,#2""")
        image.sound.idle_voice(image,('idle','pull','fast'))
        e(f''' ldr r0,[r8,#128]
 cmp r0,#0
 bne noSkid
 ldr r1,[r8,#12]
 cmp r1,#8192
 blt noSkid
 ldr r0,[r8,#112]
 and r0,r0,#63
 cmp r0,#5
 bge noSkid
 ldr r0,[r8,#{image.motion.b+40}]
 cmp r0,#0
 rsblt r0,r0,#0
 cmp r0,#2048
 blt noSkid''')
        image.sound.cue(image,'skid')
        e('noSkid:')
        for k,c in enumerate(((206,152,63),(157,67,48),(114,115,113))):
            image.pool()
            call('glPushMatrix')
            image.contacts.transform(image,call,k,ground=True)
            self.footprints(image,call,k)
            image.contacts.chassis(image,call,k)
            atlas.begin(call)
            self.draw_body(image,call,_pack(stock(c,k==1,number=(3,4,7)[k])),k)
            atlas.end(call)
            self.body_lights(image,call,k)
            call('glPopMatrix')
        call('glPushMatrix')
        grade.load(image,self.grade_table,'r1')
        e(""" ldr r0,[r8]
 ldr r2,[r8,#4]
 mov r0,r0,lsl #6
 mov r2,r2,lsl #6""")
        call('glTranslatex','r0','r1','r2')
        # Keep the projected light and shadow on the road while airborne.
        call('glPushMatrix')
        grade.load(image,self.grade_table,'r0',4)
        call('glRotatex','r0',ONE,0,0)
        yaw=""" ldr r0,[r8,#8]
 mov r0,r0,lsl #8
 mov r2,r0,lsr #14
 mvn r1,#89
 mul r0,r1,r2"""
        e(yaw)
        call('glRotatex','r0',0,ONE,0)
        self.footprints(image,call,-1)
        e(f""" ldr r0,[r8,#12]
 cmp r0,#4096
 blt dirtDone
 ldr r0,[r8,#{image.motion.b+32}]
 cmp r0,#524288
 bgt dirtDone
 ldr r0,[r8,#112]
 and r0,r0,#15
 mov r1,r0,lsl #16
 mov r2,r0,lsl #17""")
        call('glTranslatex',0,'r1','r2')
        light.draw(image,call,self.dust)
        e('dirtDone:')
        call('glPopMatrix')
        e(yaw)
        call('glRotatex','r0',0,ONE,0)
        image.motion.chassis(image,call)
        self.body_lights(image,call,-1)
        call('glPopMatrix')
        e(' ldr r0,[r8,#116]\n cmp r0,#0\n beq sparksDone')
        call('glPushMatrix')
        e(f' add r3,r8,#{image.contacts.point}\n ldmia r3,{{r0,r1,r2}}')
        call('glTranslatex','r0','r1','r2')
        e(' ldr r0,[r8,#116]\n rsb r0,r0,#50')
        self.sparks.draw(image,call)
        e(f' ldr r0,[r8,#{image.contacts.strength}]\n cmp r0,#8192\n blt debrisEnd')
        e(' ldr r0,[r8,#116]\n rsb r0,r0,#50')
        self.debris.draw(image,call)
        e('debrisEnd:')
        call('glPopMatrix')
        e('sparksDone:')
        light.draw(image,call,self.lights)

    def overlay(self,image,p):
        e=image.emit
        p.box(252,8,60,18,(25,17,14,219))
        p.color(cream)
        # Wheel speed in km/h, capped before indexing the digit strip.
        e(""" ldr r0,[r8,#12]
 cmp r0,#0
 rsblt r0,r0,#0
 mov r1,#360
 mul r2,r0,r1
 add r2,r2,#32768
 mov r2,r2,lsr #16
 cmp r2,#99
 movgt r2,#99
 str r2,[r8,#140]""")
        p.box(238,213,74,18,(25,17,14,205))
        p.color(cream)
        p.variants(tuple(f'{i:02} KM/H' for i in range(100)),self.state+140,214,248)
        # Derive the remaining seconds from the simulation clock.

        e(' ldr r0,[r8,#112]\n mov r1,#60')
        e('seconds:\n cmp r0,#100\n blt secondsDone\n sub r0,r0,#100\n sub r1,r1,#1\n b seconds\nsecondsDone:\n str r1,[r8,#136]')
        p.variants(tuple(f'00:{i:02}' if i<60 else '01:00' for i in range(61)),self.state+136,10,264)
        e(' ldr r0,[r8,#116]\n cmp r0,#0\n beq hitDone\n ldr r1,[r8,#152]\n cmp r1,#0\n beq hitDone')
        p.color(gold)
        p.text('+1',28,26)
        e('hitDone:')


game=Game(product='GZGA200071',hog='IRON.HOG',contacts=ArenaDrivers(((-5,-12,188),(16,-9,215),(-19,4,125)), masses=(1270,1840,1460)),grid_size=256,atlas=atlas,grade=grade,background=(126,126,133),sound=compose(True),extension=Arena())
stadium(game)
gear=Model()
car=Vehicle(stock(blue,gear=gear),position=(0,0,17),max_speed=85,acceleration=8.65,turn_rate=91,grip=.58,radius=2.15)
game.motion=DriveMotion(braking=9.0,coast=1.35,axle=gear.mesh())
game.add(car,ChaseCamera(car,distance=6.1,height=3.10,pitch=14.0))

if __name__=='__main__':
    build(game,'IronOval',__file__)
