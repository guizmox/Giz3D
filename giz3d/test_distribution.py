"""Distribution round-trips with synthetic buffers and no external files."""
import unittest
from .fat16 import build_vhd,build_sd,verify_vhd,free_bytes,CAPACITY,CLUSTER
from .wart3 import pack,records,CHUNK,block

class DistributionTests(unittest.TestCase):
    def test_exe_only(self):
        exe=bytearray(b'MZ'+bytes(5200))
        vhd=build_vhd(exe)
        self.assertEqual(len(vhd),32*1024**2+512)
        self.assertEqual(verify_vhd(vhd,build_sd(exe)),{'AUTORUN.EXE':exe})
        self.assertEqual(free_bytes(vhd),(CAPACITY-3)*CLUSTER)

    def test_resources(self):
        items={'A.SFX':b'music','B.DAT':b'raw data','C.BIN':bytes(range(256))*1100}
        data=pack(items,compress={'C.BIN'})
        self.assertGreater(len(items['C.BIN']),2*CHUNK)
        self.assertLess(len(data),len(items['C.BIN']))
        self.assertEqual({name.upper():raw for _,name,_,raw in records(data,check_crc=True)},items)
        files={'BANK.HOG':data,'MENU.RGB':bytes(1024)}
        for product in ('EXAMPLE','TEST_PROGRAM'):
            exe=b'MZ'+bytes(4094)
            disk=build_vhd(exe,files,product=product)
            sd=build_sd(exe,files,product=product)
            self.assertEqual(verify_vhd(disk,sd),{'AUTORUN.EXE':exe,
                              **{product+'/'+name:d for name,d in files.items()}})
            with self.assertRaises(ValueError):verify_vhd(disk,build_sd(exe))
        damaged=bytearray(disk)
        damaged[100000]^=1
        with self.assertRaises(ValueError):verify_vhd(damaged)
        damaged=bytearray(data)
        damaged[36]^=1
        with self.assertRaises(ValueError):list(records(damaged,check_crc=True))

    def test_limits(self):
        for bad in (b'',b'\x00',b'\x80',b'\xc0\x00',b'\xfd'):
            with self.assertRaises(ValueError):block(bad)
        for name in ('../ASSET','LONG-NAME.BIN','X.AABC',''):
            with self.assertRaises(ValueError):build_sd(b'X',{name:b'y'},product='TEST')
        for bad in ({'A':b'a','a':b'b'},{'../ASSET':b't'}):
            with self.assertRaises(ValueError):pack(bad)
        with self.assertRaises(ValueError):build_vhd(b'')
        with self.assertRaises(ValueError):build_vhd(b'A',{'A.BIN':b'X'})
        with self.assertRaises(ValueError):build_vhd(b'X',{str(i):b'B' for i in range(63)},product='TEST')
        with self.assertRaises(ValueError):build_sd(b'X',{'A.BIN':bytes(CAPACITY*CLUSTER)},product='TEST')

if __name__=='__main__':unittest.main()
