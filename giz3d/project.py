"""Project bootstrap and reproducible export. Does not read external assets."""
from pathlib import Path
import json,re,shutil,zipfile
from .fat16 import build_sd,build_vhd,verify_vhd

def export(directory,name,result,*,files=None,product=None):
    """Write a linked scene, optional asset bank and matching disk images."""
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):
        raise ValueError('use a simple file stem')
    exe,layout,asm,_=result
    exe=bytes(exe)
    sd=build_sd(exe,files,product=product)
    vhd=build_vhd(exe,files,product=product)
    verify_vhd(vhd,sd)
    out=Path(directory)
    out.mkdir(parents=True,exist_ok=True)
    (out/'AUTORUN.EXE').write_bytes(exe)
    (out/'layout.json').write_text(json.dumps(layout,indent=2))
    (out/(name.lower()+'.s')).write_text(asm)
    (out/(name+'-SD.zip')).write_bytes(sd)
    (out/(name+'.vhd')).write_bytes(vhd)
    with zipfile.ZipFile(out/(name+'-PocketHLE.zip'),'w') as archive:
        archive.writestr(zipfile.ZipInfo(name+'.vhd'),vhd,compress_type=zipfile.ZIP_DEFLATED)
    return exe

def create(directory,*,shared=False,template="basic"):
    """Create a new source folder without overwriting an existing project."""
    if template not in ("basic", "racing", "fps"):
        raise ValueError("Unknown starter template")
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
    export(directory, name, build(name, draw))
    print('Verified SD and VHD images in', directory)
'''
