# Accende Studio Video su Windows. Si può rilanciare quando si vuole: non cancella e non sovrascrive niente di tuo.
#   .\avvia.ps1                                  prepara, costruisce, accende la dashboard e la apre
#   .\avvia.ps1 prova | stato | ferma            solo controlli | cosa è acceso | spegne
#   .\avvia.ps1 password | codice                rifà la password | mette o rifà il codice a 6 cifre, facoltativo
#   .\avvia.ps1 claude [esci]                    collega il tuo abbonamento Claude (facoltativo) | lo scollega
#   .\avvia.ps1 gemini [esci]                    lo stesso col tuo conto Google (facoltativo), per i testi
#   .\avvia.ps1 codex [esci]                     lo stesso col tuo piano ChatGPT (facoltativo), per i testi
#   .\avvia.ps1 cartelle [aggiungi [percorso] [nome] | togli nome]     cartelle del PC che il progetto può LEGGERE
#   .\avvia.ps1 esegui studio monta mio_video    un comando di compose.yml, con le cartelle collegate
# Se Windows blocca gli script:  powershell -ExecutionPolicy Bypass -File .\avvia.ps1
# Per una seconda copia sullo stesso PC: COMPOSE_PROJECT_NAME, STUDIO_PORTA, STUDIO_RETE, STUDIO_IMMAGINE, STUDIO_IMMAGINE_PANNELLO, STUDIO_IMMAGINE_CLAUDE, STUDIO_IMMAGINE_GEMINI, STUDIO_IMMAGINE_CODEX.
# STUDIO_SENZA_BROWSER=1 non apre il browser. Vale per PowerShell 5.1 (quello di Windows) e 7. Niente param(): gli argomenti con «-» devono passare.
$Argomenti = @($args | ForEach-Object { "$_" })
$ErrorActionPreference = 'Stop'
$Qui = $PSScriptRoot
$Elenco = Join-Path $Qui 'cartelle.elenco'
$ExtraStudio = Join-Path $Qui 'compose.cartelle.yml'
$Piani = [ordered]@{      # gli abbonamenti: stessi passi, cambiano le parole e il comando per entrare
  claude = @{ Nome = 'Claude'; Programma = 'Claude Code'; Scarica = '350 MB dal sito di Anthropic'; Conto = 'col conto del tuo abbonamento Claude'; Comando = 'claude'; Entra = @('auth', 'login'); Esci = @('auth', 'logout'); Casa = 'segreti_claude\claude' }
  gemini = @{ Nome = 'Gemini'; Programma = 'Antigravity CLI'; Scarica = '130 MB dal sito di Google'; Conto = 'col tuo conto Google'; Comando = 'agy'; Entra = @('login', '--no-browser'); Esci = @('logout'); Casa = 'segreti_gemini\.gemini' }
  codex  = @{ Nome = 'ChatGPT'; Programma = 'Codex CLI'; Scarica = '130 MB dalle versioni ufficiali di OpenAI su GitHub'; Conto = 'col tuo conto ChatGPT'; Comando = 'codex'; Entra = @('login', '--device-auth'); Esci = @('logout'); Casa = 'segreti_codex\.codex' }
}
$Cartelle = 'progetti', 'uscite', 'musica', 'segreti', 'segreti_pannello', 'segreti_collegamenti', 'segreti_claude', 'segreti_gemini', 'segreti_codex', 'conti', 'coda', 'coda\richieste', 'coda\esiti', 'coda\sicurezza', 'coda\montaggio', 'coda\musica', 'coda\materiale', 'coda\claude', 'coda\gemini', 'coda\codex', 'coda\avvisi', 'coda\avvisi\pannello', 'coda\avvisi\operaio', 'coda\avvisi\montatore'
$Utf8 = New-Object System.Text.UTF8Encoding($false)
$script:Motivo = ''
$env:BUILDX_NO_DEFAULT_ATTESTATIONS = '1'      # senza: ogni ricostruzione uguale fa comunque un'immagine nuova
$env:COMPOSE_IGNORE_ORPHANS = '1'      # con COMPOSE_PROJECT_NAME i comandi di compose.yml prendono per avanzi i contenitori della dashboard

class Fermo : System.Exception { Fermo([string]$m) : base($m) {} }
function Dice([string]$t) { Write-Host $t }
function Avviso([string]$t) { Write-Host "ATTENZIONE: $t" -ForegroundColor Yellow }
function Errore([string]$t) { throw [Fermo]::new($t) }
function Conferma([string]$t) {
  Write-Host "$t Scrivi SI per continuare: " -NoNewline
  $r = [Console]::In.ReadLine()
  return "$r".Trim() -ieq 'si'
}

# Docker scrive gli avanzamenti su stderr: con «Stop» PowerShell 5.1 li prenderebbe per errori.
function Docker_([string[]]$a) { $ErrorActionPreference = 'Continue'; & docker @a; $script:Esito = $LASTEXITCODE }
function Docker_zitto([string[]]$a) { $ErrorActionPreference = 'Continue'; $r = & docker @a 2>&1 | ForEach-Object { "$_" }; $script:Esito = $LASTEXITCODE; return ($r -join "`n") }
function File_studio { $a = @('compose', '-f', 'compose.yml'); if (Test-Path -LiteralPath $ExtraStudio) { $a += '-f', 'compose.cartelle.yml' }; return $a }
function Acceso([string]$q) { return Join-Path $Qui "segreti_$q\acceso" }      # c'è = quell'abbonamento è collegato: il suo contenitore si accende con gli altri
function File_pannello { $a = @('compose', '-f', 'compose.pannello.yml'); foreach ($q in $Piani.Keys) { if (Test-Path -LiteralPath (Acceso $q)) { $a += '--profile', $q } }; return $a }

# --- Docker
function Controlla-Docker {      # mette in $Motivo cosa non va
  if (-not (Get-Command docker -CommandType Application -ErrorAction SilentlyContinue)) {
    $script:Motivo = "Docker non c'è. Installa Docker Desktop (vedi INSTALLA.md), aprilo una volta e riapri questa finestra."; return $false }
  $v = (Docker_zitto @('compose', 'version', '--short')).Trim() -replace '^v', ''
  if ($Esito -or $v -notmatch '^(\d+)\.(\d+)') { $script:Motivo = "manca Docker Compose versione 2 (il comando «docker compose»): aggiorna Docker Desktop."; return $false }
  if ([int]$Matches[1] -lt 2 -or ([int]$Matches[1] -eq 2 -and [int]$Matches[2] -lt 34)) { $script:Motivo = "Docker Compose $v è troppo vecchio: serve la 2.34 o successiva. Aggiorna Docker Desktop."; return $false }
  $t = Docker_zitto @('info', '--format', '{{.OSType}}')
  if ($Esito) { $script:Motivo = "Docker è spento. Apri Docker Desktop, aspetta che dica «Engine running» e riprova."; return $false }
  if ($t -notmatch '(?m)^linux\s*$') { $script:Motivo = "Docker sta usando i contenitori Windows: clic destro sull'icona di Docker, «Switch to Linux containers»."; return $false }
  $script:Compose = $v
  $v = Docker_zitto @('version', '--format', '{{.Server.Version}}')
  if (-not $Esito -and $v -match '^(\d+)\.' -and [int]$Matches[1] -lt 28) { $script:Motivo = "Docker $v è troppo vecchio: serve la 28 o successiva. Aggiorna Docker Desktop."; return $false }
  return $true
}
function Serve-Docker { if (-not (Controlla-Docker)) { Errore $Motivo } }

# --- cartelle e .env
function Prepara {
  foreach ($x in $Cartelle) {
    $p = Join-Path $Qui $x
    if (Test-Path -LiteralPath $p -PathType Container) { continue }
    if (Test-Path -LiteralPath $p) { Errore "$p esiste ma non è una cartella: spostalo e riprova." }
    [void][IO.Directory]::CreateDirectory($p)
    Dice "Creata la cartella $x"
  }
  $e = Join-Path $Qui '.env'
  if (Test-Path -LiteralPath $e -PathType Container) { Errore "$e è una cartella: spostala e riprova." }
  if (-not (Test-Path -LiteralPath $e)) {
    [IO.File]::WriteAllText($e, "# Impostazioni private: non mandare questo file a nessuno. Tutte le voci, spiegate: .env.example`n# Voce sintetica (facoltativa): togli il cancelletto e incolla la tua chiave.`n#GEMINI_API_KEY=`n# Canale Telegram dove mandare i video (facoltativo): @nome oppure numero.`n#TG_CANALE=`n# Nome scritto in alto nella dashboard (facoltativo).`n#TITOLO=`n", $Utf8)
    Dice 'Creato .env'
  }
  Sposta-Conti
}
function Sposta-Conti {                    # versioni precedenti: registri delle spese in uscite. Rifarlo non fa danni: il vecchio si toglie solo a copia finita
  foreach ($x in 'gemini_uso.jsonl', 'ai_uso.jsonl') {
    $da, $a = (Join-Path $Qui "uscite\$x"), (Join-Path $Qui "conti\$x")
    if (-not (Test-Path -LiteralPath $da -PathType Leaf) -or (Get-Item -LiteralPath $da -Force).LinkType) { continue }
    try {
      if (Test-Path -LiteralPath $a) {     # ce n'è già uno nuovo: righe di prima e poi le nuove, senza ripetere quelle già portate
        $gia = New-Object 'System.Collections.Generic.HashSet[string]'
        $righe = @(@([IO.File]::ReadAllLines($da, $Utf8)) + @([IO.File]::ReadAllLines($a, $Utf8)) | Where-Object { $_ -and $gia.Add($_) })
        [IO.File]::WriteAllText("$a.part", (($righe -join "`n") + "`n"), $Utf8)
        Move-Item -LiteralPath "$a.part" -Destination $a -Force
        Remove-Item -LiteralPath $da
      } else { Move-Item -LiteralPath $da -Destination $a }
    } catch { Errore "non riesco a portare uscite\$x in conti: chiudi i programmi che lo tengono aperto e riprova." }
    Dice "Spostato in conti: $x (le spese già fatte restano contate)"
  }
}

# --- cartelle del PC in sola lettura
function Percorso-Vero([string]$p) {   # nomi veri di ogni pezzo (niente PROGRA~1); $null se passa da un collegamento, col perché in $Motivo
  $script:Motivo = ''
  if ($p -match '[\x00-\x1f\x7f"<>|?*]') { $script:Motivo = 'il percorso contiene caratteri non validi'; return $null }
  if ($p.StartsWith('\\') -or $p.StartsWith('//')) { $script:Motivo = 'è una cartella di rete: Docker non la vede. Copiala su un disco del PC'; return $null }
  $p = [IO.Path]::GetFullPath($p)
  if ($p -notmatch '^[A-Za-z]:\\') { $script:Motivo = 'serve un percorso di un disco del PC, per esempio D:\Foto'; return $null }
  $vero = $p.Substring(0, 3).ToUpperInvariant()
  if (@(& "$env:SystemRoot\System32\subst.exe") -like "$vero`: =>*") { $script:Motivo = 'è una lettera fatta con subst: indica la cartella vera'; return $null }
  foreach ($s in $p.Substring(3).Split([char[]]'\', [StringSplitOptions]::RemoveEmptyEntries)) {
    $t = @([IO.Directory]::GetDirectories($vero, $s))
    if ($t.Count -ne 1) { $script:Motivo = "non si trova o non si può aprire «$s»"; return $null }
    $vero = $t[0]
    $i = Get-Item -LiteralPath $vero -Force
    if ($i.LinkType) { $script:Motivo = "passa da un collegamento («$s»): indica la cartella vera"; return $null }
  }
  return $vero
}
function Sotto([string]$a, [string]$b) {   # a è b oppure sta dentro b
  $a = $a.TrimEnd('\') + '\'; $b = $b.TrimEnd('\') + '\'
  return $a.StartsWith($b, [StringComparison]::OrdinalIgnoreCase)
}
function Vietata([string]$d) {             # $true = no, e il perché va in $Motivo
  $script:Motivo = ''
  if (-not $QuiVero) { $script:Motivo = 'il progetto è aperto da un collegamento, da una lettera subst o da un percorso di rete: aprilo dalla sua cartella vera'; return $true }
  if ($d.Length -le 3) { $script:Motivo = 'è il disco intero'; return $true }
  if ((New-Object IO.DriveInfo($d.Substring(0, 1))).DriveType -eq 'Network') { $script:Motivo = 'è su un disco di rete: Docker non lo vede. Copiala su un disco del PC'; return $true }
  $pezzi = $d.Substring(3).Split('\')
  $sistema = @($env:SystemRoot, $env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:ProgramW6432, $env:ProgramData) | Where-Object { $_ }
  foreach ($x in $sistema) { if ((Sotto $d $x) -or (Sotto $x $d)) { $script:Motivo = 'è una cartella di sistema'; return $true } }
  if ($pezzi[0] -match '^(Windows|Windows\.old|Program Files.*|ProgramData|Recovery|Boot|EFI|PerfLogs|System Volume Information|\$.*)$') { $script:Motivo = 'è una cartella di sistema'; return $true }
  if ((Sotto $env:USERPROFILE $d) -or ($pezzi[0] -eq 'Users' -and $pezzi.Count -le 2)) { $script:Motivo = 'è la cartella di un utente intero: scegline una dentro'; return $true }
  foreach ($x in $pezzi) {
    if ($x -eq 'AppData') { $script:Motivo = 'contiene dati delle applicazioni e password'; return $true }
    if ($x.StartsWith('.')) { $script:Motivo = 'sta in una cartella che comincia col punto: lì ci sono chiavi e impostazioni'; return $true }
  }
  if (Sotto $Qui $d) { $script:Motivo = 'contiene questo progetto, con le sue chiavi (segreti)'; return $true }
  if (Sotto $d $Qui) { $script:Motivo = 'sta dentro questo progetto: progetti si legge già, segreti non si collega mai'; return $true }
  foreach ($x in '.ssh', '.gnupg', '.aws', '.kube', '.docker') {
    if (Test-Path -LiteralPath (Join-Path $d $x)) { $script:Motivo = "contiene $x, cioè chiavi di accesso"; return $true }
  }
  return $false
}
function Leggi-Elenco {
  if (-not (Test-Path -LiteralPath $Elenco)) { return }
  foreach ($r in [IO.File]::ReadAllLines($Elenco, $Utf8)) {
    if (-not $r) { continue }
    $n, $p = $r.Split([char[]]"`t", 2)
    [pscustomobject]@{ Nome = $n; Percorso = "$p" }
  }
}
function Scrivi-Elenco($voci) { [IO.File]::WriteAllText($Elenco, (@($voci | ForEach-Object { "$($_.Nome)`t$($_.Percorso)`n" }) -join ''), $Utf8) }
function Nome-Buono([string]$n) { return $n -cmatch '\A[A-Za-z0-9_][A-Za-z0-9_-]{0,39}\z' }
function Genera-Cartelle {                 # rifà il file aggiuntivo dalle sole cartelle che ora ci sono. Le legge solo «studio», senza rete né segreti: mai la dashboard
  $righe = ''
  foreach ($c in @(Leggi-Elenco)) {
    if (-not (Nome-Buono $c.Nome) -or -not $c.Percorso) { Avviso 'riga non valida in cartelle.elenco, saltata.'; continue }
    if (-not (Test-Path -LiteralPath $c.Percorso -PathType Container)) { Avviso "la cartella «$($c.Nome)» adesso non c'è (disco staccato?): accendo senza. $($c.Percorso)"; continue }
    $v = Percorso-Vero $c.Percorso
    if (-not $v -or (Vietata $v)) { Avviso "la cartella «$($c.Nome)» non si può collegare: $Motivo. $($c.Percorso)"; continue }
    $s = $v.Replace("'", "''").Replace('$', '$$')      # apici per YAML, $ doppio per compose
    $righe += "      - type: bind`n        source: '$s'`n        target: /cartelle/$($c.Nome)`n        read_only: true`n        bind: { create_host_path: false }`n"
  }
  if (-not $righe) { if (Test-Path -LiteralPath $ExtraStudio) { Remove-Item -LiteralPath $ExtraStudio }; return }
  [IO.File]::WriteAllText($ExtraStudio, "# Scritto da avvia a ogni accensione: non modificarlo. Le cartelle si scelgono con «avvia cartelle».`nservices:`n  studio:`n    volumes:`n$righe", $Utf8)
}
function Elenca-Cartelle {
  $c = @(Leggi-Elenco)
  if (-not $c) { Dice 'Nessuna cartella del PC collegata. Per aggiungerne una: .\avvia.ps1 cartelle aggiungi'; return }
  Dice 'Cartelle del PC che il progetto può leggere (mai modificare):'
  foreach ($x in $c) {
    $m = if (Test-Path -LiteralPath $x.Percorso -PathType Container) { '' } else { "   [adesso non c'è]" }
    Dice "  $($x.Nome)  =  $($x.Percorso)$m"
  }
}
function Aggiungi-Cartella([string]$p, [string]$n) {
  if (-not $p) {
    Write-Host 'Trascina qui la cartella (o scrivi il percorso) e premi Invio: ' -NoNewline
    $p = "$([Console]::In.ReadLine())".Trim()
  }
  if (-not $n -and $p -match '^([^"]+)" +([^" ]+)$') { $p, $n = $Matches[1], $Matches[2] }      # «"D:\Mie foto\" nome» arriva come un pezzo solo
  $p = $p.Trim('"')                        # «"D:\Foto\"» lascia in fondo un apice
  if (-not $p) { Errore 'nessuna cartella indicata.' }
  if ($p -notmatch '^([A-Za-z]:|\\\\|//)') { $p = Join-Path $DaDove $p }
  if ($p -match '^[A-Za-z]:$') { $p += '\' }
  $v = Percorso-Vero $p
  if (-not $v) { Errore "questa cartella non si può collegare: $Motivo.`n  $p" }
  if (Vietata $v) { Errore "questa cartella non si può collegare: $Motivo.`n  $v" }
  $voci = @(Leggi-Elenco)
  if ($voci | Where-Object { $_.Percorso -eq $v }) { Dice "C'è già: $v"; return }
  if ($n) {
    if (-not (Nome-Buono $n)) { Errore 'nome non valido: solo lettere senza accento, numeri, - e _ (massimo 40).' }
    if ($voci | Where-Object { $_.Nome -ceq $n }) { Errore "il nome «$n» è già usato." }
  } else {
    $base = ($v.Substring($v.LastIndexOf('\') + 1) -creplace '[^A-Za-z0-9-]+', '_') -replace '^[_-]+|_+$', ''
    if (-not $base) { $base = 'cartella' }
    if ($base.Length -gt 36) { $base = $base.Substring(0, 36) }
    $n = $base; $i = 2
    while ($voci | Where-Object { $_.Nome -ceq $n }) { $n = "${base}_$i"; $i++ }
  }
  Dice "Il progetto potrà LEGGERE, senza modificarlo, tutto quello che c'è in questa cartella e nelle sue sottocartelle:"
  Dice "  $v"
  Dice "Dentro il progetto si chiamerà $n. I file si prendono con: .\avvia.ps1 esegui studio cartelle copia"
  if (-not (Conferma 'Va bene?')) { Errore 'annullato, niente cambiato.' }
  Scrivi-Elenco (@($voci) + [pscustomobject]@{ Nome = $n; Percorso = $v })
  Genera-Cartelle
  Dice 'Aggiunta. Rilancia «.\avvia.ps1»: controlla che si legga.'
}
function Togli-Cartella([string]$n) {
  $voci = @(Leggi-Elenco)
  if (-not $n -or -not ($voci | Where-Object { $_.Nome -ceq $n })) { Errore "«$n» non è nell'elenco. I nomi si vedono con «.\avvia.ps1 cartelle»." }
  Scrivi-Elenco @($voci | Where-Object { $_.Nome -cne $n })
  Genera-Cartelle
  Dice "Tolta dall'elenco; la cartella e i suoi file restano dove sono."
}

# --- accesso, accensione
function Ha([string]$k) {                  # quello di una versione precedente, in segreti, si sposta da solo all'accensione
  foreach ($x in 'segreti_pannello\pannello.json', 'segreti\pannello.json') {
    $f = Join-Path $Qui $x
    if (Test-Path -LiteralPath $f -PathType Leaf) { return [IO.File]::ReadAllText($f).Contains("`"$k`"") }
  }
  return $false
}
function Terminale { if ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected) { Errore 'per scegliere password o codice della dashboard serve una finestra di PowerShell: lancia lì .\avvia.ps1.' } }
function Fai-Password { Terminale; Docker_ @('compose', '-f', 'compose.accesso.yml', 'run', '--rm', 'accesso', '/strumenti/password_pannello.py'); if ($Esito) { Errore 'password non scelta. Rilancia quando vuoi.' } }
function Fai-Codice {
  Terminale
  Docker_ @('compose', '-f', 'compose.accesso.yml', 'run', '--rm', 'accesso', '/strumenti/codice_pannello.py')
  if ($Esito) { Errore 'codice a 6 cifre non impostato. Rilancia quando vuoi.' }
  Write-Host "$([char]27)[2J$([char]27)[3J$([char]27)[H" -NoNewline   # via la chiave dallo schermo
  Dice 'Codice a 6 cifre impostato.'
}
function Non-Interrompere {
  $f = Join-Path $Qui 'coda\esiti\registro.json'
  if (-not (Test-Path -LiteralPath $f) -or -not [IO.File]::ReadAllText($f).Contains('"stato": "in_corso"')) { return }
  $q = Docker_zitto ((File_pannello) + @('ps', '-q', '--status', 'running', 'operaio'))
  if ($Esito -or -not $q.Trim()) { return }
  if (-not (Conferma "La dashboard sta montando o caricando un video: andando avanti può interrompersi a metà.")) { Errore 'lascio finire. Riprova dopo.' }
}
function Indirizzo { $r = Docker_zitto ((File_pannello) + @('port', 'pannello', '8000')); if (-not $Esito -and $r -match '(?m)^127[\d.]+:\d+') { return "http://$($Matches[0])" } }
function Accesso {
  if (-not (Ha 'impronta')) {
    Dice "`nScegli nome e password della dashboard."; Fai-Password
    if (Ha 'totp') { return }
    Dice "`nConsigliato, non obbligatorio: anche un codice a 6 cifre dal telefono (app come Google Authenticator o Aegis)."
    Dice 'Si può mettere e togliere quando vuoi dalla pagina Account. Per farne a meno premi Invio.'
    if (Conferma 'Lo metti adesso?') { Fai-Codice }
  } elseif (-not (Ha 'totp') -and -not (Ha 'senza_codice')) {      # accesso lasciato a metà: così non entra nessuno
    Dice "`nL'accesso è rimasto a metà: manca il codice a 6 cifre. Mettilo ora, oppure fermati (Ctrl+C) e lancia «.\avvia.ps1 password» per entrare con la sola password."; Fai-Codice
  }
}
function Piano-Entra([string]$q) {          # l'accesso lo chiede e lo tiene il programma originale, da questa finestra: né la dashboard né questo comando lo vedono
  $p = $Piani[$q]
  Serve-Docker
  if ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected) { Errore "per entrare nel tuo abbonamento serve una finestra di PowerShell: lancia lì .\avvia.ps1 $q" }
  Prepara
  if ($q -eq 'gemini') { Dice "Prima di entrare: con l'abbonamento Google può usare testi e risposte per migliorare i suoi prodotti, e delle persone possono leggerli. Se alla fine chiede quale piano, scrivi il suo numero." }
  Dice "Preparo $($p.Programma) (la prima volta scarica circa $($p.Scarica))..."
  $f = @('compose', '-f', 'compose.pannello.yml', '--profile', $q)
  Docker_ ($f + @('build', $q)); if ($Esito) { Errore 'costruzione non riuscita: leggi le righe qui sopra. Spesso è la connessione: riprova.' }
  if ($q -eq 'codex') {      # un solo posto usa l'accesso: mentre si entra, il contenitore di ChatGPT è spento
    Docker_ ($f + @('rm', '-sf', $q)); if ($Esito) { Errore 'il contenitore di ChatGPT non si spegne: leggi le righe qui sopra.' }
    Dice "Prima di entrare: in ChatGPT, impostazioni di sicurezza, accendi l'accesso con codice del dispositivo. OpenAI consiglia una chiave API per i lavori automatici: questo collegamento è solo per uso tuo, mai per offrire un servizio ad altri."
  }
  Dice "`nApri l'indirizzo che compare, entra $($p.Conto) e autorizza. Se ti dà un codice, incollalo qui."
  Docker_ ($f + @('run', '--rm', '--entrypoint', $p.Comando, $q) + $p.Entra); if ($Esito) { Errore "accesso non riuscito. Rilancia quando vuoi: .\avvia.ps1 $q" }
  [IO.File]::WriteAllText((Acceso $q), '')
  Docker_ ($f + @('up', '-d', '--no-build', $q)); if ($Esito) { Errore "accesso fatto, ma il contenitore di $($p.Nome) non si accende: leggi le righe qui sopra." }
  Dice "`nFatto. Entro un minuto la pagina Collegamenti dice se l'abbonamento è collegato."
  Dice 'Se la dashboard era già accesa da prima di questa versione, rilancia anche: .\avvia.ps1'
}
function Piano-Esci([string]$q) {
  $p = $Piani[$q]
  Serve-Docker
  if (-not (Test-Path -LiteralPath (Acceso $q)) -and -not (Test-Path -LiteralPath (Join-Path $Qui $p.Casa))) { Dice "L'abbonamento $($p.Nome) non è collegato: niente da fare."; return }
  $f = @('compose', '-f', 'compose.pannello.yml', '--profile', $q)
  if ($q -eq 'codex') { Docker_ ($f + @('rm', '-sf', $q)); if ($Esito) { Errore 'il contenitore di ChatGPT non si spegne: leggi le righe qui sopra.' } }
  Docker_ ($f + @('run', '--rm', '--entrypoint', $p.Comando, $q) + $p.Esci); if ($Esito) { Errore "non riesco a uscire: leggi le righe qui sopra. L'accesso è ancora in segreti_$q." }
  Docker_ ($f + @('rm', '-sf', $q)); if ($Esito) { Errore "accesso tolto, ma il contenitore di $($p.Nome) non si spegne: leggi le righe qui sopra." }
  foreach ($x in (Acceso $q), (Join-Path $Qui "coda\$q\stato.json")) { if (Test-Path -LiteralPath $x) { Remove-Item -LiteralPath $x } }
  Dice "Abbonamento $($p.Nome) scollegato da questo PC."
}
function Canale-Telegram {                 # post già mandati ma canale non indicato in .env: si chiede prima di accendere
  if (-not (Test-Path -LiteralPath (Join-Path $Qui 'uscite\telegram_fatti.json')) -or $env:TG_CANALE) { return }
  if ([IO.File]::ReadAllText((Join-Path $Qui '.env')) -match '(?m)^\s*(export\s+)?TG_CANALE\s*=[ \t"'']*[^\s"''#]') { return }
  Avviso 'in .env manca TG_CANALE (@nome del canale o il suo numero): finché manca, i post su Telegram non partono e quelli già usciti non si tolgono da qui.'
  if (-not [Console]::IsInputRedirected -and -not (Conferma 'Meglio aggiungerlo prima. Accendo lo stesso?')) { Errore 'non ho acceso niente. Aggiungi TG_CANALE= in .env e rilancia.' }
}
function Accendi {
  Serve-Docker
  Prepara
  Canale-Telegram
  Genera-Cartelle
  Non-Interrompere
  Dice 'Costruisco (la prima volta scarica circa 1,5 GB e ci mette diversi minuti)...'
  Docker_ ((File_studio) + @('build', 'studio')); if ($Esito) { Errore 'costruzione non riuscita: leggi le righe qui sopra. Spesso è la connessione: riprova.' }
  Docker_ ((File_pannello) + @('build', 'pannello')); if ($Esito) { Errore 'costruzione della dashboard non riuscita: leggi le righe qui sopra.' }
  foreach ($q in $Piani.Keys) { if (Test-Path -LiteralPath (Acceso $q)) { Docker_ ((File_pannello) + @('build', $q)); if ($Esito) { Errore "costruzione di $($Piani[$q].Programma) non riuscita: leggi le righe qui sopra." } } }
  Accesso
  Docker_ ((File_pannello) + @('up', '-d', '--no-build'))
  if ($Esito) { Errore "non si accende: leggi le righe qui sopra.`n  «port is already allocated»: la porta è occupata da un altro programma." }
  for ($i = 0; ; $i++) {
    [void](Docker_zitto ((File_pannello) + @('exec', '-T', 'pannello', 'python', '-c', "import urllib.request as u`ntry: u.urlopen('http://[::1]:8000/robots.txt', timeout=3)`nexcept OSError: u.urlopen('http://127.0.0.1:8000/robots.txt', timeout=3)")))
    if (-not $Esito) { break }
    if ($i -ge 30) { Errore 'accesa ma non risponde. Guarda: docker compose -f compose.pannello.yml logs' }
    Start-Sleep 1
  }
  if (Test-Path -LiteralPath $ExtraStudio) {
    $py = "import os`nfor n in sorted(os.listdir('/cartelle')):`n    try:`n        print('  cartella ' + n + ': si legge,', len(os.listdir('/cartelle/' + n)), 'elementi')`n    except OSError:`n        print('  ATTENZIONE cartella ' + n + ': NON si legge, controlla i permessi')"
    Docker_ ((File_studio) + @('run', '--rm', '-T', '--entrypoint', 'python', 'studio', '-c', $py))
    if ($Esito) { Avviso 'non riesco a controllare le cartelle collegate.' }
  }
  $u = Indirizzo
  if (-not $u) { Errore 'accesa, ma Docker non ha aperto la porta su questo computer: la dashboard non si raggiunge.' }
  Dice "`nDashboard accesa: $u"
  if (-not $env:STUDIO_SENZA_BROWSER) { Start-Process $u }
}
function Prova {
  $guai = 0
  Dice 'Solo controlli: non creo, non cambio e non accendo niente.'
  if (Controlla-Docker) { Dice "  ok   Docker acceso, Compose $Compose" } else { Dice "  NO   $Motivo"; $guai++ }
  foreach ($x in 'compose.yml', 'compose.pannello.yml', 'compose.accesso.yml', 'Dockerfile', 'app', 'pannello', 'claude', 'gemini', 'codex', 'strumenti') {
    if (-not (Test-Path -LiteralPath (Join-Path $Qui $x))) { Dice "  NO   manca ${x}: la copia del progetto è incompleta"; $guai++ } }
  foreach ($x in $Cartelle) {
    if (-not (Test-Path -LiteralPath (Join-Path $Qui $x) -PathType Container)) { Dice "  --   $x non c'è ancora: la crea l'accensione" } }
  if (Test-Path -LiteralPath (Join-Path $Qui '.env')) { Dice "  ok   .env c'è" } else { Dice "  --   .env non c'è ancora: lo crea l'accensione" }
  if (-not (Ha 'impronta')) { Dice '  --   password da scegliere alla prima accensione' }
  elseif (Ha 'totp') { Dice '  ok   password e codice a 6 cifre scelti' }
  elseif (Ha 'senza_codice') { Dice '  ok   password scelta (codice a 6 cifre non attivo: è facoltativo)' }
  else { Dice "  --   accesso a metà: manca il codice a 6 cifre, lo chiede l'accensione" }
  Elenca-Cartelle
  if ($guai) { Dice 'Qualcosa va sistemato.' } else { Dice 'Tutto a posto.' }
  $script:Uscita = [int]($guai -gt 0)
}

$script:Uscita = 0
$DaDove = (Get-Location -PSProvider FileSystem).ProviderPath
# Il nome vero (maiuscole, niente PROGRA~1): senza, PowerShell 5.1 e 7 danno a Docker percorsi scritti diversi e si riaccende tutto.
$QuiVero = Percorso-Vero $Qui
if ($QuiVero) { $Qui = $QuiVero }
Push-Location -LiteralPath $Qui
try {
  $c = if ($Argomenti.Count) { $Argomenti[0] } else { 'avvia' }
  $a1, $a2, $a3 = "$($Argomenti[1])", "$($Argomenti[2])", "$($Argomenti[3])"
  switch ($c) {
    'avvia' { Accendi }
    'prova' { Prova }
    'stato' { Serve-Docker; Docker_ ((File_pannello) + 'ps'); $u = Indirizzo; if ($u) { Dice "Dashboard: $u" }; Elenca-Cartelle }
    'ferma' {
      Serve-Docker; Non-Interrompere
      Docker_ ((File_pannello) + 'stop'); if ($Esito) { Errore 'non si spegne: leggi le righe qui sopra.' }
      Dice 'Spenta. Video, password e impostazioni restano. Per riaccendere: .\avvia.ps1'
    }
    { $_ -in 'password', 'codice' } {
      Serve-Docker
      if (-not (Test-Path -LiteralPath (Join-Path $Qui 'segreti'))) { Errore 'prima lancia: .\avvia.ps1' }
      [void][IO.Directory]::CreateDirectory((Join-Path $Qui 'segreti_pannello'))
      if ($c -eq 'password') { Fai-Password } else { Fai-Codice }
    }
    { $_ -in $Piani.Keys } {
      switch ($a1) {
        '' { Piano-Entra $c }
        'esci' { Piano-Esci $c }
        default { Errore "si usa: .\avvia.ps1 $c [esci]" }
      }
    }
    'cartelle' {
      switch ($a1) {
        '' { Elenca-Cartelle }
        'aggiungi' { Aggiungi-Cartella $a2 $a3 }
        'togli' { Togli-Cartella $a2 }
        default { Errore 'si usa: .\avvia.ps1 cartelle [aggiungi [percorso] [nome] | togli nome]' }
      }
    }
    'esegui' {
      if ($Argomenti.Count -lt 2) { Errore 'si usa: .\avvia.ps1 esegui studio monta mio_video' }
      Serve-Docker; Prepara; Genera-Cartelle
      Docker_ ((File_studio) + @('run', '--rm') + $Argomenti[1..($Argomenti.Count - 1)]); $script:Uscita = $Esito
    }
    default { Get-Content -LiteralPath $PSCommandPath -Encoding UTF8 -TotalCount 12 | ForEach-Object { Dice ($_ -replace '^# ?', '') }; $script:Uscita = 2 }
  }
} catch [Fermo] {
  Write-Host "`nERRORE: $($_.Exception.Message)" -ForegroundColor Red
  $script:Uscita = 1
} finally { Pop-Location }
exit $script:Uscita
