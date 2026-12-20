#!/usr/bin/env python3
"""Explorador automatico de una planta de mazmorra (arnes de pruebas).

Recorre la planta en profundidad leyendo el minimapa de la pantalla inferior
(punto amarillo = jugador) y, cuando aparece la pregunta de las escaleras,
contesta que si. Usa tools/step.py para cada paso.

  python tools/explore.py ESTADO_INICIAL ESTADO_FINAL [--max 400]
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
PLAY = ROOT / "play"
DIRS = {"UP": (0, -1), "DOWN": (0, 1), "LEFT": (-1, 0), "RIGHT": (1, 0)}
BACK = {"UP": "DOWN", "DOWN": "UP", "LEFT": "RIGHT", "RIGHT": "LEFT"}


def step(out, desde, n, inputs):
    r = subprocess.run([sys.executable, str(ROOT / "tools/step.py"), out, "--desde", desde,
                        "-n", str(n), "-i", inputs], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("step fallo:\n" + r.stdout + r.stderr)
    return Image.open(PLAY / (out + ".png")).convert("RGB")


def keep(src, dst):
    for ext in (".state", ".frame", ".png"):
        shutil.copyfile(PLAY / (src + ext), PLAY / (dst + ext))


def player(img):
    px = img.load()
    pts = [(x, y) for y in range(525 - 240, 455) for x in range(40, 360)
           if px[x, y][0] > 240 and px[x, y][1] > 240 and px[x, y][2] < 60]
    if not pts:
        return None
    # el jugador es un punto de 2x2; el icono de escaleras es mas grande
    return (min(p[0] for p in pts), min(p[1] for p in pts)) if len(pts) <= 6 else \
        (sum(p[0] for p in pts) // len(pts), sum(p[1] for p in pts) // len(pts))


def scrolled(a, b):
    """La camara sigue al jugador: si el fondo se ha desplazado, es que ha andado."""
    d = ImageChops.difference(a.crop((0, 35, 400, 165)), b.crop((0, 35, 400, 165))).convert("L")
    h = d.histogram()
    return sum(h[25:]) / sum(h) > 0.15


def explored(img):
    px = img.load()
    return sum(1 for y in range(285, 455) for x in range(40, 360)
               if px[x, y][2] > px[x, y][0] + 25 and px[x, y][2] > px[x, y][1] + 10)


def prompt(img):
    """Cuadro Si/No de '¿Quieres seguir avanzando?' en la pantalla superior."""
    px = img.load()
    box = sum(1 for y in range(120, 152) for x in range(355, 392) if min(px[x, y]) > 225)
    left = sum(1 for y in range(180, 222) for x in range(40, 105) if min(px[x, y]) > 225)
    mid = sum(1 for y in range(180, 198) for x in range(118, 290) if min(px[x, y]) > 225)
    return box > 15 and left < 5 and mid > 60


def enemy(img, d):
    """Anillo rojo de un enemigo en la casilla contigua en esa direccion."""
    dx, dy = DIRS[d]
    cx, cy = 200 + 56 * dx, 128 + 40 * dy
    px = img.load()
    n = sum(1 for y in range(cy - 20, cy + 20) for x in range(cx - 24, cx + 24)
            if px[x, y][0] > 180 and px[x, y][1] < 90 and px[x, y][2] < 120)
    return n > 12


def dialog(img):
    """Cuadro de dialogo color crema en la parte baja de la pantalla superior."""
    px = img.load()
    n = sum(1 for y in range(178, 226, 4) for x in range(30, 370, 4)
            if px[x, y][0] > 215 and px[x, y][1] > 215 and px[x, y][2] > 185)
    if n > 600:
        return True
    # ventana oscura de "Consejos" (titulo naranja arriba, se cierra con A)
    tip = sum(1 for y in range(22, 40) for x in range(60, 340)
              if px[x, y][0] > 225 and 60 < px[x, y][1] < 150 and px[x, y][2] < 60)
    return tip > 60


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("start")
    ap.add_argument("end")
    ap.add_argument("--max", type=int, default=400)
    a = ap.parse_args()

    keep(a.start, "x_cur")
    img = Image.open(PLAY / "x_cur.png").convert("RGB")
    base = explored(img)
    pos = (0, 0)
    seen = {pos}
    walls = set()
    path = []          # direcciones tomadas (para retroceder)
    moves = 0
    restarts = 0

    def try_move(d):
        """Devuelve 'ok', 'muro', 'planta' o 'pregunta'."""
        nonlocal img, moves
        for _ in range(6):
            if not dialog(img):
                break
            img = step("x_try", "x_cur", 60, "5:A")
            keep("x_try", "x_cur")
        for attempt in range(8):
            moves += 1
            before = img
            new = step("x_try", "x_cur", 75, "5:" + d)
            if prompt(new):
                keep("x_try", "x_prompt")
                keep("x_try", "x_cur")
                img = new
                return "pregunta"
            if explored(new) < base * 0.5 and explored(new) < explored(img) * 0.5:
                keep("x_try", "x_cur")
                img = new
                return "planta"
            keep("x_try", "x_cur")
            img = new
            if scrolled(before, new):
                return "ok"
            if dialog(new):
                img = step("x_try", "x_cur", 60, "5:A")
                keep("x_try", "x_cur")
                continue
            if not enemy(new, d):
                break
            # enemigo delante: Ascuas (L+A) mirando hacia el
            img = step("x_try", "x_cur", 230, "5:L*8@6,45:L+A")
            keep("x_try", "x_cur")
        return "muro"

    result = "agotado"
    while moves < a.max:
        moved = False
        for d, (dx, dy) in DIRS.items():
            nxt = (pos[0] + dx, pos[1] + dy)
            if nxt in seen or (pos, d) in walls:
                continue
            r = try_move(d)
            print(moves, pos, d, r, flush=True)
            if r == "ok":
                pos = nxt
                seen.add(pos)
                path.append(d)
                moved = True
                break
            if r in ("pregunta", "planta"):
                result = r
                break
            walls.add((pos, d))
        if result != "agotado":
            break
        if not moved:
            if not path:
                # sin camino de vuelta: se empieza un recorrido nuevo desde aqui
                restarts += 1
                if restarts > 12:
                    result = "sin salida"
                    break
                pos = (0, 0)
                seen = {pos}
                walls = set()
                continue
            d = BACK[path.pop()]
            r = try_move(d)
            print(moves, pos, "vuelve", d, r, flush=True)
            if r in ("pregunta", "planta"):
                result = r
                break
            if r == "ok":
                pos = (pos[0] + DIRS[d][0], pos[1] + DIRS[d][1])
            else:
                # el retroceso fallo (companero o enemigo en medio): se pierde la referencia
                path.clear()
    print("resultado:", result, "tras", moves, "pasos")
    if result == "pregunta":
        img = step("x_try", "x_cur", 500, "10:A,200:A*10@28")
        keep("x_try", "x_cur")
    keep("x_cur", a.end)
    return 0 if result in ("pregunta", "planta") else 1


if __name__ == "__main__":
    sys.exit(main())
