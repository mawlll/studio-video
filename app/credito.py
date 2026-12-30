"""Contatore Gemini. Google non da' il credito residuo alla chiave: si contano le richieste fatte da qui.
Limite 10 al giorno per chiave gratuita (valore riportato negli errori di Google), azzerato a mezzanotte del Pacifico.
Prezzi a pagamento da aistudio.google.com/docs/pricing (dicembre 2026): servono solo come confronto."""
import fcntl, hashlib, json, os, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import progetto

LIMITE = 10
PAGA, TETTO = set(), 0.0          # chiavi a pagamento (messe da voce.py) e tetto in dollari al giorno, comune a quelle di .env
DELLA_PAGINA = set()              # sigle di tutte le chiavi della pagina, anche quelle che la voce non usa: non consumano il tetto di .env
MIE = set()                       # prenotazioni di questo programma: quanto ha speso lui, senza quello che fanno gli altri intanto
LIMITI = {}                       # chiave a pagamento messa dalla pagina -> (tetto al giorno, tetto al mese) suoi; None = senza
PACIFICO, ROMA = ZoneInfo("America/Los_Angeles"), ZoneInfo("Europe/Rome")


def _file():
    return progetto.conti() / "gemini_uso.jsonl"


def sigla(chiave):
    return hashlib.sha256(chiave.encode()).hexdigest()[:8]


def segna(chiave, uso=None, secondi=0.0, esaurita=False, rifiutata=0, fine=None, limite=""):
    """Mai un errore da qui: l'audio c'e' gia'. `fine` = prenotazione che questa riga sostituisce."""
    u = uso or {}
    r = {"ts": int(time.time()), "k": sigla(chiave)} | ({"esaurita": 1} | ({"limite": limite} if limite else {}) | ({"rifiutata": rifiutata} if rifiutata else {}) if esaurita or rifiutata else {
        **({"pag": 1} if chiave in PAGA else {}), **({"fine": fine} if fine else {}),
        "in": int(u.get("promptTokenCount") or 0), "out": int(u.get("candidatesTokenCount") or secondi * 25)})
    if not _aggiungi(r):
        print("ATTENZIONE: contatore non aggiornato")


def _aggiungi(r):
    try:
        with open(_file(), "a", encoding="utf-8") as f:
            f.write("\n" + json.dumps(r) + "\n")   # a-capo prima: una riga troncata non rovina la nuova
        return True
    except OSError:
        return False


def dollari(r):
    a, b = (0.5, 9) if r["ts"] < datetime(2027, 1, 1, tzinfo=PACIFICO).timestamp() else (1, 18)
    return (r["in"] * a + r["out"] * b) / 1e6


def _righe():
    righe, chiuse = [], set()
    try:
        for x in _file().read_text("utf-8", errors="replace").splitlines():
            try:
                r = json.loads(x)
                if isinstance(r, dict) and "annulla" in r:
                    chiuse.add(r["annulla"])
                    continue
                if {k: type(r[k]) for k in ("ts", "k")} == {"ts": int, "k": str} and ("esaurita" in r or r["in"] + r["out"] >= 0):
                    righe.append(r)
                    chiuse.add(r.get("fine"))
            except (ValueError, KeyError, TypeError):
                continue          # riga rovinata: si salta
    except OSError:
        pass
    return [r for r in righe if not r.get("pre") or r["pre"] not in chiuse]


def speso(righe, da=0, mia=lambda k: True):
    return sum(dollari(r) for r in righe if r.get("pag") and "out" in r and r["ts"] >= da and mia(r["k"]))


def spesa_mia():
    """Dollari spesi da questo programma: le richieste chiuse coi numeri veri, quelle perse con la stima."""
    return sum(dollari(r) for r in _righe() if r.get("pre") in MIE or r.get("fine") in MIE)


def testi(da=0, mia=lambda k: True):
    """Quanto hanno speso i testi (conti_ai.py) sulle chiavi Gemini. Registro che non si legge = OSError: chi controlla il tetto si ferma."""
    import conti_ai
    return sum(r.get("usd") or 0 for r in conti_ai._righe() if r.get("s") == "gemini" and r["ts"] >= da and mia(r["k"]))


def _tetti(chiave):
    """(chi conta insieme, [(tetto, da quando)]). Una chiave della pagina ha i suoi tetti; quelle di .env ne hanno uno in comune."""
    import conti_ai
    giorno, mese, _ = conti_ai.giro("gemini")
    if chiave in LIMITI:
        return (lambda k: k == sigla(chiave)), [(t, da) for t, da in zip(LIMITI[chiave], (giorno, mese)) if t is not None]
    a_parte = set(map(sigla, LIMITI)) | DELLA_PAGINA
    return (lambda k: k not in a_parte), [(TETTO, giorno)]


def _massimo(chiave, usd):
    """Il tetto sopra a tutti, solo da .env: vale per le chiavi della pagina, testi e voce insieme."""
    if chiave not in LIMITI:
        return False
    import conti_ai
    return bool(conti_ai.massimo(conti_ai._righe(), conti_ai._voce(), usd))


def prenota(chiave, ingresso, uscita):
    """Prima di ogni richiesta a pagamento: la stima si scrive PRIMA, e la riga vera la sostituisce. Risposta persa o programma
    ucciso = la stima resta contata. Nel tetto anche i testi scritti con la stessa chiave. None = fuori dal tetto, oppure il contatore non si scrive (fallisce chiuso)."""
    r = {"ts": int(time.time()), "k": sigla(chiave), "pag": 1, "pre": os.urandom(6).hex(), "in": int(ingresso), "out": int(uscita)}
    try:
        with open(progetto.conti() / ".gemini_blocco", "w") as bl:      # comune a tutti i progetti
            fcntl.flock(bl, fcntl.LOCK_EX)
            import conti_ai
            for f in (_file(), conti_ai._file()):
                if progetto.rovinato(f):
                    print(f"ATTENZIONE: registro delle spese {f.name} rovinato: chiavi a pagamento ferme finché non si sistema")
                    return None
            mia, tetti = _tetti(chiave)
            if any(speso(_righe(), da, mia) + testi(da, mia) + dollari(r) > t for t, da in tetti) or _massimo(chiave, dollari(r)) or not _aggiungi(r):
                return None
            MIE.add(r["pre"])
            return r["pre"] if any(x.get("pre") == r["pre"] for x in _righe()) else None
    except OSError:
        return None


def annulla(pre):
    """Richiesta rifiutata o mai partita: la stima non conta."""
    if pre:
        _aggiungi({"annulla": pre})


def stato(chiavi, adesso=None):
    p = (adesso or datetime.now(PACIFICO)).astimezone(PACIFICO)
    giorno = p.replace(hour=0, minute=0, second=0, microsecond=0)
    righe = _righe()
    oggi = [r for r in righe if r["ts"] >= giorno.timestamp()]
    usate = []
    for k in map(sigla, chiavi):
        mie = [r for r in oggi if r["k"] == k]
        usate.append(LIMITE if any("esaurita" in r for r in mie) else min(LIMITE, len(mie)))
    lette = [r for r in righe if "out" in r]
    # rifiutata = l'ultima parola di Google su quella chiave (es. 403: progetto senza livello gratuito)
    ultime = {r["k"]: r for r in righe}
    no = [i for i, k in enumerate(map(sigla, chiavi), 1) if ultime.get(k, {}).get("rifiutata")]
    for i in no:
        usate[i - 1] = LIMITE
    return {"rifiutate": no, "usate": usate, "restano": LIMITE * len(chiavi) - sum(usate),
            "reset": (giorno + timedelta(days=1)).astimezone(ROMA).strftime("%d/%m %H:%M"),
            "richieste": len(lette), "minuti": sum(r["out"] for r in lette) / 25 / 60, "dollari": sum(map(dollari, lette))}


def mostra(chiavi):
    if progetto.CONTI:
        for n in progetto.dimenticati():
            print(f"ATTENZIONE: uscite/{n} esiste ancora e non si conta: i registri delle spese ora stanno in conti/. Lanciare avvia, che li unisce")
    s = stato([k for k in chiavi if k not in PAGA])
    chiavi = [k for k in chiavi if k not in PAGA]
    print(f"GEMINI oggi: restano circa {s['restano']} richieste su {LIMITE * (len(chiavi) - len(s['rifiutate']))} "
          f"(usate per chiave: {', '.join(map(str, s['usate'])) or 'nessuna chiave'}), si azzera {s['reset']} ora italiana")
    if s["rifiutate"]:
        print(f"ATTENZIONE: chiave {', '.join(map(str, s['rifiutate']))} rifiutata da Google (non valida o senza livello gratuito): toglierla dal .env")
    print(f"GEMINI in tutto: {s['richieste']} richieste, {s['minuti']:.1f} minuti di voce. "
          f"Tutto a pagamento sarebbero {s['dollari']:.3f} dollari")
    if PAGA:
        r = _righe()
        ultime = {x["k"]: x.get("rifiutata") for x in r}
        for c in sorted({ultime[k] for k in map(sigla, PAGA) if ultime.get(k)}):
            print("ATTENZIONE: chiave a pagamento col credito esaurito: ricaricarlo in AI Studio, Fatturazione" if c == 402 else
                  f"ATTENZIONE: chiave a pagamento rifiutata da Google ({c}): guardare AI Studio, Fatturazione")
        da = datetime.now(PACIFICO).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        try:
            scritti = f"{testi(da):.3f}"
        except OSError:
            scritti = "non si legge quanto"
        print(f"A PAGAMENTO: spesi da qui {speso(r):.3f} dollari in tutto, {speso(r, da):.3f} oggi (tetto {TETTO:.2f} al giorno per le chiavi di .env"
              + (", suo per quelle della pagina" if LIMITI else "") + f"). Testi con le chiavi Gemini oggi: {scritti}, nello stesso tetto. Saldo vero: AI Studio, Fatturazione")
    print("Conta solo le richieste di questo progetto: quelle di altri programmi sulle stesse chiavi non si vedono da qui.")
