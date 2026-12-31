"""Prepare a new, self-contained AOSP source directory without copying device state."""
from pathlib import Path
import argparse, hashlib, shutil, tempfile
HERE = Path(__file__).resolve().parent
APP = HERE.parent/'outputs'/'Aster'
FILES = ['AndroidManifest.xml','Home.java','Shell.java','Keys.java','Direct.java',
         'Picture.java','Bridge.java','assets/direct.html','assets/ZXing-LICENSE.txt',
         'res/xml/keyboard.xml']
SHA = '8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82'
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='new directory, e.g. vendor/aster/home')
    parser.add_argument('--zxing', type=Path, help='ZXing Core 3.5.3 jar')
    parser.add_argument('--emulator',action='store_true',help='include Android 11 emulator product and boot animation')
    args = parser.parse_args()
    dst = args.destination.parent.resolve()/args.destination.name
    if args.emulator and tuple(dst.parts[-3:])!=('vendor','aster','home'):
        parser.error('Emulator product must be staged in vendor/aster/home')
    if dst.exists() or dst.is_symlink():
        parser.error('Choose a new destination. Existing files are never overwritten.')
    cache = Path.home()/'.gradle/caches/modules-2/files-2.1/com.google.zxing/core/3.5.3'
    jar = args.zxing or next(cache.glob('*/core-3.5.3.jar'), None)
    if not jar or not jar.is_file() or hashlib.sha256(jar.read_bytes()).hexdigest()!=SHA:
        parser.error('Supply the matching ZXing Core 3.5.3 jar with --zxing.')
    inputs = {name:APP/name for name in FILES}
    inputs.update({'Android.bp':HERE/'Android.bp','aster.mk':HERE/'aster.mk','core-3.5.3.jar':jar})
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        tree = Path(tmp)/'home'
        for name, source in inputs.items():
            target = tree/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
        if args.emulator:
            from boot import generate
            for name in ['AndroidProducts.mk','aster_x86_64.mk']:
                shutil.copyfile(HERE/name,tree/name)
            generate(tree/'bootanimation.zip')
        tree.rename(dst)
    print(dst)
if __name__=='__main__':
    main()
