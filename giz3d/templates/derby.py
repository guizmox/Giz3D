"""Iron Oval. Stay running as the field thins out."""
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
from giz3d.motion import DriveMotion, Spring

grade=Grade([(-52,3.8),(-42,2.4),(-36,1.15),(-28,.25),(-19,0),
             (0,0),(19,0),(28,.25),(36,1.15),(42,2.4),(52,3.8)])

rubber=(28,25,30)
chrome=(156,154,143)
cream=(243,231,184)
rust=(139,66,34)
gold=(255,185,43)


blue=(242,239,231)


def livery_atlas():
    # Three slanted, worn door numbers. Reuse tiles not sampled in the bowl.
    materials=page.copy()
    y,x=np.mgrid[:64,:64]
    # A bright cloud bank in the existing sky tile, mirrored at the seams.
    rng=np.random.default_rng(411)
    cloud=np.zeros_like(x,float)
    for n in (2,4,8,16,32):
        patch=rng.normal(size=(n+1,n+1))
        f=np.linspace(0,n,64)
        rows=np.array([np.interp(f,np.arange(n+1),r) for r in patch])
        cloud+=np.array([np.interp(f,np.arange(n+1),r) for r in rows.T]).T/n**.62
    cover=np.clip(.23+.96*cloud+.008*y,0,1)
    sky=np.array([30,96,164])+(np.array([252,252,239])-[30,96,164])*cover[:,:,None]
    materials[192:,192:]=sky
    # Satin enamel. Preserve panel wear without black patches across the roof.
    for x0 in (0,64):
        block=materials[128:192,x0:x0+64]
        block[:]=np.clip(block.astype(float)*.40+148,0,255)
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


def crush(mesh,side,right):
    # Split the rails at the centreline. A crease behind the crumple zone
    # lifts the bonnet or deck while the bumper droops and folds inward.
    def bend(xyz,stage):
        x,y,z=xyz.T
        depth=side*z
        edge=np.clip((depth-99)/45,0,1)
        edge[(y<17)|(y>65)|((x>=0)!=right)]=0
        # Preserve wheels on the merged rival mesh.
        edge[(abs(x)>=53)&(y<49)&(depth<=119)]=0
        rail=1 if right else -1
        fold=edge*(.68+.26*abs(x)/68+.13*np.cos(.15*x))
        hinge=np.clip(1-abs(depth-119)/23,0,1)
        y+=np.rint(stage*edge*np.where(y>=44,
            17*hinge+4*np.sin(x*.14+side)-2,-5+2*np.sin(x*.19)))
        z-=np.rint(side*(14 if stage==1 else 34)*fold)
        x-=np.rint(rail*stage*edge*(2+3*np.cos(.1*y)))
        return xyz
    return stages(mesh,(lambda xyz:bend(xyz,1),lambda xyz:bend(xyz,2)))


def roof_damage(mesh):
    def dent(xyz,stage):
        x,y,z=xyz.T
        load=np.clip((y-67)/18,0,1)
        y-=np.rint(load*(8+3*np.sin(.07*x+.11*z))*stage)
        x+=np.rint(load*stage*3)
        return xyz
    return stages(mesh,(lambda xyz:dent(xyz,1),lambda xyz:dent(xyz,2)))


def bank_color(x,z):
    # Floodlights fall off towards the stands. Keep the centre a cooler tone.
    shade=min(1.,max(0.,(max(abs(x),abs(z))-17)/9))
    return tuple(round(c*(1-.15*shade)) for c in (177,181,190))


def stock(paint,wagon=False,gear=None,number=8):
    """Folded sheet-metal shell, with separate pillars, cage and wheel faces."""
    m=Model()
    q=m.quad
    steel=(189,179,164)
    dark=(66,63,61)
    glass=(82,80,74)
    # Arch openings follow the tyres. A second belt folds in toward the glass.
    tail=1.77 if wagon else (.55 if number in (8,3) else .93)
    ribs=[(-2.31,.76,.645),(-2.08,.94,.748),(-1.88,1,.81),(-1.74,1.026,.86),
          (-1.46,1.04,.89),(-1.18,1.027,.91),(-1.02,1,.92),
          (1.0,1,.92),(1.15,1.03,.921),(1.44,1.04,.92),(1.72,1.026,.90),
          (1.86,1,.88),(2.09,.926,.84),(2.24,.79,.78)]
    bottoms=(.33,.29,.34,.674,.795,.67,.29,.29,.67,.795,.67,.34,.3,.34)
    for j,((z,w,h),(v,d,k)) in enumerate(zip(ribs,ribs[1:])):
        q((.91*-w,h,z),(.91*w,h,z),(.91*d,k,v),(-.91*d,k,v),paint,9)
        for side in (-1,1):
            door=j==6
            q((side*w,bottoms[j],z),(side*d,bottoms[j+1],v),
              (side*d,k-.074,v),(side*w,h-.074,z),
              (226,216,195) if door else paint,number if door else 9,
              ((1,1),(0,1),(0,0),(1,0)) if side==1 else ((0,1),(1,1),(1,0),(0,0)))
            q((side*w,h-.074,z),(side*d,k-.074,v),(side*d*.91,k,v),
              (side*w*.91,h,z),tuple(min(255,int(c*1.3)) for c in paint),9)
    for z,w,h in (ribs[0],ribs[-1]):
        q((-w,.3,z),(w,.3,z),(w,h,z),(-w,h,z),paint,9)
        m.box(0,.39,z,w*2.08,.16,.17,steel,tile=9)
        for s in (-1,1):
            x=s*.631
            q((x-.19,.52,z*1.01),(x+.19,.52,z*1.01),(x+.19,.73,z*1.01),(x-.19,.73,z*1.01),rubber)
            q((x-.19,.58,z*1.027),(x+.19,.58,z*1.027),
              (x+.19,.70,z*1.027),(x-.19,.70,z*1.027),
              (142,34,18) if z>0 else (215,205,158))
    m.box(0,.61,2.252,.39,.148,.05,dark,tile=2)
    m.box(0,.62,-2.337,.77,.15,.041,steel,tile=6)
    # A raked windshield, tapered pillars and a shallow crown on the fastback.
    rz=1.98 if wagon else 1.65
    top=1.49 if wagon else (1.323 if number in (8,3) else 1.405)
    front=-.32 if not wagon else -.52
    q((-.907,.913,-1.16),(.907,.913,-1.16),(.67,top,front),(-.67,top,front),glass,10)
    q((-.87,.907,rz),(.87,.907,rz),(.67,top,tail),(-.67,top,tail),glass,10)
    for s in (-1,1):
        x=.914*s
        y=.682*s
        q((x,.91,-1.16),(x,.91,rz),(y,top,tail),(y,top,front),glass,10)
        for foot,roof,width in ((-1.19,front-.03,.073),(.18,.15,.082),(rz-.34,tail-.19,.23)):
            q((x,.91,foot),(x,.91,foot+width),(y,top,roof+width),(y,top,roof),paint,9)
        q((.81*s,.903,rz+.04),(.936*s,.90,rz+.04),(.70*s,top,tail),(.58*s,top,tail),paint,9)
        q((.66*s,.91,rz+.03),(.051*s,top,tail+.026),
          (.125*s,top,tail+.026),(.737*s,.91,rz+.03),steel,2)
        wheels=m if gear is None else gear
        for z in ((-1.463,1.435) if gear is None else (0,)):
            y=.374 if gear is None else 0
            segments=8 if gear is None else 10
            wheels.tube((.84*s,y,z),(1.075*s,y,z),.38,.38,rubber,n=segments,caps=False)
            if gear is not None:
                wheels.tube((.813*s,y,z),(.842*s,y,z),.37,.37,rubber,n=8,caps=True)
            x=1.078*s
            # Radial wheel faces avoid rectangular tyre silhouettes.
            for j in range(segments):
                a,b=(j*2*np.pi/segments,(j+1)*2*np.pi/segments)
                def point(t,r):
                    return (x,y+r*np.sin(t),z+r*np.cos(t))
                wheels.quad(point(a,.375),point(b,.375),point(b,.204),point(a,.204),rubber)
            wheels.quad((x,y-.206,z-.206),(x,y-.206,z+.206),(x,y+.206,z+.206),(x,y+.206,z-.206),steel,11)
    q((-.69,top,front),(.69,top,front),(.69,top,tail),(-.69,top,tail),
      (255,255,255) if paint==blue else paint,8 if paint==blue else 9)
    for sign in (-1,1):
        q((sign*1.01,.31,-1),(sign*1.01,.31,1),(sign*1.01,.38,1),(sign*1.01,.38,-1),rubber,2)
    # Rear transom, dark lamp surrounds and a shallow deck lip.
    for sign in (-1,1):
        q((.27*sign,.56,2.273),(.845*sign,.53,2.273),
          (.845*sign,.718,2.273),(.27*sign,.74,2.273),rubber)
        for t in ((.51,.68) if gear else ()):
            q((sign*t,.56,2.31),(sign*(t+.02),.56,2.31),
              (sign*(t+.02),.715,2.31),(sign*t,.715,2.31),dark)
        q((.77*sign,.3,2.26),(.952*sign,.3,2.09),
          (.952*sign,.775,2.09),(.77*sign,.74,2.26),paint,9)
    if not wagon:
        q((-.92,.864,2.022),(.92,.864,2.022),(.84,.966,2.23),(-.84,.966,2.23),paint,9)
        q((-.84,.966,2.23),(.84,.966,2.23),(.79,.783,2.237),(-.79,.783,2.237),dark,2)
    # Welded side protection, engine vents and exposed differential.
    for sign in (-1,1):
        a,b=sign*1.038,sign*1.039
        q((a,.4,-1.02),(a,.4,1.01),(b,.493,1.01),(b,.493,-1.02),steel,2)
        q((sign*.29,.861,-1.72),(sign*.66,.861,-1.72),
          (sign*.61,.922,-1.27),(sign*.22,.922,-1.27),rubber,6)
    q((-.62,.154,-1.5),(.62,.154,-1.5),(.62,.154,1.56),(-.62,.154,1.56),dark,6)
    if gear is not None:
        for sign in (-1,1):
            q((sign*.8,.33,2.351),(sign*.72,.33,2.351),
              (sign*.55,.84,2.291),(sign*.641,.84,2.291),steel,2)
            q((sign*.77,top+.011,front),(sign*.59,top+.011,front),
              (sign*.59,top+.011,tail),(sign*.77,top+.011,tail),rubber)
        for x in (-.57,.57):
            m.tube((x,.252,2.05),(x,.252,2.34),.075,.075,steel,2,6,False)
            q((x-.055,.197,2.346),(x+.055,.197,2.346),
              (x+.055,.307,2.346),(x-.055,.307,2.346),rubber)
    m.box(0,.274,0,1.55,.135,3.54,(37,35,32),tile=2)
    return m.mesh()


def stadium(game):
    """Eight clipped straights. The outer apron rises behind the collision line."""
    m=Model()
    horizon(m,False)
    for part in m.parts[::2]:
        part.colors[:]=255
    for j in range(8):
        side=Model()
        q=side.quad
        for i in range(-5,5):
            x=i*3.54
            y=x+3.54
            # Sloping concrete, painted diagonal stripes and a tyre rail.
            q((x,-.12,-42),(y,-.12,-42),(y*1.07,1.95,-45),(x*1.07,1.95,-45),
              (184,183,170),0)
            q((x,.03,-41.97),(y,.03,-41.97),(y*1.03+.55,.94,-43.27),
              (x*1.03+.55,.94,-43.27),(212,36,26) if i%2 else (248,241,222))
            q((x*1.07,1.94,-45),(y*1.07,1.94,-45),(y*1.07,2.34,-45),
              (x*1.07,2.34,-45),rubber,2)
            if j%2 or abs(i+.5)>1:
                q((x*1.07,2.3,-45),(y*1.07,2.3,-45),(y*1.36,9,-57),
                  (x*1.36,9,-57),(218,219,215),12)
                q((x*1.36,9,-57),(y*1.36,9,-57),(y*1.36,9.45,-57),
                  (x*1.36,9.45,-57),chrome,2)
            if i in (-4,2):
                q((x,2.4,-44.9),(x+6,2.4,-44.9),(x+6,3.55,-44.9),
                  (x,3.55,-44.9),(255,241,208),13)
        if not j%2:
            side.box(0,4,-47,10,8,5,(224,111,72),tile=0)
            side.box(0,2.76,-44.4,6.6,4.7,.18,(47,80,74),tile=1)
            side.box(0,8.2,-47,11,.48,6,rubber)
            side.box(0,9.65,-47,6.2,2.7,3.6,(189,173,141),tile=14)
            side.box(0,11,-47,7,.38,4,rubber)
        if j in (0,3,5,6):
            for x,h in ((-13,22),(-7,17)):
                side.tube((x,1,-62),(x,h,-62),2.65,1.9,(212,178,143),0,7,False)
                side.tube((x,h-1.6,-62),(x,h+.35,-62),2,2.04,rubber,2,7,False)
        if j%2:
            for x in (-11,11):
                side.box(x,8,-54,.25,16,.22,rubber)
                side.box(x,16,-54,5.2,2,.4,rubber)
                for k in range(5):
                    a=x-2+k
                    q((a-.34,15.4,-53.74),(a+.34,15.4,-53.74),
                      (a+.34,16.6,-53.74),(a-.34,16.6,-53.74),(255,247,205))
        m.parts.append(side.mesh().moved((0,0,0),45*j))
    for sign in (-1,1):
        game.add(BoxCollider(-44,42.5*sign-.5,44,42.5*sign+.5),
                 BoxCollider(42.5*sign-.5,-44,42.5*sign+.5,44))
    m.drape(grade)
    game.add(Object3D(m.mesh()))


class Arena(Mission):
    initial=bytes(24)+(5).to_bytes(4,"little")+bytes(16)
    title='IMPACTS'
    goal=99
    win='   EVENT WON'
    loss='   WRECKED'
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
        for z in (-65,0,60):
            light.spot(self.shade,0,7,z,128,172,(192,190,186))
        self.lamps=bytearray()
        self.cones=bytearray()
        self.smoke=bytearray()
        self.dust=bytearray()
        # Two short wakes, with darker centres and a softer trailing edge.
        for side in (-1,1):
            for j in range(5):
                light.vertical(self.dust,side*(61+8*j),14+6*j,108+j*22,
                               29+j*5,22+j*4,(17,14,9),profile=0)
        for j in range(6):
            light.vertical(self.smoke,-14+6*j,72+32*j,-85+j*12,
                           26+8*j,40+j*5,(112,107,105),profile=0)
        for x in (-40,40):
            light.vertical(self.lamps,x,41,-154,54,38,(255,231,173))
            light.vertical(self.lamps,x,41,151,35,22,(157,22,6))
            light.emit_quad(self.cones,[(x+t*w,y,z) for z,y,w in
                            ((-147,6,47),(-399,9,119)) for t in (-1,1)],(109,97,74),2)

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
        c=image.contacts
        e(" mov r2,#1")
        for k in range(c.count):
            e(f""" ldr r0,[r8,#{c.damage(k,0)}]
 ldr r3,[r8,#{c.damage(k,1)}]
 add r0,r0,r3
 cmp r0,#{c.knockout}
 addlt r2,r2,#1""")
        e(""" str r2,[r8,#136]
 cmp r2,#1
 moveq r0,#1
 streq r0,[r8,#124]
 beq arenaDone
 ldr r0,[r8,#120]
 cmp r0,#22
 movge r0,#2
 strge r0,[r8,#124]
arenaDone:""")
        # Actual roof or ground contact sets this latch in the solver.
        s=image.contacts.roll.player+48
        e(f""" ldr r0,[r8,#{s}]
 cmp r0,#0
 beq noRollSlam
 mov r0,#0
 str r0,[r8,#{s}]""")
        image.sound.cue(image,'slam')
        e('noRollSlam:')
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
 cmp r1,#99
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
 add r3,r8,#{c.corners[0]}
 addlt r3,r3,#8
 ldr r0,[r3]
 ldr r1,[r3,#4]
 add r0,r0,#1
 add r1,r1,#1
 str r0,[r3]
 str r1,[r3,#4]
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
 cmp r0,#99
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
 cmp r0,#99
 bge crashSound
 mov r0,#1
 str r0,[r8,#152]
 ldr r0,[r8,#40]
 add r0,r0,#1
 str r0,[r8,#40]
crashSound:
 ldr r0,[r8,#{contact.strength}]
 cmp r0,#6144
 bge fullCrash""")
        image.sound.cue(image,'scrape')
        e(' b endImpact\nfullCrash:')
        image.sound.cue(image,'crash')
        e('endImpact:')

    def draw_body(self,image,call,mesh,index):
        c=image.contacts
        channels=[(c.corners[index+1]+end*8+rail*4,crush(mesh,side,rail))
                  for end,side in enumerate((-1,1)) for rail in (0,1)]
        channels.append((c.roll.slots[index+1]+4,roof_damage(mesh)))
        draw_staged(image,call,mesh,channels)

    def body_lights(self,image,call,k):
        # The headlight housings buckle with the shell. Disable their flare
        # on crushed bodywork. Let severe engine damage vent under the hood.
        e=image.emit
        tag=k+1
        if k>=0:
            e(f""" ldr r0,[r8,#{image.contacts.damage(k,0)}]
 ldr r1,[r8,#{image.contacts.damage(k,1)}]
 add r0,r0,r1
 cmp r0,#{image.contacts.knockout}
 bge smoke{tag}""")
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
        image.emit(f' ldr r0,[r8,#{image.contacts.roll.slots[k+1]}]\n cmp r0,#0\n bne conesEnd{k+1}')
        image.emit(f""" ldr r0,[r8,#{image.contacts.damage(k,0)}]
 cmp r0,#2
 bge conesEnd{k+1}""")
        light.draw(image,call,self.cones)
        image.emit(f'conesEnd{k+1}:')

    def world(self,image,call):
        ground(image,call,grade,extent=52,stations=(-40,-24,0,24,40),tint=bank_color)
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
        for k,c in enumerate(((216,154,43),(65,86,109),(136,133,126),(71,103,78))):
            image.pool()
            call('glPushMatrix')
            image.contacts.transform(image,call,k,ground=True)
            self.footprints(image,call,k)
            image.contacts.chassis(image,call,k)
            atlas.begin(call)
            self.draw_body(image,call,_pack(stock(c,k==1,number=(3,4,7,8)[k])),k)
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
        image.contacts.roll.transform(image,call,-1)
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


    def overlay(self,image,p):
        e=image.emit
        p.box(218,8,102,18,(10,17,23,213))
        p.color(cream)
        # Ground speed, including slide. Approximate the vector length by
        # max + 3/8 min, then saturate the two-digit strip.
        e(""" ldr r0,[r8,#16]
 ldr r1,[r8,#20]
 cmp r0,#0
 rsblt r0,r0,#0
 cmp r1,#0
 rsblt r1,r1,#0
 cmp r1,r0
 movgt r2,r0
 movgt r0,r1
 movgt r1,r2
 add r1,r1,r1,lsl #1
 add r0,r0,r1,lsr #3
 mov r1,#360
 mul r2,r0,r1
 add r2,r2,#32768
 mov r2,r2,lsr #16
 cmp r2,#99
 movgt r2,#99
 str r2,[r8,#140]""")
        p.box(0,27,84,17,(10,17,23,213))
        p.color(cream)
        p.variants(tuple(f'{i:02} KM/H' for i in range(100)),self.state+140,28,8)
        p.variants(tuple(f'{i} RUNNING' for i in range(6)),self.state+136,10,224)
        e(' ldr r0,[r8,#116]\n cmp r0,#0\n beq hitDone\n ldr r1,[r8,#152]\n cmp r1,#0\n beq hitDone')
        p.color(gold)
        p.text('+1',46,26)
        e('hitDone:')
        # Small body outline and independent front/rear damage lamps.
        p.rectangles([(288,181,20,45,(13,20,26,183)),
                      (291,191,14,24,(158,167,174,225)),
                      (292,195,12,10,(32,41,52,233))])
        for end,y in enumerate((183,216)):
            e(f""" ldr r0,[r8,#{image.contacts.damage(-1,end)}]
 cmp r0,#2
 bge damageHot{end}""")
            p.box(291,y,14,7,(75,210,119,255))
            e(f' b lampDone{end}\ndamageHot{end}:')
            p.box(291,y,14,7,(241,85,44,255))
            e(f'lampDone{end}:')


game=Game(product='GZGA200071',hog='IRON.HOG',contacts=ArenaDrivers(((-5,-24,175),(22,-16,226),(-29,4,88),(28,13,276)),
              limit=40,octagon=True,corner_damage=True,knockout=6,roll_threshold=61500,speed=18,masses=(1270,1840,1460,1580)),grid_size=256,atlas=atlas,grade=grade,background=(106,157,201),sound=compose(True),extension=Arena())
stadium(game)
gear=Model()
car=Vehicle(stock(blue,gear=gear),position=(0,0,27),max_speed=85,acceleration=8.45,turn_rate=100,grip=.63,radius=2.15)
game.motion=DriveMotion(mass=1620,yaw_lag=4,slip_lag=4,braking=9.25,coast=.94,
                        throttle_lag=4,brake_rise=16,pitch_gain=1.65,camera_lag=5,
                        camera_transfer=True,roll_gain=1.85,
                        body=Spring(1620,165000,21300),axle=gear.mesh())
game.add(car,ChaseCamera(car,distance=7.25,height=2.86,pitch=8.1))

if __name__=='__main__':
    build(game,'IronOval',__file__)
