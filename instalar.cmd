<# :
@echo off
rem Instalador de Pokemon Mundo Megamisterioso (port nativo a PC).
rem Doble clic, o:  instalar.cmd [ruta\al\volcado.3ds|.cia|.cci|.cxi]
rem Solo hace falta este archivo y tu propia copia del juego, volcada y descifrada en tu consola.
rem Opciones por variables de entorno (para instalar sin preguntas):
rem   PSMD_DESTINO=carpeta   PSMD_SI=1 (acepta todo)   PSMD_HD=0/1 (paquete en alta definicion)
rem   PSMD_ACCESO=0 (sin acceso directo)   PSMD_MSYS=C:\msys64
setlocal
set "PSMD_INSTALADOR=%~f0"
set "PSMD_ARG1=%~1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "iex (Get-Content -Raw -Encoding UTF8 -LiteralPath $env:PSMD_INSTALADOR)"
set "CODIGO=%errorlevel%"
if not defined PSMD_SI pause
exit /b %CODIGO%
#>

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$TITULO = '0004000000174400'
$REPO = 'https://github.com/SoupOfMacaco/PSMD-3DS-Recomp'
$ZAKURO = 'https://github.com/SoupOfMacaco/zakuro'
$RECOMP = 'https://github.com/fearkov/3dsrecomp'
$RECOMP_COMMIT = 'd143f2c'
$ESRGAN = 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip'
$PATH0 = $env:PATH

function Paso($texto) { Write-Host ''; Write-Host "== $texto" -ForegroundColor Cyan }
function Nota($texto) { Write-Host "   $texto" }
function Fin($texto) { Write-Host ''; Write-Host "ERROR: $texto" -ForegroundColor Red; exit 1 }
function Pregunta($texto, $defecto) {
    # $defecto: $true o $false; con PSMD_SI=1 no se pregunta
    if ($env:PSMD_SI) { return $defecto }
    $marca = '[s/N]'; if ($defecto) { $marca = '[S/n]' }
    $r = Read-Host "$texto $marca"
    if ([string]::IsNullOrWhiteSpace($r)) { return $defecto }
    return $r.Trim().ToLower().StartsWith('s')
}
function Ejecuta($programa, $argumentos, $que) {
    & $programa @argumentos
    if ($LASTEXITCODE -ne 0) { Fin "$que ha fallado (codigo $LASTEXITCODE)." }
}

Write-Host 'Pokemon Mundo Megamisterioso - port nativo a PC' -ForegroundColor Yellow
Write-Host 'Este instalador no trae nada del juego: recompila en tu equipo tu propia copia.'
Write-Host 'Necesitas el volcado de tu cartucho o de tu descarga, descifrado (GodMode9), version europea CTR-P-BPXP.'
Write-Host 'Hace falta conexion a internet, unos 12 GB libres y paciencia: compilar tarda de media hora a varias horas.'

# ---------------------------------------------------------------- carpeta
$aqui = Split-Path -Parent $env:PSMD_INSTALADOR
if (Test-Path (Join-Path $aqui 'tools\ctr_extract.py')) {
    $raiz = $aqui
} else {
    $raiz = $env:PSMD_DESTINO
    if (-not $raiz) {
        $defecto = Join-Path $env:SystemDrive 'MundoMegamisterioso'
        if ($env:PSMD_SI) { $raiz = $defecto } else {
            $raiz = Read-Host "Carpeta donde instalar (sin espacios ni acentos) [$defecto]"
            if ([string]::IsNullOrWhiteSpace($raiz)) { $raiz = $defecto }
        }
    }
}
if ($raiz -match '[^\x21-\x7E]') { Fin "La carpeta '$raiz' tiene espacios o acentos; elige otra, por ejemplo C:\MundoMegamisterioso." }
New-Item -ItemType Directory -Force -Path $raiz | Out-Null
Nota "Carpeta: $raiz"

# ---------------------------------------------------------------- volcado
Paso 'Tu copia del juego'
$rom = $env:PSMD_ARG1
if (-not $rom) { $rom = $env:PSMD_ROM }
if (-not $rom) {
    Add-Type -AssemblyName System.Windows.Forms
    $dialogo = New-Object System.Windows.Forms.OpenFileDialog
    $dialogo.Title = 'Elige tu volcado de Pokemon Mundo Megamisterioso'
    $dialogo.Filter = 'Volcados de 3DS (*.3ds;*.cci;*.cxi;*.cia)|*.3ds;*.cci;*.cxi;*.cia|Todos los archivos|*.*'
    if ($dialogo.ShowDialog() -ne 'OK') { Fin 'No se ha elegido ningun archivo.' }
    $rom = $dialogo.FileName
}
if (-not (Test-Path -LiteralPath $rom)) { Fin "No existe el archivo $rom" }
$rom = (Resolve-Path -LiteralPath $rom).Path
Nota "Volcado: $rom"

# ---------------------------------------------------------------- herramientas
Paso 'Herramientas (MSYS2 con gcc y Rust, Python, git)'
$msys = $env:PSMD_MSYS
if (-not $msys) { $msys = Join-Path $env:SystemDrive 'msys64' }
if (-not (Test-Path "$msys\usr\bin\bash.exe")) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Fin "Falta MSYS2 y no hay winget para instalarlo. Instala MSYS2 desde https://www.msys2.org en $msys y vuelve a lanzar el instalador."
    }
    if (-not (Pregunta "Falta MSYS2 (compilador). Se instala ahora con winget en $msys?" $true)) { Fin 'Sin MSYS2 no se puede compilar.' }
    Ejecuta 'winget' @('install', '--id', 'MSYS2.MSYS2', '-e', '--accept-package-agreements', '--accept-source-agreements') 'La instalacion de MSYS2'
    if (-not (Test-Path "$msys\usr\bin\bash.exe")) { Fin "MSYS2 no ha quedado en $msys. Si lo instalaste en otra carpeta, define PSMD_MSYS con ella." }
}
$bash = "$msys\usr\bin\bash.exe"
function Pacman($paquetes) {
    $env:MSYSTEM = 'UCRT64'; $env:CHERE_INVOKING = '1'
    Ejecuta $bash @('-lc', "pacman -S --needed --noconfirm $paquetes") "La instalacion de paquetes de MSYS2 ($paquetes)"
}
$faltan = @()
if (-not (Test-Path "$msys\ucrt64\bin\gcc.exe")) { $faltan += 'mingw-w64-ucrt-x86_64-gcc' }
if (-not (Test-Path "$msys\ucrt64\bin\cargo.exe")) { $faltan += 'mingw-w64-ucrt-x86_64-rust' }
if (-not (Test-Path "$msys\ucrt64\bin\windres.exe")) { $faltan += 'mingw-w64-ucrt-x86_64-binutils' }
if ($faltan.Count) { Nota "Instalando: $($faltan -join ' ')"; Pacman ($faltan -join ' ') }

# Python con Pillow y numpy: el del sistema si los tiene, y si no el de MSYS2
function Sirve-Python($exe) {
    if (-not $exe -or -not (Test-Path $exe) -or $exe -like '*WindowsApps*') { return $false }
    try { & $exe -c 'import PIL, numpy' 2>$null; return ($LASTEXITCODE -eq 0) } catch { return $false }
}
$python = $null
$del_sistema = Get-Command python -ErrorAction SilentlyContinue
if ($del_sistema -and (Sirve-Python $del_sistema.Source)) { $python = $del_sistema.Source }
if (-not $python) {
    $propio = "$msys\ucrt64\bin\python.exe"
    if (-not (Sirve-Python $propio)) {
        Nota 'Instalando Python con Pillow y numpy en MSYS2'
        Pacman 'mingw-w64-ucrt-x86_64-python mingw-w64-ucrt-x86_64-python-pillow mingw-w64-ucrt-x86_64-python-numpy'
    }
    if (-not (Sirve-Python $propio)) { Fin 'No hay un Python con Pillow y numpy.' }
    $python = $propio
}
Nota "Python: $python"

$git = $null
$del_sistema = Get-Command git -ErrorAction SilentlyContinue
if ($del_sistema) { $git = $del_sistema.Source } else {
    if (-not (Test-Path "$msys\usr\bin\git.exe")) { Pacman 'git' }
    $git = "$msys\usr\bin\git.exe"
}
Nota "git: $git"
$PATH_MSYS = "$msys\ucrt64\bin;$msys\usr\bin;$PATH0"

# ---------------------------------------------------------------- fuentes
Paso 'Fuentes del port'
if (-not (Test-Path "$raiz\tools\ctr_extract.py")) {
    if (Test-Path "$raiz\.git") { Fin "$raiz tiene un repositorio a medias; borrala o elige otra carpeta." }
    Nota "Descargando $REPO"
    $zip = Join-Path $env:TEMP 'psmd-port-main.zip'
    $tmp = Join-Path $env:TEMP 'psmd-port-main'
    Invoke-WebRequest -UseBasicParsing "$REPO/archive/refs/heads/main.zip" -OutFile $zip
    if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
    Expand-Archive -LiteralPath $zip -DestinationPath $tmp
    $dentro = Get-ChildItem $tmp | Select-Object -First 1
    Copy-Item -Recurse -Force "$($dentro.FullName)\*" $raiz
    Remove-Item -Recurse -Force $tmp, $zip
}
Set-Location $raiz
New-Item -ItemType Directory -Force -Path "$raiz\upstream" | Out-Null
if (-not (Test-Path "$raiz\upstream\3dsrecomp\Cargo.toml")) {
    Ejecuta $git @('clone', $RECOMP, "$raiz\upstream\3dsrecomp") 'La descarga de 3dsrecomp'
    Ejecuta $git @('-C', "$raiz\upstream\3dsrecomp", 'checkout', '-q', $RECOMP_COMMIT) 'La seleccion de la version probada de 3dsrecomp'
}
# 3dsrecomp reserva 600 bytes de memoria por byte de C y, con poca memoria libre, compila los 356 archivos de uno en
# uno (unas 6 horas). Medido con gcc 16: unos 200 MB por archivo de 2 MB. Con 250 compila varios a la vez sin apurar.
$fuente = "$raiz\upstream\3dsrecomp\src\compile.rs"
$texto = [IO.File]::ReadAllText($fuente)
if ($texto.Contains('const MEMORY_PER_BYTE: u64 = 600;')) {
    [IO.File]::WriteAllText($fuente, $texto.Replace('const MEMORY_PER_BYTE: u64 = 600;', 'const MEMORY_PER_BYTE: u64 = 250;'), (New-Object Text.UTF8Encoding $false))
    Nota 'Ajustado el calculo de memoria del recompilador (250 bytes por byte de C)'
}
if (-not (Test-Path "$raiz\upstream\zakuro\Cargo.toml")) {
    Ejecuta $git @('clone', '-b', 'psmd', $ZAKURO, "$raiz\upstream\zakuro") 'La descarga del runtime (Zakuro, rama psmd)'
} else {
    Nota 'Zakuro ya esta descargado (para actualizarlo: git pull en upstream\zakuro)'
}

# ---------------------------------------------------------------- comprobar el volcado
Paso 'Comprobando el volcado'
$es_cia = [IO.Path]::GetExtension($rom).ToLower() -eq '.cia'
$argumentos = @("$raiz\tools\ctr_extract.py", $rom, '--out', "$raiz\dump")
if ($es_cia) { $argumentos += '--cxi' }
& $python @argumentos | Out-Null
if ($LASTEXITCODE -ne 0) { Fin 'No se ha podido leer el volcado. Tiene que ser una copia descifrada (.3ds, .cci, .cxi o .cia).' }
$info = Get-Content "$raiz\dump\info.txt"
$ficha = @{}
foreach ($linea in $info) { if ($linea -match '^(\S+)\s+(.*)$') { $ficha[$Matches[1]] = $Matches[2] } }
Nota "Titulo $($ficha['title_id']) ($($ficha['codigo_producto'])), $($ficha['region'])"
if ($ficha['title_id'] -ne $TITULO) {
    Fin "Este volcado no es Pokemon Mundo Megamisterioso europeo (se esperaba el titulo $TITULO). Otras regiones no estan probadas."
}
if ($ficha['cifrado'] -ne 'no') { Fin 'El volcado esta cifrado. Descifralo en tu consola con GodMode9 y vuelve a intentarlo.' }
if ($es_cia) {
    # el recompilador y el runtime leen la particion del juego, no el .cia
    $rom = "$raiz\dump\game.cxi"
    Nota "Del .cia se usa la particion extraida: $rom"
}
New-Item -ItemType Directory -Force -Path "$raiz\config" | Out-Null
[IO.File]::WriteAllText("$raiz\config\volcado.txt", $rom, (New-Object Text.UTF8Encoding $false))

# ---------------------------------------------------------------- recompilar
$exe = "$raiz\port\target\release\MundoMegamisterioso.exe"
$env:PATH = $PATH_MSYS
Paso 'Compilando el recompilador (3dsrecomp)'
Ejecuta 'cargo' @('build', '--release', '--manifest-path', "$raiz\upstream\3dsrecomp\Cargo.toml") 'La compilacion de 3dsrecomp'

if (-not (Test-Path "$raiz\port\code\librecomp.a")) {
    Paso 'Recompilando el codigo del juego a C y compilandolo (lo mas largo: de media hora a varias horas)'
    Nota 'Genera unos 480 MB de C. Cuanta mas memoria libre haya, mas archivos compila a la vez: cierra otros programas.'
    Ejecuta "$raiz\upstream\3dsrecomp\target\release\3dsrecomp.exe" @('port', $rom, "$raiz\port", '--name', 'psmd', '--zakuro', "$raiz\upstream\zakuro") 'La recompilacion del juego'
    if (-not (Test-Path "$raiz\port\code\librecomp.a")) { Fin 'La recompilacion no ha dejado port\code\librecomp.a.' }
} else {
    Nota 'El codigo del juego ya esta recompilado (port\code\librecomp.a); para rehacerlo, borra la carpeta port.'
}

Paso 'Compilando el programa (MundoMegamisterioso.exe)'
# nombre, icono y titulo propios: sustituye el proyecto que genera 3dsrecomp
Copy-Item -Recurse -Force "$raiz\app\*" "$raiz\port\"
Ejecuta 'cargo' @('build', '--release', '--manifest-path', "$raiz\port\Cargo.toml") 'La compilacion del programa'
if (-not (Test-Path $exe)) { Fin "No ha salido $exe" }
$env:PATH = $PATH0

if (-not (Test-Path "$raiz\config\zakuro\settings.toml")) {
    New-Item -ItemType Directory -Force -Path "$raiz\config\zakuro" | Out-Null
    Copy-Item "$raiz\tools\settings.ejemplo.toml" "$raiz\config\zakuro\settings.toml"
}

# ---------------------------------------------------------------- alta definicion
Paso 'Paquete de texturas en alta definicion (opcional)'
$hd = $true
if ($env:PSMD_HD -eq '0') { $hd = $false } elseif ($env:PSMD_HD -ne '1') {
    $hd = Pregunta 'Generar ahora las imagenes reescaladas con IA? Ocupa unos 2,5 GB y puede tardar mas de una hora (necesita una grafica con Vulkan).' $true
}
if ($hd) {
    $esrgan = "$raiz\upscale\realesrgan"
    if (-not (Test-Path "$esrgan\realesrgan-ncnn-vulkan.exe")) {
        Nota 'Descargando Real-ESRGAN (xinntao, BSD-3-Clause)'
        $zip = Join-Path $env:TEMP 'realesrgan.zip'
        Invoke-WebRequest -UseBasicParsing $ESRGAN -OutFile $zip
        New-Item -ItemType Directory -Force -Path $esrgan | Out-Null
        Expand-Archive -LiteralPath $zip -DestinationPath $esrgan -Force
        Remove-Item $zip
    }
    $env:PATH = $PATH_MSYS
    Ejecuta 'cargo' @('build', '--release', '--manifest-path', "$raiz\upstream\zakuro\Cargo.toml", '-p', 'zakuro-gpu', '--example', 'dump_raw', '--target-dir', "$raiz\target") 'La compilacion de dump_raw'
    $env:PATH = $PATH0
    & $python "$raiz\tools\hd_todo.py" $rom --datos "$raiz\partida"
    if ($LASTEXITCODE -ne 0) {
        Write-Host '   El paquete ha quedado incompleto. El juego funciona igual; para terminarlo:' -ForegroundColor Yellow
        Write-Host "   `"$python`" tools\hd_todo.py `"$rom`""
    }
} else {
    Nota 'Sin paquete. Para hacerlo mas adelante, vuelve a lanzar instalar.cmd.'
}

# ---------------------------------------------------------------- acceso directo
if ($env:PSMD_ACCESO -ne '0') {
    $escritorio = [Environment]::GetFolderPath('Desktop')
    $acceso = (New-Object -ComObject WScript.Shell).CreateShortcut("$escritorio\Mundo Megamisterioso.lnk")
    $acceso.TargetPath = "$raiz\jugar.cmd"
    $acceso.WorkingDirectory = $raiz
    $acceso.IconLocation = "$exe,0"
    $acceso.WindowStyle = 7
    $acceso.Save()
    Nota 'Acceso directo en el escritorio: Mundo Megamisterioso'
}

Write-Host ''
Write-Host 'Listo.' -ForegroundColor Green
Write-Host "Para jugar: el acceso directo del escritorio, o $raiz\jugar.cmd"
Write-Host 'Teclas: X=A, Z=B, S=X, A=Y, Q=L, W=R, Intro=START, flechas. Tab (mantenido) = velocidad x2, F11 pantalla completa, Esc menu.'
Write-Host "La partida se guarda en $raiz\partida"
exit 0
