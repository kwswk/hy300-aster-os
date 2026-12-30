"""Defensive read-only IOC, manifest, permission, native, and init scanner for ext4 images."""
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import re
import subprocess
import sys
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aosp'))
from listapps import classify, inventory  # noqa: E402
from t08_debugfs import DebugFS, digest  # noqa: E402

DEFAULT_IOC_TERMS = (
    'pixelpioneerss', 'aodintech', 'expandsdk', 'eventuploadservice', 'com.htc.storeos',
    'silentsdk', 'soax.com', 'kkoip.com', 'srafx.com', 'com.hotack.writesn',
    'com/hotack/silent', 'com.hotack.silent', 'vo1d', 'com.hotack.d35t01aen',
    'com.hotack.silentinstall', 'libsoax', 'net.proxies', 'com.hotack.proxy',
    'aptoide', 'apkpure', 'rockchip.update', 'htcota', 'badbox', 'triada',
    'earnapp', 'brightdata', 'packetstream', 'iproyal', 'honeygain', 'peer2profit',
    'repocket', 'traffmonetizer', 'dexclassloader', 'pm install',
)
SENSITIVE_PERMS = frozenset({
    'android.permission.INTERNET',
    'android.permission.RECEIVE_BOOT_COMPLETED',
    'android.permission.INSTALL_PACKAGES',
    'android.permission.DELETE_PACKAGES',
    'android.permission.REQUEST_INSTALL_PACKAGES',
    'android.permission.SYSTEM_ALERT_WINDOW',
    'android.permission.WRITE_SETTINGS',
    'android.permission.WRITE_SECURE_SETTINGS',
    'android.permission.QUERY_ALL_PACKAGES',
    'android.permission.BIND_ACCESSIBILITY_SERVICE',
    'android.permission.READ_PHONE_STATE',
    'android.permission.ACCESS_BACKGROUND_LOCATION',
})
ARCHIVE_EXTS = ('.apk', '.jar', '.zip', '.apex', '.capex', '.aar')
_URL_RE = re.compile(r'https?://[^\s"\'<>\\\x00-\x1f]{4,120}')
_IPV4_RE = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')


@dataclass(frozen=True)
class Limits:
    max_depth: int = 4
    max_entry_bytes: int = 128 * 1024 * 1024
    max_total_bytes: int = 512 * 1024 * 1024
    max_entries: int = 15000
    max_ratio: float = 100.0
    max_hits_per_file: int = 200


class IOCMatcher:
    def __init__(self, terms: list[str]):
        cleaned = sorted({t.strip() for t in terms if t.strip()})
        self.needles = [(t.lower().encode(enc),t.lower()) for t in cleaned for enc in ('utf-8','utf-16le')]
        self.overlap=max(len(b) for b,_ in self.needles)

    def scan_bytes(self,data,hits,max_hits):
        low=data.lower()
        for needle,term in self.needles:
            if needle in low:
                if len(hits)>=max_hits:
                    return True
                hits.add(term)
        return False


def _scan_stream(stream, matcher: IOCMatcher, limits: Limits, budget: list[int],
                 target: str, member: str, hits: set[str], omissions: list[dict],
                 spool_path: Path | None = None, compressed_size: int = 0) -> tuple[int, bool]:
    """Bounded streaming scan; defends against spoofed zip sizes and zip bombs."""
    read_total = 0
    tail = b''
    spool = spool_path.open('wb') if spool_path else None
    truncated = False
    try:
        while True:
            allow = min(1 << 20, limits.max_entry_bytes - read_total, budget[0])
            if allow <= 0:
                if stream.read(1):
                    reason = 'entry_size_limit' if read_total >= limits.max_entry_bytes else 'total_budget_exceeded'
                    omissions.append({'target': target, 'member': member, 'reason': reason})
                    truncated = True
                break
            chunk = stream.read(allow)
            if not chunk:
                break
            read_total += len(chunk)
            budget[0] -= len(chunk)
            if compressed_size > 0 and read_total > (1 << 20) and (read_total / compressed_size) > limits.max_ratio:
                omissions.append({'target': target, 'member': member, 'reason': 'compression_ratio_exceeded'})
                truncated = True
                break
            if spool:
                spool.write(chunk)
            buf = tail + chunk
            if matcher.scan_bytes(buf, hits, limits.max_hits_per_file):
                omissions.append({'target': target, 'member': member, 'reason': 'max_hits_cap_reached'})
            tail = buf[-matcher.overlap:] if matcher.overlap else b''
    finally:
        if spool:
            spool.close()
    return read_total, truncated


def _scan_archive(archive_path: Path, matcher: IOCMatcher, limits: Limits, budget: list[int],
                  entry_count: list[int], depth: int, target: str, prefix: str,
                  hits: set[str], omissions: list[dict], errors: list[dict], tmpdir: Path):
    if depth > limits.max_depth:
        omissions.append({'target': target, 'member': prefix or '<root>', 'reason': f'max_archive_depth:{limits.max_depth}'})
        return
    try:
        zf = zipfile.ZipFile(archive_path)
    except (zipfile.BadZipFile, OSError) as exc:
        errors.append({'target': target, 'member': prefix or '<root>', 'error': f'zip_open_failed: {exc}'})
        return
    with zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member = f'{prefix}!{info.filename}' if prefix else info.filename
            entry_count[0] += 1
            if entry_count[0] > limits.max_entries:
                omissions.append({'target': target, 'member': member, 'reason': f'max_entries:{limits.max_entries}'})
                return
            if info.flag_bits & 0x1:
                omissions.append({'target': target, 'member': member, 'reason': 'encrypted_zip_entry'})
                continue
            low = info.filename.lower()
            if low.endswith('apex_payload.img'):
                omissions.append({'target': target, 'member': member, 'reason': 'nested_ext4_apex_payload_not_unpacked'})
            maybe_nested = low.endswith(ARCHIVE_EXTS)
            nested_path = tmpdir / f'nest_{depth}_{entry_count[0]}.zip' if maybe_nested else None
            try:
                with zf.open(info, 'r') as st:
                    header = st.read(4)
                    if not maybe_nested and header == b'PK\x03\x04':
                        maybe_nested = True
                        nested_path = tmpdir / f'nest_{depth}_{entry_count[0]}.zip'
                with zf.open(info, 'r') as st:
                    _, trunc = _scan_stream(
                        st, matcher, limits, budget, target, member, hits, omissions,
                        spool_path=nested_path if maybe_nested and depth < limits.max_depth else None,
                        compressed_size=info.compress_size,
                    )
                if maybe_nested:
                    if depth >= limits.max_depth:
                        omissions.append({'target': target, 'member': member, 'reason': f'max_archive_depth:{limits.max_depth}'})
                    elif not trunc and nested_path and nested_path.is_file():
                        _scan_archive(nested_path, matcher, limits, budget, entry_count, depth + 1,
                                      target, member, hits, omissions, errors, tmpdir)
            except (zipfile.BadZipFile, RuntimeError, zlib.error, OSError) as exc:
                errors.append({'target': target, 'member': member, 'error': f'zip_read_failed: {exc}'})
            finally:
                if nested_path:
                    nested_path.unlink(missing_ok=True)


def _inspect_apk(apk: Path, target: str, matcher: IOCMatcher, limits: Limits,
                 hits: set[str], errors: list[dict]) -> dict:
    meta: dict = {'package': None, 'permissions': [], 'sensitive_permissions': []}
    for subcmd in (('dump', 'badging'), ('dump', 'permissions'), ('dump', 'xmltree')):
        cmd = ['aapt2', *subcmd, str(apk), *(['--file','AndroidManifest.xml'] if subcmd[1] == 'xmltree' else [])]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            errors.append({'target': target, 'error': f'aapt2 {" ".join(subcmd)} failed: {proc.stderr.strip()}'})
            continue
        out = proc.stdout
        matcher.scan_bytes(out.encode('utf-8', 'replace'), hits, limits.max_hits_per_file)
        if subcmd[1] == 'badging':
            for key, pat in (('package', r"package: name='([^']+)'"),
                             ('version_code', r"versionCode='([^']+)'"),
                             ('min_sdk', r"(?:minSdkVersion|sdkVersion):'(\d+)'"),
                             ('target_sdk', r"targetSdkVersion:'(\d+)'")):
                m = re.search(pat, out)
                if m:
                    meta[key] = m.group(1)
        elif subcmd[1] == 'permissions':
            perms = sorted(set(re.findall(r"uses-permission: name='([^']+)'", out)))
            meta['permissions'] = perms
            meta['sensitive_permissions'] = [p for p in perms if p in SENSITIVE_PERMS]
        elif subcmd[1] == 'xmltree':
            suid = re.search(r'android:sharedUserId[^"\n]*"([^"\n]+)"', out)
            if suid:
                meta['shared_user_id'] = suid.group(1)
            meta['boot_completed_intent'] = 'android.intent.action.BOOT_COMPLETED' in out
            meta['declares_home'] = 'android.intent.category.HOME' in out
            meta['urls'] = sorted(set(_URL_RE.findall(out)))[:25]
    return meta


def _inspect_native(path: Path) -> dict:
    with path.open('rb') as f:
        hdr = f.read(6)
    if hdr[:4] != b'\x7fELF':
        return {'is_elf': False}
    return {
        'is_elf': True,
        'class': {1: 'ELF32', 2: 'ELF64'}.get(hdr[4], f'unknown({hdr[4]})'),
        'endian': {1: 'little', 2: 'big'}.get(hdr[5], f'unknown({hdr[5]})'),
    }


def _inspect_init(path: Path, max_bytes: int, target: str, omissions: list[dict]) -> dict:
    size = path.stat().st_size
    if size > max_bytes:
        omissions.append({'target': target, 'member': '<init>', 'reason': 'init_parse_truncated'})
    text = path.read_bytes()[:max_bytes].decode('utf-8', 'replace')
    services, triggers, execs, props = [], [], [], []
    for raw in text.splitlines():
        ln = raw.strip()
        if not ln or ln.startswith('#'):
            continue
        if ln.startswith('service '):
            services.append(ln[:160])
        elif ln.startswith('on '):
            triggers.append(ln[:160])
        elif ln.startswith('exec'):
            execs.append(ln[:160])
        elif ln.startswith('setprop '):
            props.append(ln[:160])
    urls = sorted(set(_URL_RE.findall(text)))[:25]
    ips = sorted({ip for ip in _IPV4_RE.findall(text) if not ip.startswith(('127.', '0.'))})[:25]
    return {'services': services, 'triggers': triggers, 'execs': execs, 'setprops': props, 'urls': urls, 'ips': ips}


def _load_targets(image: Path, list_path: Path | None, roots: list[str], max_depth: int):
    if list_path is None:
        inv = inventory(image, roots, max_depth=max_depth, include_other=True)
        return inv['entries'], list(inv['omissions']), list(inv['errors'])
    raw = list_path.read_text()
    if raw.lstrip().startswith('{'):
        inv = json.loads(raw)
        return inv['entries'], list(inv.get('omissions', [])), list(inv.get('errors', []))
    entries = []
    for line in raw.splitlines():
        p = line.strip()
        if p:
            entries.append({'path': p, 'category': classify(p, {'type': 'regular', 'mode': '0644', 'name': Path(p).name})})
    return entries, [], []


def audit(image: Path, list_path: Path | None, roots: list[str], limits: Limits, ioc_terms: list[str]) -> dict:
    dbg = DebugFS(image, allow_write=False)
    entries, omissions, errors = _load_targets(image, list_path, roots, max_depth=32)
    matcher = IOCMatcher(ioc_terms)
    findings = []

    with TemporaryDirectory() as td:
        tmp = Path(td)
        os.chmod(tmp, 0o700)
        for item in entries:
            path = item['path']
            cat = item.get('category', 'other')
            if cat == 'symlink':
                findings.append({'path': path, 'category': cat, 'size': item.get('size', 0), 'ioc_hits': []})
                continue
            local = tmp / 'artifact.bin'
            try:
                dbg.dump(path, local)
                hits: set[str] = set()
                budget = [limits.max_total_bytes]
                entry_count = [0]
                rec: dict = {'path': path, 'category': cat, 'size': local.stat().st_size, 'sha256': digest(local)}
                if cat in ('apk', 'apex') or path.lower().endswith(ARCHIVE_EXTS):
                    _scan_archive(local, matcher, limits, budget, entry_count, 0, path, '', hits, omissions, errors, tmp)
                    if cat == 'apk':
                        rec['apk'] = _inspect_apk(local, path, matcher, limits, hits, errors)
                else:
                    with local.open('rb') as st:
                        _scan_stream(st, matcher, limits, budget, path, '<file>', hits, omissions)
                    if cat == 'native':
                        rec['native'] = _inspect_native(local)
                    elif cat == 'init_config':
                        rec['init'] = _inspect_init(local, min(limits.max_entry_bytes, 4 << 20), path, omissions)
                rec['ioc_hits'] = sorted(hits)
                findings.append(rec)
            except Exception as exc:
                errors.append({'target': path, 'error': str(exc)})
            finally:
                local.unlink(missing_ok=True)

    return {
        'image': str(image),
        'limits': asdict(limits),
        'summary': {
            'scanned': len(findings),
            'with_ioc_hits': sum(1 for f in findings if f['ioc_hits']),
            'omissions': len(omissions),
            'errors': len(errors),
        },
        'findings': findings,
        'omissions': omissions,
        'errors': errors,
    }


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('image', type=Path)
    ap.add_argument('inventory', nargs='?', type=Path, help='Optional inventory JSON or newline path list')
    ap.add_argument('--roots', nargs='+', default=['/'])
    ap.add_argument('--ioc-file', type=Path, help='Extra newline-separated IOC terms')
    ap.add_argument('--max-depth', type=int, default=4)
    ap.add_argument('--max-entry-mb', type=int, default=128)
    ap.add_argument('--max-total-mb', type=int, default=512)
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    terms = list(DEFAULT_IOC_TERMS)
    if args.ioc_file:
        terms.extend(ln.strip() for ln in args.ioc_file.read_text().splitlines() if ln.strip() and not ln.startswith('#'))
    lim = Limits(max_depth=args.max_depth, max_entry_bytes=args.max_entry_mb << 20, max_total_bytes=args.max_total_mb << 20)
    report = audit(args.image, args.inventory, args.roots, lim, terms)
    text = json.dumps(report, indent=2) + '\n'
    if args.out:
        args.out.write_text(text)
    else:
        print(text, end='')
    if report['errors']:
        sys.exit(1)
