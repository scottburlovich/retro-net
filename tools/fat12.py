#!/usr/bin/env python3
"""Read-only FAT12/16 floppy image helper (root directory and subdirectories, 8.3 names).
Usage: fat12.py <image> ls [DIR]        list a directory
       fat12.py <image> cat <PATH>      write a file to stdout
       fat12.py --self-test"""
import struct, sys

class Fat:
    def __init__(self, data):
        self.d = data
        bps, spc, res, nfat, nroot, tot16, _media, spf = struct.unpack_from("<HBHBHHBH", data, 11)
        self.bps, self.spc = bps, spc
        self.fat = data[res * bps:(res + spf) * bps]
        self.root_off = (res + nfat * spf) * bps
        self.nroot = nroot
        self.data_off = self.root_off + nroot * 32
        clusters = ((tot16 or struct.unpack_from("<I", data, 32)[0]) * bps - self.data_off) // (spc * bps)
        self.fat16 = clusters >= 4085

    def next(self, c):
        if self.fat16:
            return struct.unpack_from("<H", self.fat, c * 2)[0]
        v = struct.unpack_from("<H", self.fat, c * 3 // 2)[0]
        return v >> 4 if c & 1 else v & 0xFFF

    def chain(self, c):
        end = 0xFFF8 if self.fat16 else 0xFF8
        out = bytearray()
        while 2 <= c < end:
            o = self.data_off + (c - 2) * self.spc * self.bps
            out += self.d[o:o + self.spc * self.bps]
            c = self.next(c)
        return bytes(out)

    def entries(self, raw):
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[11] == 0x0F or e[11] & 0x08:
                continue
            name = e[0:8].decode("latin1").rstrip() + ("." + e[8:11].decode("latin1").rstrip() if e[8:11].strip() else "")
            yield name, e[11], struct.unpack_from("<H", e, 26)[0], struct.unpack_from("<I", e, 28)[0]

    def dir(self, path=""):
        raw = self.d[self.root_off:self.data_off]
        for part in [p for p in path.replace("\\", "/").split("/") if p]:
            for n, attr, c, _ in self.entries(raw):
                if n.upper() == part.upper() and attr & 0x10:
                    raw = self.chain(c); break
            else:
                raise FileNotFoundError(path)
        return list(self.entries(raw))

    def read(self, path):
        parts = path.replace("\\", "/").rsplit("/", 1)
        d, f = (parts[0], parts[1]) if len(parts) == 2 else ("", parts[0])
        for n, attr, c, size in self.dir(d):
            if n.upper() == f.upper() and not attr & 0x10:
                return self.chain(c)[:size]
        raise FileNotFoundError(path)

def self_test():
    # 1.44 MB layout: 512 B sectors, 1 sector/cluster, 1 reserved, 2 FATs of 9, 224 root entries, 2880 sectors
    img = bytearray(1474560)
    struct.pack_into("<HBHBHHBH", img, 11, 512, 1, 1, 2, 224, 2880, 0xF0, 9)
    fat = 512
    img[fat:fat + 3] = b"\xF0\xFF\xFF"
    img[fat + 3:fat + 6] = b"\xFF\x0F\x00"            # cluster 2 = EOF (12-bit packing: entries 2 and 3)
    root = 512 * 19
    img[root:root + 11] = b"HELLO   TXT"; struct.pack_into("<HI", img, root + 26, 2, 5)
    img[512 * 33:512 * 33 + 5] = b"hi 12"
    f = Fat(bytes(img))
    assert f.dir() == [("HELLO.TXT", 0, 2, 5)], f.dir()
    assert f.read("hello.txt") == b"hi 12"
    print("fat12 self-test passed")

if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test(); sys.exit()
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    f = Fat(open(sys.argv[1], "rb").read())
    if sys.argv[2] == "ls":
        for n, attr, _, size in f.dir(sys.argv[3] if len(sys.argv) > 3 else ""):
            print(f"{'<DIR>' if attr & 0x10 else size:>10}  {n}")
    elif sys.argv[2] == "cat":
        sys.stdout.buffer.write(f.read(sys.argv[3]))
