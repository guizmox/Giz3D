"""WinCE waveOut and bounded mono mixing. Emit each entry point once.
r8 addresses application state. All buffer addresses are 32-bit ARM pointers.
One 32-byte WAVEHDR per block, PCM16 mono. Loops use signed byte samples.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class PCM:
 handle: int
 arena: int
 cursor: int
 link: int
 offset: int
 frames: int=512
 slots: int=4
 fade: int=64
 mute_slot: int=4

 def __post_init__(self):
  for n in self.frames,self.slots,self.fade:
   if n<2 or n&(n-1):raise ValueError("Expected powers of two")
  if self.fade>self.frames or self.frames<32 or self.frames>8192 or self.slots>16:
   raise ValueError("Invalid buffer geometry")
  for n in self.handle,self.arena,self.cursor,self.link,self.mute_slot:
   if not 0<=n<=4092 or n%4:raise ValueError("Invalid state offset")
  if self.offset<0 or self.offset%4:raise ValueError("Unaligned audio area")

 @property
 def nbytes(self):return self.frames*self.slots*2

 def allocate(self,add):
  return add(bytes(32*self.slots)),add(bytes(4))


def emit_cue(emit,call,pool,ui,uiFormat,options,*,mute_slot,levels=None):
 # r9 carries the header, or zero to close. Preserve it for switchScene.
 emit(f'''uiPlay:
 ldr r10, ={ui}
 str lr,[r10,#4]
 ldr r0,[r10]
 cmp r0,#0
 beq uiOpen''')
 call('waveOutReset','r0')
 emit(' ldr r0,[r10]\n ldr r1,[r10,#8]')
 call('waveOutUnprepareHeader','r0','r1',32)
 emit(' ldr r0,[r10]')
 call('waveOutClose','r0')
 emit(f' mov r0,#0\n str r0,[r10]\nuiOpen: ldr r0, ={options}\n ldr r0,[r0,#{mute_slot}]\n cmp r0,#0\n bne uiDone\n cmp r9,#0\n beq uiDone')
 if levels is not None:
  from .giz_audio import stream_gain,PCM_GAIN
  emit(f' ldr r0, ={levels+PCM_GAIN}\n ldr r0,[r0]\n cmp r0,#0\n beq uiDone')
 call('waveOutOpen',ui,-1,uiFormat,0,0,0)
 emit(' cmp r0,#0\n bne uiDone\n str r9,[r10,#8]\n str r0,[r9,#16]\n ldr r0,[r10]')
 if levels is not None:
  stream_gain(emit,call,levels,ui,'uiGainApplied21')
  emit(' ldr r0,[r10]')
 call('waveOutPrepareHeader','r0','r9',32)
 emit(' cmp r0,#0\n bne uiDone\n ldr r0,[r10]')
 call('waveOutWrite','r0','r9',32)
 emit('uiDone:\n ldr lr,[r10,#4]\n bx lr')
 pool()


def release(emit,call,cfg,wh):
 call('waveOutReset','r0')
 emit(f''' ldr r10, ={wh}
pcmRelease:
 ldr r0,[r8,#{cfg.handle}]''')
 call('waveOutUnprepareHeader','r0','r10',32)
 emit(f''' add r10,r10,#32
 ldr r0, ={wh+32*cfg.slots}
 cmp r10,r0
 blt pcmRelease''')
 emit(f' ldr r0,[r8,#{cfg.handle}]')
 call('waveOutClose','r0')


def prime(emit,call,cfg,wh,base,waveFormat,*,resume,levels=None):
 call('waveOutOpen',base+cfg.handle,-1,waveFormat,0,0,0)
 emit(f' cmp r0,#0\n movne r0,#0\n strne r0,[r8,#{cfg.handle}]\n bne {resume}\n ldr r0,[r8,#{cfg.handle}]\n cmp r0,#0\n beq {resume}')
 if levels is not None:
  from .giz_audio import stream_gain
  stream_gain(emit,call,levels,base+cfg.handle,'pcmGainApplied21')
 emit(f''' ldr r9, ={wh}
primePCM:
 ldr r1,[r8,#{cfg.arena}]
 add r1,r1,#{cfg.offset}
 ldr r0, ={wh}
 sub r0,r9,r0
 add r1,r1,r0,lsl #{cfg.frames.bit_length()-5}
 str r1,[r9]
 mov lr,pc
 b submit
 add r9,r9,#32
 ldr r0, ={wh+32*cfg.slots}
 cmp r9,r0
 blt primePCM''')


def service(emit,call,cfg,wh,pcmLeft,options,*,resume,levels=None):
 # At most one complete pass over the ring, without waiting on the device.
 emit(f'''serviceWave:
 ldr r2, ={pcmLeft}
 mov r1,#{cfg.slots}
 str r1,[r2]
pcmNext:
 ldr r0,[r8,#{cfg.handle}]
 cmp r0,#0
 beq {resume}
 ldr r1,[r8,#{cfg.cursor}]
 ldr r9, ={wh}
 add r9,r9,r1,lsl #5
 ldr r2,[r9,#16]
 and r2,r2,#1
 cmp r2,#0
 beq {resume}
 ''')
 call('waveOutUnprepareHeader','r0','r9',32)
 emit(f''' cmp r0,#0
 bne {resume}
 mov lr,pc
 b submit
 cmp r0,#0
 bne {resume}
 ldr r1,[r8,#{cfg.cursor}]
 add r1,r1,#1
 and r1,r1,#{cfg.slots-1}
 str r1,[r8,#{cfg.cursor}]
 ldr r2, ={pcmLeft}
 ldr r1,[r2]
 subs r1,r1,#1
 str r1,[r2]
 bne pcmNext
 b {resume}''')
 emit(f'submit:\n str lr,[r8,#{cfg.link}]\n mov r0,#{cfg.frames*2}')
 if levels is None:
  emit(f' ldr r1, ={options}\n ldr r1,[r1,#{cfg.mute_slot}]\n cmp r1,#0\n beq mixReady')
 else:
  from .giz_audio import PCM_GAIN
  emit(f' ldr r1, ={levels+PCM_GAIN}\n ldr r1,[r1]\n cmp r1,#0\n bne mixReady')
 emit(f''' str r0,[r9,#4]
 ldr r1,[r9]
 mov r2,#0
 mov r3,#0
muteFill12:
 stmia r1!,{{r2,r3}}
 subs r0,r0,#8
 bne muteFill12
 b readyAudio''')


def submit(emit,call,pool,cfg):
 call('waveOutPrepareHeader','r0','r9',32)
 emit(f' cmp r0,#0\n bne submitted\n ldr r0,[r8,#{cfg.handle}]')
 call('waveOutWrite','r0','r9',32)
 emit(f'submitted:\n cmp r0,#0\n movne r1,#1\n strne r1,[r9,#16]\n ldr lr,[r8,#{cfg.link}]\n bx lr')
 pool()


def loop(emit,cfg,bt,ident,voiceCursor,dest,*,bank,blend):
 # r1 is the requested voice ID. Only the first loop crossfades.
 emit(f''' ldr r0, ={bt}
 add r0,r0,r1,lsl #3
 ldr r2,[r8,#{ident}]
 ldr r3,[r8,#{voiceCursor}]
''' + (f''' @ Save the previous loop's next valid block only on a change.
 mov r12,#0
 cmp r1,r2
 beq noBlend
 ldr lr, ={bt}
 add lr,lr,r2,lsl #3
 ldr r12,[lr,#4]
 cmp r3,r12
 movlt r12,r3
 ldrge r12,[lr]
 cmp r3,#0
 ldreq r12,[lr]
 ldr lr,[r8,#{bank}]
 add r12,lr,r12
noBlend:
 str r12,[sp,#16]
''' if blend else '') + f''' cmp r1,r2
 ldrne r3,[r0]
 str r1,[r8,#{ident}]
 ldr r2,[r0,#4]
 cmp r3,r2
 ldrge r3,[r0]
 cmp r3,#0
 ldreq r3,[r0]
 ldr r0,[r8,#{bank}]
 add r0,r0,r3
 str r0,[r8,#{dest}]
 add r3,r3,#{cfg.frames}
 str r3,[r8,#{voiceCursor}]''')


def mix(emit,cfg,bt,speech,*,bank,trigger,first,second,postmix=None):
 # Two loops plus two one-shot slots. Caller must limit signed peaks
 # offline so the sum stays in range, including the 1/2 gain voices.
 emit(f''' ldr r10, ={speech}
 str r4,[r10,#12]
 ldr r0,[r10]
 ldr r1, ={bt}
 add r1,r1,r0,lsl #3
 cmp r0,#0
 ldrne r2,[r1]
 ldrne r3,[r1,#4]
 strne r3,[r10,#8]
 ldreq r2,[r10,#4]
 ldreq r3,[r10,#8]
 cmp r2,r3
 ldrge r2,[r1]
 mov r0,#0
 str r0,[r10]
 add r0,r2,#{cfg.frames}
 str r0,[r10,#4]
 ldr r4,[r8,#{bank}]
 add r4,r4,r2
 ldr r0,[r8,#{trigger}]
 ldr r1, ={bt}
 add r1,r1,r0,lsl #3
 cmp r0,#0
 ldrne r2,[r1]
 ldrne r3,[r1,#4]
 strne r3,[r8,#{trigger+8}]
 ldreq r2,[r8,#{trigger+4}]
 ldreq r3,[r8,#{trigger+8}]
 cmp r2,r3
 ldrge r2,[r1]
 mov r0,#0
 str r0,[r8,#{trigger}]
 add r0,r2,#{cfg.frames}
 str r0,[r8,#{trigger+4}]
 ldr r0,[r8,#{bank}]
 add r3,r0,r2
 ldr r0,[r9]
 ldr r1,[r8,#{first}]
 ldr r2,[r8,#{second}]
 stmia sp,{{r5,r6}}
 mov r10,#{cfg.frames//4}
mixSample:
''' + (''' ldrsb r12,[r1],#1
 ldrsb lr,[r2],#1
 ldrsb r5,[r3],#1
 ldrsb r6,[r4],#1
 add r12,r12,lr
 add r12,r12,r5,asr #1
 add r12,r12,r6,asr #1
 mov r12,r12,lsl #8
 strh r12,[r0],#2
'''*4) + f''' subs r10,r10,#1
 bne mixSample
 ldmia sp,{{r5,r6}}
 ldr r1,[sp,#16]
 cmp r1,#0
 beq engineReady
 ldr r0,[r9]
 ldr r2,[r8,#{first}]
 mov r3,#{cfg.fade}
fadeEngine:
 ldrb lr,[r1],#1
 ldrb r12,[r2],#1
 sub lr,lr,r12
 mov lr,lr,lsl #24
 mov lr,lr,asr #24
 mul r12,lr,r3
 ldrb lr,[r0,#1]
 add lr,lr,r12,asr #{cfg.fade.bit_length()-1}
 strb lr,[r0,#1]
 add r0,r0,#2
 subs r3,r3,#1
 bne fadeEngine
engineReady:''')
 if postmix is not None:postmix()
 emit(f''' ldr r10, ={speech}
 ldr r4,[r10,#12]
readyAudio:
 mov r1,#0
 str r1,[r9,#16]
 ldr r0,[r8,#{cfg.handle}]''')
