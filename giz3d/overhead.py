"""Vertical tracking camera with a signed lead and radius-cached visibility.
ARM calls require Q16 angle/position units and a 256-entry heading table.
The second camera uses fixed heading, zero lead, and a distinct height.
"""
import math
import numpy as np
def camera(emit,call,trig,one,*,height,fixed_height,mode,speed,yaw,limit,gain,resume,fixed_label="fixedHeadingTop"):
 # Camera lead in Q16 is signed speed times gain. Clamp to a bounded range.
 emit(f''' mov r1,#0
 ldr r0,[r8,#{mode}]
 cmp r0,#0
 bne {fixed_label}
 ldr r1,[r8,#{speed}]
 cmp r1,#{limit}
 movgt r1,#{limit}
 cmn r1,#{limit}
 movlt r1,#{limit}
 rsblt r1,r1,#0
 mov r0,#{gain}
 mul r1,r0,r1
 rsb r1,r1,#0
 ldr r2, ={-height*one}
 b topTranslate18
{fixed_label}:
 ldr r2, ={-fixed_height*one}
topTranslate18:''')
 call('glTranslatex',0,'r1','r2')
 call('glRotatex',90*one,one,0,0)
 emit(f''' ldr r0,[r8,#{mode}]
 cmp r0,#0
 bne {resume}
 ldr r0,[r8,#{yaw}]
 ldr r1, ={trig}
 add r1,r1,r0,lsl #4
 ldr r0,[r1,#8]
 rsb r0,r0,#{180*one}''')
 call('glRotatex','r0',0,one,0)

def reject_mobile(emit,skip,margin,*,height,slope,ahead,guard,top,reverse,rail,translation):
 # Neutral axes make both chase planes accept in top mode. Limit distant
 # objects to the same padded square around the actual current translation.
 # r0,r1 remain live on return. Do not touch the caller's r12.
 extent=(round(height*slope)+ahead+guard+margin+31)//32*32
 emit(f''' ldr r2,[r8,#{top}]
 cmp r2,#0
 beq usual18{skip}
 ldr r2,[r8,#{reverse}]
 ldr r3,[r8,#{rail}]
 orrs r2,r2,r3
 bne usual18{skip}
 ldr r3,[r8,#{translation+4}]
 rsb r3,r3,#0
 mov r3,r3,asr #16
 add r3,r3,#{extent}''')
 for reg,off in ((0,translation),(1,translation+8)):
  emit(f''' ldr r2,[r8,#{off}]
 adds r2,r{reg},r2,asr #16
 rsbmi r2,r2,#0
 cmp r2,r3
 bgt {skip}''')
 emit(f'usual18{skip}:')


def radius_table(rows,cols,layers,*,minimum,height,slopes,ahead,half,guard):
 """One upward-rounded byte in units of 32 per sector, X fastest.
 layers contains (grid, samples per sector per axis, vertical scale).
 minimum is a conservative lower world Y over all potentially visible objects.
 """
 layers=list(layers)
 if min(rows,cols,height,*slopes)<=0 or min(ahead,half,guard)<0:
  raise ValueError("Invalid camera volume")
 for grid,n,scale in layers:
  if n<1 or scale<0 or grid.shape[0]<rows*n or grid.shape[1]<cols*n:
   raise ValueError("Invalid terrain layer")
 def maximum(grid,x,z,n):
  # Interpolation at the far edge can read one additional sample.
  return float(grid[z*n:(z+1)*n+2,x*n:(x+1)*n+2].max())
 ranges=[]
 for z in range(rows):
  for x in range(cols):
   eye=height+sum(scale*maximum(grid,x,z,n) for grid,n,scale in layers)
   depth=eye-minimum(x,z)
   if not depth>0:raise ValueError("Camera below scene lower bound")
   rad=math.hypot(slopes[0]*depth,slopes[1]*depth+ahead)
   radius=math.ceil((rad+math.hypot(half,half)+guard)/32)
   if radius>255:raise OverflowError("Radius does not fit the byte table")
   ranges.append(radius)
 return bytes(ranges)

def cache_extent(eye_height, min_y, slope, lead, guard, movement, alignment=64):
    """Outward-aligned maximum reach over a translated visibility cache."""
    if min(slope,lead,guard,movement)<0 or min_y>eye_height or alignment<=0:
        raise ValueError('invalid cache bounds')
    return math.ceil(((eye_height-min_y)*slope+lead+guard+movement)/alignment)*alignment
