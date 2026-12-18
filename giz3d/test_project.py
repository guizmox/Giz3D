import unittest,tempfile,zipfile
from pathlib import Path
from .project import create,export
from .scene import build
from .fat16 import verify_vhd

class ProjectTest(unittest.TestCase):
    def test_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'app'
            create(root)
            compile((root/'main.py').read_text(),'main.py','exec')
            self.assertTrue((root/'giz3d/ce420.json').is_file())
            with self.assertRaises(FileExistsError):create(root)
            other=Path(d)/'partage'
            create(other,shared=True)
            self.assertFalse((other/'giz3d').exists())

    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            export(root,'App',(b'payload',{},'text',None))
            with zipfile.ZipFile(root/'App-PocketHLE.zip') as archive:
                vhd=archive.read('App.vhd')
            self.assertEqual(verify_vhd(vhd,(root/'App-SD.zip').read_bytes()),{'AUTORUN.EXE':b'payload'})
            with self.assertRaises(ValueError):export(root,'../app',())

    def test_validation(self):
        for params in [dict(interval=33.5),dict(size=(4.5,12)),dict(lens=(5,1,1,5.00000001))]:
            with self.assertRaises(ValueError):build('App',None,**params)

    def test_imports(self):
        # Keep the library usable if no project modules are on the search path.
        import ast,sys
        allowed=sys.stdlib_module_names | {'giz3d','numpy','scipy','PIL'}
        for path in Path(__file__).parent.glob('*.py'):
            for node in ast.walk(ast.parse(path.read_bytes())):
                if isinstance(node,ast.Import):
                    names=[a.name for a in node.names]
                elif isinstance(node,ast.ImportFrom) and not node.level:
                    names=[node.module]
                else:continue
                for name in names:self.assertIn(name.split('.')[0],allowed,path.name)

    def test_follow(self):
        from .follow_arm import sweep,ease
        with self.assertRaises(ValueError):sweep(1,2,width=33)
        with self.assertRaises(ValueError):ease(1,elapsed=2,paused=8,pitch=8)
        code=sweep(65536,70000,steps=4,width=128,depth=517,cell=32,origin=(0,-256),
                   step=48,label="Cam")
        code+='\n'+ease(70100,elapsed=0,paused=4,pitch=11,high_degrees=42,label="Cam")
        self.assertIn('CamcheckBehind:',code)
        try:from .armv4t import assemble
        except OSError:self.skipTest('LLVM 17 required')
        self.assertTrue(assemble('.syntax unified\n.arm\n.text\n'+code+'\n.ltorg\n'))
