# Lanza el juego en pantalla completa, lo trae al frente y guarda una captura real de la pantalla.
# Uso: powershell -File tools\captura.ps1 <volcado.3ds> <salida.png> [segundos]
param([string]$Rom, [string]$Salida, [int]$Segundos = 16)
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class D { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); }'
[D]::SetProcessDPIAware() | Out-Null
$raiz = Split-Path $PSScriptRoot -Parent
$env:APPDATA = Join-Path $raiz 'config'
$p = Start-Process -PassThru (Join-Path $raiz 'port\target\release\MundoMegamisterioso.exe') -ArgumentList "`"$Rom`"", '--fullscreen', '--mute', '--data', "`"$(Join-Path $raiz 'data')`""
Start-Sleep 5
(New-Object -ComObject WScript.Shell).AppActivate($p.Id) | Out-Null
[D]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep $Segundos
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
[System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen(0, 0, 0, 0, $bmp.Size)
$bmp.Save($Salida)
Stop-Process $p
