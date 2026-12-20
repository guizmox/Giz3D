"""Gizmondo shell and storage events, ARMv4T. SDK SysMessages and GPS.
Process synchronous messages in WndProc. Only the main thread at a safe
frame boundary may suspend drivers, change focus or display panels.
"""
from .ce_image import words
from .panels import Panels
from .backlight import Backlight
from . import wince

class Services:
 def __init__(self,image,*,panel_factory=Panels):
  self.i=image;self.c=image.call;self.e=image.emit
  # pending severity, unread flag, lost focus, close, activity event,
  # previous signal, insertion event, blink epoch, active panel, cursor,
  # alarm clock, saved menu (2), request generation, seen loss, key flags.
  self.s=image.add(bytes(96))
  self.held=image.add(bytes(256))
  self.saved=image.add(bytes(20))
  self.modalmsg=image.add(bytes(36))
  self.panel=panel_factory(image,401)
  self.bl=Backlight(image,image.call)
 def wndproc(self,shell):
  # r0-r3 must survive unhandled messages for DefWindowProcW.
  self.e(f''' ldr r12, ={self.s}
 cmp r1,#7
 moveq r3,#0
 streq r3,[r12,#8]
 beq wndHandled21
 cmp r1,#8
 moveq r3,#1
 streq r3,[r12,#8]
 streq r3,[r12,#56]
 beq wndHandled21
 cmp r1,#16
 moveq r3,#1
 streq r3,[r12,#12]
 beq wndHandled21
 cmp r1,#0
 beq wndDefault21''')
  for off,label in [(4,'low'),(8,'crit'),(16,'sms')]:
   self.e(f' ldr r12, ={shell}\n ldr r12,[r12,#{off}]\n cmp r1,r12\n beq notify_{label}21')
  self.e(f''' b wndDefault21
notify_low21:
 ldr r12, ={self.s}
 ldr r3,[r12]
 cmp r3,#2
 movne r3,#1
 strne r3,[r12]
 b wndHandled21
notify_crit21:
 ldr r12, ={self.s}
 mov r3,#2
 str r3,[r12]
 b wndHandled21
notify_sms21:
 ldr r12, ={self.s}
 mov r3,#1
 str r3,[r12,#4]
 mov r3,#0
 str r3,[r12,#28]
 ldr r3,[r12,#52]
 add r3,r3,#1
 str r3,[r12,#52]
wndHandled21:
 mov r0,#0
 bx lr
wndDefault21:''')
 def init(self,shell,msg):
  self.shell=shell;self.msg=msg
  for off,name in [(16,'PowerManager/ActivityTimer/UserActivity'),(24,'SDMMC_INSERT_EVENT')]:
   self.c('CreateEventW',0,0,0,self.i.add((name+'\0').encode('utf-16le')))
   self.e(f' ldr r1, ={self.s}\n str r0,[r1,#{off}]')
  self.panel.upload()
  self.c('GetTickCount')
  self.e(f' ldr r1, ={self.s}\n sub r0,r0,#8192\n str r0,[r1,#20]')
  self.i.pool()
 def release(self):
  for off in (16,24):
   self.e(f' ldr r1, ={self.s}\n ldr r0,[r1,#{off}]\n cmp r0,#0\n beq noHandle{off}')
   self.c('CloseHandle','r0')
   self.e(f'noHandle{off}:')
 def messages(self,exit):
  # Injected/posted notifications also go through the window callback.
  self.e(f''' cmp r2,#18
 cmpne r2,#16
 beq {exit}
 cmp r2,#0
 beq servicePass{self.seq()}
 ldr r3, ={self.shell}''')
  tag=self._seq
  for off,t in ((4,'low'),(8,'crit'),(16,'sms')):
   self.e(f' ldr r0,[r3,#{off}]\n cmp r2,r0\n bne no{t}{tag}\n mov lr,pc\n b notify_{t}21\n b serviceSkip{tag}\nno{t}{tag}:')
  self.e(f'servicePass{tag}:\n ldr r0,[r1,#8]')
  self.e(f''' ldr r3, =257
 cmp r2,r3
 bne stillHeld{tag}
{wince.keycode()}
 and r0,r0,#255
 ldr r3, ={self.held}
 mov r12,#0
 strb r12,[r3,r0]
stillHeld{tag}:''')
  return f'serviceSkip{tag}'
 def seq(self):
  self._seq=getattr(self,'_seq',0)+1
  return self._seq
 def beat(self):
  self.e(' mov lr,pc\n b heartbeat21')
 def poll(self,*,frame_clock=False):
  tag=self.seq()
  if frame_clock:
   self.e(f''' ldr r1, ={self.s}
 ldr r0,[r1,#20]
 sub r0,r11,r0
 cmp r0,#4096
 blt clockCurrent21''')
  self.beat()
  if frame_clock:self.e('clockCurrent21:')
  self.e(f''' ldr r1, ={self.s}
 ldr r0,[r1,#12]
 cmp r0,#0
 bne modalExit21
 ldr r0,[r1,#8]
 cmp r0,#0
 movne r0,#15
 ldreq r0,[r1]
 cmp r0,#0
 beq checkedService{tag}
 mov lr,pc
 b modal21
checkedService{tag}:''')
 def key(self,key,mode,after):
  tag=self.seq()
  self.e(f''' cmp r0,#{key}
 bne skipServiceKey{tag}
 mov r0,#{mode}
 mov lr,pc
 b modal21
 b {after}
skipServiceKey{tag}:''')
 def routines(self,**hooks):
  from .console_ui import emit_ui
  emit_ui(self,**hooks)
 def scene_pump(self,keys):
  e,c=self.e,self.c
  e('pump:')
  c('PeekMessageW',self.msg,0,0,0,1)
  e(f' cmp r0,#0\n beq frame\n ldr r1, ={self.msg}\n ldr r2,[r1,#4]')
  skip=self.messages('shutdown')
  e(f'''{wince.keycode()}
 cmp r2,#256
 bne dispatch
 cmp r0,#115
 beq pump''')
  self.key(122,14,'pump');self.key(114,10,'pump');self.key(112,6,'pump')
  if not getattr(self.i,'right_shoulder',False):
   e(' cmp r0,#27\n beq shutdown')
  e(f'''{keys}
dispatch:''')
  c('DispatchMessageW',self.msg)
  e(f' b pump\n{skip}:\n b pump')
  self.i.pool()
  sound=getattr(self.i,'sound',None)
  if sound:
   self.routines(enter=lambda:sound.switch(self.i,'Pause'),
                 leave=lambda:sound.switch(self.i,'Restart'))
  else:self.routines()
  e('modalExit21:\n b shutdown\nframe:')
  self.poll()
  wince.check_media(c,e,self.shell,'present','sceneRemove21')
  e(' b sceneReady21\nsceneRemove21:\n mov lr,pc\n b sdModal21\nsceneReady21:')

 def notify(self,pixels,texture=402,*,tag='message',draw_depth=False):
  """Render a caller-supplied 32x32 RGBA4444 SDK icon on the bottom edge.
  Call once per frame after the last scene draw, r11 = sample time.
  The first pulse uploads the texture. Subsequent pulses reuse it.
  """
  import struct
  if len(pixels)!=2048:raise ValueError('32x32 RGBA4444 expected')
  e,c=self.e,self.c
  vb=self.i.add(b''.join(struct.pack('<4i',x<<16,y<<16,u<<16,v<<16)
                 for x,y,u,v in [(144,204,0,0),(176,204,1,0),(144,236,0,1),(176,236,1,1)]))
  e(f''' ldr r1, ={self.s}
 ldr r0,[r1,#4]
 cmp r0,#0
 beq {tag}Hidden
 ldr r0,[r1,#28]
 sub r2,r11,r0
 cmp r0,#0
 beq {tag}Fresh
 ldr r3, =600000
 cmp r2,r3
 blt {tag}Blink
{tag}Fresh:
 str r11,[r1,#28]
 mov r2,#0
{tag}Blink:
 cmp r2,#1200
 bge {tag}Hidden
 cmp r2,#400
 blt {tag}Visible
 cmp r2,#800
 blt {tag}Hidden
{tag}Visible:''')
  self.panel.begin()
  self.panel.color((255,255,255))
  c('glBindTexture',3553,texture)
  e(f' ldr r1, ={self.s}\n ldr r0,[r1,#76]\n cmp r0,#0\n bne {tag}Ready\n mov r0,#1\n str r0,[r1,#76]')
  for par in (10240,10241):c('glTexParameterx',3553,par,9728)
  c('glTexImage2D',3553,0,6408,32,32,0,6408,32819,self.i.add(pixels))
  e(f'{tag}Ready:')
  c('glVertexPointer',2,5132,16,vb);c('glTexCoordPointer',2,5132,16,vb+8)
  c('glDrawArrays',5,0,4)
  self.panel.finish()
  if not draw_depth:c('glDisable',0xb71)
  e(f'{tag}Hidden:')
