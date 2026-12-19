"""Portable offline tools. Run python -m giz3d --help."""
import argparse,csv,sys,json
from pathlib import Path
import numpy as np
from PIL import Image
from . import P,anchors,detail
from .config import FIELDS,profile
from .camera_volume import BarrierGrid
from .illumination import falloff
from .tier_engine import table
from .lod import simplify

def showcase_budget(path):
 """Check a native replay CSV. Only swap zero may upload textures."""
 fields=('frame','draws','triangles','upload_B','arm_steps')
 with path.open(encoding='utf-8-sig',newline='') as f:
  reader=csv.DictReader(f)
  names=reader.fieldnames or []
  if len(set(names))!=len(names) or not set(fields).issubset(names):
   raise ValueError(f'{path} requires columns '+', '.join(fields))
  frames=[]
  for i,row in enumerate(reader):
   try:
    frame,draws,tris,upload,steps=(int(row[key]) for key in fields)
   except (TypeError,ValueError):
    raise ValueError(f'{path} invalid measurement at line {reader.line_num}') from None
   if None in row or frame!=i or min(draws,tris,upload,steps)<0:
    raise ValueError(f'{path} invalid frame sequence or count at line {reader.line_num}')
   frames.append((draws,tris,upload,steps))
 if len(frames)<2:
  raise ValueError(f'{path} requires startup and at least one gameplay frame')
 limits=dict(draws=59,triangles=3800,boot_B=P['budget']['upload_bytes'],stream_B=0)
 costs=dict(draws=max(r[0] for r in frames),triangles=max(r[1] for r in frames),
            boot_B=frames[0][2],stream_B=max(r[2] for r in frames[1:]))
 over=[key for key,v in costs.items() if v>limits[key]]
 steps=np.array([r[3] for r in frames[1:]])
 print(path,len(frames),'frames',*(f'{key} {v}/{limits[key]}' for key,v in costs.items()),
       'over budget '+','.join(over) if over else 'OK')
 print(f'  Simulated ARM steps after boot, mean {steps.mean():.0f}, '
       f'p95 {np.percentile(steps,95):.0f}, peak {steps.max()} (no device timing)')
 return bool(over)

def report(files):
 fail=False
 for f in files:
  if Path(f).suffix.lower()=='.csv':
   fail|=showcase_budget(Path(f))
   continue
  lines=Path(f).read_text().splitlines()
  frames=[list(map(int,l.split()[1:4])) for l in lines if l.startswith('VIEW ')]
  tex=[int(l.split()[2]) for l in lines if l.startswith('Texture bytes ')]
  if not frames or not tex or 'Tour OK' not in lines:raise ValueError(str(f)+' incomplete log')
  costs=dict(triangles=max(t[2] for t in frames),draws=max(t[1] for t in frames),upload_bytes=max(tex))
  over=[k for k,v in costs.items() if v>P['budget'][k]]
  print(f,len(frames),costs,'over budget '+','.join(over) if over else 'OK')
  fail|=bool(over)
 return 1 if fail else 0

def sample():
 # A closed, stepped beacon in a Y-up coordinate system.
 rings=[(0,320),(45,320),(85,242),(550,160),(580,224),(640,224),(670,170),(900,170),(930,242),(970,242),(1100,38)]
 n=40
 pts=[(r*np.sin(i*2*np.pi/n),y,r*np.cos(i*2*np.pi/n)) for y,r in rings for i in range(n)]
 faces=[]
 for k in range(len(rings)-1):
  for i in range(n):
   a=k*n+i;b=k*n+(i+1)%n
   faces.extend([(a,b,b+n),(a,b+n,a+n)])
 for i in range(1,n-1):
  t=(len(rings)-1)*n
  faces.extend([(0,i+1,i),(t,t+i,t+i+1)])
 return np.array(pts),np.array(faces)
def read_obj(file):
 vertices=[];faces=[]
 for line in Path(file).read_text().splitlines():
  row=line.partition('#')[0].split()
  if not row:continue
  if row[0]=='v':vertices.append(list(map(float,row[1:4])))
  if row[0]=='f':
   if len(row)!=4:raise ValueError('triangulated OBJ required')
   faces.append([int(a.split('/')[0])-1 for a in row[1:]])
 if not faces or len(vertices)>65535 or np.min(faces)<0 or np.max(faces)>=len(vertices):raise ValueError('invalid OBJ indices')
 p=np.asarray(vertices,float)
 if p.shape!=(len(vertices),3) or not np.isfinite(p).all() or np.max(abs(p))>32767:raise ValueError('vertex coordinates out of range')
 return p,np.array(faces)
def bake(points,faces,out):
 out=Path(out);out.mkdir(exist_ok=True,parents=True)
 cfg=P['mesh'];pack=bytearray();info=[]
 v=np.zeros((len(points),6),'<i4');v[:,0]=np.arange(len(v))
 for level,goal in enumerate([cfg['triangles']]+cfg['lod_targets']):
  protect=anchors(points,cfg) if level==0 else None
  _,ib,p=simplify(v,faces.astype('<u2').tobytes(),goal,points[:,None,:],protected=protect)
  ix=np.frombuffer(ib,'<u2').reshape(-1,3)
  if not len(ix):raise ValueError('empty mesh')
  q,inv=np.unique(p[:,0].round().astype('<i2'),axis=0,return_inverse=True)
  ix=inv.ravel()[ix]
  tri=q[ix].astype(float)
  valid=np.any(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])!=0,axis=1)
  ix=ix[valid]
  if not len(ix):raise ValueError('quantization removed every triangle')
  if len(ix)>goal:raise ValueError('protected vertices exceed target')
  if info and len(ix)>info[-1]['triangles']:raise ValueError('LOD triangle count increased')
  pos=len(pack);pack.extend(q.tobytes());offset=len(pack);pack.extend(ix.astype('<u2').tobytes())
  info.append(dict(vertices=len(q),triangles=len(ix),vertex_offset=pos,index_offset=offset))
  with (out/f'lod{level}.obj').open('w') as f:
   for row in q:print('v',*row,file=f)
   for row in ix:print('f',*(row+1),file=f)
 camera=BarrierGrid();xz=points[:,[0,2]]
 if ((xz<camera.origin)|(xz>=camera.origin+np.array(camera.shape)*camera.cell)).any():raise ValueError('outside camera grid')
 camera.add(points,faces,points[:,1].min())
 (out/'camera.bin').write_bytes(camera.export())
 (out/'lights.rgb565').write_bytes(falloff().tobytes())
 (out/'mesh.bin').write_bytes(pack)
 (out/'tiers.bin').write_bytes(table(cfg['distances'],cfg['bands'],[(r['index_offset'],3*r['triangles']) for r in info]))
 (out/'layout.json').write_text(json.dumps(dict(profile=P,levels=info),indent=2))
 print(out,'triangles',[r['triangles'] for r in info],len(pack),'geometry bytes')
def main():
 parser=argparse.ArgumentParser(description='Giz3D asset preparation and render budget checks')
 sub=parser.add_subparsers(dest='cmd',required=True)
 init=sub.add_parser('init',help='Create a standalone Gizmondo project')
 init.add_argument('out')
 init.add_argument('--template', choices=('basic','racing','fps','tactical','derby'), default='basic')
 init.add_argument('--product',help='Product directory, e.g. GZGA200070')
 init.add_argument('--shared',action='store_true',help='Use the installed engine instead of copying it')
 sub.add_parser('params',help='List settings and bounds')
 sub.add_parser('check',help='Validate a profile').add_argument('file',nargs='?')
 sub.add_parser('demo',help='Bake a procedural beacon mesh').add_argument('out')
 obj=sub.add_parser('obj',help='Bake a triangulated OBJ (geometry only)')
 obj.add_argument('file');obj.add_argument('out')
 surf=sub.add_parser('surface',help='Enhance a tileable texture at its original size')
 surf.add_argument('file');surf.add_argument('out')
 sub.add_parser('budget',help='Check VIEW logs or showcase metrics CSVs (3800 triangles, 59 draws)').add_argument('logs',nargs='+')
 a=parser.parse_args()
 if a.cmd=='init':
  from .project import create
  create(a.out,shared=a.shared,template=a.template,product=a.product)
  print('Created project in',a.out)
 elif a.cmd=='params':
  for k,(typ,lo,hi,n,hint) in FIELDS.items():
   group,key=k.split('.');print(k,P[group][key],typ.__name__,f'[{lo}, {hi}]',hint)
 elif a.cmd=='check':
  if a.file:profile(a.file)
  print('Valid profile')
 elif a.cmd=='budget':return report(a.logs)
 elif a.cmd=='surface':
  im=np.array(Image.open(a.file).convert('RGBA'));lum=im[:,:,:3]@[.299,.587,.114]
  std=max(lum.std(),1.);x=(lum-lum.mean())/std
  delta=(detail(x,P['surface'])-np.clip(x,-P['surface']['clip'],P['surface']['clip']))*std
  im[:,:,:3]=np.clip(im[:,:,:3]+delta[:,:,None],0,255).round()
  Image.fromarray(im).save(a.out)
 else:bake(*(sample() if a.cmd=='demo' else read_obj(a.file)),a.out)
if __name__=='__main__':
 try:sys.exit(main())
 except (OSError,ValueError) as e:sys.exit(str(e))
