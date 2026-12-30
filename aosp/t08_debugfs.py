"""Shared strict debugfs runner and offline T08 artifact validators."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import re
import stat
import subprocess
import zipfile

SELINUX_LABEL = b'u:object_r:system_file:s0\0'
_BANNER_RE = re.compile(r'^debugfs\s+\d+\.\d+(?:\.\d+)?(?:\s+\([^)]+\))?$')
_SAFE_ARG_RE = re.compile(r'^[^\x00-\x1f\x7f"\\]+$')
_EXTENT_RE = re.compile(
    r'^\s*(\d+)\s*/\s*(\d+)\s+\d+\s*/\s*\d+\s+'
    r'(\d+)(?:\s*-\s*(\d+))?\s+(\d+)(?:\s*-\s*(\d+))?\s+(\d+)(?:\s+.*)?$'
)
_TYPE_MAP = {stat.S_IFDIR: 'directory', stat.S_IFREG: 'regular', stat.S_IFLNK: 'symlink'}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1 << 20), b''):
            sha.update(chunk)
    return sha.hexdigest()


def q(arg: str) -> str:
    require(bool(_SAFE_ARG_RE.match(arg)), f'Unsafe debugfs argument: {arg!r}')
    return f'"{arg}"'


class DebugFS:
    def __init__(self, image: Path, cwd: Path | None = None, allow_write: bool = False):
        self.image = Path(image).resolve()
        self.cwd = Path(cwd).resolve() if cwd else None
        self.allow_write = allow_write

    def run(self, cmd: str, write: bool = False) -> str:
        if write and not self.allow_write:
            raise PermissionError(f'Write disabled for read-only DebugFS: {cmd}')
        args = ['debugfs', *(['-w'] if write else []), '-R', cmd, str(self.image)]
        proc = subprocess.run(args, cwd=self.cwd, capture_output=True, text=True)
        bad_err = [ln for ln in proc.stderr.splitlines() if ln.strip() and not _BANNER_RE.match(ln.strip())]
        if proc.returncode != 0 or bad_err:
            detail = '\n'.join(bad_err) or proc.stderr.strip() or proc.stdout.strip()
            raise RuntimeError(f'debugfs failed (rc={proc.returncode}) on {cmd!r}: {detail}')
        return proc.stdout

    def stats(self) -> dict[str, int]:
        out = self.run('stats')
        bs = re.search(r'Block size:\s*(\d+)', out)
        bc = re.search(r'Block count:\s*(\d+)', out)
        require(bs and bc, 'Unable to parse ext4 superblock stats')
        return {'block_size': int(bs.group(1)), 'block_count': int(bc.group(1))}

    def stat(self, path: str) -> dict:
        out = self.run(f'stat {q(path)}')
        m1 = re.search(r'Inode:\s*(\d+)\s+Type:\s*(\S+)\s+Mode:\s*0?([0-7]{3,4})\s+Flags:\s*(0x[0-9a-fA-F]+)', out)
        m2 = re.search(r'User:\s*(\d+)\s+Group:\s*(\d+)[^\n]*Size:\s*(\d+)', out)
        m3 = re.search(r'Links:\s*(\d+)', out)
        require(m1 and m2 and m3, f'Unexpected stat output for {path}: {out.strip()}')
        return {
            'inode': int(m1.group(1)),
            'type': m1.group(2),
            'mode': m1.group(3).zfill(4),
            'flags': int(m1.group(4), 16),
            'uid': int(m2.group(1)),
            'gid': int(m2.group(2)),
            'size': int(m2.group(3)),
            'links': int(m3.group(1)),
        }

    def get_xattr(self, path: str, name: str = 'security.selinux') -> bytes:
        with TemporaryDirectory() as td:
            out = Path(td) / 'xattr'
            self.run(f'ea_get -f {q(str(out))} {q(path)} {q(name)}')
            require(out.is_file(), f'Missing xattr {name} on {path}')
            return out.read_bytes()

    def set_xattr(self, path: str, value: bytes, name: str = 'security.selinux'):
        with TemporaryDirectory() as td:
            src = Path(td) / 'xattr'
            src.write_bytes(value)
            self.run(f'ea_set -f {q(str(src))} {q(path)} {q(name)}', write=True)

    def verify_node(
        self, path: str, *, file_type: str, mode: str, uid: int = 0, gid: int = 0, label: bytes = SELINUX_LABEL
    ) -> dict:
        st = self.stat(path)
        require(st['type'] == file_type, f'{path}: expected type {file_type}, got {st["type"]}')
        require(st['mode'] == mode.zfill(4), f'{path}: expected mode {mode.zfill(4)}, got {st["mode"]}')
        require((st['uid'], st['gid']) == (uid, gid), f'{path}: expected {uid}:{gid}, got {st["uid"]}:{st["gid"]}')
        got_label = self.get_xattr(path, 'security.selinux')
        require(got_label == label, f'{path}: unexpected SELinux label {got_label!r}')
        return st

    def ls(self, path: str) -> list[dict]:
        st = self.stat(path)
        require(st['type'] == 'directory', f'{path} is not a directory')
        entries = []
        for line in self.run(f'ls -p {q(path)}').splitlines():
            if not line.strip():
                continue
            parts = line.split('/')
            require(len(parts) >= 7 and parts[0] == '', f'Malformed ls -p line in {path}: {line!r}')
            name = parts[5]
            if name in ('', '.', '..'):
                continue
            raw_mode = int(parts[2], 8)
            entries.append({
                'inode': int(parts[1]),
                'type': _TYPE_MAP.get(stat.S_IFMT(raw_mode), 'other'),
                'mode': f'{stat.S_IMODE(raw_mode):04o}',
                'uid': int(parts[3]),
                'gid': int(parts[4]),
                'name': name,
                'size': int(parts[6]) if parts[6] else 0,
            })
        return entries

    def dump(self, path: str, dest: Path):
        self.run(f'dump {q(path)} {q(str(dest))}')
        require(dest.is_file(), f'dump failed to create {dest}')

    def data_blocks(self, path: str, st: dict, block_size: int, block_count: int) -> list[int]:
        if st['size'] == 0:
            return []
        blocks: list[int] = []
        if st['flags'] & 0x80000:  # EXT4_EXTENTS_FL
            for line in self.run(f'ex -l {q(path)}').splitlines():
                s = line.strip()
                if not s or s.startswith('Level'):
                    continue
                m = _EXTENT_RE.match(s)
                require(m is not None, f'Unrecognized extent line for {path}: {s!r}')
                lvl, max_lvl = int(m.group(1)), int(m.group(2))
                require(lvl == max_lvl, f'Unexpected interior extent node for {path}: {s!r}')
                lstart, lend = int(m.group(3)), int(m.group(4) or m.group(3))
                pstart, pend = int(m.group(5)), int(m.group(6) or m.group(5))
                length = int(m.group(7))
                require(lend - lstart + 1 == length and pend - pstart + 1 == length, f'Bad extent length: {s!r}')
                require(1 <= pstart <= pend < block_count, f'Out-of-range blocks in {path}: {pstart}-{pend}')
                blocks.extend(range(pstart, pend + 1))
        else:
            require(st['size'] <= 12 * block_size, f'Refusing indirect non-extent file wipe: {path}')
            blocks = [int(tok) for tok in self.run(f'blocks {q(path)}').split()]
            require(all(1 <= b < block_count for b in blocks), f'Out-of-range blocks in {path}')
        require(len(blocks) == len(set(blocks)), f'Duplicate blocks reported for {path}')
        return blocks


def verify_boot_zip(path: Path) -> dict:
    from io import BytesIO
    from PIL import Image
    with zipfile.ZipFile(path) as z:
        frames = [f'part{part}/{n:04}.png' for part,count in enumerate((36,48)) for n in range(count)]
        require(z.namelist() == ['desc.txt',*frames], 'Unexpected boot frame sequence')
        require(all(i.compress_type == 0 and i.file_size < 2**20 for i in z.infolist()),'Invalid boot ZIP')
        require(z.read('desc.txt') == b'512 192 24\np 1 0 part0\np 0 0 part1\n','Wrong boot descriptor')
        for name in frames:
            with Image.open(BytesIO(z.read(name))) as im:
                require(im.format=='PNG' and im.size==(512,192),name)
                im.load()
    return {'frames':84,'width':512,'height':192,'fps':24}


def verify_aster_apk(apk: Path) -> dict:
    subprocess.run(['apksigner', 'verify', str(apk)], check=True, capture_output=True, text=True)
    subprocess.run(['zipalign','-c','4',str(apk)],check=True)
    badging = subprocess.run(['aapt2', 'dump', 'badging', str(apk)], check=True, capture_output=True, text=True).stdout
    require("package: name='local.aster.tv'" in badging, 'Wrong APK package name')
    sdk_m = re.search(r"(?:minSdkVersion|sdkVersion):'(\d+)'", badging)
    tgt_m = re.search(r"targetSdkVersion:'(\d+)'", badging)
    vc_m = re.search(r"versionCode='(\d+)'", badging)
    require(sdk_m is not None and int(sdk_m.group(1)) <= 30, 'AsterHome.apk minSdk missing or > API 30')
    xmltree = subprocess.run(
        ['aapt2', 'dump', 'xmltree', str(apk), '--file', 'AndroidManifest.xml'], check=True, capture_output=True, text=True
    ).stdout
    has_launchable = 'launchable-activity:' in badging
    # Ignore package visibility queries. Only consider app intent filters.
    xmltree = xmltree.partition('E: application ')[2]
    filters = xmltree.split('E: intent-filter ')[1:]
    has_home = any(all(term in f for term in ('android.intent.action.MAIN',
                   'android.intent.category.HOME','android.intent.category.DEFAULT')) for f in filters)
    has_leanback = 'android.intent.category.LEANBACK_LAUNCHER' in xmltree
    require(has_launchable and has_home and "android.intent.category.DEFAULT" in xmltree, 'AsterHome.apk lacks launcher/HOME declaration')
    return {
        'package': 'local.aster.tv',
        'version_code': int(vc_m.group(1)) if vc_m else None,
        'min_sdk': int(sdk_m.group(1)),
        'target_sdk': int(tgt_m.group(1)) if tgt_m else None,
        'declares_home': has_home,
        'declares_leanback': has_leanback,
    }
