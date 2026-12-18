"""Exact indexed vertex reuse with independent deformation domains."""
import numpy as np
def remap_vertices(records,domain=None):
 a=np.ascontiguousarray(records)
 keys=a.view('u1').reshape(len(a),-1)
 if domain is not None:
  keys=np.column_stack((keys,np.ascontiguousarray(domain).view('u1').reshape(len(a),-1)))
 _,first,inv=np.unique(keys.view('V%d'%keys.shape[1]).ravel(),return_index=True,return_inverse=True)
 ids=first[inv.ravel()]
 assert np.array_equal(a[ids],a)
 return ids
def weld_stream(vb,ib,stride):
 v=np.frombuffer(vb,'u1').reshape(-1,stride)
 remap=remap_vertices(v)
 used,index=np.unique(remap[np.frombuffer(ib,'<u2')],return_inverse=True)
 return v[used].tobytes(),index.astype('<u2').tobytes()
