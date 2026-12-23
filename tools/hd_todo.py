#!/usr/bin/env python3
"""Genera de una vez el paquete de texturas en alta definicion, a partir de tu volcado.

Encadena las demas herramientas hd_*: retratos, modelos de los Pokemon, escenarios, objetos y trampas, y los atlas de
suelo y pared de las mazmorras. Todo sale de tu copia del juego y se queda en tu equipo (carpetas que git ignora).
Lo que ya esta en el paquete no se repite, asi que se puede cortar y volver a lanzar.

  python tools/hd_todo.py <volcado.3ds> [--datos partida] [--solo caras pokemon escenarios suelos]

Necesita upscale/realesrgan/realesrgan-ncnn-vulkan.exe y el ejemplo dump_raw de la bifurcacion de Zakuro:
  cargo build --release --manifest-path upstream/zakuro/Cargo.toml -p zakuro-gpu --example dump_raw --target-dir target

Las letras (tools/hd_fuente.py) no entran aqui: su atlas lo guarda el juego la primera vez que se abre con jugar.cmd.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"

# archivos del RomFS con texturas de escenario, objetos y trampas: con el modelo general, que no alisa el dibujo
ESCENARIOS = [
    "random_map_graphic.bin", "town_map_graphic.bin", "event_map_graphic.bin", "parts_map_graphic.bin",
    "area_map_graphic.bin", "boss_map_graphic.bin", "encount_map_graphic.bin", "paradise_map_graphic.bin",
    "sky_map_graphic.bin", "gimmick_graphic.bin", "item_trap_graphic.bin", "model_texture_graphics.bin",
]


def paso(titulo, orden):
    print("\n== %s" % titulo, flush=True)
    antes = time.time()
    codigo = subprocess.run([sys.executable] + [str(x) for x in orden]).returncode
    print("   %s en %d min" % ("hecho" if codigo == 0 else "FALLO (codigo %d)" % codigo, (time.time() - antes) // 60), flush=True)
    return codigo == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--datos", nargs="*", default=[str(ROOT / "partida")])
    ap.add_argument("--solo", nargs="*", default=["caras", "pokemon", "escenarios", "suelos"],
                    choices=["caras", "pokemon", "escenarios", "suelos"])
    ap.add_argument("--archivos", nargs="*", default=ESCENARIOS, help="archivos de escenario a tratar")
    a = ap.parse_args()
    if not (ROOT / "upscale/realesrgan/realesrgan-ncnn-vulkan.exe").exists():
        sys.exit("falta upscale/realesrgan/realesrgan-ncnn-vulkan.exe (publicaciones de xinntao/Real-ESRGAN)")
    fallos = []
    if "caras" in a.solo:
        paso("Retratos", [TOOLS / "hd_caras.py", a.rom, "--datos", *a.datos]) or fallos.append("retratos")
    if "pokemon" in a.solo:
        paso("Modelos de los Pokemon", [TOOLS / "hd_pokemon.py", a.rom, "--datos", *a.datos]) or fallos.append("pokemon")
    if "escenarios" in a.solo:
        for archivo in a.archivos:
            hecho = paso("Escenarios y objetos: " + archivo,
                         [TOOLS / "hd_pokemon.py", a.rom, "--datos", *a.datos, "--archivo", archivo, "--modelo", "realesrgan-x4plus"])
            hecho or fallos.append(archivo)
    if "suelos" in a.solo:
        carpetas = [ROOT / "upscale" / Path(archivo).stem for archivo in a.archivos]
        carpetas = [c for c in carpetas if c.is_dir()]
        if carpetas:
            paso("Suelos y paredes de las mazmorras", [TOOLS / "hd_suelo.py", "--volcado", *carpetas, "--datos", *a.datos]) or fallos.append("suelos")
    if fallos:
        print("\nHan fallado: " + ", ".join(fallos) + ". Se puede volver a lanzar: lo ya hecho no se repite.")
        return 1
    print("\nPaquete en alta definicion listo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
