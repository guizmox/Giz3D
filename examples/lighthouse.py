"""Build a standalone rotating lighthouse for Gizmondo."""
from pathlib import Path
import math,sys
import numpy as np
from giz3d.scene import ColorMesh,build,ONE

def lighthouse():
    """Integer coordinates, Y up. Lighting is baked into vertex colors."""
    tri,colors=[],[]
    def face(points,hexcolor,gain=1):
        rgb=np.array(list(bytes.fromhex(hexcolor)))
        for i in range(1,len(points)-1):
            tri.append([points[0],points[i],points[i+1]])
            colors.append(np.clip(rgb*gain,0,255))
    def ring(x,z,y,h,r0,r1,color,n=12,cap=None):
        def p(i,v,r):
            a=2*math.pi*i/n
            return (x+math.cos(a)*r,v,z+math.sin(a)*r)
        for i in range(n):
            q=[p(i,y,r0),p(i+1,y,r0),p(i+1,y+h,r1)]
            if r1:q.append(p(i,y+h,r1))
            face(q,color,.83+.17*math.sin(2*math.pi*(i+.5)/n-1))
        if r1:face([p(i,y+h,r1) for i in range(n)],cap or color)
    def box(x,y,z,w,h,d,color):
        corners=[(x+i*w*.5,y,z+j*d*.5) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        top=[(u,v+h,t) for u,v,t in corners]
        for j in range(4):face([corners[j-1],corners[j],top[j],top[j-1]],color,[1,.68,.74,.92][j])
        face(top,color)
    # Island, rocks, pier and markers
    ring(0,0,-410,155,520,655,'183B51',16)
    ring(0,0,-255,23,655,655,'297585',16,'42ACAD')
    ring(-45,0,-231,88,480,412,'67637A',11)
    ring(-45,0,-143,32,412,397,'9FA968',11,'A7C672')
    for i in range(15):
        a=i*2.39
        x,z=math.sin(a)*516,math.cos(a)*516
        if z>250 and x>50:continue
        ring(x,z,-235,32+(i%3)*23,35+i%4*10,26,'525675',5,'808098')
    for i in range(7):
        box(224,-175,248+i*47,115,21,43,'D29861')
        if not i%3:
            for x in (167,281):ring(x,248+i*47,-232,105,10,10,'865147',6,'F3D1A3')
    for i in range(26):
        a=i*2.4
        radius=548+63*(i%4)/3
        box(math.sin(a)*radius,-232,math.cos(a)*radius,24+9*(i%5),2,8,'92E6D1')
    # Tower, balcony and lamp
    x,z=-96,-24
    ring(x,z,-111,48,161,155,'364260',12)
    for i,col in enumerate(('FFEFCA','DD4839','FFF4D2','DF4D36')):
        ring(x,z,-63+i*131,131,136-i*14,122-i*14,col)
    ring(x,z,461,25,101,132,'2A3651')
    ring(x,z,486,12,132,132,'36496A')
    ring(x,z,498,116,76,76,'FFCA38',10)
    for i in range(10):
        a=i*math.pi/5
        for radius,high in ((76,118),(125,39)):
            box(x+math.cos(a)*radius,498,z+math.sin(a)*radius,9,high,9,'263453')
    ring(x,z,614,17,100,100,'24334B')
    ring(x,z,631,80,100,10,'E44A36')
    ring(x,z,711,53,7,5,'384566',6)
    ring(x,z,764,14,10,0,'FFBD3E',6)
    for i in range(3):box(x,-7+131*i,z+132-i*14,34,52,12,'253356')
    # Cabin and pine trees
    box(148,-111,49,188,119,150,'FCE5AE')
    for u in (-1,1):
        g=148+94*u;face([(g,-3,-35),(g,97,49),(g,-3,133)],'FFF2D6')
        face([(40,97,49),(256,97,49),(256,-9,49+u*100),(40,-9,49+u*100)],'A13535' if u<0 else 'D6533A')
    for xx in (86,206):box(xx,-67,125,32,36,5,'33506A')
    box(148,-110,125,31,76,6,'83433B')
    box(197,33,27,25,85,25,'7B5246')
    for xx,zz,k in [(-314,-88,1),(-310,78,.75),(54,-240,.82),(225,-160,1.08),(289,-66,.64),(-200,212,.59)]:
        box(xx,-111,zz,17,58,17,'864942')
        for i,col in enumerate(('145457','187567','269275')):
            ring(xx,zz,-78+i*54*k,(139-i*13)*k,(74-i*10)*k,0,col,7)
    return ColorMesh.from_faces(tri,colors)

def compile_scene():
    mesh=lighthouse()
    def init(image,call):
        image.emit(' mov r8,#0\n mov r9,#1\n mov r10,#0')
        return mesh
    def draw(image,call,scene):
        # Time-based rotation. Play toggles rotation. Left and Right set direction.
        image.emit(''' cmp r10,#0
 sub r0,r11,r10
 mov r10,r11
 moveq r0,#0
 cmp r0,#128
 movgt r0,#128
 cmp r9,#0
 addgt r8,r8,r0,lsl #11
 sublt r8,r8,r0,lsl #11
 cmp r8,#0
 addlt r8,r8,#23592960
 cmp r8,#23592960
 subge r8,r8,#23592960''')
        call('glTranslatex',0,-93*ONE,-2240*ONE)
        call('glRotatex',21*ONE,ONE,0,0)
        call('glRotatex','r8',0,ONE,0)
        scene.draw(image,call)
    keys=""" cmp r0,#37
 mvneq r9,#0
 cmp r0,#39
 moveq r9,#1
 cmp r0,#13
 bne dispatch
 cmp r9,#0
 moveq r9,#1
 movne r9,#0"""
    return build('Lighthouse',draw,setup=init,keys=keys,background=(19,37,59),lens=(256,126,94.5,6500))

def main(dest):
    from giz3d.project import export
    exe=export(dest,'Lighthouse',compile_scene())
    print(len(exe),'bytes,',len(lighthouse().indices)//6,'triangles, one draw call')

if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'lighthouse')
