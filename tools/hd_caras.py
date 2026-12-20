#!/usr/bin/env python3
"""Saca todos los retratos del juego (face_graphic.bin) y los reescala con IA.

Los retratos estan en el RomFS como imagenes RGB de 64x64 sin comprimir. Se
vuelcan con el mismo nombre que les da el runtime (ejemplo dump_raw de la
bifurcacion de Zakuro) y se pasan por tools/hd_pack.py. Asi quedan en alta
definicion los de todos los Pokemon, no solo los que ya han salido en pantalla.

  python tools/hd_caras.py <volcado.3ds> [--datos partida ...]
"""
import argparse
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import romfs

ROOT = Path(__file__).resolve().parent.parent
DUMP_RAW = ROOT / "target/release/examples/dump_raw.exe"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--datos", nargs="*", default=[str(ROOT / "partida")])
    a = ap.parse_args()
    if not DUMP_RAW.exists():
        sys.exit("falta %s: cargo build --release -p zakuro-gpu --example dump_raw" % DUMP_RAW)
    r = romfs.RomFS(a.rom)
    for name, off, _size in r.walk():
        if name == "face_graphic.bin":
            break
    else:
        sys.exit("el volcado no tiene face_graphic.bin")
    head = r.read(off, 0x40)
    fat_off, fat_len, data_off = struct.unpack("<3I", head[0x24:0x30])
    fat = r.read(off + fat_off, fat_len)
    content = struct.unpack("<I", fat[4:8])[0]
    entries, count = struct.unpack("<2I", fat[content:content + 8])
    out = ROOT / "upscale"
    out.mkdir(exist_ok=True)
    seen = set()
    with open(out / "caras.raw", "wb") as blob:
        for i in range(count):
            _hash, start, length = struct.unpack("<3I", fat[entries + i * 12:entries + i * 12 + 12])
            data = r.read(off + data_off + start, length)
            key = hashlib.md5(data).digest()
            if length != 64 * 64 * 3 or key in seen or not any(data):
                continue
            seen.add(key)
            blob.write(data)
    print("retratos distintos: %d de %d" % (len(seen), count))
    env = dict(os.environ, ZAKURO_DUMP_TEXTURES=str(out / "caras"))
    subprocess.run([str(DUMP_RAW), str(out / "caras.raw"), "1", "64", "64"], env=env, check=True)
    (out / "caras.raw").unlink()
    return subprocess.run([sys.executable, str(ROOT / "tools/hd_pack.py"), "--volcado", str(out / "caras"),
                           "--datos", *a.datos]).returncode


if __name__ == "__main__":
    sys.exit(main())
