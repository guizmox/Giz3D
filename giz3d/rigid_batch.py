"""Combine indexed opaque parts sharing a material and a rigid transform."""
import numpy as np
def merge(parts,stride):
 data=bytearray();faces=[]
 for vb,ib in parts:
  assert len(vb)%stride==len(ib)%6==0
  idx=np.frombuffer(ib,'<u2').astype('u4')
  assert idx.max()<len(vb)//stride
  faces.append(idx+len(data)//stride)
  data.extend(vb)
 indices=np.concatenate(faces)
 assert indices.max()<65536
 return bytes(data),indices.astype('<u2').tobytes()
