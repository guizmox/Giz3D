"""ARMv4T vehicle support. Use on the vehicle model after yaw and shadow."""
from dataclasses import dataclass
import math
import struct
from .depth import ONE


def _log2(n):
    if n < 1 or n & (n-1):
        raise ValueError('Expected a positive power of two')
    return n.bit_length()-1


@dataclass(frozen=True)
class SupportPose:
    """One cached pose for a camera and a vehicle, in writable ARM memory.

    Read the height only after sampling. A zero height invalidates the slopes.
    Roll and pitch are signed height differences indexing the angle tables.
    """
    state: int
    pitch: int
    roll: int
    prefix: str

    @property
    def height(self):
        return self.state+24

    def follow(self, emit, call):
        """Raise the eye along world Y before pushing the world matrix.
        Pass the same adjusted translation to any view-dependent culler.
        """
        done=self.prefix+'FollowDone'
        emit(f''' ldr r0, ={self.height}
 ldr r1,[r0]
 rsb r1,r1,#0
 cmp r1,#0
 beq {done}''')
        call('glTranslatex',0,'r1',0)
        emit(done+':')

    def apply(self, emit, call):
        """Raise and tilt the model after its ground shadow."""
        done=self.prefix+'Done'
        emit(f''' ldr r0, ={self.height}
 ldr r1,[r0]
 cmp r1,#0
 beq {done}''')
        self._draw(emit,call,done)

    def _draw(self, emit, call, done):
        state,pitch,roll,prefix=self.state,self.pitch,self.roll,self.prefix
        call('glTranslatex',0,'r1',0)
        for offset,table,axis in ((20,pitch,(ONE,0,0)),(16,roll,(0,0,ONE))):
            skip=prefix+'Skip'+str(offset)
            emit(f''' ldr r0, ={state}
     ldr r0,[r0,#{offset}]
     cmp r0,#0
     beq {skip}
     ldr r1, ={table}
     add r1,r1,r0,lsl #2
     ldr r0,[r1]''')
            call('glRotatex','r0',*axis)
            emit(skip+':')
        emit(done+':')


def sample(emit, add, grid, body, *, prefix='support', _direct=None):
    """Emit one four-point query. Return a handle for subsequent drawing.

    Input r0,r1 = integer X,Z relative to grid origin, r2 = yaw (0..255),
    r3 = encoded field address. Uses r0-r3, r9, r10, r12 and lr.
    The caller skips this block in flight. No dependency on gameplay state.
    """
    shift=_log2(grid.step)
    stride=_log2(grid.width//16)
    if grid.width%16 or grid.height%16 or stride>15 or shift>14:
        raise ValueError('Unsupported grid dimensions')
    if not prefix.isidentifier() or not prefix.isascii():
        raise ValueError('Expected an ASCII label')
    header=grid.width*grid.height//128
    offsets=add(b''.join(struct.pack('<hh',x,z) for i in range(256)
                        for x,z in body.contacts(i*math.tau/256)))
    # Slopes are differences in integer heights. Trig stays on the host.
    def angles(n, span):
        return add(b''.join(struct.pack('<i',round(ONE*math.degrees(math.atan2(h,span))))
                            for h in range(-n,n+1)))+4*n
    pitch=angles(2*body.reach,2*(body.front+body.rear))
    roll=angles(body.reach,2*body.half_width)
    front_weight=round(ONE*body.rear/(2*(body.front+body.rear)))
    state=add(bytes(24 if _direct else 28))
    pose=SupportPose(state,pitch,roll,prefix)
    done=prefix+('Done' if _direct else 'Sampled')
    if not _direct:
        emit(f' ldr lr, ={pose.height}\n mov r12,#0\n str r12,[lr]')
    # Bounds guard for the centre. A point outside the atlas contributes 0.
    emit(f'''{prefix}Begin:
 ldr lr, ={grid.width*grid.step}
 cmp r0,lr
 bhs {done}
 ldr lr, ={grid.height*grid.step}
 cmp r1,lr
 bhs {done}
 mov r9,r0
 mov r10,r1
 mov lr,r1,lsr #{shift+4}
 mov r0,r0,lsr #{shift+4}
 add r0,r0,lr,lsl #{stride}
 add r0,r3,r0,lsl #1
 ldrh r0,[r0]
 tst r0,#32768
 beq {done}
 ldr r12, ={offsets}
 add r12,r12,r2,lsl #4
 ldr lr, ={state}''')
    for i in range(4):
        slot=prefix+'Sample'+str(i)
        if i==0:
            emit(' mov r0,r9\n mov r1,r10')
        else:
            emit(f''' ldrsh r0,[r12,#{4*i}]
 ldrsh r1,[r12,#{4*i+2}]
 add r0,r0,r9
 add r1,r1,r10
 ldr r2, ={grid.width*grid.step}
 cmp r0,r2
 ldrlo r2, ={grid.height*grid.step}
 cmplo r1,r2
 movhs r2,#0
 bhs {slot}''')
        if shift:
            emit(f' mov r0,r0,lsr #{shift}\n mov r1,r1,lsr #{shift}')
        emit(f''' mov r2,r1,lsr #4
 mov r2,r2,lsl #{stride}
 add r2,r2,r0,lsr #4
 add r2,r3,r2,lsl #1
 ldrh r2,[r2]
 bic r2,r2,#32768
 and r1,r1,#15
 add r1,r1,r2,lsl #4
 ldr r2, ={header}
 add r2,r2,r3
 add r1,r2,r1,lsl #1
 ldrh r1,[r1]
 and r0,r0,#15
 add r0,r0,r1,lsl #4
 ldrb r2,[r2,r0]
{slot}:
 str r2,[lr,#{i*4}]''')
    emit(' ldmia lr,{r0-r3}')
    if body.highest:
        emit(''' cmp r0,r1
 movlt r0,r1
 cmp r0,r2
 movlt r0,r2
 cmp r0,r3
 movlt r0,r3''')
    emit(''' sub r9,r3,r2
 add r2,r2,r3
 rsb r10,r2,r1,lsl #1''')
    if body.highest:
        emit(' mov r1,r0,lsl #16')
    else:
        emit(f''' ldr r3, ={front_weight}
 mul r2,r3,r10
 rsb r1,r2,r1,lsl #16
 cmp r1,r0,lsl #16
 movlt r1,r0,lsl #16''')
    emit(f''' cmp r1,#0
 beq {done}
 str r9,[lr,#16]
 str r10,[lr,#20]''')
    if _direct:
        pose._draw(emit,_direct,done)
    else:
        emit(f' str r1,[lr,#24]\n{done}:')
    return pose


def transform(emit, call, add, grid, body, *, prefix='support'):
    """Emit the original single-pass transform for a vehicle-only view."""
    return sample(emit,add,grid,body,prefix=prefix,_direct=call).state
