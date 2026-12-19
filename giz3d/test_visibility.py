"""Asset-free tests of indexed plans, cache guards and camera-independent fallbacks."""
import math,struct,unittest
import numpy as np
from . import angular,arm_visibility,frustum_arm as fr,overhead,rail,top_plans,spatial
from .opaque_cover import behind_plane
from .visibility_core import View,VisibilityPass,Panel
from .occlusion import occluded
from .tile_frustum import bounds

class Visibility(unittest.TestCase):
 def test_axis_aligned_cone(self):
  from .scene import build,ColorMesh
  from .preview_ce import run
  # At heading 96, the 45 degree cone has an exactly zero first X component.
  # Its centre line intersects this batch far outside the overhead rectangle.
  axes=angular.heading_tables(45.)[2][96*16:97*16]
  self.assertEqual(struct.unpack('<4i',axes),(0,-4096,4096,0))
  plan=struct.pack('<5I',7,20,0,0,0)+struct.pack('<iiiI6H',6000,-6000,4096,12,0,1,2,2,1,0)
  def draw(image,call,context):
   nonlocal bank
   state=image.add(bytes(44))
   bank=image.add(plan+bytes(1040))
   image.emit(f''' ldr r8, ={state}
 ldr r10, ={bank}
 ldr r0,[r8]
 add r0,r0,#1
 ldr r2, ={image.add(axes)}
 cmp r0,#2
 moveq r2,#1
 movgt r2,#0''')
   arm_visibility.emit_filter(image.emit,len(plan),' mov r0,#0\n mov r1,#0')
   ColorMesh.from_faces([[(0,1,-500),(1,0,-500),(0,0,-500)]],[(255,255,255)]).draw(image,call)
  bank=0
  binary=build('Clip',draw)[0]
  history=[]
  run(bytes(binary),3,observe=lambda i,rd:history.append(rd(bank+len(plan))))
  self.assertEqual(history,[7,0,7])  # Cone, overhead, full.

 def test_placements(self):
  shared=spatial.SharedPlacements()
  def owner(n,y=7,yaw=13,asset=1,interaction='shared'):
   return shared.owner(n,asset=asset,transform=(4,y,-18,yaw),interaction=interaction)
  self.assertEqual(owner('a'),'a')
  self.assertEqual(owner('b'),'a')
  self.assertEqual(owner('c',y=8),'c')
  self.assertEqual(owner('d',yaw=14),'d')
  self.assertEqual(owner('e',asset=2),'e')
  self.assertEqual(owner('f',interaction='own'),'f')
  self.assertEqual(owner('g'),'a')
  self.assertEqual(shared.aliases,{'b':'a','g':'a'})
  with self.assertRaises(ValueError):owner('a')

 def test_camera_path_and_opening(self):
  def eye(x):return View(np.array([x,0.,0.]),np.eye(3),(.8,.6),1.,200.)
  p=Panel([[-5,-5,10],[5,-5,10],[5,5,10],[-5,5,10]])
  target=np.array([[-1,-1,20],[1,1,20],[1,-1,20]])
  static=VisibilityPass([eye(0)],method="hull",panels=[p],margin=.1,gap=.2)
  moving=VisibilityPass([eye(0),eye(12)],method="hull",panels=[p],margin=.1,gap=.2)
  self.assertEqual(static.reason(target),'occlusion')
  self.assertIsNone(static.reason(target,mutable=True))
  self.assertIsNone(moving.reason(target))
  self.assertIsNone(VisibilityPass([]).reason(target))

 def test_ranges(self):
  a=np.zeros((4,8));a[2,5]=80
  config=dict(minimum=lambda x,z:-10,height=100,slopes=(.5,.4),ahead=18,half=12,guard=5)
  b=overhead.radius_table(2,4,[(a,2,2)],**config)
  def radius(h):return math.ceil((math.hypot(.5*h,.4*h+18)+math.hypot(12,12)+5)/32)
  # Each 2-sample sector includes two extra samples at its positive edges.
  self.assertEqual(list(b),[radius(h) for h in (110,270,270,110)*2])
  with self.assertRaises(ValueError):overhead.radius_table(3,4,[(a,2,2)],**config)
  with self.assertRaises(OverflowError):overhead.radius_table(1,1,[(a,4,1000)],**config)

 def test_q14(self):
  lens=fr.FollowLens(.35,.25,0,45,800,120,40,32)
  trig=np.frombuffer(fr.pitch_table(lens),'<i2').reshape(-1,2)
  self.assertEqual(len(trig),361)
  self.assertEqual(list(trig[0]),[1<<14,0])
  self.assertLess(max(abs(trig[-1]/fr.Q-math.sqrt(.5))),1/fr.Q)
  centre,r=fr.sphere([[-3,-4,0],[3,4,0]],margin=0,normal_bound=1.)
  self.assertEqual((centre,r),((0,0,0),5*fr.Q))
  masks,edges,axes=angular.heading_tables(25.)
  self.assertEqual(tuple(map(len,(masks,edges,axes))),(512,512,4096))

 def test_arm(self):
  # Two-bank Q16 chase and a different translation/cache layout.
  lines=[]
  lens=fr.FollowLens(.4,.25,4,50,960,128,40,32)
  state=fr.ClipState(0,4,8,12,16,20,24)
  layout=fr.StreamLayout(8192,4096,1024,3072,128,16,12,256)
  fr.emit_clip(lines.append,lambda b:65536,layout,70000,71000,72000,lens=lens,state=state)
  code='\n'.join(lines)
  self.assertIn('add lr,r8,#24',code)
  self.assertIn('add r1,r5,#256',code)
  self.assertIn('movge r4,#12',code)
  lines=[]
  arm_visibility.emit_filter(lines.append,4096,' mov r0,#0\n mov r1,#0',
          top_ranges=8192,grid=(-2048,-4096,10,2,8,1024),shift=0,cache_bits=6)
  code='\n'.join(lines)
  self.assertIn('mov r6,r0,asr #6',code)
  self.assertIn('add r0,r0,#2048',code)
  self.assertIn('cmp r0,#4',code)

 def test_two_streams(self):
  buf=bytearray(4)
  def add(b):
   off=len(buf);buf.extend(b);return off
  p=np.array([[0,0,20],[6,0,20],[3,3,20]],'<i2')
  pos=add(np.c_[p,np.zeros(3,'<i2')].tobytes())
  cls=np.array([[0,1,2]])
  data=spatial.batch(1,p[:,[0,2]],cls,np.array([[0,0]]),np.array([[6,20]]),-1,200)
  plan,_=spatial.compiler([data],add,directional=True)
  ref,n,draws=plan([0,0])
  self.assertEqual((n,draws),(2,1))
  self.assertEqual(plan([0,0])[0],ref)
  top_plans.tag_plans(buf,[ref],[],1,(32,32),(128,128))
  read=rail.vertices(buf,(pos,pos),8)
  frame=View(np.zeros(3),np.eye(3),(.7,.5),1.,100.)
  table=[None]
  stats=rail.pack(buf,{(0,0):[(0,frame)]},lambda i:ref,read,table)
  self.assertEqual(stats['keep'],2)
  self.assertEqual(buf[ref:table[0]],buf[table[0]:])
  other=top_plans.refine(buf,table,[ref],[(4096,2048)],64,read,300,(.7,.7),50)
  self.assertEqual(other,1)
  self.assertFalse(struct.unpack_from('<I',buf,ref+4)[0]&top_plans.FLAG)
  self.assertTrue(struct.unpack_from('<I',buf,table[0]+4)[0]&top_plans.FLAG)

 def test_flat_occluder(self):
  tri=np.array([[[0,0],[0,2],[2,2]]]*2)
  y=np.array([[4,4,4],[4,4,6]])
  args=dict(lo=[-10,-20],hi=[10,20],reach=5,guard=1,level=4,plane=5,eye_min=44,steps=32)
  self.assertEqual(list(behind_plane(tri,y,(1,1),2,**args)),[True,False])
  self.assertEqual(list(behind_plane(tri,y,(900,1),2,**args)),[False,False])
  with self.assertRaises(ValueError):behind_plane(tri,y,(0,0),1,**dict(args,steps=100))
  q=occluded([0,0],[[[-8000,-6000,-3000],[8000,-6000,-3000],[0,8000,-3000]]],
             np.array([[0,400,-6000],[0,400,0]]),np.full((2,3),20.),cell=256)
  self.assertTrue(q[0] and not q[1])
  tile=np.zeros((4,8),'<i2')
  tile[:,0]=[0,8,0,8];tile[:,2]=[-3,-3,20,20]
  self.assertEqual(struct.unpack('<4i',bounds(tile)),(0,-3,8,20))

if __name__=='__main__':unittest.main()
