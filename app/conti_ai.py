"""Conti dei servizi AI, una riga per richiesta in conti/ai_uso.jsonl. La stima si scrive PRIMA e la riga vera la sostituisce:
risposta persa o programma ucciso = la stima resta contata. Sono conti nostri: la fattura vera e' sul sito del servizio."""
import contextlib, fcntl, json, os, time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import chiavi, credito, progetto

LETTI = "dicembre 2026"       # quando i prezzi sono stati letti sui siti ufficiali (guide_servizi/)
PACIFICO, QUI = ZoneInfo("America/Los_Angeles"), ZoneInfo("Europe/Rome")
with contextlib.suppress(OSError, ValueError, KeyError):      # fuso scritto male: resta quello di Roma
    QUI = ZoneInfo(os.environ.get("FUSO") or "Europe/Rome")
# dollari per milione di token (entrata, uscita), dal giorno indicato. I nostri testi stanno sempre sotto le soglie oltre cui il prezzo sale.
DA_SEMPRE, DAL_2027 = 0, datetime(2027, 1, 1, tzinfo=PACIFICO).timestamp()
PREZZI = {
    "gemini": {"gemini-3.5-flash-lite": [(DA_SEMPRE, 0.30, 2.50)], "gemini-helium": [(DA_SEMPRE, 1.50, 7.50)],
               "gemini-3.1-flash-lite": [(DA_SEMPRE, 0.25, 1.50)], "gemini-2.5-flash-lite": [(DA_SEMPRE, 0.10, 0.40)],
               "gemini-3.8-flash-tts": [(DA_SEMPRE, 0.50, 9.0), (DAL_2027, 1.0, 18.0)],
               "gemini-3.8-flash-lite-tts": [(DA_SEMPRE, 0.50, 6.0), (DAL_2027, 1.0, 12.0)]},
    "openai": {"gpt-6-luna": [(DA_SEMPRE, 0.10, 0.50)], "gpt-6.1-terra": [(DA_SEMPRE, 1.0, 5.0)]},
    "claude": {"claude-haiku-5-5": [(DA_SEMPRE, 0.10, 0.50)], "claude-haiku-4-5-20251001": [(DA_SEMPRE, 1.0, 5.0)],
               "claude-sonnet-5-6": [(DA_SEMPRE, 2.0, 10.0)], "claude-opus-5-6": [(DA_SEMPRE, 4.0, 20.0)]},
    "grok": {"grok-4.3": [(DA_SEMPRE, 1.25, 2.50)], "grok-4.7": [(DA_SEMPRE, 2.0, 6.0)]},
    "deepseek": {"deepseek-flash": [(DA_SEMPRE, 0.15, 0.60)], "deepseek-v4-pro": [(DA_SEMPRE, 0.66, 1.98)]},      # il doppio nelle ore di punta
}


class Fuori(Exception):
    """La richiesta non parte. tipo: tetto, prezzo, contatore."""
    def __init__(self, tipo, testo):
        self.tipo = tipo
        super().__init__(testo)


def _punta(ts):
    """DeepSeek, ore care: lun-ven 01-04 e 06-10 UTC. I festivi cinesi non si guardano: semmai si conta di piu'."""
    u = datetime.fromtimestamp(ts, timezone.utc)
    return u.weekday() < 5 and (1 <= u.hour < 4 or 6 <= u.hour < 10)


def prezzo(servizio, modello, ts=None, massimo=False):
    """(entrata, uscita) per milione di token, None = non si sa."""
    if servizio in ("ollama", "locale", "claude_piano", "gemini_piano", "codex_piano"):     # l'abbonamento si paga a parte: qui si contano richieste e token
        return 0.0, 0.0
    ts = ts or time.time()
    p = next(((a, b) for da, a, b in reversed(PREZZI.get(servizio, {}).get(modello, [])) if ts >= da), None)
    return (p[0] * 2, p[1] * 2) if p and servizio == "deepseek" and (massimo or _punta(ts)) else p


def dollari(servizio, modello, entrata, uscita, ts=None, massimo=False):
    p = prezzo(servizio, modello, ts, massimo)
    return None if p is None else (entrata * p[0] + uscita * p[1]) / 1e6


def _file():
    return progetto.conti() / "ai_uso.jsonl"


@contextlib.contextmanager
def _blocco():
    """Fra processi. Anche quello di credito.py: la voce prenota sulle stesse chiavi e sullo stesso massimo."""
    with contextlib.ExitStack() as s:
        for n in (".ai_blocco", ".gemini_blocco"):
            fcntl.flock(s.enter_context(open(progetto.conti() / n, "a")), fcntl.LOCK_EX)
        yield


def _aggiungi(r):
    with open(_file(), "a", encoding="utf-8") as f:
        f.write("\n" + json.dumps(r) + "\n")         # a-capo prima: una riga troncata non rovina la nuova


def _righe(prove=False):
    """Righe buone, senza le stime gia' sostituite. File che non si legge = errore: chi controlla un tetto si ferma.
    `prove` = anche le righe «bene» delle prove riuscite: servono solo a dire se una chiave funziona."""
    try:
        testo = _file().read_text("utf-8", errors="replace")
    except FileNotFoundError:
        return []
    righe, chiuse = [], set()
    for x in testo.splitlines():
        try:
            r = json.loads(x)
            if "annulla" in r:
                chiuse.add(r["annulla"])
            elif r.get("bene"):
                if prove and isinstance(r["ts"], int) and isinstance(r["k"], str):
                    righe.append(r)
            elif isinstance(r["ts"], int) and isinstance(r["k"], str) and ("errore" in r or r["in"] + r["out"] + (r["usd"] or 0) >= 0):
                righe.append(r)
                chiuse.add(r.get("fine"))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return [r for r in righe if not r.get("pre") or r["pre"] not in chiuse]


def giro(servizio, adesso=None):
    """(inizio giorno, inizio mese, prossimo azzeramento del giorno). Gemini gira a mezzanotte del Pacifico, gli altri tetti sono nostri: ora di qui."""
    p = (adesso or datetime.now(timezone.utc)).astimezone(PACIFICO if servizio == "gemini" else QUI)
    g = p.replace(hour=0, minute=0, second=0, microsecond=0)
    return g.timestamp(), g.replace(day=1).timestamp(), g + timedelta(days=1)


def _voce():
    """Tutte le letture ad alta voce: [(ts, dollari, riga)]."""
    if credito._file().exists():
        credito._file().open("rb").close()           # credito.py tace se non legge: qui invece ci si ferma
    return [(r["ts"], credito.dollari(r) if r.get("pag") and "out" in r else 0.0, r) for r in credito._righe()]


def _insieme(v):
    """Le sigle che consumano lo stesso tetto: quelle a pagamento di .env ne hanno uno in comune, le altre ognuna il suo."""
    return (chiavi.da_env() | {v["id"]}) if v.get("origine") == "file" and v["tipo"] == "pagamento" else {v["id"]}


def _speso(chi, righe, voce, da):
    """`chi(k)` dice quali chiavi contano."""
    return sum(r.get("usd") or 0 for r in righe if r["ts"] >= da and chi(r["k"])) + sum(d for t, d, r in voce if t >= da and chi(r["k"]))


def paga(v, righe):
    """A pagamento adesso, oppure gia' stata: dire «gratuita» a una chiave non fa smettere Google di farla pagare, e non deve nasconderne la spesa."""
    return v["tipo"] == "pagamento" or v["tipo"] != "locale" and (v.get("pagata") is True or any(r["k"] == v["id"] and r.get("usd") for r in righe))


def massimo(righe, voce, usd, adesso=None):
    """Il tetto sopra a tutti i tetti, solo da .env: la spesa di tutte le chiavi della pagina insieme, anche tolte. Torna il motivo se si supera."""
    di_env = chiavi.da_env()
    gemini, qui = giro("gemini", adesso), giro("", adesso)
    for tetto, da, quando in zip(chiavi.massimi(), map(min, gemini[:2], qui[:2]), ("al giorno", "al mese")):
        gia = _speso(lambda k: k not in di_env, righe, voce, da)
        if gia + usd > tetto:
            return (f"Raggiunto il massimo {quando} di tutte le chiavi messe da qui: {gia:.3f} dollari su {tetto:.2f}. "
                    f"Si cambia solo sul PC, nel file .env: TETTO_MASSIMO_{'GIORNO' if quando == 'al giorno' else 'MESE'}.")
    return None


def prenota(v, modello, compito, entrata, uscita):
    """Prima di OGNI richiesta. Torna il numero della prenotazione, o alza Fuori: nel dubbio non si parte."""
    s, tetti = v["servizio"], (v["tetto_giorno"], v["tetto_mese"])
    r = {"ts": int(time.time()), "k": v["id"], "s": s, "m": modello, "c": compito, "pre": os.urandom(6).hex(), "in": int(entrata), "out": int(uscita), "usd": 0.0}
    try:
        with _blocco():
            righe, voce = _righe(), _voce()
            if paga(v, righe):
                for f in (_file(), credito._file()):
                    if progetto.rovinato(f):
                        raise Fuori("contatore", f"Il registro delle spese {f.name} è rovinato: mancano righe, quindi il tetto non si può controllare. Le chiavi a pagamento "
                                                 f"restano ferme finché non si sistema sul PC: il file è nella cartella {f.parent.name}.")
                r["usd"] = usd = dollari(s, modello, entrata, uscita, massimo=True)
                if usd is None:
                    raise Fuori("prezzo", f"Non si conosce il prezzo di {modello}: con una chiave che è, o è stata, a pagamento non parte. Scegliere un modello col prezzo.")
                if v.get("origine") != "file" and (no := massimo(righe, voce, usd)):
                    raise Fuori("tetto", no)
            usd, insieme = r["usd"], _insieme(v)
            da_giorno, da_mese, azzera = giro(s)
            for tetto, da, quando in ((tetti[0], da_giorno, f"si azzera {azzera.astimezone(QUI):%d/%m alle %H:%M}"), (tetti[1], da_mese, "si azzera il primo del mese")):
                gia = _speso(insieme.__contains__, righe, voce, da) if tetto is not None else 0
                if tetto is not None and gia + usd > tetto:
                    raise Fuori("tetto", f"Tetto di spesa raggiunto per «{v['nome']}»: {gia:.3f} dollari su {tetto:.2f}, questa richiesta "
                                         f"ne può costare {usd:.4f}; {quando}. Alzare il tetto o scegliere un altro servizio.")
            _aggiungi(r)
            if not any(x.get("pre") == r["pre"] for x in _righe()):
                raise OSError
    except OSError:
        raise Fuori("contatore", f"Il registro delle spese non si scrive: per prudenza non parte niente. Controllare la cartella {progetto.conti().name}.") from None
    return r["pre"]


def chiudi(v, modello, compito, pre, entrata, uscita, ms, usd=None, partita=None):
    """La riga vera al posto della stima. `usd` = costo detto dal servizio: vale il maggiore fra quello e il listino; `partita` = ora d'inizio, conta l'ora piu' cara delle due."""
    try:
        costa = paga(v, _righe())
    except OSError:
        costa = v["tipo"] != "locale"
    if not costa:
        usd = 0.0
    else:
        tutti = [dollari(v["servizio"], modello, entrata, uscita, t) for t in (partita or time.time(), time.time())]
        usd = max([x for x in (usd, *tutti) if x is not None], default=None)
    _prova(lambda: _aggiungi({"ts": int(time.time()), "k": v["id"], "s": v["servizio"], "m": modello, "c": compito, "fine": pre,
                              "in": int(entrata), "out": int(uscita), "usd": usd, "ms": int(ms)}))


def annulla(pre):
    """Rifiutata di sicuro, o mai partita."""
    _prova(lambda: _aggiungi({"annulla": pre}))


def errore(v, tipo):
    _prova(lambda: _aggiungi({"ts": int(time.time()), "k": v["id"], "s": v["servizio"], "errore": tipo}))


def bene(v):
    """Prova riuscita: da qui gli errori di prima non dicono piu' che la chiave e' rotta."""
    _prova(lambda: _aggiungi({"ts": int(time.time()), "k": v["id"], "s": v["servizio"], "bene": 1}))


ROTTA = ("chiave", "permesso", "credito", "tetto_servizio")      # errori che si ripetono finche' qualcuno non fa qualcosa


def _prova(f):
    """Dopo la richiesta il registro non deve far perdere il testo gia' pagato: senza riga vera resta la stima."""
    try:
        f()
    except OSError:
        pass


def giorni(righe, adesso=None, quanti=28):
    """Giorno per giorno, ora di qui: testi e letture ad alta voce di tutte le chiavi, anche tolte. Solo i giorni con qualcosa."""
    oggi, r = (adesso or datetime.now(timezone.utc)).astimezone(QUI).date(), {}
    voce = [(x["ts"], credito.dollari(x) if x.get("pag") else 0.0) for x in credito._righe() if "out" in x]
    for ts, campo, token, usd in [(x["ts"], "testi", x["in"] + x["out"], x.get("usd") or 0) for x in righe if "errore" not in x] + [(ts, "voce", 0, usd) for ts, usd in voce]:
        g = datetime.fromtimestamp(ts, QUI).date()
        if 0 <= (oggi - g).days < quanti:
            d = r.setdefault(g.isoformat(), {"testi": 0, "voce": 0, "token": 0, "usd": 0.0})
            d[campo] += 1; d["token"] += token; d["usd"] = round(d["usd"] + usd, 6)
    return {"fino": oggi.isoformat(), "quanti": quanti, "giorni": dict(sorted(r.items()))}


def riepilogo(voci, adesso=None):
    """Per ogni collegamento che scrive testi. I numeri che non si sanno sono None, mai inventati."""
    try:
        tutte, voci_ = _righe(True), _voce()
        righe = [r for r in tutte if "bene" not in r]
    except OSError:
        raise Fuori("contatore", f"Il registro delle spese non si legge: controllare la cartella {progetto.conti().name}.") from None
    esito, note = [], set()
    ora = (adesso or datetime.now(timezone.utc)).timestamp()
    for v in voci:
        if v["servizio"] in chiavi.MUTI:
            continue
        note.add(v["id"])
        g, m, azzera = giro(v["servizio"], adesso)
        voce = [x for x in voci_ if x[2]["k"] == v["id"]] if v["servizio"] == "gemini" else []
        insieme = _insieme(v)
        mie = [r for r in righe if r["k"] == v["id"] and r["ts"] <= ora + 60]
        lav, err = [r for r in mie if "errore" not in r], [r for r in mie if "errore" in r]
        d = {"id": v["id"], "servizio": v["servizio"], "nome": v["nome"], "tipo": v["tipo"]}
        for periodo, da, tetto in (("oggi", g, v["tetto_giorno"]), ("mese", m, v["tetto_mese"])):
            p = [r for r in lav if r["ts"] >= da]
            speso = _speso({v["id"]}.__contains__, mie, voce, da)
            comune = speso if len(insieme) == 1 else _speso(insieme.__contains__, righe, voci_, da)
            d[periodo] = {"richieste": len(p), "token_entrata": sum(r["in"] for r in p), "token_uscita": sum(r["out"] for r in p),
                          "secondi": round(sum(r.get("ms", 0) for r in p) / 1000, 1), "spesa": round(speso, 6), "tetto": tetto,
                          "resta": None if tetto is None else round(max(0, tetto - comune), 6), "errori": sum(r["ts"] >= da for r in err),
                          "stimate": sum("pre" in r for r in p), "senza_prezzo": sum(r["usd"] is None for r in p)}
        d["ultimo_uso"] = max([r["ts"] for r in lav] + [t for t, _, _ in voce], default=None)
        d["insieme"] = len(insieme)
        ult = max(err, key=lambda r: r["ts"], default=None)
        # l'ultima cosa successa, nell'ordine del registro: un errore che resta finche' qualcuno non fa qualcosa, o no
        fine = next((r for r in reversed(tutte) if r["k"] == v["id"] and (r.get("bene") or "in" in r or r.get("errore") in ROTTA)), None)
        d["guasta"] = fine["errore"] if fine and "errore" in fine and not any("out" in r and t > fine["ts"] for t, _, r in voce) else None
        d["ultimo_errore"] = ult and {"ts": ult["ts"], "tipo": ult["errore"]}
        d["esaurita"] = any(r["errore"] == "quota" and r["ts"] >= g for r in err)
        d["azzeramento"] = None if v["tipo"] == "locale" else azzera.astimezone(QUI).isoformat()
        if v["servizio"] == "gemini":
            oggi = [r for t, _, r in voce if t >= g]
            piena = any("esaurita" in r or "rifiutata" in r for r in oggi)
            n = sum("out" in r for r in oggi)
            limite = credito.LIMITE if v["tipo"] == "gratuita" else None
            d["voce"] = {"richieste_oggi": n, "richieste_mese": sum("out" in r for t, _, r in voce if t >= m), "limite": limite, "resta": None if limite is None else 0 if piena else max(0, limite - n),
                         "spesa_oggi": round(sum(x for t, x, _ in voce if t >= g), 6), "spesa_mese": round(sum(x for t, x, _ in voce if t >= m), 6)}
        esito.append(d)
    via = {p: {"richieste": 0, "voce": 0, "spesa": 0.0} for p in ("oggi", "mese")}      # chiavi tolte: testi e voce, col giro del loro servizio
    for r in righe:
        if r["k"] not in note and "errore" not in r:
            for p, da in zip(via, giro(r.get("s", ""), adesso)):
                if r["ts"] >= da:
                    via[p]["richieste"] += 1; via[p]["spesa"] += r.get("usd") or 0
    for t, usd, r in voci_:
        if r["k"] not in note and "out" in r:
            for p, da in zip(via, giro("gemini", adesso)):
                if t >= da:
                    via[p]["voce"] += 1; via[p]["spesa"] += usd
    tot = {p: {"richieste": via[p]["richieste"] + sum(d[p]["richieste"] for d in esito), "spesa": round(via[p]["spesa"] + sum(d[p]["spesa"] for d in esito), 6),
               "voce": via[p]["voce"] + sum(d["voce"][f"richieste_{p}"] for d in esito if "voce" in d)} for p in via}
    for x in via.values():
        x["spesa"] = round(x["spesa"], 6)
    return {"chiavi": esito, "scollegate": via, "totale": tot, "massimi": dict(zip(("giorno", "mese"), chiavi.massimi())),
            "storia": giorni(righe, adesso), "prezzi_letti": LETTI, "dimenticati": progetto.dimenticati(), "nota": "Contati da qui: la fattura vera e' sul sito del servizio."}
