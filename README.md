# Pokémon Mundo Megamisterioso (3DS) — port nativo a PC

Port a PC por **recompilación estática** de *Pokémon Super Mystery Dungeon*
(Nintendo 3DS, versión europea `CTR-P-BPXP`, región libre / *region free*), a
partir de un volcado propio.

Este repositorio no contiene ni contendrá nada del juego: ni el volcado, ni el
ejecutable, ni el código C que se genera a partir de él. Necesitas tu propia
copia, volcada y descifrada en tu consola.

## Estado (23-dic-2026)

| Etapa | Estado |
|---|---|
| 0. Identificar y extraer el volcado | Hecho. `tools/ctr_extract.py` probado con el volcado real. |
| 1. Recompilar el ejecutable y arrancar registrando llamadas al sistema y servicios | Hecho. 53 237 funciones, 93,8 % del código cubierto; al ejecutar, solo el 0,02–0,06 % de las instrucciones pasa por el intérprete. |
| 2. Imagen correcta | Hecho hasta donde se ha probado: intro, cuestionario, elección de Pokémon, cinemática inicial y primera mazmorra se ven bien y en español. |
| 3. Jugable de principio a fin, guardar y cargar | **Muy jugable.** Jugado en pantalla por una persona desde el principio hasta el capítulo 6 (mazmorras, pueblo, cinemáticas, guardar y cargar partida, sonido) sin bloqueos ni cuelgues, a 60 fps con el cargador puesto, y con fallos visuales leves ya corregidos por el camino. Hasta donde se ha llegado no hay nada que impida seguir; del capítulo 6 al final está sin probar. Estados de guardado comprobados en ventana dentro de una mazmorra (guardar, cargar, cambiar de ranura y deshacer la carga). |
| 4. Pantalla completa y más resolución | `jugar.cmd` abre en pantalla completa. La pantalla superior se muestra a un múltiplo exacto de la consola (4× = 1600×960 en un monitor 1080p) y el 3D se dibuja a esa misma resolución, píxel a píxel; la inferior ocupa el ancho restante a su lado. Texto ampliado con bordes afilados; marcos, retratos y HUD con xBRZ. Las imágenes del juego (logo, interfaz, retratos y texturas de los modelos de los Pokémon) se sustituyen por versiones reescaladas 4× con IA, generadas en tu equipo (ver «Alta definición»). Escenarios, objetos y trampas van con otro modelo (realesrgan-x4plus), que no les alisa el dibujo, y con un margen envolvente para que las texturas que se repiten sigan casando. Los atlas de suelo y pared de las mazmorras se reescalan aparte (`tools/hd_suelo.py`): el juego guarda pegados en ellos trozos que no son vecinos y, ampliados enteros, la IA remarca el borde entre trozos y deja una cuadrícula de líneas; por eso se amplían bloque a bloque, viendo alrededor solo lo que es continuación de cada bloque. |
| 5. 60 fps, nombre e icono propios, tecla de velocidad ×2 | Hecho. 60 fps por interpolación (el juego dibuja a 30 y el runtime genera el fotograma intermedio; medido en ventana: 60 mostrados por segundo). El programa se llama `MundoMegamisterioso.exe`, con título de ventana e icono propios. Mantener Tab acelera a ×2. En portátiles con dos gráficas el programa desactiva la capa «switchable graphics» de AMD para que Vulkan le deje usar la dedicada (sin eso acababa en la integrada, a la mitad de fotogramas); `PSMD_GPU_CAPA=1` la deja puesta. Medido en el banco de pruebas con una RTX 3050 a 4×: unos 3,8 ms de gráfica por fotograma. El volcado de texturas para el paquete HD ya no guarda las que el juego redibuja sin parar (el minimapa). Limitación conocida: al correr (una casilla por fotograma) puede faltar una baldosa en el borde de salida de la pantalla en el fotograma intermedio, porque el juego ya no la dibuja. |

Arreglado: el Pokémon quedaba tapado por las escaleras al pisarlas (la 3DS aplica los factores de mezcla también en las ecuaciones mínimo/máximo; el runtime no).

Problemas conocidos:

- **Tarjetas de 4 GB:** el paquete de texturas en alta definición usa como mucho
  unos 1,2 GB de la memoria de vídeo (antes 2 GB) y suelta las imágenes que ya
  no están en pantalla. Con 2 GB, a 4× de resolución, una sesión larga llenaba
  los 4 GB y el juego caía a unos 38 fotogramas por segundo en mazmorras
  cargadas (visto en Monte Revelación, 31-dic-2026). La imagen no cambia.
  `ZAKURO_PACK_MB` fija el tope a mano.

- **Con batería rinde algo menos.** En un portátil sin enchufar, el controlador
  de NVIDIA limita los juegos a 30 imágenes por segundo (ahorro de batería). El
  programa lo detecta al arrancar y entonces dibuja con la gráfica dedicada pero
  muestra las imágenes a través de la integrada, que no tiene ese límite.
  Medido el 28-dic-2026 en una mazmorra a 4×: de 30 imágenes mostradas a entre
  45 y 60 (la mayoría del tiempo 55–60), con el juego a su velocidad y los
  fotogramas intermedios activos; la pantalla inferior se refresca 15 veces por
  segundo en ese modo. Enchufado no cambia nada y da los 60 completos. El modo
  se decide al abrir el juego: si lo abres enchufado y luego quitas el
  cargador, se queda en 30 mostradas hasta que lo reabras. `PSMD_BATERIA=0` lo
  desactiva; `ZAKURO_GPU` y `ZAKURO_SHOW_GPU` eligen a mano la gráfica que
  dibuja y la que muestra.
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

## Instalar (lo fácil)

Solo hacen falta dos cosas: el instalador y **tu propia copia del juego**
(volcado descifrado de tu cartucho o de tu descarga, versión europea
`CTR-P-BPXP`, en `.3ds`, `.cci`, `.cxi` o `.cia`).

1. Descarga [`instalar.cmd`](https://github.com/SoupOfMacaco/PSMD-3DS-Recomp/releases/latest/download/instalar.cmd)
   y ábrelo con doble clic (Windows 10/11 de 64 bits).
2. En la ventana, elige tu volcado y la carpeta donde instalar, y pulsa
   **Instalar**.
3. Espera: una barra muestra por dónde va. Al terminar, el botón **Jugar** y
   un acceso directo «Mundo Megamisterioso» en el escritorio.

Qué hace, por orden:

- Instala lo que falte para compilar: [MSYS2](https://www.msys2.org) (con
  `winget`) y, dentro, gcc, Rust y, si tu sistema no tiene uno con Pillow y
  numpy, Python.
- Descarga este repositorio, 3dsrecomp y la bifurcación de Zakuro.
- Comprueba que el volcado es el juego correcto y que está descifrado.
- Recompila el código del juego a C (unos 480 MB) y lo compila. **Es el paso
  largo**: depende de la memoria libre, porque de ella sale cuántos archivos
  se compilan a la vez. Con 5 a la vez fueron unos 30 minutos; con 2 GB libres
  y el equipo ocupado, varias horas. Conviene cerrar otros programas.
- Opcional (lo pregunta): descarga Real-ESRGAN y genera el paquete de texturas
  en alta definición a partir de tu volcado (unos 2,5 GB, más de una hora con
  una gráfica dedicada). Sin él el juego funciona igual, con las imágenes
  originales ampliadas por el runtime.

No descarga ni contiene nada del juego: el ejecutable y las imágenes se
generan en tu equipo a partir de tu copia, y por eso no se pueden ofrecer ya
hechos. Hacen falta unos 12 GB libres y conexión a internet. Si algo falla, se
puede volver a lanzar: lo ya hecho no se repite.

Sin ventana (para automatizar): variables `PSMD_SI=1`, `PSMD_DESTINO`,
`PSMD_HD=0/1`, `PSMD_ACCESO=0` y la ruta del volcado como argumento.

Probado entero el 22-dic-2026 en un Windows 11 que ya tenía MSYS2, git y Python,
en una carpeta nueva y con el instalador descargado de aquí: 37 minutos sin el
paquete HD, y el juego instalado arranca. Sin probar: la instalación de MSYS2
con `winget` desde cero, un volcado `.cia` y la generación completa del paquete
HD desde el instalador (sus pasos sí se han usado uno a uno).

## Compilar a mano (Windows, MSYS2 UCRT64)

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

El acceso directo del escritorio, o:

```
jugar.cmd [ruta\al\volcado.3ds]
```

Sin ruta usa el volcado que eligió el instalador (`config/volcado.txt`).

| Tecla | Hace |
|---|---|
| X, Z, S, A | A, B, X, Y |
| Q, W | L, R |
| Intro, Retroceso | START, SELECT |
| Flechas | Cruceta |
| Tab (mantenido) | Velocidad ×2 |
| F1 | Pausa |
| F5 | Guardar estado en la ranura elegida |
| F8 | Cargar el estado de la ranura elegida |
| F6, F7 | Ranura anterior, ranura siguiente (1 a 9) |
| F4 | Deshacer la última carga de estado |
| F9, F10 | Cambiar la disposición de las pantallas |
| F11 | Pantalla completa |
| Esc | Menú (ajustes, teclas, mando, ranuras, trucos) |

Los estados de guardado son instantáneas del juego entero, como en un
emulador: sirven en cualquier momento, también en mitad de una mazmorra.
Antes de cargar uno se guarda aparte cómo estaba el juego, así que una carga
por error se deshace con F4. Están en `partida/states/`. Son aparte de la
partida normal del juego, que sigue funcionando como en la consola y está en
`partida/user/`. Un estado guardado con una versión del programa puede no
cargar en otra: la partida normal sí se conserva siempre.

Los ajustes están en `config/zakuro/settings.toml`.

## Pantalla de carga

Al arrancar, en lugar de los iconos de carga del juego sobre negro, el programa
muestra a Charmander, Squirtle, Bulbasaur y Eevee caminando en cuadrado y un
texto corto sobre el port. Las imágenes están en `partida/carga/` y salen
siempre de tu copia, nunca del repositorio:

- El instalador deja ahí cuatro **medallones** con sus retratos
  (`tools/carga.py`, `1.png`…`4.png`), que caminan dando saltitos. Son los
  mismos que avanzan sobre la barra del instalador.
- Si además hay fotogramas de caminata (`1_r_0.png`, `1_r_1.png`… para derecha,
  `d` abajo, `l` izquierda y `u` arriba), cada uno muestra la caminata del lado
  del cuadrado por el que va. Así se ven los **modelos 3D** del juego andando.
  De momento esos fotogramas solo se han generado en el equipo donde se hace el
  port, grabando los modelos en el banco de pruebas desde un estado guardado;
  no hay todavía una herramienta que los saque de un volcado sin más.

Sin imágenes solo sale el texto. Para cambiarlas, pon ahí las tuyas.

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
- `tools/carga.py`: retratos de la pantalla de carga y del instalador, de tu volcado.
- `tools/hd_todo.py`: genera de una vez todo el paquete en alta definición (lo usa el instalador).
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
