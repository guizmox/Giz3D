"""Fixed-step iris transition. One alpha texture and one quad while active."""
from dataclasses import dataclass
import struct
from .depth import ONE


@dataclass(frozen=True)
class Iris:
    slot: int
    steps: int = 32

    def __post_init__(self):
        if type(self.slot)!=int or not 0<=self.slot<=4092 or self.slot%4:
            raise ValueError('Expected an aligned r8-relative slot')
        if type(self.steps)!=int or self.steps not in (4,8,16,32,64,128):
            raise ValueError('Use a power of two from 4 to 128')

    def begin(self):
        return f' mov r0,#{self.steps*2}\n str r0,[r8,#{self.slot}]'

    def advance(self,skip):
        """Pass a nonzero countdown in r0. Fall through once at full black."""
        return f''' cmp r0,#{self.steps}
 beq {skip}
 sub r0,r0,#1
 str r0,[r8,#{self.slot}]
 cmp r0,#{self.steps}
 bne {skip}'''

    def coords(self,half_u,half_v,cutoff):
        """UV records indexed by opening. Mask corner must be opaque."""
        if not (0<half_u<=1 and 0<half_v<=1 and 0<cutoff<1):
            raise ValueError('Invalid open spans or cutoff')
        rows=[]
        for i in range(self.steps+1):
            t=i/self.steps
            if t<cutoff:
                rows.append(bytes(32))
            else:
                rows.append(b''.join(struct.pack('<ii',round((.5+u*half_u/t)*ONE),
                                                 round((.5+v*half_v/t)*ONE))
                                     for v in (-1,1) for u in (-1,1)))
        return b''.join(rows)

    def upload(self,call,add,texture,size,alpha):
        if size not in (4,8,16,32,64,128,256) or len(alpha)!=size*size or alpha[0]!=255:
            raise ValueError('Expected a square A8 mask with an opaque corner')
        call('glBindTexture',3553,texture)
        for key in (10241,10240):call('glTexParameterx',3553,key,9729)
        for key in (10242,10243):call('glTexParameterx',3553,key,33071)
        call('glTexImage2D',3553,0,6406,size,size,0,6406,5121,add(alpha))

    def draw(self,emit,call,texture,rect,uv,prefix):
        """HUD pass with depth off, untextured, color array on. End at identity.
        Supply a full-screen strip of four Q16 XYZ vertices. At the midpoint
        acknowledge one black frame so long physics batches cannot skip it.
        """
        if not prefix.isascii() or not prefix.isidentifier():
            raise ValueError('Expected an ASCII label')
        emit(f'''{prefix}:
 ldr r3,[r8,#{self.slot}]
 cmp r3,#0
 beq {prefix}Done
 cmp r3,#{self.steps}
 moveq r0,#{self.steps-1}
 streq r0,[r8,#{self.slot}]
 subgt r3,r3,#{self.steps}
 rsble r3,r3,#{self.steps}
 ldr r9, ={uv}
 add r9,r9,r3,lsl #5''')
        call('glLoadIdentity')
        call('glDisableClientState',0x8076)
        call('glEnable',3553)
        call('glEnableClientState',0x8078)
        call('glEnable',3042)
        call('glBlendFunc',770,771)
        call('glColor4x',0,0,0,ONE)
        call('glBindTexture',3553,texture)
        call('glVertexPointer',3,5132,12,rect)
        call('glTexCoordPointer',2,5132,8,'r9')
        call('glDrawArrays',5,0,4)
        call('glColor4x',ONE,ONE,ONE,ONE)
        call('glDisable',3042)
        call('glDisable',3553)
        call('glDisableClientState',0x8078)
        call('glEnableClientState',0x8076)
        emit(prefix+'Done:')
