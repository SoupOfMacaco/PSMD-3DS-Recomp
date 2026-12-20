"""Redibuja los atlas de la fuente del juego a 4x, en alta definicion.

Los atlas son texturas LA4 de 512x512: letras de ~10 px de alto, 16 niveles de
transparencia, ordenadas como la tabla Windows-1252 (0x20..0xFF, 16 por fila),
volteadas en vertical. Dos pasos:

 1. Trazado: se interpola cada letra original y se endurece el borde. Vale para
    todo el atlas (simbolos propios del juego incluidos).
 2. Si hay una fuente vectorial parecida (--ttf, por defecto Gill Sans MT de
    Windows/Office, que es casi la del juego), cada letra que la fuente tenga y
    que se parezca a la original se redibuja con ella, con la altura, la linea
    base y el centro de la original. Las que no se parecen se quedan trazadas.

El resultado va al paquete de texturas con el nombre del volcado. La fuente
vectorial no se copia ni se distribuye: solo se usa para dibujar.

    python tools/hd_fuente.py --volcado texdump --datos partida
"""
import argparse, glob, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

TITULO = "0004000000174400"
ESCALA, SOBRE = 4, 2          # salida 4x; el trazado se calcula a 8x
FINO = 4                      # la letra vectorial se dibuja a 16x y se reduce
TTF = r"C:\Windows\Fonts\GIL_____.TTF"


def nitida(alfa):
    w, h = alfa.size
    k = ESCALA * SOBRE
    grande = alfa.resize((w * k, h * k), Image.BICUBIC).filter(ImageFilter.GaussianBlur(k * 0.34))
    a = np.asarray(grande, dtype=np.float32) / 255.0
    # maximo local: los trazos finos no llegan a opaco y sin esto se perderian
    tope = alfa.filter(ImageFilter.MaxFilter(3)).resize((w * k, h * k), Image.BILINEAR)
    tope = np.clip(np.asarray(tope.filter(ImageFilter.GaussianBlur(k * 0.5)), dtype=np.float32) / 255.0, 0.35, 1.0)
    d = (a - 0.5 * tope) / tope
    s = 1.0 / (1.0 + np.exp(-d * k * 1.6))
    s[a < 0.02] = 0.0
    return s.reshape(h * ESCALA, SOBRE, w * ESCALA, SOBRE).mean(axis=(1, 3))


def bordes(v):
    """limites de la tinta en un perfil (maximo por fila o columna), con decimales"""
    idx = np.nonzero(v > 0.08)[0]
    if len(idx) == 0:
        return None
    i0, i1 = idx[0], idx[-1]
    return i0 + (1 - min(1.0, v[i0])), i1 + min(1.0, v[i1])


def rejilla(a):
    """ancho de la zona de letras, paso de columna y de fila"""
    cols = np.nonzero(a.max(axis=0) > 0.3)[0]
    ancho = int(np.ceil((cols[-1] + 1) / 16.0)) * 16
    # el bloque sin usar del atlas es opaco: se descarta antes de llamar
    perfil = a[:, :ancho].sum(axis=1)
    mejor = None
    for paso in range(16, 33):
        filas = len(perfil) // paso
        tinta = sum(perfil[f * paso] + perfil[f * paso - 1] for f in range(1, min(filas, 15)))
        if mejor is None or tinta < mejor[0]:
            mejor = (tinta, paso)
    return ancho, ancho // 16, mejor[1]


def vectorial(a, salida, ttf):
    """a: alfa original (0..1) derecha; salida: trazado 4x; cambia en salida las letras que la fuente tenga"""
    ancho, pc, pf = rejilla(a)

    def celda(c):
        f, col = divmod(c - 0x20, 16)
        return a[f * pf:(f + 1) * pf, col * pc:(col + 1) * pc]

    alto_h = bordes(celda(ord("H")).max(axis=1))
    if alto_h is None:
        return 0, ancho, pc, pf
    base = alto_h[1]                                # linea base dentro de la celda
    mayus = alto_h[1] - alto_h[0]                   # altura de mayuscula en texels
    k = ESCALA * FINO
    prueba = ImageFont.truetype(ttf, 400)
    bb = prueba.getbbox("H", anchor="ls")
    fuente = ImageFont.truetype(ttf, max(8, round(400 * mayus * k / (bb[3] - bb[1]))))
    cambiadas = 0
    for c in range(0x21, 0x100):
        try:
            ch = bytes([c]).decode("cp1252")
        except UnicodeDecodeError:
            continue
        o = celda(c)
        if o.shape != (pf, pc) or o.max() < 0.3:
            continue
        bx, by = bordes(o.max(axis=0)), bordes(o.max(axis=1))
        g = fuente.getbbox(ch, anchor="ls")
        if g is None or g[2] <= g[0]:
            continue
        lienzo = Image.new("L", (pc * k, pf * k), 0)
        cx = (bx[0] + bx[1]) / 2 * k
        x = cx - (g[0] + g[2]) / 2
        ImageDraw.Draw(lienzo).text((x, base * k), ch, font=fuente, fill=255, anchor="ls")
        n = np.asarray(lienzo.resize((pc * ESCALA, pf * ESCALA), Image.LANCZOS), dtype=np.float32) / 255.0
        # parecido con la original, a su tamano
        chico = n.reshape(pf, ESCALA, pc, ESCALA).mean(axis=(1, 3))
        den = np.sqrt((chico ** 2).sum() * (o ** 2).sum())
        parecido = (chico * o).sum() / den if den > 0 else 0
        if parecido < 0.62:
            continue
        f, col = divmod(c - 0x20, 16)
        salida[f * pf * ESCALA:(f + 1) * pf * ESCALA, col * pc * ESCALA:(col + 1) * pc * ESCALA] = n
        cambiadas += 1
    return cambiadas, ancho, pc, pf


def es_fuente(im):
    h = im.getchannel("A").histogram()
    return im.width == 512 and sum(h[1:255]) > 1000


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--volcado", default="texdump")
    p.add_argument("--datos", default="partida")
    p.add_argument("--ttf", default=TTF, help="fuente vectorial; '' para solo trazar")
    p.add_argument("--forzar", action="store_true")
    o = p.parse_args()
    dest = os.path.join(o.datos, "mods", TITULO, "textures")
    os.makedirs(dest, exist_ok=True)
    hechos = 0
    for f in sorted(glob.glob(os.path.join(o.volcado, "tex1_*_9_mip0.png"))):
        sal = os.path.join(dest, os.path.basename(f))
        if os.path.exists(sal) and not o.forzar:
            continue
        im = Image.open(f).convert("RGBA")
        if not es_fuente(im):
            continue
        px = np.asarray(im)
        negro = (px[..., 0] == 0) & (px[..., 3] == 255)        # bloque sin usar del atlas
        s = nitida(im.getchannel("A"))
        nota = "trazada"
        # solo los dos atlas de 512x512 son la letra fina; el de 512x1024 es otra, gruesa, y se queda trazado
        if o.ttf and os.path.exists(o.ttf) and im.size == (512, 512):
            a = np.where(negro, 0, px[..., 3]).astype(np.float32)[::-1] / 255.0
            arriba = s[::-1].copy()
            n, ancho, pc, pf = vectorial(a, arriba, o.ttf)
            s = arriba[::-1]
            nota = f"{n} letras vectoriales, celda {pc}x{pf}"
        brillo = np.where(np.kron(negro, np.ones((ESCALA, ESCALA), dtype=bool)), 0, 255).astype(np.uint8)
        b = Image.fromarray(brillo, "L")
        alfa = Image.fromarray((np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8), "L")
        Image.merge("RGBA", (b, b, b, alfa)).save(sal)
        hechos += 1
        print("fuente:", os.path.basename(f), "-", nota)
    print(f"{hechos} atlas de fuente redibujados")


if __name__ == "__main__":
    main()
