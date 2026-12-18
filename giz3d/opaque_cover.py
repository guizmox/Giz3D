"""Conservative suppression of terrain below a higher opaque rectangular surface.
Coordinates are planar world units. Never apply to a free camera or a changing surface.
"""
import numpy as np
def covered_faces(tri,heights,origin,half,rect,level,guard,near_guard,max_gap):
 lo=tri.min(1);hi=tri.max(1)
 inside=((lo>=np.array(rect[:2])+guard)&(hi<=np.array(rect[2:])-guard)).all(1)
 gap=level-heights
 safe=((gap>0)&(gap<=max_gap)).all(1)
 # Every possible tracking point in this sector must be clear of the near guard.
 delta=np.maximum(0,np.maximum(lo-origin,origin-hi)-half)
 return inside & safe & ((delta**2).sum(1)>near_guard**2)

def behind_plane(tri,y,origin,half,*,lo,hi,reach,guard,level,plane,eye_min,steps):
 """Cover a flat surface with an opaque plane. All near corners must
 remain above that plane. Eye-to-plane intersections stay within 1/steps
 of the surface endpoints, over the complete range of camera positions.
 """
 if steps<1 or reach<0 or guard<0 or not level<plane<eye_min or (plane-level)*steps>eye_min-level:
  raise ValueError("Invalid plane interception bound")
 low=tri.min(axis=1);high=tri.max(axis=1)
 minimum=np.array(origin)-half-reach
 maximum=np.array(origin)+half+reach
 left=np.minimum(steps*low,(steps-1)*low+minimum)
 right=np.maximum(steps*high,(steps-1)*high+maximum)
 return ((y==level).all(axis=1)&(left>=steps*(np.asarray(lo)+guard)).all(axis=1)&
         (right<=steps*(np.asarray(hi)-guard)).all(axis=1))
