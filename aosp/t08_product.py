"""Prepare the unsigned filesystem input to Android product image signing. Never flash this file."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import shutil
import stat
import struct
import subprocess
import zipfile

from boot import generate
from t08_sources import ASSET, inputs
import sys
from t08_debugfs import DebugFS, SELINUX_LABEL, digest, q, require, verify_aster_apk, verify_boot_zip
from t08_extract import SHA, SIZE

BASE = '991e120badc4d9bc6c960bc8513edaff1b80fdb1766f51b58b1204f78b7e2ae4'
APP = Path(__file__).resolve().parents[1] / 'outputs' / 'Aster'
FS_SIZE = 194417 * 4096
FEB_BASE = 'd3eadf9a91f8ab2363b69650a4b9a3fc9fc507e43def085e61985bff1c5b01a0'
FEB_OTA = '6191ad8f119a6e1c354c06aa5128c7ea412f6df2876b6a9700d2c83901c09942'
# Product hash -> source hash, signed partition length, ext4 length
PROFILES = {BASE: (SHA, SIZE, FS_SIZE), FEB_BASE: (FEB_OTA, 318386176, 76483 * 4096)}
HOME = '/app/AsterHome'
MEDIA = '/media/bootanimation.zip'
FACTORY = '/app/SN_and_MAC'
FACTORY_APK = FACTORY + '/SN_and_MAC.apk'
FACTORY_SHA = 'be133f82e2dbf81bff1062acb38899fcaa99d789b3a29a4f3d41a806f3db1591'


def _assert_private_regular(path: Path, expected_size: int):
    st = os.lstat(path)
    require(stat.S_ISREG(st.st_mode), f'Working copy is not a regular file: {path}')
    require(st.st_nlink == 1, f'Working copy must not be hardlinked: {path}')
    require(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o600, f'Working copy not private: {path}')
    require(st.st_size == expected_size, f'Unexpected working copy size: {st.st_size}')


def _zero_blocks_in_copy(fs: Path, blocks: list[int], block_size: int):
    if not blocks:
        return
    flags = os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(fs, flags)
    try:
        st = os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size == FS_SIZE, 'Invalid working copy fd')
        require(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o600, 'Non-private working copy fd')
        zeros = b'\x00' * block_size
        for blk in blocks:
            written = os.pwrite(fd, zeros, blk * block_size)
            require(written == block_size, f'Short zero-write at block {blk}')
        os.fsync(fd)
    finally:
        os.close(fd)


def _verify_factory_apk(dbg: DebugFS, wd: Path):
    st = dbg.stat(FACTORY_APK)
    require(st['type'] == 'regular' and st['links'] == 1, f'Unexpected factory APK inode: {st}')
    tmp = wd / 'factory_check.apk'
    try:
        dbg.dump(FACTORY_APK, tmp)
        require(digest(tmp) == FACTORY_SHA, 'Unexpected factory utility SHA-256')
    finally:
        tmp.unlink(missing_ok=True)


def _collect_tree(dbg: DebugFS, root: str) -> tuple[list[str], list[str]]:
    files, dirs = [], []
    for entry in dbg.ls(root):
        child = f"{root.rstrip('/')}/{entry['name']}"
        if entry['type'] == 'directory':
            sub_f, sub_d = _collect_tree(dbg, child)
            files.extend(sub_f)
            dirs.extend(sub_d)
        elif entry['type'] == 'regular':
            files.append(child)
        else:
            raise ValueError(f'Refusing to remove non-regular entry {child} ({entry["type"]})')
    dirs.append(root)
    return files, dirs


def exclude_factory(dbg: DebugFS, fs: Path, wd: Path):
    """Opt-in removal: zero file data blocks in the private working copy before unlinking."""
    _assert_private_regular(fs, FS_SIZE)
    _verify_factory_apk(dbg, wd)
    sb = dbg.stats()
    block_size, block_count = sb['block_size'], sb['block_count']
    require(block_size == 4096 and block_size * block_count == FS_SIZE, f'Unexpected ext4 geometry: {sb}')
    files, dirs = _collect_tree(dbg, FACTORY)
    require(set(files)=={FACTORY_APK, FACTORY+'/oat/arm/SN_and_MAC.odex',FACTORY+'/oat/arm/SN_and_MAC.vdex'}, 'Factory APK missing from tree')
    for path in files:
        st = dbg.stat(path)
        require(st['type'] == 'regular' and st['links'] == 1, f'Unsafe factory file inode {path}: {st}')
        blocks = dbg.data_blocks(path, st, block_size, block_count)
        require(len(blocks)==(st['size']+block_size-1)//block_size,'Incomplete extents')
        _zero_blocks_in_copy(fs, blocks, block_size)
        check = wd / 'zero_verify'
        try:
            dbg.dump(path, check)
            data = check.read_bytes()
            require(len(data) == st['size'] and not any(data), f'Data not zeroed before unlink: {path}')
        finally:
            check.unlink(missing_ok=True)
        dbg.run(f'rm {q(path)}', write=True)
    for d in dirs:
        dbg.run(f'rmdir {q(d)}', write=True)
    app_names = {e['name'] for e in dbg.ls('/app')}
    require('kodi' in app_names and 'SN_and_MAC' not in app_names, 'Factory exclusion verification failed')


def build(base: Path, dest: Path, exclude_factory_app: bool = False):
    require(not dest.exists() and not dest.is_symlink(), 'Choose a new output directory')
    require(not base.is_symlink() and base.is_file(), 'Expected a regular product image')
    stock = digest(base)
    require(stock in PROFILES, 'Unknown stock product image')
    source, size, fs_size = PROFILES[stock]
    require(base.stat().st_size == size, 'Unexpected partition size')
    require(not exclude_factory_app or stock == BASE, 'Factory exclusion is April-only')
    with base.open('rb') as src:
        src.seek(-64, 2)
        magic, version, _minor, length = struct.unpack('>4sIIQ', src.read(20))
        require((magic, version, length) == (b'AVBf', 1, fs_size), 'Unexpected product layout')

    with TemporaryDirectory(dir=dest.parent) as td:
        wd = Path(td).resolve()
        os.chmod(wd, 0o700)
        result = wd / 'result'
        result.mkdir(mode=0o700)
        fs = result / 'product.pre-avb.ext4'

        apk = wd / 'AsterHome.apk'
        shutil.copyfile(APP / 'Aster.apk', apk)
        apk_info = verify_aster_apk(apk)
        with zipfile.ZipFile(apk) as z:
            require(z.read(ASSET)==inputs(APP),'Source changed. Rebuild Aster.apk')
            require(z.read('assets/direct.html') == (APP / 'assets/direct.html').read_bytes(), 'Rebuild Aster.apk first')

        boot_zip = wd / 'bootanimation.zip'
        generate(boot_zip, compact=stock == FEB_BASE)
        boot_info = verify_boot_zip(boot_zip)

        if sys.platform == 'darwin':
            # Clone on APFS so the output only consumes space for changed blocks.
            subprocess.run(['/bin/cp','-c',base.resolve(),fs],check=True)
            fs.chmod(0o600)
            with fs.open('r+b') as dst:
                dst.truncate(length)
        else:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0)
            fd = os.open(fs, flags, 0o600)
            with base.open('rb') as src, os.fdopen(fd, 'wb') as dst:
                while dst.tell() < length:
                    buf = src.read(min(length - dst.tell(), 1 << 20))
                    require(bool(buf), 'Short read from base image')
                    dst.write(buf)
        _assert_private_regular(fs, fs_size)

        subprocess.run(['e2fsck', '-fn', str(fs)], cwd=wd, check=True, capture_output=True, text=True)
        dbg = DebugFS(fs, cwd=wd, allow_write=True)
        for parent in ('/app', '/media') if stock == FEB_BASE else ('/app', '/app/kodi', '/media'):
            dbg.verify_node(parent, file_type='directory', mode='0755', uid=0, gid=0, label=SELINUX_LABEL)

        require('AsterHome' not in {e['name'] for e in dbg.ls('/app')}, 'AsterHome already exists')
        require('bootanimation.zip' not in {e['name'] for e in dbg.ls('/media')}, 'bootanimation.zip already exists')

        if exclude_factory_app:
            exclude_factory(dbg, fs, wd)
            factory_meta = {'factory_utility_policy': 'excluded_zeroed',
                            'excluded_factory_utility': {'com.hotack.writesn': FACTORY_SHA}}
        else:
            _verify_factory_apk(dbg, wd)
            factory_meta = {'factory_utility_policy': 'retained',
                            'excluded_factory_utility': None,
                            'retained_factory_utility': {'com.hotack.writesn': FACTORY_SHA}}

        files = {HOME + '/AsterHome.apk': apk, MEDIA: boot_zip}
        dbg.run(f'mkdir {q(HOME)}', write=True)
        for path in [HOME, *files]:
            is_dir = path == HOME
            if not is_dir:
                dbg.run(f'write {q(str(files[path]))} {q(path)}', write=True)
            dbg.run(f'set_inode_field {q(path)} mode {"040755" if is_dir else "0100644"}', write=True)
            dbg.run(f'set_inode_field {q(path)} uid 0', write=True)
            dbg.run(f'set_inode_field {q(path)} gid 0', write=True)
            dbg.set_xattr(path, SELINUX_LABEL)
            dbg.verify_node(path, file_type='directory' if is_dir else 'regular',
                            mode='0755' if is_dir else '0644', uid=0, gid=0, label=SELINUX_LABEL)
            if not is_dir:
                verify_path = wd / 'readback'
                try:
                    dbg.dump(path, verify_path)
                    require(digest(verify_path) == digest(files[path]), f'Readback failed for {path}')
                finally:
                    verify_path.unlink(missing_ok=True)

        report = subprocess.run(['e2fsck', '-fn', str(fs)], cwd=wd, check=True, capture_output=True, text=True).stdout
        info = {
            'status': 'Unsigned product filesystem only. Do not flash.',
            'source_image_sha256': source,
            'stock_product_sha256': stock,
            'product_filesystem_sha256': digest(fs),
            'bytes': fs.stat().st_size,
            **factory_meta,
            'installed': {p: digest(f) for p, f in files.items()},
            'aster_apk': apk_info,
            'boot_animation': boot_info,
            'filesystem_check': report.strip().splitlines()[-1],
            'pending': [
                'OEM-authorized AVB signing and parent metadata',
                'super and vendor packaging',
                'hardware validation',
            ],
        }
        (result / 'manifest.json').write_text(json.dumps(info, indent=2) + '\n')
        dest.mkdir()
        for item in result.iterdir():
            item.rename(dest / item.name)
        print(json.dumps(info, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--exclude-factory', action='store_true',
                        help='Opt-in: zero file data blocks in working copy before removing SN_and_MAC')
    args = parser.parse_args()
    build(args.base, args.destination, exclude_factory_app=args.exclude_factory)
