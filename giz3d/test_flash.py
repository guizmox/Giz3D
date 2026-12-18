"""Portable, private saves. No real files or console APIs in these tests."""
from dataclasses import replace
import struct
import unittest
from .flash import FlashPair,fnv1a


class TestFlash(unittest.TestCase):
    def setUp(self):
        self.pair=FlashPair('Gallery',b'CAM1',8,'POSE')
        self.p=bytes(range(8))
        self.q=bytes(range(8,16))

    def test_paths(self):
        self.assertEqual(self.pair.paths,(r'\Flash Disk\MyGames\Gallery\POSEA.DAT',
                                          r'\Flash Disk\MyGames\Gallery\POSEB.DAT'))
        for title in ('','..','invalid/child','bad.','tail ',r'..\root','x'*257):
            with self.assertRaises(ValueError):replace(self.pair,title=title)
        for stem in ('','01234567','../','x/','x:'):
            with self.assertRaises(ValueError):replace(self.pair,stem=stem)
        for n in (0,-4,6,244):
            with self.assertRaises(ValueError):replace(self.pair,payload_size=n)

    def test_product_code(self):
        pair=replace(self.pair,product_code='GZGA200041')
        self.assertEqual(pair.paths,(r'\Flash Disk\MyGames\GZGA200041 Gallery\GZGA200041 Gallery A.DAT',
                                     r'\Flash Disk\MyGames\GZGA200041 Gallery\GZGA200041 Gallery B.DAT'))
        for bad in ('ABC','gZGA200041','GZGA200041X','GZGA20004/','GZGA20004\x00'):
            with self.assertRaises(ValueError):replace(pair,product_code=bad)
        with self.assertRaises(ValueError):replace(pair,title='x'*120)

    def test_first_boot(self):
        pair=replace(self.pair,product_code='GZGA200041')
        lines,paths,calls=[],[],[]
        def path(s):
            paths.append(s)
            return 0x30000+128*len(paths)
        env=(lines.append,lambda *args:calls.append(args),lambda b:0x40000,path,0x10000,0x20000,20)
        pair.startup(*env,legacy=self.pair,failure='prompt',ready='ready')
        pair.save(*env,require_session=True)
        asm='\n'.join(lines)
        self.assertIn(' b prompt\nready:',asm)
        self.assertIn('GetLastError',[v[0] for v in calls])
        self.assertEqual([v[5] for v in calls if v[0]=='CreateFileW'],[3,1,2])
        for src in self.pair.paths:self.assertEqual(paths.count(src),1)
        with self.assertRaises(ValueError):
            pair.startup(*env,legacy=pair,failure='err',ready='ok')
        with self.assertRaises(ValueError):
            pair.startup(*env,legacy=replace(self.pair,payload_size=12),failure='err',ready='ok')

    def test_layout(self):
        self.assertEqual(fnv1a(b'hello'),0x4f9f2cab)
        raw=self.pair.encode(self.p,11)
        self.assertEqual(len(raw),24)
        self.assertEqual(raw[:12],b'CAM1'+self.p)
        self.assertEqual(struct.unpack_from('<III',raw,12),(11,0,fnv1a(raw[:-4])))
        self.assertIsNone(self.pair.latest(None,raw))
        self.assertEqual(self.pair.latest(raw,None),(11,self.p))
        for generation in (0,0xffffffff):
            with self.assertRaises(ValueError):self.pair.encode(self.p,generation)

    def test_interrupted(self):
        a=self.pair.encode(self.p,1)
        b=self.pair.encode(self.q,2)
        self.assertEqual(self.pair.latest(a,b),(2,self.q))
        self.assertEqual(self.pair.latest(a,b,lambda x:x[0]==0),(1,self.p))
        for bad in (b[:-1],b+b'!',b[:4]+self.p+b[12:],bytes(24),None):
            self.assertEqual(self.pair.latest(a,bad),(1,self.p))
        self.assertIsNone(self.pair.latest(b,a))
        self.assertIsNone(replace(self.pair,magic=b'CAM2').latest(a,b))

    def test_wrap(self):
        b=self.pair.encode(self.q,0xfffffffe)
        self.assertEqual(self.pair.latest(self.pair.encode(self.p,0xfffffffd),b),(0xfffffffe,self.q))
        self.assertEqual(self.pair.latest(self.pair.encode(self.p,1),b),(1,self.p))

    def test_emitter(self):
        for n in (4,8,64,240):
            record=replace(self.pair,payload_size=n)
            calls,lines,paths,blobs=[],[],[],[]
            def path(v):
                paths.append(v)
                return 0x30000+128*len(paths)
            def add(v):
                blobs.append(v)
                return 0x40000+512*len(blobs)
            env=(lines.append,lambda *args:calls.append(args),add,path,0x10000,0x20000,20)
            record.load(*env,validate=lambda skip:' cmp r10,#0\n beq '+skip)
            record.save(*env)
            asm='\n'.join(lines)
            self.assertEqual([len(v) for v in blobs],[n+20,n+16])
            self.assertEqual([v[3] for v in calls if v[0] in ('ReadFile','WriteFile')],[n+17,n+16])
            self.assertEqual([v[0] for v in calls[-3:]],['WriteFile','FlushFileBuffers','CloseHandle'])
            self.assertEqual(paths.count(record.paths[0]),2)
            self.assertEqual(paths.count(record.paths[1]),2)
            self.assertEqual(sum(v[0]=='CreateDirectoryW' for v in calls),2)
            self.assertIn('beq saveNext',asm)
            self.assertIn('str r10,[r0,#'+str(n)+']',asm)
            self.assertNotIn('None',asm)
