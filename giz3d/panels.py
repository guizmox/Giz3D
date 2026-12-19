"""Small fixed-grid text overlay for GLES 1.0. Emit once, draw only on demand.
128 x 128 alpha atlas, 14-pixel cells. One indexed batch per string.
The renderer is independent of play geometry, language and menu policies.
"""
from giz3d.hog import asset
import struct
from .ce_image import words

class Panels:
 def __init__(self,img,texture,*,font='DejaVuSansMono-Bold.ttf'):
  from PIL import Image,ImageDraw,ImageFont
  self.i=img;self.texture=texture
  atlas=Image.new('L',(128,128))
  draw=ImageDraw.Draw(atlas)
  face=ImageFont.truetype(font,12)
  for n in range(32,127):
   draw.text(((n%16)*8+4,(n//16-2)*16+12),chr(n),255,font=face,anchor='ms')
  self.pixels=asset(img,'font.raw',atlas.tobytes())
  self.scratch=img.add(bytes(38*64))
  self.indices=img.add(b''.join(struct.pack('<6H',k,k+1,k+2,k+2,k+1,k+3) for k in range(0,38*4,4)))
  self.link=img.add(bytes(4))
  self.cache={}
 def upload(self):
  c=self.i.call
  c('glBindTexture',3553,self.texture)
  for p in (10240,10241):c('glTexParameterx',3553,p,9728)
  c('glTexImage2D',3553,0,6406,128,128,0,6406,5121,self.pixels)
 def begin(self):
  c=self.i.call
  c('glMatrixMode',0x1701);c('glPushMatrix');c('glLoadIdentity')
  c('glOrthox',0,320<<16,240<<16,0,-65536,65536)
  c('glMatrixMode',0x1700);c('glPushMatrix');c('glLoadIdentity')
  c('glDisable',0xb71);c('glDisableClientState',0x8076)
  c('glEnable',3042);c('glBlendFunc',770,771)
  c('glEnable',3553);c('glBindTexture',3553,self.texture)
  c('glEnableClientState',0x8078)
 def finish(self):
  c=self.i.call
  c('glPopMatrix');c('glMatrixMode',0x1701);c('glPopMatrix');c('glMatrixMode',0x1700)
  c('glColor4x',65536,65536,65536,65536)
  c('glDisable',3042);c('glDisable',3553);c('glDisableClientState',0x8078)
  c('glEnableClientState',0x8076);c('glEnable',0xb71)
 def color(self,rgb):
  self.i.call('glColor4x',*[x*256 for x in rgb[:3]],rgb[3]*256 if len(rgb)==4 else 65536)
 def box(self,x,y,w,h,rgb):
  c=self.i.call;self.color(rgb)
  c('glDisable',3553);c('glDisableClientState',0x8078)
  c('glVertexPointer',2,5122,4,self.i.add(struct.pack('<8h',x,y,x+w,y,x,y+h,x+w,y+h)))
  c('glDrawArrays',5,0,4)
  c('glEnable',3553);c('glEnableClientState',0x8078)
 def rectangles(self,items):
  """Batch fixed, independently coloured HUD rectangles in one indexed draw."""
  if not 1<=len(items)<=38:raise ValueError('Use 1..38 rectangles')
  data=bytearray()
  for x,y,w,h,rgba in items:
   for u,v in ((x,y),(x+w,y),(x,y+h),(x+w,y+h)):
    data.extend(struct.pack('<hh4B',u,v,*rgba[:3],rgba[3] if len(rgba)==4 else 255))
  addr=self.i.add(data)
  c=self.i.call
  c('glDisable',3553);c('glDisableClientState',0x8078)
  c('glEnableClientState',0x8076)
  c('glVertexPointer',2,5122,8,addr)
  c('glColorPointer',4,5121,8,addr+4)
  c('glDrawElements',4,len(items)*6,5123,self.indices)
  c('glDisableClientState',0x8076)
  c('glEnable',3553);c('glEnableClientState',0x8078)
 def string(self,text):
  if not 0<len(text)<=38 or not all(32<=ord(c)<127 for c in text):raise ValueError(text)
  if text not in self.cache:self.cache[text]=self.i.add(bytes([len(text)])+text.encode('ascii'))
  return self.cache[text]
 def text(self,text,y,x=None):
  address=self.string(text)
  if x is None:x=160-len(text)*4
  self.i.emit(f' ldr r0, ={address}\n mov r1,#{x}\n mov r2,#{y}\n mov lr,pc\n b panelText21')
 def variants(self,items,address,y,x=204):
  # All indices are bounded by the control that owns the setting.
  tab=self.i.add(words(*(self.string(t) for t in items)))
  self.i.emit(f' ldr r1, ={address}\n ldr r1,[r1]\n ldr r0, ={tab}\n ldr r0,[r0,r1,lsl #2]\n mov r1,#{x}\n mov r2,#{y}\n mov lr,pc\n b panelText21')
 def routine(self):
  e,c=self.i.emit,self.i.call
  saved=self.i.add(bytes(16))
  e(f'''panelText21:
 ldr r12, ={saved}
 stmia r12,{{r9-r11,lr}}
 ldrb r11,[r0],#1
 mov r3,r11
 mov r1,r1,lsl #16
 mov r2,r2,lsl #16
 ldr r12, ={self.scratch}
panelNext21:
 ldrb r9,[r0],#1
 sub r10,r9,#32
 mov r10,r10,lsr #4
 mov r10,r10,lsl #13
 and r9,r9,#15
 mov r9,r9,lsl #12''')
  for j in range(4):
   if j&1:e(' add r1,r1,#524288\n add r9,r9,#4096')
   if j==2:e(' sub r1,r1,#524288\n sub r9,r9,#4096\n add r2,r2,#1048576\n add r10,r10,#8192')
   e(' stmia r12!,{r1,r2,r9,r10}')
  e(' sub r2,r2,#1048576\n subs r3,r3,#1\n bne panelNext21')
  c('glVertexPointer',2,5132,16,self.scratch)
  c('glTexCoordPointer',2,5132,16,self.scratch+8)
  e(' add r1,r11,r11,lsl #1\n mov r1,r1,lsl #1')
  c('glDrawElements',4,'r1',5123,self.indices)
  e(f' ldr r12, ={saved}\n ldmia r12,{{r9-r11,lr}}\n bx lr')
  self.i.pool()

class ProportionalPanels(Panels):
 """Centred labels with per-glyph advances and an optional baked shadow.

 Supply a mapping of characters to 8-bit PIL coverage masks. Each cell has
 an extra pixel on the right and bottom for the shadow. Each line is a
 single indexed draw, with its width and texture coordinates precomputed.
 """
 def __init__(self,img,texture,glyphs,*,shadow=(16,12,32)):
  from PIL import Image
  from .materials import rgba4444
  self.i=img;self.texture=texture
  atlas=Image.new('RGBA',(128,128))
  self.cells={}
  x=y=0
  for ch,mask in glyphs.items():
   w=mask.width+1
   if x+w>128:x=0;y+=16
   if w>128 or y>=128 or mask.height>15 or mask.mode!='L':
    raise ValueError(f'Unsupported glyph or atlas overflow at {ch!r}')
   self.cells[ch]=bytes((x,y,w))
   for delta,color in ((1,shadow),(0,(255,255,255))):
    if color is None:continue
    layer=Image.new('RGBA',mask.size,color);layer.putalpha(mask)
    atlas.alpha_composite(layer,(x+delta,y+delta))
   x+=w
  self.pixels=asset(img,'font.rgba',rgba4444(atlas))
  self.scratch=img.add(bytes(38*64))
  self.indices=img.add(b''.join(struct.pack('<6H',k,k+1,k+2,k+2,k+1,k+3) for k in range(0,38*4,4)))
  self.cache={}
 def upload(self):
  c=self.i.call
  c('glBindTexture',3553,self.texture)
  for p in (10240,10241):c('glTexParameterx',3553,p,9728)
  c('glTexImage2D',3553,0,6408,128,128,0,6408,32819,self.pixels)
 def string(self,text):
  if text not in self.cache:
   if not 0<len(text)<=38:raise ValueError(text)
   cells=b''.join(self.cells[ch] for ch in text)
   width=sum(cells[2::3])-len(text)
   if width>255:raise ValueError(f'Line too wide ({width}) {text}')
   self.cache[text]=self.i.add(bytes((len(text),width))+cells)
  return self.cache[text]
 def text(self,text,y,x=160):
  super().text(text,y,x)
 def variants(self,items,address,y,x=160):
  super().variants(items,address,y,x)
 def routine(self):
  e,c=self.i.emit,self.i.call
  saved=self.i.add(bytes(16))
  e(f'''panelText21:
 ldr r12, ={saved}
 stmia r12,{{r9-r11,lr}}
 ldrb r11,[r0],#1
 ldrb r3,[r0],#1
 sub r1,r1,r3,lsr #1
 mov r3,r11
 mov r1,r1,lsl #16
 mov r2,r2,lsl #16
 ldr r12, ={self.scratch}
nextGlyph22:
 ldrb r9,[r0],#1
 ldrb r10,[r0],#1
 ldrb lr,[r0],#1
 mov r9,r9,lsl #9
 mov r10,r10,lsl #9
 stmia r12!,{{r1,r2,r9,r10}}
 add r1,r1,lr,lsl #16
 add r9,r9,lr,lsl #9
 stmia r12!,{{r1,r2,r9,r10}}
 sub r1,r1,lr,lsl #16
 sub r9,r9,lr,lsl #9
 add r2,r2,#1048576
 add r10,r10,#8192
 stmia r12!,{{r1,r2,r9,r10}}
 add r1,r1,lr,lsl #16
 add r9,r9,lr,lsl #9
 stmia r12!,{{r1,r2,r9,r10}}
 sub r1,r1,#65536
 sub r2,r2,#1048576
 subs r3,r3,#1
 bne nextGlyph22''')
  c('glVertexPointer',2,5132,16,self.scratch)
  c('glTexCoordPointer',2,5132,16,self.scratch+8)
  e(' add r1,r11,r11,lsl #1\n mov r1,r1,lsl #1')
  c('glDrawElements',4,'r1',5123,self.indices)
  e(f' ldr r12, ={saved}\n ldmia r12,{{r9-r11,lr}}\n bx lr')
  self.i.pool()
