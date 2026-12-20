#!/usr/bin/env python3
"""Reescala los atlas de suelo y paredes de las mazmorras sin que salga la cuadricula.

En esos atlas (256x512 y 128x512) el juego guarda pegados trozos que no tienen nada que ver: un suelo, un borde
de pared, un charco. Si se amplia el atlas entero, la IA ve un borde entre dos trozos y lo remarca con una linea
que luego aparece en el filo de cada baldosa. Aqui se parte el atlas en sus trozos (regiones de contenido
continuo, sobre una rejilla de 16 texels), se amplia cada uno por separado viendo alrededor solo su propio
contenido (repetido si el trozo es un suelo que se repite, estirado si no) y se vuelve a montar.

  python tools/hd_suelo.py --volcado upscale/random_map_graphic --datos partida data
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "upscale/realesrgan/realesrgan-ncnn-vulkan.exe"
TITLE = "0004000000174400"
ATLAS = {(256, 512), (128, 512)}
G = 16          # rejilla en la que el juego coloca los trozos
M = 8           # margen que ve la IA alrededor de cada trozo


def cortes(a):
    """entre que bloques vecinos de la rejilla cambia el contenido: (cortes horizontales, cortes verticales)"""
    a = a.astype(np.int16)
    h, w = a.shape[:2]

    def salto(a):                                   # cortes entre la fila y-1 y la y, para y multiplo de G
        n, m = a.shape[0] // G, a.shape[1] // G
        out = np.zeros((n, m), bool)                # out[i, j]: corte encima del bloque (i, j)
        for i in range(1, n):
            y = i * G
            for j in range(m):
                s = slice(j * G, (j + 1) * G)
                aqui = np.abs(a[y - 1, s] - a[y, s]).mean()
                # lo normal en este trozo: los saltos en los otros bordes de bloque ETC1 (cada 4 texels) cercanos
                cerca = [np.abs(a[y + k - 1, s] - a[y + k, s]).mean() for k in (-8, -4, 4, 8)]
                out[i, j] = aqui > 1.5 * np.mean(cerca) + 3
        return out

    return salto(a), salto(a.transpose(1, 0, 2)).T


def extiende(img, dentro, veces):
    """rellena lo de fuera de la mascara con el color del pixel de dentro mas cercano"""
    img, dentro = img.copy(), dentro.copy()
    for _ in range(veces):
        if dentro.all():
            break
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            v = np.roll(dentro, (dy, dx), (0, 1))
            c = np.roll(img, (dy, dx), (0, 1))
            if dy == 1: v[0] = False
            if dy == -1: v[-1] = False
            if dx == 1: v[:, 0] = False
            if dx == -1: v[:, -1] = False
            pon = v & ~dentro
            img[pon] = c[pon]
            dentro |= pon
    return img


def hoja(a):
    """el atlas partido en bloques de la rejilla, cada uno con su margen, puestos uno al lado de otro: en el margen
    de un bloque solo hay contenido de los vecinos con los que no hay corte; lo demas es el suyo, estirado"""
    ch, cv = cortes(a)
    n, m = ch.shape
    P = G + 2 * M
    pad = np.pad(a, ((M, M), (M, M), (0, 0)), mode="edge")
    out = np.zeros((n * P, m * P, 3), np.uint8)

    def paso(i, j, di, dj):                         # se puede pasar del bloque (i, j) al de al lado sin corte
        k, l = i + di, j + dj
        if not (0 <= k < n and 0 <= l < m):
            return False
        if di:
            return not ch[max(i, k), j]
        return not cv[i, max(j, l)]

    for i in range(n):
        for j in range(m):
            p = pad[i * G:i * G + P, j * G:j * G + P].copy()
            ok = np.zeros((P, P), bool)
            ok[M:M + G, M:M + G] = True
            zona = {-1: slice(0, M), 0: slice(M, M + G), 1: slice(M + G, P)}
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    if di == dj == 0:
                        continue
                    if di and dj:
                        v = (paso(i, j, di, 0) and paso(i + di, j, 0, dj)) or (paso(i, j, 0, dj) and paso(i, j + dj, di, 0))
                    else:
                        v = paso(i, j, di, dj)
                    ok[zona[di], zona[dj]] = v
            if not ok.all():
                p = extiende(p, ok, 2 * M)
            out[i * P:(i + 1) * P, j * P:(j + 1) * P] = p
    return out


def deshoja(hd, h, w):
    """de la hoja ya ampliada, el atlas ampliado"""
    P = (G + 2 * M) * 4
    out = np.zeros((h * 4, w * 4, 3), np.uint8)
    for i in range(h // G):
        for j in range(w // G):
            out[i * G * 4:(i + 1) * G * 4, j * G * 4:(j + 1) * G * 4] = hd[i * P + M * 4:i * P + (M + G) * 4, j * P + M * 4:j * P + (M + G) * 4]
    return out


def es_atlas(p):
    parts = p.stem.split("_")
    if len(parts) < 5 or parts[3] not in ("12", "13"):
        return False
    w, h = (int(v) for v in parts[1].split("x"))
    return (w, h) in ATLAS


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--volcado", type=Path, nargs="*", default=[ROOT / "texdump"])
    ap.add_argument("--datos", type=Path, nargs="*", default=[ROOT / "partida"])
    ap.add_argument("--modelo", default="realesrgan-x4plus")
    ap.add_argument("--forzar", action="store_true", help="rehacer tambien los que ya estan en el paquete")
    ap.add_argument("--ver", type=Path, help="solo guardar aqui un dibujo de las regiones encontradas")
    a = ap.parse_args()
    packs = [d / "mods" / TITLE / "textures" for d in a.datos]
    todo = {}
    for d in a.volcado:
        for p in sorted(d.glob("tex1_*.png")):
            if es_atlas(p) and (a.forzar or a.ver or not (packs[0] / p.name).exists()):
                todo.setdefault(p.name, p)
    todo = list(todo.values())
    if a.ver:
        a.ver.mkdir(parents=True, exist_ok=True)
        for p in todo:
            img = np.asarray(Image.open(p).convert("RGB"))
            Image.fromarray(hoja(img)).save(a.ver / p.name)
        print(len(todo), "atlas dibujados en", a.ver)
        return
    if not todo:
        return
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "in", Path(tmp) / "out"
        src.mkdir()
        dst.mkdir()
        plan = []
        for k, p in enumerate(todo):
            img = np.asarray(Image.open(p).convert("RGB"))
            Image.fromarray(hoja(img), "RGB").save(src / ("%04d.png" % k))
            plan.append((p, img))
        r = subprocess.run([str(EXE), "-i", str(src), "-o", str(dst), "-n", a.modelo, "-s", "4", "-f", "png"],
                           capture_output=True, text=True, cwd=EXE.parent)
        hechos = 0
        for k, (p, img) in enumerate(plan):
            h, w = img.shape[:2]
            f = dst / ("%04d.png" % k)
            o = np.asarray(Image.open(f).convert("RGB")) if f.exists() else None
            if o is None or o.shape[:2] != (h // G * (G + 2 * M) * 4, w // G * (G + 2 * M) * 4):
                print("sin terminar:", p.name, file=sys.stderr)
                continue
            hd = deshoja(o, h, w)
            # la tarjeta a veces devuelve trozos en negro: se nota en que el original ahi no lo es
            peq = np.asarray(Image.fromarray(hd).resize((w // 8, h // 8), Image.BOX)).astype(int).sum(2)
            ori = np.asarray(Image.fromarray(img).resize((w // 8, h // 8), Image.BOX)).astype(int).sum(2)
            if ((peq < 12) & (ori > 60)).any():
                print("con trozos en negro:", p.name, file=sys.stderr)
                continue
            out = Image.fromarray(hd, "RGB").convert("RGBA")
            alpha = Image.open(p).convert("RGBA").split()[3]
            if alpha.getextrema() != (255, 255):
                out.putalpha(alpha.resize(out.size, Image.BICUBIC))
            for pack in packs:
                pack.mkdir(parents=True, exist_ok=True)
                out.save(pack / p.name)
            hechos += 1
        if hechos != len(todo):
            print(r.stderr[-400:], file=sys.stderr)
    print("atlas de suelo reescalados:", hechos, "de", len(todo))


if __name__ == "__main__":
    main()
