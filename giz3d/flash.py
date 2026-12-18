"""Small alternating records on the WinCE internal Flash Disk.

The caller supplies payload semantics. The little-endian wire format is a
4-byte identifier, N payload bytes, generation, reserved zero and FNV-1a.
A and B use odd and even generations, excluding 0 and 0xffffffff. The live
area is N payload bytes followed by a generation initialized to zero.
A checksum detects accidental damage. It does not authenticate a record.

Use FlashPair('Gallery', b'CAM1', 8, product_code='GZGA200041') for a GCR
title. The product code and short title form both the folder name and the
file prefix. Omit product_code only to address an older 8.3 name scheme.
startup() imports an optional legacy pair without modifying either source.
"""
from dataclasses import dataclass,replace
import re
import struct

MOUNT=r'\Flash Disk'
PARENT=MOUNT+r'\MyGames'


def fnv1a(data):
    h=2166136261
    for b in data:
        h=((h^b)*16777619)&0xffffffff
    return h


@dataclass(frozen=True)
class FlashPair:
    title: str
    magic: bytes
    payload_size: int
    stem: str = 'SAVE'
    namespace: str = 'save'
    suffix: str = ''
    dir_namespace: str = ''
    product_code: str = ''

    def __post_init__(self):
        if (not self.title or self.title!=self.title.strip() or self.title.endswith('.')
            or any(c in self.title for c in r'\/:*?"<>|') or any(ord(c)<32 for c in self.title)):
            raise ValueError('title must be one directory name')
        if not re.fullmatch('[A-Za-z0-9_-]{1,7}',self.stem):
            raise ValueError('expected a filename stem of 1 to 7 plain characters')
        if self.product_code and not re.fullmatch('[A-Z0-9]{10}',self.product_code):
            raise ValueError('expected a ten-character uppercase product code')
        if len(self.paths[0].encode('utf-16le'))>=2*260:
            raise ValueError('path too long')
        if not isinstance(self.magic,bytes) or len(self.magic)!=4:
            raise ValueError('expected a four-byte format tag')
        if (not isinstance(self.payload_size,int) or self.payload_size%4
            or not 4<=self.payload_size<=240):
            raise ValueError('payload must be word-aligned, 4 to 240 bytes')
        if not all(re.fullmatch(r'[A-Za-z_]\w*',s) for s in (self.symbol('Read'),self.directory('Check'))):
            raise ValueError('invalid label')

    @property
    def size(self):
        return self.payload_size+16

    @property
    def product_title(self):
        return (self.product_code+' ' if self.product_code else '')+self.title

    @property
    def root(self):
        return PARENT+'\\'+self.product_title

    @property
    def paths(self):
        # GCR 6.1.1 and 6.2. The old 8.3 stem is for pre-GCR data only.
        stem=self.product_title+' ' if self.product_code else self.stem
        return tuple(self.root+'\\'+stem+k+'.DAT' for k in ('A','B'))

    def symbol(self,name):
        return self.namespace+name+self.suffix

    def directory(self,name):
        return (self.dir_namespace or self.namespace+'Dir')+name+self.suffix

    def encode(self,payload,generation):
        """Host-side record builder for migration and recovery tests."""
        if len(payload)!=self.payload_size or not 1<=generation<=0xfffffffe:
            raise ValueError('invalid payload or generation')
        raw=self.magic+bytes(payload)+struct.pack('<II',generation,0)
        return raw+struct.pack('<I',fnv1a(raw))

    def latest(self,a,b,valid=None):
        """Select (generation, payload) from raw A/B bytes or return None."""
        best=None
        for parity,raw in ((1,a),(0,b)):
            if not raw or len(raw)!=self.size or raw[:4]!=self.magic:continue
            gen,zero,chk=struct.unpack_from('<III',raw,len(raw)-12)
            if zero or gen in (0,0xffffffff) or (gen&1)!=parity or fnv1a(raw[:-4])!=chk:continue
            if best and (gen-best[0])&0xffffffff>=0x80000000:continue
            payload=bytes(raw[4:-12])
            if valid is None or valid(payload):best=gen,payload
        return best

    def _copy(self,src,dst,label):
        return f''' ldr r0, ={src}
 ldr r1, ={dst}
 mov r2,#{self.payload_size+4}
{label}:
 ldr r3,[r0],#4
 str r3,[r1],#4
 subs r2,r2,#4
 bne {label}'''

    def _checksum(self,buf,label):
        return f''' ldr r0, ={buf}
 mov r1,#{self.size-4}
 ldr r2, =2166136261
 ldr r3, =16777619
{label}:
 ldrb r12,[r0],#1
 eor r2,r2,r12
 mul r2,r3,r2
 subs r1,r1,#1
 bne {label}'''

    def _check(self,state,live,count):
        if any(v%4 or not 0<=v<=0xffffffff for v in (state,live,count)) or count>4092:
            raise ValueError('unaligned address or invalid length slot')
        if live<=state+count<live+self.payload_size+4:
            raise ValueError('length slot overlaps live data')

    def load(self,emit,call,add,path,state,live,count,validate=None,*,legacy=None,io_error=None):
        """Emit both reads. validate(reject) returns ARM with the payload in r10.

        r8 points to state. r9 is the slot index, plus 2 while importing
        legacy data. Preserve both in the validator. Branch to reject
        for invalid data. r0-r3,r10-r12,lr are scratch.
        With io_error, finish both reads but latch any API failure distinct
        from a missing file. Never confuse an inaccessible profile with a
        new one. Legacy slots are never opened for writing.
        """
        self._check(state,live,count)
        label=self.symbol
        skip=label('Next')
        check=label('Validate')
        first,second=self.paths
        buf=add(bytes(self.size+4))
        if legacy:
            if (self.magic,self.payload_size)!=(legacy.magic,legacy.payload_size) or self.paths==legacy.paths:
                raise ValueError('migration requires the same format in a different location')
        if io_error is not None:
            emit(f' ldr r1, ={io_error}\n mov r0,#0\n str r0,[r1]')
        emit(f''' mov r9,#1
{label('Read')}:
 cmp r9,#1
 ldreq r0, ={path(first)}
 ldrne r0, ={path(second)}''')
        if legacy:
            emit(f''' cmp r9,#3
 ldreq r0, ={path(legacy.paths[0])}
 cmp r9,#2
 ldreq r0, ={path(legacy.paths[1])}''')
        if io_error is not None:emit(' mov r11,r0')
        call('CreateFileW','r0',0x80000000,1,0,3,128,0)
        fault=label('ReadFault')
        if io_error is not None:
            emit(f' cmn r0,#1\n bne {label("Opened")}')
            call('GetLastError')
            # Some CE shims do not set last error. Check attributes as a
            # second guard in this case. First creation also uses CREATE_NEW.
            emit(f''' cmp r0,#2
 cmpne r0,#3
 beq {skip}
 cmp r0,#0
 bne {fault}''')
            call('GetFileAttributesW','r11')
            emit(f''' cmn r0,#1
 beq {skip}
{fault}:
 ldr r1, ={io_error}
 mov r0,#1
 str r0,[r1]
 b {skip}
{label("Opened")}:
 mov r10,r0''')
        else:
            emit(f' cmn r0,#1\n beq {skip}\n mov r10,r0')
        call('ReadFile','r10',buf,self.size+1,state+count,0)
        emit(' mov r11,r0')
        call('CloseHandle','r10')
        emit(f''' cmp r0,#0
 cmpne r11,#0
 beq {fault if io_error is not None else skip}
 ldr r0,[r8,#{count}]
 cmp r0,#{self.size}
 bne {skip}
 ldr r10, ={buf}
 ldr r0,[r10],#4
 ldr r1, ={int.from_bytes(self.magic,'little')}
 cmp r0,r1
 bne {skip}
{self._checksum(buf,label('ReadHash'))}
 ldr r3,[r0]
 cmp r2,r3
 bne {skip}
 ldr r1,[r10,#{self.payload_size+4}]
 cmp r1,#0
 bne {skip}
 ldr r1,[r10,#{self.payload_size}]
 cmp r1,#0
 beq {skip}
 cmn r1,#1
 beq {skip}
 eor r0,r1,r9
 tst r0,#1
 bne {skip}
 ldr r0, ={live}
 ldr r0,[r0,#{self.payload_size}]
 cmp r0,#0
 beq {check}
 sub r1,r1,r0
 cmp r1,#0
 ble {skip}
{check}:
{validate(skip) if validate else ''}
{self._copy(buf+4,live,label('LoadCopy'))}
{skip}:
 tst r9,#1
 subne r9,r9,#1
 bne {label('Read')}''')
        if legacy:
            emit(f''' cmp r9,#0
 ldreq r0, ={live}
 ldreq r0,[r0,#{self.payload_size}]
 cmpeq r0,#0
 moveq r9,#3
 beq {label("Read")}''')

    def startup(self,emit,call,add,path,state,live,count,validate=None,*,legacy=None,failure,ready):
        """Read both slots, optionally migrate and create once on first boot.

        Emit once per pair before the application's main loop. The live
        payload may contain defaults but its generation must start at zero.
        A read error or a failed initial write branches to failure. The UI
        can then choose to exit or branch to ready with saving disabled.
        Pass require_session=True to subsequent save() calls. Generation
        zero means RAM-only until the next process start.
        """
        fail=self.symbol('SessionFailed')
        fault=add(bytes(4))
        self.load(emit,call,add,path,state,live,count,validate,legacy=legacy,io_error=fault)
        emit(f''' ldr r0, ={fault}
 ldr r0,[r0]
 cmp r0,#0
 bne {fail}
 cmp r9,#0
 bne {self.symbol("Initialize")}
 ldr r0, ={live}
 ldr r1,[r0,#{self.payload_size}]
 cmp r1,#0
 bne {ready}
{self.symbol("Initialize")}:''')
        # New or migrated payload. Restart generation at 1 (A) or 2 (B)
        # when A already exists, e.g. after a torn first-ever write.
        call('GetFileAttributesW',path(self.paths[0]))
        emit(f''' cmn r0,#1
 moveq r1,#0
 movne r1,#1
 ldr r0, ={live}
 str r1,[r0,#{self.payload_size}]''')
        initial=replace(self,namespace=self.namespace+'Init',dir_namespace=self.directory('Init'))
        initial.save(emit,call,add,path,state,live,count,create_new=True)
        emit(f''' cmp r0,#0
 bne {ready}
{fail}:
 ldr r0, ={live}
 mov r1,#0
 str r1,[r0,#{self.payload_size}]
 b {failure}
{ready}:''')

    def save(self,emit,call,add,path,state,live,count,*,create_new=False,require_session=False):
        """Emit one save. r0 is 1 only after full write, flush and close.

        For sessions opened by startup() pass require_session=True, so a
        player who chose RAM-only will issue no further filesystem calls.
        """
        self._check(state,live,count)
        fail=self.symbol('Failed')
        ok=self.symbol('Stored')
        first,second=self.paths
        if require_session:
            emit(f' ldr r0, ={live}\n ldr r0,[r0,#{self.payload_size}]\n cmp r0,#0\n beq {fail}')
        # The mount must exist. Never create it or fall back to a card.
        for i,folder in enumerate((MOUNT,PARENT,self.root)):
            check=self.directory('Check')+'_'+str(i)
            done=self.directory('Done')+'_'+str(i)
            addr=path(folder)
            call('GetFileAttributesW',addr)
            emit(' cmn r0,#1')
            if not i:
                emit(f' beq {fail}')
            else:
                emit(f' bne {check}')
                call('CreateDirectoryW',addr,0)
                emit(f' cmp r0,#0\n beq {fail}\n b {done}\n{check}:')
            emit(f' tst r0,#16\n beq {fail}\n{done}:')
        buf=add(self.magic+bytes(self.size-4))
        emit(f'''{self._copy(live,buf+4,self.symbol('SaveCopy'))}
 ldr r11, ={buf}
 ldr r10,[r11,#{self.payload_size+4}]
 add r10,r10,#1
 cmn r10,#1
 moveq r10,#1
 str r10,[r11,#{self.payload_size+4}]
{self._checksum(buf,self.symbol('WriteHash'))}
 str r2,[r0]
 tst r10,#1
 ldrne r0, ={path(first)}
 ldreq r0, ={path(second)}''')
        call('CreateFileW','r0',0x40000000,0,0,1 if create_new else 2,128,0)
        emit(f' cmn r0,#1\n beq {fail}\n mov r9,r0')
        call('WriteFile','r9',buf,self.size,state+count,0)
        emit(' mov r11,r0')
        call('FlushFileBuffers','r9')
        emit(' cmp r0,#0\n moveq r11,#0')
        call('CloseHandle','r9')
        emit(f''' cmp r0,#0
 cmpne r11,#0
 beq {fail}
 ldr r0,[r8,#{count}]
 cmp r0,#{self.size}
 bne {fail}
 ldr r0, ={live}
 str r10,[r0,#{self.payload_size}]
 mov r0,#1
 b {ok}
{fail}:
 mov r0,#0
{ok}:''')
