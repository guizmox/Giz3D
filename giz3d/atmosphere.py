"""One world profile for every distance-based batch, including cutout cards.
Infinite backgrounds use a baked vertical transmittance in the same colour space.
"""
from dataclasses import dataclass
import numpy as np
@dataclass(frozen=True)
class Atmosphere:
 start:int
 end:int
 tint:tuple
 horizon:float
 density:int=5
 horizon_start:float=.12
 horizon_width:float=.51
 def __post_init__(self):
  if not (0<=self.start<self.end<32768 and self.horizon_width>0 and 0<=self.horizon<=1):
   raise ValueError('Invalid fog parameters')
  if len(self.tint)!=3 or any(not 0<=v<=255 for v in self.tint):
   raise ValueError('Invalid tint')
 def init(self,call,add,words):
  call('glFogx',0xb65,0x2601 if self.start else 0x0801)
  if self.start:call('glFogx',0xb63,self.start<<16)
  else:call('glFogx',0xb62,self.density)
  call('glFogx',0xb64,self.end<<16)
  call('glFogxv',0xb66,add(words(*(c*257 for c in self.tint),65536)))
 def horizon_rgb(self,rgb,v):
  w=np.clip((v-self.horizon_start)/self.horizon_width,0,1)
  weight=self.horizon*w*w*(3-2*w)
  return [np.rint(c*(1-weight)+t*weight).astype('<u2') for c,t in zip(rgb,self.tint)]

def switch(emit,call,add,words,light,dark,flag,key,scale,label):
 """Emit a runtime switch between two distance presets. Scale 1 memoizes a
 single shared flag. Other scales invalidate the key and reapply distances.
 Use the same key with the same pair only. The caller owns fog enable/mode.
 """
 if scale<=0 or max(light.end,dark.end)*scale>=32768:
  raise ValueError('Invalid fog scale')
 if scale==1:
  emit(f''' ldr r2, ={key}
 ldr r1,[r2]
 ldr r0, ={flag}
 ldr r0,[r0]
 add r0,r0,#1
 cmp r0,r1
 beq fogSet_{label}
 str r0,[r2]''')
 else:
  emit(f' ldr r2, ={key}\n mov r1,#0\n str r1,[r2]')
 emit(f' ldr r0, ={flag}\n ldr r0,[r0]\n cmp r0,#0\n beq dayFog_{label}')
 for phase,profile in enumerate((dark,light)):
  call('glFogx',0xb63,profile.start*scale*65536)
  call('glFogx',0xb64,profile.end*scale*65536)
  call('glFogxv',0xb66,add(words(*(c*257 for c in profile.tint),65536)))
  if phase==0:emit(f' b fogSet_{label}\ndayFog_{label}:')
 emit(f'fogSet_{label}:')
