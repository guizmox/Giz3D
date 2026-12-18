import numpy as np,struct
from .distance_lod import indices
from .tier_engine import table
def add_tiers(details,bank,tid,centre,radius,layers,ranges,band,put,shared=False):
 assert len(layers)==len(ranges)
 if not any(map(len,layers)):return
 blocks=[indices(a) if len(a) else bytes(4) for a in layers]
 x,z=map(int,centre)
 head=struct.pack('<iiiI',x,z,int(radius)*4096,0)+bytes(20)
 if isinstance(shared,bytes):
  assert len(shared)==16
  head=head[:16]+shared+bytes(4)
 if not shared and hasattr(details,'points'):
  from .angular import directional_insets
  ids=np.unique(np.concatenate([a.ravel() for a in layers]))
  offsets=details.points[bank][ids]-[x,z]
  inset=directional_insets(offsets[None,:,:],np.array([0]),np.array([[x,z]]),np.array([radius]))
  head=head[:16]+inset.tobytes()+bytes(4)
 # Offsets relative to the cursor after the matching row.
 pos=8;rows=[];blob=bytearray()
 for i,block in enumerate(blocks):
  rows.append((pos+16*i,0));blob.extend(block);pos+=len(block)
 off=put(head+table(ranges,band,rows,True)+blob)
 details.radii[off]=radius
 details.states.append(off+32)
 costs=[(len(b)-4)//6 for b in blocks]
 details.entries[bank,tid].append((off,x,z,ranges[-1]+band,max(costs)))
 details.bands[off]=([d+band for d in ranges],costs)
