"""Verify the exported Aster product filesystem without mounts or a connected device."""
import argparse
import json
import subprocess
import zipfile
from tempfile import TemporaryDirectory
from pathlib import Path
from t08_product import digest, require, HOME, MEDIA, FS_SIZE, BASE, SHA

def check(path):
    data=json.loads((path/'manifest.json').read_text())
    fs=(path/'product.pre-avb.ext4').resolve()
    require(data['source_image_sha256']==SHA and data['stock_product_sha256']==BASE,'Wrong base')
    require(fs.stat().st_size==FS_SIZE and digest(fs)==data['product_filesystem_sha256'],'Unexpected filesystem')
    subprocess.run(['e2fsck','-fn',fs],check=True)
    apps=subprocess.check_output(['debugfs','-R','ls -p /app',fs],text=True)
    require('/AsterHome/' in apps and '/SN_and_MAC/' not in apps,'Unexpected factory utility')
    with TemporaryDirectory() as td:
        for name in [HOME+'/AsterHome.apk',MEDIA]:
            f=Path(td)/Path(name).name
            subprocess.run(['debugfs','-R',f'dump {name} {f.name}',fs],cwd=td,check=True)
            require(digest(f)==data['installed'][name],name)
            if name==MEDIA:
                with zipfile.ZipFile(f) as z:
                    require(z.testzip() is None and len(z.namelist())==85,'Boot animation corrupted')
                    require(all(i.compress_type==0 for i in z.infolist()),'Compressed frames')
            else:
                subprocess.run(['apksigner','verify',f],check=True)
                out=subprocess.check_output(['aapt2','dump','badging',f],text=True)
                require("package: name='local.aster.tv'" in out,'Wrong app')
    print('Verified Aster APK and 84 boot frames. Unsigned filesystem only.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    check(p.parse_args().folder)
