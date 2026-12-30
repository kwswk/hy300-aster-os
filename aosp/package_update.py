"""Package an existing signed launcher update with a clean Mac companion, never local state."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from t08_sources import ASSET, inputs
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT/'outputs/Aster'
FILES = ['Aster.apk','Install Aster OS.command','Start Remote.command','Stop Remote.command',
         'Restore Home.command','controls.py','optics.py','projection.py','remote.py','qr.swift','remote.html']
NOTES = """Aster OS 6.2 • Mac updater for the existing HY300 installation

Use the current Aster project installer on your original Mac to keep saved Mac profiles.
This portable copy starts with a separate empty profile folder. It includes no keys or tokens.

For a paired HY300 running Aster at 192.168.1.212 on a trusted private network,
extract this folder, leave the projector on Aster Home and open
outputs/Aster/Install Aster OS.command on the Mac. Keep the folder in place for the helper.
The installer needs /opt/homebrew/bin/adb, /opt/homebrew/bin/python3 and Swift.
Refresh the phone remote after updating. Avoid entering secrets over HTTP.

This updates the launcher and helper only. It does not replace the Android system,
change factory apps or install a firmware image.
"""
def package():
    apk = APP/'Aster.apk'
    subprocess.run(['apksigner','verify',apk],check=True)
    subprocess.run(['zipalign','-c','4',apk],check=True)
    with ZipFile(apk) as z:
        if z.read(ASSET)!=inputs(APP):
            raise ValueError('Rebuild the launcher first')
    for name in FILES:
        p=APP/name
        if p.is_symlink() or not p.is_file():
            raise ValueError(name)
        if name.endswith('.command'):
            subprocess.run(['bash','-n',p],check=True)
        if name.endswith('.py'):
            compile(p.read_bytes(),str(p),'exec')
    dst=ROOT/'outputs/Aster-Mac-Update.zip'
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        stage=Path(tmp)/dst.name
        with ZipFile(stage,'x',ZIP_DEFLATED) as z:
            z.writestr('Aster-Update/Read me.txt',NOTES)
            for name in FILES:
                z.write(APP/name,'Aster-Update/outputs/Aster/'+name)
        with ZipFile(stage) as z:
            if z.testzip() or len(z.namelist())!=len(FILES)+1:
                raise ValueError('Update package verification failed')
        stage.replace(dst)
    print(dst)
if __name__=='__main__':
    package()
