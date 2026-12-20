"""Une varias capturas en una sola imagen: python tools/sheet.py salida.png a.png b.png ..."""
import sys
from PIL import Image
imgs = [Image.open(p) for p in sys.argv[2:]]
w = sum(i.width for i in imgs) + 4 * (len(imgs) - 1)
out = Image.new("RGB", (w, max(i.height for i in imgs)), (60, 0, 60))
x = 0
for i in imgs:
    out.paste(i, (x, 0)); x += i.width + 4
out.save(sys.argv[1])
