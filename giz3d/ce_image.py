"""Small fixed-base PE32 linker for ARM/Thumb Windows CE applications.
The generator is replayed with each candidate data address. No inferred pointer
patches or run-time relocations. All file offsets are derived from the payloads.
"""
import struct
from .compact_api import compact
PAGE=4096
FILE=512
def align(x,n):return (x+n-1)&-n
def words(*v):return struct.pack('<%dI'%len(v),*v)

class Image:
 def __init__(self,base,data_rva,ordinals):
  self.base=base
  self.data_rva=data_rva
  self.start=base+data_rva
  self.data=bytearray()
  self.lines=[]
  self.ordinals=ordinals
  self.calls={}
 def add(self,b):
  self.data.extend(bytes(-len(self.data)%4))
  address=self.start+len(self.data)
  self.data.extend(b)
  return address
 def store(self,p,*v):
  off=p-self.start
  if off<0 or off+4*len(v)>len(self.data):raise ValueError('write outside .data')
  struct.pack_into('<%dI'%len(v),self.data,off,*v)
 def emit(self,s):self.lines.extend(s.splitlines())
 def pool(self):
  name='pool'+str(len(self.lines))
  self.emit(f' b {name}\n .ltorg\n{name}:')
 def branch(self,name,tail=False):
  # ARM BL relative to PC + 8. LLVM emits R_ARM_CALL for a symbolic BL,
  # even to a local label. The difference of same-section labels is absolute.
  self.calls[name]=self.calls.get(name,0)+1
  if tail:self.emit(f' b .Lapi_{name}')
  else:self.emit(f' .word 0xeb000000 | (((.Lapi_{name} - . - 8) >> 2) & 0xffffff) @ bl {name}')
 def call(self,name,*args,check=False):
  if name=='glColor4x' and args==(65536,)*4 and not check:
   self.calls[name]=self.calls.get(name,0)+1
   self.emit(' .word 0xeb000000 | (((.Lwhite - . - 8) >> 2) & 0xffffff) @ opaque white')
   return
  self.emit(' @ '+name)
  for i,a in enumerate(args):
   reg='r'+str(i) if i<4 else 'r12'
   if isinstance(a,str):
    if reg!=a:self.emit(f' mov {reg},{a}')
   elif i>=4 and a in args[:4]:reg='r'+str(args[:4].index(a))
   elif i>4 and a==args[i-1]:pass  # r12 still holds this stack argument
   else:self.emit(f' ldr {reg}, ={a&0xffffffff}')
   if i>=4:self.emit(f' str {reg},[sp,#{4*(i-4)}]')
  self.branch(name)
  if check:self.emit(' cmp r0,#0\n beq fail')
 def bind(self):
  groups=[(dll,[k for k in self.calls if k.startswith(('egl','gl'))==gl]) for dll,gl in [('COREDLL.dll',False),('libGLES_CM.dll',True)]]
  groups=[(d,g) for d,g in groups if g]
  if not groups:return {}
  length=4*sum(len(g)+1 for d,g in groups)
  iat=self.add(bytes(length))
  size=20*(len(groups)+1)
  desc=self.add(bytes(size))
  pos=iat
  for dll,group in groups:
   ptrs=[]
   for k in group:
    if dll=='COREDLL.dll':
     ordinal=self.ordinals[k]
     if not 0<ordinal<65536:raise ValueError('Invalid CE import ordinal')
     ptrs.append(0x80000000|ordinal)
    else:ptrs.append(self.add(b'\0\0'+k.encode()+b'\0')-self.base)
   lookup=self.add(words(*ptrs,0))
   self.store(pos,*ptrs,0)
   self.store(desc,lookup-self.base,0,0,self.add(dll.encode()+b'\0')-self.base,pos-self.base)
   desc+=20
   for name in group:
    if name=='glColor4x':self.emit('.Lwhite:\n mov r0,#65536\n mov r1,r0\n mov r2,r0\n mov r3,r0')
    self.emit(f'.Lapi_{name}:\n ldr r12, ={pos}\n ldr r12,[r12]\n bx r12')
    pos+=4
   pos+=4
   self.emit(' .ltorg')
  return {1:(desc-size+20-self.base,size),12:(iat-self.base,length)}
 def finish(self,code,dirs,limit,resource=None):
  # ARM Windows CE startup function table entry.
  pdata=words(self.base+PAGE,0x40000100)
  if resource is not None:
   rva=self.data_rva+align(len(self.data),4)
   chunk=resource(rva)
   address=self.add(chunk)
   if address-self.base!=rva:raise ValueError('Misaligned resource')
   dirs[2]=(rva,len(chunk))
  if not self.data:self.add(bytes(4))
  virtual=self.bank.virtual if getattr(self,'bank',None) else len(self.data)
  prva=align(self.data_rva+virtual,PAGE)
  sections=[('.text',code,PAGE,0x60000020),('.data',self.data,self.data_rva,0xc0000040),('.pdata',pdata,prva,0x40000040)]
  dirs[3]=(prva,len(pdata))
  size=prva+PAGE
  if self.base+size>limit:
   raise ValueError(f'PE ends at {self.base+size:#x}, exceeds target memory boundary {limit:#x}')
  hdr=bytearray(FILE);hdr[:2]=b'MZ';hdr[60:64]=words(128);hdr[128:132]=b'PE\0\0'
  struct.pack_into('<HHIIIHH',hdr,132,0x1c2,len(sections),0,0,0,224,0x10f)
  o=152;ts=align(len(code),FILE);ds=align(len(self.data),FILE)
  struct.pack_into('<HBB9I6H4I2H6I',hdr,o,267,7,0,ts,ds+FILE,0,PAGE,PAGE,self.data_rva,self.base,PAGE,FILE,4,0,0,0,4,20,0,size,FILE,0,9,0,65536,4096,1048576,4096,0,16)
  for ix,pair in dirs.items():struct.pack_into('<II',hdr,o+96+8*ix,*pair)
  report=dict(base=self.base,end=self.base+size,limit=limit,import_count=len(self.calls),call_sites=sum(self.calls.values()))
  for j,(name,section,rva,flags) in enumerate(sections):
   raw=align(len(section),FILE)
   extent=virtual if name=='.data' else len(section)
   report[name]=dict(rva=rva,size=len(section),raw=raw,offset=len(hdr))
   struct.pack_into('<8s6I2HI',hdr,o+224+40*j,name.encode(),extent,rva,raw,len(hdr),0,0,0,0,flags)
   hdr.extend(section.ljust(raw,b'\0'))
  if virtual>len(self.data):
   report['.data']['virtual']=virtual
   struct.pack_into('<I',hdr,o+12,virtual-ds)
  return hdr,report

def link(generate,ordinals,*,base=0x10000,limit,stress=0,resource=None):
 """Replay generate(image) at each layout pass. Pass a resource(rva) callback
 to provide a PE resource directory or leave it out for a bare image.
 The caller owns entry code, stack discipline, API ordinals and memory limit.
 """
 if base<0 or base%65536 or limit>2**32:raise ValueError('Invalid address range')
 # The virtual address of .data can affect literal pool size. Increase
 # monotonically until the whole final text fits, accounting for page alignment.
 if stress<0 or stress%4:raise ValueError('unaligned test payload')
 rva=2*PAGE
 history=[]
 asset_offset=16384
 while base+rva<limit:
  ctx=Image(base,rva,ordinals)
  ctx.asset_offset=asset_offset
  metadata=generate(ctx)
  if stress:ctx.emit(f' .space {stress},0')
  dirs=ctx.bind()
  source='\n'.join(ctx.lines)+'\n'
  from .armv4t import assemble
  source=compact(source)
  code=assemble(source)
  if len(code)>=1<<25:raise ValueError('ARM branch range exceeded')
  history.append((rva,len(code)))
  needed=align(PAGE+len(code),PAGE)
  if needed<=rva:
   if getattr(ctx,'bank',None):
    end=align(len(ctx.data),4)
    if resource:end+=len(resource(rva+end))
    required=align(align(end,FILE)+ctx.bank.prefix,FILE)
    if required>asset_offset:
     asset_offset=required
     continue
   image,report=ctx.finish(code,dirs,limit,resource)
   report['passes']=history
   return image,report,source,metadata
  rva=needed
 raise ValueError('Code exceeds the target memory boundary')

def version_resource(rva,version,strings,*,flags=0):
 """Return a single US English, Unicode PE version directory.

 version is (major, minor, build, revision). Strings and flags are supplied
 by the application. File and product versions share the same fixed fields.
 """
 if len(version)!=4 or any(type(v)!=int or not 0<=v<=65535 for v in version):
  raise ValueError('Expected four unsigned 16-bit integers')
 if not 0<=flags<=63:raise ValueError('Invalid version flags')
 if any(not isinstance(s,str) or chr(0) in s for kv in strings.items() for s in kv):
  raise ValueError('Invalid version metadata')
 a,b,c,d=version
 major=(a<<16)|b
 minor=(c<<16)|d
 def pad(b):return b+bytes(-len(b)%4)
 def wide(s):return (s+'\0').encode('utf-16le')
 def block(name,value=b'',children=(),text=True):
  body=pad(bytes(6)+wide(name))+value
  for child in children:body=pad(body)+child
  return struct.pack('<3H',len(body),len(value)//(2 if text else 1),int(text))+body[6:]
 table=block('040904b0',children=[block(k,wide(v)) for k,v in strings.items()])
 translation=block('Translation',struct.pack('<HH',1033,1200),text=False)
 fixed=struct.pack('<13I',0xfeef04bd,0x10000,major,minor,major,minor,63,flags,0x50004,1,0,0,0)
 payload=block('VS_VERSION_INFO',fixed,[block('StringFileInfo',children=[table]),block('VarFileInfo',children=[translation])],False)
 def node(key,child):return struct.pack('<IIHHHHII',0,0,0,0,0,1,key,child)
 return node(16,0x80000018)+node(1,0x80000030)+node(1033,72)+struct.pack('<IIII',rva+88,len(payload),1200,0)+payload
