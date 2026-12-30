"""Verify the exported Aster product filesystem without mounts or a connected device."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from t08_debugfs import DebugFS, SELINUX_LABEL, digest, require, verify_aster_apk, verify_boot_zip
from t08_product import BASE, FACTORY_APK, FACTORY_SHA, PROFILES, HOME, MEDIA


def check(path: Path):
    data = json.loads((path / 'manifest.json').read_text())
    fs = path / 'product.pre-avb.ext4'
    stock = data['stock_product_sha256']
    require(stock in PROFILES and data['source_image_sha256'] == PROFILES[stock][0], 'Wrong base image')
    require(stock == BASE or not data.get('excluded_factory_utility'), 'Unexpected exclusion')
    require(not fs.is_symlink() and fs.is_file(), 'Filesystem image must be a regular file')
    require(fs.stat().st_size == PROFILES[stock][2] and digest(fs) == data['product_filesystem_sha256'], 'Unexpected filesystem')
    subprocess.run(['e2fsck', '-fn', str(fs)], check=True, capture_output=True, text=True)

    dbg = DebugFS(fs, allow_write=False)
    for d in ('/app', '/media', HOME):
        dbg.verify_node(d, file_type='directory', mode='0755', uid=0, gid=0, label=SELINUX_LABEL)

    app_names = {e['name'] for e in dbg.ls('/app')}
    require('AsterHome' in app_names, 'Missing /app/AsterHome')

    with TemporaryDirectory() as td:
        tmp = Path(td)
        excluded = data.get('excluded_factory_utility')
        if excluded:
            require(excluded == {'com.hotack.writesn': FACTORY_SHA}, 'Unexpected excluded factory record')
            require('SN_and_MAC' not in app_names, 'Factory utility still present despite exclusion')
        else:
            require('SN_and_MAC' in app_names, 'Factory utility missing despite default retain policy')
            fac = tmp / 'SN_and_MAC.apk'
            dbg.dump(FACTORY_APK, fac)
            require(digest(fac) == FACTORY_SHA, 'Retained factory utility SHA-256 mismatch')

        for name in (HOME + '/AsterHome.apk', MEDIA):
            dbg.verify_node(name, file_type='regular', mode='0644', uid=0, gid=0, label=SELINUX_LABEL)
            out = tmp / Path(name).name
            dbg.dump(name, out)
            require(digest(out) == data['installed'][name], f'Hash mismatch for {name}')
            if name == MEDIA:
                require(verify_boot_zip(out)==data['boot_animation'],'Boot metadata mismatch')
            else:
                require(verify_aster_apk(out)==data['aster_apk'],'Launcher metadata mismatch')

    state = 'excluded' if data.get('excluded_factory_utility') else 'retained'
    print(f'Verified Aster APK, 84 boot PNGs, modes/xattrs, and factory app ({state}). Unsigned filesystem only.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    check(p.parse_args().folder)
