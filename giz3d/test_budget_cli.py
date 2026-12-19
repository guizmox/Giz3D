import io
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .__main__ import report


class BudgetCliTests(unittest.TestCase):
    def test_mixed_reports(self):
        with TemporaryDirectory() as root:
            log=Path(root)/'old.log'
            log.write_text('Texture bytes 10\nVIEW 0 64 3750\nTour OK\n')
            path=Path(root)/'metrics.csv'
            header='frame,draws,triangles,upload_B,arm_steps\n0,59,3800,223914,850000\n'
            out=io.StringIO()
            with redirect_stdout(out):
                path.write_text(header+'1,31,3456,0,5000\n2,58,3798,0,7000\n')
                self.assertEqual(report([log,path]),0)
                self.assertIn('mean 6000, p95 6900, peak 7000',out.getvalue())
                for high in ('60,3000,0','58,3801,0','30,2000,1'):
                    path.write_text(header+f'1,{high},5000\n')
                    self.assertEqual(report([path,log]),1)
                for bad in ('','1,-1,3000,0,1','2,30,3000,0,1','1,30,3000,0'):
                    path.write_text(header+bad)
                    with self.assertRaises(ValueError):
                        report([path])
