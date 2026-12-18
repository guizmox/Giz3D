"""Bake Y-rotated copies into one indexed draw, keeping the original moving path."""
import numpy as np
def rest_stream(vertices,indices,transforms,scale=64):
 v=np.asarray(vertices)
 assert v.shape[1]==6 and len(v)*transforms.shape[1]<=65536
 frames=transforms.astype(float)/65536
 assert not frames[:,:,3].any()
 assert (transforms[:,:,4]==transforms[:,:1,4]).all()
 base=transforms[:,0][:,[0,1,2,4]]
 rel=frames[:,:,:3]-frames[:,:1,:3]
 rot=np.deg2rad(frames[:,0,4,None])
 c,s=np.cos(rot),np.sin(rot)
 x,y,z=rel.transpose(2,0,1)
 delta=np.stack([x*c-z*s,y,z*c+x*s],axis=-1)
 local=delta[:,:,None,:]+v[None,None,:,:3]/65536
 short=np.rint(local*scale)
 assert np.abs(short).max()<32768
 variants=[];streams=[]
 for q in short:
  match=next((m for m in variants if np.max(abs(m-q))<=2),None)
  if match is None:variants.append(q);match=q
  streams.append(match.astype("<i2").tobytes())
 n=frames.shape[1]
 attr=np.tile(v[:,3:],(n,1)).astype('<i4')
 ix=np.array(indices)[None,:]+np.arange(n)[:,None]*len(v)
 radius=int(np.ceil(np.linalg.norm(local[:,:,:,[0,2]],axis=-1).max()/32))*32+64
 return base,streams,attr.tobytes(),ix.astype("<u2").tobytes(),radius
