"""Assemble ARMv4T .text without an external cross compiler via LLVM C API."""
import ctypes as c,struct
P=c.c_void_p
S=c.c_char_p
I=c.c_int
L=c.CDLL('libLLVM-17.so')
def fn(name,ret,*args):
 f=getattr(L,'LLVM'+name);f.restype=ret;f.argtypes=args;return f
for suffix in ['TargetInfo','Target','TargetMC','AsmParser','AsmPrinter']:
 fn('InitializeARM'+suffix,None)()
def assemble(src,*,object_sink=None):
 triple=b'armv4t-none-eabi'
 target=P();err=S();out=P()
 if fn('GetTargetFromTriple',I,S,P,P)(triple,c.byref(target),c.byref(err)):raise ValueError(err.value)
 tm=fn('CreateTargetMachine',P,P,S,S,S,I,I,I)(target,triple,b'arm920t',b'',2,1,0)
 m=fn('ModuleCreateWithName',P,S)(b'arm_builder')
 fn('SetTarget',None,P,S)(m,triple)
 a=src.encode()
 fn('SetModuleInlineAsm2',None,P,S,c.c_size_t)(m,a,len(a))
 if fn('TargetMachineEmitToMemoryBuffer',I,P,P,I,P,P)(tm,m,1,c.byref(err),c.byref(out)):raise ValueError(err.value)
 b=c.string_at(fn('GetBufferStart',P,P)(out),fn('GetBufferSize',c.c_size_t,P)(out))
 fn('DisposeMemoryBuffer',None,P)(out)
 fn('DisposeModule',None,P)(m)
 fn('DisposeTargetMachine',None,P)(tm)
 if object_sink is not None:object_sink(b)
 pos=struct.unpack_from('<I',b,32)[0]
 def section(i):
  at=pos+40*i
  p,n=struct.unpack_from('<II',b,at+16);return b[p:p+n]
 names=section(struct.unpack_from('<H',b,50)[0])
 code=None
 for i in range(struct.unpack_from('<H',b,48)[0]):
  name=names[struct.unpack_from('<I',b,pos+40*i)[0]:].split(b'\0')[0]
  if name==b'.text':code=section(i)
  if name==b'.rel.text':raise ValueError('Unresolved relocation')
 if code is None:raise ValueError('Missing .text section')
 return code
