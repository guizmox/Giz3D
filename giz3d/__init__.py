"""Offline geometry, tiling and rendering policy. No runtime dependency on Python."""
from pathlib import Path
import json
import numpy as np
from .config import profile
import os
P=profile(os.environ.get("GIZ3D_PROFILE"))
def anchors(points,settings):
 a=points[:,settings['axis']]*settings['direction']
 keep=(a>=a.max()-np.ptp(a)*settings['front_fraction']) if settings['front_fraction'] else np.zeros(len(a),bool)
 if settings['foot_fraction']:
  y=points[:,1]
  keep |= y<=y.min()+np.ptp(y)*settings['foot_fraction']
 return keep
def detail(tile,settings):
 # Periodic sampling. All profiles operate on the source texture, never a frame.
 a=np.asarray(tile,float)
 if a.ndim!=2:raise ValueError('2-D luminance plane required')
 dx=np.roll(a,1,1)-np.roll(a,-1,1)
 dy=np.roll(a,1,0)-np.roll(a,-1,0)
 low=sum(np.roll(a,j,i) for i in [0,1] for j in [-1,1])*.25
 out=a+settings['sharpness']*(a-low)+settings['relief']*(dx*.38+dy*.62)
 k=settings['clip']
 return np.clip(out,-k,k)

from .game import (Game, Scene, Mesh, Object3D, Track, Vehicle, Character,
                   ChaseCamera, FirstPersonCamera, BoxCollider, Trigger)

from .motion import DriveMotion, WalkMotion, Spring
from .grade import Grade
from .contacts import PathContacts
from .guards import GuardAI
from .navigation import PatrolGraph
from .drivers import ArenaDrivers

from .magazine import Magazine
