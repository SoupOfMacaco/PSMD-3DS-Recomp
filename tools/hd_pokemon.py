#!/usr/bin/env python3
"""Saca las texturas de los modelos 3D de todos los Pokemon y las reescala con IA.

pokemon_graphic.bin es un archivo FARC con ~25.000 ficheros BCH (modelos,
animaciones y texturas). En los que llevan texturas, los comandos de la GPU
dicen el tamano (registro 0x82), la direccion dentro de la seccion de datos
(0x85) y el formato (0x8E) de cada una. Se vuelcan con el nombre que les da el
runtime (ejemplo dump_raw de la bifurcacion de Zakuro) y se pasan por
tools/hd_pack.py. Asi quedan en alta definicion todos los Pokemon, no solo los
que ya han salido en pantalla.

  python tools/hd_pokemon.py <volcado.3ds> [--datos partida ...] [--archivo pokemon_graphic.bin]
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
BITS = {0: 32, 1: 24, 2: 16, 3: 16, 4: 16, 5: 16, 6: 16, 7: 8, 8: 8, 9: 8, 10: 4, 11: 4, 12: 4, 13: 8}
LADOS = (8, 16, 32, 64, 128, 256, 512, 1024)


def texturas(d):
    """(formato, ancho, alto, bytes) de cada textura de un BCH"""
    if d[:4] != b"BCH\0" or len(d) < 0x30:
        return
    p = 24 + (4 if d[4] > 0x20 else 0)
    gpu, data = struct.unpack("<2I", d[16:24])
    gpu_len = struct.unpack("<I", d[p + 12:p + 16])[0]
    cur = {}
    for q in range(gpu, min(gpu + gpu_len, len(d)) - 7, 4):
        par, cab = struct.unpack("<II", d[q:q + 8])
        if (cab >> 16) & 0xF != 0xF:
            continue
        reg = cab & 0xFFFF
        if reg == 0x82:
            cur["lado"] = par
        elif reg == 0x85:
            cur["dir"] = par
        elif reg == 0x8E:
            cur["fmt"] = par
        if len(cur) == 3:
            w, h, f, a = cur["lado"] >> 16, cur["lado"] & 0xFFFF, cur["fmt"], cur["dir"]
            cur = {}
            if f not in BITS or w not in LADOS or h not in LADOS:
                continue
            n = w * h * BITS[f] // 8
            if data + a + n <= len(d):
                yield f, w, h, d[data + a:data + a + n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--datos", nargs="*", default=[str(ROOT / "partida")])
    ap.add_argument("--archivo", default="pokemon_graphic.bin")
    ap.add_argument("--modelo", default="realesrgan-x4plus-anime",
                    help="realesrgan-x4plus para suelos y escenarios: no les alisa el dibujo")
    a = ap.parse_args()
    if not DUMP_RAW.exists():
        sys.exit("falta %s: cargo build --release -p zakuro-gpu --example dump_raw" % DUMP_RAW)
    r = romfs.RomFS(a.rom)
    for name, off, _size in r.walk():
        if name == a.archivo:
            break
    else:
        sys.exit("el volcado no tiene " + a.archivo)
    head = r.read(off, 0x40)
    fat_off, fat_len, data_off = struct.unpack("<3I", head[0x24:0x30])
    fat = r.read(off + fat_off, fat_len)
    content = struct.unpack("<I", fat[4:8])[0]
    entries, count = struct.unpack("<2I", fat[content:content + 8])
    out = ROOT / "upscale"
    volcado = out / Path(a.archivo).stem
    out.mkdir(exist_ok=True)
    seen, grupos = set(), {}
    for i in range(count):
        _hash, start, length = struct.unpack("<3I", fat[entries + i * 12:entries + i * 12 + 12])
        for f, w, h, datos in texturas(r.read(off + data_off + start, length)):
            key = hashlib.md5(datos).digest()
            if key in seen or not any(datos):
                continue
            seen.add(key)
            grupos.setdefault((f, w, h), []).append(datos)
    print("texturas distintas: %d en %d ficheros" % (len(seen), count))
    env = dict(os.environ, ZAKURO_DUMP_TEXTURES=str(volcado))
    for (f, w, h), lista in sorted(grupos.items()):
        blob = out / ("grupo-%s.raw" % Path(a.archivo).stem)
        blob.write_bytes(b"".join(lista))
        subprocess.run([str(DUMP_RAW), str(blob), str(f), str(w), str(h)], env=env, check=True, stdout=subprocess.DEVNULL)
        blob.unlink()
    return subprocess.run([sys.executable, str(ROOT / "tools/hd_pack.py"), "--volcado", str(volcado),
                           "--datos", *a.datos, "--modelos", "--modelo", a.modelo]).returncode


if __name__ == "__main__":
    sys.exit(main())
