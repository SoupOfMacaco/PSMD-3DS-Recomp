<# :
@echo off
rem Instalador de Pokemon Mundo Megamisterioso (port nativo a PC).
rem Doble clic, o:  instalar.cmd [ruta\al\volcado.3ds|.cia|.cci|.cxi]
rem Solo hace falta este archivo y tu propia copia del juego, volcada y descifrada en tu consola.
rem Abre una ventana que pide el volcado y la carpeta. Sin ventana (para automatizar): PSMD_SI=1 y, si se quiere,
rem   PSMD_DESTINO=carpeta   PSMD_HD=0/1 (paquete en alta definicion)   PSMD_ACCESO=0 (sin acceso directo)
rem   PSMD_MSYS=C:\msys64
setlocal
set "PSMD_INSTALADOR=%~f0"
set "PSMD_ARG1=%~1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "iex (Get-Content -Raw -Encoding UTF8 -LiteralPath $env:PSMD_INSTALADOR)"
set "CODIGO=%errorlevel%"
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

# ================================================================ ventana
# Sin PSMD_SI se abre una ventana: pide el volcado y la carpeta, y lanza este mismo archivo sin ventana (PSMD_SI=1)
# leyendo su salida para mover la barra.
if (-not $env:PSMD_SI) {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition 'public class Lienzo : System.Windows.Forms.Panel { public Lienzo() { DoubleBuffered = true; ResizeRedraw = true; } }'
    [System.Windows.Forms.Application]::EnableVisualStyles()
    $aqui = Split-Path -Parent $env:PSMD_INSTALADOR
    $fondo = [Drawing.Color]::FromArgb(24, 26, 38); $claro = [Drawing.Color]::FromArgb(236, 236, 240)
    $tenue = [Drawing.Color]::FromArgb(160, 164, 180); $oro = [Drawing.Color]::FromArgb(255, 214, 64)
    $letra = { param($t, $n) New-Object Drawing.Font('Segoe UI', $t, $n) }

    $v = New-Object Windows.Forms.Form
    $v.Text = 'Mundo Megamisterioso - instalador'; $v.ClientSize = New-Object Drawing.Size(760, 500)
    $v.StartPosition = 'CenterScreen'; $v.FormBorderStyle = 'FixedSingle'; $v.MaximizeBox = $false
    $v.BackColor = $fondo; $v.ForeColor = $claro; $v.Font = & $letra 10 ([Drawing.FontStyle]::Regular)
    function Etiqueta($texto, $x, $y, $w, $h, $t, $negrita, $color) {
        $e = New-Object Windows.Forms.Label
        $estilo = [Drawing.FontStyle]::Regular; if ($negrita) { $estilo = [Drawing.FontStyle]::Bold }
        $e.Text = $texto; $e.SetBounds($x, $y, $w, $h); $e.Font = & $letra $t $estilo; $e.ForeColor = $color; $e.BackColor = [Drawing.Color]::Transparent
        $e
    }
    function Boton($texto, $x, $y, $w, $h) {
        $b = New-Object Windows.Forms.Button
        $b.Text = $texto; $b.SetBounds($x, $y, $w, $h); $b.FlatStyle = 'Flat'; $b.BackColor = [Drawing.Color]::FromArgb(52, 56, 78); $b.ForeColor = $claro
        $b.FlatAppearance.BorderColor = [Drawing.Color]::FromArgb(90, 96, 128)
        $b
    }
    $v.Controls.Add((Etiqueta 'Pokémon Mundo Megamisterioso' 30 22 700 40 20 $true $oro))
    $v.Controls.Add((Etiqueta 'Port no oficial para PC, hecho por fans' 32 62 700 24 10 $false $tenue))

    # ---- pagina 1: lo que hay que elegir
    $p1 = New-Object Windows.Forms.Panel; $p1.SetBounds(0, 96, 760, 404); $p1.BackColor = $fondo
    $p1.Controls.Add((Etiqueta 'El instalador no trae el juego: usa tu propia copia (volcada y descifrada en tu consola, versión europea) y prepara el port en tu equipo. Hace falta internet y unos 12 GB libres.' 32 0 696 46 9.5 $false $claro))
    $p1.Controls.Add((Etiqueta '1. Tu copia del juego (.3ds, .cia, .cci o .cxi)' 32 58 600 22 10 $true $claro))
    $cajaRom = New-Object Windows.Forms.TextBox; $cajaRom.SetBounds(32, 84, 580, 26); $cajaRom.Text = "$env:PSMD_ARG1"
    $elegirRom = Boton 'Elegir...' 622 82 106 28
    $p1.Controls.Add((Etiqueta '2. Carpeta donde instalar (sin espacios ni acentos)' 32 126 600 22 10 $true $claro))
    $cajaDir = New-Object Windows.Forms.TextBox; $cajaDir.SetBounds(32, 152, 580, 26)
    $cajaDir.Text = $env:PSMD_DESTINO
    if (-not $cajaDir.Text) { if (Test-Path (Join-Path $aqui 'tools\ctr_extract.py')) { $cajaDir.Text = $aqui } else { $cajaDir.Text = Join-Path $env:SystemDrive 'MundoMegamisterioso' } }
    $elegirDir = Boton 'Elegir...' 622 150 106 28
    $marcaHD = New-Object Windows.Forms.CheckBox; $marcaHD.SetBounds(32, 198, 700, 24); $marcaHD.Checked = ($env:PSMD_HD -ne '0')
    $marcaHD.Text = 'Imágenes en alta definición (recomendado: añade más de una hora y 2,5 GB)'
    $marcaAcceso = New-Object Windows.Forms.CheckBox; $marcaAcceso.SetBounds(32, 226, 700, 24); $marcaAcceso.Checked = ($env:PSMD_ACCESO -ne '0')
    $marcaAcceso.Text = 'Acceso directo en el escritorio'
    $aviso = Etiqueta 'Preparar el juego tarda de media hora a varias horas, según el equipo. Se puede dejar trabajando.' 32 262 696 22 9 $false $tenue
    $falta = Etiqueta '' 32 290 696 44 9.5 $true ([Drawing.Color]::FromArgb(255, 120, 120))
    $instalar = Boton 'Instalar' 568 344 160 40; $instalar.Font = & $letra 12 ([Drawing.FontStyle]::Bold); $instalar.BackColor = [Drawing.Color]::FromArgb(64, 120, 216)
    $p1.Controls.AddRange(@($cajaRom, $elegirRom, $cajaDir, $elegirDir, $marcaHD, $marcaAcceso, $aviso, $falta, $instalar))

    # ---- pagina 2: la barra
    $p2 = New-Object Windows.Forms.Panel; $p2.SetBounds(0, 96, 760, 404); $p2.BackColor = $fondo; $p2.Visible = $false
    $paso = Etiqueta 'Empezando...' 32 4 696 30 14 $true $claro
    $detalle = Etiqueta '' 32 38 696 22 9 $false $tenue
    $lienzo = New-Object Lienzo; $lienzo.SetBounds(32, 76, 696, 150); $lienzo.BackColor = $fondo
    $tiempo = Etiqueta '' 32 232 696 22 9 $false $tenue
    $consejo = Etiqueta 'Puedes seguir usando el equipo. No cierres esta ventana.' 32 258 696 22 9 $false $tenue
    $jugar = Boton 'Jugar' 392 344 160 40; $jugar.Font = & $letra 12 ([Drawing.FontStyle]::Bold); $jugar.BackColor = [Drawing.Color]::FromArgb(56, 150, 90); $jugar.Visible = $false
    $cerrar = Boton 'Cerrar' 568 344 160 40; $cerrar.Visible = $false
    $verlog = Boton 'Ver el registro' 32 344 160 40; $verlog.Visible = $false
    $p2.Controls.AddRange(@($paso, $detalle, $lienzo, $tiempo, $consejo, $jugar, $cerrar, $verlog))
    $v.Controls.AddRange(@($p1, $p2))

    $estado = @{ pct = 0.0; fase = 0; inicio = $null; proceso = $null; log = ''; leido = 0; raiz = ''; hd = $false; hdpasos = 0; fotos = @(); fin = $false; error = '' }
    $NOMBRES = @{ 1 = 'Preparando las herramientas'; 2 = 'Descargando el port'; 3 = 'Comprobando tu copia del juego'; 4 = 'Preparando el recompilador'
        5 = 'Recompilando el juego (lo más largo)'; 6 = 'Montando el programa'; 7 = 'Imágenes en alta definición'; 8 = 'Listo' }

    $elegirRom.Add_Click({
        $d = New-Object Windows.Forms.OpenFileDialog
        $d.Title = 'Elige tu copia de Pokémon Mundo Megamisterioso'
        $d.Filter = 'Volcados de 3DS (*.3ds;*.cia;*.cci;*.cxi)|*.3ds;*.cia;*.cci;*.cxi|Todos los archivos|*.*'
        if ($d.ShowDialog() -eq 'OK') { $cajaRom.Text = $d.FileName }
    })
    $elegirDir.Add_Click({
        $d = New-Object Windows.Forms.FolderBrowserDialog
        $d.Description = 'Carpeta donde instalar el port'
        if ($d.ShowDialog() -eq 'OK') { $cajaDir.Text = $d.SelectedPath }
    })

    # los cuatro caminan sobre la barra, en fila, hasta donde llega el progreso
    $lienzo.Add_Paint({
        param($origen, $e)
        $g = $e.Graphics; $g.SmoothingMode = 'AntiAlias'; $g.InterpolationMode = 'HighQualityBicubic'
        $ancho = $lienzo.Width; $y = 104; $alto = 22
        $g.FillRectangle((New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(44, 48, 66))), 0, $y, $ancho, $alto)
        $hecho = [int]($ancho * $estado.pct / 100.0)
        if ($hecho -gt 0) {
            $rect = New-Object Drawing.Rectangle(0, $y, $hecho, $alto)
            $pincel = New-Object Drawing.Drawing2D.LinearGradientBrush($rect, [Drawing.Color]::FromArgb(255, 170, 40), $oro, 0.0)
            $g.FillRectangle($pincel, $rect); $pincel.Dispose()
        }
        $texto = ('{0:0} %' -f $estado.pct)
        $g.DrawString($texto, (& $letra 10 ([Drawing.FontStyle]::Bold)), [Drawing.Brushes]::White, ($ancho - 52), ($y + 26))
        $t = [Environment]::TickCount / 1000.0
        $n = $estado.fotos.Count; $lado = 56
        for ($i = 0; $i -lt $n; $i++) {
            # en fila detras de la punta de la barra, cada uno con su saltito
            $x = [Math]::Max(0, $hecho - $lado) - ($n - 1 - $i) * ($lado - 6)
            if ($x -lt 0) { $x = $i * ($lado - 6) }
            $x = [Math]::Min($x, $ancho - $lado)
            $salto = [Math]::Abs([Math]::Sin($t * 6.5 + $i * 1.7)) * 9
            $g.DrawImage($estado.fotos[$i], [int]$x, [int]($y - $lado - 4 - $salto), $lado, $lado)
        }
    })

    $reloj = New-Object Windows.Forms.Timer; $reloj.Interval = 60
    $reloj.Add_Tick({
        # los retratos, en cuanto el instalador los saca de la copia
        if ($estado.fotos.Count -eq 0 -and $estado.raiz) {
            $cargadas = @()
            foreach ($i in 1..4) {
                $f = Join-Path $estado.raiz "partida\carga\$i.png"
                if (Test-Path $f) { try { $bytes = [IO.File]::ReadAllBytes($f); $cargadas += [Drawing.Image]::FromStream((New-Object IO.MemoryStream(, $bytes))) } catch {} }
            }
            if ($cargadas.Count -eq 4) { $estado.fotos = $cargadas }
        }
        if ($estado.proceso -and -not $estado.fin) {
            # lo nuevo del registro
            try {
                $fs = New-Object IO.FileStream($estado.log, 'Open', 'Read', 'ReadWrite')
                if ($fs.Length -gt $estado.leido) {
                    $fs.Position = $estado.leido
                    $lector = New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)
                    $nuevo = $lector.ReadToEnd(); $estado.leido = $fs.Length
                    foreach ($linea in ($nuevo -split "`r?`n")) {
                        $l = $linea.Trim()
                        if ($l -match '^##FASE (\d+)') { $estado.fase = [int]$Matches[1]; $paso.Text = $NOMBRES[$estado.fase] }
                        elseif ($l -match '^ERROR: (.*)') { $estado.error = $Matches[1] }
                        elseif ($l -match '^== (.*)') { if ($estado.fase -eq 7) { $estado.hdpasos++ }; $detalle.Text = $Matches[1] }
                        elseif ($l -and $l.Length -lt 110 -and -not $l.StartsWith('##')) { $detalle.Text = $l }
                    }
                }
                $fs.Dispose()
            } catch {}
            # cuanto va: cada fase tiene su tramo de la barra
            $tramo = @{ 0 = @(0, 1); 1 = @(1, 6); 2 = @(6, 10); 3 = @(10, 12); 4 = @(12, 15); 5 = @(15, 72); 6 = @(72, 86); 7 = @(86, 100); 8 = @(100, 100) }
            if (-not $estado.hd) { $tramo[6] = @(72, 100) }
            $de, $a = $tramo[$estado.fase]
            $dentro = 0.0
            if ($estado.fase -eq 5) {
                $c = @(Get-ChildItem (Join-Path $estado.raiz 'port\code') -Filter 'code*.c' -ErrorAction SilentlyContinue).Count
                $o = @(Get-ChildItem (Join-Path $estado.raiz 'port\code') -Filter 'code*.o' -ErrorAction SilentlyContinue).Count
                if ($c -gt 0) { $dentro = 0.06 + 0.94 * [Math]::Min(1.0, $o / $c); $detalle.Text = "Archivos compilados: $o de $c" } else { $dentro = 0.03 }
            } elseif ($estado.fase -eq 7) { $dentro = [Math]::Min(1.0, $estado.hdpasos / 17.0) }
            $meta = $de + ($a - $de) * $dentro
            if ($meta -gt $estado.pct) { $estado.pct = $meta } elseif ($estado.pct -lt $a - 0.4) { $estado.pct += 0.004 }
            $pasado = (Get-Date) - $estado.inicio
            $tiempo.Text = 'Tiempo: {0:00}:{1:00}:{2:00}' -f [int]$pasado.TotalHours, $pasado.Minutes, $pasado.Seconds
            if ($estado.proceso.HasExited -and -not $estado.fin) {
                $estado.fin = $true
                if ($estado.proceso.ExitCode -eq 0) {
                    $estado.pct = 100; $paso.Text = 'Listo: ya puedes jugar'; $paso.ForeColor = [Drawing.Color]::FromArgb(120, 220, 140)
                    $detalle.Text = "Instalado en $($estado.raiz)"; $consejo.Text = 'Teclas: X=A, Z=B, S=X, A=Y, flechas. F5 guarda estado, F8 lo carga, F11 pantalla completa, Esc menú.'
                    $jugar.Visible = $true
                } else {
                    $paso.Text = 'No se ha podido terminar'; $paso.ForeColor = [Drawing.Color]::FromArgb(255, 120, 120)
                    if ($estado.error) { $detalle.Text = $estado.error } else { $detalle.Text = 'Mira el registro para ver qué ha fallado. Se puede volver a lanzar: lo ya hecho no se repite.' }
                    $consejo.Text = ''
                }
                $cerrar.Visible = $true; $verlog.Visible = $true
            }
        }
        $lienzo.Invalidate()
    })

    $instalar.Add_Click({
        $rom = $cajaRom.Text.Trim().Trim('"'); $dir = $cajaDir.Text.Trim().Trim('"')
        if (-not $rom -or -not (Test-Path -LiteralPath $rom)) { $falta.Text = 'Elige el archivo de tu copia del juego.'; return }
        if (-not $dir) { $falta.Text = 'Elige la carpeta donde instalar.'; return }
        if ($dir -match '[^\x21-\x7E]') { $falta.Text = 'La carpeta no puede tener espacios ni acentos. Por ejemplo: C:\MundoMegamisterioso'; return }
        try { New-Item -ItemType Directory -Force -Path $dir -ErrorAction Stop | Out-Null } catch { $falta.Text = 'No se puede crear esa carpeta.'; return }
        $estado.raiz = $dir; $estado.hd = $marcaHD.Checked; $estado.log = Join-Path $dir 'instalar.log'; $estado.inicio = Get-Date
        $env:PSMD_SI = '1'; $env:PSMD_DESTINO = $dir; $env:PSMD_ARG1 = $rom
        $env:PSMD_HD = '0'; if ($marcaHD.Checked) { $env:PSMD_HD = '1' }
        $env:PSMD_ACCESO = '0'; if ($marcaAcceso.Checked) { $env:PSMD_ACCESO = '1' }
        [IO.File]::WriteAllText($estado.log, '')
        $env:PSMD_LOG = $estado.log
        # por cmd, para que al registro vaya todo lo que escriben este script y los compiladores
        $orden = '/c ""powershell" -NoProfile -ExecutionPolicy Bypass -Command "iex (Get-Content -Raw -Encoding UTF8 -LiteralPath $env:PSMD_INSTALADOR)" >> "%PSMD_LOG%" 2>&1"'
        $info = New-Object Diagnostics.ProcessStartInfo('cmd.exe', $orden)
        $info.UseShellExecute = $false; $info.CreateNoWindow = $true
        $estado.proceso = [Diagnostics.Process]::Start($info)
        $env:PSMD_SI = $null
        $p1.Visible = $false; $p2.Visible = $true
    })
    $jugar.Add_Click({ Start-Process (Join-Path $estado.raiz 'jugar.cmd') -WorkingDirectory $estado.raiz -WindowStyle Minimized; $v.Close() })
    $cerrar.Add_Click({ $v.Close() })
    $verlog.Add_Click({ Start-Process notepad.exe $estado.log })
    $v.Add_FormClosing({
        param($origen, $e)
        if ($estado.proceso -and -not $estado.proceso.HasExited) {
            $r = [Windows.Forms.MessageBox]::Show('La instalación sigue en marcha. ¿Cancelarla? Se puede retomar después: lo ya hecho no se repite.', 'Mundo Megamisterioso', 'YesNo', 'Question')
            if ($r -ne 'Yes') { $e.Cancel = $true; return }
            try { & taskkill.exe /PID $estado.proceso.Id /T /F | Out-Null } catch {}
        }
    })
    if ($env:PSMD_AUTO) { $auto = New-Object Windows.Forms.Timer; $auto.Interval = 4000; $auto.Add_Tick({ $auto.Stop(); $instalar.PerformClick() }); $auto.Start() }
    $reloj.Start()
    [void]$v.ShowDialog()
    exit 0
}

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
$raiz = $env:PSMD_DESTINO
if (-not $raiz) {
    if (Test-Path (Join-Path $aqui 'tools\ctr_extract.py')) { $raiz = $aqui } else { $raiz = Join-Path $env:SystemDrive 'MundoMegamisterioso' }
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
Write-Host '##FASE 1'; Paso 'Herramientas (MSYS2 con gcc y Rust, Python, git)'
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
Write-Host '##FASE 2'; Paso 'Fuentes del port'
if (-not (Test-Path "$raiz\.git")) {
    # siempre la ultima version de las herramientas (una carpeta con .git es de quien desarrolla: no se toca)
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
    # la ultima version del runtime, si la copia no tiene cambios propios
    $antes = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & $git -C "$raiz\upstream\zakuro" pull -q --ff-only 2>&1 | Out-Null
    $ErrorActionPreference = $antes
    if ($LASTEXITCODE -ne 0) { Nota 'Zakuro no se ha podido actualizar (tiene cambios propios o no hay red); se usa la copia que hay' }
}

# ---------------------------------------------------------------- comprobar el volcado
Write-Host '##FASE 3'; Paso 'Comprobando el volcado'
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
# los retratos de la pantalla de carga (y de la barra de este instalador), de tu copia
if (Test-Path "$raiz\tools\carga.py") {
    & $python "$raiz\tools\carga.py" $rom --datos "$raiz\partida" | Out-Null
}

# ---------------------------------------------------------------- recompilar
$exe = "$raiz\port\target\release\MundoMegamisterioso.exe"
$env:PATH = $PATH_MSYS
Write-Host '##FASE 4'; Paso 'Compilando el recompilador (3dsrecomp)'
Ejecuta 'cargo' @('build', '--release', '--manifest-path', "$raiz\upstream\3dsrecomp\Cargo.toml") 'La compilacion de 3dsrecomp'

if (-not (Test-Path "$raiz\port\code\librecomp.a")) {
    Write-Host '##FASE 5'
    Paso 'Recompilando el codigo del juego a C y compilandolo (lo mas largo: de media hora a varias horas)'
    Nota 'Genera unos 480 MB de C. Cuanta mas memoria libre haya, mas archivos compila a la vez: cierra otros programas.'
    Ejecuta "$raiz\upstream\3dsrecomp\target\release\3dsrecomp.exe" @('port', $rom, "$raiz\port", '--name', 'psmd', '--zakuro', "$raiz\upstream\zakuro") 'La recompilacion del juego'
    if (-not (Test-Path "$raiz\port\code\librecomp.a")) { Fin 'La recompilacion no ha dejado port\code\librecomp.a.' }
} else {
    Nota 'El codigo del juego ya esta recompilado (port\code\librecomp.a); para rehacerlo, borra la carpeta port.'
}

Write-Host '##FASE 6'; Paso 'Compilando el programa (MundoMegamisterioso.exe)'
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
Write-Host '##FASE 7'; Paso 'Paquete de texturas en alta definicion (opcional)'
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
Write-Host '##FASE 8'
Write-Host 'Listo.' -ForegroundColor Green
Write-Host "Para jugar: el acceso directo del escritorio, o $raiz\jugar.cmd"
Write-Host 'Teclas: X=A, Z=B, S=X, A=Y, Q=L, W=R, Intro=START, flechas. Tab (mantenido) = velocidad x2, F11 pantalla completa, Esc menu.'
Write-Host "La partida se guarda en $raiz\partida"
exit 0
