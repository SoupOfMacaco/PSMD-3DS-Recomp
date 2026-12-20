#!/usr/bin/env python3
"""Reescala con IA las texturas volcadas del juego y las instala como paquete.

El runtime guarda en una carpeta cada textura que el juego usa
(ZAKURO_DUMP_TEXTURES, lo activa jugar.cmd). Este script pasa las que aun no
estan en el paquete por Real-ESRGAN (4x, modelo de dibujo) y las deja en
<datos>/mods/<titulo>/textures, de donde el runtime las carga al arrancar.

  python tools/hd_pack.py [--volcado texdump] [--datos partida ...] [--vigilar]

Todo lo que genera sale de tu copia del juego: no se sube a ningun sitio.
Necesita upscale/realesrgan/realesrgan-ncnn-vulkan.exe (publicaciones de
xinntao/Real-ESRGAN en GitHub) y Pillow.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "upscale/realesrgan/realesrgan-ncnn-vulkan.exe"
TITLE = "0004000000174400"
# formatos de solo brillo/transparencia (fuentes, mascaras): los amplia mejor el propio runtime
MASKS = {"5", "7", "8", "9", "10", "11"}
# texturas comprimidas ETC1: las de los modelos 3D y los escenarios (solo con --modelos)
ETC1 = {"12", "13"}


def wanted(path, models=False):
    parts = path.stem.split("_")          # tex1_WxH_HASH_FORMATO_mip0
    if len(parts) < 5 or parts[3] in MASKS or (parts[3] in ETC1 and not models):
        return False
    w, h = (int(v) for v in parts[1].split("x"))
    if w * h > 512 * 512 or w < 8 or h < 8:
        return False
    try:
        img = Image.open(path).convert("RGBA")
    except OSError:
        return False                      # a medio escribir: se vera en la siguiente pasada
    r, g, b, a = img.split()
    if r.tobytes() == g.tobytes() == b.tobytes():
        return False                      # gris: es una mascara aunque el formato tenga color
    return a.getextrema()[1] != 0         # del todo transparente: nada que reescalar


def run(dump, packs, model, models=False):
    packs[0].mkdir(parents=True, exist_ok=True)
    new = [p for p in sorted(dump.glob("tex1_*.png")) if not (packs[0] / p.name).exists()]
    new = [p for p in new if wanted(p, models)]
    if not new:
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "in", Path(tmp) / "out"
        src.mkdir()
        dst.mkdir()
        for p in new:
            shutil.copyfile(p, src / p.name)
        r = subprocess.run([str(EXE), "-i", str(src), "-o", str(dst), "-n", model, "-s", "4", "-f", "png"],
                           capture_output=True, text=True, cwd=EXE.parent)
        done = 0
        for p in new:
            out = dst / p.name
            if not out.exists():
                continue
            # la transparencia original, ampliada con suavidad: el modelo la deja con bordes sucios
            hd = Image.open(out).convert("RGBA")
            alpha = Image.open(p).convert("RGBA").split()[3]
            if alpha.getextrema() != (255, 255):
                hd.putalpha(alpha.resize(hd.size, Image.BICUBIC))
            for pack in packs:
                pack.mkdir(parents=True, exist_ok=True)
                hd.save(pack / p.name)
            done += 1
        if done != len(new):
            print(r.stderr[-400:], file=sys.stderr)
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--volcado", type=Path, default=ROOT / "texdump")
    ap.add_argument("--datos", type=Path, nargs="*", default=[ROOT / "partida"])
    ap.add_argument("--modelo", default="realesrgan-x4plus-anime")
    ap.add_argument("--modelos", action="store_true", help="tambien las texturas de modelos 3D y escenarios")
    ap.add_argument("--vigilar", action="store_true", help="seguir reescalando lo que vaya apareciendo")
    a = ap.parse_args()
    if not EXE.exists():
        sys.exit("falta %s" % EXE)
    packs = [d / "mods" / TITLE / "textures" for d in a.datos]
    while True:
        n = run(a.volcado, packs, a.modelo, a.modelos)
        if n:
            print("reescaladas %d texturas nuevas (%d en el paquete)" % (n, len(list(packs[0].glob("*.png")))),
                  flush=True)
        if not a.vigilar:
            break
        time.sleep(5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
