"""Procedural artwork for the two sample games. All coordinates are meters."""
from math import cos, sin, tau
from random import Random
from .game import Object3D, Track, Mesh, BoxCollider


def rgb(code):
    return tuple(bytes.fromhex(code))


class Model:
    def __init__(self):
        self.parts=[]

    def box(self, at, size, color, angle=0):
        self.parts.append(Mesh.box(size,rgb(color)).moved(at,angle))

    def tile(self, at, size, color):
        x,y,z = at
        w,h,d = (n/2 for n in size)
        self.face(color,(x-w,y+h,z-d),(x-w,y+h,z+d),
                  (x+w,y+h,z+d),(x+w,y+h,z-d))

    def face(self, color, *points):
        faces=[(points[0],a,b) for a,b in zip(points[1:],points[2:])]
        self.parts.append(Mesh(faces,[rgb(color)]*len(faces)))

    def cone(self, x, y, z, radius, height, colors, sides=6):
        def p(i):
            return (x+radius*cos(i*tau/sides),y,z+radius*sin(i*tau/sides))
        for i in range(sides):
            self.face(colors[i%len(colors)],p(i),(x,y+height,z),p(i+1))

    def mesh(self):
        return Mesh.combine(*self.parts)


def rally_car():
    m=Model()
    b=m.box
    dark='18243A'
    b((0,.026,0),(2.18,.03,3.98),'303044')
    for s in (-1,1):
        for z in (-1.24,1.27):
            b((s*.88,.36,z),(.39,.69,.76),dark)
            b((s*1.08,.36,z),(.04,.44,.47),'8594A2')
        b((s*.98,1.07,-.52),(.36,.14,.23),'FFCE54')
        b((s*.66,1.15,1.4),(.1,.57,.17),dark)
    b((0,.56,0),(1.98,.61,3.74),'E74325')
    b((0,.85,0),(1.94,.21,3.65),'FF7034')
    b((0,1.12,-.1),(1.61,.56,1.91),'1C3850')
    b((0,1.44,-.13),(1.78,.11,1.89),'FF7137')
    m.face('305973',(-.81,1.4,.78),(.81,1.4,.78),(.91,.97,1.34),(-.91,.97,1.34))
    for s in (-1,1):
        m.face('F04A27',(s*.83,1.45,.75),(s*.92,1.44,.75),
               (s*.97,.94,1.42),(s*.84,.94,1.42))
        b((s*.25,1.506,-.12),(.23,.035,1.89),'FFEBBD')
        b((s*.25,.98,1.58),(.23,.035,.49),'FFEBBD')
    b((0,.66,1.89),(1.92,.25,.09),dark)
    b((0,.29,1.86),(2,.18,.16),dark)
    b((0,.535,1.95),(.54,.18,.04),'FFF1BF')
    b((0,1.28,1.45),(2.11,.075,.28),dark)
    for s in (-1,1):
        b((s*.72,.68,1.96),(.42,.14,.045),'FF1C20')
        b((s*.84,.68,1.99),(.12,.14,.045),'FFB449')
        b((s*.6,.22,1.96),(.2,.14,.14),'BAC2C2')
    return m.mesh()


def mountain_ring(m):
    rng=Random(72)
    for i in range(24):
        a=tau*i/24
        x,z=78*cos(a),78*sin(a)
        h=rng.uniform(14,32)
        # Ring and snowy cap share exact edges, including at the seam.
        def peak(j, level):
            a=tau*j/6
            return (x+21*(1-level)*cos(a),-4+level*h,z+21*(1-level)*sin(a))
        for j in range(6):
            a,b=peak(j,0),peak(j+1,0)
            c,d=peak(j+1,.74),peak(j,.74)
            m.face(('598398','7097A6','80AABC','61899A')[j%4],a,b,c,d)
            m.face(('C2E1ED','E8F7F9','FEFCF3')[j%3],d,c,(x,h-4,z))
    for i in range(12):
        a=tau*i/12
        for dx,y,r in ((0,0,9),(5,1.6,4),(-4,1,5)):
            m.box((68*cos(a)+dx,19+3*(i%3)+y,68*sin(a)),(r*2,2,7),'FFFDFA')


def circuit(game):
    """Stadium loop with a pair of 44 m straights and 14 m bend radii."""
    m=Model()
    mountain_ring(m)
    m.tile((0,-.28,0),(126,.5,126),'92BD52')
    m.tile((0,.005,0),(20,.06,42),'7EA540')
    for sign in (-1,1):
        x=14*sign
        m.tile((x,.018,0),(10,.06,44),'505966')
        for s in (-1,1):
            m.tile((x+s*4.28,.064,0),(.13,.04,44),'FFFAEC')
            for k in range(22):
                m.tile((x+s*4.8,.11,k*2-21),(.68,.16,2),
                      'FFECD2' if k%2 else 'EE4936')
        for k in range(9):
            m.tile((x,.06,k*5-20),(.13,.04,2.1),'FFE8AA')
        def bend(r,i,y):
            a=i*tau/48
            return (r*cos(a),y,sign*(22+r*sin(a)))
        for k in range(24):
            for r,t,c,y in ((9,19,'505966',.048),(9,9.7,'EF4839' if k%2 else 'FFEDCD',.11),
                            (18.3,19,'FFEDCD' if k%2 else 'EF4839',.11),
                            (13.94,14.06,'FFE8AA',.064)):
                if r==13.94 and k%2:continue
                m.face(c,bend(r,k,y),bend(t,k,y),bend(t,k+1,y),bend(r,k+1,y))
    # Short collision sections follow each rail and leave room for steering.
    game.add(BoxCollider(-8,-22,8,22))
    for s in (-1,1):
        for radius in (8,20):
            for k in range(25):
                x,y,z=bend_at(radius,k,s)
                m.box((x,.45,z),(.42,.82,radius*tau/48+.1),'226873',-k*7.5*s)
                extent=radius*tau/96
                game.add(BoxCollider(x-extent,z-extent,x+extent,z+extent))
        for r in (8,20):
            x=s*r
            if r==20:game.add(BoxCollider(x-.18,-22,x+.18,22))
            for z in range(-20,21,4):
                m.box((x,.43,z),(.38,.84,4),'126575' if z%8 else '379E9F')
                m.box((x,.88,z),(.43,.11,4),'FFFBE1')
    rng=Random(9)
    for i in range(64):
        a=tau*i/64
        r=rng.uniform(25,36)
        x,z=r*cos(a),r*sin(a)+(22 if i<32 else -22)
        pine(m,x,z,rng.uniform(4,9))
    for x in (-25,25,-4,4):
        for z in range(-20,21,7):
            pine(m,x,z,rng.uniform(3,6))
    # Start gantry and road markings.
    for x in (-19.2,-8.8):
        m.box((x,2.5,-1),(.41,5,.55),'1B394C')
    m.box((-14,5,-1),(11.6,1.5,.7),'15394F')
    for i in range(18):
        for j in range(2):
            x,y = -19.4+.6*i,4.4+.6*j
            m.face('FFF0CA' if (i+j)%2 else '152D44',
                   (x,y,-.59),(x+.6,y,-.59),(x+.6,y+.6,-.59),(x,y+.6,-.59))
            if (i+j)%2:
                m.tile((-18.25+.5*i,.089,-1+.5*j),(.5,.04,.5),'F9F3DB')
    game.add(Track(m.mesh()))


def bend_at(radius,k,sign):
    angle=k*tau/48
    return radius*cos(angle),0,sign*(22+radius*sin(angle))


def pine(m,x,z,h):
    m.cone(x,0,z,.26,h*.6,('744336',),4)
    m.cone(x,h*.21,z,h*.32,h*.65,('145852','206B56','227964'),5)
    m.cone(x,h*.46,z,h*.24,h*.6,('228356','36985B','5EB751'),5)


def token(x,z):
    m=Model()
    for i in range(6):
        a,b=i*tau/6,(i+1)*tau/6
        u,v=(.58*cos(a),1.42,.58*sin(a)),(.58*cos(b),1.42,.58*sin(b))
        m.face('FFE663' if i%2 else 'FFFABC',u,v,(0,2.38,0))
        m.face('EF851C' if i%2 else 'FFB322',u,v,(0,.46,0))
    return Object3D(m.mesh(),(x,0,z))


def courtyard(game):
    m=Model()
    mountain_ring(m)
    for i in range(-4,4):
        for j in range(-4,4):
            x,z=4*i+2,4*j+2
            m.tile((x,-.12,z),(3.96,.24,3.96),'C59771' if (i+j)%2 else 'D7AC81')
    m.tile((0,-.21,0),(33,.1,33),'986D58')
    for x,z,w,d in ((0,-16,33,1),(0,16,33,1),(-16,0,1,32),(16,0,1,32)):
        game.add(BoxCollider(x-w/2,z-d/2,x+w/2,z+d/2))
        m.box((x,2,z),(w,4,d),'F1C48A')
        m.box((x,.51,z),(w+.23,1,d+.23),'967464')
        m.box((x,3.7,z),(w+.36,.28,d+.36),'D46E43')
        for i in range(-15,16,5):
            u,v=(i,z) if w>d else (x,i)
            m.box((u,2,v),(1.5,4.6,1.5),'E79858')
            m.box((u,4.42,v),(1.68,.22,1.68),'884A3E')
            m.box((u,4.76,v),(1.25,.42,1.25),'F7BC68')
    for i in range(12):
        a=i*tau/12
        x,z=25*cos(a),25*sin(a)
        h=6+(i*3)%7
        m.box((x,h/2,z),(6,h,7),'ECA764')
        m.box((x,h,z),(6.4,.46,7.4),'915149')
        m.cone(x,h+.1,z,3.2,3,('237882','2E91A3','3EBBB8'),8)
        m.box((x,h+3.1,z),(.21,1.8,.21),'663C39')
        m.box((x+1,h+3.7,z),(2,.68,.08),'FF4B38')
    for x,z in [(-6,-4),(6,-4),(-9,6),(10,5),(-3,-11),(4,10)]:
        game.add(BoxCollider(x-1.6,z-1.6,x+1.6,z+1.6))
        m.box((x,1.45,z),(3.2,2.9,3.2),'258896')
        for y in (.16,2.75):
            m.box((x,y,z),(3.36,.27,3.36),'18475A')
        for dx in (-1.45,1.45):
            for dz in (-1.45,1.45):
                m.box((x+dx,1.5,z+dz),(.3,2.8,.3),'204C5C')
        for j in range(-2,3):
            m.box((x+j*.48,1.48,z+1.62),(.22,.62,.06),'FFB64D',0)
    game.add(Object3D(m.mesh()))


def bullseye(x,z,yaw):
    m=Model()
    m.box((0,.62,0),(.24,1.24,.06),'303047')
    m.box((0,.11,0),(1.4,.22,.85),'363148')
    for r,depth,c in ((1.02,0,'482A39'),(.93,.05,'F33627'),(.68,.1,'FFEEC4'),(.39,.15,'E72228')):
        for i in range(12):
            def p(k):
                return (r*cos(k*tau/12),1.65+r*sin(k*tau/12),depth)
            m.face(c,(0,1.65,depth),p(i),p(i+1))
            m.face(c,(0,1.65,-depth),p(i)[:2]+(-depth,),p(i+1)[:2]+(-depth,))
    return Object3D(m.mesh(),(x,0,z),yaw)


def blaster():
    m=Model()
    m.box((.21,-.19,-.45),(.16,.18,.54),'1E2D43')
    m.box((.21,-.15,-.48),(.18,.1,.44),'E66527')
    m.box((.21,-.11,-.48),(.11,.055,.34),'495976')
    m.box((.21,-.14,-.78),(.12,.09,.22),'364459')
    m.box((.21,-.115,-.27),(.13,.055,.04),'202F40')
    m.box((.21,-.11,-.24),(.08,.02,.025),'42ECD7')
    m.box((.21,-.162,-.171),(.184,.132,.034),'D2512C')
    m.box((.21,-.162,-.147),(.14,.099,.022),'132039')
    m.box((.21,-.161,-.131),(.091,.046,.017),'5BF3D6')
    m.box((.21,-.099,-.398),(.037,.042,.28),'1E2D43')
    m.box((.21,-.08,-.47),(.026,.02,.055),'F7D45B')
    return m.mesh().moved((-.03,.006,-.33))
