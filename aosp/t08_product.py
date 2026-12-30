"""Prepare the unsigned filesystem input to Android product image signing. Never flash this file."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import zipfile

from boot import generate
from t08_extract import SHA, SIZE

BASE = '991e120badc4d9bc6c960bc8513edaff1b80fdb1766f51b58b1204f78b7e2ae4'
APP = Path(__file__).resolve().parents[1]/'outputs'/'Aster'
FS_SIZE = 194417 * 4096
HOME = '/app/AsterHome'
MEDIA = '/media/bootanimation.zip'

FACTORY = '/app/SN_and_MAC'
FACTORY_SHA = 'be133f82e2dbf81bff1062acb38899fcaa99d789b3a29a4f3d41a806f3db1591'

def exclude_factory(dbg,wd):
    # Exact April factory identifier utility. Package reports on other models
    # do not establish that this version contains a proxy.
    dbg('dump '+FACTORY+'/SN_and_MAC.apk factory.apk')
    require(digest(wd/'factory.apk')==FACTORY_SHA,'Unexpected factory utility')
    for rel in ('oat/arm/SN_and_MAC.odex','oat/arm/SN_and_MAC.vdex','SN_and_MAC.apk'):
        dbg('rm '+FACTORY+'/'+rel,True)
    for rel in ('/oat/arm','/oat',''):
        dbg('rmdir '+FACTORY+rel,True)
    apps=dbg('ls -p /app')
    require('/kodi/' in apps and '/SN_and_MAC/' not in apps,'Factory exclusion failed')

def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as src:
        for data in iter(lambda: src.read(1<<20), b''):
            sha.update(data)
    return sha.hexdigest()

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def build(base, dest):
    require(not dest.exists() and not dest.is_symlink(), 'Choose a new output directory')
    require(base.is_file() and base.stat().st_size == SIZE and digest(base)==BASE,
            'Expected original April product_a')
    with base.open('rb') as src:
        src.seek(-64,2)
        magic,version,minor,length = struct.unpack('>4sIIQ',src.read(20))
        require((magic,version,length)==(b'AVBf',1,FS_SIZE),'Unexpected product layout')
    with TemporaryDirectory(dir=dest.parent) as td:
        wd = Path(td).resolve()
        result = wd/'result'
        result.mkdir()
        fs = result/'product.pre-avb.ext4'
        def run(*args):
            return subprocess.run(args,cwd=wd,check=True,capture_output=True,text=True).stdout
        def dbg(cmd, write=False):
            return run('debugfs',*(['-w'] if write else []),'-R',cmd,fs)
        apk = wd/'AsterHome.apk'
        shutil.copyfile(APP/'Aster.apk',apk)
        run('apksigner','verify',apk)
        with zipfile.ZipFile(apk) as z:
            require(z.read('assets/direct.html')==(APP/'assets/direct.html').read_bytes(),
                    'Rebuild Aster.apk first')
        generate(wd/'bootanimation.zip')
        # Copy only the filesystem bytes. Old hash trees, FEC and signatures
        # describe stock content and do not belong in a signing input.
        with base.open('rb') as src,fs.open('xb') as dst:
            while dst.tell()<length:
                buf=src.read(min(length-dst.tell(),1<<20))
                require(buf,'Short read')
                dst.write(buf)
        run('e2fsck','-fn',fs)
        dbg('ea_get -f label /app/kodi security.selinux')
        label=(wd/'label').read_bytes()
        require(label==b'u:object_r:system_file:s0\0','Unexpected product context')
        files = {HOME+'/AsterHome.apk':apk, MEDIA:wd/'bootanimation.zip'}
        require('AsterHome' not in dbg('ls /app') and 'bootanimation.zip' not in dbg('ls /media'),
                'Product path already exists')
        exclude_factory(dbg,wd)
        dbg('mkdir '+HOME,True)
        for path in [HOME,*files]:
            if path in files:
                dbg('write '+files[path].name+' '+path,True)
            mode = '040755' if path==HOME else '0100644'
            dbg('set_inode_field '+path+' mode '+mode,True)
            dbg('ea_set -f label '+path+' security.selinux',True)
            stat=dbg('stat '+path)
            require('Mode:  0'+mode[-3:] in stat and 'User:     0   Group:     0' in stat,stat)
            check=wd/'readlabel'
            dbg('ea_get -f readlabel '+path+' security.selinux')
            require(check.read_bytes()==label,'Incorrect label')
            check.unlink()
            if path in files:
                dbg('dump '+path+' verify')
                require(digest(wd/'verify')==digest(files[path]),'Readback failed')
                (wd/'verify').unlink()
        report=run('e2fsck','-fn',fs)
        info={'status':'Unsigned product filesystem only. Do not flash.',
              'source_image_sha256':SHA,'stock_product_sha256':BASE,
              'product_filesystem_sha256':digest(fs),'bytes':fs.stat().st_size,
              'excluded_factory_utility':{'com.hotack.writesn':FACTORY_SHA},
              'installed':{p:digest(f) for p,f in files.items()},
              'filesystem_check':report.strip().splitlines()[-1],
              'pending':['OEM-authorized AVB signing and parent metadata','super and vendor packaging','hardware validation']}
        (result/'manifest.json').write_text(json.dumps(info,indent=2)+'\n')
        dest.mkdir()
        for item in result.iterdir():
            item.rename(dest/item.name)
        print(json.dumps(info,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base',type=Path)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    build(args.base,args.destination)
