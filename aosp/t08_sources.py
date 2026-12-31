"""Build input fingerprint embedded under the Aster APK signature."""
from hashlib import sha256
from pathlib import Path
import sys
import zipfile

ASSET = 'assets/aster-inputs.sha256'

def inputs(app):
    files = [app/'AndroidManifest.xml',app/'build.sh',*app.glob('*.java')]
    for folder in ('res','assets'):
        files.extend(p for p in (app/folder).rglob('*') if p.is_file() and not p.name.startswith('.'))
    return ''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(app)}\n' for p in sorted(files)).encode()

if __name__=='__main__':
    with zipfile.ZipFile(sys.argv[1],'a') as apk:
        if ASSET in apk.namelist():
            raise ValueError('Expected a fresh unsigned package')
        apk.writestr(ASSET,inputs(Path.cwd()))
