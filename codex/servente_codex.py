"""Servente di Codex CLI («codex»): l'unico contenitore che vede l'accesso al piano ChatGPT dell'utente (segreti_codex/). Coda, tempi, ciclo e stato sono
quelli di claude/servente.py; qui c'e' solo quello che cambia. Il programma e' quello originale di OpenAI, non modificato, in modo «app-server»
(learn.chatgpt.com/docs/app-server: righe JSON su stdin e stdout). L'accesso lo scrive e lo legge solo codex: qui se ne guarda la data.
Codex e' un agente con strumenti, qui deve solo scrivere. La conversazione si apre con «isolatedDynamicTools» e un elenco di strumenti vuoto, senza ambienti:
con la 0.180.0 al modello non arriva nessuno strumento (collaudo, parte «vero»). Se il programma non conferma l'isolamento non parte nessuna richiesta;
se dal modello arriva qualcosa che non e' testo, codex viene fermato e il lavoro fallisce.
Crediti: finito il piano, OpenAI puo' usare i crediti gia' sul conto e non c'e' un'impostazione che lo vieti. Per questo il limite si legge PRIMA di ogni
richiesta e, se e' raggiunto (con crediti sul conto: gia' al 95%) o non si riesce a leggerlo, la richiesta non parte."""
import json, os, re, select, shutil, signal, subprocess, tempfile, time
os.environ["ABBONAMENTO"] = "codex"
import servente as S

CASA = S.CASA / ".codex"                                 # HOME = segreti_codex: la stessa di «avvia codex»
AUTH = "auth.json"
RESTA = (AUTH, "installation_id")                        # il resto (testi, registri, basi di dati) si butta dopo ogni avvio
MODELLO = re.compile(r"gpt-[a-z0-9][a-z0-9.-]{0,60}")
MARGINE = 95                                             # per cento del piano: coi crediti sul conto ci si ferma prima
BASE = "Scrivi solo testo. Non hai strumenti."
SCADUTO = re.compile(r"sign in again|could not be refreshed|401 unauthorized", re.I)   # come codex dice che l'accesso non vale piu'
IMPOSTAZIONI = """forced_login_method = "chatgpt"
cli_auth_credentials_store = "file"
model_provider = "openai"
approval_policy = "never"
sandbox_mode = "read-only"
web_search = "disabled"
check_for_update_on_startup = false
project_doc_max_bytes = 0
[analytics]
enabled = false
[history]
persistence = "none"
[agents]
enabled = false
[skills.bundled]
enabled = false
[features]
enable_request_compression = false
apps = false
plugins = false
remote_plugin = false
shell_tool = false
unified_exec = false
shell_snapshot = false
view_image = false
image_generation = false
hooks = false
goals = false
sleep_tool = false
tool_suggest = false
code_mode_host = false
"""


def ambiente():
    """Lista chiusa: OPENAI_API_KEY, CODEX_API_KEY, CODEX_ACCESS_TOKEN e le altre strade a consumo non ci entrano mai."""
    return {"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": str(S.CASA), "CODEX_HOME": str(CASA)}


def prepara():
    """Riscrive le impostazioni prima di ogni avvio e le rilegge. Se non sono come devono: errore, e codex non parte."""
    pulisci()
    CASA.mkdir(parents=True, exist_ok=True)
    (CASA / "config.toml").write_text(IMPOSTAZIONI, "utf-8", newline="\n")
    if (CASA / "config.toml").read_text("utf-8") != IMPOSTAZIONI:
        raise OSError("impostazioni")


def pulisci():
    for x in CASA.iterdir() if CASA.is_dir() else ():
        if x.name in RESTA:
            continue
        shutil.rmtree(x, ignore_errors=True) if x.is_dir() and not x.is_symlink() else x.unlink(missing_ok=True)


class Guaio(Exception):
    """Il tipo di errore per app/piano.py. Le parole di codex restano qui."""


class Codex:
    """Un app-server: parte, risponde a qualche domanda, muore con tutto il suo gruppo."""

    def __init__(self, secondi, ancora=lambda: True):
        self.limite, self.ancora, self.n, self.letti = time.monotonic() + secondi, ancora, 0, 0
        self.resto = bytearray()
        prepara()
        self.qui = tempfile.TemporaryDirectory()
        self.p = subprocess.Popen(["codex", "app-server"], env=ambiente(), cwd=self.qui.name, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)

    def __enter__(self):
        try:
            self.chiedi("initialize", {"clientInfo": {"name": "studio_video", "title": "Studio Video", "version": "1"}, "capabilities": {"experimentalApi": True}})
            self.manda({"method": "initialized"})
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        try:
            os.killpg(self.p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.p.wait()
        for x in (self.p.stdin, self.p.stdout):
            try:
                x.close()
            except OSError:
                pass
        self.qui.cleanup()
        pulisci()

    def manda(self, d):
        try:
            self.p.stdin.write((json.dumps(d) + "\n").encode())
            self.p.stdin.flush()
        except OSError:
            raise Guaio("guasto")

    def riga(self):
        """Una riga di codex, o None se non e' ancora intera. Senza thread di lettura: si chiude anche se un figlio scappato tiene aperta l'uscita."""
        i = self.resto.find(b"\n")
        if i < 0:
            if not select.select([self.p.stdout], [], [], .3)[0]:
                return None
            x = os.read(self.p.stdout.fileno(), 1 << 16)
            self.letti += len(x)
            if not x or self.letti > S.USCITA * 4:
                raise Guaio("risposta")
            self.resto += x
            i = self.resto.find(b"\n")
            if i < 0:
                return None
        r = bytes(self.resto[:i])
        del self.resto[:i + 1]
        return r

    def prossimo(self):
        """Il prossimo messaggio. Scaduto il tempo, o tolta la richiesta, ci si ferma."""
        while True:
            S.passo[0] = time.monotonic()
            if time.monotonic() > self.limite:
                raise Guaio("tempo")
            if not self.ancora():
                raise Guaio("fermato")
            r = self.riga()
            if r is None:
                continue
            try:
                d = json.loads(r)
            except (ValueError, RecursionError):
                continue
            if isinstance(d, dict):
                if "method" in d and "id" in d:          # codex chiede qualcosa a noi (un permesso, uno strumento): qui non si risponde a niente
                    raise Guaio("strumento")
                return d

    def chiedi(self, metodo, parametri, ascolta=lambda d: None):
        self.n += 1
        self.manda({"id": self.n, "method": metodo, "params": parametri})
        while True:
            d = self.prossimo()
            if d.get("id") == self.n and "method" not in d:
                if not isinstance(d.get("result"), dict):
                    raise Guaio("scaduto" if SCADUTO.search(str(d.get("error"))) else "errore")
                return d["result"]
            ascolta(d)


def intero(x, sotto=0, sopra=1 << 40):
    return x if type(x) is int and sotto <= x < sopra else None


def quota(d):
    """(voci per la pagina, finita, con_crediti, riprende) da account/rateLimits/read. Forma sconosciuta: errore, e non si scrive."""
    r = d["rateLimits"]
    insiemi = [x for x in [r, *(d.get("rateLimitsByLimitId") or {}).values()] if x.get("limitId") in (None, "codex")]
    c = r.get("credits")
    crediti = c is not None and (c["hasCredits"] is not False or c["unlimited"] is not False)
    voci, fine, finita = [], [], d.get("ordinaryUsageAllowed") is False
    for x in insiemi:
        finita |= bool(x.get("rateLimitReachedType")) or x.get("spendControlReached") is True
        for k in ("primary", "secondary"):
            w = x.get(k)
            if w is None:
                continue
            usato, minuti = w["usedPercent"], w.get("windowDurationMins")
            if type(usato) not in (int, float):
                raise TypeError
            quando = intero(w.get("resetsAt"))
            voce = {"nome": "5 ore" if minuti == 300 else "settimana" if minuti == 10080 else "altro", "resta": max(0, min(100, int(100 - usato))), "riprende": quando}
            if voce not in voci:
                voci.append(voce)
            if usato >= (MARGINE if crediti else 100):
                finita = True
                fine.append(quando)
    if not voci:                                         # nessun limite detto: non si sa se il piano e' finito
        raise ValueError
    adesso = time.time()
    dopo = [x for x in fine if x and adesso < x < adesso + 32 * 86400]
    return voci[:4], finita, crediti, max(dopo) if dopo else None


def tipo_errore(e):
    """Da turn.error.codexErrorInfo (una parola, o un oggetto con una chiave)."""
    k = e if isinstance(e, str) else next(iter(e), "") if isinstance(e, dict) else ""
    stato = e[k].get("httpStatusCode") if isinstance(e, dict) and isinstance(e.get(k), dict) else None
    if stato in (401, 403):
        return "scaduto" if stato == 401 else "permesso"
    return {"usageLimitExceeded": "limite", "unauthorized": "scaduto", "modelNotFound": "modello", "rateLimitExceeded": "carico", "serverOverloaded": "carico", "internalServerError": "carico",
            "httpConnectionFailed": "rete", "responseStreamConnectionFailed": "rete", "responseStreamDisconnected": "rete", "responseTooManyFailedAttempts": "rete", "sandboxError": "impostazioni"}.get(k, "risposta")


class Accesso(S.Accesso):
    NOME, OGNI_GUASTO = "Codex", 60

    def __init__(self):
        super().__init__()
        self.limite, self.modelli, self.quota, self.letta, self.detto, self.crediti = None, [], [], False, False, False
        if (S.leggi(S.STATO) or {}).get("accesso") == "scaduto":      # vale anche dopo un riavvio: «avvia codex esci» toglie stato.json
            self.base = "scaduto"

    @staticmethod
    def adesso():
        try:
            return (CASA / AUTH).stat().st_mtime_ns
        except OSError:
            return None

    def conto(self, c):
        """(base, piano). Della risposta si tengono solo il tipo di accesso e il piano: mai email o conto."""
        a = c.chiedi("account/read", {"refreshToken": False}).get("account")
        if a is None:
            return "no", None
        if not isinstance(a, dict) or a.get("type") != "chatgpt":
            return "altro", None
        p = a.get("planType")
        return "collegato", p if isinstance(p, str) and re.fullmatch(r"[a-z]{2,12}", p) else None

    def limiti(self, c):
        """Legge quota e crediti. Se non si leggono, `letta` resta falsa."""
        self.letta = False
        try:
            voci, finita, crediti, riprende = quota(c.chiedi("account/rateLimits/read", None))
        except (Guaio, LookupError, TypeError, ValueError, AttributeError) as e:
            if isinstance(e, Guaio) and str(e) not in ("errore", "risposta"):
                raise
            self.quota = []
            return
        self.letta = True
        with self.uno:
            self.quota, self.extra, self.detto, self.crediti = voci, finita and crediti, riprende is not None, crediti
            self.limite = (riprende or int(time.time()) + 900) if finita else None

    def elenco(self, c):
        try:
            d = c.chiedi("model/list", {})["data"]
            m = [x["model"] for x in d if not x.get("hidden")]
            m = [x for x in dict.fromkeys(m) if isinstance(x, str) and MODELLO.fullmatch(x)][:40]
            if m:
                self.modelli = m
        except (Guaio, LookupError, TypeError, AttributeError):
            pass

    def segnato(self, base, piano):
        with self.uno:
            self.base, self.piano, self.scaduto = base, piano, False

    def chiede(self):
        if self.adesso() is None:                        # mai entrato, o uscito (o codex ha buttato un accesso rifiutato)
            self.letta, self.quota, self.limite = False, [], None
            return "scaduto" if self.base == "scaduto" else "no", None
        try:
            with Codex(40) as c:
                base, piano = self.conto(c)
                if base == "collegato":
                    self.limiti(c)
                    self.elenco(c)
                return base, piano
        except Guaio as e:
            return "scaduto" if "scaduto" in (str(e), self.base) else "guasto", None
        except OSError:
            return "guasto", None

    def guarda(self):
        firma = self.adesso()
        if firma != self.firma and self.firma is not None:
            self.base = "no"                             # accesso rifatto: «scaduto» del vecchio non vale piu'
        base, piano = self.chiede()
        self.segnato(base, piano)
        self.firma, self.presto = self.adesso(), False   # codex rinnova da solo il suo accesso: non e' un accesso nuovo
        return self.stato()

    def segna(self, tipo, riprende=None):
        super().segna(tipo, riprende)
        if tipo == "limite":
            self.detto = riprende is not None

    def altro(self):
        return {"modelli": self.modelli, "quota": self.quota} | ({} if self.detto else {"riprende": None})

    def modello(self, m):
        return isinstance(m, str) and bool(MODELLO.fullmatch(m))

    def scrive(self, l):
        testi, finali, uso, mandata = [], [], {}, []

        def ascolta(d):
            m, p = d.get("method"), d.get("params") or {}
            if m == "rawResponseItem/completed":         # ogni voce che il modello produce: solo parole e ragionamento
                x = p["item"]
                if x.get("type") not in ("message", "reasoning"):
                    raise Guaio("strumento")
            elif m in ("item/started", "item/completed"):
                x = p["item"]
                if x.get("type") not in ("userMessage", "agentMessage", "reasoning", "plan"):
                    raise Guaio("strumento")
                if m == "item/completed" and x["type"] == "agentMessage" and isinstance(x.get("text"), str):
                    testi.append(x["text"])
                    if x.get("phase") == "final_answer":
                        finali.append(x["text"])
            elif m == "thread/tokenUsage/updated":
                uso.update(p["tokenUsage"]["total"])
            elif m == "account/rateLimits/updated":      # il piano finisce mentre scrive e sul conto ci sono crediti: si taglia
                r = p["rateLimits"]
                if mandata and self.crediti and r.get("limitId") in (None, "codex") and any((r.get(k) or {}).get("usedPercent", 0) >= 100 for k in ("primary", "secondary")):
                    raise Guaio("extra_speso")

        try:
            with Codex(S.TEMPO, lambda: S.ancora(l["id"])) as c:
                base, piano = self.conto(c)
                self.segnato(base, piano)
                if base != "collegato":
                    return {"tipo": base}
                self.limiti(c)
                if not self.letta:                       # senza sapere quanto resta si rischierebbero i crediti
                    return {"tipo": "rete"}
                if self.limite:
                    return {"tipo": "extra" if self.extra else "limite", "riprende": self.limite if self.detto else None}
                avvio = c.chiedi("thread/start", {"model": l["modello"], "modelProvider": "openai", "ephemeral": True, "cwd": c.qui.name, "approvalPolicy": "never", "sandbox": "read-only",
                                                  "baseInstructions": BASE, "developerInstructions": l["sistema"], "isolatedDynamicTools": True, "dynamicTools": [], "environments": [],
                                                  "experimentalRawEvents": True})
                t = avvio.get("thread") or {}
                if avvio.get("isolatedDynamicTools") is not True or t.get("environments") != [] or t.get("ephemeral") is not True or t.get("modelProvider") != "openai":
                    return {"tipo": "impostazioni"}      # non ha preso l'isolamento: fermo prima che parta la richiesta
                mandata.append(True)
                c.chiedi("turn/start", {"threadId": t["id"], "input": [{"type": "text", "text": l["utente"]}], "effort": "low"}, ascolta)
                while True:
                    d = c.prossimo()
                    if d.get("method") == "turn/completed":
                        fine = d["params"]["turn"]
                        break
                    ascolta(d)
        except Guaio as e:
            x = str(e)
            if x == "scaduto":
                self.segna(x)
            return {"tipo": "risposta" if x == "errore" else x}
        except (LookupError, TypeError, AttributeError, OSError):
            return {"tipo": "risposta"}
        finally:
            self.firma, self.presto = self.adesso(), True    # la quota e' cambiata
        if fine.get("status") != "completed":
            x = tipo_errore((fine.get("error") or {}).get("codexErrorInfo"))
            self.segna(x if x in ("limite", "scaduto") else None, self.limite)
            return {"tipo": x, "riprende": self.limite if x == "limite" and self.detto else None}
        testo = "".join(finali or testi)
        if not testo.strip() or re.search(r"eyJ[\w-]{10,}\.eyJ|\brt_[\w-]{20}", testo):      # un gettone non deve poter uscire: nessuno strumento legge file
            return {"tipo": "risposta"}
        n = lambda k: intero(uso.get(k), 0, 10**8) or 0
        return {"ok": True, "testo": testo, "fine": "", "entrata": n("inputTokens"), "uscita": n("outputTokens")}


if __name__ == "__main__":
    S.main(Accesso)
