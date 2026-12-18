from pathlib import Path
import math,json
# scalar type, bounds, length (0 for a scalar), human-readable purpose
FIELDS={
 'mesh.triangles':(int,12,65535,0,'Triangle target for the closest level'),
 'mesh.foot_fraction':(float,0,.15,0,'Protected fraction at the bottom along Y (0 disables)'),
 'mesh.axis':(int,0,2,0,'Forward axis (X=0, Y=1, Z=2)'),
 'mesh.direction':(int,-1,1,0,'Forward sign (-1 or +1)'),
 'mesh.front_fraction':(float,0,.25,0,'Protected fraction at the front (0 disables)'),
 'mesh.lod_targets':(int,4,65535,3,'Triangle targets for three reduced levels'),
 'mesh.distances':(int,1,31999,4,'Distance thresholds in world units'),
 'mesh.bands':(int,0,2048,4,'Hysteresis per threshold in world units'),
 'surface.sharpness':(float,0,1.5,0,'Fine detail contrast gain'),
 'surface.relief':(float,0,1,0,'Lit slope gain'),
 'surface.clip':(float,1,2.6,0,'Normalized signal amplitude limit'),
 'camera.heights':(int,1,32767,2,'Height thresholds for partial and full obstruction'),
 'camera.margin':(int,0,4,0,'Visibility margin in cells'),
 'lights.halo':(float,0,1,0,'Diffuse halo weight'),
 'lights.focus':(float,1,256,0,'Light core concentration'),
 'lights.beam_start':(float,.05,.97,0,'Relative beam width at the origin'),
 'budget.triangles':(int,1,1000000,0,'Maximum triangles per frame'),
 'budget.draws':(int,1,65535,0,'Maximum draw calls per frame'),
 'budget.upload_bytes':(int,1,2**31,0,'Texture bytes at startup')}
def validate(d):
 if not isinstance(d,dict) or any(not isinstance(v,dict) for v in d.values()):raise ValueError('JSON sections')
 got={k+'.'+n for k in d for n in d[k]}
 if got!=FIELDS.keys() or set(d)!={k.split('.')[0] for k in FIELDS}:raise ValueError('missing or unknown keys '+str(got^FIELDS.keys()))
 for key,(typ,lo,hi,size,_) in FIELDS.items():
  g,k=key.split('.');v=d[g][k];vs=v if size else [v]
  if not isinstance(vs,list) or len(vs)!=(size or 1):raise ValueError(key)
  for n in vs:
   if type(n) not in ((int,float) if typ is float else (int,)) or not lo<=n<=hi:raise ValueError(key)
 m=d['mesh'];t=[m['triangles']]+m['lod_targets']
 if not m['direction'] or any(a<=b for a,b in zip(t,t[1:])):raise ValueError('mesh.direction / lod_targets')
 if any(a+b>=c for a,b,c in zip(m['distances'],m['bands'],m['distances'][1:]+[32000])):raise ValueError('overlapping distance thresholds')
 if d['camera']['heights'][0]>=d['camera']['heights'][1]:raise ValueError('camera.heights')
 return d
def profile(file=None):
 return validate(json.loads(Path(file or Path(__file__).with_name('profile.json')).read_text()))
