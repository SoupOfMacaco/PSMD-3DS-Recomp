#!/usr/bin/env python3
"""Saca de tu volcado los retratos de la pantalla de carga y del instalador.

Charmander, Squirtle, Bulbasaur y Eevee: sus retratos estan en face_graphic.bin (un archivo FARC cuyas entradas se
buscan por el CRC32 del nombre en UTF-16), como imagenes RGB de 64x64 en el orden de teselas de la consola. Se
guardan como medallones redondos de 256x256 en <datos>/carga/1.png .. 4.png, de donde los toma el programa al
arrancar. Salen de tu copia del juego y se quedan en tu equipo: nada de esto va en el repositorio.

  python tools/carga.py <volcado.3ds> [--datos partida] [--nombres hitokage zenigame fushigidane iibui]
"""
import argparse
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import romfs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LADO = 256


def morton(i):
    x = y = 0
    for b in range(3):
        x |= ((i >> (2 * b)) & 1) << b
        y |= ((i >> (2 * b + 1)) & 1) << b
    return x, y


def retrato(datos):
    """RGB8 de 64x64 de la consola (teselas de 8x8 en orden Z, BGR, de abajo arriba) a imagen."""
    img = Image.new("RGB", (64, 64))
    px = img.load()
    p = 0
    for ty in range(8):
        for tx in range(8):
            for i in range(64):
                x, y = morton(i)
                b, g, r = datos[p], datos[p + 1], datos[p + 2]
                p += 3
                px[tx * 8 + x, 63 - (ty * 8 + y)] = (r, g, b)
    return img


def nitido(img):
    """El retrato visible (54x54; el resto de la imagen es relleno) a LADO: con Real-ESRGAN si esta, si no interpolado."""
    img = img.crop((0, 0, 54, 54))
    exe = ROOT / "upscale/realesrgan/realesrgan-ncnn-vulkan.exe"
    if exe.exists():
        with tempfile.TemporaryDirectory() as tmp:
            entrada, salida = Path(tmp) / "a.png", Path(tmp) / "b.png"
            img.save(entrada)
            hecho = subprocess.run([str(exe), "-i", str(entrada), "-o", str(salida), "-n", "realesrgan-x4plus-anime", "-s", "4"],
                                   cwd=exe.parent, capture_output=True)
            if hecho.returncode == 0 and salida.exists():
                img = Image.open(salida).convert("RGB")
    return img.resize((LADO, LADO), Image.LANCZOS)


def medallon(img):
    grande = nitido(img).convert("RGBA")
    mascara = Image.new("L", (LADO * 4, LADO * 4), 0)
    ImageDraw.Draw(mascara).ellipse((8, 8, LADO * 4 - 8, LADO * 4 - 8), fill=255)
    grande.putalpha(mascara.resize((LADO, LADO), Image.LANCZOS))
    aro = Image.new("RGBA", (LADO * 4, LADO * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(aro)
    d.ellipse((8, 8, LADO * 4 - 8, LADO * 4 - 8), outline=(255, 214, 64, 255), width=40)
    d.ellipse((8, 8, LADO * 4 - 8, LADO * 4 - 8), outline=(120, 80, 10, 255), width=8)
    return Image.alpha_composite(grande, aro.resize((LADO, LADO), Image.LANCZOS))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--datos", default=str(ROOT / "partida"))
    ap.add_argument("--nombres", nargs="*", default=["hitokage", "zenigame", "fushigidane", "iibui"])
    a = ap.parse_args()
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
    tabla = {}
    for i in range(count):
        h, start, length = struct.unpack("<3I", fat[entries + i * 12:entries + i * 12 + 12])
        tabla[h] = (start, length)
    out = Path(a.datos) / "carga"
    out.mkdir(parents=True, exist_ok=True)
    hechos = 0
    for n, nombre in enumerate(a.nombres, 1):
        clave = zlib.crc32((nombre + "_00.bin").encode("utf-16le")) & 0xFFFFFFFF
        if clave not in tabla or tabla[clave][1] != 64 * 64 * 3:
            print("sin retrato de", nombre)
            continue
        start, length = tabla[clave]
        medallon(retrato(r.read(off + data_off + start, length))).save(out / ("%d.png" % n))
        hechos += 1
    print("retratos de la pantalla de carga: %d en %s" % (hechos, out))
    return 0 if hechos else 1


if __name__ == "__main__":
    sys.exit(main())
