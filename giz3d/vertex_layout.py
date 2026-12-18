"""Offline material and spatial ordering. Never split a deformable range."""
import numpy as np
def ordered(data,stride,refs,pinned,weld):
 raw=np.frombuffer(data,'u1').reshape(-1,stride)
 count=len(raw)
 group=np.full(count,99999,dtype=int)
 for tid,idx in refs:
  np.minimum.at(group,weld[np.asarray(idx).ravel()],tid)
 mask=np.zeros(count,bool)
 for start,n in pinned:
  assert not mask[start:start+n].any() and start+n<=count
  mask[start:start+n]=True
 # Group used vertices by material, then 1024-unit Morton cell. Keep all
 # animated spans contiguous, including their unused seam vertices.
 coords=raw.view('<i2')[:,[0,2]].astype(int)+32768
 key=np.zeros(count,int)
 for bit in range(10,16):
  key|=((coords[:,0]>>bit)&1)<<(2*(bit-10))
  key|=((coords[:,1]>>bit)&1)<<(2*(bit-10)+1)
 idx=np.lexsort((key,group))
 order=np.r_[idx[~mask[idx]],np.flatnonzero(mask)]
 inverse=np.empty(count,int);inverse[order]=np.arange(count)
 result=raw[order]
 assert np.array_equal(result[inverse[weld]],raw)
 for start,n in pinned:
  assert np.all(inverse[start:start+n]==inverse[start]+np.arange(n))
 return result.tobytes(),inverse[weld],inverse
