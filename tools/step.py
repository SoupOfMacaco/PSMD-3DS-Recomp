#!/usr/bin/env python3
"""Avanza el juego sin ventana, con el codigo recompilado, y saca capturas.

Arnes de pruebas: carga un estado (o arranca de cero), aplica entradas
guionizadas, corre N fotogramas, guarda capturas PNG de las dos pantallas y
el estado final. Todo lo que escribe va a play/ (ignorada por git).

  python tools/step.py NOMBRE_SALIDA [--desde NOMBRE] -n 600 \
        -i "30:A,90:DOWN,150:A" [--fotos 200,400]

Los fotogramas de -i y --fotos son relativos al inicio del paso. Cada boton
se mantiene 6 fotogramas. Botones: A B X Y L R START SELECT UP DOWN LEFT
RIGHT CUP CDOWN CLEFT CRIGHT, y @XxY para tocar la pantalla inferior.
"A*5@20" repite A cinco veces cada 20 fotogramas.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PLAY = ROOT / "play"
BOOT = ROOT / "target/release/examples/boot.exe"
LIB = ROOT / "port/psmd.dll"


def expand(script, base):
    out = []
    for item in filter(None, (s.strip() for s in script.split(","))):
        at, what = item.split(":", 1)
        m = re.fullmatch(r"(.+?)\*(\d+)(?:@(\d+))?", what)
        if m:
            what, count, every = m.group(1), int(m.group(2)), int(m.group(3) or 20)
        else:
            count, every = 1, 0
        for k in range(count):
            out.append("%d:%s" % (base + int(at) + k * every, what))
    return ",".join(out)


def to_png(top, bottom, dest):
    a, b = Image.open(top), Image.open(bottom)
    w = max(a.width, b.width)
    img = Image.new("RGB", (w, a.height + b.height), (0, 0, 0))
    img.paste(a, ((w - a.width) // 2, 0))
    img.paste(b, ((w - b.width) // 2, a.height))
    img.save(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--desde")
    ap.add_argument("-n", type=int, default=300)
    ap.add_argument("-i", default="")
    ap.add_argument("--fotos", default="")
    ap.add_argument("--rom", default=os.environ.get("PSMD_ROM", ""))
    ap.add_argument("--interprete", action="store_true")
    ap.add_argument("--log", default="")
    a = ap.parse_args()
    if not a.rom:
        sys.exit("falta --rom o la variable PSMD_ROM con la ruta del volcado")
    PLAY.mkdir(exist_ok=True)
    tmp = PLAY / "tmp"
    tmp.mkdir(exist_ok=True)
    for p in tmp.glob("zakuro-*.ppm"):
        p.unlink()

    base = 0
    env = dict(os.environ)
    if a.desde:
        base = int((PLAY / (a.desde + ".frame")).read_text())
        env["ZAKURO_LOAD"] = str(PLAY / (a.desde + ".state"))
    end = base + a.n
    env.update({
        "TMP": str(tmp), "TEMP": str(tmp),
        "ZAKURO_DATA": str(ROOT / "data"),
        "ZAKURO_RASTERIZER": os.environ.get("PSMD_RASTER", "hardware"),
        "ZAKURO_LANGUAGE": "5",
        "ZAKURO_RESOLUTION": os.environ.get("PSMD_RES", "1"),
        "ZAKURO_CLOCK": "1766188800",
        "ZAKURO_SAVE_AT": "%d:%s" % (end - 1, PLAY / (a.out + ".state")),
    })
    if not a.interprete:
        env["ZAKURO_RECOMPILED"] = str(LIB)
    if a.i:
        env["ZAKURO_INPUT"] = expand(a.i, base)
    shots = [base + int(f) for f in a.fotos.split(",") if f.strip()]
    if shots:
        env["ZAKURO_DUMP_AT"] = ",".join(map(str, shots))
    if a.log:
        env["RUST_LOG"] = a.log
    r = subprocess.run([str(BOOT), a.rom, str(end)], env=env, capture_output=True,
                       text=True, errors="replace")
    (PLAY / (a.out + ".txt")).write_text(r.stdout + "\n--- stderr ---\n" + r.stderr,
                                         encoding="utf-8")
    keep = [l for l in (r.stdout + r.stderr).splitlines()
            if re.search(r"WARN|ERROR|PANIC|panicked|interpreted|unmapped|could not|MIPS", l)]
    print("\n".join(keep[-12:]))
    if r.returncode:
        print("codigo de salida", r.returncode)
    # el estado se guarda al empezar el ultimo fotograma
    (PLAY / (a.out + ".frame")).write_text(str(end - 1))
    for f in shots:
        t, b = tmp / ("zakuro-top-%d.ppm" % f), tmp / ("zakuro-bottom-%d.ppm" % f)
        if t.exists() and b.exists():
            to_png(t, b, PLAY / ("%s-%d.png" % (a.out, f - base)))
    t, b = tmp / "zakuro-top.ppm", tmp / "zakuro-bottom.ppm"
    if t.exists() and b.exists():
        to_png(t, b, PLAY / (a.out + ".png"))
        print("captura:", PLAY / (a.out + ".png"))
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
