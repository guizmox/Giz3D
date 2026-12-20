"""Small fixed-step sentries with authored lines of movement and live sight tests."""
from dataclasses import dataclass
import struct
from .navigation import travel
import numpy as np
from .hog import asset

ONE=65536


@dataclass(frozen=True)
class GuardAI:
    # Each lane uses the spawn as one firing point, a shelter and another exit.
    lanes: tuple
    speed: float=2.65
    cooldown: int=72
    slopes: tuple=()  # dz / dx in the ground plane
    pressure: tuple=()  # percentage chance of a follow-up before disengaging

    folded: bool=False  # Turn at the firing point into a second approach

    graphs: tuple=()

    def prepare(self,start,grid,size,triggers):
        n=len(triggers)
        graphs=[]
        if self.graphs and len(self.graphs)!=n:
            raise ValueError("Provide one graph per guard")
        slopes=self.slopes or (0,)*n
        pressure=self.pressure or (35,)*n
        if not (1<=len(self.lanes)==n<=8 and len(slopes)==len(pressure)==n and
                1<=self.speed<=5 and type(self.cooldown) is int and 30<=self.cooldown<=240):
            raise ValueError('Expected 1..8 guard lanes, speed 1..5 and cooldown 30..240')
        cells=np.frombuffer(grid,'u1').reshape(size,size).copy()
        cells &= 192
        coord=(np.arange(size)+.5-size/2)*.25
        base=len(start)
        table=bytearray()
        memory=bytearray()
        for i,(t,(cover,exit_x)) in enumerate(zip(triggers,self.lanes)):
            x,_,z=t.marker.position
            if (t.event!='shoot' or not t.face_player or not .25<=t.radius<=1
                or not all(abs(v)<size/8-1 for v in (x,z,cover,exit_x))
                or not abs(slopes[i])<=(2 if self.folded else 1) or not 0<=pressure[i]<=100):
                raise ValueError('Expected guard markers inside map, |slope| <= 1 and pressure 0..100')
            dz=round(slopes[i]*256)/256
            lo,hi=min(x,cover,exit_x),max(x,cover,exit_x)
            def depth(u):
                return z+(abs(u-x) if self.folded else u-x)*dz
            ends=(depth(lo),z,depth(hi))
            a,b=min(ends),max(ends)
            if max(abs(a),abs(b))>=size/8-1:
                raise ValueError('Guard path leaves the map')
            # Test the full line segment inside each cell column, including
            # diagonal crossings that miss a column-centre probe.
            z1=depth(np.maximum(coord-.125,lo))
            z2=depth(np.minimum(coord+.125,hi))
            # The turning point may fall inside a column.
            low,high=np.minimum(z1,z2),np.maximum(z1,z2)
            here=abs(coord-x)<=.125
            low[here]=np.minimum(low[here],z)
            high[here]=np.maximum(high[here],z)
            crossed=(coord-.125<=hi)&(coord+.125>lo)
            crossed=crossed&(coord[:,None]-.125<=high)
            crossed&=coord[:,None]+.125>low
            if self.graphs:
                graph,xy=self.graphs[i].bake(((x,z),(cover,depth(cover)),(exit_x,depth(exit_x))),
                    cells,self.speed*(.9+pressure[i]*.002))
                graphs.append(graph)
                lo,a=xy.min(axis=0)
                hi,b=xy.max(axis=0)
            elif np.any(cells[crossed]&128):
                raise ValueError(f'Guard lane {i} intersects a solid')
            # Broad phase for bullets, close misses and player contact.
            zone=(coord[:,None]>=a-1.125)&(coord[:,None]<=b+1.125)
            zone=zone&(coord>=lo-1.125)&(coord<=hi+1.125)&((cells&64)==0)
            if np.any(cells[zone]&63):
                raise ValueError('Overlapping guard lanes')
            cells[zone]|=i+1
            q=round(x*ONE)
            start.extend(struct.pack('<8i',q,q,0,0,0,0,0,round(z*ONE)))
            speed=self.speed*(.9+pressure[i]*.002)/(1+dz**2)**.5
            # Until first visual contact, look down the patrol sector.
            look=z+8 if z<size/8-8 else z-8
            memory.extend(struct.pack('<2i24x',q,round(look*ONE)))
            # The upper half holds Q6 animation frames per metre along X.
            stride=round(64*32*(1+dz**2)**.5/1.65)
            profile=(stride<<16)|round(pressure[i]*2.56)
            table.extend(struct.pack('<8i',q,round(cover*ONE),round(exit_x*ONE),round(t.radius*ONE),
                                     round(z*ONE),round(dz*256),round(speed*ONE/50),profile))
        start.extend(memory)
        start.extend(struct.pack('<4I',0,0,0,0xb7e54cf1))
        for i in range(len(graphs)):
            start.extend(struct.pack('<20xI8x',48+i))
        team=_Team(self,base,table)
        team.graphs=graphs
        team.nav=team.end+16
        return cells.tobytes(),team


class _Team:
    # Public actor: x, destination, speed, wait, gait, flash, aim, z.
    # Companion: last target x/z, suppressed, memory, follow-up, last exit,
    # squared sight distance, stride accumulator (Q22 animation frames).
    def __init__(self,config,base,table):
        self.config,self.base,self.table=config,base,table
        self.extra=32*len(config.lanes)
        self.end=base+self.extra*2

    def bind(self,image):
        table=bytearray(self.table)
        for i,g in enumerate(self.graphs):
            struct.pack_into('<I',table,32*i+24,asset(image,'route.bin',g))
        self.data=asset(image,'lanes.bin',table)

    def block(self,axis):
        # Check only the actor tagged in the current cell. Preserve both axes.
        z='r1' if axis else 'r12'
        return f""" tst r3,#128
 bne guardClear{axis}
 and r2,r3,#63
 cmp r2,#0
 beq guardClear{axis}
 add lr,r2,#47
 ldrb lr,[r8,lr]
 cmp lr,#0
 bne guardClear{axis}
 add lr,r8,#{self.base-32}
 add lr,lr,r2,lsl #5
 ldr r2,[lr]
 sub r2,r0,r2
 add r2,r2,#36864
 cmp r2,#73728
 bhi guardClear{axis}
 ldr r2,[lr,#28]
 sub r2,{z},r2
 add r2,r2,#36864
 cmp r2,#73728
 bhi guardClear{axis}
 mov r3,#128
guardClear{axis}:"""

    def hit(self):
        # Compare Q8 ray distance to the live horizontal body radius.
        return f""" sub r12,r3,#1
 add lr,r8,#{self.base}
 add lr,lr,r12,lsl #5
 ldr r2,[lr]
 sub r2,r0,r2
 mov r2,r2,asr #8
 ldr lr,[lr,#28]
 sub lr,r1,lr
 mov lr,lr,asr #8
 mul r12,r2,r2
 mla r2,lr,lr,r12
 cmp r2,#65536
 bgt gameRay
 add lr,r8,#{self.base+self.extra-32}
 add lr,lr,r3,lsl #5
 mov r12,#1
 str r12,[lr,#8]
 ldr lr, ={self.data+12-32}
 ldr lr,[lr,r3,lsl #5]
 mov lr,lr,asr #8
 mul r12,lr,lr
 cmp r2,r12
 bgt gameRay"""

    def tick(self,image,grid,held,extension):
        from .game_arm import _lookup
        e=image.emit
        b,h,a=self.base,self.end,self.extra
        fold=" cmp r2,#0\n rsblt r2,r2,#0" if self.config.folded else ""
        # Integrate at 50 Hz, one decision slot every 80 ms.
        e(f""" ldr r0,[r8,#{h+8}]
 cmp r0,#0
 subgt r0,r0,#1
 strgt r0,[r8,#{h+8}]
 ldr r0,[r8,#{h}]
 add r0,r0,#1
 and r0,r0,#7
 str r0,[r8,#{h}]
 tst r0,#1
 bne guardDone
 add r9,r8,#{b}
 mov r12,#48
 ldr lr, ={self.data}
guardStep:
 ldrb r0,[r8,r12]
 cmp r0,#0
 bne guardNext
 ldr r0,[r9,#20]
 cmp r0,#0
 subgt r0,r0,#2
 strgt r0,[r9,#20]
""")
        nav=self.nav-b
        if self.graphs:
            e(travel(nav))
        else:
            e(f""" ldr r0,[r9]
 ldr r1,[r9,#4]
 subs r2,r1,r0
 beq guardRest
 ldr r3,[r9,#8]
 add r3,r3,#512
 ldr r1,[lr,#24]
 cmp r3,r1
 movgt r3,r1
 cmp r2,#0
 rsblt r2,r2,#0
 cmp r2,#1536
 movle r3,r2
 ble guardAdvance
 cmp r2,r3,lsl #2
 movlt r3,r2,lsr #2
guardAdvance:
 str r3,[r9,#8]
 ldr r1,[r9,#4]
 cmp r1,r0
 addgt r0,r0,r3
 sublt r0,r0,r3
 ldr r2,[lr]
 sub r2,r0,r2
{fold}
 mov r2,r2,asr #4
 ldr r3,[lr,#20]
 mul r1,r2,r3
 ldr r3,[lr,#16]
 add r1,r3,r1,asr #4
 ldr r2,[r8]
 sub r2,r0,r2
 add r2,r2,#37888
 cmp r2,#75776
 bhi guardStride
 ldr r2,[r8,#4]
 sub r2,r1,r2
 add r2,r2,#37888
 cmp r2,#75776
 bhi guardStride
 ldr r2,[r9]
 str r2,[r9,#4]
 b guardNext
guardStride:
 str r0,[r9]
 str r1,[r9,#28]
 ldr r2,[r9,#8]
 ldr r3,[lr,#28]
 mov r3,r3,lsr #16
 mul r1,r2,r3
 ldr r2,[r9,#{a+28}]
 add r2,r2,r1
 str r2,[r9,#{a+28}]
 mov r2,r2,lsr #22
 and r2,r2,#31
 str r2,[r9,#16]
 b guardNext
""")
        e(f"""guardRest:
 ldr r0,[r9,#12]
 cmp r0,#0
 subgt r0,r0,#2
 strgt r0,[r9,#12]
guardNext:
 add lr,lr,#32
 add r9,r9,#32
 add r12,r12,#1
 cmp r12,#{48+len(self.config.lanes)}
 blt guardStep
 ldr r0,[r8,#{h}]
 cmp r0,#0
 bne guardDone
 ldr r3,[r8,#{h+4}]
 add r2,r3,#1
 cmp r2,#{len(self.config.lanes)}
 moveq r2,#0
 str r2,[r8,#{h+4}]
 add r2,r3,#48
 ldrb r2,[r8,r2]
 cmp r2,#0
 bne guardDone
 add r9,r8,#{b}
 add r9,r9,r3,lsl #5
 ldr r2,[r8,#{h+12}]
 eor r2,r2,r2,lsl #13
 eor r2,r2,r2,lsr #17
 eor r2,r2,r2,lsl #5
 str r2,[r8,#{h+12}]
""")
        if self.graphs:
            e(f' ldr r2,[r9,#{nav+4}]\n cmp r2,#0\n bne guardDone')
        e(f""" ldr r2,[r9,#{a+8}]
 cmp r2,#0
 movne r2,#0
 strne r2,[r9,#{a+8}]
 bne guardEvade
 ldr r0,[r9]
 ldr r1,[r9,#4]
 cmp r0,r1
 bne guardDone
 ldr r1,[r9,#12]
 cmp r1,#0
 bgt guardDone
 ldr r1,[r9,#28]
 ldr r12,[r8]
 ldr lr,[r8,#4]
 sub r12,r12,r0
 sub lr,lr,r1
 mov r2,r12,asr #8
 mov r3,lr,asr #8
 mul r12,r2,r2
 mla lr,r3,r3,r12
 cmp lr,#26214400
 bgt guardLost
 str lr,[r9,#{a+24}]
 cmp lr,#6553600
 mov r12,r2,lsl #1
 mov lr,r3,lsl #1
 mov r2,#128
 movle r12,r12,lsl #1
 movle lr,lr,lsl #1
 movle r2,#64
 str r2,[r9,#16]
guardTrace:
 add r0,r0,r12
 add r1,r1,lr
{_lookup(grid,'r0','r1')}
 tst r3,#64
 bne guardLost
 and r2,r3,#63
 cmp r2,#0
 beq guardCount
 add r3,r8,#{b-32}
 add r3,r3,r2,lsl #5
 cmp r3,r9
 beq guardCount
 add r2,r2,#47
 ldrb r2,[r8,r2]
 cmp r2,#0
 bne guardCount
 ldr r2,[r3]
 sub r2,r0,r2
 add r2,r2,#28672
 cmp r2,#57344
 bhi guardCount
 ldr r2,[r3,#28]
 sub r2,r1,r2
 add r2,r2,#28672
 cmp r2,#57344
 bhi guardCount
 b guardLost
guardCount:
 ldr r2,[r9,#16]
 subs r2,r2,#1
 str r2,[r9,#16]
 bne guardTrace
 mov r0,#3
 str r0,[r9,#{a+12}]
 ldr r0,[r9,#24]
 mov r1,#1
 str r1,[r9,#24]
 cmp r0,#0
 beq guardTrack
 ldr r0,[r8,#{h+8}]
 cmp r0,#0
 bne guardTrack
 mov r0,#{self.config.cooldown}
 str r0,[r8,#{h+8}]
 mov r0,#12
 str r0,[r9,#20]
 ldr r0,[r9,#{a+24}]
 mov r1,#210
 cmp r0,#4194304
 movgt r1,#158
 cmp r0,#12582912
 movgt r1,#102
 ldr r0,[r8]
 ldr r2,[r9,#{a}]
 str r0,[r9,#{a}]
 sub r0,r0,r2
 mov r0,r0,asr #8
 ldr r2,[r8,#4]
 ldr r3,[r9,#{a+4}]
 str r2,[r9,#{a+4}]
 sub r2,r2,r3
 mov r2,r2,asr #8
 mul r3,r0,r0
 mla r0,r2,r2,r3
 cmp r0,#65536
 movgt r1,r1,lsr #1""")
        if getattr(image.motion,'stance_keys',None):
            e(f""" ldr r0,[r8,#{image.motion.stance+12}]
 cmp r0,#28672
 subgt r1,r1,r1,lsr #2""")
        e(f""" ldr r0,[r8,#{h+12}]
 cmp r1,r0,lsr #24
 ble guardMiss""")
        if hasattr(extension,'on_guard_fire'):
            extension.on_guard_fire(image)
        e(' b guardFired\nguardMiss:')
        if hasattr(extension,'on_guard_miss'):
            extension.on_guard_miss(image)
        # On disengagement try shelter first, then the opposite exit if
        # flanked. A coarse wall probe ranks positions only. Firing always
        # requires the fine line walk above, including the live team check.
        # Speed and gait double as scratch here before issuing a fresh move.
        e(f"""guardFired:
 ldr r0,[r9,#{a+16}]
 cmp r0,#0
 bne guardEvade
 sub r2,r9,r8
 sub r2,r2,#{b}
 ldr r3, ={self.data+28}
 ldr r2,[r3,r2]
 mov r2,r2,lsl #16
 mov r2,r2,lsr #16
 ldr r1,[r8,#{h+12}]
 and r1,r1,#255
 cmp r1,r2
 bge guardEvade
 mov r0,#1
 str r0,[r9,#{a+16}]
 b guardDone
guardTrack:
 ldr r0,[r8]
 str r0,[r9,#{a}]
 ldr r0,[r8,#4]
 str r0,[r9,#{a+4}]
 b guardDone
guardEvade:
 mov r0,#3
 str r0,[r9,#{a+12}]
 mov r0,#1
 b guardChoose
guardLost:
 ldr r1,[r9,#{a+12}]
 cmp r1,#0
 subgt r1,r1,#1
 strgt r1,[r9,#{a+12}]
 bgt guardFlank
 ldr r1,[r8,#{h+12}]
 and r1,r1,#62
 add r1,r1,#100
 str r1,[r9,#12]
 mov r0,#0
 str r0,[r9,#24]
 tst r1,#4
 beq guardDone
guardFlank:
 mov r0,#0
guardChoose:
 mov r1,#0
 str r1,[r9,#24]
 str r1,[r9,#16]
 str r1,[r9,#8]
 str r1,[r9,#{a+16}]
 sub r2,r9,r8
 sub r2,r2,#{b}
 ldr r3, ={self.data}
 add r3,r3,r2
 ldr r1,[r3,#4]
 ldr r2,[r9]
 cmp r2,r1
 beq guardPeek
 cmp r0,#0
 beq guardPeek
 mov r2,#4
guardCandidate:
 str r2,[r9,#8]
 ldr r0,[r3,r2]
 ldr r1,[r3]
 sub r2,r0,r1
{fold}
 mov r2,r2,asr #4
 ldr r1,[r3,#20]
 mul r12,r2,r1
 ldr r1,[r3,#16]
 add r1,r1,r12,asr #4
 ldr r12,[r8]
 ldr lr,[r8,#4]
 sub r12,r12,r0
 sub lr,lr,r1
 mov r2,#15
 str r2,[r9,#16]
guardCoverRay:
 add r0,r0,r12,asr #4
 add r1,r1,lr,asr #4
{_lookup(grid,'r0','r1')}
 tst r3,#64
 bne guardProtected
 ldr r2,[r9,#16]
 subs r2,r2,#1
 str r2,[r9,#16]
 bne guardCoverRay
 sub r2,r9,r8
 ldr r3, ={self.data-b}
 add r3,r3,r2
 ldr r2,[r9,#8]
 cmp r2,#4
 ldrne r1,[r3,#4]
 bne guardShelter
 ldr r2,[r9,#{a+20}]
 rsb r2,r2,#8
 b guardCandidate
guardProtected:
 sub r2,r9,r8
 ldr r3, ={self.data-b}
 add r3,r3,r2
 ldr r2,[r9,#8]
 cmp r2,#4
 strne r2,[r9,#{a+20}]
 ldr r1,[r3,r2]
guardShelter:
 mov r0,#0
 str r0,[r9,#8]
 str r0,[r9,#16]
 mov r0,#66
 b guardMove
guardPeek:
 ldr r1,[r9,#{a+20}]
 rsb r1,r1,#8
 str r1,[r9,#{a+20}]
 ldr r1,[r3,r1]
 ldr r0,[r9,#{a+12}]
 cmp r0,#0
 moveq r0,#112
 movne r0,#10
guardMove:
 ldr r2,[r8,#{h+12}]
 mov r2,r2,lsr #12
 and r2,r2,#62
 add r0,r0,r2
 str r0,[r9,#12]""")
        if self.graphs:
            e(f""" ldr r2,[r9]
 cmp r1,r2
 beq guardDone
 mov r0,#4
 ldr r2,[r3]
 cmp r1,r2
 moveq r0,#1
 ldr r2,[r3,#4]
 cmp r1,r2
 moveq r0,#2
 str r0,[r9,#{nav+4}]""")
        e(""" str r1,[r9,#4]""")
        e(f"""
guardDone:
 ldr r9, ={held}""")
        image.pool()
