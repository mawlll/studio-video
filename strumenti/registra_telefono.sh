#!/usr/bin/env bash
# Registra lo schermo di un telefono Android nel progetto (Mac e Linux), senza audio. Sul PC, fuori dal container; servono adb e scrcpy 3 o successivo.
#   bash strumenti/registra_telefono.sh demo passo1 30
#   bash strumenti/registra_telefono.sh demo passo1 30 --modello NOME_MODELLO     se i telefoni collegati sono piu' di uno
# Parte solo dopo un Invio dal terminale: mai di nascosto.
set -u
errore() { printf 'ERRORE: %s\n' "$*" >&2; exit 1; }
nome() { case "$1" in ''|[!a-z0-9]*|*[!a-z0-9_-]*) return 1 ;; esac; }
LC_ALL=C; export LC_ALL
progetto=${1:-}; passo=${2:-}; secondi=${3:-30}; modello=""
if ! nome "$progetto" || ! nome "$passo"; then errore 'si usa: bash strumenti/registra_telefono.sh progetto nome [secondi] [--modello MODELLO]  (nomi: a-z 0-9 _ -)'; fi
case "$secondi" in ''|0*|*[!0-9]*|?????*) errore "secondi: un numero da 1 a 1800" ;; esac
[ "$secondi" -le 1800 ] || errore "secondi: un numero da 1 a 1800"
if [ $# -gt 3 ]; then
  if [ "$4" != --modello ]; then errore "dopo i secondi si puo' mettere solo: --modello MODELLO"; fi
  modello=${5:-}
  case "$modello" in ''|*[!A-Za-z0-9_]*) errore "modello non valido: solo lettere, numeri e _" ;; esac
fi
dir=$(cd "$(dirname "$0")/.." && pwd -P)/progetti/$progetto
[ -d "$dir" ] || errore "progetto mancante: $progetto"
file=$dir/$passo.mp4
[ ! -e "$file" ] || errore "esiste gia': $file"
for x in adb scrcpy; do
  command -v "$x" >/dev/null 2>&1 || errore "$x non trovato. Mac: brew install scrcpy && brew install --cask android-platform-tools   Linux: pacchetti adb e scrcpy"
done
righe=$(adb devices -l | tr -d '\r' | grep -E '[[:space:]]device[[:space:]].*model:')
if [ -n "$modello" ]; then righe=$(printf '%s\n' "$righe" | grep -E "model:$modello( |\$)"); fi
[ -n "$righe" ] || errore "telefono ${modello:+$modello }non collegato. Attiva «Debug USB», collegalo e accetta il messaggio che appare sul telefono."
if [ "$(printf '%s\n' "$righe" | wc -l)" -gt 1 ]; then
  errore "piu' telefoni collegati: aggiungi --modello con uno di questi:
$(printf '%s\n' "$righe" | sed 's/.*model:\([^ ]*\).*/  \1/')"
fi
modello=$(printf '%s\n' "$righe" | sed 's/.*model:\([^ ]*\).*/\1/')
seriale=$(printf '%s\n' "$righe" | sed 's/[[:space:]][[:space:]]*device[[:space:]].*$//')
[ -t 0 ] || errore "va lanciato da un terminale: la registrazione parte solo con un tuo Invio."
printf 'Sto per registrare lo schermo del telefono %s per %s secondi (chiudi quello che non si deve vedere).\nInvio per cominciare, Ctrl+C per lasciar perdere: ' "$modello" "$secondi"
read -r _ || errore "annullato."
printf 'REGISTRO...\n'
scrcpy -s "$seriale" --no-window --no-audio --capture-orientation=@ --record "$file" --time-limit "$secondi" --max-fps 60 --video-bit-rate 16M </dev/null \
  || errore "registrazione non riuscita o interrotta (togliere $file se c'e')"
[ -s "$file" ] || errore "registrazione non riuscita o interrotta (togliere $file se c'e')"
printf 'registrato: %s\n' "$file"
