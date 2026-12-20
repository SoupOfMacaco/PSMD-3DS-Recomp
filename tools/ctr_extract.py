#!/usr/bin/env python3
"""Identifica y extrae un volcado propio de Nintendo 3DS (.cia, .3ds/.cci, .cxi).

No descifra nada: el volcado tiene que estar ya descifrado (GodMode9 lo hace
en la propia consola). Escribe en la carpeta de salida:

  info.txt        titulo, version, region, direcciones de carga y servicios
  exheader.bin    cabecera extendida (0x800 bytes)
  code.bin        ejecutable ARM11 ya descomprimido
  game.cxi        la particion del juego, lista para 3dsrecomp/Zakuro
                  (solo con --cxi; ocupa lo mismo que el juego)

Uso:  python tools/ctr_extract.py <volcado> [--out dump] [--cxi]

Nada de lo que escribe debe subirse a un repositorio: es contenido del juego.
"""
import argparse
import struct
import sys
from pathlib import Path

MEDIA_UNIT = 0x200


class DumpError(Exception):
    pass


def align(n, a):
    return (n + a - 1) & ~(a - 1)


# --------------------------------------------------------------- contenedores

SIG_SIZES = {0x10000: 0x200 + 0x3C, 0x10001: 0x100 + 0x3C, 0x10002: 0x3C + 0x40,
             0x10003: 0x200 + 0x3C, 0x10004: 0x100 + 0x3C, 0x10005: 0x3C + 0x40}


def locate_in_cia(f):
    """Devuelve (offset, tamano, info) de la particion ejecutable de un .cia."""
    f.seek(0)
    hdr = f.read(0x20)
    hsize, _type, _ver, cert, tik, tmd, _meta, _content = struct.unpack("<IHHIIIIQ", hdr)
    if hsize != 0x2020:
        raise DumpError("no parece un .cia (cabecera de tamano 0x%X)" % hsize)
    off_cert = align(hsize, 64)
    off_tik = off_cert + align(cert, 64)
    off_tmd = off_tik + align(tik, 64)
    off_content = off_tmd + align(tmd, 64)

    f.seek(off_tmd)
    t = f.read(tmd)
    sig_type = struct.unpack(">I", t[:4])[0]
    if sig_type not in SIG_SIZES:
        raise DumpError("TMD con firma desconocida 0x%X" % sig_type)
    h = 4 + SIG_SIZES[sig_type]
    title_id = t[h + 0x4C:h + 0x54].hex().upper()
    title_ver = struct.unpack(">H", t[h + 0x9C:h + 0x9E])[0]
    count = struct.unpack(">H", t[h + 0x9E:h + 0xA0])[0]
    chunks = h + 0xC4 + 64 * 0x24
    pos = off_content
    found = None
    contents = []
    for i in range(count):
        rec = t[chunks + i * 0x30:chunks + (i + 1) * 0x30]
        _cid, index, ctype, size = struct.unpack(">IHHQ", rec[:16])
        contents.append((index, ctype, size))
        if index == 0 and found is None:
            if ctype & 1:
                raise DumpError(
                    "el .cia esta cifrado con la clave del titulo. Vuelve a volcarlo "
                    "descifrado desde tu consola (GodMode9: 'CIA (decrypted)').")
            found = (pos, size)
        pos += align(size, 64)
    if found is None:
        raise DumpError("el .cia no tiene contenido 0 (ejecutable)")
    info = {"contenedor": "CIA", "title_id_tmd": title_id,
            "version_titulo": "%d (v%d.%d.%d)" % (title_ver, title_ver >> 10,
                                                  (title_ver >> 4) & 0x3F, title_ver & 0xF),
            "contenidos": ", ".join("#%d %.1f MB" % (i, s / 1048576) for i, _, s in contents)}
    return found[0], found[1], info


def locate_in_cci(f):
    """Particion 0 de un volcado de cartucho (.3ds/.cci)."""
    f.seek(0x120)
    off, size = struct.unpack("<II", f.read(8))
    return off * MEDIA_UNIT, size * MEDIA_UNIT, {"contenedor": "CCI (.3ds)"}


def locate(f, total):
    f.seek(0x100)
    magic = f.read(4)
    if magic == b"NCSD":
        return locate_in_cci(f)
    if magic == b"NCCH":
        return 0, total, {"contenedor": "CXI/NCCH"}
    return locate_in_cia(f)


# ----------------------------------------------------------------------- NCCH

def blz_decompress(data):
    """LZ inverso de .code (lo marca el bit 0 del byte 0xD de la exheader)."""
    size = len(data)
    top_bottom, extra = struct.unpack("<II", data[-8:])
    out = bytearray(data) + bytearray(extra)
    index = size - (top_bottom >> 24)
    stop = size - (top_bottom & 0xFFFFFF)
    o = size + extra
    if stop < 0 or index > size:
        raise DumpError(".code: pie de compresion invalido")
    while index > stop:
        index -= 1
        control = out[index]
        for _ in range(8):
            if index <= stop:
                break
            if control & 0x80:
                index -= 2
                seg = out[index] | (out[index + 1] << 8)
                length = (seg >> 12) + 3
                dist = (seg & 0xFFF) + 2
                for _ in range(length):
                    o -= 1
                    out[o] = out[o + dist + 1]
            else:
                o -= 1
                index -= 1
                out[o] = out[index]
            control = (control << 1) & 0xFF
    return bytes(out)


REGIONS = {"P": "Europa (EUR)", "E": "America (USA)", "J": "Japon (JPN)",
           "K": "Corea (KOR)", "A": "Todas las regiones", "W": "Taiwan/China",
           "Z": "Europa (EUR, variante)", "Y": "America (variante)"}


def parse_ncch(f, base, size, info):
    f.seek(base)
    h = f.read(0x200)
    if h[0x100:0x104] != b"NCCH":
        raise DumpError("no hay particion NCCH en 0x%X: el volcado no es valido o "
                        "esta cifrado a nivel de contenedor" % base)
    flags = h[0x188:0x190]
    unit = MEDIA_UNIT << flags[6]
    product = h[0x150:0x160].split(b"\0")[0].decode("ascii", "replace")
    info["title_id"] = "%016X" % struct.unpack("<Q", h[0x118:0x120])[0]
    info["codigo_producto"] = product
    if len(product) >= 10:
        info["region"] = REGIONS.get(product[9], "desconocida (%s)" % product[9])
    info["cifrado"] = "no" if flags[7] & 0x4 else "SI"
    if not flags[7] & 0x4:
        raise DumpError(
            "la particion del juego (%s) sigue cifrada. Hace falta un volcado "
            "descifrado hecho en tu consola (GodMode9: 'NCSD/CIA decrypted')." % product)
    exh_size = struct.unpack("<I", h[0x180:0x184])[0]
    if not exh_size:
        raise DumpError("la particion no tiene exheader (no es un ejecutable)")
    exefs_off, exefs_size = struct.unpack("<II", h[0x1A0:0x1A8])
    romfs_off, romfs_size = struct.unpack("<II", h[0x1B0:0x1B8])
    info["romfs"] = "%.1f MB en 0x%X" % (romfs_size * unit / 1048576, base + romfs_off * unit)

    exh = f.read(0x800)
    info["nombre_interno"] = exh[0:8].split(b"\0")[0].decode("ascii", "replace")
    compressed = bool(exh[0xD] & 1)
    info["code_comprimido"] = "si" if compressed else "no"
    segs = {}
    for name, o in (("text", 0x10), ("rodata", 0x20), ("data", 0x30)):
        addr, pages, ssz = struct.unpack("<III", exh[o:o + 12])
        segs[name] = (addr, pages, ssz)
        info["seg_" + name] = "0x%08X  %d bytes (%d paginas)" % (addr, ssz, pages)
    info["bss"] = "%d bytes" % struct.unpack("<I", exh[0x3C:0x40])[0]
    info["pila"] = "%d bytes" % struct.unpack("<I", exh[0x1C:0x20])[0]
    deps = [exh[0x40 + i * 8:0x48 + i * 8] for i in range(48)]
    info["modulos_sistema"] = " ".join("%016X" % struct.unpack("<Q", d)[0]
                                       for d in deps if any(d))
    services = []
    for i in range(34):
        s = exh[0x250 + i * 8:0x258 + i * 8].split(b"\0")[0]
        if s:
            services.append(s.decode("ascii", "replace"))
    info["servicios"] = " ".join(services)

    # ExeFS -> .code
    ex = base + exefs_off * unit
    f.seek(ex)
    eh = f.read(0x200)
    code = None
    files = []
    for i in range(10):
        name, off, fsz = struct.unpack("<8sII", eh[i * 16:(i + 1) * 16])
        name = name.split(b"\0")[0].decode("ascii", "replace")
        if not name:
            continue
        files.append("%s (%d)" % (name, fsz))
        if name == ".code":
            f.seek(ex + 0x200 + off)
            code = f.read(fsz)
    info["exefs"] = ", ".join(files)
    if code is None:
        raise DumpError("el ExeFS no contiene .code")
    if compressed:
        code = blz_decompress(code)
    # Comprobacion: lo descomprimido tiene que cubrir text+rodata+data por paginas.
    need = (segs["text"][1] + segs["rodata"][1]) * 0x1000 + segs["data"][2]
    info["code_bin"] = "%d bytes (esperado al menos %d: %s)" % (
        len(code), need, "correcto" if len(code) >= need else "NO CUADRA")
    return exh, code


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dump", type=Path)
    ap.add_argument("--out", type=Path, default=Path("dump"))
    ap.add_argument("--cxi", action="store_true", help="escribir tambien game.cxi")
    a = ap.parse_args(argv)
    try:
        total = a.dump.stat().st_size
        with open(a.dump, "rb") as f:
            base, size, info = locate(f, total)
            exh, code = parse_ncch(f, base, size, info)
            a.out.mkdir(parents=True, exist_ok=True)
            (a.out / "exheader.bin").write_bytes(exh)
            (a.out / "code.bin").write_bytes(code)
            if a.cxi:
                f.seek(base)
                with open(a.out / "game.cxi", "wb") as o:
                    left = size
                    while left > 0:
                        b = f.read(min(left, 1 << 22))
                        if not b:
                            break
                        o.write(b)
                        left -= len(b)
    except DumpError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 2
    text = "\n".join("%-16s %s" % (k, v) for k, v in info.items())
    (a.out / "info.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
