"""Hierarchical short-edge collapse. Keep original UV and normal seams.
All materials at a position move to the same endpoint, even across seams."""
import numpy as np
from .order16 import legacy_order

def _avoid_foldovers(p,source,view,faces):
 """Undo the largest endpoint displacement on each severely inverted face."""
 def normals(x):
  a,b,c=x.transpose(1,0,2)
  return np.cross(b-a,c-a)
 original=p[source[faces]]
 normal=normals(original)
 threshold=-np.sqrt(.5)*np.linalg.norm(normal,axis=1)
 while True:
  current=p[view[faces]]
  n=normals(current)
  # Ignore degenerate triangles and tilts up to 135 degrees.
  bad=(normal*n).sum(1)<threshold*np.linalg.norm(n,axis=1)
  if not bad.any():return view
  displacement=np.linalg.norm(current[bad]-original[bad],axis=2)
  corners=faces[bad][np.arange(len(displacement)),displacement.argmax(1)]
  # Restore whole groups, including seams. Each pass removes at least one
  # collapse, and may expose another inversion on a neighbouring face.
  view=np.where(np.isin(view,view[corners]),source,view)

def levels(positions,faces,limits,*,preserve_near=None,prevent_foldover=False):
 """Optionally restore selected faces in the closest mesh only.

 preserve_near is a boolean mask over source triangles. Restore each
 affected collapse group together, including adjacent material seams.
 prevent_foldover repairs surviving faces rotated by more than 135 degrees.
 The collapse chain itself stays unchanged for all subsequent levels.
 """
 if preserve_near is not None:
  preserve_near=np.asarray(preserve_near)
  if preserve_near.shape!=(len(faces),) or preserve_near.dtype!=np.bool_:
   raise ValueError("preserve_near requires one boolean per source face")
 p,rep,labels=np.unique(np.rint(positions),axis=0,return_index=True,return_inverse=True)
 p=positions[rep].astype(float)
 ids=labels.ravel()
 source=ids.copy()
 for tier,limit in enumerate(limits):
  for _ in range(16):
   f=ids[faces]
   f=f[(np.diff(np.sort(f,axis=1),axis=1)>0).all(1)]
   edges=np.unique(np.sort(np.vstack((f[:,[0,1]],f[:,[0,2]],f[:,[1,2]])),1),axis=0)
   length=np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1)
   if (length>limit).all():break
   a,b,c=p[f].transpose(1,0,2)
   area=np.linalg.norm(np.cross(b-a,c-a),axis=1)
   weight=np.bincount(f.ravel(),np.repeat(area,3),minlength=len(p))
   radius=np.zeros(len(p))
   np.maximum.at(radius,ids,np.linalg.norm(p[ids]-p[source],axis=1))
   remap=np.arange(len(p));used=set()
   for n in legacy_order(length):
    if length[n]>limit:break
    i,j=edges[n]
    if i in used or j in used:continue
    if weight[i]>weight[j]:i,j=j,i
    if radius[i]+length[n]>limit:continue
    remap[i]=j;used.update((i,j))
   if not used:break
   ids=remap[ids]
  view=ids
  if tier==0 and preserve_near is not None:
   pinned=np.zeros(len(p),bool)
   pinned[ids[faces[preserve_near]]]=True
   view=np.where(pinned[ids],source,ids)
  if tier==0 and prevent_foldover:
   view=_avoid_foldovers(p,source,view,faces)
  keep=(np.diff(np.sort(view[faces],axis=1),axis=1)>0).all(1)
  yield p[view],keep


def refit_near(source, faces, reduced, valid, priority, locked, radius):
    """Refine welded clusters after simplification, without changing topology.

    Recover authored corners of priority faces first. Then try to remove
    remaining local folds. Test incident triangles on the packed vertex grid.
    The operation is entirely offline and never touches subsequent LODs.
    """
    def normals(x):
        a,b,c=x.transpose(1,0,2)
        n=np.cross(b-a,c-a)
        size=np.linalg.norm(n,axis=1)
        return n/np.maximum(size[:,None],1e-8),size*.5

    result=reduced.copy()
    ix=faces[valid]
    original,area=normals(source[ix])
    _,group=np.unique(reduced,axis=0,return_inverse=True)
    group=group.ravel()
    for folds in (False,True):
        current,_=normals(np.rint(result[ix]))
        targets=ix[(current*original).sum(1)<0 if folds else priority[valid]]
        for k in np.unique(group[targets]):
            moving=group==k
            if locked[moving].any():continue
            goal=np.unique(source[targets[moving[targets]]],axis=0)
            if len(goal)!=1:continue  # competing source positions
            start=result[moving][0]
            if np.linalg.norm(start-goal[0])<1:continue
            incident=moving[ix].any(1)
            local=ix[incident]
            old_normals,_=normals(np.rint(result[local]))
            before=(original[incident]*old_normals).sum(1)
            for fraction in (1.,.75,.5,.25,.125,.0625):
                candidate=start+(goal[0]-start)*fraction
                if np.linalg.norm(source[moving]-candidate,axis=1).max()>radius:continue
                test=result[local]
                test[moving[local]]=candidate
                new_normals,size=normals(np.rint(test))
                after=(original[incident]*new_normals).sum(1)
                # No new fold, collapsed face or large local degradation.
                if (size<1).any() or (after<np.minimum(before,0)-1e-8).any():continue
                if (before-after>.1).any():continue
                if ((before-after)*area[incident]).sum()>1.:continue
                if folds and (before<0).sum()<=(after<0).sum():continue
                result[moving]=candidate
                break
    return result
