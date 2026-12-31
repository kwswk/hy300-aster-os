"""Offline regression tests with synthetic data. No connected device or vendor files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock
from subprocess import CompletedProcess
from zipfile import ZipFile
from io import BytesIO
import sys

from t08_debugfs import DebugFS, verify_boot_zip
from t08_extract import extract
from t08_sources import inputs
from boot import generate
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'work'))
from auditapps import IOCMatcher, Limits, _scan_archive


class T08Tests(TestCase):
    def test_debugfs_zero_exit(self):
        result=CompletedProcess([],0,'','debugfs 1.47.4 (6-Mar-2025)\nFile not found\n')
        with mock.patch('t08_debugfs.subprocess.run',return_value=result):
            db=DebugFS(Path('unused'))
            with self.assertRaises(RuntimeError):
                db.run('ls /missing')
            with self.assertRaises(PermissionError):
                db.run('invalid',write=True)
            result.stderr='debugfs 1.47.4 (6-Mar-2025)\n'
            self.assertEqual(db.run('ls /'),'')

    def test_bad_source(self):
        with self.assertRaises(ValueError):
            extract(BytesIO(bytes(50176)),BytesIO())

    def test_stale_sources(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            for name in ('build.sh','AndroidManifest.xml','Home.java'):
                (root/name).write_text('old')
            old=inputs(root)
            (root/'Home.java').write_text('new')
            self.assertNotEqual(old,inputs(root))

    def test_feb_animation_budget(self):
        with TemporaryDirectory() as td:
            path = Path(td) / 'compact.zip'
            generate(path, compact=True)
            self.assertEqual(verify_boot_zip(path)['frames'], 84)
            self.assertLess(path.stat().st_size, 128 * 4096)

    def test_bad_descriptor_and_frame(self):
        with TemporaryDirectory() as td:
            src=Path(td)/'good.zip'
            generate(src)
            self.assertEqual(verify_boot_zip(src)['frames'],84)
            for bad in ('desc.txt','part0/0000.png'):
                dst=Path(td)/'bad.zip'
                with ZipFile(src) as z, ZipFile(dst,'w') as out:
                    for name in z.namelist():
                        out.writestr(name,b'wrong' if name==bad else z.read(name))
                with self.assertRaises((ValueError,OSError)):
                    verify_boot_zip(dst)

    def test_archive_limits_and_utf16(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            nested=BytesIO()
            with ZipFile(nested,'w') as z:
                z.writestr('resources.arsc','ExampleFlag'.encode('utf-16le'))
            src=root/'app.zip'
            with ZipFile(src,'w') as z:
                z.writestr('assets/data',nested.getvalue())
            for depth in (0,2):
                hits,omitted,errors=set(),[],[]
                _scan_archive(src,IOCMatcher(['exampleflag']),Limits(max_depth=depth),
                              [1<<20],[0],0,'sample','',hits,omitted,errors,root)
                self.assertFalse(errors)
                self.assertEqual(bool(omitted),depth==0)
                if depth:
                    self.assertIn('exampleflag',hits)

if __name__=='__main__':
    main()
