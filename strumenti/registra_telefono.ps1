# Registra lo schermo di un telefono Android nel progetto. Sul PC che ha adb e scrcpy, fuori dal container.
# Con piu' telefoni collegati: -Modello CODICE (lo dice "adb devices -l", dopo model:).
#   .\strumenti\registra_telefono.ps1 -Progetto demo -Nome passo1 -Secondi 30
param([Parameter(Mandatory)][ValidatePattern('^[a-z0-9][a-z0-9_-]*$')][string]$Progetto,
      [Parameter(Mandatory)][ValidatePattern('^[a-z0-9_-]+$')][string]$Nome,
      [ValidateRange(1,1800)][int]$Secondi = 30, [ValidatePattern('^[A-Za-z0-9_]*$')][string]$Modello = '')
$dir = Join-Path $PSScriptRoot "..\progetti\$Progetto"
if (-not (Test-Path $dir)) { throw "progetto mancante: $Progetto" }
$forma = if ($Modello) { "\sdevice\s.*model:$Modello(\s|$)" } else { '\sdevice\s.*model:' }
$righe = @(adb devices -l | Where-Object { $_ -match $forma })
if (-not $righe) { throw "telefono $Modello non collegato: attiva `"Debug USB`" nelle opzioni sviluppatore, collegalo e accetta il messaggio che appare sul telefono" }
if ($righe.Count -gt 1) { throw "piu' telefoni collegati: aggiungi -Modello con uno di questi:`n$($righe -join "`n")" }
$riga = $righe[0]
$seriale = ($riga -replace '\s+device\s.*$', '').Trim()
$file = Join-Path (Resolve-Path $dir) "$Nome.mp4"
if (Test-Path $file) { throw "esiste gia': $file" }
scrcpy -s $seriale --no-window --no-audio --capture-orientation=@ --record $file --time-limit $Secondi --max-fps 60 --video-bit-rate 16M
if ($LASTEXITCODE -or -not (Test-Path $file)) { throw "registrazione non riuscita o interrotta (togliere $file se c'e')" }
"registrato: $file"
