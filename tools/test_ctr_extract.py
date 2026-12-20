"""Prueba de ctr_extract.py con un .cia sintetico (sin contenido de ningun juego).

    python tools/test_ctr_extract.py
"""
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ctr_extract as ce


def blz_compress_tail(data):
    """Compresor minimo (voraz, lento) solo para probar el descompresor."""
    out = bytearray()          # se construye de atras hacia delante
    i = len(data)
    ops = []
    while i > 0:
        best = (0, 0)
        for dist in range(3, min(0x1001, len(data) - i) + 3):
            src = i - 1 + dist
            if src >= len(data):
                break
            n = 0
            while n < 18 and i - 1 - n >= 0 and data[i - 1 - n] == data[src - n]:
                n += 1
            if n > best[0]:
                best = (n, dist)
        if best[0] >= 3:
            ops.append(("ref", best[0], best[1]))
            i -= best[0]
        else:
            ops.append(("lit", data[i - 1]))
            i -= 1
    for g in range(0, len(ops), 8):
        grp = ops[g:g + 8]
        ctrl = 0
        body = bytearray()
        for k, op in enumerate(grp):
            if op[0] == "ref":
                ctrl |= 0x80 >> k
                seg = ((op[1] - 3) << 12) | (op[2] - 3)
                body += bytes([seg >> 8, seg & 0xFF])
            else:
                body.append(op[1])
        out += bytes([ctrl]) + body
    comp = bytes(reversed(out))
    pad = (-len(comp)) % 4
    comp = comp + b"\xFF" * pad
    total = len(comp) + 8
    footer = struct.pack("<II", ((8 + pad) << 24) | total, len(data) - total)
    return comp + footer


def build_cia(code, compressed):
    exh = bytearray(0x800)
    exh[0:8] = b"TESTAPP\0"
    exh[0xD] = 1 if compressed else 0
    text = len(code) - 0x1000 - 0x800
    struct.pack_into("<III", exh, 0x10, 0x00100000, text // 0x1000, text)
    struct.pack_into("<III", exh, 0x20, 0x00100000 + text, 1, 0x1000)
    struct.pack_into("<III", exh, 0x30, 0x00101000 + text, 1, 0x800)
    exh[0x250:0x258] = b"fs:USER\0"
    exh[0x258:0x260] = b"gsp::Gpu"
    payload = blz_compress_tail(code) if compressed else code
    exefs = bytearray(0x200)
    struct.pack_into("<8sII", exefs, 0, b".code", 0, len(payload))
    exefs += payload
    exefs += bytes((-len(exefs)) % 0x200)
    ncch = bytearray(0x200)
    ncch[0x100:0x104] = b"NCCH"
    struct.pack_into("<Q", ncch, 0x118, 0x0004000000FFFF00)
    ncch[0x150:0x15A] = b"CTR-P-TESP"
    struct.pack_into("<I", ncch, 0x180, 0x400)
    ncch[0x18F] = 0x4
    struct.pack_into("<II", ncch, 0x1A0, (0x200 + 0x800) // 0x200, len(exefs) // 0x200)
    content = bytes(ncch) + bytes(exh) + bytes(exefs)

    tmd = bytearray(4 + 0x13C + 0xC4 + 64 * 0x24 + 0x30)
    struct.pack_into(">I", tmd, 0, 0x10004)
    h = 0x140
    tmd[h + 0x4C:h + 0x54] = bytes.fromhex("0004000000FFFF00")
    struct.pack_into(">HH", tmd, h + 0x9C, 1040, 1)
    struct.pack_into(">IHHQ", tmd, h + 0xC4 + 64 * 0x24, 0, 0, 0, len(content))
    hdr = struct.pack("<IHHIIIIQ", 0x2020, 0, 0, 0x40, 0x40, len(tmd), 0, len(content))
    hdr += bytes(0x2020 - len(hdr))

    def pad(b):
        return bytes(b) + bytes((-len(b)) % 64)
    return pad(hdr) + pad(bytes(0x40)) + pad(bytes(0x40)) + pad(tmd) + pad(content)


def main():
    code = (b"\x1e\xff\x2f\xe1" * 600 + bytes(range(256)) * 20 + b"hola mundo " * 300)
    code = code[:0x3800].ljust(0x3800, b"\0")
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for compressed in (False, True):
            cia = d / "t.cia"
            cia.write_bytes(build_cia(code, compressed))
            out = d / ("out%d" % compressed)
            rc = ce.main([str(cia), "--out", str(out), "--cxi"])
            assert rc == 0, rc
            assert (out / "code.bin").read_bytes() == code, "code.bin distinto"
            info = (out / "info.txt").read_text(encoding="utf-8")
            assert "fs:USER gsp::Gpu" in info and "Europa" in info, info
            assert "correcto" in info, info
            assert (out / "game.cxi").read_bytes()[0x100:0x104] == b"NCCH"
    print("\nOK: contenedor CIA, NCCH, ExeFS y descompresion BLZ")


if __name__ == "__main__":
    main()
