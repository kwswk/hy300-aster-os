"""Assemble a local February engineering bundle from verified OTA partitions."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile

from t08_check import check
from t08_debugfs import digest, require
from t08_product import FEB_BASE, FEB_OTA

# Exact targets from the vendor delta manifest, indexed by partition.
TARGETS = {
    'product': (318386176, 'd3eadf9a91f8ab2363b69650a4b9a3fc9fc507e43def085e61985bff1c5b01a0'),
    'system': (953520128, '33602823627d9221895deb3602384e9b79147211810914861797cb8ed7b0b223'),
    'vendor': (115920896, '9072f10a86cf1a23f8eaf1b44f610e4c98420256793b44817a5f975a4b19f023'),
    'boot': (67108864, '0063c24a2045c5c5a92211ad1b40f93182a34fabf407a0455220f6319415575e'),
    'vendor_boot': (33554432, '9e05072df4a8e49dabeeb5cfcd4b250517799c30835f521d341ae5cb675126f5'),
    'dtbo': (2097152, 'f51ec76b77f63ed8513c6eb079d29fe3596aeaf77b2b89ab8a785f14b759c383'),
    'vbmeta': (4096, '7ecc9e6bbd07f32e29722ac170be6886142fa5af8566621087e5a414b3f6ce91'),
    'vbmeta_vendor': (4096, 'da438d54557f7892938b95d0dba7659b30858a6c10ebf3403c149ef01de7d30b'),
    'vbmeta_system': (4096, '5f649f92adc2a2dfee7d94f073fcabfbaca16af1c9ef124ff32a5a1944973f36'),
    'custom': (692224, 'd7d933ab4e702991783fe106389c4773949ac49bb52a579f3f337fe608962f70'),
}


def bundle(ota, stock, aster, output):
    require(not output.exists() and not output.is_symlink(), 'Choose a new archive')
    require(digest(ota) == FEB_OTA, 'Wrong update ZIP')
    check(aster)
    manifest = json.loads((aster / 'manifest.json').read_text())
    require(manifest['stock_product_sha256'] == FEB_BASE, 'Expected February product')
    entries = {}
    for name, (size, expected) in TARGETS.items():
        src = stock / (name + '.img')
        require(src.is_file() and not src.is_symlink() and src.stat().st_size == size
                and digest(src) == expected, f'Wrong stock {name}')
        entries['stock-reference/' + src.name] = (src, expected)
    entries['aster/product.pre-avb.ext4'] = (
        aster / 'product.pre-avb.ext4', manifest['product_filesystem_sha256'])
    entries['aster/manifest.json'] = (aster / 'manifest.json', digest(aster / 'manifest.json'))
    with TemporaryDirectory(dir=output.parent) as wd:
        tmp = Path(wd) / 'engineering.zip'
        with zipfile.ZipFile(tmp, 'x', zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            z.writestr('README.txt', 'Aster HY300 February 2025 engineering inputs only. Do not flash.\n'
                       'stock-reference is unmodified vendor firmware from the incremental OTA.\n'
                       'Stock verification records cover stock partitions only.\n'
                       'aster contains a replacement product filesystem awaiting signing, '
                       'parent metadata, packaging and device testing.\n')
            for path, (src, _) in entries.items():
                z.write(src, path)
            z.writestr('SHA256SUMS', ''.join(f'{sha}  {path}\n' for path, (_, sha) in entries.items()))
        with zipfile.ZipFile(tmp) as z:
            import hashlib
            for path, (_, expected) in entries.items():
                with z.open(path) as stream:
                    require(hashlib.file_digest(stream, 'sha256').hexdigest() == expected, path)
        os.link(tmp, output)
    print(digest(output), output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('ota', 'stock', 'aster', 'output'):
        parser.add_argument(arg, type=Path)
    bundle(**vars(parser.parse_args()))
