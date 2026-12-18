"""Generate and validate ARM code for an independent two-entry bank."""
import ctypes,struct,unittest
from .ce_image import Image
from .wart3 import pack,CHUNK
from .wart_arm import reader,decoder,block_plan

class Tests(unittest.TestCase):
    def test_plan(self):
        names=['ONE.BIN','TWO.BIN']
        buf=pack(dict.fromkeys(names,bytes(CHUNK+257)),compress=names)
        size,plan=block_plan(buf,24,CHUNK,2)
        self.assertEqual(size,CHUNK+257)
        self.assertEqual([(n,k) for a,n,k in struct.iter_unpack('<III',plan)],[(CHUNK,1),(257,1)])
        with self.assertRaises(ValueError):block_plan(buf,24,1,1)
        img=Image(65536,65536,{'CloseHandle':1,'SetFilePointer':2})
        img.emit('.syntax unified\n.arm\n.text')
        args=(img.emit,img.call,img.add,img.pool,lambda _:0x10000,lambda _:None,lambda *_:None,'A.HOG')
        with self.assertRaises(ValueError):reader(*args,names[::-1],buf,count_offset=16)
        find,open_file,base,state=reader(*args,names,buf,count_offset=16)
        self.assertEqual(find(names[1]),base+48)
        open_file(find(names[1]))
        img.emit(decoder('fail'))
        img.emit('fail:\n bx lr')
        img.pool()
        img.bind()
        try:ctypes.CDLL('libLLVM-17.so')
        except OSError:self.skipTest('Optional ARM backend requires LLVM 17')
        from .armv4t import assemble
        self.assertGreater(len(assemble('\n'.join(img.lines))),400)
