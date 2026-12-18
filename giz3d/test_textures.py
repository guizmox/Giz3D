"""Small synthetic materials, packed pages and ARM upload programs."""
import struct
import unittest
import numpy as np
from PIL import Image
from .materials import (dilate_rgb,expose,pack16,rgb565,vertex_irradiance,reduce_texture)
from .atlas import RegionAtlas,FootprintAtlas,TilePages,masked_surface
from .texture_pages import (PagePool,Residency,TextureSlots,periodic_uv,stage_static,tiled_quads)
from .texture_arm import coverage_upload,tiled_upload


class Materials(unittest.TestCase):
 def test_formats(self):
  image=np.array([[[255,0,0,255],[0,255,0,255],[0,0,255,255]]],'u1')
  self.assertEqual(pack16(image),('RGB565',struct.pack('<3H',0xf800,0x7e0,0x1f)))
  image[0,0,3]=62
  self.assertEqual(pack16(image),('RGBA4444',struct.pack('<3H',0xf003,0x0f0f,0x00ff)))
  with self.assertRaises(ValueError):rgb565(image)

 def test_dither(self):
  grey=np.full((16,16,3),128,'u1')
  data=np.frombuffer(rgb565(grey,True),'<u2').reshape(16,16)
  self.assertGreater(len(np.unique(data)),1)
  self.assertTrue(np.array_equal(data,np.tile(data[:8,:8],(2,2))))
  self.assertTrue(np.array_equal(data>>11,data&31))

 def test_light_and_seams(self):
  light=np.array([[[0.,80.,90.],[200.,120.,160.]]])
  xyz=np.array([[0,1,1],[0,1,1],[1,0,0]])
  uv=np.array([[.25,.5],[1.75,.5],[-.25,.5]])
  rgb=vertex_irradiance(xyz,uv,light,[200,120,160])
  np.testing.assert_array_equal(rgb[0],rgb[1])
  np.testing.assert_array_equal(rgb[2],[255,255,255])
  self.assertEqual(rgb[1,0],128)

 def test_alpha(self):
  a=np.zeros((8,8,4),'u1')
  a[4,4]=[200,30,4,255]
  fixed=np.asarray(dilate_rgb(Image.fromarray(a)))
  self.assertTrue(np.all(fixed[:,:,:3]==[200,30,4]))
  for img in (fixed,expose(a,[1.15,.88,1.],.6),reduce_texture(a,8,15)):
   np.testing.assert_array_equal(np.asarray(img)[:,:,3],a[:,:,3])


class Atlases(unittest.TestCase):
 def test_regions(self):
  atlas=RegionAtlas((12,8),.5)
  plain=Image.new('RGBA',(8,8),'cyan')
  atlas.insert('one',plain,(0,0,8,8))
  atlas.insert('two',plain,(8,0,4,8))
  with self.assertRaises(ValueError):atlas.insert('overlap',plain,(7,2,2,2))
  coords=atlas.coords('two',np.array([[0.,0.],[1.,1.]]))
  np.testing.assert_allclose(coords*[12,8],[[8.5,.5],[11.5,7.5]])

 def test_mask(self):
  points=np.array([[0,0,0],[1,0,1],[0,3,1]])
  shape,uv=masked_surface((12,12),points,[points],np.zeros((2,2,3),'u1'),[0]*3,[200]*3)
  self.assertEqual(shape.getchannel('A').getextrema(),(0,255))
  np.testing.assert_array_equal(uv,points[:,[0,2]])

 def test_footprint(self):
  data=np.arange(16,dtype='<u2').reshape(4,4)
  atlas=FootprintAtlas(lambda key:(4,4,(data+key).tobytes()),{'a':(8,8)})
  # Exactly on the source seam. Four taps cross both wrap boundaries.
  mapped=atlas.tile('a',0,bytes(8),(0,0),stride=2,uv_start=0)
  np.testing.assert_array_equal(np.frombuffer(mapped,'<i4'),[8192,8192])
  np.testing.assert_array_equal(atlas.pages['a'][:2,:2],[[15,12],[3,0]])
  with self.assertRaises(ValueError):atlas.tile('a',1,bytes(24),(0,0))
  with self.assertRaises(ValueError):atlas.tile('a',0,bytes(24),(7,7))
  with self.assertRaises(ValueError):atlas.tile('a',0,bytes(24),(0,0),constant='x')

 def test_lod_pages(self):
  atlas=TilePages(lambda k:np.full((8,8,3),k,'u1'),['page'],lambda _: 'page',
                  side=32,tile=8,page_side=16)
  for key in range(5):
   src=atlas.map(key,np.array([[0.,0.],[1.,1.]]))
   if key==4:
    with self.assertRaises(ValueError):atlas.remap(key,src)
    break
   mapped=atlas.remap(key,src)
   x,y=(mapped*16).astype(int).T
   self.assertTrue((atlas.pages['page'][y,x,:3]==key).all())


class Pages(unittest.TestCase):
 def test_budget_and_slots(self):
  budget=Residency(10240)
  for name in ('a','b'):budget.request(name,32,64)
  sizes=budget.commit(['b','a'])
  self.assertEqual(sizes,{'a':32,'b':64})
  rows={'a':[1,32,0],'b':[2,64,2048]}
  a,b,off=stage_static(rows,sizes,b'a'*2048+b'b'*8192,2048)
  self.assertEqual((a,b,off,rows['b'][2]),(b'b'*8192,b'a'*2048,{'a':0},0))
  slots=TextureSlots()
  slots.assign('sky',{'night'},(64,64,'RGB565'),7)
  self.assertEqual(slots.assign('day',{'day'},(64,64,'RGB565')),7)
  with self.assertRaises(ValueError):slots.assign('sun',{'day'},(64,64,'RGB565'))
  with self.assertRaises(ValueError):slots.assign('intro',{'intro'},(64,64,'RGBA4444'))

 def test_periodic(self):
  pattern=np.arange(16,dtype='<u2').reshape(4,4)
  full=np.tile(np.roll(pattern,-1,axis=1),(4,4))
  uv=np.array([[0,0],[65536,65536]])
  result=periodic_uv(pattern,full,uv,16,(1,0))
  np.testing.assert_array_equal(result,[[16384,0],[278528,262144]])
  full[0,0]+=1
  with self.assertRaises(ValueError):periodic_uv(pattern,full,uv,16,(1,0))

 def test_padding_and_transfers(self):
  pages,quads=tiled_quads(12,(1,11,21),(1,11),(10,10),16,(0,0,0),8)
  self.assertEqual(len(quads),8)
  self.assertEqual(struct.unpack('<7I',pages[1]),(13,10,0,10,22,0,12))
  with self.assertRaises(ValueError):tiled_quads(12,(0,10),(0,10),(10,10),16,(0,0,0),8)
  asm=[];calls=[]
  common=dict(emit=asm.append,call=lambda *a:calls.append(a),descriptors=256,
              width=64,scratch=0x9000,bank=8,disabled=4,reset=12,
              dirty_x=16,dirty_y=24,scratch_ptr=32,backup=36)
  tiled_upload(first=12,side=16,source=4096,flags=40,**common)
  pool=PagePool(40,4,1,32,2)
  coverage_upload(pages=pool,pattern_id=39,period=8,phase=2,height=64,
                  pattern=512,template=1024,coverage=3072,owners=48,cursor=44,**common)
  self.assertEqual([row[4:6] for row in calls if row[0]=='glTexImage2D'],[(16,16),(8,8),(32,32)])
  self.assertEqual(sum(row[0]=='glTexSubImage2D' for row in calls),2)
  self.assertIn('add r1,r1,r2,lsl #7','\n'.join(asm))
  self.assertIn('mov lr,#128','\n'.join(asm))


if __name__=='__main__':unittest.main()
