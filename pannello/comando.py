"""Un comando per volta, in un contenitore o nell'altro: lista chiusa di argomenti, mai shell, ambiente ridotto all'osso."""
import contextlib, fcntl, os, re, signal, subprocess, sys, threading, time
from comune import ESITI, MONTAGGIO, apri, pulisci

APP = os.environ.get("APP", "/app")


class Occupato:
    """I lucchetti presi. Li tiene anche il comando partito (`fd` passa a lui): se chi l'ha lanciato muore, restano presi finche' il comando e' vivo."""
    def __init__(self):
        self.file = []

    @property
    def fd(self):
        return tuple(f.fileno() for f in self.file)

    def close(self):
        [f.close() for f in self.file]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def occupa(*nomi):
    """I lucchetti, senza aspettare: tutti o nessuno. None se uno e' preso. Chi prende quale: in testa a operaio.py.
    «una_sola» e' comune col montatore; «fuori» sta dove scrive solo l'operaio, cosi' nessun altro puo' tenere fermo chi toglie un video."""
    o = Occupato()
    try:
        for n in nomi or ("una_sola",):
            o.file.append(os.fdopen(apri((ESITI if n == "fuori" else MONTAGGIO) / n, os.O_WRONLY | os.O_CREAT | os.O_APPEND), "a"))
            fcntl.flock(o.file[-1], fcntl.LOCK_EX | fcntl.LOCK_NB)
        return o
    except BlockingIOError:
        o.close()
        return None
    except OSError:
        o.close()
        raise


def righe_di(f):
    """Una riga troppo lunga si legge fino in fondo e si butta dall'ultimo spazio in poi: li' un segreto sarebbe spezzato."""
    while r := f.readline(4096):
        if len(r) == 4096 and not r.endswith(b"\n"):
            while (x := f.readline(4096)) and not x.endswith(b"\n"):
                pass
            r = r.rsplit(None, 1)[0] if len(r.split(None, 1)) == 2 else b"[riga troppo lunga]"
        yield pulisci(r.decode("utf-8", "replace"), 300)


def domanda(argomenti, dentro, tempo, dice, extra=()):
    """(codice, uscita) di un comando che legge una riga JSON da stdin e ne scrive una. `dice(riga)` riceve le righe di stderr, gia' ripulite.
    `extra` = variabili d'ambiente in piu', solo quelle che gli servono. Oltre 2 MB di uscita o fuori tempo: fermato."""
    amb = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "PROGETTI", "USCITE", "CONTI", *extra) if os.environ.get(k)}
    p = subprocess.Popen([sys.executable, f"{APP}/{argomenti[0]}", *argomenti[1:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=True, cwd=APP, env=amb | {"PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    fuori = []

    def scrivi():
        try:
            with p.stdin:
                p.stdin.write(dentro)
        except OSError:                                  # e' uscito senza leggere tutto
            pass

    def leggi():
        n = 0
        while (b := p.stdout.read1(65536)) and n <= 2 << 20:
            n += len(b); fuori.append(b)

    def ascolta():
        for r in righe_di(p.stderr):
            r and dice(r)
    fili = [threading.Thread(target=f, daemon=True) for f in (scrivi, leggi, ascolta)]
    [f.start() for f in fili]
    try:
        codice = p.wait(tempo)
    except subprocess.TimeoutExpired:
        codice = None
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
    [f.join(5) for f in fili]
    return codice, b"".join(fuori)


def parti(x):
    """[fatte, in tutto] se ha senso, senno' None. Quello del montatore arriva da un file che non e' fidato."""
    return x if isinstance(x, list) and len(x) == 2 and all(type(n) is int for n in x) and 0 <= x[0] <= x[1] <= 9999 and x[1] else None


CHIAVI = ("COLLEGAMENTI", "CONTI", "GEMINI_API_KEY", "GEMINI_API_KEY_PAGAMENTO", "GEMINI_TETTO_GIORNO", "TETTO_MASSIMO_GIORNO", "TETTO_MASSIMO_MESE")


def lancia(argomenti, tempo, giro, uno):
    """(codice, righe, fermato). `giro(avanzamento)` si chiama ogni secondo; l'avanzamento e' quello che il comando ha scritto: una percentuale, o [fatte, in tutto],
    o None se non ha ancora detto niente. Se `giro` torna False il comando si ferma. Quello della voce prima si avvisa
    e finisce la lettura gia' chiesta, che puo' essere a pagamento: ucciderlo la butterebbe via."""
    amb = {k: os.environ[k] for k in ("PATH", "HOME", "PLAYWRIGHT_BROWSERS_PATH", "LANG", "PROGETTI", "USCITE") if k in os.environ}
    if argomenti[0] in ("youtube.py", "tg.py", "tiktok.py", "instagram.py"):      # leggono i blocchi di «Descrizioni»
        amb |= {k: os.environ[k] for k in ("CODA",) if k in os.environ}
    if argomenti[0] == "tg.py":                          # il bot messo dalla pagina sta nell'archivio dei collegamenti
        amb |= {k: os.environ[k] for k in ("COLLEGAMENTI", "TG_CANALE") if os.environ.get(k)}
    if argomenti[0] in ("tiktok.py", "instagram.py"):    # la chiave di Buffer e il canale scelto
        amb |= {k: os.environ[k] for k in ("COLLEGAMENTI",) if os.environ.get(k)}
    if argomenti[0] in ("immagini.py", "consigli.py"):                    # chiavi delle fonti, conto delle richieste, contatto per Wikimedia; Gemini per il controllo: quella a pagamento solo per riconoscerla e non usarla
        # e quello che serve a riconoscere il servizio scelto per i testi, se non costa: scrive le parole da cercare (chi_scrive in app/immagini.py)
        amb |= {k: os.environ[k] for k in ("CODA", "WIKIMEDIA_CONTATTO", "OLLAMA_URL", "OLLAMA_MODELLO", "LOCALI", "FUSO", "CLAUDE_CODA", "GEMINI_CODA", "CODEX_CODA", *CHIAVI) if os.environ.get(k)}
    if argomenti[0] == "voce.py":
        amb |= {k: os.environ[k] for k in CHIAVI if os.environ.get(k)}
    amb["PUNTI_DA"] = "pagina"
    p = subprocess.Popen([sys.executable, f"{APP}/{argomenti[0]}", *argomenti[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         start_new_session=True, cwd=APP, env=amb | {"PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"}, pass_fds=uno.fd)
    righe, avanzamento, fermato = [], None, False

    def ascolta():
        nonlocal avanzamento
        for r in righe_di(p.stdout):
            if m := re.fullmatch(r"(\d{1,3})%", r):
                avanzamento = min(100, int(m[1]))
            elif m := re.match(r"voce (\d{1,4})/(\d{1,4}): ", r):       # app/voce.py: una lettura fatta
                avanzamento = parti([int(m[1]), int(m[2])]) or avanzamento
            elif r:
                if m := re.match(r"scena (\d{1,4})/(\d{1,4}): ", r):    # app/studio.py: una scena finita
                    avanzamento = parti([int(m[1]), int(m[2])]) or avanzamento
                elif r.startswith("caricato PRIVATO"):                  # app/youtube.py: il video c'e', restano copertina e sottotitoli
                    avanzamento = 100
                righe.append(r)
                del righe[:-40]
    t = threading.Thread(target=ascolta, daemon=True)
    t.start()
    limite = time.monotonic() + tempo
    try:
        while p.poll() is None:
            if not fermato and (giro(avanzamento) is False or time.monotonic() > limite):
                fermato, basta = True, time.monotonic() + (330 if argomenti[0] == "voce.py" else 0)      # una richiesta di voce dura al massimo 300 secondi
                p.terminate()
            if fermato:
                giro(avanzamento)
                if time.monotonic() >= basta:
                    os.killpg(p.pid, signal.SIGKILL)
            with contextlib.suppress(subprocess.TimeoutExpired):      # non un sonno: chi toglie un video lancia due comandi di fila
                p.wait(1)
    finally:                                             # comunque si esca, niente comandi o figli rimasti in giro
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
    t.join(5)
    return p.returncode, list(righe), fermato
