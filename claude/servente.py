"""Servente di Claude Code: l'unico contenitore che vede l'accesso al piano Claude dell'utente (segreti_claude/). Nessuna porta, nessun altro segreto.
L'operaio mette il lavoro in coda/claude/lavoro.json; l'esito va in esito.json, lo stato dell'accesso in stato.json. Un lavoro per volta.
Lancia il programma originale di Anthropic, senza strumenti: entra testo, esce testo. L'accesso lo fa l'utente dal PC, col flusso di Anthropic («avvia claude»):
qui dentro nessuno legge, copia o scrive il gettone. Se l'accesso non e' quello di un abbonamento il lavoro non parte: niente richieste a consumo."""
import calendar, contextlib, json, os, re, signal, subprocess, tempfile, threading, time
from datetime import datetime, timezone
from pathlib import Path

QUALE = os.environ.get("ABBONAMENTO", "claude")          # «gemini» quando lo riusa gemini/servente_gemini.py: stessa coda, stessi tempi, stesso ciclo; cambia solo il programma
CODA, CASA = Path(os.environ.get(f"CODA_{QUALE.upper()}", f"/coda/{QUALE}")), Path(os.environ.get(f"CASA_{QUALE.upper()}", f"/segreti_{QUALE}"))
CONFIG = CASA / "claude"                                 # CLAUDE_CONFIG_DIR: la stessa di «avvia claude»
LAVORO, ESITO, STATO = CODA / "lavoro.json", CODA / "esito.json", CODA / "stato.json"
MODELLI = ("haiku", "sonnet", "opus")                    # come app/piano.py
TEMPO, SCADE, PESO, USCITA = int(os.environ.get(f"TEMPO_{QUALE.upper()}", 600)), 120, 600_000, 4 << 20
ID = re.compile(r"[0-9a-f]{24}")
fine = threading.Event()
passo = [time.monotonic()]                               # l'ultima volta che il filo dei lavori si e' mosso: vedi `cuore`


def leggi(p):
    """None se manca, False se adesso non si legge. Mai collegamenti, mai roba enorme."""
    try:
        with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            b = f.read(PESO + 1)
        d = json.loads(b) if len(b) <= PESO else None
        return d if isinstance(d, dict) else False
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError):
        return False


def scrivi(p, d):
    """Tutto o niente. Su Windows un file tenuto aperto un attimo non si sostituisce: si riprova."""
    t = p.with_name(p.name + ".part")
    for k in range(25):
        try:
            t.unlink(missing_ok=True)
            with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f)
            t.replace(p)
            return True
        except OSError:
            time.sleep(.2)
    print("non riesco a scrivere", p.name, flush=True)
    return False


def ambiente(casa):
    """Lista chiusa: ANTHROPIC_API_KEY e le altre strade a consumo non ci entrano mai, nemmeno se qualcuno le mette al contenitore."""
    return {"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": casa, "CLAUDE_CONFIG_DIR": str(CONFIG), "DISABLE_UPDATES": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_1M_CONTEXT": "1", "CLAUDE_CODE_MAX_RETRIES": "2"}


def domanda(cmd, amb, secondi=40, errori=subprocess.DEVNULL):
    """(codice, uscita) di un comando breve, in una cartella vuota; di lui non resta acceso niente."""
    with tempfile.TemporaryDirectory() as t, subprocess.Popen(cmd, env=amb(t), cwd=t, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errori, start_new_session=True) as p:
        try:
            fuori = p.communicate(timeout=secondi)[0]
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(p.pid, signal.SIGKILL)
    return p.returncode, fuori


# ---- accesso ----
class Accesso:
    """collegato | no | scaduto | limite | altro (accesso che non e' un abbonamento) | guasto."""
    NOME, OGNI, OGNI_GUASTO, presto = "Claude Code", 900, 900, False      # presto = rileggere subito l'accesso

    def __init__(self):
        self.uno, self.base, self.piano, self.firma, self.scaduto, self.extra = threading.Lock(), "no", None, None, None, False
        d = leggi(STATO) or {}                           # il limite del piano vale anche dopo un riavvio
        self.extra = d.get("extra") is True
        self.limite = d["riprende"] if type(d.get("riprende")) is int and d["riprende"] > time.time() else None

    @staticmethod
    def adesso():
        """Cambia quando l'utente entra o esce: si guarda la data del file, mai il contenuto."""
        try:
            return (CONFIG / ".credentials.json").stat().st_mtime_ns
        except OSError:
            return None

    def chiede(self):
        """(base, piano), da Claude Code. Della risposta si tengono solo tipo di accesso, piano e scadenza: mai email o conto."""
        base, piano = "guasto", None
        try:
            codice, fuori = domanda(["claude", "auth", "status", "--json"], ambiente)
            d = json.loads(fuori)
            m, x = d.get("authMethod"), d.get("subscriptionType")
            piano = x if isinstance(x, str) and re.fullmatch(r"[a-z]{2,12}", x) else None
            base = "collegato" if m == "claude.ai" and codice == 0 else "altro" if m not in (None, "none", "claude.ai") or (CASA / ".config/anthropic").exists() else "no"
            if base == "collegato" and passato(d.get("loginExpiresAt")):
                base = "scaduto"
        except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired):
            pass
        return base, piano

    def modello(self, m):
        return m in MODELLI

    def scrive(self, l):
        return testo(l, self)

    def altro(self):
        """Il resto di stato.json."""
        return {}

    def guarda(self):
        firma = self.adesso()
        base, piano = self.chiede()
        with self.uno:
            if firma != self.firma:                      # accesso rifatto: quello che si sapeva del vecchio non vale piu'
                if self.firma is not None:
                    self.limite, self.extra = None, False
                self.scaduto = None
            self.firma, self.base, self.piano = self.adesso(), base, piano      # leggere lo stato puo' averlo rinnovato
        return self.stato()

    def stato(self):
        with self.uno:
            if self.limite and self.limite <= time.time():
                self.limite = None
            return self.base if self.base != "collegato" else "scaduto" if self.scaduto else "limite" if self.limite else "collegato"

    def segna(self, tipo, riprende=None):
        with self.uno:
            if tipo == "scaduto":
                self.scaduto = True
            elif tipo == "no":
                self.base = "no"
            elif tipo == "limite":
                self.limite = riprende or int(time.time()) + 3600      # ora non detta: fra un'ora si smette di dirlo
            elif tipo is None:
                self.scaduto = self.limite = None

    def batti(self):
        s = self.stato()
        scrivi(STATO, {"ora": time.time(), "accesso": s, "riprende": self.limite if s == "limite" else None, "piano": self.piano, "extra": self.extra} | self.altro())


def passato(x):
    try:
        d = datetime.fromisoformat(x)
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp() < time.time()
    except (TypeError, ValueError):
        return False


def riparte(t, adesso=None):
    """Secondi Unix da «resets 3:45pm» o «resets Mon 12:00am» (ora del contenitore, UTC). None se non si capisce: mai un'ora inventata."""
    m = re.search(r"resets (?:(mon|tue|wed|thu|fri|sat|sun) )?(\d{1,2})(?::(\d\d))?(am|pm)", t)
    if not m or not 1 <= int(m[2]) <= 12 or int(m[3] or 0) > 59:
        return None
    ora = adesso or time.time()
    g = datetime.fromtimestamp(ora, timezone.utc)
    x = calendar.timegm((g.year, g.month, g.day, int(m[2]) % 12 + 12 * (m[4] == "pm"), int(m[3] or 0), 0))
    if m[1]:
        x += (("mon", "tue", "wed", "thu", "fri", "sat", "sun").index(m[1]) - g.weekday()) % 7 * 86400
    return x if x > ora else x + (7 * 86400 if m[1] else 86400)


def capisci(testo, codice):
    """Il tipo di errore dalle parole di Claude Code (code.claude.com/docs/en/errors). Le parole restano qui: non si passano a nessuno."""
    t = testo.lower().replace("’", "'")
    for tipo, r in (("no", r"not logged in"), ("limite_modello", r"hit your (?:opus|sonnet|haiku|fable) limit"),
                    ("limite", r"hit your [\w' ]{0,40}limit|usage limit reached|out of usage credits|usage credits (?:ran out|required)"),
                    ("permesso", r"subscription access|use your claude subscription|on hold|has been disabled"),
                    ("scaduto", r"login expired|login reached its time limit|oauth token|authentication required|failed to authenticate|invalid authentication|please run /login"),
                    ("modello", r"model.{0,80}(?:not exist|not have access|not available|not found|not support)")):
        if re.search(r, t):
            return tipo
    return "scaduto" if codice == 401 else "permesso" if codice == 403 else "modello" if codice == 404 else "carico" if codice == 429 or (codice or 0) >= 500 or re.search(r"overloaded|high load|limiting requests", t) \
        else "rete" if re.search(r"connect|network|timed out|no response|can't reach|\bdns\b|eai_again|enotfound", t) else "risposta"


# ---- lavori ----
def ordine():
    """La richiesta; None se non c'e'; False se adesso non si legge."""
    d = leggi(LAVORO)
    return d if d and isinstance(d.get("id"), str) and ID.fullmatch(d["id"]) else None if d is None else False


def ancora(i):
    """L'operaio ha tolto o cambiato la richiesta: chi lavora si ferma."""
    o = ordine()
    return not fine.is_set() and (o is False or o is not None and o["id"] == i)


def comando(l):
    # niente --bare: non usa l'accesso dell'abbonamento. Il testo passa da stdin
    return ["claude", "-p", "--output-format", "stream-json", "--verbose", "--model", l["modello"], "--effort", "low", "--tools", "", "--disallowedTools", "mcp__*", "--strict-mcp-config",
            "--setting-sources=", "--safe-mode", "--disable-slash-commands", "--no-session-persistence", "--permission-mode", "dontAsk", "--permission-prompts", "none", "--system-prompt", l["sistema"]]


def corri(l, cmd, amb, dentro, riga, errori=subprocess.DEVNULL):
    """(perche' l'ho fermato o None, codice). `riga` legge ogni riga d'uscita: "fine" = basta cosi', altre parole = fermalo per questo motivo."""
    passo[0] = time.monotonic()
    n = 0
    with tempfile.TemporaryDirectory() as t:
        p = subprocess.Popen(cmd, env=amb(t), cwd=t, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errori, start_new_session=True)
        perche = []

        def ferma(x):
            perche.append(x)
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

        def metti():
            try:
                with p.stdin:
                    p.stdin.write(dentro.replace("@", "\\u0040").encode())      # e' JSON: resta uguale, ma «@file» non diventa un allegato
            except OSError:
                pass

        def veglia():
            limite = time.monotonic() + TEMPO
            while p.poll() is None and not perche:
                if time.monotonic() > limite:
                    return ferma("tempo")
                if not ancora(l["id"]):
                    return ferma("fermato")
                time.sleep(.3)
        fili = [threading.Thread(target=f, daemon=True) for f in (metti, veglia)]
        [f.start() for f in fili]
        try:
            while r := p.stdout.readline(USCITA + 1):
                n += len(r)
                if n > USCITA:
                    ferma("risposta"); break
                if x := riga(r):
                    if x != "fine":                      # «fine»: e' l'ultima riga che serve, chi restasse aperto dopo non ci tiene appesi
                        ferma(x)
                    break
        finally:
            if p.poll() is None and not perche:
                try:
                    p.wait(5)                            # ha chiuso l'uscita: sta finendo
                except subprocess.TimeoutExpired:
                    pass
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait(); [f.join(2) for f in fili]
    return perche[0] if perche else None, p.returncode


def testo(l, acc):
    s = acc.guarda()
    if s not in ("collegato", "limite"):                 # col limite si prova: puo' essere stato alzato, e un rifiuto non costa
        return {"tipo": s}
    if s == "limite" and acc.extra:                      # coi crediti extra accesi, oltre il limite non si viene rifiutati: si paga. Non si prova
        return {"tipo": "extra", "riprende": acc.limite}
    riprende, risultato, tipo = None, None, None

    def riga(r):
        nonlocal riprende, risultato, tipo
        try:
            d = json.loads(r)
            k = d.get("type")
        except (ValueError, AttributeError, RecursionError):
            return None
        if k == "system" and d.get("subtype") == "init" and d.get("apiKeySource") not in (None, "none"):
            return "altro"                               # sta per usare una chiave a consumo: no
        if k == "rate_limit_event" and isinstance(x := d.get("rate_limit_info"), dict):
            if x.get("status") == "rejected":
                tipo = "limite"
                riprende = int(x["resetsAt"]) if type(x.get("resetsAt")) in (int, float) and time.time() < x["resetsAt"] < time.time() + 32 * 86400 else riprende
            if x.get("isUsingOverage") is True or x.get("overageEnabled") is True:
                acc.extra = True
            if x.get("isUsingOverage") is True:          # il piano e' finito e questa la pagano i crediti extra: ci si ferma, e fino alla ripresa non se ne mandano altre
                t_ = x.get("resetsAt")
                riprende = int(t_) if type(t_) in (int, float) and time.time() < t_ < time.time() + 32 * 86400 else None
                return "extra"
        if k == "result":
            risultato = d
            return "fine"
    perche, codice = corri(l, comando(l), ambiente, l["utente"], riga)
    if perche:
        if perche == "extra":
            acc.firma = acc.adesso()
            acc.segna("limite", riprende)
        return {"tipo": perche, "riprende": riprende}
    if not risultato or not isinstance(risultato.get("result"), str) or type(risultato.get("is_error")) is not bool:
        return {"tipo": "risposta"}
    acc.firma = acc.adesso()                             # Claude Code rinnova da solo il suo accesso: non e' un accesso nuovo
    if risultato["is_error"] or codice > 0:                  # sotto zero = l'abbiamo chiuso noi, dopo la risposta
        c = risultato.get("api_error_status")
        x = capisci(risultato["result"], c if type(c) is int else None)
        if tipo == "limite" and x not in ("limite_modello", "no", "scaduto"):
            x = "limite"
        riprende = riprende or riparte(risultato["result"].lower()) if x.startswith("limite") else None
        acc.segna(x, riprende)
        return {"tipo": x, "riprende": riprende}
    if re.search(r"sk-ant-[a-z]{3}\d\d-", risultato["result"]):      # non deve poter succedere: nessuno strumento legge file
        return {"tipo": "risposta"}
    acc.segna(None)
    u = risultato.get("usage") if isinstance(risultato.get("usage"), dict) else {}
    g = lambda *k: sum(u[x] for x in k if type(u.get(x)) is int and 0 <= u[x] < 10**8)
    return {"ok": True, "testo": risultato["result"], "fine": risultato.get("stop_reason") if risultato.get("stop_reason") in ("max_tokens", "refusal") else "",
            "entrata": g("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"), "uscita": g("output_tokens")}


def buona(l, acc):
    return type(l.get("quando")) in (int, float) and abs(time.time() - l["quando"]) < SCADE and (
        l.get("cosa") == "prova" or l.get("cosa") == "scrivi" and acc.modello(l.get("modello")) and all(isinstance(l.get(k), str) and l[k] for k in ("sistema", "utente")) and "\0" not in l["sistema"] and len(l["sistema"]) < 60_000)


def lavora(l, acc):
    scrivi(ESITO, {"id": l["id"], "finito": False})
    inizio = time.time()
    try:
        r = {"tipo": "dati"} if not buona(l, acc) else {"ok": True} | {"accesso": acc.guarda()} if l["cosa"] == "prova" else acc.scrive(l)
    except Exception as e:
        print("errore del servente:", type(e).__name__, flush=True)
        r = {"tipo": "risposta"}
    acc.batti()                                          # prima lo stato, poi l'esito: chi legge l'esito trova gia' lo stato giusto
    scrivi(ESITO, {"ok": False, "id": l["id"], "finito": True} | r)
    print("lavoro finito:", "bene" if r.get("ok") else r["tipo"], f"{time.time() - inizio:.1f} s", flush=True)


def main(quale=Accesso):
    os.umask(0o077)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: fine.set())
    acc, d = quale(), leggi(ESITO) or {}
    fatto = d.get("id")
    if d and d.get("finito") is not True:                # era a meta' quando ci si e' spenti: non riparte da solo
        scrivi(ESITO, {"id": fatto, "finito": True, "ok": False, "tipo": "fermato"})
    acc.guarda()

    def cuore():
        while not fine.is_set():
            if time.monotonic() - passo[0] > TEMPO + 30:  # filo dei lavori fermo (un processo sfuggito tiene aperta l'uscita): si esce, Docker riaccende e il lavoro risulta interrotto
                print("lavoro bloccato: mi riavvio", flush=True)
                os._exit(1)
            acc.batti()
            fine.wait(5)
    threading.Thread(target=cuore, daemon=True).start()
    print(f"servente di {acc.NOME} pronto, accesso:", acc.stato(), flush=True)
    visto = time.monotonic()
    while not fine.is_set():
        passo[0] = time.monotonic()
        o = ordine()
        if o and o["id"] != fatto:
            fatto = o["id"]
            lavora(o, acc)
            visto = time.monotonic()
        elif acc.presto or acc.adesso() != acc.firma or time.monotonic() - visto > (acc.OGNI_GUASTO if acc.base == "guasto" else acc.OGNI):      # entrato, uscito, o e' passato un quarto d'ora
            visto = time.monotonic()
            acc.guarda(); acc.batti()
        fine.wait(.5)


if __name__ == "__main__":
    main()
