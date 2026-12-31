"""Sign an offline HY300 development partition set with a separate lab key."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from feb_bundle import TARGETS
from t08_debugfs import digest, require
from t08_check import check
from t08_product import FEB_BASE


def build(tool, stock, aster, key, dest):
    require(digest(tool) == '1f1fddd2764eba76dc659415406062251edcf2eb6b4e83b0f01d0224cd631281',
            'Expected AOSP android-14.0.0_r1 avbtool.py')
    require(key.is_file() and not key.is_symlink() and not key.stat().st_mode & 0o077,
            'Expected a private development PEM with mode 0600')
    require(not dest.exists() and not dest.is_symlink(), 'Use a fresh destination')
    check(aster)
    require(json.loads((aster / 'manifest.json').read_text())['stock_product_sha256'] == FEB_BASE,
            'Wrong Aster base')
    for name, (_, expected) in TARGETS.items():
        require(digest(stock / (name+'.img')) == expected, 'Unexpected stock '+name)

    def avb(*args):
        subprocess.run([sys.executable, '-B', tool, *args], check=True)

    def chains(image, root, wd):
        data = image.read_bytes()
        result = []
        for name, location in [('vbmeta_system', 1), ('vbmeta_vendor', 2)]:
            child = (root / (name+'.img')).read_bytes()
            # AVB's auxiliary block contains the child public key.
            def number(offset):
                return int.from_bytes(child[offset:offset+8], 'big')
            offset = 256 + number(12) + number(64)
            pub = child[offset:offset+number(72)]
            require(len(pub) == 520 and pub in data, 'Unexpected child key')
            path = wd / (name+'.avbpubkey')
            path.write_bytes(pub)
            result.extend(['--chain_partition', f'{name}:{location}:{path}'])
        return result

    with TemporaryDirectory(dir=dest.parent) as tmp:
        wd = Path(tmp)
        out = wd / 'development'
        out.mkdir()
        avb('verify_image', '--image', stock/'vbmeta.img', '--follow_chain_partitions')
        for name in TARGETS.keys() - {'product', 'vbmeta'}:
            shutil.copyfile(stock/(name+'.img'), out/(name+'.img'))
        product = out/'product.img'
        shutil.copyfile(aster/'product.pre-avb.ext4', product)
        avb('add_hashtree_footer', '--image', product, '--partition_name', 'product',
            '--partition_size', str(TARGETS['product'][0]), '--hash_algorithm', 'sha1',
            '--fec_num_roots', '2', '--prop', 'com.android.build.product.os_version:11',
            '--prop', 'com.android.build.product.security_patch:2022-02-05',
            '--prop', 'com.android.build.product.fingerprint:Aster/HY300/T08:11/RP1A.201005.006/20250220:userdebug/dev-keys')
        args = chains(stock/'vbmeta.img', stock, wd)
        for name in ('boot', 'dtbo', 'vendor_boot', 'product'):
            args.extend(['--include_descriptors_from_image', out/(name+'.img')])
        avb('make_vbmeta_image', '--algorithm', 'SHA256_RSA2048', '--key', key,
            '--padding_size', '4096', '--output', out/'vbmeta.img', *args)
        for name, (size, _) in TARGETS.items():
            require((out/(name+'.img')).stat().st_size == size, 'Size changed for '+name)
        avb('verify_image', '--image', out/'vbmeta.img', '--key', key,
            *['--expected_chain_partition' if arg == '--chain_partition' else arg for arg in args[:4]])
        avb('verify_image', '--image', out/'vbmeta.img', '--follow_chain_partitions')
        avb('extract_public_key', '--key', key, '--output', out/'development.avbpubkey')
        (out/'README.txt').write_text('Offline development images only. Locked stock hardware does not trust this key. Do not flash.\n')
        (out/'SHA256SUMS').write_text(''.join(f'{digest(f)}  {f.name}\n' for f in sorted(out.iterdir())))
        out.rename(dest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('tool', 'stock', 'aster', 'key', 'dest'):
        parser.add_argument(name, type=Path)
    build(**vars(parser.parse_args()))
