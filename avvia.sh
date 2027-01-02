#!/usr/bin/env bash
# Accende Studio Video su Linux e Mac. Si puo' rilanciare quando si vuole: non cancella e non sovrascrive niente di tuo.
#   bash avvia.sh                                  prepara, costruisce, accende la dashboard e la apre
#   bash avvia.sh prova | stato | ferma            solo controlli | cosa e' acceso | spegne
#   bash avvia.sh password | codice                rifa' la password | mette o rifa' il codice a 6 cifre, facoltativo
#   bash avvia.sh claude [esci]                    collega il tuo abbonamento Claude (facoltativo) | lo scollega
#   bash avvia.sh gemini [esci]                    lo stesso col tuo conto Google (facoltativo), per i testi
#   bash avvia.sh codex [esci]                     lo stesso col tuo piano ChatGPT (facoltativo), per i testi
#   bash avvia.sh cartelle [aggiungi [percorso] [nome] | togli nome]     cartelle del PC che il progetto puo' LEGGERE
#   bash avvia.sh esegui studio monta mio_video    un comando di compose.yml, con le cartelle collegate
# Per una seconda copia sullo stesso PC: COMPOSE_PROJECT_NAME, STUDIO_PORTA, STUDIO_RETE, STUDIO_IMMAGINE, STUDIO_IMMAGINE_PANNELLO, STUDIO_IMMAGINE_CLAUDE, STUDIO_IMMAGINE_GEMINI, STUDIO_IMMAGINE_CODEX.
# STUDIO_SENZA_BROWSER=1 non apre il browser. Vale per bash 3.2 (quello del Mac) e successivi.
set -u
export LC_ALL=C
export BUILDX_NO_DEFAULT_ATTESTATIONS=1      # senza: ogni ricostruzione uguale fa comunque un'immagine nuova
export COMPOSE_IGNORE_ORPHANS=1      # con COMPOSE_PROJECT_NAME i comandi di compose.yml prendono per avanzi i contenitori della dashboard
DA_DOVE=$PWD
QUI=$(cd "$(dirname "$0")" && pwd -P) || exit 1
cd "$QUI" || exit 1
SISTEMA=$(uname -s)
ELENCO=cartelle.elenco
EXTRA_STUDIO=compose.cartelle.yml
CARTELLE="progetti uscite musica coda coda/richieste coda/richieste/descrizioni coda/esiti coda/sicurezza coda/montaggio coda/musica coda/materiale coda/claude coda/gemini coda/codex coda/avvisi coda/avvisi/pannello coda/avvisi/operaio coda/avvisi/montatore"
CHIUSE="segreti segreti_pannello segreti_collegamenti segreti_claude segreti_gemini segreti_codex conti"      # accesso al canale, alla pagina, chiavi AI, abbonamenti Claude, Gemini e ChatGPT, spese: solo per il tuo utente
TAB=$(printf '\t')
MOTIVO=""
PIANI="claude gemini codex"      # segreti_<nome>/acceso c'e' = quell'abbonamento e' collegato: il suo contenitore si accende con gli altri
MOTORE=no                 # si = Docker Engine senza Docker Desktop: Linux, oppure colima e simili su Mac

dice() { printf '%s\n' "$*"; }
avviso() { printf 'ATTENZIONE: %s\n' "$*" >&2; }
errore() { printf '\nERRORE: %s\n' "$*" >&2; exit 1; }
conferma() {
  local r=""
  printf '%s Scrivi SI per continuare: ' "$1"
  read -r r || r=""
  printf '\n'
  case "$r" in SI|Si|si|sI) return 0 ;; esac
  return 1
}

c_studio() { if [ -f "$EXTRA_STUDIO" ]; then docker compose -f compose.yml -f "$EXTRA_STUDIO" "$@"; else docker compose -f compose.yml "$@"; fi; }
c_pannello() {
  if [ "$MOTORE" = si ]; then set -- -f compose.linux.yml "$@"; fi
  local p
  for p in $PIANI; do if [ -e "segreti_$p/acceso" ]; then set -- --profile "$p" "$@"; fi; done
  docker compose -f compose.pannello.yml "$@"
}

# --- Docker
controlla_docker() {      # mette in MOTIVO cosa non va
  local v m n t
  if ! command -v docker >/dev/null 2>&1; then
    if [ "$SISTEMA" = Darwin ]; then MOTIVO="Docker non c'e'. Installa Docker Desktop (vedi INSTALLA.md) e aprilo una volta."
    else MOTIVO="Docker non c'e'. Installa Docker Engine o Docker Desktop (vedi INSTALLA.md)."; fi
    return 1
  fi
  v=$(docker compose version --short 2>/dev/null) || v=""
  v=${v#v}; m=${v%%.*}
  case "$m" in
    ''|*[!0-9]*) MOTIVO="manca Docker Compose versione 2 (il comando «docker compose»). Su Linux: pacchetto docker-compose-plugin. Il vecchio «docker-compose» non basta."; return 1 ;;
  esac
  n=${v#*.}; n=${n%%[!0-9]*}
  if [ "$m" -lt 2 ] || { [ "$m" = 2 ] && [ "${n:-0}" -lt 34 ]; }; then MOTIVO="Docker Compose $v e' troppo vecchio: serve la 2.34 o successiva. Aggiorna Docker."; return 1; fi
  if ! t=$(docker info --format '{{.OSType}}' 2>&1); then
    case "$t" in
      *"permission denied"*) MOTIVO="Docker e' acceso ma il tuo utente non puo' usarlo. Esegui: sudo usermod -aG docker \"\$USER\"  poi esci dalla sessione e rientra." ;;
      *) if [ "$SISTEMA" = Darwin ]; then MOTIVO="Docker e' spento. Apri Docker Desktop, aspetta che dica «Engine running» e riprova."
         else MOTIVO="Docker e' spento. Accendilo con: sudo systemctl start docker  (oppure apri Docker Desktop) e riprova."; fi ;;
    esac
    return 1
  fi
  case "$(docker info --format '{{.OperatingSystem}}' 2>/dev/null)" in "Docker Desktop"*) MOTORE=no ;; *) MOTORE=si ;; esac
  v=$(docker version --format '{{.Server.Version}}' 2>/dev/null) || v=""
  m=${v%%.*}
  case "$m" in ''|*[!0-9]*) return 0 ;; esac
  if [ "$m" -lt 28 ]; then MOTIVO="Docker $v e' troppo vecchio: serve la 28 o successiva. Aggiornalo (vedi INSTALLA.md)."; return 1; fi
}

# --- utente, cartelle e .env
chi_sono() {              # l'utente del container: chi usa il PC, mai root
  UTENTE=$(id -u); GRUPPO=$(id -g); ROOT=no
  if [ "$UTENTE" = 0 ]; then
    ROOT=si; UTENTE=${SUDO_UID:-1000}; GRUPPO=${SUDO_GID:-1000}
    if [ "$UTENTE" = 0 ]; then UTENTE=1000; GRUPPO=1000; fi
  fi
  # Docker rootless: lo 0 del container E' il tuo utente, ogni altro numero non vede le tue cartelle
  case "$ROOT $(docker info --format '{{.SecurityOptions}}' 2>/dev/null)" in no*name=rootless*) UTENTE=0; GRUPPO=0 ;; esac
}
mio() { if [ "$ROOT" = si ]; then chown "$UTENTE:$GRUPPO" "$1" || errore "non riesco a dare $1 all'utente $UTENTE."; fi; }
crea_cartella() {
  [ -d "$1" ] && return 0
  if [ -e "$1" ] || [ -L "$1" ]; then errore "$QUI/$1 esiste ma non e' una cartella: spostalo e riprova."; fi
  mkdir -m "$2" "$1" || errore "non riesco a creare $QUI/$1."
  mio "$1"
  dice "Creata la cartella $1"
}
valore_env() { sed -n -E "s/^[[:space:]]*(export[[:space:]]+)?$1[[:space:]]*=[[:space:]]*//p" .env | tail -n 1 | sed 's/[[:space:]]#.*//' | tr -d "\r\"' "; }
utente_altrui() {         # .env arrivato da un altro PC, o da Docker rootless: con quel numero i container non leggono le tue cartelle
  [ "$ROOT" = no ] && grep -Eq "^[[:space:]]*(export[[:space:]]+)?STUDIO_UID[[:space:]]*=" .env && [ "$(valore_env STUDIO_UID)" != "$UTENTE" ] || return 1
  MOTIVO="in .env c'e' STUDIO_UID=$(valore_env STUDIO_UID) ma su questo computer serve $UTENTE: cosi' non parte niente. Correggi quella riga (e STUDIO_GID=$GRUPPO) e rilancia."
}
aggiungi_env() {          # solo in fondo e solo se la riga non c'e'
  local ora
  if grep -Eq "^[[:space:]]*(export[[:space:]]+)?$1[[:space:]]*=" .env; then
    ora=$(valore_env "$1")
    if [ "$ora" != "$2" ]; then avviso "in .env c'e' gia' $1 con un valore diverso dal tuo ($2): lo lascio com'e'."; fi
    return 0
  fi
  if [ -s .env ] && [ -n "$(tail -c 1 .env)" ]; then printf '\n' >>.env || errore "non riesco a scrivere in .env."; fi
  printf '%s=%s\n' "$1" "$2" >>.env || errore "non riesco a scrivere in .env."
  dice "Aggiunto a .env: $1"
}
prepara() {
  local x
  for x in $CARTELLE; do crea_cartella "$x" 755; done
  for x in $CHIUSE; do crea_cartella "$x" 700; done
  [ -d .env ] && errore "$QUI/.env e' una cartella: spostala e riprova."
  if [ ! -e .env ]; then
    ( umask 077; printf '# Impostazioni private: non mandare questo file a nessuno. Tutte le voci, spiegate: .env.example\n# Voce sintetica (facoltativa): togli il cancelletto e incolla la tua chiave.\n#GEMINI_API_KEY=\n# Canale Telegram dove mandare i video (facoltativo): @nome oppure numero.\n#TG_CANALE=\n# Nome scritto in alto nella dashboard (facoltativo).\n#TITOLO=\n' >.env ) || errore "non riesco a creare .env."
    mio .env
    dice "Creato .env"
  fi
  [ -r .env ] || errore ".env non e' leggibile dal tuo utente."
  if utente_altrui; then errore "$MOTIVO"; fi
  aggiungi_env STUDIO_UID "$UTENTE"
  aggiungi_env STUDIO_GID "$GRUPPO"
  if [ "$ROOT" = no ]; then
    for x in $CARTELLE $CHIUSE; do
      [ -w "$x" ] || avviso "non puoi scrivere in $x. Rimedio: sudo chown -R $(id -u):$(id -g) \"$QUI/$x\""
    done
  fi
  sposta_conti
}
sposta_conti() {          # versioni precedenti: registri delle spese in uscite/. Rifarlo non fa danni: il vecchio si toglie solo a copia finita
  local x
  for x in gemini_uso.jsonl ai_uso.jsonl; do
    if [ ! -f "uscite/$x" ] || [ -L "uscite/$x" ]; then continue; fi
    if [ -e "conti/$x" ]; then      # ce n'e' gia' uno nuovo: righe di prima e poi le nuove, senza ripetere quelle gia' portate
      awk 'length && !gia[$0]++' "uscite/$x" "conti/$x" >"conti/$x.part" && mv -f "conti/$x.part" "conti/$x" && rm -f "uscite/$x" || errore "non riesco a portare uscite/$x in conti/."
    else
      mv "uscite/$x" "conti/$x" || errore "non riesco a portare uscite/$x in conti/."
    fi
    mio "conti/$x"
    dice "Spostato in conti/: $x (le spese gia' fatte restano contate)"
  done
}

# --- cartelle del PC in sola lettura
sopra() {                 # sopra A B: A e' B oppure una cartella che contiene B
  local x="$2"
  while :; do
    [ "$1" -ef "$x" ] && return 0
    [ "$x" = / ] && return 1
    x=$(dirname "$x")
  done
}
vietata() {               # percorso vero (senza collegamenti): 0 = no, e il perche' va in MOTIVO
  local d="$1" c="$1" x r
  if [ "$SISTEMA" = Darwin ]; then c=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]'); fi
  MOTIVO=""
  case "$d" in *[[:cntrl:]]*) MOTIVO="il nome contiene un a capo o un carattere invisibile" ;; esac
  if [ -z "$MOTIVO" ] && command -v iconv >/dev/null 2>&1 && ! printf '%s' "$d" | iconv -f UTF-8 -t UTF-8 >/dev/null 2>&1; then MOTIVO="il nome non e' scritto in UTF-8: rinominala"; fi
  [ -n "$MOTIVO" ] && return 0
  case "$c" in
    /) MOTIVO="e' il disco intero" ;;
    /run/media/*/*/*|/var/home/*/*) ;;
    /var/home|/var/home/*) MOTIVO="e' la cartella di un utente intero: scegline una dentro" ;;      # Fedora Silverblue e simili
    /bin|/bin/*|/boot|/boot/*|/dev|/dev/*|/etc|/etc/*|/lib|/lib/*|/lib32|/lib32/*|/lib64|/lib64/*|/proc|/proc/*|/root|/root/*|/run|/run/*|/sbin|/sbin/*|/sys|/sys/*|/usr|/usr/*|/var|/var/*|/opt|/opt/*|/snap|/snap/*|/nix|/nix/*)
      MOTIVO="e' una cartella di sistema" ;;
    /private/tmp/*) ;;
    /system|/system/*|/library|/library/*|/applications|/applications/*|/private|/private/*|/cores|/cores/*)
      if [ "$SISTEMA" = Darwin ]; then MOTIVO="e' una cartella di sistema"; fi ;;
    /mnt/?/[Ww][Ii][Nn][Dd][Oo][Ww][Ss]|/mnt/?/[Ww][Ii][Nn][Dd][Oo][Ww][Ss]/*|/mnt/?/[Pp]rogram*|/mnt/?/*/[Aa]pp[Dd]ata|/mnt/?/*/[Aa]pp[Dd]ata/*)
      MOTIVO="e' una cartella di sistema di Windows" ;;
    /mnt/?/[Uu]sers/*/*) ;;
    /mnt/?/[Uu]sers|/mnt/?/[Uu]sers/*) MOTIVO="e' la cartella di un utente intero: scegline una dentro" ;;
    /home/*/*|/users/*/*|/media/*/*|/volumes/*/*) ;;
    /home|/home/*|/users|/users/*) MOTIVO="e' la cartella di un utente intero: scegline una dentro" ;;
    /media|/media/*|/mnt|/volumes|/volumes/*) MOTIVO="e' un disco intero: scegli una cartella dentro" ;;
  esac
  if [ -z "$MOTIVO" ] && [ -n "${HOME:-}" ] && [ -d "$HOME" ] && sopra "$d" "$(cd "$HOME" && pwd -P)"; then MOTIVO="e' la tua cartella utente intera: scegline una dentro"; fi
  if [ -z "$MOTIVO" ] && [ "$SISTEMA" = Darwin ]; then
    case "$c" in /users/*)
      r=${c#/users/}; r=${r#*/}
      case "$r" in "library/mobile documents/"?*|library/cloudstorage/?*) ;; library|library/*) MOTIVO="contiene dati delle applicazioni e password" ;; esac ;;
    esac
  fi
  if [ -z "$MOTIVO" ]; then case "$c" in */.*) MOTIVO="sta in una cartella nascosta (comincia col punto): li' ci sono chiavi e impostazioni" ;; esac; fi
  if [ -z "$MOTIVO" ]; then
    if sopra "$d" "$QUI"; then MOTIVO="contiene questo progetto, con le sue chiavi (segreti)"
    elif sopra "$QUI" "$d"; then MOTIVO="sta dentro questo progetto: progetti/ si legge gia', segreti/ non si collega mai"; fi
  fi
  if [ -z "$MOTIVO" ]; then
    for x in .ssh .gnupg .aws .kube .docker; do
      if [ -e "$d/$x" ]; then MOTIVO="contiene $x, cioe' chiavi di accesso"; break; fi
    done
  fi
  if [ -z "$MOTIVO" ]; then
    x=$(df -P "$d" 2>/dev/null | sed -n '2s/^.*[0-9]%[[:space:]]*//p')
    if [ "$x" = "$d" ]; then MOTIVO="e' un disco intero: scegli una cartella dentro"; fi
  fi
  [ -n "$MOTIVO" ]
}
nome_buono() { case "$1" in ''|-*|*[!A-Za-z0-9_-]*) return 1 ;; esac; [ "${#1}" -le 40 ]; }
percorso_di() { [ -f "$ELENCO" ] && tr -d '\r' <"$ELENCO" | while IFS="$TAB" read -r n p; do if [ "$n" = "$1" ]; then printf '%s\n' "$p"; break; fi; done; }
yaml() { printf '%s' "$1" | sed "s/'/''/g; s/\\\$/\$\$/g"; }      # apici per YAML, $ doppio per compose

genera_cartelle() {       # rifa' il file aggiuntivo dalle sole cartelle che ora ci sono. Le legge solo «studio», senza rete ne' segreti: mai la dashboard
  local n p v righe="" ap="'"
  if [ -f "$ELENCO" ]; then
    while IFS="$TAB" read -r n p || [ -n "$n" ]; do
      p=${p%"$(printf '\r')"}
      [ -n "$n" ] || continue
      if ! nome_buono "$n" || [ -z "$p" ]; then avviso "riga non valida in $ELENCO, saltata."; continue; fi
      if [ ! -d "$p" ]; then avviso "la cartella «$n» adesso non c'e' (disco staccato?): accendo senza. $p"; continue; fi
      v=$(cd "$p" 2>/dev/null && pwd -P) || { avviso "la cartella «$n» non si puo' aprire: accendo senza. $p"; continue; }
      if [ "$v" != "$p" ]; then avviso "la cartella «$n» ora porta in un altro posto: accendo senza. Toglila e aggiungila di nuovo. $p"; continue; fi
      if vietata "$v"; then avviso "la cartella «$n» non si puo' collegare: $MOTIVO. $p"; continue; fi
      righe="$righe      - type: bind
        source: $ap$(yaml "$p")$ap
        target: /cartelle/$n
        read_only: true
        bind: { create_host_path: false }
"
    done <"$ELENCO"
  fi
  scrivi_extra "$EXTRA_STUDIO" studio "$righe"
}
scrivi_extra() {
  if [ -z "$3" ]; then rm -f "$1"; return 0; fi
  printf '# Scritto da avvia a ogni accensione: non modificarlo. Le cartelle si scelgono con «avvia cartelle».\nservices:\n  %s:\n    volumes:\n%s' "$2" "$3" >"$1.part" || errore "non riesco a scrivere $1."
  mv -f "$1.part" "$1" || errore "non riesco a scrivere $1."
  mio "$1"
}
cartelle_elenca() {
  local n p x
  if [ ! -s "$ELENCO" ]; then dice "Nessuna cartella del PC collegata. Per aggiungerne una: bash avvia.sh cartelle aggiungi"; return 0; fi
  dice "Cartelle del PC che il progetto puo' leggere (mai modificare):"
  tr -d '\r' <"$ELENCO" | while IFS="$TAB" read -r n p; do
    [ -n "$n" ] || continue
    x=""; [ -d "$p" ] || x="   [adesso non c'e']"
    dice "  $n  =  $p$x"
  done
}
cartelle_aggiungi() {
  local p="${1:-}" n="${2:-}" v base i ap="'"
  if [ -z "$p" ]; then
    printf 'Trascina qui la cartella (o scrivi il percorso) e premi Invio: '
    read -r p || p=""
    if [ ! -d "$p" ]; then          # il terminale, trascinando, mette apici o barre davanti agli spazi
      case "$p" in
        "$ap"*"$ap") p=${p#"$ap"}; p=${p%"$ap"} ;;
        \"*\") p=${p#\"}; p=${p%\"} ;;
        *) p=$(printf '%s' "$p" | sed 's/\\\(.\)/\1/g') ;;
      esac
    fi
  fi
  [ -n "$p" ] || errore "nessuna cartella indicata."
  # shellcheck disable=SC2088
  case "$p" in "~") p=$HOME ;; "~/"*) p=$HOME/${p#"~/"} ;; /*) ;; *) p=$DA_DOVE/$p ;; esac
  [ -d "$p" ] || errore "la cartella non c'e': $p"
  v=$(cd "$p" 2>/dev/null && pwd -P && printf x) || errore "la cartella non si puo' aprire: $p"
  v=${v%x}; v=${v%?}                # con la x un a capo in fondo al nome non sparisce
  if vietata "$v"; then errore "questa cartella non si puo' collegare: $MOTIVO.
  $v"; fi
  if [ -f "$ELENCO" ] && tr -d '\r' <"$ELENCO" | cut -f2- | grep -Fxq -- "$v"; then dice "C'e' gia': $v"; return 0; fi
  if [ -n "$n" ]; then
    nome_buono "$n" || errore "nome non valido: solo lettere senza accento, numeri, - e _ (massimo 40)."
    [ -z "$(percorso_di "$n")" ] || errore "il nome «$n» e' gia' usato."
  else
    base=$(printf '%s' "${v##*/}" | tr -cs 'A-Za-z0-9_-' '_' | sed 's/^[_-]*//; s/_*$//' | cut -c1-36)
    [ -n "$base" ] || base=cartella
    n=$base; i=2
    while [ -n "$(percorso_di "$n")" ]; do n=${base}_$i; i=$((i + 1)); done
  fi
  dice "Il progetto potra' LEGGERE, senza modificarlo, tutto quello che c'e' in questa cartella e nelle sue sottocartelle:"
  dice "  $v"
  dice "Dentro il progetto si chiamera' $n. I file si prendono con: bash avvia.sh esegui studio cartelle copia"
  conferma "Va bene?" || errore "annullato, niente cambiato."
  if [ -s "$ELENCO" ] && [ -n "$(tail -c 1 "$ELENCO")" ]; then printf '\n' >>"$ELENCO"; fi
  printf '%s\t%s\n' "$n" "$v" >>"$ELENCO" || errore "non riesco a scrivere $ELENCO."
  mio "$ELENCO"
  genera_cartelle
  dice "Aggiunta. Rilancia «bash avvia.sh»: controlla che si legga."
}
cartelle_togli() {
  local n="${1:-}"
  nome_buono "$n" || errore "scrivi il nome da togliere, come appare in «bash avvia.sh cartelle»."
  [ -n "$(percorso_di "$n")" ] || errore "«$n» non e' nell'elenco."
  grep -v "^$n$TAB" "$ELENCO" >"$ELENCO.part"
  mv -f "$ELENCO.part" "$ELENCO" || errore "non riesco a scrivere $ELENCO."
  mio "$ELENCO"
  genera_cartelle
  dice "Tolta dall'elenco; la cartella e i suoi file restano dove sono."
}

# --- accesso, accensione
accesso_file() { if [ -f segreti_pannello/pannello.json ]; then printf segreti_pannello/pannello.json; else printf segreti/pannello.json; fi; }      # quello di una versione precedente si sposta da solo all'accensione
ha() { grep -q "\"$1\"" "$(accesso_file)" 2>/dev/null; }
terminale() { if [ ! -t 0 ] || [ ! -t 1 ]; then errore "per scegliere password o codice della dashboard serve un terminale: lancia «bash avvia.sh» da un terminale, li' si scelgono."; fi; }
fai_password() { terminale; docker compose -f compose.accesso.yml run --rm accesso /strumenti/password_pannello.py || errore "password non scelta. Rilancia quando vuoi."; }
fai_codice() {
  terminale
  docker compose -f compose.accesso.yml run --rm accesso /strumenti/codice_pannello.py || errore "codice a 6 cifre non impostato. Rilancia quando vuoi."
  printf '\033[2J\033[3J\033[H'     # via la chiave dallo schermo
  dice "Codice a 6 cifre impostato."
}
accesso() {
  local f; f=$(accesso_file)
  if [ -f "$f" ] && [ ! -r "$f" ]; then errore "$f non e' leggibile dal tuo utente."; fi
  if ! ha impronta; then
    dice ""; dice "Scegli nome e password della dashboard."; fai_password
    if ! ha totp; then
      dice ""; dice "Consigliato, non obbligatorio: anche un codice a 6 cifre dal telefono (app come Google Authenticator o Aegis)."
      dice "Si puo' mettere e togliere quando vuoi dalla pagina Account. Per farne a meno premi Invio."
      if conferma "Lo metti adesso?"; then fai_codice; fi
    fi
  elif ! ha totp && ! ha senza_codice; then      # accesso lasciato a meta': cosi' non entra nessuno
    dice ""; dice "L'accesso e' rimasto a meta': manca il codice a 6 cifre. Mettilo ora, oppure fermati (Ctrl+C) e lancia «bash avvia.sh password» per entrare con la sola password."; fai_codice
  fi
}
piano() {                 # gli abbonamenti: stessi passi, cambiano le parole e il comando per entrare
  PIANO=$1; ACCESO=segreti_$1/acceso
  case "$1" in
    claude) P_NOME=Claude; P_PROGRAMMA="Claude Code"; P_SCARICA="350 MB dal sito di Anthropic"; P_CONTO="col conto del tuo abbonamento Claude"; P_COMANDO=claude; P_ENTRA="auth login"; P_ESCI="auth logout"; P_CASA=segreti_claude/claude ;;
    gemini) P_NOME=Gemini; P_PROGRAMMA="Antigravity CLI"; P_SCARICA="130 MB dal sito di Google"; P_CONTO="col tuo conto Google"; P_COMANDO=agy; P_ENTRA="login --no-browser"; P_ESCI="logout"; P_CASA=segreti_gemini/.gemini ;;
    codex)  P_NOME=ChatGPT; P_PROGRAMMA="Codex CLI"; P_SCARICA="130 MB dalle versioni ufficiali di OpenAI su GitHub"; P_CONTO="col tuo conto ChatGPT"; P_COMANDO=codex; P_ENTRA="login --device-auth"; P_ESCI="logout"; P_CASA=segreti_codex/.codex ;;
  esac
}
piano_entra() {           # l'accesso lo chiede e lo tiene il programma originale, da questo terminale: ne' la dashboard ne' questo comando lo vedono
  piano "$1"
  controlla_docker || errore "$MOTIVO"
  if [ ! -t 0 ] || [ ! -t 1 ]; then errore "per entrare nel tuo abbonamento serve un terminale: lancia li' «bash avvia.sh $PIANO»."; fi
  prepara
  if [ "$PIANO" = gemini ]; then dice "Prima di entrare: con l'abbonamento Google puo' usare testi e risposte per migliorare i suoi prodotti, e delle persone possono leggerli. Se alla fine chiede quale piano, scrivi il suo numero."; fi
  dice "Preparo $P_PROGRAMMA (la prima volta scarica circa $P_SCARICA)..."
  c_pannello --profile "$PIANO" build "$PIANO" || errore "costruzione non riuscita: leggi le righe qui sopra. Spesso e' la connessione: riprova."
  if [ "$PIANO" = codex ]; then      # un solo posto usa l'accesso: mentre si entra, il contenitore di ChatGPT e' spento
    c_pannello --profile codex rm -sf codex || errore "il contenitore di ChatGPT non si spegne: leggi le righe qui sopra."
    dice "Prima di entrare: in ChatGPT, impostazioni di sicurezza, accendi l'accesso con codice del dispositivo. OpenAI consiglia una chiave API per i lavori automatici: questo collegamento e' solo per uso tuo, mai per offrire un servizio ad altri."
  fi
  dice ""; dice "Apri l'indirizzo che compare, entra $P_CONTO e autorizza. Se ti da' un codice, incollalo qui."
  # shellcheck disable=SC2086
  c_pannello --profile "$PIANO" run --rm --entrypoint "$P_COMANDO" "$PIANO" $P_ENTRA || errore "accesso non riuscito. Rilancia quando vuoi: bash avvia.sh $PIANO"
  : >"$ACCESO" || errore "non riesco a scrivere in segreti_$PIANO."
  mio "$ACCESO"
  c_pannello up -d --no-build "$PIANO" || errore "accesso fatto, ma il contenitore di $P_NOME non si accende: leggi le righe qui sopra."
  dice ""; dice "Fatto. Entro un minuto la pagina Collegamenti dice se l'abbonamento e' collegato."
  dice "Se la dashboard era gia' accesa da prima di questa versione, rilancia anche: bash avvia.sh"
}
piano_esci() {
  piano "$1"
  controlla_docker || errore "$MOTIVO"
  if [ ! -e "$ACCESO" ] && [ ! -d "$P_CASA" ]; then dice "L'abbonamento $P_NOME non e' collegato: niente da fare."; return 0; fi
  if [ "$PIANO" = codex ]; then c_pannello --profile codex rm -sf codex || errore "il contenitore di ChatGPT non si spegne: leggi le righe qui sopra."; fi
  # shellcheck disable=SC2086
  c_pannello --profile "$PIANO" run --rm --entrypoint "$P_COMANDO" "$PIANO" $P_ESCI || errore "non riesco a uscire: leggi le righe qui sopra. L'accesso e' ancora in segreti_$PIANO."
  c_pannello --profile "$PIANO" rm -sf "$PIANO" || errore "accesso tolto, ma il contenitore di $P_NOME non si spegne: leggi le righe qui sopra."
  rm -f "$ACCESO" "coda/$PIANO/stato.json" || errore "accesso tolto, ma non riesco a cancellare $ACCESO."
  dice "Abbonamento $P_NOME scollegato da questo PC."
}
canale_telegram() {       # post gia' mandati ma canale non indicato in .env: si chiede prima di accendere
  [ -f uscite/telegram_fatti.json ] || return 0
  if [ -n "${TG_CANALE:-}" ] || [ -n "$(valore_env TG_CANALE)" ]; then return 0; fi
  avviso "in .env manca TG_CANALE (@nome del canale o il suo numero): finche' manca, i post su Telegram non partono e quelli gia' usciti non si tolgono da qui."
  [ -t 0 ] || return 0
  conferma "Meglio aggiungerlo prima. Accendo lo stesso?" || errore "non ho acceso niente. Aggiungi TG_CANALE= in .env e rilancia."
}
lavora() { grep -q '"stato": "in_corso"' coda/esiti/registro.json 2>/dev/null && [ -n "$(c_pannello ps -q --status running operaio 2>/dev/null)" ]; }
non_interrompere() { if lavora; then conferma "La dashboard sta montando o caricando un video: andando avanti puo' interrompersi a meta'." || errore "lascio finire. Riprova dopo."; fi; }
indirizzo() {             # quello davvero pubblicato; prima 127.0.0.1
  local i p u
  i=$(c_pannello ps -q pannello 2>/dev/null); [ -n "$i" ] || return 1
  p=$(docker port "$i" 8000 2>/dev/null | sort | grep -E '^(127\.|\[::1\])' | head -n 1)
  [ -n "$p" ] || return 1
  # su Mac senza Docker Desktop il motore sta in una macchina virtuale, che riporta la porta qui dopo qualche secondo e di solito su 127.0.0.1
  if [ "$SISTEMA" = Darwin ] && [ "$MOTORE" = si ]; then
    for i in 1 2 3 4 5 6 7 8 9 10; do
      for u in "127.0.0.1:${p##*:}" "[::1]:${p##*:}"; do
        if curl -gfs -m 3 -o /dev/null "http://$u/robots.txt"; then printf 'http://%s' "$u"; return 0; fi
      done
      sleep 2
    done
    return 1
  fi
  printf 'http://%s' "$p"
}
apri() {
  [ -n "${STUDIO_SENZA_BROWSER:-}" ] && return 0
  if [ "$SISTEMA" = Darwin ]; then open "$1"
  elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null 2>&1; then xdg-open "$1" >/dev/null 2>&1 &
  fi
}
accendi() {
  local i u x
  controlla_docker || errore "$MOTIVO"
  prepara
  canale_telegram
  genera_cartelle
  non_interrompere
  dice "Costruisco (la prima volta scarica circa 1,5 GB e ci mette diversi minuti)..."
  c_studio build studio || errore "costruzione non riuscita: leggi le righe qui sopra. Spesso e' la connessione: riprova."
  c_pannello build pannello || errore "costruzione della dashboard non riuscita: leggi le righe qui sopra."
  for x in $PIANI; do if [ -e "segreti_$x/acceso" ]; then piano "$x"; c_pannello build "$x" || errore "costruzione di $P_PROGRAMMA non riuscita: leggi le righe qui sopra."; fi; done
  accesso
  c_pannello up -d --no-build || errore "non si accende: leggi le righe qui sopra.
  «port is already allocated»: la porta e' occupata da un altro programma.
  «mounts denied» (Mac): Docker Desktop, Settings, Resources, File sharing, aggiungi la cartella."
  i=0
  until c_pannello exec -T pannello python -c "
import urllib.request as u
try: u.urlopen('http://[::1]:8000/robots.txt', timeout=3)
except OSError: u.urlopen('http://127.0.0.1:8000/robots.txt', timeout=3)" >/dev/null 2>&1; do
    i=$((i + 1))
    [ "$i" -lt 30 ] || errore "accesa ma non risponde. Guarda: docker compose -f compose.pannello.yml logs"
    sleep 1
  done
  if [ -f "$EXTRA_STUDIO" ]; then
    c_studio run --rm -T --entrypoint python studio -c "
import os
for n in sorted(os.listdir('/cartelle')):
    try:
        print('  cartella ' + n + ': si legge,', len(os.listdir('/cartelle/' + n)), 'elementi')
    except OSError:
        print('  ATTENZIONE cartella ' + n + ': NON si legge, controlla i permessi')" || avviso "non riesco a controllare le cartelle collegate."
  fi
  u=$(indirizzo) || errore "accesa, ma Docker non ha aperto la porta su questo computer: la dashboard non si raggiunge."
  dice ""
  dice "Dashboard accesa: $u"
  apri "$u"
}
prova() {
  local guai=0 x
  dice "Solo controlli: non creo, non cambio e non accendo niente."
  if controlla_docker; then dice "  ok   Docker acceso, Compose $(docker compose version --short 2>/dev/null)"; else dice "  NO   $MOTIVO"; guai=1; fi
  for x in compose.yml compose.pannello.yml compose.accesso.yml compose.linux.yml Dockerfile app pannello claude gemini codex strumenti; do [ -e "$x" ] || { dice "  NO   manca $x: la copia del progetto e' incompleta"; guai=1; }; done
  for x in $CARTELLE $CHIUSE; do
    if [ ! -d "$x" ]; then dice "  --   $x non c'e' ancora: la crea l'accensione"
    elif [ ! -w "$x" ]; then dice "  NO   $x: non ci puoi scrivere"; guai=1; fi
  done
  if [ -r .env ] && utente_altrui; then dice "  NO   $MOTIVO"; guai=1
  elif [ -f .env ]; then dice "  ok   .env c'e'"; else dice "  --   .env non c'e' ancora: lo crea l'accensione"; fi
  if ! ha impronta; then dice "  --   password da scegliere alla prima accensione"
  elif ha totp; then dice "  ok   password e codice a 6 cifre scelti"
  elif ha senza_codice; then dice "  ok   password scelta (codice a 6 cifre non attivo: e' facoltativo)"
  else dice "  --   accesso a meta': manca il codice a 6 cifre, lo chiede l'accensione"; fi
  cartelle_elenca
  if [ "$guai" = 0 ]; then dice "Tutto a posto."; else dice "Qualcosa va sistemato."; fi
  return "$guai"
}

case "$SISTEMA" in MINGW*|MSYS*|CYGWIN*) errore "su Windows usa avvia.ps1 (vedi INSTALLA.md)." ;; esac
chi_sono
case "${1:-avvia}" in
  avvia) accendi ;;
  prova) prova ;;
  stato)
    controlla_docker || errore "$MOTIVO"
    c_pannello ps
    x=$(indirizzo) && dice "Dashboard: $x"
    cartelle_elenca ;;
  ferma)
    controlla_docker || errore "$MOTIVO"
    non_interrompere
    c_pannello stop || errore "non si spegne: leggi le righe qui sopra."
    dice "Spenta. Video, password e impostazioni restano. Per riaccendere: bash avvia.sh" ;;
  password|codice)
    controlla_docker || errore "$MOTIVO"
    [ -d segreti ] || errore "prima lancia: bash avvia.sh"
    crea_cartella segreti_pannello 700
    if [ "$1" = password ]; then fai_password; else fai_codice; fi ;;
  claude|gemini|codex)
    case "${2:-}" in
      "") piano_entra "$1" ;;
      esci) piano_esci "$1" ;;
      *) errore "si usa: bash avvia.sh $1 [esci]" ;;
    esac ;;
  cartelle)
    case "${2:-}" in
      "") cartelle_elenca ;;
      aggiungi) cartelle_aggiungi "${3:-}" "${4:-}" ;;
      togli) cartelle_togli "${3:-}" ;;
      *) errore "si usa: bash avvia.sh cartelle [aggiungi [percorso] [nome] | togli nome]" ;;
    esac ;;
  esegui)
    shift
    [ $# -gt 0 ] || errore "si usa: bash avvia.sh esegui studio monta mio_video"
    controlla_docker || errore "$MOTIVO"
    prepara
    genera_cartelle
    c_studio run --rm "$@" ;;
  *) sed -n '2,12s/^# \{0,1\}//p' "$QUI/${0##*/}"; exit 2 ;;
esac
