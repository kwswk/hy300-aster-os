"""Read-only defensive inventory of ext4 Android partition artifacts (no mounts)."""
from pathlib import Path
import argparse
import json
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aosp'))
from t08_debugfs import DebugFS  # noqa: E402

_SO_RE = re.compile(r'\.so(?:\.\d+)*$')
_JAVA_EXTS = ('.jar', '.dex', '.odex', '.vdex', '.oat', '.art')
_INIT_EXTS = ('.rc', '.sh', '.prop')
_CONFIG_DIRS = ('/etc/init/', '/etc/permissions/', '/etc/sysconfig/', '/etc/selinux/')


def classify(path: str, entry: dict) -> str:
    if entry['type'] == 'symlink':
        return 'symlink'
    if entry['type'] != 'regular':
        return 'special'
    low = path.lower()
    name = entry['name'].lower()
    if low.endswith('.apk'):
        return 'apk'
    if low.endswith(('.apex', '.capex')):
        return 'apex'
    if low.endswith(_JAVA_EXTS):
        return 'java_art'
    if low.endswith(_INIT_EXTS) or any(d in low for d in _CONFIG_DIRS) or 'file_contexts' in name or 'sepolicy' in name:
        return 'init_config'
    mode_bits = int(entry['mode'], 8)
    if _SO_RE.search(name) or (mode_bits & 0o111) or '/bin/' in low or '/xbin/' in low:
        return 'native'
    return 'other'


def inventory(image: Path, roots: list[str], *, max_depth: int = 32, include_other: bool = False) -> dict:
    dbg = DebugFS(image, allow_write=False)
    entries, omissions, errors = [], [], []
    visited_dirs: set[int] = set()
    skipped_other = 0

    def walk(cur: str, depth: int):
        nonlocal skipped_other
        try:
            st = dbg.stat(cur)
        except Exception as exc:
            errors.append({'path': cur, 'error': str(exc)})
            return
        if st['type'] != 'directory':
            errors.append({'path': cur, 'error': f'Root is not a directory ({st["type"]})'})
            return
        if st['inode'] in visited_dirs:
            omissions.append({'path': cur, 'reason': f'directory_inode_cycle:{st["inode"]}'})
            return
        if depth > max_depth:
            omissions.append({'path': cur, 'reason': f'max_depth_exceeded:{max_depth}'})
            return
        visited_dirs.add(st['inode'])
        try:
            children = dbg.ls(cur)
        except Exception as exc:
            errors.append({'path': cur, 'error': str(exc)})
            return
        base = '' if cur == '/' else cur.rstrip('/')
        for child in children:
            p = f"{base}/{child['name']}"
            if child['type'] == 'directory':
                walk(p, depth + 1)
                continue
            cat = classify(p, child)
            if cat == 'other' and not include_other:
                skipped_other += 1
                continue
            if cat == 'special':
                omissions.append({'path': p, 'reason': 'non_regular_special_file'})
                continue
            entries.append({'path': p, 'category': cat, **child})

    for r in roots:
        walk('/' if r == '/' else '/' + r.strip('/'), 0)

    return {
        'image': str(image),
        'roots': roots,
        'max_depth': max_depth,
        'summary': {
            'total_entries': len(entries),
            'skipped_other_files': skipped_other,
            'omissions': len(omissions),
            'errors': len(errors),
        },
        'entries': entries,
        'omissions': omissions,
        'errors': errors,
    }


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('image', type=Path)
    ap.add_argument('roots', nargs='*', default=['/'])
    ap.add_argument('--max-depth', type=int, default=32)
    ap.add_argument('--all', action='store_true', help='Include uncategorized regular files')
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    report = inventory(args.image, args.roots, max_depth=args.max_depth, include_other=args.all)
    text = json.dumps(report, indent=2) + '\n'
    if args.out:
        args.out.write_text(text)
    else:
        print(text, end='')
