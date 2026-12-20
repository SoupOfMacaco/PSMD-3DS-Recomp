@echo off
rem Pokemon Mundo Megamisterioso - port nativo. Uso: jugar.cmd [ruta\al\volcado.3ds]
rem Pantalla completa a la resolucion del monitor, 3D dibujado a 5x (2000x1200),
rem textos en espanol. F9 cambia la disposicion de pantallas, F11 pantalla completa,
rem Esc abre el menu. Manten Tab para ir a velocidad x2. Teclas: X=A, Z=B, S=X, A=Y, Q=L, W=R, Intro=START, flechas.
setlocal
set "AQUI=%~dp0"
set "ROM=%~1"
if "%ROM%"=="" set "ROM=%PSMD_ROM%"
if "%ROM%"=="" set "ROM=%USERPROFILE%\Downloads\PkmnMundoMegaMisterioso\PkmnMundoMegaMisterioso-Citra.3ds"
rem los ajustes viven en esta carpeta, no en la del usuario
if not exist "%AQUI%config\zakuro\settings.toml" (
  mkdir "%AQUI%config\zakuro" 2>nul
  copy /y "%AQUI%tools\settings.ejemplo.toml" "%AQUI%config\zakuro\settings.toml" >nul
)
set "APPDATA=%AQUI%config"
rem si esta Real-ESRGAN, el juego guarda las imagenes 2D que va usando y al cerrar se reescalan
rem con IA las nuevas (tools\hd_pack.py); se ven en alta definicion desde la siguiente partida
if exist "%AQUI%upscale\realesrgan\realesrgan-ncnn-vulkan.exe" set "ZAKURO_DUMP_TEXTURES=%AQUI%texdump"
start "" /wait "%AQUI%port\target\release\MundoMegamisterioso.exe" "%ROM%" --fullscreen --fast-forward 2 --data "%AQUI%partida"
if defined ZAKURO_DUMP_TEXTURES python "%AQUI%tools\hd_pack.py" --volcado "%AQUI%texdump" --datos "%AQUI%partida"
rem suelos, escenarios y objetos: con el modelo general, que no les alisa el dibujo
if defined ZAKURO_DUMP_TEXTURES python "%AQUI%tools\hd_pack.py" --volcado "%AQUI%texdump" --datos "%AQUI%partida" --modelos --modelo realesrgan-x4plus
rem atlas de suelo y paredes de las mazmorras: por trozos, para que no salga cuadricula entre baldosas
if defined ZAKURO_DUMP_TEXTURES python "%AQUI%tools\hd_suelo.py" --volcado "%AQUI%texdump" --datos "%AQUI%partida"
if defined ZAKURO_DUMP_TEXTURES python "%AQUI%tools\hd_fuente.py" --volcado "%AQUI%texdump" --datos "%AQUI%partida"
