"""Stream one pinned IMAGEWTY build into an isolated product_a file. No device I/O."""
import hashlib
import struct
import sys
from pathlib import Path

SHA = '97b653c76b79cef1c2d1d7b703c419b4082248510e8fbabfce2a077d4339453c'
TOTAL = 2739615744
START, SIZE = 3319808 * 512, 1580440 * 512

def check(value):
    if not value:
        raise ValueError('Different build or malformed image')

def extract(src, out):
    digest = hashlib.sha256()
    pos = 0
    def read(n):
        nonlocal pos
        check(0 <= n <= 2**20 and pos+n <= TOTAL)
        b = src.read(n)
        check(len(b) == n)
        digest.update(b)
        pos += n
        return b

    def skip(n):
        check(n >= 0)
        while n:
            n -= len(read(min(n, 2**20)))

    head = read(50176)
    check(head[:8] == b'IMAGEWTY' and head[35*1024+36:35*1024+46] == b'super.fex\0')
    length, base = struct.unpack_from('<QQ', head, 35*1024+300)
    check((length, base) == (2479144148,224799744))
    skip(base-pos)
    magic, major, minor, fh, ch, bs, blocks, count, crc = struct.unpack('<I4H4I',read(28))
    check((magic, major, fh, ch, bs, blocks, count) == (0xed26ff3a,1,28,12,4096,786432,5208))
    meta = bytearray(65536)
    offset = 0
    for _ in range(count):
        kind, _, num, total = struct.unpack('<HHII',read(12))
        size = num*bs
        check(0 < size <= blocks*bs-offset)
        check(total-12 == {0xcac1:size,0xcac2:4,0xcac3:0}.get(kind))
        fill = read(4) if kind == 0xcac2 else bytes(4)
        while size:
            n = min(size, 2**20)
            data = read(n) if kind == 0xcac1 else fill*(n//4)
            if offset < len(meta):
                meta[offset:min(offset+n,len(meta))] = data[:len(meta)-offset]
            lo, hi = max(START,offset), min(START+SIZE,offset+n)
            if hi > lo and kind != 0xcac3:
                out.seek(lo-START)
                out.write(data[lo-offset:hi-offset])
            offset += n
            size -= n
    check(offset == blocks*bs and pos == base+length)
    h = 12288
    check(meta[h:h+4] == b'0PLA')
    table = h+struct.unpack_from('<I',meta,h+8)[0]
    po,pn,pl,eo,en,el = struct.unpack_from('<6I',meta,h+80)
    name,attrs,index,num,group = struct.unpack_from('<36s4I',meta,table+po+4*pl)
    check(name.rstrip(b'\0') == b'product_a' and num == 1 and index < en)
    check(struct.unpack_from('<QIQI',meta,table+eo+index*el) == (SIZE//512,0,START//512,0))
    skip(TOTAL-pos)
    check(not src.read(1) and digest.hexdigest() == SHA)
    out.truncate(SIZE)

if __name__ == '__main__':
    dest = Path(sys.argv[1])
    with dest.open('xb') as out:
        try:
            extract(sys.stdin.buffer,out)
        except BaseException:
            dest.unlink()
            raise
    print('Verified April source and extracted product_a')
