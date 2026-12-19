"""WART3.00 asset storage. The PE reserves a zero-filled tail for one boot read."""
import struct
from .wart3 import pack
from .discovery import DataFiles


def asset(image,kind,data):
    bank=getattr(image,'bank',None)
    return image.add(data) if bank is None else bank.add(kind,data)


class Bank:
    def __init__(self,image,product,name):
        self.product,self.name=product,name
        self.base=image.start+image.asset_offset
        self.entries={}
        self.length=0
        self.shared={}

    def add(self,kind,data):
        address=self.base+self.length
        raw=bytes(data)+bytes(-len(data)%4)
        # Immutable repeated tables only. Each mutable body owns its vertex data.
        if kind in ('pose.bin','shell.idx','model.idx','lights.vtx','lights.idx'):
            key=(kind,raw)
            if key in self.shared:
                return self.shared[key]
            self.shared[key]=address
        self.entries[f'{len(self.entries):04d}_{kind}']=raw
        self.length+=len(raw)
        return address

    def loader(self,image):
        # Record offsets are contiguous and word aligned. Keep the WART header
        # immediately before the first record and strings just beyond the last.
        self.data=pack(self.entries)
        self.prefix=24+24*len(self.entries)
        address=self.base-self.prefix
        end=address+len(self.data)
        self.virtual=end-image.start
        c,e=image.call,image.emit
        files=DataFiles(image,c,self.product,self.name,prefix=self.data[:48])
        count=image.add(bytes(4))
        e('loadAssets:')
        files.discover('badAssets')
        files.open(files.path(self.name))
        e(""" cmn r0,#1
 beq badAssets
 cmp r0,#0
 beq badAssets
 mov r9,r0""")
        c('ReadFile','r9',address,len(self.data),count,0)
        e(' mov r10,r0')
        c('CloseHandle','r9')
        # Check both sums over the ordered payload before using any offsets.
        a=b=0
        for word, in struct.iter_unpack('<I',self.data[self.prefix:self.prefix+self.length]):
            a=(a+word)&0xffffffff
            b=(b+a)&0xffffffff
        e(f""" cmp r10,#0
 beq badAssets
 ldr r0, ={count}
 ldr r0,[r0]
 ldr r1, ={len(self.data)}
 cmp r0,r1
 bne badAssets
 ldr r0, ={self.base}
 ldr r1, ={self.base+self.length}
 mov r2,#0
 mov r3,#0
assetCheck:
 ldr r12,[r0],#4
 add r2,r2,r12
 add r3,r3,r2
 cmp r0,r1
 blt assetCheck
 ldr r0, ={a}
 cmp r2,r0
 bne badAssets
 ldr r0, ={b}
 cmp r3,r0
 beq assetsReady
badAssets:
 b shutdown""")
        image.pool()
        return {self.name:self.data}
