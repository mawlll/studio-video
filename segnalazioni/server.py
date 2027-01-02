"""Raccoglie le segnalazioni di Studio Video («Segnala un problema»): un testo per richiesta, un file per testo. Solo libreria standard.
Quello che arriva lo scrive chiunque: si salva e basta, non si interpreta mai. Nessun indirizzo IP si legge ne' si scrive, quindi i limiti di frequenza sono per tutti insieme.
"""
import http.client
import json
import os
import secrets
import socket
import threading
import time
import unicodedata
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CARTELLA = Path(os.environ.get("SEGNALAZIONI", "/var/segnalazioni"))
MASSIMO = 32 * 1024
TESTA = 16 * 1024  # header tutti insieme: la libreria ne terrebbe 6 MB per connessione, e con 20 finisce la memoria
AL_MINUTO = 10  # richieste di invio, di tutti insieme
AL_GIORNO = 100  # un giorno di spazzatura non deve occupare tutto
QUANTE = 2000
BYTE = 20 * 1024 * 1024
GIORNI = 180
INSIEME = 20  # connessioni aperte
SECONDI, SECONDI_IN_TUTTO = 10, 20  # per un pezzo, e per tutta la connessione: chi manda un byte alla volta viene chiuso
LETTERE = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # senza quelle che si confondono dettandole
STRADE = {"/segnala": "POST", "/salute": "GET"}
HEADER = (("Strict-Transport-Security", "max-age=31536000; includeSubDomains"), ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"),
          ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "same-origin"),
          ("Permissions-Policy", "camera=(), geolocation=(), microphone=(), payment=(), usb=()"), ("Cache-Control", "no-store"))
# l'avviso a chi mantiene il programma: facoltativo, solo se ci sono il token di un bot e la chat
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT", "")
TELEGRAM = os.environ.get("TELEGRAM_API", "https://api.telegram.org")
AVVISI_ORA = 10
BLOCCO = threading.Lock()
avvisati, colpi = [], []


def pulito(testo):
    """Senza caratteri di controllo, segni invisibili ne' segni che cambiano verso alla scrittura."""
    testo = testo.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(c for c in testo if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Zl", "Zp"))


def troppe():
    with BLOCCO:
        ora = time.monotonic()
        colpi[:] = [q for q in colpi if ora - q < 60]
        if len(colpi) >= AL_MINUTO:
            return True
        colpi.append(ora)
        return False


def pota():
    """Toglie quelle piu' vecchie di GIORNI e i resti di una scrittura interrotta; vero se c'e' posto per un'altra."""
    ora, quante, oggi, byte = time.time(), 0, 0, 0
    for f in CARTELLA.iterdir():
        s = f.stat()
        eta = ora - s.st_mtime
        if eta > GIORNI * 86400 or (f.name.startswith(".") and eta > 3600):
            f.unlink(missing_ok=True)
        else:
            quante, oggi, byte = quante + 1, oggi + (eta < 86400), byte + s.st_size
    return quante < QUANTE and oggi < AL_GIORNO and byte < BYTE


def ogni_giorno():
    while True:
        try:
            with BLOCCO:
                pota()
        except OSError as e:
            print(f"ERRORE: pulizia non riuscita: {type(e).__name__}", flush=True)
        time.sleep(86400)


def salva(testo):
    """Il numero della segnalazione, o None se non c'e' piu' posto."""
    with BLOCCO:
        if not pota():
            print("ERRORE: segnalazione rifiutata, non c'e' piu' posto", flush=True)
            return None
        numero = "".join(secrets.choice(LETTERE) for _ in range(6))
        nome = time.strftime("%Y-%m-%d_%H%M%S", time.gmtime()) + f"_{numero}"
        provvisorio = CARTELLA / f".{nome}"
        try:
            with open(provvisorio, "x", encoding="utf-8") as f:
                f.write(testo + "\n")
            provvisorio.rename(CARTELLA / f"{nome}.txt")
        except OSError:
            provvisorio.unlink(missing_ok=True)
            raise
        return numero


def avvisa(numero):
    """Solo il numero, mai il testo: quello che scrive chiunque non esce da qui. L'indirizzo contiene il token, quindi di un errore si scrive solo il tipo."""
    ora = time.time()
    with BLOCCO:
        avvisati[:] = [q for q in avvisati if ora - q < 3600]
        if not (TOKEN and CHAT) or len(avvisati) >= AVVISI_ORA:
            return
        avvisati.append(ora)
    dati = json.dumps({"chat_id": CHAT, "text": f"Studio Video: nuova segnalazione {numero}"}).encode()
    try:
        richiesta = urllib.request.Request(f"{TELEGRAM}/bot{TOKEN}/sendMessage", dati, {"Content-Type": "application/json"})
        urllib.request.urlopen(richiesta, timeout=15).close()
    except Exception as e:  # noqa: BLE001 - l'avviso non deve mai far perdere una segnalazione
        print(f"ERRORE: avviso non partito: {type(e).__name__}", flush=True)


def chiudi(presa):
    try:
        presa.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


class Corta:
    """Le righe dei header, fino a TESTA byte in tutto; oltre, la libreria risponde 431."""

    def __init__(self, sotto):
        self.sotto, self.resta = sotto, TESTA

    def readline(self, quanto=-1):
        riga = self.sotto.readline(min(quanto, self.resta + 1) if quanto >= 0 else self.resta + 1)
        self.resta -= len(riga)
        if self.resta < 0:
            raise http.client.LineTooLong("header")
        return riga


class Chi(BaseHTTPRequestHandler):
    timeout = SECONDI
    server_version = "segnalazioni"
    sys_version = ""

    def version_string(self):
        return self.server_version

    def handle(self):
        scade = threading.Timer(SECONDI_IN_TUTTO, chiudi, (self.connection,))
        scade.daemon = True
        scade.start()
        try:
            super().handle()
        finally:
            scade.cancel()

    def parse_request(self):
        sotto, self.rfile = self.rfile, Corta(self.rfile)
        try:
            bene = super().parse_request()
        finally:
            self.rfile = sotto
        if bene and self.request_version == "HTTP/0.9":  # «GET /salute» senza versione: partirebbe senza header
            self.request_version = "HTTP/1.0"
        return bene

    def end_headers(self):
        """Di qui passa ogni risposta, anche quelle di errore della libreria."""
        for nome, valore in HEADER:
            self.send_header(nome, valore)
        super().end_headers()

    def rispondi(self, codice, _header=(), **cosa):
        corpo = json.dumps(cosa or ({"errore": codice} if codice >= 400 else {})).encode()
        self.send_response(codice)
        for nome, valore in _header:
            self.send_header(nome, valore)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def send_error(self, code, message=None, explain=None):
        """Al posto della pagina della libreria, che ripete quello che ha ricevuto."""
        self.close_connection = True
        if self.request_version == "HTTP/0.9":  # riga malformata: senza questo non partirebbe nessun header
            self.request_version = "HTTP/1.0"
        if code == 501:  # metodo che non esiste qui
            return self.non_cosi()
        self.rispondi(code)

    def non_cosi(self):
        metodo = STRADE.get(getattr(self, "path", "").partition("?")[0])
        self.close_connection = True
        self.rispondi(405, (("Allow", metodo),)) if metodo else self.rispondi(404)

    do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = non_cosi

    def do_GET(self):
        if self.headers.get("CF-Ray"):  # la salute si guarda solo dal server, non dalla strada pubblica
            return self.rispondi(404)
        if self.path != "/salute":
            return self.non_cosi()
        # pieno o non leggibile = container «unhealthy»: qualcuno se ne accorge
        try:
            with BLOCCO:
                bene = pota()
        except OSError:
            bene = False
        self.rispondi(200 if bene else 503)

    def do_POST(self):
        if self.path != "/segnala":
            return self.non_cosi()
        quanto = self.headers.get("Content-Length", "")
        if not (quanto.isascii() and quanto.isdigit() and len(quanto) < 10) or not int(quanto):
            return self.rispondi(400)
        if int(quanto) > MASSIMO:
            return self.rispondi(413)
        if troppe():
            return self.rispondi(429, (("Retry-After", "60"),))
        corpo = self.rfile.read(int(quanto))
        try:
            testo = pulito(corpo.decode("utf-8")).strip()
        except UnicodeDecodeError:
            return self.rispondi(400)
        if len(corpo) != int(quanto) or not testo.startswith("Studio Video"):
            return self.rispondi(400)
        try:
            numero = salva(testo)
        except OSError as e:
            print(f"ERRORE: segnalazione non salvata: {type(e).__name__} {e.errno}", flush=True)
            numero = None
        if numero is None:
            return self.rispondi(503)
        print(f"segnalazione {numero}, {len(testo)} caratteri", flush=True)
        threading.Thread(target=avvisa, args=(numero,), daemon=True).start()
        self.rispondi(200, numero=numero)

    def log_message(self, *_):
        pass


class Servente(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *a):
        self.posti = threading.Semaphore(INSIEME)
        super().__init__(*a)

    def process_request(self, richiesta, chi):
        if not self.posti.acquire(blocking=False):
            return self.shutdown_request(richiesta)
        super().process_request(richiesta, chi)

    def process_request_thread(self, richiesta, chi):
        try:
            super().process_request_thread(richiesta, chi)
        finally:
            self.posti.release()

    def handle_error(self, *_):
        """La libreria scriverebbe l'indirizzo di chi ha chiamato: qui solo che e' successo."""
        print("connessione chiusa per un errore", flush=True)


if __name__ == "__main__":
    threading.Thread(target=ogni_giorno, daemon=True).start()
    Servente(("0.0.0.0", 8080), Chi).serve_forever()
