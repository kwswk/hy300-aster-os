"""Offline staging and boot frame regression tests, no ADB or connected device."""
from pathlib import Path
from tempfile import TemporaryDirectory
import io, subprocess, sys, zipfile
from PIL import Image
from stage import HERE, APP, FILES

def check():
    with TemporaryDirectory() as tmp:
        home=Path(tmp)/'vendor/aster/home'
        cmd=[sys.executable,'-B',str(HERE/'stage.py'),'--emulator',str(home),*sys.argv[1:]]
        subprocess.run(cmd,check=True)
        files={p.relative_to(home).as_posix() for p in home.rglob('*') if p.is_file()}
        assert files==set(FILES)|{'Android.bp','core-3.5.3.jar','AndroidProducts.mk','aster.mk','aster_x86_64.mk','bootanimation.zip'}
        assert all((home/f).read_bytes()==(APP/f).read_bytes() for f in FILES)
        assert subprocess.run(cmd,capture_output=True).returncode!=0
        with zipfile.ZipFile(home/'bootanimation.zip') as z:
            assert z.read('desc.txt').splitlines()==[b'512 192 24',b'p 1 0 part0',b'p 0 0 part1']
            assert z.namelist()==['desc.txt']+[f'part{i}/{j:04}.png' for i,n in enumerate([36,48]) for j in range(n)]
            assert z.testzip() is None
            for entry in z.infolist()[1:]:
                assert entry.compress_type==zipfile.ZIP_STORED
                with Image.open(io.BytesIO(z.read(entry))) as frame:
                    assert frame.size==(512,192)
                    frame.verify()
        alternate=Path(tmp)/'relative/vendor/aster'
        alternate.mkdir(parents=True)
        subprocess.run(cmd[:4]+['home']+[str(Path(arg).resolve()) if not arg.startswith('--') else arg for arg in sys.argv[1:]],cwd=alternate,check=True)
        assert (alternate/'home/Android.bp').is_file()
        print('Verified emulator inputs, overwrite refusal and 84 boot frames.')
if __name__=='__main__':check()
