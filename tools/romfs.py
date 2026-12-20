#!/usr/bin/env python3
"""Lista o extrae archivos del RomFS de un volcado descifrado (.3ds/.cci/.cxi/.cia).

  python tools/romfs.py <volcado> ls [filtro]
  python tools/romfs.py <volcado> get <ruta/en/romfs> <destino>
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ctr_extract as ce


class RomFS:
    def __init__(self, path):
        self.f = open(path, "rb")
        total = Path(path).stat().st_size
        base, _size, _info = ce.locate(self.f, total)
        self.f.seek(base)
        h = self.f.read(0x200)
        unit = ce.MEDIA_UNIT << h[0x18E]
        self.base = base + struct.unpack("<I", h[0x1B0:0x1B4])[0] * unit
        self.f.seek(self.base)
        if self.f.read(4) != b"IVFC":
            raise ce.DumpError("no hay RomFS (o sigue cifrado)")
        # el nivel 3 (el sistema de archivos) empieza en el primer bloque de 0x1000 cuya cabecera mide 0x28
        for off in range(0x1000, 0x10000, 0x1000):
            self.f.seek(self.base + off)
            hdr = self.f.read(0x28)
            if struct.unpack("<I", hdr[:4])[0] == 0x28:
                self.l3 = self.base + off
                (_, _dh, _dhl, self.dm, self.dml, _fh, _fhl, self.fm, self.fml, self.data) = struct.unpack("<10I", hdr)
                break
        else:
            raise ce.DumpError("no se encuentra el nivel 3 del RomFS")
        self.f.seek(self.l3 + self.dm)
        self.dirs = self.f.read(self.dml)
        self.f.seek(self.l3 + self.fm)
        self.files = self.f.read(self.fml)

    def walk(self, off=0, prefix=""):
        _parent, sibling, child, first, _hash, nlen = struct.unpack("<6I", self.dirs[off:off + 24])
        name = self.dirs[off + 24:off + 24 + nlen].decode("utf-16-le")
        here = prefix + name + ("/" if name else "")
        f = first
        while f != 0xFFFFFFFF:
            _p, nxt, doff, dsize, _h, fl = struct.unpack("<IIQQII", self.files[f:f + 32])
            yield here + self.files[f + 32:f + 32 + fl].decode("utf-16-le"), doff, dsize
            f = nxt
        if child != 0xFFFFFFFF:
            yield from self.walk(child, here)
        if sibling != 0xFFFFFFFF:
            yield from self.walk(sibling, prefix)

    def read(self, doff, size):
        self.f.seek(self.l3 + self.data + doff)
        return self.f.read(size)


def main():
    rom = RomFS(sys.argv[1])
    if sys.argv[2] == "ls":
        flt = sys.argv[3].lower() if len(sys.argv) > 3 else ""
        for name, _off, size in rom.walk():
            if flt in name.lower():
                print("%10d  %s" % (size, name))
    elif sys.argv[2] == "get":
        for name, off, size in rom.walk():
            if name == sys.argv[3]:
                Path(sys.argv[4]).write_bytes(rom.read(off, size))
                return 0
        sys.exit("no existe " + sys.argv[3])


if __name__ == "__main__":
    sys.exit(main())
