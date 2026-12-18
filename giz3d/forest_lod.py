"""Preserve an unbroken silhouette. Add whole leaf clusters, never collapse alpha quads."""
import numpy as np
def foliage(ids,vertices,ratios=(.11,.28,.50)):
 from .geometry import components
 patches=list(components(vertices,ids))
 centers=np.array([vertices[t].mean((0,1)) for t in patches])
 weights=np.array([np.linalg.norm(np.cross(*(vertices[t[:,1:]]-vertices[t[:,0:1]]).transpose(1,0,2)),axis=1).sum() for t in patches])
 order=[weights.argmax()]
 distance=np.full(len(patches),np.inf)
 while len(order)<len(patches):
  distance=np.minimum(distance,np.linalg.norm(centers-centers[order[-1]],axis=1))
  score=distance*np.sqrt(weights);score[order]=-1
  order.append(score.argmax())
 # Grow from the distant set. A different packing of the same budget can
 # otherwise evict a patch that was already visible on the previous level.
 chosen=[];total=0;layers=[]
 for ratio in ratios:
  for i in order:
   if i in chosen or total+len(patches[i])>max(4,int(len(ids)*ratio)):continue
   chosen.append(i)
   total+=len(patches[i])
  layers.append(np.vstack([patches[i] for i in chosen]) if chosen else np.empty((0,3),int))
 return tuple(reversed(layers))
def stem_mesh(points,origin,top,color,radius_bounds=(20,92)):
 # Fit the low trunk only. Upper forks are already visible in both elevations.
 foot=points[points[:,1]<origin[1]+(top-origin[1])*.18]
 if not len(foot):foot=points
 center=origin[[0,2]]
 r=np.clip(np.median(np.linalg.norm(foot[:,[0,2]]-center,axis=1)),*radius_bounds)
 verts=[];rgb=[];faces=[]
 for layer,(h,w) in enumerate([(-.018,1.12),(.23,.89),(.53,.48)]):
  for j in range(5):
   a=j*np.pi*.4
   verts.append([center[0]+np.sin(a)*r*w,origin[1]+(top-origin[1])*h,center[1]+np.cos(a)*r*w])
   rgb.append(np.asarray(color)*(.81+.16*np.cos(a)))
   if layer:
    i=5*layer+j;k=5*layer+(j+1)%5
    faces.extend([[i-5,i,k],[i-5,k,k-5]])
 return np.array(verts),np.array(rgb),np.array(faces)

def rooted(parts,positions,ground_limit=280,overlap=160,distance=300):
 # A low fork beside a much taller stem is part of that tree, not another trunk.
 low=[p for p in parts if positions[p,1].min()<ground_limit]
 for p in low:
  q=positions[p].reshape(-1,3)
  if any(positions[t,1].min()+overlap<q[:,1].min() and positions[t,1].max()>q[:,1].max() and np.linalg.norm((positions[t].mean((0,1))-q.mean(0))[[0,2]])<distance for t in low):continue
  yield p

def patch_ranges(ids,vertices,start,end,retained=.32):
 # All crossed faces of one seedling stay together. The outer envelope remains populated.
 from .geometry import components
 patches=list(components(vertices,ids))
 centers=np.array([vertices[t].mean((0,1)) for t in patches])
 ranges=np.full(len(ids),end)
 if len(centers)<4:return ranges
 order=[np.linalg.norm(centers-centers.mean(0),axis=1).argmax()]
 distance=np.full(len(patches),np.inf)
 while len(order)<len(patches):
  distance=np.minimum(distance,np.linalg.norm(centers-centers[order[-1]],axis=1))
  distance[order]=-1
  order.append(distance.argmax())
 keep=max(3,round(retained*len(order)))
 for i,j in enumerate(order[keep:]):
  ranges[np.isin(ids[:,0],patches[j])]=round(end-(end-start)*(i+1)/(len(order)-keep))
 return ranges
