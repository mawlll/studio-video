"""Servente di Antigravity CLI («agy»): l'unico contenitore che vede l'accesso al conto Google dell'utente (segreti_gemini/). Coda, tempi, ciclo e
stato sono quelli di claude/servente.py; qui c'e' solo quello che cambia. Il programma e' quello originale di Google, non modificato, in modo «headless»:
un testo per volta, chiesto da una persona, col conto di quella persona. Il gettone lo scrive e lo legge solo agy: qui se ne guarda la data.
agy e' un agente con strumenti, qui deve solo scrivere. Un agente senza strumenti e tutti i permessi negati: ognuno dei due basta da solo (collaudo, parte «vero»).
In piu' l'hook che nega tutto e --sandbox, che da soli non bastano: l'agy 1.6.5 con un conto Google finto l'hook lo carica e non lo chiama (con una chiave si'; il perche' non e'
accertato, col conto vero non e' provato), e in questo contenitore il suo recinto non si puo' creare. Se uno strumento parte lo stesso, agy viene fermato e il lavoro fallisce."""
import json, os, re, shutil, subprocess, time
from datetime import datetime
os.environ["ABBONAMENTO"] = "gemini"
import servente as S

CASA = S.CASA / ".gemini/antigravity-cli"                # HOME = segreti_gemini: la stessa di «avvia gemini»
CONFIG = S.CASA / ".gemini/config"
GETTONE = "antigravity-oauth-token"                      # senza portachiavi agy lo tiene in un file con questo nome
RESTA = ("installation_id", "jetski_state.pbtxt", "settings.json", "builtin", "cache")      # di agy; il resto, testi compresi, si butta dopo ogni lavoro
VIETATO = ["command(*)", "unsandboxed(*)", "read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "mcp(*)"]
IMPOSTAZIONI = {"useG1Credits": False, "agentMode": "", "toolPermission": "strict", "enableTerminalSandbox": True, "allowNonWorkspaceAccess": False, "sharedServer": "off",
                "disableSlashCommands": True, "showFeedbackSurvey": False, "notifications": False, "permissions": {"allow": [], "ask": [], "deny": VIETATO}}
NEGA = {"solo-testo": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": """printf '{"decision":"deny","reason":"solo testo"}'""", "timeout": 10}]}]}}
AGENTE = "---\nname: scrittore\ndescription: scrive testi, senza strumenti\nmainAgent: true\nsubagent: false\nexcludeDefaultComponents: true\ntools: []\n---\n"
MODELLO = re.compile(r"gemini-[a-z0-9][a-z0-9.-]{0,60}")      # solo Gemini: gli altri modelli del piano hanno termini di altri


def ambiente(t):
    """Lista chiusa: GEMINI_API_KEY e le altre strade a consumo non ci entrano mai. L'hook anche nella cartella di lavoro, che per il resto e' vuota."""
    (S.Path(t) / ".agents").mkdir()
    (S.Path(t) / ".agents/hooks.json").write_text(json.dumps(NEGA))
    return {"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": str(S.CASA), "AGY_CLI_DISABLE_AUTO_UPDATE": "true", "AGY_CLI_HIDE_ACCOUNT_INFO": "true"}


def prepara(sistema="Scrivi solo testo."):
    """Riscrive i divieti e i crediti spenti prima di ogni avvio di agy, e li rilegge. Se non sono come devono: errore, e agy non parte."""
    pulisci()
    (CONFIG / "agents").mkdir(parents=True, exist_ok=True); CASA.mkdir(parents=True, exist_ok=True)
    for f, x in ((CASA / "settings.json", json.dumps(IMPOSTAZIONI)), (CONFIG / "hooks.json", json.dumps(NEGA)), (CONFIG / "agents/scrittore.md", AGENTE + sistema)):
        f.write_text(x, "utf-8", newline="\n")
        if f.read_text("utf-8") != x:
            raise OSError("impostazioni")


def pulisci():
    """agy tiene conversazioni e registri: qui non servono a nessuno. Restano l'accesso e le sue cose."""
    shutil.rmtree(CONFIG, ignore_errors=True)
    for x in CASA.iterdir() if CASA.is_dir() else ():
        if x.name in RESTA or x.name.startswith(GETTONE):
            continue
        shutil.rmtree(x, ignore_errors=True) if x.is_dir() and not x.is_symlink() else x.unlink(missing_ok=True)


def secondi(x):
    """Secondi Unix da un'ora ISO futura, entro 32 giorni; altrimenti None."""
    try:
        t = int(datetime.fromisoformat(x).timestamp())
    except (TypeError, ValueError, OverflowError):
        return None
    return t if time.time() < t < time.time() + 32 * 86400 else None


def tipo_errore(testo, codice):
    """Dalle parole e dal codice di agy. Le parole restano qui."""
    t = testo.lower().replace("’", "'")
    for tipo, r in (("limite", r"exhausted your|quota (?:limit|reached|exhausted|exceeded)|usage limit|reached your [\w' -]{0,40}(?:limit|quota)"),
                    ("scaduto", r"expired or revoked|authentication (?:failed|required|expired)|sign in again|not (?:signed|logged) in"),
                    ("permesso", r"not eligible|verify your account|violation|not supported in your"),
                    ("modello", r"model selection|unknown model|model [^.]{0,80}(?:not found|not available|not exist|not support)")):
        if re.search(r, t):
            return tipo
    return {401: "scaduto", 403: "permesso", 404: "modello", 429: "carico"}.get(codice) or ("carico" if (codice or 0) >= 500 or re.search(r"overloaded|no capacity|unavailable", t)
            else "rete" if re.search(r"dial tcp|network|lookup|connect|timed out|timeout|plan model not specified", t) else "risposta")


def fra(t):
    """«reset after 1h59m» in secondi Unix; None se non c'e': mai un'ora inventata."""
    m = re.search(r"reset (?:after|in) ((?:\d{1,4}[dhms])+)", t.lower())
    return int(time.time()) + sum(int(n) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u] for n, u in re.findall(r"(\d+)([dhms])", m[1])) if m else None


class Accesso(S.Accesso):
    NOME, OGNI_GUASTO = "Antigravity", 60

    def __init__(self):
        super().__init__()
        if self.limite and self.limite > time.time() + 32 * 86400:      # stato rovinato: nessun limite dura tanto
            self.limite = None
        if (S.leggi(S.STATO) or {}).get("accesso") == "scaduto":      # vale anche dopo un riavvio: «avvia gemini esci» toglie stato.json
            self.base = "scaduto"
        self.modelli, self.quota, self.detto = [], [], self.limite is not None

    @staticmethod
    def adesso():
        try:
            return max((x.stat().st_mtime_ns for x in CASA.iterdir() if x.name.startswith(GETTONE)), default=None)
        except OSError:
            return None

    def chiede(self):
        """Solo «sei collegato?». Dell'uscita non si tiene altro: mai l'email."""
        try:
            prepara()
            codice, fuori = S.domanda(["agy", "login", "--status"], ambiente, 30, subprocess.STDOUT)
            t = fuori.decode("utf-8", "replace").lower()
            base = "collegato" if codice == 0 else "scaduto" if "expired or revoked" in t else "no" if "not signed in" in t else "guasto"
            if base == "no" and (self.base == "scaduto" or self.scaduto):  # agy butta da solo un accesso rifiutato: per la persona e' sempre scaduto
                base = "scaduto"
            return base, None
        except (OSError, subprocess.TimeoutExpired):
            return "guasto", None
        finally:
            pulisci()

    def guarda(self, pieno=True):
        """Se `pieno`, anche modelli e quota: agy li dice senza mandare richieste ai modelli."""
        s = super().guarda()
        if pieno:
            self.presto = False
            if s in ("collegato", "limite"):
                try:
                    prepara(); self.leggi_modelli(); self.leggi_quota()
                except OSError:
                    pass
                finally:
                    pulisci()
                self.firma = self.adesso()
        return self.stato()

    def leggi_modelli(self):
        with S.contextlib.suppress(OSError, subprocess.TimeoutExpired):
            codice, fuori = S.domanda(["agy", "models"], ambiente, 30)
            m = [r.split()[0] for r in fuori.decode("utf-8", "replace").splitlines() if r.strip()]      # tabulazione o spazi: la guida e il programma non dicono lo stesso
            m = [x for x in dict.fromkeys(m) if MODELLO.fullmatch(x) and "orchestrator" not in x][:40]      # l'orchestratore chiama altri agenti: qui verrebbe fermato
            if codice == 0 and m:
                self.modelli = m

    def leggi_quota(self):
        """[{"nome", "resta" (per cento), "riprende"}] del gruppo Gemini. Un limite a zero vale come limite raggiunto."""
        try:
            d = json.loads(S.domanda(["agy", "usage", "--json"], ambiente, 30)[1])
            r = []
            for g in d["command"]["data"]["groups"]:
                for b in g["buckets"] if "gemini" in g["name"].lower() else ():
                    f, w = b.get("remaining_fraction"), f"{b.get('window')} {b.get('name')}".lower()
                    if type(f) in (int, float) and 0 <= f <= 1 and b.get("disabled") is not True:
                        r.append({"nome": "settimana" if "week" in w else "5 ore" if re.search(r"\b5|five", w) else "altro", "resta": int(f * 100 + .001), "riprende": secondi(b.get("reset_time")), "finita": f <= 0})
        except (OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError, subprocess.TimeoutExpired):
            self.quota = []
            return
        self.quota = [{k: x[k] for k in ("nome", "resta", "riprende")} for x in r[:4]]
        if finite := [x["riprende"] for x in r if x["finita"]]:
            self.segna("limite", None if None in finite else max(finite))

    def segna(self, tipo, riprende=None):
        super().segna(tipo, riprende)
        if tipo == "limite":
            self.detto = riprende is not None

    def altro(self):
        return {"modelli": self.modelli, "quota": self.quota} | ({} if self.detto else {"riprende": None})

    def modello(self, m):
        return isinstance(m, str) and bool(MODELLO.fullmatch(m))

    def scrive(self, l):
        s = self.guarda(False)
        if s not in ("collegato", "limite"):             # col limite si prova: coi crediti spenti un rifiuto non costa
            return {"tipo": s}
        risultato, guaio, chiuso = None, {}, False

        def riga(r):
            nonlocal risultato, chiuso
            nudo = r.removeprefix(b"AGY_ERROR:")
            try:
                d = json.loads(nudo)
                if nudo != r:                            # la riga degli errori: codice vero e parole intere
                    guaio.update(d)
                    return None
                k = d.get("event")
                if k == "init":
                    chiuso = d["init"].get("permission_mode") == "strict"
                    if not chiuso:
                        return "impostazioni"            # non ha preso i divieti: fermo prima che parta la richiesta
                if k == "step_update" and (d["step_update"].get("step_type") in ("tool", "subagent") or {"tool_name", "tool_info", "subagent_info"} & set(d["step_update"])):
                    return "strumento"                   # anche un passo di tipo nuovo, se porta con se' uno strumento
                if k == "result":
                    risultato = d["result"]
                    return "fine"
            except (ValueError, AttributeError, LookupError, TypeError, RecursionError):
                return None
        try:
            prepara(l["sistema"])
            perche, _ = S.corri(l, ["agy", "--input-format", "text", "--output-format", "stream-json", "--model", l["modello"], "--agent", "scrittore", "--sandbox", "--disable-slash-commands", "--no-server",
                                    "--settings", json.dumps(IMPOSTAZIONI)], ambiente, l["utente"], riga, subprocess.STDOUT)
        finally:
            pulisci()
        self.firma, self.presto = self.adesso(), True    # agy rinnova da solo il suo accesso: non e' un accesso nuovo. E la quota e' cambiata
        if perche:
            return {"tipo": perche}
        if not isinstance(risultato, dict) or not isinstance(risultato.get("response"), str):
            return {"tipo": "risposta"}
        if risultato.get("status") == "SUCCESS" and not chiuso:      # non ha detto con che divieti lavorava: non ci si fida
            return {"tipo": "impostazioni"}
        if risultato.get("status") != "SUCCESS":
            parole, c = f"{risultato.get('error')} {guaio.get('short_error')}", guaio.get("error_code")
            x, riprende = tipo_errore(parole, c if type(c) is int else None), None
            if x == "limite":
                self.segna(x, fra(parole)); prepara(); self.leggi_quota(); pulisci()
                riprende = self.limite if self.detto else None
            else:
                self.segna(x)
            return {"tipo": x, "riprende": riprende}
        if not risultato["response"].strip() or re.search(r"ya29\.[\w-]{10}|\b1//0[\w-]{20}", risultato["response"]):      # un gettone non deve poter uscire: nessuno strumento legge file
            return {"tipo": "risposta"}
        self.segna(None)
        u = risultato.get("usage") if isinstance(risultato.get("usage"), dict) else {}
        n = lambda k: u[k] if type(u.get(k)) is int and 0 <= u[k] < 10**8 else 0
        return {"ok": True, "testo": risultato["response"], "fine": "", "entrata": n("input_tokens"), "uscita": n("output_tokens")}


if __name__ == "__main__":
    S.main(Accesso)
