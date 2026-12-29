# Registra il monitor principale nel progetto (Windows, ffmpeg). Con -Finestra "titolo esatto" solo quella finestra.
#   .\strumenti\registra_pc.ps1 -Progetto demo -Nome passo1 -Secondi 30
param([Parameter(Mandatory)][ValidatePattern('^[a-z0-9][a-z0-9_-]*$')][string]$Progetto,
      [Parameter(Mandatory)][ValidatePattern('^[a-z0-9_-]+$')][string]$Nome,
      [ValidateRange(1,1800)][int]$Secondi = 30, [string]$Finestra)
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw 'ffmpeg non trovato nel PATH' }
$dir = Join-Path $PSScriptRoot "..\progetti\$Progetto"
if (-not (Test-Path $dir)) { throw "progetto mancante: $Progetto" }
$file = Join-Path (Resolve-Path $dir) "$Nome.mp4"
if (Test-Path $file) { throw "esiste gia': $file" }
$sorgente = if ($Finestra) { "title=$Finestra" } else { 'desktop' }
$area = if ($Finestra) { @() } else {
  Add-Type -AssemblyName System.Windows.Forms
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  @('-offset_x', $b.X, '-offset_y', $b.Y, '-video_size', "$($b.Width)x$($b.Height)") }
ffmpeg -v error -n -f gdigrab -framerate 30 @area -i $sorgente -t $Secondi -vf 'crop=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p' -c:v libx264 -preset veryfast -crf 16 $file
if ($LASTEXITCODE -or -not (Test-Path $file)) { throw "registrazione non riuscita (togliere $file se c'e')" }
"registrato: $file"
