"""Reproducible SD ZIP + 32 MiB fixed FAT16 VHD for Windows CE homebrew.

One executable in the root. Optional single asset folder, up to 62 nonempty
8.3 files. Public functions use buffers only and never write physical media.
"""
from datetime import date
from io import BytesIO
import hashlib,re,struct,uuid,zipfile

SIZE=32*1024*1024
PARTITION=32*512
FAT=PARTITION+512
FAT_BYTES=64*512
ROOT=FAT+2*FAT_BYTES
DATA=ROOT+512*32
CLUSTER=2048
CAPACITY=(SIZE-DATA)//CLUSTER
EXE='AUTORUN.EXE'
DEFAULT_DATE=(1980,1,1,0,0,0)

def _check(ok):
    if not ok:raise ValueError('Invalid or inconsistent FAT16 image')

def _entries(exe,files,product):
    if not exe:raise ValueError('Empty executable')
    files={} if files is None else files
    if len(files)>62:raise ValueError('Too many files for one directory cluster')
    if files and not re.fullmatch('[A-Z0-9_-]{1,12}',product or ''):
        raise ValueError('Set an uppercase product directory (1 to 12 characters)')
    result={EXE:bytes(exe)}
    for name,payload in sorted(files.items()):
        if not re.fullmatch(r'[A-Z0-9_-]{1,8}(?:\.[A-Z0-9_-]{1,3})?',name) or not payload:
            raise ValueError('Expected nonempty asset with an uppercase 8.3 name')
        result[product+'/'+name]=bytes(payload)
    if sum((len(d)+CLUSTER-1)//CLUSTER for d in result.values())+bool(files)>CAPACITY:
        raise ValueError('FAT16 volume full')
    return result

def _checksum(alias):
    value=0
    for a in alias:value=(((value&1)<<7)+(value>>1)+a)&255
    return value

def _uid(disk):
    return uuid.uuid5(uuid.NAMESPACE_URL,hashlib.sha256(disk).hexdigest()).bytes

def build_sd(exe,files=None,*,product=None,dates=None,default_date=DEFAULT_DATE):
    """Return a ZIP for extraction at card root. Date keys are POSIX paths."""
    out=BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for path,raw in _entries(exe,files,product).items():
            info=zipfile.ZipInfo(path,tuple((dates or {}).get(path,default_date)))
            info.external_attr=0o100644<<16
            z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()

def build_vhd(exe,files=None,*,product=None,serial=1,creator=b'AT3D',stamp=(1980,1,1)):
    """Return a fixed 32 MiB VHD. Optional stamp is (year,month,day)."""
    entries=_entries(exe,files,product)
    day=date(*stamp)
    if not 1980<=day.year<=2107 or len(creator)!=4 or not 0<=serial<=0xffffffff:
        raise ValueError('Invalid volume metadata')
    encoded=((day.year-1980)<<9)|(day.month<<5)|day.day
    disk=bytearray(SIZE)
    disk[446:462]=struct.pack('<B3sB3sII',128,b'\x01\x01\0',6,b'\x07\x20\xff',32,65504)
    disk[510:512]=b'\x55\xaa'
    p=PARTITION
    disk[p:p+62]=struct.pack('<3s8sHBHBHHBHHHII3BI11s8s',b'\xeb\x3c\x90',b'MSDOS5.0',
        512,4,1,2,512,0,248,64,32,8,32,65504,128,0,41,serial,b'NO NAME    ',b'FAT16   ')
    disk[p+510:p+512]=b'\x55\xaa'
    def link(i,j):struct.pack_into('<H',disk,FAT+2*i,j)
    def entry(at,name,cluster,length=0):
        struct.pack_into('<11sBBB7HI',disk,at,name.ljust(11),32 if length else 16,0,0,
                         0,encoded,encoded,0,0,encoded,cluster,length)
    link(0,0xfff8);link(1,65535)
    cluster=2
    if len(entries)>1:
        link(2,65535);cluster=3
        directory=ROOT+32
        alias=product.encode('ascii').ljust(11)
        if len(product)>8:
            alias=alias[:6]+b'~1   '
            name=(product+'\0').encode('utf-16le').ljust(26,b'\xff')
            struct.pack_into('<B10sBBB12sH4s',disk,directory,65,name[:10],15,0,
                             _checksum(alias),name[10:22],0,name[22:])
            directory+=32
        entry(directory,alias,2)
        entry(DATA,b'.',2);entry(DATA+32,b'..',0)
    for j,(path,raw) in enumerate(entries.items()):
        base,_,ext=path.split('/')[-1].partition('.')
        count=(len(raw)+CLUSTER-1)//CLUSTER
        entry(DATA+32*(j+1) if j else ROOT,base.ljust(8).encode()+ext.encode(),cluster,len(raw))
        for i in range(count):link(cluster+i,cluster+i+1 if i<count-1 else 65535)
        pos=DATA+(cluster-2)*CLUSTER
        disk[pos:pos+len(raw)]=raw
        cluster+=count
    disk[FAT+FAT_BYTES:ROOT]=disk[FAT:FAT+FAT_BYTES]
    footer=bytearray(512)
    struct.pack_into('>8sIIQI4sI4sQQHBBII16s',footer,0,b'conectix',2,65536,2**64-1,0,
        creator,65536,b'Wi2k',SIZE,SIZE,963,4,17,2,0,_uid(disk))
    struct.pack_into('>I',footer,64,~sum(footer)&0xffffffff)
    disk.extend(footer)
    return bytes(disk)

def verify_vhd(vhd,sd=None):
    """Validate this writer's layout, identity and chains. Return path to bytes."""
    b=memoryview(vhd)
    _check(len(b)==SIZE+512 and b[SIZE:SIZE+8]==b'conectix')
    _check(b[510:512]==b'\x55\xaa' and b[PARTITION+510:PARTITION+512]==b'\x55\xaa')
    _check(struct.unpack_from('<II',b,454)==(32,65504))
    _check(struct.unpack_from('<HBHBHHBHHHII',b,PARTITION+11)==(512,4,1,2,512,0,248,64,32,8,32,65504))
    _check(struct.unpack_from('>Q',b,SIZE+48)[0]==SIZE)
    _check((sum(b[SIZE:SIZE+64])+sum(b[SIZE+68:])+struct.unpack_from('>I',b,SIZE+64)[0])&0xffffffff==0xffffffff)
    _check(b[SIZE+68:SIZE+84]==_uid(b[:SIZE]))
    _check(b[FAT:FAT+FAT_BYTES]==b[FAT+FAT_BYTES:ROOT] and b[FAT:FAT+4]==b'\xf8\xff\xff\xff')
    used=set()
    files={}
    def read(c):
        out=bytearray()
        while c<65528:
            _check(2<=c<CAPACITY+2 and c not in used)
            used.add(c)
            p=DATA+(c-2)*CLUSTER
            out.extend(b[p:p+CLUSTER])
            c=struct.unpack_from('<H',b,FAT+c*2)[0]
        return bytes(out)
    def directory(data,path=''):
        long_name=None
        for offset in range(0,len(data),32):
            e=data[offset:offset+32]
            if not e[0]:break
            if e[11]==15:
                _check(long_name is None and e[0]==65)
                long_name=e
                continue
            if e[:1]==b'.':continue
            k=(e[:8].decode('ascii').strip()+'.'+e[8:11].decode('ascii').strip()).rstrip('.')
            if long_name is not None:
                l=long_name
                _check(_checksum(e[:11])==l[13])
                k=(l[1:11]+l[14:26]+l[28:32]).decode('utf-16le').split('\0')[0]
                long_name=None
            _check(k and '/' not in k and chr(92) not in k and path+k not in files)
            first,size=struct.unpack_from('<HI',e,26)
            payload=read(first)
            if e[11]&16:
                _check(not path and not size and len(payload)==CLUSTER)
                directory(payload,k+'/')
            else:
                _check(len(payload)-CLUSTER<size<=len(payload) and size)
                files[path+k]=payload[:size]
        _check(long_name is None)
    directory(bytes(b[ROOT:DATA]))
    _check(EXE in files and len(used)==sum(v!=0 for v, in struct.iter_unpack('<H',b[FAT+4:FAT+FAT_BYTES])))
    if sd is not None:
        with zipfile.ZipFile(BytesIO(sd)) as z:
            _check(sorted(files)==sorted(z.namelist()))
            for name,d in files.items():
                _check(z.getinfo(name).file_size==len(d) and z.read(name)==d)
    return files

def free_bytes(vhd):
    """Read the remaining allocatable space after a successful verification."""
    return CLUSTER*sum(v==0 for v, in struct.iter_unpack('<H',vhd[FAT+4:FAT+4+CAPACITY*2]))
