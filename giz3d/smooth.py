"""Generate independent Q16 tracks for an ARMv4T camera. Each header contains
the absolute cut time and the next header offset in bytes. No blending across cuts."""
import numpy as np,struct
def segment(duration,start,sample):
 ms=np.arange(0,duration+64,64)
 t=np.minimum(ms,duration)/duration
 poses=sample(t)
 poses[:,1]=np.rad2deg(np.unwrap(np.deg2rad(poses[:,1])))
 if ms[-1]>duration:
  poses[-1]=poses[-2]+(poses[-1]-poses[-2])*(64/(duration-ms[-2]))
 q=np.rint(poses*65536)
 assert np.abs(q).max()<2**31 and abs(np.diff(q,axis=0)).max()<2**31
 raw=q.astype('<i4').tobytes()
 return struct.pack('<II',start+duration,len(raw)+8)+raw
def emit_camera(tmp,track_offset,output_offset,*,duration_ms=None):
 """Read signed elapsed milliseconds in r3. A track has no terminal record.

 Supply its final absolute cut time as duration_ms to hold the first or
 last valid pose outside the track. Without this guard the caller must
 supply 0 <= r3 < final cut and wrap or stop before reaching that cut.
 """
 guard=''
 if duration_ms is not None:
  if type(duration_ms) is not int or not 1<=duration_ms<2**31:
   raise ValueError('expected a positive signed duration in milliseconds')
  guard=f""" cmp r3,#0
 movlt r3,#0
 ldr r1, ={duration_ms-1}
 cmp r3,r1
 movgt r3,r1
"""
 return f"""{guard} ldr r2,[r8,#{track_offset}]
 mov r0,#0
nextShot:
 ldr r1,[r2]
 cmp r3,r1
 movge r0,r1
 ldrge r1,[r2,#4]
 addge r2,r2,r1
 bge nextShot
 sub r3,r3,r0
 mov r0,r3,lsr #6
 and r3,r3,#63
 add r0,r0,r0,lsl #2
 add r2,r2,r0,lsl #2
 add r2,r2,#8
 ldr r12, ={tmp}
 str r12,[r8,#{output_offset}]
 mov r1,#5
blendCamera:
 ldr r0,[r2]
 add r2,r2,#4
 ldr lr,[r2,#16]
 sub lr,lr,r0
 mov lr,lr,asr #6
 mla r0,lr,r3,r0
 str r0,[r12]
 add r12,r12,#4
 subs r1,r1,#1
 bne blendCamera"""

def samples_ms(sequence):
 """Mirror the fixed-point interpolator at every possible integer tick."""
 pos=start=0
 while pos<len(sequence):
  end,length=struct.unpack_from('<II',sequence,pos)
  q=np.frombuffer(sequence,'<i4',(length-8)//4,pos+8).reshape(-1,5).astype('int64')
  tick=np.arange(end-start)
  i=tick>>6
  yield from q[i]+((q[i+1]-q[i])>>6)*(tick[:,None]&63)
  start=end;pos+=length

def spline(points,t):
 points=np.asarray(points)
 t=np.asarray(t)
 if len(points)<2 or t.ndim!=1 or not np.all((t>=0)&(t<=1)):raise ValueError("spline domain")
 f=t*(len(points)-1)
 i=f.astype(int);a,b,c,d=points[np.clip(i[:,None]+np.arange(-1,3),0,len(points)-1)].transpose(1,0,2)
 w=(f-i)[:,None]
 return b+.5*w*(c-a+w*(2*a-5*b+4*c-d+w*(3*b-3*c+d-a)))


def segment_times(points, *, samples=32, include_end=True):
    """Normalized knot times proportional to sampled open spline lengths.

    Use include_end=False for assets timed on half-open segment samples.
    Interpolating between knots preserves uniform parameter steps per segment.
    """
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or len(points)<2 or not np.isfinite(points).all():
        raise ValueError('Expected at least two finite control points')
    if type(samples) is not int or samples<2:
        raise ValueError('Expected at least two samples per segment')
    n = len(points)-1
    curve = spline(points, np.arange(samples*n)/(samples*n)).reshape(n,samples,-1)
    if include_end:
        curve = np.concatenate((curve,points[1:,None,:]),axis=1)
    lengths = np.linalg.norm(np.diff(curve,axis=1),axis=2).sum(1)
    if np.any(lengths<=0):
        raise ValueError('Zero length spline segment')
    distance = np.r_[0,np.cumsum(lengths)]
    return distance/distance[-1]
