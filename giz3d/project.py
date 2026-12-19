"""Project bootstrap and reproducible export. Does not read external assets."""
from pathlib import Path
import json,re,shutil,zipfile
from . import gcr
from .fat16 import build_sd,build_vhd,verify_vhd

def export(directory,name,result,*,files=None,product=None):
    """Write a linked scene, optional asset bank and matching disk images."""
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):
        raise ValueError('use a simple file stem')
    exe,layout,asm,metadata=result
    if isinstance(metadata,dict) and metadata.get('files'):
        if files is not None:raise ValueError("Cannot replace linked resources")
        files=metadata['files']
    review=metadata.get('gcr') if isinstance(metadata,dict) else None
    if review:
        code=review['identity']['product']
        if code and product and product!=code:
            raise ValueError('Product directory disagrees with gcr.json')
        product=code or product
    exe=bytes(exe)
    sd=build_sd(exe,files,product=product)
    vhd=build_vhd(exe,files,product=product)
    verify_vhd(vhd,sd)
    out=Path(directory)
    out.mkdir(parents=True,exist_ok=True)
    (out/'AUTORUN.EXE').write_bytes(exe)
    if files:
        (out/product).mkdir(exist_ok=True)
        for key,data in files.items():(out/product/key).write_bytes(data)
    (out/'layout.json').write_text(json.dumps(layout,indent=2))
    (out/(name.lower()+'.s')).write_text(asm)
    (out/(name+'-SD.zip')).write_bytes(sd)
    (out/(name+'.vhd')).write_bytes(vhd)
    with zipfile.ZipFile(out/(name+'-PocketHLE.zip'),'w') as archive:
        archive.writestr(zipfile.ZipInfo(name+'.vhd'),vhd,compress_type=zipfile.ZIP_DEFLATED)
    if review:
        report=gcr.packaged(review,product,files)
        (out/'gcr-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return exe

def create(directory,*,shared=False,template="basic",product=None):
    """Create a new source folder without overwriting an existing project."""
    titles=dict(basic='FirstScene',racing='RidgeRun',fps='SignalYard',
                tactical='Cold Relay',derby='Iron Oval')
    if template not in titles:
        raise ValueError("Unknown starter template")
    if product is not None and not re.fullmatch("GZGA[0-9]{6}",product):
        raise ValueError("Expected GZGA plus six digits")
    templates = Path(__file__).parent / "templates"
    source = TEMPLATE if template == "basic" else (templates / (template+".py")).read_text()
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=False)
    if not shared:
        dest=root/'giz3d'
        dest.mkdir()
        for src in Path(__file__).parent.iterdir():
            if src.is_file() and src.suffix in ('.py','.json') and not src.name.startswith('test_'):
                shutil.copyfile(src,dest/src.name)
        shutil.copytree(templates, dest / 'templates', ignore=shutil.ignore_patterns('__pycache__'))
    profile=gcr.defaults(titles[template])
    if template in ('tactical','derby'):
        profile['product']={'tactical':'GZGA200070','derby':'GZGA200071'}[template]
    if product:profile['product']=product
    (root/'gcr.json').write_text(json.dumps(profile,indent=2)+'\n')
    (root/'main.py').write_text(source,encoding='utf-8')
    (root/'requirements.txt').write_text('numpy>=2.0\nscipy>=1.13\nPillow>=10\n')

TEMPLATE='''"""Starter scene. Run python main.py and open the output directory."""
from pathlib import Path
from giz3d.scene import ColorMesh, build, ONE
from giz3d.project import export

# World coordinates, Y points up.
name = 'FirstScene'
a, b, c, d = (0, 360, 0), (-320, -200, 190), (320, -200, 190), (0, -200, -360)
mesh = ColorMesh.from_faces(
    [(a,b,c), (a,c,d), (a,d,b), (b,d,c)],
    [(80,202,190), (240,168,75), (53,140,200), (32,72,110)])

def draw(image, call, context):
    # These calls emit ARM instructions at build time.
    call('glTranslatex', 0, 0, -1460*ONE)
    call('glRotatex', 20*ONE, ONE, 0, 0)
    call('glRotatex', 35*ONE, 0, ONE, 0)
    mesh.draw(image, call)

if __name__ == '__main__':
    directory = Path(__file__).resolve().parent/'output'
    export(directory, name, build(name, draw, profile=directory.parent/'gcr.json'))
    print('Verified SD and VHD images in', directory)
'''
