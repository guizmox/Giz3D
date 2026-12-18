"""WART3.00 packages with independent, little-endian 128 KiB RefPack blocks."""
import struct
import zlib
import zipfile
from pathlib import Path
CHUNK=131072
def require(ok):
    if not ok:
        raise ValueError("Invalid WART3.00 record or compressed stream")


def block(data):
    """RefPack-style commands, independent dictionary for each 128 KiB block."""
    out = bytearray()
    i = 0
    while i < len(data):
        c = data[i]
        i += 1
        if c >= 224:
            literals = (c - 223) * 4 if c < 252 else c & 3
            length = 0
        elif c >= 192:
            require(i+3 <= len(data))
            literals = c & 3
            length = ((c & 12) << 6) + data[i+2] + 5
            distance = ((c & 16) << 12) + data[i]*256 + data[i+1] + 1
            i += 3
        elif c >= 128:
            require(i+2 <= len(data))
            literals = data[i] >> 6
            length = (c & 63) + 4
            distance = (data[i] & 63)*256 + data[i+1] + 1
            i += 2
        else:
            require(i+1 <= len(data))
            literals = c & 3
            length = ((c & 28) >> 2) + 3
            distance = ((c & 96) << 3) + data[i] + 1
            i += 1
        require(i+literals <= len(data))
        out.extend(data[i:i+literals])
        i += literals
        if length:
            start = len(out) - distance
            require(start >= 0)
            pattern = out[start:start+length]
            out.extend((pattern * ((length+distance-1)//distance))[:length])
        require(len(out) <= 131072)
        if c >= 252:
            require(i == len(data))
            return out
    raise ValueError("Missing end marker")


def records(data,*,check_crc=False):
    require(len(data)>=24)
    require(data[:8] == b'WART3.00')
    count, table, names, dirs = struct.unpack_from('<4I', data, 8)
    require(24+24*count <= table and table+dirs+names == len(data))
    for index in range(count):
        pos, packed, size, tag, file_id, dir_id = struct.unpack_from('<6I', data, 24+24*index)
        require(dir_id < dirs and file_id < names)
        folder = data[table+dir_id:data.index(0, table+dir_id, table+dirs)]
        offset = table+dirs+file_id
        path = (folder + data[offset:data.index(0, offset)]).decode('ascii')
        end = pos + (packed or size)
        require(24+24*count <= pos <= end <= table and size <= 64*1024*1024)
        if packed:
            result = bytearray()
            while pos < end:
                require(pos+4 <= end)
                length, = struct.unpack_from('<I', data, pos)
                pos += 4
                require(pos+length <= end)
                result.extend(block(data[pos:pos+length]))
                require(len(result) <= size)
                pos += length
        else:
            result = data[pos:end]
        require(len(result) == size)
        if check_crc: require(tag==(zlib.crc32(result)^0xffffffff))
        yield index, path, packed, result


def archives(source):
    if source.suffix.lower() == '.hog':
        yield source.name, source.read_bytes()
    else:
        with zipfile.ZipFile(source) as z:
            for item in z.infolist():
                if item.filename.lower().endswith('.hog'):
                    require(item.file_size <= 256*1024*1024)
                    yield Path(item.filename).name, z.read(item)


def encode(src):
 require(len(src)<=CHUNK)
 src=bytes(src)
 out=bytearray();last={};i=start=0;n=len(src)
 def literals(p,end):
  while p+4<=end:
   size=min(112,(end-p)&~3)
   out.append(223+size//4);out.extend(src[p:p+size]);p+=size
  return p
 while i+5<=n:
  key=src[i:i+5];j=last.get(key);last[key]=i
  if j is None:i+=1;continue
  l=5
  while l<min(1028,n-i) and src[j+l]==src[i+l]:l+=1
  start=literals(start,i);k=i-start;dist=i-j-1
  if dist<1024 and l<=10:out.extend((k+((l-3)<<2)+((dist>>8)<<5),dist&255))
  elif dist<16384 and l<=67:out.extend((128+l-4,(k<<6)+(dist>>8),dist&255))
  else:out.extend((192+k+((l-5)>>8)*4+(dist>>16)*16,(dist>>8)&255,dist&255,(l-5)&255))
  out.extend(src[start:i]);i+=l;start=i
 start=literals(start,n)
 out.append(252+n-start);out.extend(src[start:])
 return struct.pack('<I',len(out))+out

def pack(files,*,compress=()):
 """Pack flat ASCII asset names in supplied order. Lowercase on disk.
 Only explicitly selected names are compressed. Verify payload and CRC.
 """
 compress=set(compress)
 ns=list(files)
 if not compress.issubset(ns):raise ValueError('Unknown compression target')
 if len(set(name.lower() for name in ns))!=len(ns):raise ValueError('Duplicate asset')
 a=bytearray(24+24*len(ns));strings=bytearray()
 for i,name in enumerate(ns):
  if not name or not name.isascii() or name.strip(' .')!=name or any(
      c in name for c in ('/',chr(92),':',chr(0))):
   raise ValueError('Invalid flat asset name')
  d=bytes(files[name])
  if len(d)>64*1024*1024:raise ValueError('Asset exceeds 64 MiB')
  payload=d
  if name in compress and d:
   payload=b''.join(encode(d[p:p+CHUNK]) for p in range(0,len(d),CHUNK))
  struct.pack_into('<6I',a,24+i*24,len(a),len(payload) if payload is not d else 0,
                   len(d),zlib.crc32(d)^0xffffffff,len(strings),0)
  a.extend(payload);strings.extend(name.lower().encode('ascii')+bytes(1))
 struct.pack_into('<8s4I',a,0,b'WART3.00',len(ns),len(a),len(strings),1)
 a.extend(bytes(1)+strings)
 result=bytes(a)
 for i,k,p,d in records(result,check_crc=True):
  require(ns[i].lower()==k and d==files[ns[i]])
 return result
