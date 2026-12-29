"""Registri ed errori gravi. Tre usi:
  prepara(servizio)      in ogni servizio: righe senza segreti in «docker logs» e su file nel volume, e un biglietto per ogni ERROR
  python avvisi.py       il contenitore che spedisce su Telegram: l'unico col token, nessuna porta. Muto finche' manca AVVISI_ID
Nel biglietto solo punto del codice e tipo d'errore, mai il testo. Chi e' lo dice la cartella: ogni servizio vede solo la sua, quindi nessuno puo'
scrivere a nome di un altro ne' consumargli il posto. Stessa firma una volta ogni 6 ore, al massimo 10 l'ora divisi fra i servizi, errori di rete
solo dal venticinquesimo in un'ora."""
import itertools, json, logging, logging.handlers, os, re, secrets, shutil, sys, threading, time, traceback, urllib.request
from pathlib import Path
from comune import Rotto, leggi_json, pulisci, scrivi_json

FIRMA, ORA, FILA, SOGLIA_RETE = 6 * 3600, 3600, 200, 25
SERVIZI = {"pannello": 3, "operaio": 4, "montatore": 2}    # messaggi l'ora. Il decimo e' solo per «accesso cambiato»: password o codice, se non sei stato tu
ACCESSO = "AccessoCambiato"
RETE = re.compile(r"Timeout|Connect|Network|gaierror|URLError|SSL|TransportError|ReadError|IncompleteRead|BadStatusLine|ProtocolError|ServerNotFound|BrokenPipe")
# chi scrive un biglietto non e' fidato: solo la forma vera di un punto del codice e di un nome d'errore, niente numeri lunghi (sarebbero un telefono)
DOVE = re.compile(r"([A-Za-z_]\w{0,40})\.<?([A-Za-z_]\w{0,60})>?:(\d{1,5})", re.A)
TIPO = re.compile(r"(?!.*\d{5})[A-Za-z_]\w{0,59}", re.A)
CASA = str(Path(__file__).resolve().parent) + os.sep
log = logging.getLogger("pannello")


def qui():
    """La cartella del PC da cui arriva questa coda, letta dal montaggio del contenitore: nessuno la dichiara, quindi una copia non puo' dire il falso.
    Vuota se non si capisce."""
    try:
        for x in Path("/proc/self/mountinfo").read_text("utf-8", "replace").splitlines():
            c = x.split(" ")
            if c[4] == os.environ.get("AVVISI", "") and c[3].endswith("/coda/avvisi"):
                return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), c[3]).encode("latin-1", "replace").decode("utf-8", "replace").removesuffix("/coda/avvisi")
    except (OSError, IndexError):
        pass
    return ""


def di_casa(scritta, vera):
    """AVVISI_CASA (C:\\cartella, /home/io/cartella) e' la cartella vera? Docker mostra lo stesso posto con un inizio suo (/run/desktop/mnt/host/c, /host_mnt)."""
    pulita = lambda x: re.sub(r"^[a-z]:", "", x.strip().strip('"').replace("\\", "/").rstrip("/").lower())
    a, b = pulita(scritta), pulita(vera)
    return len(a) > 1 and a.startswith("/") and re.fullmatch(r"(?:/run/desktop/mnt/host/[a-z]|/host_mnt(?:/[a-z])?|/mnt/[a-z])?" + re.escape(a), b) is not None


def copia():
    """Una copia di prova non avvisa nessuno."""
    return (os.environ.get("AVVISI_ERRORI", "").lower() in ("0", "false", "no", "off")
            or any(os.environ.get(k, "").startswith("/tmp") for k in ("CODA", "USCITE", "SICUREZZA_LOG", "ERRORI_LOG")))


def punto(r):
    """Dove e' nato l'errore: l'ultima riga nostra dell'eccezione. Senza eccezione, la riga che ha scritto nel registro."""
    dove = f"{r.module}.{r.funcName}:{r.lineno}"
    for f, riga in traceback.walk_tb(r.exc_info[2] if r.exc_info else None):
        file = os.path.abspath(f.f_code.co_filename)
        if file.startswith(CASA):
            dove = f"{Path(file).stem}.{f.f_code.co_name}:{riga}"
    return dove


def tipo(r):
    return type(r.exc_info[1]).__name__ if r.exc_info and r.exc_info[1] else getattr(r, "tipo", "NessunaEccezione")


GIRO = re.compile(r"errore(?: dell'operaio)?: |coda non leggibile: |esito non ancora scritto: ")      # inizi fissi, facili da cercare nei registri


class Riga(logging.Formatter):
    """Mai il messaggio di un'eccezione: puo' contenere dati della richiesta. L'inizio di un errore e' sempre uno di quelli di GIRO."""
    def __init__(self, ora=False):
        super().__init__()
        self.ora = ora

    def format(self, r):
        t = r.getMessage().strip()
        if r.exc_info and r.exc_info[1]:
            t = f"{t + ': ' if t else ''}{tipo(r)} in {punto(r)}"
        if r.levelno >= logging.ERROR and not GIRO.match(t):
            t = "errore: " + t
        return (time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime(r.created)) + r.levelname + " " if self.ora else "") + pulisci(t, 1000)


class Biglietti(logging.Handler):
    def __init__(self, dove):
        super().__init__(logging.ERROR)
        self.dove, self.visti, self.rete = Path(dove), {}, []

    def emit(self, r):
        try:
            t, dove, ora = tipo(r), punto(r), time.time()
            if RETE.search(t):
                self.rete = [x for x in self.rete[-SOGLIA_RETE:] if ora - x < ORA] + [ora]
                if len(self.rete) < SOGLIA_RETE:
                    return
            if ora - self.visti.get((dove, t), 0) < 60 or sum(1 for _ in self.dove.glob("*.json")) >= FILA:
                return
            self.visti[dove, t] = ora
            scrivi_json(self.dove / f"{time.time_ns()}_{secrets.token_hex(4)}.json", {"dove": dove, "tipo": t})
        except Exception:
            pass                                          # il registro resta comunque


def prepara(servizio, biglietti=True):
    """Tutto passa da qui: nostro, di uvicorn, eccezioni non prese. Un registro su file che non si apre si dice, ma non spegne il servizio."""
    logging.raiseExceptions = False                       # se no una riga non scritta finisce intera su stderr
    radice = logging.getLogger()
    radice.handlers.clear(); radice.setLevel(logging.WARNING); log.setLevel(logging.INFO)

    def metti(h, ora, livello):
        h.setFormatter(Riga(ora)); h.setLevel(livello); radice.addHandler(h)
    metti(logging.StreamHandler(sys.stdout), False, logging.INFO)
    dove = os.environ.get("AVVISI", "")
    if biglietti and dove and not copia():
        radice.addHandler(Biglietti(dove))
        if not Path(dove).is_dir():
            log.warning("manca la cartella degli avvisi: nessuno partira'")
    if f := os.environ.get("ERRORI_LOG"):
        try:
            Path(f).parent.mkdir(parents=True, exist_ok=True)
            metti(logging.handlers.RotatingFileHandler(f, maxBytes=1 << 20, backupCount=3, encoding="utf-8"), True, logging.WARNING)
        except OSError:
            log.error("registro degli errori non scrivibile", exc_info=True)
    sys.excepthook = lambda *x: log.critical("errore non previsto", exc_info=x)
    threading.excepthook = lambda x: log.critical("errore non previsto", exc_info=(x.exc_type, x.exc_value, x.exc_traceback))


class Posta:
    """Una cartella per servizio. Quello che ha gia' mandato sta su file, dove gli altri non arrivano: un riavvio non azzera i tetti."""
    def __init__(self, dove, spedisci):
        self.dove, self.spedisci, self.segno = Path(dove), spedisci, Path(dove) / "mandati"
        self.firme, self.mandati, self.taciuti, self.attesa, self.riprova, self.detto = {}, [], 0, 0, 0, set()
        try:
            d, ora = leggi_json(self.segno) or {"firme": [], "mandati": []}, time.time()
            self.firme = {(a, b, c): float(t) for a, b, c, t in d["firme"] if t <= ora}
            self.mandati = [(str(s), float(t)) for s, t in d["mandati"] if t <= ora]
        except (Rotto, KeyError, TypeError, ValueError):
            pass

    def lamenta(self, cosa):
        if cosa not in self.detto:                        # una volta sola: il giro e' ogni 5 secondi
            self.detto.add(cosa)
            log.warning("%s", cosa, exc_info=True)

    def giro(self, ora=None):
        """Quello che scrivono gli altri non deve poterlo fermare: un file che non va si butta o si salta, uno per uno. False se una cartella non si legge."""
        ora, bene = ora or time.time(), True
        for s in SERVIZI:
            try:
                biglietti = self.guarda(self.dove / s, ora)
            except OSError:
                self.lamenta(f"cartella degli avvisi di {s} non leggibile"); bene = False
                continue
            if ora >= self.riprova:
                for f in biglietti:
                    if not self.uno(s, f, ora):
                        break
        return bene

    def guarda(self, d, ora):
        """I biglietti, dal piu' vecchio. Le cartelle e gli avanzi si tolgono."""
        r = []
        with os.scandir(d) as tutti:
            for x in itertools.islice(tutti, 10 * FILA):
                f = Path(x.path)
                try:
                    if x.is_dir(follow_symlinks=False):
                        shutil.rmtree(f, ignore_errors=True)
                    elif x.name.endswith(".json"):
                        r.append(f)
                    elif ora - x.stat(follow_symlinks=False).st_mtime > 600:
                        f.unlink()
                except (OSError, RecursionError):
                    self.lamenta("fra gli avvisi un file non si toglie")
        return sorted(r)[:FILA]

    def uno(self, s, f, ora):
        """False se Telegram non risponde: il biglietto resta e si riprova, sempre piu' di rado."""
        try:
            d = leggi_json(f, 2000) or {}
            dove, tipo = (r.fullmatch(d[k]) if isinstance(d.get(k), str) else None for r, k in ((DOVE, "dove"), (TIPO, "tipo")))
        except Rotto:
            dove = tipo = None
        if dove and tipo and self.spedisci:
            firma, tipo = (s, dove[0], tipo[0]), tipo[0]
            self.mandati = [x for x in self.mandati if ora - x[1] < ORA]
            posto = s + "/accesso" if s == "pannello" and tipo.startswith(ACCESSO) else s
            pieno = sum(x == posto for x, _ in self.mandati) >= SERVIZI.get(posto, 1)
            if pieno and posto != s:                      # il posto suo e' gia' usato: prova con quelli comuni
                posto, pieno = s, sum(x == s for x, _ in self.mandati) >= SERVIZI[s]
            if ora - self.firme.get(firma, 0) >= FIRMA:
                if pieno:
                    self.taciuti += 1
                else:
                    dietro = f"\n\nAltri {self.taciuti} taciuti." if self.taciuti else ""
                    if not self.spedisci(f"Dashboard video, {s}: errore\nfile {dove[1]}, funzione {dove[2]}, riga {dove[3]}\n{tipo}{dietro}\n\nLo stesso errore si ripete al massimo ogni 6 ore."):
                        self.attesa = min(600, max(10, self.attesa * 2))
                        self.riprova = ora + self.attesa
                        return False
                    self.mandati.append((posto, ora)); self.taciuti = self.attesa = 0
                    self.firme = {k: t for k, t in self.firme.items() if ora - t < FIRMA} | {firma: ora}
                    try:
                        scrivi_json(self.segno, {"firme": [[*k, t] for k, t in self.firme.items()], "mandati": self.mandati}, 3)
                    except OSError:
                        log.warning("avvisi mandati non segnati")
        try:
            f.unlink(missing_ok=True)
        except OSError:
            self.lamenta("fra gli avvisi un file non si toglie")
        return True


def telegram(token, a, base="https://api.telegram.org"):
    def spedisci(testo):
        try:
            r = urllib.request.Request(f"{base}/bot{token}/sendMessage", json.dumps({"chat_id": a, "text": testo, "link_preview_options": {"is_disabled": True}}).encode(),
                                       {"Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=15) as x:
                return json.load(x)["ok"] is True
        except Exception as e:                            # mai il testo dell'eccezione: l'indirizzo contiene il token
            log.warning("avviso non mandato: %s %s", type(e).__name__, getattr(e, "code", ""))
            return False
    return spedisci


def main():
    prepara("avvisi", biglietti=False)
    token, a = os.environ.get("AVVISI_TOKEN", ""), os.environ.get("AVVISI_ID", "")
    casa, vera = os.environ.get("AVVISI_CASA", ""), qui()
    # il servizio vero si dichiara: chi copia la cartella, .env compreso, si porta dietro il percorso di prima e resta muto
    spedisci, perche = None, ("copia di prova" if copia() else "manca AVVISI_ID" if not a else
                              "AVVISI_ID non e' una persona" if not re.fullmatch(r"[1-9]\d{4,15}", a) else      # canali e gruppi hanno il meno
                              "AVVISI_TOKEN manca o non e' un gettone" if not re.fullmatch(r"\d{8,}:[\w-]{30,}", token) else
                              f"manca AVVISI_CASA: nel servizio vero va scritta in .env, questa cartella e' {vera or 'sconosciuta'}" if not casa else
                              f"copia di prova, AVVISI_CASA e' un'altra cartella: questa e' {vera or 'sconosciuta'}" if not di_casa(casa, vera) else "")
    if not perche:
        spedisci = telegram(token, int(a))
    log.info("avvisi muti: %s" % perche if perche else "avvisi accesi")
    p = Posta(os.environ["AVVISI"], spedisci)             # da muto butta i biglietti: gli errori restano nei registri
    while True:
        try:
            if p.giro():
                Path("/tmp/vivo").touch()                 # senza, dopo due minuti il contenitore risulta malato: vivo vuol dire che consegna
        except Exception:
            p.lamenta("giro degli avvisi non riuscito")
        time.sleep(5)


if __name__ == "__main__":
    main()
