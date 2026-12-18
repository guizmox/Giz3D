"""Standalone synthetic geometry. No game files, renderer, or GPU required."""
import numpy as np
from giz3d.visibility_core import View,ViewUnion,Panel,reject,overhead_limits
def camera(x=0,slope=0):
 c,s=np.cos(slope),np.sin(slope)
 return View(np.array([x,0.,0.]),np.array([[1.,0,0],[0,c,-s],[0,s,c]]),(.8,.6),1.,200.)
def panel(a,b,z=10):
 return Panel([[a,-5,z],[b,-5,z],[b,5,z],[a,5,z]])
def hidden(points,panels,views=None):
 return reject(views or [camera()],points,panels,margin=.1,gap=.2)
front=camera()
wall=panel(-5,5)
door=[panel(-5,-1),panel(1,5)]
target=np.array([[-1,-1,20],[1,1,20],[1,-1,20]])
assert hidden(target,[wall])=='occlusion'
assert hidden(target,door) is None
assert hidden(target,[wall],[front,camera(10)]) is None
assert hidden(target+[9,0,0],[wall]) is None
assert hidden(target,[panel(-5,5,.9)]) is None
assert hidden(target,[panel(-5,5,19.9)]) is None
assert hidden(target-[0,0,15],[wall]) is None
assert hidden(None,[wall]) is None
assert hidden(target+[0,15,0],[])=='vertical'
assert hidden(target-[0,15,0],[])=='vertical'
assert hidden(target+[0,12,0],[]) is None
assert hidden(target+[0,15,0],[],[front,camera(slope=.5)]) is None
assert not ViewUnion([]).excludes(target)
assert reject([],target,[wall]) is None
assert not ViewUnion([front]).excludes(None)
assert overhead_limits(20,0,(.8,.6),1,1)==(17,13)
try:Panel([[0,0,2],[3,0,2],[1,1,2],[3,3,2],[0,3,2]])
except AssertionError:pass
else:raise AssertionError('concave panel')
rng=np.random.default_rng(42)
views=[camera(x,slope) for x,slope in [(0,0),(-3,.5),(6,-.3)]]
u=ViewUnion(views);removed=0
for _ in range(2000):
 pts=rng.uniform(-5,5,(6,3))+rng.uniform([-100,-100,-10],[100,100,150])
 if u.excludes(pts,.1):
  assert all(v.outside(pts,.1) for v in views)
  removed+=1
assert removed>0
print('PASS aperture, edge, near and depth guards, pitched cameras, shared visibility, 2000 random groups',removed)
from giz3d.visibility_core import VisibilityPass
p=VisibilityPass([front],method='hull',panels=[wall],margin=.1,gap=.2)
assert p.reason(target,mutable=True) is None
objects=[('state',None),('behind',target),('front',target-[0,0,15]),('state2',None)]
assert [c[0] for c in p.visible(objects,lambda x:x[1])]==['state','front','state2']
assert list(VisibilityPass([]).visible(objects,lambda x:x[1]))==objects
print('PASS stable command order, fallback, dynamic objects')
