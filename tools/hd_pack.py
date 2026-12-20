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

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
from hd_fuente import nitida

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "upscale/realesrgan/realesrgan-ncnn-vulkan.exe"
TITLE = "0004000000174400"
# formatos de solo brillo/transparencia (fuentes, mascaras): los amplia mejor el propio runtime
MASKS = {"5", "7", "8", "9", "10", "11"}
# atlas de suelo y paredes de las mazmorras: el juego recorta de ellos baldosas que no son vecinas, y cualquier
# ampliacion que mezcle texels (la IA, incluso una bicubica) mete en el borde de cada baldosa el color del texel de
# al lado: una cuadricula de lineas. Se quedan con su textura original, que el runtime amplia con xBRZ sin mezclar
ATLAS_SUELO = {(256, 512), (128, 512)}
# texturas comprimidas ETC1: las de los modelos 3D y los escenarios (solo con --modelos)
ETC1 = {"12", "13"}


def wanted(path, models=False):
    parts = path.stem.split("_")          # tex1_WxH_HASH_FORMATO_mip0
    if len(parts) < 5 or parts[3] in MASKS or (parts[3] in ETC1 and not models):
        return False
    w, h = (int(v) for v in parts[1].split("x"))
    if parts[3] in ETC1 and (w, h) in ATLAS_SUELO:
        return False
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


def alfa_hd(alpha, size):
    """la transparencia original ampliada: con el borde trazado y duro donde la original lo tiene duro (iconos,
    cifras), y suave donde se desvanece poco a poco (sombras, brillos), que endurecida quedaria a escalones"""
    suave = alpha.resize(size, Image.BICUBIC)
    if size != (alpha.width * 4, alpha.height * 4):
        return suave
    dura = Image.fromarray((np.clip(nitida(alpha), 0, 1) * 255 + 0.5).astype(np.uint8), "L")
    salto = np.asarray(alpha.filter(ImageFilter.MaxFilter(3)), dtype=np.int16) - np.asarray(alpha.filter(ImageFilter.MinFilter(3)), dtype=np.int16)
    peso = Image.fromarray((np.clip((salto - 70) / 60.0, 0, 1) * 255).astype(np.uint8), "L")
    peso = peso.filter(ImageFilter.MaxFilter(3)).resize(size, Image.BILINEAR)
    return Image.composite(dura, suave, peso)


def realfa(dump, packs):
    """rehace la transparencia de lo ya reescalado (sin pasar otra vez por la IA)"""
    n = 0
    for p in sorted(dump.glob("tex1_*.png")):
        if p.stem.split("_")[3] in ETC1 | MASKS or not (packs[0] / p.name).exists():
            continue
        try:
            alpha = Image.open(p).convert("RGBA").split()[3]
        except OSError:
            continue                      # a medio escribir
        if alpha.getextrema() == (255, 255):
            continue
        hd = Image.open(packs[0] / p.name).convert("RGBA")
        hd.putalpha(alfa_hd(alpha, hd.size))
        for pack in packs:
            if (pack / p.name).exists():
                hd.save(pack / p.name)
        n += 1
    return n


RELLENO = 16


def rellena(img):
    """la imagen con un margen alrededor, para que la IA vea que hay al otro lado del borde: lo del lado contrario
    si la textura se repite (un suelo: asi sus bordes siguen casando y no queda linea entre baldosas), o el propio
    borde estirado si no (un atlas, un retrato)"""
    a = np.asarray(img, dtype=np.int16)

    def se_repite(primero, ultimo, segundo):
        junto = np.abs(primero - segundo).mean()
        return np.abs(primero - ultimo).mean() <= 2.5 * junto + 3

    modos = [("wrap" if se_repite(a[0], a[-1], a[1]) else "edge"), ("wrap" if se_repite(a[:, 0], a[:, -1], a[:, 1]) else "edge")]
    out = np.pad(a, ((RELLENO, RELLENO), (0, 0), (0, 0)), mode=modos[0])
    out = np.pad(out, ((0, 0), (RELLENO, RELLENO), (0, 0)), mode=modos[1])
    return Image.fromarray(out.astype(np.uint8), "RGB")


def bordes_rectos(orig, hd):
    """endurece en la imagen ampliada los bordes rectos y largos del original: son las fronteras entre celdas de un
    atlas. La IA los suaviza, y la baldosa que el juego recorta justo hasta ese borde se llevaba en su ultima fila
    de texels el color de la celda de al lado: una linea alrededor de cada baldosa del suelo.
    orig y hd: matrices RGB; hd mide 4 veces orig. Devuelve hd corregida y cuantos tramos toco."""
    o = orig.astype(np.int16)
    out = hd.copy()
    tramos = 0
    for eje in (0, 1):                       # 0: fronteras entre filas, 1: entre columnas
        a = o if eje == 0 else o.transpose(1, 0, 2)
        h = out if eje == 0 else out.transpose(1, 0, 2)
        salto = np.abs(a[1:] - a[:-1]).max(axis=2) > 12          # [frontera, posicion a lo largo]
        # liso a ambos lados: lo que cambia es de una celda a otra, no un dibujo que cruza
        liso = (np.abs(a[1:-2] - a[:-3]).max(axis=2) < 10) & (np.abs(a[3:] - a[2:-1]).max(axis=2) < 10)
        for f in range(1, salto.shape[0] - 1):
            marca = salto[f] & liso[f - 1]
            i = 0
            n = marca.shape[0]
            while i < n:
                if not marca[i]:
                    i += 1
                    continue
                j = i
                while j < n and marca[j]:
                    j += 1
                if j - i >= 16:              # recto y largo
                    y0, y1 = 4 * f, 4 * (f + 1)      # ultima fila de arriba: y0..y0+3 ; primera de abajo: y1..y1+3
                    h[y0 + 1:y0 + 4, 4 * i:4 * j] = h[y0:y0 + 1, 4 * i:4 * j]
                    h[y1:y1 + 3, 4 * i:4 * j] = h[y1 + 3:y1 + 4, 4 * i:4 * j]
                    tramos += 1
                i = j
    return out, tramos


def rebordea(dump, packs):
    """aplica bordes_rectos a lo ya reescalado de un volcado (sin pasar otra vez por la IA)"""
    n = 0
    for p in sorted(dump.glob("tex1_*.png")):
        if not (packs[0] / p.name).exists():
            continue
        try:
            orig = Image.open(p).convert("RGBA")
            hd = Image.open(packs[0] / p.name).convert("RGBA")
        except OSError:
            continue
        if hd.size != (orig.width * 4, orig.height * 4):
            continue
        rgb, tramos = bordes_rectos(np.asarray(orig.convert("RGB")), np.asarray(hd.convert("RGB")))
        if not tramos:
            continue
        nueva = Image.fromarray(rgb, "RGB").convert("RGBA")
        nueva.putalpha(hd.split()[3])
        for pack in packs:
            if (pack / p.name).exists():
                nueva.save(pack / p.name)
        n += 1
    return n


def negras(dump, packs):
    """quita del paquete las que salieron en negro sin serlo (la IA las deja asi cuando falta memoria en la tarjeta
    grafica, por ejemplo con dos tandas a la vez), para que la siguiente pasada las rehaga"""
    n = 0
    for p in sorted(dump.glob("tex1_*.png")):
        hd = packs[0] / p.name
        if not hd.exists():
            continue
        try:
            a = np.asarray(Image.open(hd).convert("RGB").resize((8, 8), Image.BOX), dtype=np.int16).max(axis=2)
            b = np.asarray(Image.open(p).convert("RGB").resize((8, 8), Image.BOX), dtype=np.int16).max(axis=2)
        except OSError:
            continue
        # por trozos: a veces solo queda en negro la parte de abajo
        oscura = era = bool(((a < 8) & (b > 30)).any())
        if oscura and era:
            for pack in packs:
                (pack / p.name).unlink(missing_ok=True)
            n += 1
    return n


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
            rellena(Image.open(p).convert("RGB")).save(src / p.name)
        r = subprocess.run([str(EXE), "-i", str(src), "-o", str(dst), "-n", model, "-s", "4", "-f", "png"],
                           capture_output=True, text=True, cwd=EXE.parent)
        done = 0
        for p in new:
            out = dst / p.name
            if not out.exists():
                continue
            # la transparencia original, ampliada con suavidad: el modelo la deja con bordes sucios
            hd = Image.open(out).convert("RGBA")
            hd = hd.crop((RELLENO * 4, RELLENO * 4, hd.width - RELLENO * 4, hd.height - RELLENO * 4))
            if hd.size == (4 * Image.open(p).width, 4 * Image.open(p).height):
                rgb, _ = bordes_rectos(np.asarray(Image.open(p).convert("RGB")), np.asarray(hd.convert("RGB")))
                hd = Image.fromarray(rgb, "RGB").convert("RGBA")
            alpha = Image.open(p).convert("RGBA").split()[3]
            if alpha.getextrema() != (255, 255):
                hd.putalpha(alfa_hd(alpha, hd.size) if p.stem.split("_")[3] not in ETC1 else alpha.resize(hd.size, Image.BICUBIC))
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
    ap.add_argument("--bordes", action="store_true", help="solo endurecer los bordes de atlas de lo ya reescalado")
    ap.add_argument("--realfa", action="store_true", help="solo rehacer la transparencia de lo ya reescalado")
    a = ap.parse_args()
    packs = [d / "mods" / TITLE / "textures" for d in a.datos]
    quitadas = negras(a.volcado, packs)
    if quitadas:
        print("%d texturas en negro quitadas para rehacerlas" % quitadas, flush=True)
    if a.bordes:
        print("bordes de atlas endurecidos en %d texturas" % rebordea(a.volcado, packs))
        return 0
    if a.realfa:
        print("transparencia rehecha en %d texturas" % realfa(a.volcado, packs))
        return 0
    if not EXE.exists():
        sys.exit("falta %s" % EXE)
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
