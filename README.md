# Pokémon Mundo Megamisterioso (3DS) — port nativo a PC

Port a PC por **recompilación estática** de *Pokémon Super Mystery Dungeon*
(Nintendo 3DS, versión europea `CTR-P-BPXP`), a partir de un volcado propio.

Este repositorio no contiene ni contendrá nada del juego: ni el volcado, ni el
ejecutable, ni el código C que se genera a partir de él. Necesitas tu propia
copia, volcada y descifrada en tu consola.

## Estado (20-dic-2026)

| Etapa | Estado |
|---|---|
| 0. Identificar y extraer el volcado | Hecho. `tools/ctr_extract.py` probado con el volcado real. |
| 1. Recompilar el ejecutable y arrancar registrando llamadas al sistema y servicios | Hecho. 53 237 funciones, 93,8 % del código cubierto; al ejecutar, solo el 0,02–0,06 % de las instrucciones pasa por el intérprete. |
| 2. Imagen correcta | Hecho hasta donde se ha probado: intro, cuestionario, elección de Pokémon, cinemática inicial y primera mazmorra se ven bien y en español. |
| 3. Jugable de principio a fin, guardar y cargar | **En pruebas.** Jugado con entradas guionizadas hasta la planta 2 de la primera mazmorra. Guardar/cargar partida sin probar. Sonido sin escuchar (las pruebas son sin ventana). |
| 4. Pantalla completa y más resolución | `jugar.cmd` abre en pantalla completa. La pantalla superior se muestra a un múltiplo exacto de la consola (4× = 1600×960 en un monitor 1080p) y el 3D se dibuja a esa misma resolución, píxel a píxel; la inferior ocupa el ancho restante a su lado. Texto ampliado con bordes afilados; marcos, retratos y HUD con xBRZ. Las imágenes del juego (logo, interfaz, retratos y texturas de los modelos de los Pokémon) se sustituyen por versiones reescaladas 4× con IA, generadas en tu equipo (ver «Alta definición»). Escenarios, objetos y trampas van con otro modelo (realesrgan-x4plus), que no les alisa el dibujo, y con un margen envolvente para que las texturas que se repiten sigan casando. Los atlas de suelo y pared de las mazmorras se reescalan aparte (`tools/hd_suelo.py`): el juego guarda pegados en ellos trozos que no son vecinos y, ampliados enteros, la IA remarca el borde entre trozos y deja una cuadrícula de líneas; por eso se amplían bloque a bloque, viendo alrededor solo lo que es continuación de cada bloque. |
| 5. 60 fps, nombre e icono propios, tecla de velocidad ×2 | Hecho. 60 fps por interpolación (el juego dibuja a 30 y el runtime genera el fotograma intermedio; medido en ventana: 60 mostrados por segundo). El programa se llama `MundoMegamisterioso.exe`, con título de ventana e icono propios. Mantener Tab acelera a ×2. En portátiles con dos gráficas el programa desactiva la capa «switchable graphics» de AMD para que Vulkan le deje usar la dedicada (sin eso acababa en la integrada, a la mitad de fotogramas); `PSMD_GPU_CAPA=1` la deja puesta. Medido en el banco de pruebas con una RTX 3050 a 4×: unos 3,8 ms de gráfica por fotograma. El volcado de texturas para el paquete HD ya no guarda las que el juego redibuja sin parar (el minimapa). Limitación conocida: al correr (una casilla por fotograma) puede faltar una baldosa en el borde de salida de la pantalla en el fotograma intermedio, porque el juego ya no la dibuja. |

Arreglado: el Pokémon quedaba tapado por las escaleras al pisarlas (la 3DS aplica los factores de mezcla también en las ecuaciones mínimo/máximo; el runtime no).

Problemas conocidos:

- Aviso `fs: unknown archive 0x567890B4` al arrancar (un archivo del sistema que
  el runtime no implementa). Sin efecto visible por ahora.
- Un único fotograma de la cinemática inicial accede a 48 páginas sin mapear
  justo después de la VRAM (`0x1F600000`–`0x1F62F000`). Sin efecto visible.
- El juego enciende la cámara al arrancar; `jugar.cmd` la deja desactivada.

## Cómo está hecho

3DS no se parece a Switch (ARM11 de 32 bits con ARM y Thumb, GPU PICA200,
sistema Horizon/ctr, dos pantallas), así que el port de Switch
(`PMD-RTDX-Recomp`) no se reutiliza. La base son dos proyectos abiertos:

- [3dsrecomp](https://github.com/fearkov/3dsrecomp): recompilador estático de
  3DS (ARM, Thumb y VFP a C).
- [Zakuro](https://github.com/fearkov/zakuro) (MIT): el runtime: núcleo,
  servicios, PICA200 sobre Vulkan y sonido.

Avisos honestos:

- Son proyectos de un solo autor con unos tres meses de vida, y este juego no
  figura en su lista de compatibilidad.
- 3dsrecomp declara MIT en su `Cargo.toml` pero no tiene archivo `LICENSE`.
- La bifurcación [SoupOfMacaco/zakuro](https://github.com/SoupOfMacaco/zakuro) (rama `psmd`) añade al runtime la disposición a pantalla llena, el ampliado de texturas 2D (biblioteca `xbrz-rs`, GPL-3.0-only: el ejecutable resultante queda bajo GPL-3.0) y el arreglo de mezcla.
- El resultado es híbrido: lo que el recompilador no cubre se interpreta, y el
  programa sigue leyendo los datos del juego de tu volcado.

## Compilar (Windows, MSYS2 UCRT64)

Hace falta MSYS2 con `mingw-w64-ucrt-x86_64-gcc` y `mingw-w64-ucrt-x86_64-rust`,
y Python 3 con Pillow. Con `C:\msys64\ucrt64\bin` en el `PATH`:

```
git clone https://github.com/fearkov/3dsrecomp upstream/3dsrecomp
git clone -b psmd https://github.com/SoupOfMacaco/zakuro upstream/zakuro
cargo build --release --manifest-path upstream/3dsrecomp/Cargo.toml
upstream/3dsrecomp/target/release/3dsrecomp port <volcado.3ds> port --name psmd --zakuro upstream/zakuro
cp -r app/* port/        # nombre, icono y título propios (sustituye el proyecto generado)
cargo build --release --manifest-path port/Cargo.toml
```

`3dsrecomp port` genera 479 MB de C y limita los compiladores en paralelo según
la RAM libre; con poca RAM tarda horas. Compilar a mano `port/code/*.c` con
`gcc -O2 -ffp-contract=off -fno-math-errno -w` en paralelo (unos 200 MB por
proceso) y archivar con `ar rcs librecomp.a *.o` lleva unos 30 minutos.

## Jugar

```
jugar.cmd <ruta\al\volcado.3ds>
```

Teclas: X = A, Z = B, S = X, A = Y, Q = L, W = R, Intro = START, flechas =
cruceta. F9 cambia la disposición de pantallas, F11 pantalla completa, Esc el
menú, Tab (mantenido) velocidad ×2, F5/F8 guardar y cargar estado. Los ajustes están en
`config/zakuro/settings.toml` y la partida en `partida/`.

## Alta definición

Las imágenes del juego están hechas para 400×240. Para que se vean bien a 1080p
se reescalan 4× con [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)
(modelo de dibujo) y se cargan como paquete de texturas. Todo se genera en tu
equipo a partir de tu volcado y queda en carpetas que git ignora.

1. Descomprime `realesrgan-ncnn-vulkan` para Windows (publicaciones de
   xinntao/Real-ESRGAN) en `upscale/realesrgan/`.
2. Retratos de todos los Pokémon, de una vez (3910 imágenes, unos 10 minutos con
   una RTX 3050, 300 MB):
   ```
   cargo build --release --manifest-path upstream/zakuro/Cargo.toml -p zakuro-gpu --example dump_raw --target-dir target
   python tools/hd_caras.py <volcado.3ds>
   ```
3. El resto se cubre solo: con Real-ESRGAN presente, `jugar.cmd` hace que el
   juego guarde en `texdump/` cada imagen que usa y, al cerrarlo, reescala las
   nuevas (`tools/hd_pack.py`). Se ven en alta definición desde la siguiente
   partida. Las máscaras no pasan por la IA: las amplía el runtime. Las letras las redibuja
   `tools/hd_fuente.py` a 4× con una fuente vectorial parecida (Gill Sans MT, si está en
   Windows), letra a letra en el sitio de la original; sin ella, traza el contorno original.

Para quitar una imagen que no te guste, borra su PNG de
`partida/mods/0004000000174400/textures/`.

## Herramientas de prueba

- `tools/ctr_extract.py`: ficha del volcado, `exheader.bin` y `code.bin`.
- `tools/step.py`: avanza el juego sin ventana con entradas guionizadas, guarda
  capturas de las dos pantallas y un estado para continuar.
- `tools/explore.py`: recorre una planta de mazmorra automáticamente leyendo la
  pantalla y baja las escaleras.
- `tools/sheet.py`: une capturas en una sola imagen.
- `tools/romfs.py`: lista o extrae archivos del RomFS del volcado.
- `tools/hd_pack.py`, `tools/hd_caras.py`, `tools/hd_pokemon.py`, `tools/hd_suelo.py` y `tools/hd_fuente.py`: paquete de texturas en alta definición (imágenes, retratos, letras y, sacados directamente del volcado con `hd_pokemon.py --archivo <fichero>.bin`, los modelos de todos los Pokémon, escenarios, objetos y trampas; `hd_suelo.py` hace los atlas de suelo y pared de las mazmorras sin cuadrícula).
- `tools/captura.ps1`: lanza el juego en pantalla completa y guarda una captura real.

## Créditos

Este port no existiría sin el trabajo de otros. Las bases son:

- **[3dsrecomp](https://github.com/fearkov/3dsrecomp)**, de fearkov: el recompilador estático de 3DS que traduce el código del juego a C.
- **[Zakuro](https://github.com/fearkov/zakuro)**, de fearkov (licencia MIT): el runtime (núcleo, servicios, GPU PICA200 sobre Vulkan y sonido). Este port usa una bifurcación con cambios propios: [SoupOfMacaco/zakuro](https://github.com/SoupOfMacaco/zakuro), rama `psmd`.
- **[Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)**, de Xintao Wang y colaboradores (BSD-3-Clause): reescalado con IA de las imágenes del juego. No se incluye en el repositorio.
- **[xbrz-rs](https://github.com/bell345/xbrz-rs)**, de bell345 (GPL-3.0-only), port a Rust del algoritmo xBRZ de Zenju: ampliado de texturas 2D.
- La idea y la forma de trabajo vienen de mi port anterior de Switch, [PMD-RTDX-Recomp](https://github.com/SoupOfMacaco/PMD-RTDX-Recomp), basado a su vez en OpenSmash-Ultimate.

Pokémon y Pokémon Mundo Megamisterioso son propiedad de Nintendo, Creatures, GAME FREAK, The Pokémon Company y Spike Chunsoft. Este proyecto no está afiliado a ellos ni distribuye nada del juego.
