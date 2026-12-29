#!/usr/bin/env bash
# Registra lo schermo principale nel progetto (Mac: avfoundation; Linux: X11), senza audio. Sul PC, fuori dal container; serve ffmpeg.
#   bash strumenti/registra_pc.sh demo passo1 30
#   bash strumenti/registra_pc.sh demo passo1 30 --finestra "titolo esatto"     solo quella finestra (Linux X11, serve xwininfo)
# Parte solo dopo un Invio dal terminale: mai di nascosto. Ctrl+C ferma prima.
set -u
errore() { printf 'ERRORE: %s\n' "$*" >&2; exit 1; }
nome() { case "$1" in ''|[!a-z0-9]*|*[!a-z0-9_-]*) return 1 ;; esac; }
LC_ALL=C; export LC_ALL
progetto=${1:-}; passo=${2:-}; secondi=${3:-30}; finestra=""
if ! nome "$progetto" || ! nome "$passo"; then errore 'si usa: bash strumenti/registra_pc.sh progetto nome [secondi] [--finestra "titolo"]  (nomi: a-z 0-9 _ -)'; fi
case "$secondi" in ''|0*|*[!0-9]*|?????*) errore "secondi: un numero da 1 a 1800" ;; esac
[ "$secondi" -le 1800 ] || errore "secondi: un numero da 1 a 1800"
if [ $# -gt 3 ]; then
  if [ "$4" != --finestra ] || [ -z "${5:-}" ]; then errore 'dopo i secondi si puo'"'"' mettere solo: --finestra "titolo"'; fi
  finestra=$5
fi
dir=$(cd "$(dirname "$0")/.." && pwd -P)/progetti/$progetto
[ -d "$dir" ] || errore "progetto mancante: $progetto"
file=$dir/$passo.mp4
[ ! -e "$file" ] || errore "esiste gia': $file"
command -v ffmpeg >/dev/null 2>&1 || errore "ffmpeg non trovato. Mac: brew install ffmpeg   Linux: sudo apt install ffmpeg"
cosa="lo schermo principale INTERO"
case "$(uname -s)" in
  Darwin)
    [ -z "$finestra" ] || errore "sul Mac si registra solo lo schermo intero; per una finestra usa Cmd+Maiusc+5 e copia il file in progetti/$progetto/"
    n=$(ffmpeg -hide_banner -f avfoundation -list_devices true -i "" 2>&1 | sed -n 's/.*\[\([0-9][0-9]*\)\] Capture screen 0.*/\1/p' | head -n 1)
    [ -n "$n" ] || errore "schermo non trovato: Impostazioni di Sistema, Privacy e sicurezza, Registrazione schermo, accendi il Terminale; poi chiudilo e riaprilo."
    set -- -f avfoundation -capture_cursor 1 -pixel_format uyvy422 -framerate 30 -i "$n:none" ;;
  Linux)
    if [ "${XDG_SESSION_TYPE:-}" = wayland ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
      errore "questa sessione usa Wayland, che non lascia registrare lo schermo a questo comando: non supportato.
  Usa il registratore del sistema (GNOME: Ctrl+Alt+Maiusc+R) oppure OBS e copia il video in progetti/$progetto/
  oppure, alla schermata di accesso, scegli la sessione «Xorg» / «X11»."
    fi
    [ -n "${DISPLAY:-}" ] || errore "nessuno schermo: lancialo dal terminale del desktop, non da remoto."
    if [ -n "$finestra" ]; then
      command -v xwininfo >/dev/null 2>&1 || errore "manca xwininfo (Debian e Ubuntu: sudo apt install x11-utils)"
      n=$(xwininfo -name "$finestra" 2>/dev/null | sed -n 's/^xwininfo: Window id: \(0x[0-9a-fA-F]*\) .*/\1/p')
      [ -n "$n" ] || errore "finestra non trovata: $finestra"
      cosa="la finestra «$finestra»"
      set -- -f x11grab -framerate 30 -window_id "$n" -i "$DISPLAY"
    else
      command -v xrandr >/dev/null 2>&1 || errore "manca xrandr (Debian e Ubuntu: sudo apt install x11-xserver-utils)"
      m=$(xrandr --query 2>/dev/null | sed -n '/ connected primary /p;/ connected [0-9]/p' | sort -t ' ' -k3,3r | sed -n '1s/.* \([0-9][0-9]*x[0-9][0-9]*\)+\([0-9][0-9]*\)+\([0-9][0-9]*\).*/\1 \2,\3/p')
      [ -n "$m" ] || errore "non riesco a leggere la misura dello schermo."
      set -- -f x11grab -framerate 30 -video_size "${m% *}" -i "$DISPLAY+${m#* }"
    fi ;;
  *) errore "su Windows usa strumenti/registra_pc.ps1" ;;
esac
[ -t 0 ] || errore "va lanciato da un terminale: la registrazione parte solo con un tuo Invio."
printf 'Sto per registrare %s per %s secondi (chiudi quello che non si deve vedere).\nInvio per cominciare, Ctrl+C per lasciar perdere: ' "$cosa" "$secondi"
read -r _ || errore "annullato."
printf 'REGISTRO...\n'
ffmpeg -v error -n -nostdin "$@" -t "$secondi" -vf 'crop=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p' -c:v libx264 -preset veryfast -crf 16 "$file" || errore "registrazione non riuscita (togliere $file se c'e')"
[ -s "$file" ] || errore "registrazione non riuscita (togliere $file se c'e')"
printf 'registrato: %s\n' "$file"
