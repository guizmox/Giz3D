"""Development-only smoke test of giz3d.scene.build, not a general emulator.
For trusted self-built scene images. Simulated CE and desktop OpenGL.
Run in a fresh process. Only a subset of the generated instructions and GLES
calls is supported. No clock, filesystem or device access from the guest.
"""
from .wince import ordinals
def run(binary,frames=6,keys=None,dt=33,callback=None,*,notifications=None,inputs=None,observe=None,draw_stats=None,audio=None,uploads=None,instructions=None,files=None):
 """Send optional named shell notifications or SD events at frame boundaries."""
 if frames<1 or dt<1:raise ValueError('frames and step must be positive')
 # inputs maps frame numbers to sequences of key-down (+) and key-up (-) events.
 changes={k:list(v) for k,v in (inputs or {}).items()}
 keys=dict(keys or {})
 notifications=dict(notifications or {})
 expected=min([frames]+[i for i,k in keys.items() if k==27 and 0<=i<frames])
 import ctypes as C,struct,os
 from PIL import Image
 os.environ['EGL_PLATFORM']='surfaceless'
 E=C.CDLL('libEGL.so.1');G=C.CDLL('libGL.so.1')
 P=C.c_void_p;I=C.c_int
 for k in ('eglGetDisplay','eglCreatePbufferSurface','eglCreateContext'):getattr(E,k).restype=P
 D=P(E.eglGetDisplay(0));assert E.eglInitialize(D,None,None)
 assert E.eglBindAPI(0x30a2)
 cfg=P();cnt=I();arr=lambda *a:(I*len(a))(*a)
 assert E.eglChooseConfig(D,arr(0x3033,1,0x3040,8,0x3025,16,0x3038),C.byref(cfg),1,C.byref(cnt)) and cnt.value
 s=P(E.eglCreatePbufferSurface(D,cfg,arr(0x3057,320,0x3056,240,0x3038)))
 ctx=P(E.eglCreateContext(D,cfg,None,None));assert E.eglMakeCurrent(D,s,s,ctx)
 mem=bytearray(0x100000);b=binary
 def rd(p):assert p>=65536,hex(p);return struct.unpack_from('<I',mem,p)[0]
 def wr(p,v):struct.pack_into('<I',mem,p,v)
 def string(p):return mem[p:mem.index(0,p)].decode()
 def wide(p):
  end=p
  while mem[end] or mem[end+1]:end+=2
  return mem[p:end].decode('utf-16le')
 textStart=65536+struct.unpack_from('<I',b,388)[0]
 textEnd=textStart+struct.unpack_from('<I',b,384)[0]
 dataStart=65536+struct.unpack_from('<I',b,428)[0]
 dataEnd=dataStart+struct.unpack_from('<I',b,424)[0]
 assert textEnd<=dataStart<dataEnd<=0xd0000
 for i in range(3):
  n,a,raw,p=struct.unpack_from('<4I',b,384+i*40);mem[65536+a:65536+a+min(n,raw)]=b[p:p+min(n,raw)]
 ordMap={v:k for k,v in ordinals().items()}


 imports={}
 for i in range(2):
  p=65536+struct.unpack_from('<I',b,256)[0]+20*i
  q=65536+rd(p+16)
  while rd(q):
   imports[q]=ordMap[rd(q)&65535] if rd(q)>>31 else string(rd(q)+65538);wr(q,q);q+=4
 r=[0]*16
 r[:4]=[0x10000c,0,0xe0008,1]
 r[13]=0xdfff0
 r[14]=0xf000ff00
 entry=struct.unpack_from('<I',b,152+28)[0]+struct.unpack_from('<I',b,152+16)[0]
 thumb=True
 requested=entry|int(thumb)
 pc=requested&~1
 assert pc%4==0
 r[4]=0x1234abcd
 assert rd(pc)==0xe1a0e00e
 if thumb:
  pc+=4+2*(rd(pc)&2047)
  assert rd(pc)&65535==0x4778
  pc+=4
  thumb=False
 else:
  pc+=4
  assert rd(pc)>>24==0xea
  pc+=8+4*(rd(pc)&0xffffff)
 assert pc==entry+36
 assert not thumb and rd(pc)==0xe24dd020

 z=lt=hi=False

 def signed(x):return I(x).value
 def fixed(v):return signed(v)/65536
 def ptr(p):
  assert 0x10000<=p<len(mem)
  return P(C.addressof(C.c_char.from_buffer(mem,p)))
 frames_done=0
 previous_swap=-1
 count=0
 calls=0
 negative=False
 cleanup=[]
 messages={}
 events={}
 levels=[]
 arrays={}
 light=21
 pending_up=None
 wndproc=0
 focus=[]
 shell=[]
 finished=False
 wave_queue=[]
 prepared=set()
 wave_clock=0
 wave_paused=False
 # A read-only development card, supplied by the caller. Never touch host paths.
 card={('\\sd card\\'+key.replace('/','\\')).lower():value for key,value in (files or {}).items()}
 handles={}
 def api(k):
  nonlocal wave_clock,wave_paused

  nonlocal previous_swap,frames_done,count,calls,light,pending_up,wndproc,finished
  a=r[:4]+[rd(r[13]+4*i) for i in range(8)]
  x,y,w,h=a[:4]
  if k in ('eglDestroySurface','eglDestroyContext','eglTerminate','DestroyWindow'):
   cleanup.append(k)
  if k=='GetModuleFileNameW':
   path='\\SD Card\\AUTORUN.EXE'
   data=(path+chr(0)).encode('utf-16le')
   assert x==0 and w>len(path)
   mem[y:y+len(data)]=data
   return len(path)
  if k=='CreateFileW':
   assert y==0x80000000 and a[4]==3 and frames_done==0
   data=card.get(wide(x).lower())
   if data is None:return 0xffffffff
   assert not handles
   handles[0x6754]=data
   return 0x6754
  if k=='ReadFile':
   assert frames_done==0 and dataStart<=y<=y+w<=dataEnd
   data=handles[x][:w]
   handles[x]=handles[x][len(data):]
   mem[y:y+len(data)]=data
   wr(h,len(data))
   return 1
  if k=='CloseHandle' and x in handles:
   del handles[x]
   return 1
  if k.startswith('waveOut'):
   if k=='waveOutOpen':
    assert rd(w)==65537 and rd(w+4)==11025 and rd(w+12)==0x80001
    wr(x,0x7654)
    return 0
   assert x==0x7654
   if k=='waveOutPrepareHeader':
    assert w==32 and rd(y+4)==512
    prepared.add(y)
    wr(y+16,2)
   elif k=='waveOutWrite':
    assert y in prepared and y not in wave_queue
    wave_queue.append(y)
    wr(y+16,18)
   elif k=='waveOutPause':wave_paused=True
   elif k=='waveOutRestart':wave_paused=False
   elif k=='waveOutReset':wave_queue.clear()
   elif k=='waveOutUnprepareHeader':prepared.remove(y)
   elif k=='waveOutClose':assert not prepared and not wave_queue
   else:raise ValueError(k)
   return 0
  if k=='eglSwapBuffers' and wave_queue and not wave_paused:
   wave_clock+=dt*11025
   while wave_queue and wave_clock>=512000:
    addr=wave_queue.pop(0)
    if audio is not None:audio(bytes(mem[rd(addr):rd(addr)+512]))
    wr(addr+16,3)
    wave_clock-=512000
  if k=='GetLastError':return 0
  if k=='RegisterClassW':
   wndproc=rd(x+4)
   assert textStart<=wndproc<textEnd
   return 1
  if k=='RegisterWindowMessageW':
   return messages.setdefault(wide(x),0xc000+len(messages))
  if k=='SendMessageW':
   assert x==0xffff and y==messages['SWITCHTOSHELL_MSG'] and w in (0,1) and not h
   assert finished and wndproc
   finished=False
   shell.append(w)
   # Deliver synchronous WM_KILLFOCUS / WM_SETFOCUS to the registered
   # window procedure before returning from this simulated shell visit.
   focus.extend((8,7))
   return 1
  if k=='CreateEventW':
   handle=0x200
   while handle in events:handle+=1
   events[handle]=wide(h) if h else ''
   return handle
  if k=='WaitForSingleObject':
   if x in events and notifications.get(frames_done)==events[x]:
    del notifications[frames_done];return 0
   return 258
  if k=='EventModify':
   assert x in events and y==3
   if events[x]=='BackLightChangeEvent':levels.append(light)
   return 1
  if k=='CloseHandle':events.pop(x,None);return 1
  if k=='RegOpenKeyExW':
   assert x==0x80000001 and wide(y)==r'ControlPanel\Backlight' and w==h==0
   wr(a[4],0x400);return 0
  if k=='RegQueryValueExW':
   assert x==0x400 and wide(y)=='OnLevel' and not w and rd(a[5])==4
   wr(h,4);wr(a[4],light);wr(a[5],4);return 0
  if k=='RegSetValueExW':
   assert x==0x400 and wide(y)=='OnLevel' and not w and h==a[5]==4
   light=rd(a[4]);assert light in (1,11,21,31)
   return 0
  if k=='RegCloseKey':assert x==0x400;return 0
  if k=='eglChooseConfig':wr(w,1);wr(a[4],1)
  if k=='GetTickCount':return 1000+dt*frames_done
  if k=='PeekMessageW':
   if frames_done==frames:wr(x+4,18);return 1
   if pending_up is not None:
    wr(x+4,257);wr(x+8,pending_up);pending_up=None;return 1
   if notifications.get(frames_done) in messages:
    wr(x+4,messages[notifications.pop(frames_done)]);wr(x+8,0);wr(x+12,0);return 1
   if changes.get(frames_done):
    key=changes[frames_done].pop(0)
    wr(x+4,256 if key>0 else 257);wr(x+8,abs(key));return 1
   if frames_done not in keys:return 0
   pending_up=keys.pop(frames_done)
   wr(x+4,256);wr(x+8,pending_up);return 1
  if k=='eglSwapBuffers':
   assert calls>0
   if instructions is not None:
    instructions(frames_done,step-previous_swap)
    previous_swap=step
   if observe is not None:observe(frames_done,rd)
   if callback is not None:
    raw=(C.c_ubyte*(320*240*3))()
    G.glReadPixels(0,0,320,240,6407,5121,raw)
    callback(frames_done,Image.frombytes('RGB',(320,240),bytes(raw)).transpose(Image.Transpose.FLIP_TOP_BOTTOM))
   frames_done+=1
   count+=calls
   calls=0
   return 1
  if not k.startswith('gl'):return 1
  if k in ('glDepthMask','glEnable','glDisable','glEnableClientState','glDisableClientState','glMatrixMode','glClear'):getattr(G,k)(x)
  elif k=='glViewport':
   assert (x,y,w,h)==(0,0,320,240)
   G.glViewport(x,y,w,h)
  elif k=='glFinish':G.glFinish();finished=True
  elif k in ('glLoadIdentity','glPushMatrix','glPopMatrix'):getattr(G,k)()
  elif k in ('glBindTexture','glBlendFunc'):getattr(G,k)(x,y)
  elif k=='glTexParameterx':G.glTexParameteri(x,y,w)
  elif k=='glTexImage2D':
   assert (a[2:8]==[6406,128,128,0,6406,5121] or
           (w==6407 and a[5:8]==[0,6407,33635] and h in (1,2,4,8,16,32,64,128,256)
            and (h==a[4] or (h,a[4])==(256,64))))
   assert dataStart<=a[8] and a[8]+h*a[4]*(2 if a[7]==33635 else 1)<=dataEnd
   if uploads is not None:uploads(frames_done,a[3]*a[4]*(2 if a[7]==33635 else 1))
   G.glTexImage2D(*a[:8],ptr(a[8]))
  elif k=='glColor4x':G.glColor4f(*[C.c_float(fixed(v)) for v in a[:4]])
  elif k in ('glOrthox','glFrustumx','glDepthRangex'):getattr(G,k[:-1])(*[C.c_double(fixed(v)) for v in a[:6 if k!='glDepthRangex' else 2]])
  elif k in ('glTranslatex','glRotatex','glClearColorx','glScalex'):
   fn={'glTranslatex':'glTranslatef','glRotatex':'glRotatef','glClearColorx':'glClearColor','glScalex':'glScalef'}[k]
   getattr(G,fn)(*[C.c_float(fixed(v)) for v in a[:3 if k in ('glTranslatex','glScalex') else 4]])
  elif k in ('glVertexPointer','glTexCoordPointer') and y==5132:
   # Desktop OpenGL has no GL_FIXED client arrays. Retain the converted
   # coordinates until glDrawElements has consumed the string batch.
   assert x==2 and w in (16,20) and dataStart<=h<dataEnd
   import numpy as np
   n=152 if w==16 else min(65536,(dataEnd-h+12)//20)
   coords=np.ndarray((n,2),dtype='<i4',buffer=mem,offset=h,strides=(w,4))
   values=coords.astype('f')/65536.0
   xy=(C.c_float*(2*n)).from_buffer(values)
   arrays[k]=xy
   getattr(G,k)(2,5126,0,xy)
  elif k=='glVertexPointer':
   assert (x,y,w) in ((3,5122,12),(3,5122,20),(2,5122,4),(2,5122,8)),(x,y,w,h,hex(r[14]))
   G.glVertexPointer(x,y,w,ptr(h))
  elif k=='glColorPointer':
   assert (x,y)==(4,5121) and w in (8,12,20)
   G.glColorPointer(x,y,w,ptr(h))
  elif k=='glDrawElements':
   if draw_stats is not None:draw_stats(frames_done,x,y)
   assert w==5123 and h+2*y<=dataEnd
   G.glDrawElements(x,y,w,ptr(h));calls+=1
  elif k=='glDrawArrays':
   assert (x,y,w)==(5,0,4)
   if draw_stats is not None:draw_stats(frames_done,x,w)
   G.glDrawArrays(x,y,w);calls+=1
  else:raise ValueError(k)
  assert G.glGetError()==0,k
  return 1
 for step in range(frames*24000+20000+(1200000 if files else 0)):
  if pc==0xf000ff04:
   if focus:
    r[:4]=[1,focus.pop(0),0,0]
    r[14]=pc
    pc=wndproc
   else:
    r[0]=1
    pc=r[14]=shell_return
   continue
  if pc==0xf000ff00:
   assert r[13]==0xdfff0 and r[4]==0x1234abcd and r[0]==0
   assert not handles
   if files is not None and not frames_done and expected:
    raise ValueError("No frames produced with the supplied card")
   assert frames_done==expected and cleanup==['eglDestroySurface','eglDestroyContext','eglTerminate','DestroyWindow']
   E.eglMakeCurrent(D,None,None,None)
   E.eglDestroyContext(D,ctx);E.eglDestroySurface(D,s);E.eglTerminate(D)
   assert not prepared and not wave_queue
   assert not events,events
   result=dict(frames=frames_done,draws=count,steps=step)
   if levels:result['brightness']=levels
   if shell:result['shell']=shell
   return result
  ins=rd(pc);r[15]=pc+8;pc+=4;c=ins>>28
  if not {4:negative,5:not negative,0:z,1:not z,8:hi,10:not lt,11:lt,12:not lt and not z,13:lt or z,14:True}[c]:continue
  if ins==0xe12fff1e:pc=r[14];continue
  if ins&0xfffffff==0x12fff1c:
   r[0]=api(imports[r[ins&15]]);pc=r[14]
   if focus:shell_return=pc;pc=0xf000ff04
   continue
  if ins>>25&7==5:
   if ins&0x1000000:r[14]=pc
   pc=r[15]+(signed(ins<<8)>>6);continue
  u=r[ins>>16&15];dst=ins>>12&15
  if ins&0x0ff00ff0==0x00d000d0:
   assert (ins&15)==1 and 65536<=u<len(mem)
   r[dst]=(mem[u] if mem[u]<128 else mem[u]-256)&0xffffffff
   r[ins>>16&15]=u+1
   continue
  if ins&0xe0000f0 in (0xb0,0xf0):
   off=((ins>>4)&240)+(ins&15) if ins&0x400000 else r[ins&15]
   assert ins&0x800000
   at=u+off if ins&0x1000000 else u
   assert 65536<=at<len(mem)-1 and at%2==0
   if ins&0x100000:r[dst]=struct.unpack_from('<h' if ins&64 else '<H',mem,at)[0]&0xffffffff
   else:struct.pack_into('<H',mem,at,r[dst]&65535)
   if not ins&0x1000000:r[ins>>16&15]=u+off
   continue
  if ins>>25&7==4:
   assert ins&0x1c00000==0x800000 and not ins&0x8000
   reg=ins>>16&15;assert not ins&(1<<reg)
   assert u%4==0
   for i in range(15):
    if ins&(1<<i):
     if ins&0x100000:r[i]=rd(u)
     else:wr(u,r[i])
     u+=4
   if ins&0x200000:r[reg]=u
   continue
  if ins>>26&3==1:
   off=((r[ins&15] << ((ins>>7)&31))&0xffffffff) if ins&0x2000000 else ins&4095;p=u+(off if ins&0x800000 else -off)
   if not ins&0x1000000:r[ins>>16&15],p=p,u
   if not 65536<=p<=len(mem)-(1 if ins&0x400000 else 4):raise ValueError(('address',hex(p),hex(pc-4),hex(ins)))
   if not ins&0x100000 and 65536<=p<dataStart:raise ValueError(('read-only',hex(p),hex(pc-4),hex(ins)))
   if ins&0x100000:r[dst]=mem[p] if ins&0x400000 else rd(p)
   elif ins&0x400000:mem[p]=r[dst]&255
   else:wr(p,r[dst])
   continue
  if ins&0x0fe000f0==0x00000090:
   r[ins>>16&15]=(r[ins&15]*r[ins>>8&15])&0xffffffff
   continue
  if ins&0x0fe000f0==0x00200090:
   r[ins>>16&15]=(r[ins&15]*r[ins>>8&15]+r[dst])&0xffffffff
   if ins&0x100000:
    # MLAS updates N and Z. Generated code only branches on MI or PL.
    z=r[ins>>16&15]==0;negative=bool(r[ins>>16&15]&0x80000000)
   continue
  assert pc>=65536
  assert ins>>26&3==0,hex(ins)
  if ins&0x2000000:
   shift=(ins>>8&15)*2;t=ins&255;v=((t>>shift)|(t<<(32-shift)))&0xffffffff
  else:
   if ins&0x10:
    # Register-specified logical shift left. ARM uses the low byte.
    assert not ins&0xe0 and not ins&0x100000
    v=(r[ins&15]<<(r[ins>>8&15]&255))&0xffffffff
   else:v=r[ins&15]>>(ins>>7&31) if ins&32 else (r[ins&15]<<(ins>>7&31))&0xffffffff
   if ins&64:
    assert not ins&32
    v=(signed(r[ins&15])>>(ins>>7&31))&0xffffffff
  op=ins>>21&15
  if op==10 or (op==2 and ins&0x100000):
   # CMP and SUBS share subtraction flags. N follows the wrapped sign.
   z=u==v;lt=signed(u)<signed(v);hi=u>v;negative=bool((u-v)&0x80000000)
   if op==10:continue
  elif op==11 or (op==4 and ins&0x100000):
   # CMN and ADDS share addition flags. HI requires carry and !Z.
   total=u+v
   z=(total&0xffffffff)==0;negative=bool(total&0x80000000)
   lt=signed(u)+signed(v)<0;hi=total>0xffffffff and not z
   if op==11:continue
  elif op==12 and ins&0x100000:
   z=(u|v)==0;negative=bool((u|v)&0x80000000)
  elif op==8:
   assert ins&0x100000 and (ins&0x2000000 or not (ins&0xff0))
   z=(u&v)==0;negative=bool((u&v)&0x80000000)
   continue
  r[dst]={14:u&~v,12:u|v,3:v-u,0:u&v,1:u^v,2:u-v,4:u+v,13:v,15:~v}[op]&0xffffffff
 raise RuntimeError('No exit')
