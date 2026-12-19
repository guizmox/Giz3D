"""Iron Oval. Land six high-speed impacts in one minute."""
import math
from giz3d import PathContacts
from giz3d import Game, Vehicle, ChaseCamera, BoxCollider, Object3D
from giz3d.game_arm import _pack, ONE
from giz3d.templates.workshop import Model, Mission, build, atlas, light, horizon, ground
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


def stock(paint,wagon=False,gear=None):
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
              (187,180,158) if z==-1.01 else paint,8 if z==-1.01 else 9)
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
    if gear is None:m.floor(0,0,1.98,4.27,(36,28,26),.044)
    for side in (-1,1):
        if gear is None:m.box(side*.86,.235,1.77,.305,.412,.402,rubber,tile=6)
        m.box(side*.644,.65,2.312,.022,.132,.025,(58,41,33))
        m.box(side*.537,.65,2.312,.022,.132,.025,(58,41,33))
        q((side*.442,.337,2.34),(side*.793,.337,2.34),
          (side*.793,.38,2.34),(side*.442,.38,2.34),steel,2)
    m.box(0,.82,2.22,1.78,.05,.083,(154,142,129),tile=2)
    m.box(.024,.68,2.286,.23,.033,.026,steel,tile=9)
    return m.mesh()


def stadium(game):
    m=Model()
    horizon(m,False)
    for j in range(4):
        side=Model()
        for i in range(-6,7):
            x=i*4
            side.quad((x-2,0,-25.5),(x+2,0,-25.5),(x+2,.98,-25.5),(x-2,.98,-25.5),
                      (190,178,154) if i%3==0 else (134,129,120),13 if i%3==0 else 0)
            side.quad((x-2,.98,-25.5),(x+2,.98,-25.5),(x+2,.98,-26.5),(x-2,.98,-26.5),chrome,0)
            side.box(x,2,-27,.12,4,.09,rubber)
            if j%2 or abs(i)>1:
                side.quad((x-2,.1,-29),(x+2,.1,-29),(x+2,6.6,-36),(x-2,6.6,-36),(186,178,164),12)
                side.quad((x-2,6.6,-36),(x+2,6.6,-36),(x+2,7.2,-36),(x-2,7.2,-36),chrome,2)
        if not j%2:
            side.box(0,3,-32,12.4,6,3,(169,157,138),tile=0)
            side.box(0,6.6,-32,10,2.4,3.68,(183,163,132),tile=14)
            side.box(0,7.95,-32,11,.33,4.05,rubber)
            side.box(0,1.9,-30,6.5,4,.13,(72,70,69),tile=1)
        for y in (1.3,2.43,3.8):
            side.box(0,y,-27,54,.046,.05,rubber)
        for x in (-19,19):
            for d in (-.42,.42):
                side.box(x+d,6,-36,.167,12,.15,rubber)
            for k in range(8):
                y=1.5*k
                a,b=(x-.42,x+.42) if k%2 else (x+.42,x-.42)
                side.quad((a,y,-36),(a+.09,y,-36),(b+.09,y+1.5,-36),(b,y+1.5,-36),rubber)
            side.box(x,12,-36,3.5,1.8,.46,rubber)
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


def route(k):
    # Pre-sample positions and headings at 50 Hz. Opponents cross several lanes.
    data=[]
    for j in range(512):
        t=math.tau*j/512
        if k==0:x,z,dx,dz=15*math.sin(t),-15*math.cos(t),15*math.cos(t),15*math.sin(t)
        elif k==1:x,z,dx,dz=-16*math.cos(t),8*math.sin(2*t),16*math.sin(t),16*math.cos(2*t)
        else:x,z,dx,dz=9*math.sin(2*t),18*math.cos(t),18*math.cos(2*t),-18*math.sin(t)
        data.append((x,z,-math.degrees(math.atan2(dx,-dz)),grade.height(z)))
    phase=(0,84,128)[k]
    return data[phase:]+data[:phase]


class Arena(Mission):
    initial=bytes(44)
    title='IMPACTS'
    goal=6
    win='   EVENT WON'
    loss='   TIME EXPIRED'
    accent=gold

    def setup(self,image,call):
        super().setup(image,call)

        self.sparks=Burst(image,seed=423,count=18,frames=10,
                          colors=[(255,235,154),(253,146,37),(255,202,88)],
                          speed=7.6,up=(1.7,5.6),width=.034,length=.029)
        self.lamps=bytearray()
        for x in (-40,40):
            light.vertical(self.lamps,x,41,-154,54,38,(255,231,173))
            light.vertical(self.lamps,x,41,151,35,22,(157,22,6))
            light.emit_quad(self.lamps,[(x+t*w,y,z) for z,y,w in
                            ((-147,5,39),(-515,14,140)) for t in (-1,1)],(182,164,119),2)

        self.lights=bytearray()
        for x in (-19,19):
            for z in (-35,35):
                light.vertical(self.lights,x*64,14*64,z*64,330,225,(230,206,171))
                light.vertical(self.lights,z*64,14*64,x*64,330,225,(230,206,171),axis=1)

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

    def on_contact(self,image,contact):
        # Game rules decide how much speed merits a point.
        e=image.emit
        e(f""" ldr r3,[r8,#{contact.strength}]
 mov r2,#{contact.recovery}
 str r2,[r8,#128]
 mov r2,#50
 str r2,[r8,#116]
 mov r0,#0
 str r0,[r8,#152]
 cmp r3,#3072
 blt crashSound
 cmp r1,#4096
 blt crashSound
 mov r0,#1
 str r0,[r8,#152]
 ldr r0,[r8,#40]
 add r0,r0,#1
 str r0,[r8,#40]
crashSound:""")
        image.sound.cue(image,'crash')

    def world(self,image,call):
        ground(image,call,grade)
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
            atlas.begin(call)
            call('glPushMatrix')
            image.contacts.transform(image,call,k)
            _pack(stock(c,k==1)).draw(image,call)
            atlas.end(call)
            light.draw(image,call,self.lamps)
            call('glPopMatrix')
        call('glPushMatrix')
        grade.load(image,self.grade_table,'r1')
        e(""" ldr r0,[r8]
 ldr r2,[r8,#4]
 mov r0,r0,lsl #6
 mov r2,r2,lsl #6""")
        call('glTranslatex','r0','r1','r2')
        e(""" ldr r0,[r8,#8]
 mov r2,r0,lsr #6
 mvn r1,#89
 mul r0,r1,r2""")
        call('glRotatex','r0',0,ONE,0)
        image.motion.chassis(image,call)
        light.draw(image,call,self.lamps)
        call('glPopMatrix')
        e(' ldr r0,[r8,#116]\n cmp r0,#0\n beq sparksDone')
        call('glPushMatrix')
        e(f' add r3,r8,#{image.contacts.point}\n ldmia r3,{{r0,r1,r2}}')
        call('glTranslatex','r0','r1','r2')
        e(' ldr r0,[r8,#116]\n rsb r0,r0,#50')
        self.sparks.draw(image,call)
        call('glPopMatrix')
        e('sparksDone:')
        light.draw(image,call,self.lights)
        # Camera-space dirt at the rear contact points, one additive batch.
        e(f""" ldr r0,[r8,#12]
 cmp r0,#4096
 blt dirtDone
 ldr r0,[r8,#{image.motion.b+32}]
 cmp r0,#524288
 bgt dirtDone""")
        call('glLoadIdentity')
        e(""" ldr r0,[r8,#112]
 and r0,r0,#15
 mov r1,r0,lsl #16
 mov r2,r0,lsl #17""")
        call('glTranslatex',0,'r1','r2')
        spray=bytearray()
        for side in (-1,1):
            for j in range(5):
                light.vertical(spray,side*(61+9*j),-108+6*j,-222+j*5,
                               29+j*3,26+j*3,(34,24,16),profile=0)
        light.draw(image,call,spray)
        e('dirtDone:')

    def overlay(self,image,p):
        e=image.emit
        p.box(252,8,60,18,(25,17,14,219))
        p.color(cream)
        # Derive the remaining seconds from the simulation clock.

        e(' ldr r0,[r8,#112]\n mov r1,#60')
        e('seconds:\n cmp r0,#100\n blt secondsDone\n sub r0,r0,#100\n sub r1,r1,#1\n b seconds\nsecondsDone:\n str r1,[r8,#136]')
        p.variants(tuple(f'00:{i:02}' if i<60 else '01:00' for i in range(61)),self.state+136,10,264)
        e(' ldr r0,[r8,#116]\n cmp r0,#0\n beq hitDone\n ldr r1,[r8,#152]\n cmp r1,#0\n beq hitDone')
        p.color(gold)
        p.text('+1   IMPACT',46)
        e('hitDone:')


game=Game(contacts=PathContacts(tuple(route(k) for k in range(3))),grid_size=256,atlas=atlas,grade=grade,background=(126,126,133),sound=compose(True),extension=Arena())
stadium(game)
gear=Model()
car=Vehicle(stock(blue,gear=gear),position=(0,0,17),max_speed=85,acceleration=9.8,turn_rate=96,grip=.52,radius=1.8)
patch=Model()
patch.floor(0,0,1.98,4.27,(36,28,26),.044)
game.motion=DriveMotion(axle=gear.mesh(),shadow=patch.mesh())
game.add(car,ChaseCamera(car,distance=5.51,height=2.52,pitch=11.2))

if __name__=='__main__':
    build(game,'IronOval',__file__)
