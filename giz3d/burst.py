"""Small ballistic one-shot effects. Bake triangle positions once on the host."""
from giz3d.hog import asset
import math
import struct
import numpy as np


class Burst:
    """Frame-major GL_SHORT and RGBA8 records. One indexed draw per active burst."""
    def __init__(self,image,*,seed,count,frames,colors,speed,up,width,length,gravity=9.81):
        if not (1<=count<=64 and 1<=frames<=32 and colors and width>0 and length>0):
            raise ValueError('Invalid particle dimensions')
        rng=np.random.default_rng(seed)
        particles=[]
        for i in range(count):
            angle=rng.uniform(0,math.tau)
            v=rng.uniform(.25,1)*speed
            particles.append((math.sin(angle)*v,rng.uniform(*up),math.cos(angle)*v,
                              colors[i%len(colors)],rng.uniform(.5,1.0)))
        records=bytearray()
        for frame in range(frames):
            t=(frame+.45)*.05
            for vx,vy,vz,rgb,size in particles:
                x,y,z=vx*t,vy*t-.5*gravity*t*t,vz*t
                dx,dy=vx*length,(vy-gravity*t)*length
                w=width*size
                for a,b,c in ((-w,-w,w),(w,-w,-w),(dx,w+dy,vz*length)):
                    records.extend(struct.pack('<4h4B',round((x+a)*64),round((y+b)*64),
                                               round((z+c)*64),0,*rgb,255))
        self.base=asset(image,'burst.vtx',records)
        self.count=count*3
        self.frames=frames
        self.indices=asset(image,'burst.idx',np.arange(self.count,dtype='<u2').tobytes())

    @staticmethod
    def reject_near(image,x,z,minimum,skip):
        """Skip a first-person burst inside a horizontal safety radius.

        X and Z are state offsets containing packed model positions in GL
        fixed units (64 units per metre). The camera follows the player.
        """
        if not 0<minimum<32:
            raise ValueError('Expected positive near radius below 32 m')
        image.emit(f""" ldr r0,[r8,#{x}]
 ldr r1,[r8,#{z}]
 ldr r2,[r8]
 ldr r3,[r8,#4]
 sub r0,r0,r2,lsl #6
 sub r1,r1,r3,lsl #6
 mov r0,r0,asr #16
 mov r1,r1,asr #16
 mul r2,r0,r0
 mla r3,r1,r1,r2
 ldr r2, ={round((minimum*64)**2)}
 cmp r3,r2
 blt {skip}""")

    def draw(self,image,call):
        """r0 holds elapsed 10 ms ticks. Call with texturing disabled."""
        skip='burstEnd'+str(len(image.lines))
        image.emit(f''' cmp r0,#{self.frames*5}
 bge {skip}
 ldr r1, =13108
 mul r2,r0,r1
 mov r2,r2,lsr #16
 ldr r1, ={self.count*12}
 ldr r3, ={self.base}
 mla r9,r2,r1,r3''')
        call('glVertexPointer',3,5122,12,'r9')
        image.emit(' add r3,r9,#8')
        call('glColorPointer',4,5121,12,'r3')
        call('glDrawElements',4,self.count,5123,self.indices)
        image.emit(skip+':')
