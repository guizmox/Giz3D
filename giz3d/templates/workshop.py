"""Textured geometry and UI helpers for the advanced samples."""
from giz3d.hog import asset
from pathlib import Path
import math
import numpy as np
from PIL import Image
from giz3d import Mesh
from giz3d.scene import ONE
from giz3d import illumination as light
from giz3d.rgb_page import Page


def samples():
    # Keep tile edges clear of neighbouring material samples at both resolutions.
    with Image.open(Path(__file__).with_name('materials.png')) as src:
        src=src.convert('RGB')
        n=src.width/4
        for row in range(4):
            for col in range(4):
                yield src.crop((round(col*n)+6,round(row*n)+6,
                                round((col+1)*n)-6,round((row+1)*n)-6))


tiles=list(samples())
page=np.empty((256,256,3),dtype='u1')
for i,tile in enumerate(tiles):
    x,y=i%4*64,i//4*64
    page[y:y+64,x:x+64]=tile.resize((64,64),Image.Resampling.LANCZOS)
page[:3,:3]=255
atlas=Page.from_rgb(page)


def uv(tile,coords):
    if tile is None:
        return np.full((len(coords),2),1.5/256)
    return (np.asarray(coords)*59+2.5+np.array((tile%4,tile//4))*64)/256


class Model:
    def __init__(self):
        self.parts=[]

    def box(self,x,y,z,w,h,d,c,yaw=0,tile=None):
        mesh=Mesh.box((w,h,d),c)
        pts=mesh.triangles/(w,h,d)+.5
        coords=[]
        for face in pts:
            axis=np.argmin(np.ptp(face,axis=0))
            ix,iy=((2,1),(0,2),(0,1))[axis]
            coords.append(uv(tile,[(p[ix],1-p[iy]) for p in face]))
        mesh.uv=np.array(coords)
        self.parts.append(mesh.moved((x,y,z),yaw))

    def quad(self,a,b,c,d,color,tile=None,coords=((0,1),(1,1),(1,0),(0,0))):
        tex=uv(tile,coords)
        self.parts.append(Mesh([(a,b,c),(a,c,d)],[color,color],tex[[[0,1,2],[0,2,3]]]))

    def tube(self,a,b,r1,r2,color,tile=None,n=6,caps=True):
        # Tapered cross sections around an arbitrary axis.
        a,b=np.array(a),np.array(b)
        axis=(b-a)/np.linalg.norm(b-a)
        u=np.cross(axis,[1,0,0] if abs(axis[0])<.9 else [0,1,0])
        u/=np.linalg.norm(u)
        v=np.cross(axis,u)
        ring=np.array([math.cos(i*math.tau/n)*u+math.sin(i*math.tau/n)*v for i in range(n)])
        bottom,top=a+ring*r1,b+ring*r2
        for i in range(n):
            shade=.73+.24*ring[i,1]+.03*ring[i,0]
            self.quad(bottom[i-1],bottom[i],top[i],top[i-1],np.array(color)*shade,tile)
        if caps:
            for end in (bottom,top):
                faces=[(end[0],end[i],end[i+1]) for i in range(1,n-1)]
                self.parts.append(Mesh(faces,[color]*len(faces),np.tile(uv(tile,[(0,1),(1,1),(.5,0)]),(n-2,1,1))))

    def floor(self,x,z,w,d,c,y=.025):
        self.quad((x-w/2,y,z-d/2),(x+w/2,y,z-d/2),
                  (x+w/2,y,z+d/2),(x-w/2,y,z+d/2),c)

    def drape(self,grade):
        for part in self.parts:
            pts=part.triangles
            pts[:,:,1]+=grade.height(pts[:,:,2])

    def mesh(self):
        return Mesh.combine(*self.parts)


def build(game,name,path):
    root=Path(path).resolve().parent
    profile=root/'gcr.json'
    game.build(name,root/'output',profile=profile if profile.exists() else None)


class Mission:
    # r8+112 ticks, +116 flash, +120 damage received, +124 result, +128 cooldown.
    initial=bytes(64)
    def setup(self,image,call):
        light.upload(image,call)
        surface(image,call,self.title=="IMPACTS")

    def clock(self,image):
        image.emit(""" ldr r0,[r8,#124]
 cmp r0,#0
 beq missionRunning
 mov r10,#0
 mov r0,#0
 str r0,[r8,#32]
 b gameDone
missionRunning:
 ldr r0,[r8,#112]
 add r0,r0,#1
 str r0,[r8,#112]
 ldr r1,[r8,#116]
 cmp r1,#0
 subgt r1,r1,#1
 str r1,[r8,#116]
 ldr r1,[r8,#128]
 cmp r1,#0
 subgt r1,r1,#1
 str r1,[r8,#128]""")

    def hud(self,image,p):
        e=image.emit
        p.begin()
        ink=(10,17,23,213)
        white=(235,235,216)
        x,w=(0,84) if self.title=="IMPACTS" else (8,57)
        p.box(x,8,w,18,ink)

        p.color(white)

        if self.title=="IMPACTS":
            p.variants(tuple(f'HITS {i:02}' for i in range(100)),self.state+40,10,8)
        else:
            p.variants(tuple(f'{i:02}/{self.goal:02}' for i in range(self.goal+1)),self.state+40,10,16)
        self.overlay(image,p)
        e(""" ldr r0,[r8,#124]
 cmp r0,#0
 beq noResult""")
        p.box(52,94,216,52,ink)
        p.box(52,94,216,2,self.accent)
        p.color(white)
        p.variants((' ',self.win,self.loss),self.state+124,102,88)
        p.color(self.accent)
        p.text('STOP  /  RESTART',123)
        e('noResult:')
        p.finish()


def surface(image,call,dirt):
    """Tile a single 128px material. No frame-by-frame upload."""
    texture=tiles[5 if dirt else 4].resize((128,128),Image.Resampling.LANCZOS)
    if dirt:
        # Desaturated worn tarmac. Keep the existing mip chain.
        grain=np.asarray(texture,dtype=float).mean(2)
        texture=np.clip(127+(grain[:,:,None]-grain.mean())*.34+np.array((4,1,0)),0,255).astype('u1')
    Page.from_rgb(texture,texture=404).upload(image,call,mipmaps=True)


def ground(image,call,grade,*,stations=(),tint=None,extent=32):
    """Bake longitudinal and transverse lighting into a single terrain draw."""
    import struct
    xs=(-extent,*stations,extent)
    if any(x>=y for x,y in zip(xs,xs[1:])):
        raise ValueError('Ground stations must increase inside the terrain span')
    n=(len(grade.z)-1)*(len(xs)-1)
    data=bytearray()
    for j in range(len(grade.z)-1):
        for a,b in zip(xs,xs[1:]):
            for k in (j,j+1):
                z=grade.z[k]
                for x in (a,b):
                    color=tint(x,z) if tint else (115,135,156)
                    data.extend(struct.pack('<4h4Bii',round(x*64),round(grade.h[k]*64),
                        round(z*64),0,*color,255,round(x*ONE/8),round(z*ONE/8)))
    v=asset(image,'ground.vtx',data)
    call('glBindTexture',3553,404)
    call('glEnable',3553)
    call('glEnableClientState',0x8078)
    call('glVertexPointer',3,5122,20,v)
    call('glColorPointer',4,5121,20,v+8)
    call('glTexCoordPointer',2,5132,20,v+12)
    call('glDrawElements',4,n*6,5123,asset(image,'ground.idx',light.split_indices(n)))
    call('glDisableClientState',0x8078)
    call('glDisable',3553)


def horizon(m,night):
    """Cloudy sky with a warm or cool horizon and silhouetted mountains."""
    rng=np.random.default_rng(763)
    sky=(95,128,181) if night else (250,226,205)
    hills=(23,31,43) if night else (65,64,57)
    # Mirrored UVs share exactly the same samples at every sector boundary.
    # A continuous 16-sided skyline extends below the lowest visible terrain.
    ring=[(110*math.cos(j*math.pi/8),110*math.sin(j*math.pi/8)) for j in range(16)]
    heights=rng.integers(7,15,16)
    for j,(x,z) in enumerate(ring):
        a,b=ring[j-1]
        u,v=(j%4)/4,((j+1)%4)/4
        if j%4==3:v=1
        if (j//4)%2:u,v=1-u,1-v
        m.quad((a,-16,b),(x,-16,z),(x,110,z),(a,110,b),
               sky,15,((u,1),(v,1),(v,0),(u,0)))
        m.quad((a*.76,-9,b*.76),(x*.76,-9,z*.76),
               (x*.76,heights[j],z*.76),(a*.76,heights[j-1],b*.76),hills)
