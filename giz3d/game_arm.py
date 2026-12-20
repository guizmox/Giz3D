"""Compile one flat, bounded scene. All movement and event tests execute on ARM."""
from giz3d.hog import asset
import math
import re
import struct
import numpy as np
from .game import (Mesh, Object3D, Vehicle, Character, ChaseCamera,
                   FirstPersonCamera, BoxCollider, Trigger, _triple, _rgb)
from .scene import build, ColorMesh, ONE
from .game_visibility import draw_static
from .contacts import _Contacts, PathContacts
from .drivers import ArenaDrivers
from .motion import WalkMotion, DriveMotion
from .magazine import Magazine
from .grade import Grade
from copy import copy

SCALE = 64
CELL = .25
WALL, BLOCK = 64, 128
# Q16 meters, Q16 heading steps (256 per turn), Q16 meters per 10 ms.
FIELDS = dict(x=0,z=4,heading=8,speed=12,dx=16,dz=20,time=24,
              remainder=28,fire=32,reset=36,count=40,flags=48)


def _between(name, value, low, high):
    if not low <= value <= high:
        raise ValueError(f"{name} must be in [{low}, {high}]")


def _mesh(obj):
    m = obj.mesh.moved(obj.position, obj.yaw)
    return m


def _pack(mesh):
    xyz = np.rint(mesh.triangles*SCALE)
    valid = np.any(np.cross(xyz[:,1]-xyz[:,0], xyz[:,2]-xyz[:,0]) != 0, axis=1)
    if not valid.all():
        raise ValueError("Degenerate triangle at 1/64 m resolution. Increase mesh scale.")
    return ColorMesh.from_faces(xyz,mesh.colors,mesh.uv)


def _map(boxes, triggers, actor, camera, size=512, *, coarse=False):
    if type(size)!=int or size not in (256,512):
        raise ValueError("Use a 256 or 512 cell grid")
    cell = CELL * (2 if coarse else 1)
    extent = size*cell/2
    # The border stops both movement and rays in the XZ plane.
    pos = (np.arange(size)+.5)*cell-extent
    x,z = pos[None,:],pos[:,None]
    radius = actor.radius
    edge = extent-max(radius, .5)  # Guard the fastest 10 ms step before indexing.
    grid = np.zeros((size,size),dtype='u1')
    grid[(abs(x)>=edge)|(abs(z)>=edge)] = BLOCK
    grid[[0,-1],:] |= WALL
    grid[:,[0,-1]] |= WALL
    for box in boxes:
        a,b,c,d = box.x_min,box.z_min,box.x_max,box.z_max
        if not (math.isfinite(a+b+c+d) and a<c and b<d):
            raise ValueError("Collider bounds must be finite and ordered")
        for extra, flag in ((0,WALL),(radius,BLOCK)):
            # Every cell overlapping a solid rectangle is marked.
            pad = extra+cell/2
            grid[(x>a-pad)&(x<c+pad)&(z>b-pad)&(z<d+pad)] |= flag
    for i,t in enumerate(triggers,1):
        if t.event not in ("enter","shoot"):
            raise ValueError("Trigger event must be enter or shoot")
        if t.event=="shoot" and not isinstance(camera, FirstPersonCamera):
            raise ValueError("Shooting requires a first-person camera")
        if not isinstance(t.marker,Object3D) or isinstance(t.marker,Vehicle) or t.marker.solid:
            raise ValueError("Use a non-solid Object3D as the marker")
        _between("trigger radius", t.radius, .25, 16)
        u,_,v = _triple(t.marker.position,"marker")
        if t.face_player and max(abs(u),abs(v))>=extent:
            raise ValueError("Facing marker must be centred inside the grid")
        zone = (x-u)**2+(z-v)**2 <= t.radius**2
        zone &= (grid & (WALL if t.event=="shoot" else BLOCK))==0
        if not zone.any() or (grid[zone] & 63).any():
            raise ValueError(f"Trigger {i} is blocked, outside the map or overlaps another trigger")
        grid[zone] |= i
    u,_,v = _triple(actor.position,"spawn")
    col,row = (round(float(n)*ONE)//(32768 if coarse else 16384)+size//2 for n in (u,v))
    if not (0<=row<size and 0<=col<size) or grid[row,col] & BLOCK:
        raise ValueError("Spawn is outside the map or inside an obstacle")
    return grid.tobytes()


def _share_rows(data):
    """Deduplicate identical 256-byte rows when the extra index pays for itself."""
    if len(data)!=65536:
        return data,False
    ids={}
    index=bytes(ids.setdefault(data[i:i+256],len(ids)) for i in range(0,len(data),256))
    if len(ids)>=255:
        return data,False
    return index+b''.join(ids),True


def _lookup(grid, x, z):
    grid,size,*mode=grid
    shift=15 if mode and mode[0] else 14
    if len(mode)>1 and mode[1]:
        return f""" mov r3,{z},asr #{shift}
 add r3,r3,#128
 ldr r2, ={grid}
 ldrb r3,[r2,r3]
 add r3,r2,r3,lsl #8
 mov r2,{x},asr #{shift}
 add r2,r2,#384
 ldrb r3,[r3,r2]"""
    # r3 receives flags. Callers start inside the guarded map.
    return f""" mov r2,{x},asr #{shift}
 add r2,r2,#{size//2}
 mov r3,{z},asr #{shift}
 add r3,r3,#{size//2}
 add r2,r2,r3,lsl #{size.bit_length()-1}
 ldr r3, ={grid}
 ldrb r3,[r3,r2]"""


def _simulation(image, state, held, grid, actor, triggers, initial, extension, size):
    # Every tick integrates 10 ms, with a 100 ms catch-up cap.
    motion=image.motion
    vehicle = isinstance(actor, Vehicle)
    turn = round(actor.turn_rate * 256*ONE / 36000)
    speed = round((actor.max_speed/3.6 if vehicle else actor.speed)*ONE/100)
    table = image.add(b''.join(struct.pack('<ii',round(math.sin(i*math.tau/256)*16384),
                          -round(math.cos(i*math.tau/256)*16384)) for i in range(256)))
    kinds = image.add(bytes([0]+[1 if t.event=='enter' else 2 for t in triggers]))
    e = image.emit
    e(f""" ldr r8, ={state}
 ldr r0,[r8,#36]
 cmp r0,#0
 beq gameClock
 ldr r0, ={initial}
 mov r1,#0
gameRestart:
 ldr r2,[r0,r1]
 str r2,[r8,r1]
 add r1,r1,#4
 cmp r1,#{size}
 blt gameRestart
gameClock:
 ldr r0,[r8,#24]
 str r11,[r8,#24]
 cmp r0,#0
 beq gameRender
 sub r0,r11,r0
 cmp r0,#500
 movhi r0,#0
 cmp r0,#100
 movhi r0,#100
 ldr r1,[r8,#28]
 add r10,r0,r1
 ldr r9, ={held}
gameTick:
 cmp r10,#10
 blt gameDone
 sub r10,r10,#10""")
    if extension:
        extension.tick(image, grid, triggers)
    if image.magazine:
        image.magazine.tick(image)
    if image.guards:
        image.guards.tick(image,grid,held,extension)
    if image.contacts:
        image.contacts.table=table
        image.contacts.tick(image,extension,motion.grade_table)
    e(f""" ldrb r0,[r9,#39]
 ldrb r1,[r9,#37]
 sub r0,r0,r1
 ldr r1, ={turn}
 mul r2,r0,r1
 ldrb r0,[r9,#{13 if vehicle else 38}]
 ldrb r1,[r9,#40]
 sub r0,r0,r1""")
    if vehicle and motion:
        roll=getattr(image.contacts,'roll',None)
        if roll:
            e(f' ldr r3,[r8,#{roll.player}]\n cmp r3,#0\n movne r0,#0\n movne r2,#0')
        motion.engine(image,actor,speed)
    elif vehicle:
        accel = max(1, round(actor.acceleration * ONE / 10000))
        e(f""" ldr r1,[r8,#12]
 cmp r0,#0
 beq gameCoast
 ldr r3, ={accel}
 addgt r1,r1,r3
 sublt r1,r1,r3
 b gameLimit
gameCoast:
 ldr r3, ={max(1,accel//2)}
 cmp r1,#0
 beq gameLimit
 blt gameReverse
 subs r1,r1,r3
 movlt r1,#0
 b gameLimit
gameReverse:
 adds r1,r1,r3
 movpl r1,#0
gameLimit:
 ldr r3, ={speed}
 cmp r1,r3
 movgt r1,r3
 ldr r3, ={-speed//3}
 cmp r1,r3
 movlt r1,r3
 cmp r1,#0
 rsblt r2,r2,#0
 moveq r2,#0""")
    else:
        e(f""" ldr r3, ={speed}
 mul r1,r0,r3""")
    if motion:
        motion.controls(image)
    e(f""" str r1,[r8,#12]
 ldr r0,[r8,#8]
 add r0,r0,r2
 mov r0,r0,lsl #8
 mov r0,r0,lsr #8
 str r0,[r8,#8]
 add r0,r0,#32768
 mov r0,r0,lsr #16
 and r0,r0,#255
 ldr r2, ={table}
 add r12,r2,r0,lsl #3""")
    if motion and vehicle:
        motion.tyres(image)
    else:
        e(""" ldr r0,[r12]
 ldr r2,[r12,#4]
 mul r3,r0,r1
 mov r0,r3,asr #14
 mul r3,r2,r1
 mov r1,r3,asr #14""")
    if not vehicle and motion:
        motion.strafe(image)
    if vehicle and not motion:
        e(""" ldr r2,[r8,#12]
 cmp r2,#0
 streq r2,[r8,#16]
 streq r2,[r8,#20]""")
        # Lateral slip is a low-pass filter on the displacement vector.
        friction = round(256*(1-actor.grip))
        for reg,off in ((0,16),(1,20)):
            e(f""" ldr r2,[r8,#{off}]
 sub r2,r2,r{reg}
 mov r3,#{friction}
 mul r12,r2,r3
 add r{reg},r{reg},r12,asr #8
 str r{reg},[r8,#{off}]""")
    if image.contacts:
        image.contacts.impulse(image)
    if vehicle and hasattr(extension,'impulse'):
        extension.impulse(image)
    e(f""" ldr r12,[r8]
 add r0,r0,r12
 ldr r12,[r8,#4]
{_lookup(grid,'r0','r12')}
{image.guards.block(0) if image.guards else ''}
 tst r3,#128
 streq r0,[r8]
""")
    if motion and vehicle:
        motion.wall(image,0,getattr(extension,'wall_contact',None))
    else:
        e(' movne r2,#0\n strne r2,[r8,#16]')
    e(f""" ldr r0,[r8]
 add r1,r1,r12
{_lookup(grid,'r0','r1')}
{image.guards.block(1) if image.guards else ''}
 tst r3,#128
 streq r1,[r8,#4]
""")
    if motion and vehicle:
        motion.wall(image,1,getattr(extension,'wall_contact',None))
    else:
        e(' movne r2,#0\n strne r2,[r8,#20]')
    if getattr(image.contacts,'octagon',False):
        image.contacts.clip_corner(image,player=True)
        e(' ldr r0,[r8]')
    e(' ldr r1,[r8,#4]')
    if motion:
        if vehicle:
            motion.suspension(image,motion.grade_table)
        else:
            motion.moved(image)
    if vehicle:
        e(""" ldr r2,[r8,#16]
 ldr r3,[r8,#20]
 orrs r2,r2,r3
 streq r2,[r8,#12]""")
    if any(t.event=='enter' for t in triggers):
        if motion:
            # Motion hooks use the coordinate registers as scratch.
            e(' ldr r0,[r8]\n ldr r1,[r8,#4]')
        e(f"""{_lookup(grid,'r0','r1')}
 and r3,r3,#63
 ldr r2, ={kinds}
 ldrb r2,[r2,r3]
 cmp r2,#1
 bne gameTick
 add r3,r3,#47
 ldrb r2,[r8,r3]
 cmp r2,#0
 bne gameTick
 mov r2,#1
 strb r2,[r8,r3]
 ldr r2,[r8,#40]
 add r2,r2,#1
 str r2,[r8,#40]""")
    e(""" b gameTick
gameDone:
 str r10,[r8,#28]""")
    if any(t.event=='shoot' for t in triggers):
        recoil=f' mov r0,#983040\n str r0,[r8,#{motion.b+24}]' if motion else ''
        # Trace from eye to first active target or wall in 1/8 m increments.
        e(f""" ldr r0,[r8,#32]
 cmp r0,#0
 beq gameRender
 mov r0,#0
 str r0,[r8,#32]""")
        if image.magazine:
            image.magazine.shot(image)
        if hasattr(extension,'on_shot'):
            extension.on_shot(image)
        kind_check=(' cmp r3,#0\n beq gameRay' if all(t.event=='shoot' for t in triggers)
                    else f' ldr r2, ={kinds}\n ldrb r2,[r2,r3]\n cmp r2,#2\n bne gameRay')
        e(f"""{recoil}
 ldr r1,[r8,#8]
 add r1,r1,#32768
 mov r1,r1,lsr #16
 and r1,r1,#255
 ldr r2, ={table}
 add r2,r2,r1,lsl #3
 ldr r9,[r2]
 ldr r10,[r2,#4]
 ldr r0,[r8]
 ldr r1,[r8,#4]
gameRay:
 add r0,r0,r9,asr #1
 add r1,r1,r10,asr #1
{extension.ray_step(image) if hasattr(extension,"ray_step") else ""}
{_lookup(grid,'r0','r1')}
 tst r3,#64
 bne {"shotWall" if hasattr(extension,"on_wall_shot") else "gameRender"}
 and r3,r3,#63
{kind_check}
{image.guards.hit() if image.guards else ""}
 add r3,r3,#47
 ldrb r2,[r8,r3]
 cmp r2,#0
 bne gameRay
 mov r2,#1
 strb r2,[r8,r3]
 ldr r2,[r8,#40]
 add r2,r2,#1
 str r2,[r8,#40]""")
        if hasattr(extension,'on_wall_shot'):
            e(' b gameRender\nshotWall:')
            extension.on_wall_shot(image)
    e('gameRender:')
    image.pool()


def _hud(image,call,events,aim):
    if not events and not aim:
        return
    call('glDisable',0xb71)
    call('glLoadIdentity')
    call('glTranslatex',0,0,-640*ONE)
    def rect(x,y,w,h):
        a,b,c,d=[(3*(i-160),3*(120-j),0) for i,j in
                 ((x,y),(x+w,y),(x+w,y+h),(x,y+h))]
        return [(a,b,c),(a,c,d)]
    def patch(faces,color):
        ColorMesh.from_faces(faces,[color]*len(faces)).draw(image,call)
    ink=(19,33,45)
    if aim:
        patch(rect(152,118,16,4)+rect(158,112,4,16),ink)
        patch(rect(153,119,14,2)+rect(159,113,2,14),(255,253,224))
    if events:
        width=min(13,270//len(events))
        patch(rect(8,8,6+width*len(events),13),ink)
        # One variable-length indexed draw for the filled progress bar.
        faces=sum([rect(11+i*width,11,width-1,7) for i in range(len(events))],[])
        mesh=ColorMesh.from_faces(faces,[(86,234,170)]*len(faces))
        addr=asset(image,'hud.vtx',mesh.vertices)
        call('glVertexPointer',3,5122,12,addr)
        call('glColorPointer',4,5121,12,addr+8)
        image.emit(' ldr r1,[r8,#40]\n add r1,r1,r1,lsl #1\n mov r1,r1,lsl #1')
        call('glDrawElements',4,'r1',5123,asset(image,'hud.idx',mesh.indices))
    call('glEnable',0xb71)


def compile_game(game,name,*,profile=None):
    if not re.fullmatch('[a-zA-Z0-9_-]+',name):
        raise ValueError("Use a simple ASCII game name")
    if type(game.target_fps) is not int or not 10<=game.target_fps<=60:
        raise ValueError("target_fps must be an integer from 10 to 60")
    objects=game.scene.objects
    cameras=[o for o in objects if isinstance(o,(FirstPersonCamera,ChaseCamera))]
    actors=[o for o in objects if isinstance(o,(Vehicle,Character))]
    triggers=[o for o in objects if isinstance(o,Trigger)]
    if len(cameras)!=1 or len(actors)!=1 or cameras[0].target is not actors[0]:
        raise ValueError("Add one actor and its camera to the scene")
    camera,actor=cameras[0],actors[0]
    chase=isinstance(camera,ChaseCamera)
    if chase!=isinstance(actor,Vehicle):
        raise ValueError("Use ChaseCamera for a Vehicle or FirstPersonCamera for a Character")
    if len(triggers)>63:
        raise ValueError("At most 63 triggers")
    _between("height",camera.height,.2,32)
    _between("radius",actor.radius,.25,8)
    _between("turn_rate",actor.turn_rate,1,360)
    if chase:
        _between("distance",camera.distance,.5,40)
        _between("pitch",camera.pitch,-60,60)
        _between("grip",actor.grip,.1,1)
        _between("max_speed",actor.max_speed,1,180)
        _between("acceleration",actor.acceleration,.2,80)
    else:
        _between("speed",actor.speed,.1,16)
    u,y,v=_triple(actor.position,"position")
    _between("height of spawn",y,-128,128)
    boxes=[o for o in objects if isinstance(o,BoxCollider)]
    statics=[]
    for obj in objects:
        if isinstance(obj,Object3D) and obj is not actor:
            m=_mesh(obj)
            statics.append(m)
            if obj.solid:
                p=m.triangles.reshape(-1,3)[:,[0,2]]
                boxes.append(BoxCollider(*p.min(0),*p.max(0)))
    if not statics:
        raise ValueError("Add at least one visible static object or track")
    if len({id(t.marker) for t in triggers})!=len(triggers) or any(t.marker in objects for t in triggers):
        raise ValueError("Each trigger owns a separate marker. Add only the trigger.")
    world=_pack(Mesh.combine(*statics))
    avatar=_pack(actor.mesh) if chase else None
    # Wide arenas retain a 64 KiB map. Only vehicles use half-metre cells.
    wide=isinstance(game.contacts,ArenaDrivers) and game.grid_size==256 and game.contacts.limit>=30
    grid=_map(boxes,triggers,actor,camera,game.grid_size,coarse=wide)
    weapon=_pack(camera.view_model) if not chase and camera.view_model is not None else None
    markers=[_pack(t.marker.mesh if t.face_player else _mesh(t.marker)) for t in triggers]
    extension=game.extension
    motion=copy(game.motion)
    grade=game.grade
    if motion is not None:
        if not isinstance(motion,DriveMotion if chase else WalkMotion):
            raise ValueError("Motion and actor must match")
        if chase and grade is None:
            grade=Grade([(-64,0),(64,0)])
    for part in (world,avatar,weapon,*markers):
        if part and (part.stride==20)!=(game.atlas is not None):
            raise ValueError("UV meshes and a shared atlas must be supplied together")
    start=bytearray(112)
    if extension:
        start.extend(extension.initial)
        if len(start)>252 or len(start)%4:
            raise ValueError('Extension state must be word aligned and at most 140 bytes')
    if motion:
        if isinstance(motion,WalkMotion) and motion.aim_offset is not None:
            off=motion.aim_offset
            if type(off)!=int or off%4 or not 112<=off<len(start):
                raise ValueError('Aim blend requires an aligned extension word')
        motion.b=len(start)
        start.extend(bytes(motion.size))
    if game.contacts is not None:
        if not isinstance(motion,DriveMotion) or not isinstance(game.contacts,(PathContacts,ArenaDrivers)):
            raise ValueError("Vehicle contacts require DriveMotion")
        contact_base=len(start)
        if isinstance(game.contacts,ArenaDrivers):
            game.contacts.prepare(start,512 if wide else game.grid_size,grade)
        else:
            start.extend(bytes(_Contacts.size))
    guards=None
    if game.guards is not None:
        grid,guards=game.guards.prepare(start,grid,game.grid_size,triggers)
    packed=False
    if wide: grid,packed=_share_rows(grid)
    magazine=None
    if game.magazine is not None:
        if not isinstance(game.magazine,Magazine) or not any(t.event=='shoot' for t in triggers):
            raise ValueError('Magazine requires a first-person shoot trigger')
        magazine=game.magazine.bind(start)
    struct.pack_into('<iii',start,0,round(u*ONE),round(v*ONE),round(actor.yaw%360*256*ONE/360)%16777216)
    meta=dict(fields=FIELDS, target_fps=game.target_fps, events=len(triggers),
              static_triangles=len(world.indices)//6, grid_bytes=len(grid))

    def setup(image,call):
        image.magazine=magazine
        if magazine:
            meta['magazine']=dict(rounds=magazine.base,delay=magazine.base+4)
        image.guards=guards
        if guards:
            guards.bind(image)
            meta['guards']=dict(offset=guards.base,stride=32,count=len(triggers))
            if guards.graphs:
                meta['guards']['navigation']=guards.nav
        image.motion=motion
        image.contacts=None
        if game.contacts is not None:
            image.contacts=game.contacts.bind(image,contact_base)
            if isinstance(game.contacts,ArenaDrivers):
                meta['drivers']=dict(offset=image.contacts.first,stride=image.contacts.stride,count=image.contacts.count)
                if image.contacts.corners:meta['drivers']['corners']=image.contacts.corners
            if getattr(image.contacts,'roll',None):
                meta['drivers']['roll']=image.contacts.roll.slots
            meta['contacts']={k:getattr(image.contacts,k) for k in
                              ('clock','timer','index','strength','point','kick')}
        if motion:
            meta['motion']=dict(type=type(motion).__name__,offset=motion.b)
            motion.begin(image)
            if isinstance(motion,WalkMotion) and motion.stance_keys:
                meta['motion']['stance']=motion.stance
                meta['motion']['stance_keys']=motion.stance_keys
                meta['motion']['strafe_keys']=motion.strafe_keys
        if extension:
            extension.setup(image,call)
        if game.atlas:
            game.atlas.upload(image,call)
        if game.sound:
            image.sound=game.sound
            game.sound.start(image)
        state=image.add(start)
        image.game_clock=state+24
        meta['address']=state
        if grade:
            meta['grade']=grade.bake(image)
            if extension: extension.grade_table=meta['grade']
            if motion: motion.grade_table=meta['grade']
        if extension: extension.state=state
        return dict(state=state,initial=image.add(start),grid=(asset(image,'collision.map',grid),game.grid_size)+((True,packed) if wide else ()))

    def keys(held,ctx):
        ctx['held']=held
        # The system message pump clears the corresponding entry on key-up.
        return f""" cmp r0,#255
 bhi dispatch
 ldr r1, ={held}
 ldrb r2,[r1,r0]
 cmp r2,#0
 bne dispatch
 mov r2,#1
 strb r2,[r1,r0]
 ldr r1, ={ctx['state']}
 cmp r0,#13
 streq r2,[r1,#32]
 cmp r0,#17
 streq r2,[r1,#36]"""

    def draw(image,call,ctx):
        _simulation(image,ctx['state'],ctx['held'],ctx['grid'],actor,triggers,ctx['initial'],extension,len(start))
        if motion and not chase:
            motion.bank(image,call)
        if chase:
            if motion and motion.camera_transfer:
                # The sprung nose rises under power and dives under braking.
                # Reuse the view rotation, with a bounded fraction of pitch.
                image.emit(f""" ldr r0,[r8,#{motion.b+16}]
 cmp r0,#262144
 movgt r0,#262144
 cmn r0,#262144
 ldrlt r0, =-262144
 ldr r1, ={round(camera.pitch*ONE)}
 sub r0,r1,r0,asr #2""")
                call('glRotatex','r0',ONE,0,0)
            else:
                call('glRotatex',round(camera.pitch*ONE),ONE,0,0)
        elif extension and hasattr(extension,'look'):
            extension.look(image,call)
        call('glTranslatex',0,-round(camera.height*SCALE*ONE),
             -round(camera.distance*SCALE*ONE) if chase else 0)
        if motion:
            if chase:
                motion.camera(image,call)
            else:
                motion.head(image,call)
        if game.atlas:
            game.atlas.begin(call)
        if avatar and not grade:
            avatar.draw(image,call)
        if motion:
            image.emit(""" ldr r0,[r8,#8]
 mov r1,r0,lsr #6
 mov r2,#90
 mul r0,r1,r2""")
        else:
            image.emit(' ldr r0,[r8,#8]\n add r0,r0,#32768\n mov r1,r0,lsr #16\n and r1,r1,#255\n ldr r2, =92160\n mul r0,r1,r2')
        if avatar and grade:
            image.emit(' mov r9,r0')
        call('glRotatex','r0',0,ONE,0)
        if avatar and grade:
            call('glPushMatrix')
            if not motion:
                grade.load(image,meta['grade'],'r0',4)
                call('glRotatex','r0',ONE,0,0)
            image.emit(' rsb r0,r9,#0')
            call('glRotatex','r0',0,ONE,0)
            if motion:
                roll=getattr(image.contacts,'roll',None)
                if roll: roll.transform(image,call,-1)
                motion.running_gear(image,call,_pack,game.atlas)
                motion.chassis(image,call)
            if hasattr(extension,'draw_body'):
                extension.draw_body(image,call,avatar,-1)
            else:
                avatar.draw(image,call)
            call('glPopMatrix')
        image.emit(' ldr r0,[r8]\n ldr r2,[r8,#4]\n rsb r0,r0,#0\n rsb r2,r2,#0\n mov r0,r0,lsl #6\n mov r2,r2,lsl #6')
        if grade:
            grade.load(image,meta['grade'],'r1')
            image.emit(f' ldr r3, ={-round(y*SCALE*ONE)}\n sub r1,r3,r1')
        call('glTranslatex','r0','r1' if grade else -round(y*SCALE*ONE),'r2')
        meta['batches']=draw_static(image,call,world,camera,game.culling,getattr(motion,"lag",None))
        facing=any(t.face_player for t in triggers)
        if facing:
            # Scale both axes equally to keep angular resolution at close range.
            z,x=np.mgrid[-32:32,-32:32]
            bearings=image.add(np.rint(np.arctan2(x+.5,z+.5)*128/math.pi).astype('i1').tobytes())
        pose=getattr(extension,"marker_pose",None)
        cull_guards=guards and game.culling and getattr(extension,'guard_bounds',False)
        if cull_guards:
            # draw_static leaves the current pair of Q14 side planes in r9.
            planes=image.add(bytes(4))
            image.emit(f' ldr r0, ={planes}\n str r9,[r0]')
        for i,marker in enumerate(markers):
            if i%(2 if pose else 5 if facing else 10)==0:
                image.pool()
            if not (pose and triggers[i].face_player):
                image.emit(f' ldrb r0,[r8,#{48+i}]\n cmp r0,#0\n bne skipMarker{i}')
            if triggers[i].face_player:
                x,y0,z=triggers[i].marker.position
                if cull_guards:
                    # Keep fallen markers so off-screen death poses still settle.
                    pos=guards.base+32*i
                    image.emit(f""" ldrb r0,[r8,#{48+i}]
 cmp r0,#0
 bne keepGuard{i}
 ldr r0,[r8,#{pos}]
 ldr r1,[r8,#{pos+28}]
 ldr r2,[r8]
 ldr r3,[r8,#4]
 sub r0,r0,r2
 sub r1,r1,r3
 mov r0,r0,asr #10
 mov r1,r1,asr #10
 ldr r2, ={planes}
 ldr lr,[r2]""")
                    for side in (0,8):
                        image.emit(f""" ldr r2,[lr,#{side}]
 ldr r3,[lr,#{side+4}]
 mul r12,r0,r2
 mla r2,r1,r3,r12
 cmn r2,#5242880
 blt skipMarker{i}""")
                    image.emit(f'keepGuard{i}:')
                call('glPushMatrix')
                if guards:
                    image.emit(f' ldr r0,[r8,#{guards.base+32*i}]\n mov r0,r0,lsl #6\n ldr r2,[r8,#{guards.base+32*i+28}]\n mov r2,r2,lsl #6')
                    call('glTranslatex','r0',round(y0*SCALE*ONE),'r2')
                else:
                    call('glTranslatex',*(round(v*SCALE*ONE) for v in (x,y0,z)))
                if guards:
                    pos=guards.base+32*i
                    target=pos+guards.extra
                    image.emit(f""" ldr r0,[r8,#{target}]
 ldr r1,[r8,#{target+4}]
 ldr r2,[r8,#{pos}]
 ldr r3,[r8,#{pos+28}]""")
                else:
                    image.emit(f""" ldr r0,[r8]
 ldr r1,[r8,#4]
 ldr r2, ={round(x*ONE)}
 ldr r3, ={round(z*ONE)}""")
                image.emit(f""" sub r0,r0,r2
 sub r1,r1,r3
 cmp r0,#0
 rsblt r2,r0,#0
 movge r2,r0
 cmp r1,#0
 rsblt r3,r1,#0
 movge r3,r1
 cmp r2,r3
 movlt r2,r3
 @ Normalize into 16..32 cells on the dominant axis, down to 0.5 m.
 cmp r2,#524288
 movlt r0,r0,lsl #4
 movlt r1,r1,lsl #4
 movlt r2,r2,lsl #4
 cmp r2,#2097152
 movlt r0,r0,lsl #2
 movlt r1,r1,lsl #2
 movlt r2,r2,lsl #2
 cmp r2,#4194304
 movlt r0,r0,lsl #1
 movlt r1,r1,lsl #1
 mov r0,r0,asr #18
 mov r1,r1,asr #18
 add r0,r0,#32
 add r1,r1,#32
 add r0,r0,r1,lsl #6
 ldr r1, ={bearings}
 ldrb r2,[r1,r0]
 ldr r1, =92160
 mul r0,r2,r1""")
                if pose:
                    pose(image,call,i,triggers[i])
                else:
                    call('glRotatex','r0',0,ONE,0)
            marker.draw(image,call)
            if guards and hasattr(extension,'guard_parts'):
                extension.guard_parts(image,call,i,triggers[i])
            if triggers[i].face_player:
                call('glPopMatrix')
            image.emit(f'skipMarker{i}:')
        if game.atlas:
            game.atlas.end(call)
        if extension:
            image.pool()
            extension.world(image,call)
        if weapon is not None:
            call('glClear',0x100)
            call('glLoadIdentity')
            if motion:
                motion.hands(image,call)
            if hasattr(extension,'view'):
                extension.view(image,call)
            if game.atlas:
                game.atlas.begin(call)
            weapon.draw(image,call)
            if game.atlas:
                game.atlas.end(call)
            if hasattr(extension,'after_view'):
                extension.after_view(image,call)
        if extension:
            image.pool()
            extension.hud(image,image.panels)
        else:
            _hud(image,call,triggers,not chase)

        if game.sound:
            game.sound.pump(image)

    zoom=getattr(camera,'zoom',1)
    _between('zoom',zoom,1,1.5)
    result=build(name,draw,keys=keys,setup=setup,interval=round(1000/game.target_fps),
                 profile=profile,hog=game.hog,product=game.product,lens=(8,6/zoom,4.5/zoom,16000),background=tuple(_rgb(game.background)))
    if 'files' in result[3]:
        code=result[3]['gcr']['identity']['product']
        result[3]['card']={code+'/'+k:v for k,v in result[3]['files'].items()}
    result[3]['game']=meta
    return result
