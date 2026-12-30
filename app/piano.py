"""Claude, Gemini e ChatGPT con l'abbonamento dell'utente: il lavoro lo fanno Claude Code, Antigravity CLI e Codex CLI originali, ognuno nel suo contenitore (claude/servente.py,
gemini/servente_gemini.py, codex/servente_codex.py). Da qui si vedono solo le code di file CLAUDE_CODA, GEMINI_CODA e CODEX_CODA, mai l'accesso. Un lavoro per volta per ognuno. Nessuna strada porta da qui
alle chiavi, ne' il contrario, ne' da un abbonamento all'altro."""
import contextlib, fcntl, json, os, re, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ID, MODELLI = "claude-piano", ("haiku", "sonnet", "opus")      # nomi brevi di Claude Code: ognuno e' l'ultima versione di quella famiglia
ACCESSI = ("collegato", "no", "scaduto", "limite", "altro", "guasto")
PIANI = {ID: {"servizio": "claude_piano", "nome": "Piano Claude", "coda": "CLAUDE_CODA", "di": "Claude", "programma": "Claude Code", "casa": "Anthropic", "avvia": "avvia claude", "conto": "questo abbonamento. Guardare il conto su claude.ai"},
         "gemini-piano": {"servizio": "gemini_piano", "nome": "Piano Gemini", "coda": "GEMINI_CODA", "di": "Gemini", "programma": "Antigravity", "casa": "Google", "avvia": "avvia gemini", "conto": "questo conto. Guardarlo su antigravity.google",
                          "modelli": r"gemini-[a-z0-9][a-z0-9.-]{0,60}", "preferiti": (r"-helium-medium$", r"-hydrogen-medium$", r"-flash-medium$", r"flash(?!.*lite)", r"-medium$")},      # Helium e Hydrogen li ha ogni piano: antigravity.google/docs/models, 29/12/2026
         "codex-piano": {"servizio": "codex_piano", "nome": "Piano ChatGPT", "coda": "CODEX_CODA", "di": "ChatGPT", "programma": "Codex", "casa": "OpenAI", "avvia": "avvia codex", "conto": "questo conto. Guardarlo su chatgpt.com",
                         "modelli": r"gpt-[a-z0-9][a-z0-9.-]{0,60}", "preferiti": (r"-luna$",)}}      # come codex/servente_codex.py. Luna e' il modello che consuma meno
SERVIZI = {p["servizio"]: i for i, p in PIANI.items()}
DINAMICI = tuple(i for i, p in PIANI.items() if "modelli" in p)      # l'elenco dei modelli e la quota li dice il programma
VIVO, TEMPO = 40, int(os.environ.get("TEMPO_CLAUDE", 600)) + 60


def _leggi(nome, massimo=4 << 20, chi=ID):
    """None se manca o non si legge. Nella cartella scrive anche l'altro contenitore: mai collegamenti, mai roba enorme."""
    try:
        with os.fdopen(os.open(Path(os.environ[PIANI[chi]["coda"]]) / nome, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            b = f.read(massimo + 1)
        d = json.loads(b) if len(b) <= massimo else None
        return d if isinstance(d, dict) else None
    except (KeyError, OSError, ValueError, RecursionError):
        return None


def stato(chi=ID):
    """{"accesso", "riprende", "piano", "extra"}, piu' {"modelli", "quota"} per Gemini e ChatGPT, che li dicono; None se il contenitore non e' mai stato acceso. «spento» = c'era un accesso, ma adesso non risponde."""
    d = _leggi("stato.json", 4096 if chi == ID else 16384, chi)
    if not d or d.get("accesso") not in ACCESSI or type(d.get("ora")) not in (int, float):
        return None
    vivo = time.time() - d["ora"] < VIVO
    return {"accesso": d["accesso"] if vivo or d["accesso"] == "no" else "spento", "riprende": d["riprende"] if type(d.get("riprende")) is int and 0 < d["riprende"] < 1 << 40 else None,
            "piano": d["piano"] if isinstance(d.get("piano"), str) and re.fullmatch(r"[a-z]{2,12}", d["piano"]) else None, "extra": d.get("extra") is True} | (_detti(d, PIANI[chi]["modelli"]) if chi in DINAMICI else {})


def _detti(d, forma):
    """Modelli e quota come li dice il programma: solo le forme attese."""
    m, q = d.get("modelli"), d.get("quota")
    return {"modelli": [x for x in m if isinstance(x, str) and re.fullmatch(forma, x)][:40] if isinstance(m, list) else [],
            "quota": [{"nome": x["nome"], "resta": x["resta"], "riprende": x["riprende"] if type(x.get("riprende")) is int and 0 < x["riprende"] < 1 << 40 else None} for x in q[:4]
                      if isinstance(x, dict) and x.get("nome") in ("5 ore", "settimana", "altro") and type(x.get("resta")) is int and 0 <= x["resta"] <= 100] if isinstance(q, list) else []}


def modelli(chi=ID):
    return list(MODELLI) if chi == ID else (stato(chi) or {}).get("modelli", [])


def consigliato(nomi, chi="gemini-piano"):
    """Dove l'elenco lo decide il piano: il primo dei preferiti che c'e', se no il primo dell'elenco. Gemini: prima i veloci a sforzo medio (lo sforzo alto finisce il piano prima)."""
    for r in PIANI[chi]["preferiti"]:
        if x := next((n for n in nomi if re.search(r, n)), None):
            return x
    return nomi[0] if nomi else None


def voce():
    """Le righe dell'elenco, come quelle di chiavi.py; vuoto finche' non c'e' un accesso."""
    return [{"id": i, "servizio": p["servizio"], "nome": p["nome"], "tipo": "abbonamento", "creata": None, "ultime3": "", "tetto_giorno": None, "tetto_mese": None, "origine": "ambiente"}
            for i, p in PIANI.items() if (stato(i) or {"accesso": "no"})["accesso"] != "no"]


def quando(ts):
    """«alle 15:45» di oggi, o «il 3/1 alle 9:00»."""
    try:
        d = datetime.fromtimestamp(ts, ZoneInfo(os.environ.get("FUSO") or "Europe/Rome"))
    except (ValueError, OSError, KeyError):
        d = datetime.fromtimestamp(ts, ZoneInfo("Europe/Rome"))
    return ("" if d.date() == datetime.now(d.tzinfo).date() else f"il {d.day}/{d.month} ") + f"alle {d:%H:%M}"


def errore(r, chi=ID):
    """(tipo, frase, attesa, persa) per ai.Guasto."""
    t, ts = r.get("tipo"), r.get("riprende")
    ts = ts if type(ts) is int and time.time() < ts < time.time() + 32 * 86400 else None
    solo, p = " Non ho usato nessun'altra chiave.", PIANI[chi]
    di, programma, casa, avvia = p["di"], p["programma"], p["casa"], p["avvia"]
    dal_pc = f" Sul PC lancia: {avvia}." + solo
    return {
        "spento": ("rete", f"Il contenitore di {di} è spento." + dal_pc),
        "no": ("accesso", f"L'abbonamento {di} non è collegato." + dal_pc),
        "scaduto": ("accesso", f"L'accesso all'abbonamento {di} è scaduto." + dal_pc),
        "altro": ("accesso", f"{programma} è entrato con un conto a consumo, non con un abbonamento: da qui non parte. Sul PC lancia «{avvia} esci», poi «{avvia}» e scegli l'abbonamento."),
        "permesso": ("accesso", f"{casa} non lascia usare {programma} con {p['conto']}." + solo),
        "limite": ("limite", f"Limite del piano {di} raggiunto: è lo stesso di {programma}. " + (f"Riparte {quando(ts)}." if ts else "Quando riparte non è stato detto.") + solo, ts and int(ts - time.time())),
        "extra": ("limite", "Limite del piano Claude raggiunto, e nel conto sono accesi i crediti extra: mi sono fermato per non farti pagare. Una richiesta già partita può averne usati. " + (f"Riparte {quando(ts)}." if ts else "Quando riparte non è stato detto.") + solo, ts and int(ts - time.time()), True) if chi == ID else (
            "limite", "Il piano ChatGPT è finito o quasi, e sul conto ci sono crediti che OpenAI userebbe da sola: non ho mandato niente. " + (f"Riparte {quando(ts)}." if ts else "Quando riparte non è stato detto.") + solo, ts and int(ts - time.time())),
        "extra_speso": ("limite", "Il piano ChatGPT è finito mentre scriveva, e sul conto ci sono crediti: ho fermato tutto. Questa richiesta può averne usati." + solo, None, True),
        "limite_modello": ("limite", "Limite del piano raggiunto per questo modello" + (f": riparte {quando(ts)}" if ts else "") + ". Un altro modello del piano può andare." + solo, ts and int(ts - time.time())),
        "modello": ("modello", "Il piano non ha questo modello. Sceglierne un altro dall'elenco."),
        "carico": ("carico", f"{di} è in difficoltà. Riprovare fra qualche minuto." + solo),
        "rete": ("rete", f"{programma} non raggiunge {casa}: controllare internet e riprovare." + solo),
        "occupata": ("troppe", f"{programma} sta già scrivendo un altro testo: uno per volta. Riprovare quando ha finito.", 60),
        "tempo": ("rete", f"{programma} non ha finito in tempo ed è stato fermato. Riprovare, o chiedere un testo più corto." + solo, None, True),
        "fermato": ("rete", "Il lavoro è stato interrotto a metà. Riprovare." + solo, None, True),
        "guasto": ("risposta", f"{programma} non risponde." + dal_pc),
        "strumento": ("rifiuto", f"{di} ha provato a usare uno strumento invece di scrivere: l'ho fermato e non ha toccato niente. Riprovare, o cambiare l'argomento." + solo, None, True),
        "impostazioni": ("risposta", f"{programma} non ha preso i divieti che gli do: non l'ho fatto lavorare." + dal_pc),
        "modelli": ("modello", f"Non so ancora quali modelli ha il piano {di}. In Collegamenti premi «Prova» sul {p['nome']}, poi riprova." + solo),
    }.get(t if isinstance(t, str) else "", ("risposta", f"{programma} ha risposto in modo incomprensibile. Riprovare fra poco." + solo, None, True))


@contextlib.contextmanager
def _turno(attesa, chi=ID):
    """True quando tocca a noi. Il lucchetto muore col processo."""
    limite = time.monotonic() + attesa
    with os.fdopen(os.open(Path(os.environ[PIANI[chi]["coda"]]) / "uno", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600), "w") as f:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > limite:
                    yield False
                    return
                time.sleep(.3)
        yield True


def chiedi(lavoro, attesa, chi=ID):
    """La risposta del servente, {"ok", ...}. `attesa` = secondi ad aspettare il proprio turno."""
    s = stato(chi)
    if not s or s["accesso"] == "spento":
        return {"tipo": "spento" if s else "no"}
    try:
        with _turno(attesa, chi) as mio:
            if not mio:
                return {"tipo": "occupata"}
            i, p = os.urandom(12).hex(), Path(os.environ[PIANI[chi]["coda"]]) / "lavoro.json"
            t = p.with_name("lavoro.part")
            t.unlink(missing_ok=True)
            with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
                json.dump({"id": i, "quando": time.time()} | lavoro, f)
            t.replace(p)
            try:
                limite = time.monotonic() + TEMPO
                while time.monotonic() < limite:
                    if (r := _leggi("esito.json", chi=chi)) and r.get("id") == i and r.get("finito") is True:
                        return r if r.get("ok") is True and (lavoro["cosa"] != "scrivi" or isinstance(r.get("testo"), str)) and (lavoro["cosa"] != "prova" or r.get("accesso") == "collegato") else (
                            {"tipo": r.get("accesso"), "riprende": (stato(chi) or {}).get("riprende")} if r.get("ok") else {k: r.get(k) for k in ("tipo", "riprende")})
                    if (stato(chi) or {"accesso": "spento"})["accesso"] == "spento":
                        return {"tipo": "fermato"}
                    time.sleep(.3)
                return {"tipo": "tempo"}
            finally:
                with contextlib.suppress(OSError):       # senza ordine il servente si ferma
                    p.unlink()
    except OSError:
        return {"tipo": "guasto"}
