"""Collegamenti: le chiavi dei servizi, solo in entrata. La pagina esposta usa SOLO il pezzo «web» qui sotto (sigilla), che ha
bisogno della libreria cryptography e di nient'altro del progetto; tutto il resto e' dell'operaio, unico con la chiave privata.
Su disco (segreti_collegamenti/collegamenti.json) ogni chiave sta in una busta chiusa per l'operaio: chi legge solo quel file non la vede.
Le chiavi di .env e segreti/telegram.env si vedono come «da file»: qui non si copiano e non si cambiano."""
import base64, json, os, time
from datetime import date


# --- web: inizio (copiabile da solo) ---
def _segreto(privata, sua, effimera, pubblica):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    k = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"studio-video busta 1" + effimera + pubblica).derive(privata.exchange(sua))
    return ChaCha20Poly1305(k)


def sigilla(pubblica, chiave, servizio):
    """Busta che apre solo l'operaio: X25519 usa e getta + ChaCha20-Poly1305, legata al servizio e all'ora, sempre lunga uguale."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    dentro = json.dumps({"c": chiave, "t": int(time.time())}).encode()
    if len(dentro) > 600:
        raise ValueError("chiave troppo lunga")
    p, e = base64.urlsafe_b64decode(pubblica), X25519PrivateKey.generate()
    eff = e.public_key().public_bytes_raw()
    # nonce fisso: la chiave di cifratura vale per una busta sola
    c = _segreto(e, X25519PublicKey.from_public_bytes(p), eff, p).encrypt(b"\0" * 12, dentro.ljust(600), servizio.encode())
    return base64.urlsafe_b64encode(b"\1" + eff + c).decode()
# --- web: fine ---


import contextlib, fcntl, hashlib, ipaddress, re
from pathlib import Path
from urllib.parse import urlsplit
import piano

# cartella sua: la voce deve leggere queste chiavi senza vedere i segreti di YouTube
SEGRETI = Path(os.environ.get("COLLEGAMENTI") or os.environ.get("SEGRETI", "/segreti"))
# servizio: nome, ha un livello gratuito
SERVIZI = {"gemini": ("Google Gemini", True), "openai": ("OpenAI", False), "claude": ("Claude a consumo", False), "grok": ("Grok", False),
           "deepseek": ("DeepSeek", False), "telegram": ("Telegram", True), "pixabay": ("Pixabay", True), "coverr": ("Coverr", True), "pexels": ("Pexels", True), "buffer": ("Buffer", True), "cloudflare": ("Cloudflare Workers AI", True)}      # buffer: porta gli Short su TikTok, app/tiktok.py
IMMAGINI = {"pixabay", "coverr", "pexels", "cloudflare"}      # foto e clip per i video (cloudflare le genera): app/immagini.py
MUTI = {"telegram", "buffer"} | IMMAGINI                           # non scrivono testi: niente conti, niente modelli, mai predefiniti
FONTI_LIBERE = ("commons", "openverse", "met", "cleveland", "aic", "nasa", "controllo")     # senza chiave, accese di serie: qui si ricorda solo quali sono spente. «controllo» = le miniature a Gemini, app/occhio.py
GOOGLE = r'^ya29\.|"ya29\.|refresh_token|^"?1//0|^4/0[\w-]'      # gettoni e codici di accesso di Google, non chiavi. Come pannello/collegamenti.py
OPENAI = r'^eyJ[\w-]+\.[\w-]+\.|"auth_mode"|"id_token"|"account_id"|^rt_[\w-]{20}'      # accesso di un conto ChatGPT (gettoni o auth.json), non una chiave. Come pannello/collegamenti.py
TETTO_GIORNO, TETTO_MESE = 0.50, 5.0      # dollari, di serie per ogni chiave a pagamento


def massimi():
    """(giorno, mese) in dollari, per TUTTE le chiavi della pagina messe insieme. Solo dal file .env del PC: la pagina non li cambia, nemmeno se bucata."""
    r = []
    for nome, serie in (("TETTO_MASSIMO_GIORNO", 5.0), ("TETTO_MASSIMO_MESE", 20.0)):
        try:
            x = float((os.environ.get(nome) or str(serie)).replace(",", "."))
        except ValueError:
            x = serie
        r.append(x if 0 <= x <= 1000 else serie)         # anche nan: scritto male = quello di serie
    return tuple(r)


BUSTA_SCADE = 30 * 60
STRANI = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\u00ad\ud800-\udfff\U000e0000-\U000e007f]")      # anche mezzi caratteri e segni invisibili
CAMPI = {"id", "servizio", "nome", "tipo", "creata", "ultime4", "tetto_giorno", "tetto_mese", "busta"}      # su disco si chiama ancora «ultime4», ma ne tiene 3
SCADONO = {"buffer"}                                     # chiavi con una data di scadenza che il servizio non dice: la si puo' correggere (campo «scade»)


class Errore(Exception):
    """Testo gia' pronto per chi legge: mai dentro una chiave."""


@contextlib.contextmanager
def _blocco():
    with open(SEGRETI / ".collegamenti.blocco", "a") as b:
        fcntl.flock(b, fcntl.LOCK_EX)
        yield


def _scrivi(p, testo):
    t = p.with_name(p.name + ".part")
    t.unlink(missing_ok=True)
    with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(testo)
        f.flush(); os.fsync(f.fileno())
    t.replace(p)


def _privata():
    """Sotto blocco se puo' doverla creare. Nasce al primo uso; se sparisce quando ci sono gia' chiavi non se ne fa un'altra di nascosto."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    f = SEGRETI / "operaio.chiave"
    if not f.exists():
        if _leggi()["chiavi"]:
            raise Errore("Manca operaio.chiave (cartella segreti_collegamenti): rimetterla dalla copia, oppure scollegare tutto e ricollegare.")
        _scrivi(f, base64.urlsafe_b64encode(X25519PrivateKey.generate().private_bytes_raw()).decode())
    try:
        return X25519PrivateKey.from_private_bytes(base64.urlsafe_b64decode(f.read_text("ascii").strip()))
    except (OSError, ValueError):
        raise Errore("operaio.chiave (cartella segreti_collegamenti) non si legge: rimetterla dalla copia.") from None


def _pub(privata):
    return base64.urlsafe_b64encode(privata.public_key().public_bytes_raw()).decode()


def pubblica():
    """Quella da dare alla pagina: non e' un segreto."""
    with _blocco():
        return _pub(_privata())


def _apri(privata, busta, servizio, scade=None):
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    try:
        b = base64.b64decode(busta, b"-_", validate=True)
        if len(b) != 649 or b[0] != 1:
            raise ValueError
        d = json.loads(_segreto(privata, X25519PublicKey.from_public_bytes(b[1:33]), b[1:33], privata.public_key().public_bytes_raw())
                       .decrypt(b"\0" * 12, b[33:], servizio.encode()))
        chiave, quando = d["c"], d["t"]
    except (InvalidTag, ValueError, KeyError, TypeError, AttributeError):
        raise Errore("Busta della chiave non valida: ricaricare la pagina e incollare di nuovo.") from None
    if scade and not -60 <= time.time() - quando <= scade:
        raise Errore("Chiave incollata troppo tempo fa: incollarla di nuovo.")
    return chiave


def apri(busta, servizio, scade=BUSTA_SCADE):
    with _blocco():
        return _apri(_privata(), busta, servizio, scade)


def sigla(chiave):
    """Come credito.py: stessa chiave = stessa sigla, cosi' togliere e rimettere una chiave non azzera i suoi conti."""
    return hashlib.sha256(chiave.encode()).hexdigest()[:8]


def riconosci(chiave):
    """Servizi possibili dal prefisso; vuoto = non si sa (DeepSeek non dichiara il suo)."""
    for r, s in ((r"sk-ant-", ["claude"]), (r"xai-", ["grok"]), (r"AIza|AQ\.", ["gemini"]), (r"\d{6,}:[\w-]{30,}$", ["telegram"]), (r"\d{5,10}-[0-9a-f]{20,40}$", ["pixabay"]),
                 (r"sk-proj-", ["openai"]), (r"sk-", ["openai", "deepseek"])):
        if re.match(r, chiave):
            return s
    return []


def avviso(servizio, chiave):
    """Non blocca: i prefissi non sono promessi da nessuno. Le chiavi di amministrazione invece si rifiutano in `aggiungi`."""
    r = riconosci(chiave)
    if r and servizio not in r:
        return f"Questa sembra una chiave di {' o '.join(SERVIZI[x][0] for x in r)}, non di {SERVIZI[servizio][0]}: controllare."
    if not r and servizio not in ("deepseek", "gemini", "coverr", "pexels", "buffer", "cloudflare"):
        return f"Non ha la forma solita di una chiave di {SERVIZI[servizio][0]}: controllare di averla copiata tutta."
    return ""


def _leggi():
    try:
        d = json.loads((SEGRETI / "collegamenti.json").read_text("utf-8"))
        if not isinstance(d["chiavi"], list) or not all(isinstance(c, dict) and CAMPI <= set(c) and c["servizio"] in SERVIZI for c in d["chiavi"]):
            raise ValueError
        for c in d["chiavi"]:
            c["ultime4"] = str(c["ultime4"])[-3:]              # archivi di prima: ne tenevano 4
        return {"predefinita": d.get("predefinita"), "chiavi": d["chiavi"]}
    except FileNotFoundError:
        return {"predefinita": None, "chiavi": []}
    except (OSError, ValueError, KeyError, TypeError):
        raise Errore("collegamenti.json (cartella segreti_collegamenti) non si legge: rimetterlo dalla copia.") from None


def _salva(d):
    _scrivi(SEGRETI / "collegamenti.json", json.dumps(d, ensure_ascii=False, indent=1))


def _tetto(x, mese=False):
    """Una chiave a pagamento della pagina ha sempre i suoi due tetti: «nessun tetto» non esiste."""
    massimo = massimi()[mese]
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= massimo:
        raise Errore(f"Tetto {'al mese' if mese else 'al giorno'}: un numero di dollari fra 0 e {massimo:g}. Il massimo si cambia solo sul PC, nel file .env: "
                     f"{'TETTO_MASSIMO_MESE' if mese else 'TETTO_MASSIMO_GIORNO'}.")
    return round(float(x), 4)


def _data(x):
    """Una data AAAA-MM-GG vera, o niente."""
    try:
        return x if isinstance(x, str) and re.fullmatch(r"20\d\d-\d\d-\d\d", x) and date.fromisoformat(x) else None
    except ValueError:
        return None


def _pagante(c):
    """Quello che vale per una chiave della pagina. Un archivio vecchio senza tetti prende quelli di serie."""
    v = {k: c[k] for k in CAMPI - {"busta", "ultime4"}} | {"ultime3": c["ultime4"], "origine": "pagina", "pagata": c["tipo"] == "pagamento" or c.get("pagata") is True, "voce": c.get("voce") is True}
    if c["servizio"] in SCADONO and _data(c.get("scade")):
        v["scade"] = c["scade"]
    if c["tipo"] == "pagamento":
        for k, serie, massimo in zip(("tetto_giorno", "tetto_mese"), (TETTO_GIORNO, TETTO_MESE), massimi()):
            v[k] = min(serie if c[k] is None else c[k], massimo)
    return v


def _doppio(d, servizio, nome, i=None):
    if any(x["servizio"] == servizio and x["id"] != i and x["nome"].casefold() == nome.casefold() for x in _tutte(d)):
        raise Errore(f"Hai già una chiave {SERVIZI[servizio][0]} che si chiama «{nome}»: dalle un altro nome, o non le distingui più.")


def _nome(x):
    x = STRANI.sub("", x).strip() if isinstance(x, str) else ""
    if not 1 <= len(x) <= 40:
        raise Errore("Nome della chiave: da 1 a 40 caratteri.")
    if len(x) >= 20 and re.search(r"\S{20,}", x):       # incollata nella casella sbagliata: finirebbe in chiaro
        raise Errore("Nome della chiave: parole corte. La chiave va nella sua casella.")
    return x


def _tipo(servizio, tipo):
    if tipo not in ("gratuita", "pagamento"):
        raise Errore("Tipo: gratuita oppure pagamento.")
    if tipo == "gratuita" and not SERVIZI[servizio][1]:
        raise Errore(f"{SERVIZI[servizio][0]} non ha un livello gratuito: segnarla come a pagamento, con il suo tetto.")
    return tipo


# ---- chiavi gia' nei file del PC e servizi locali: solo lettura ----

def _da_file():
    """[(voce, chiave)]. Il tetto della chiave Gemini a pagamento e' quello di GEMINI_TETTO_GIORNO."""
    r = []

    def metti(servizio, tipo, chiave, nome, giorno=None):
        if chiave and all(chiave != c for _, c in r):
            r.append(({"id": sigla(chiave), "servizio": servizio, "nome": nome, "tipo": tipo, "creata": None, "ultime3": chiave[-3:],
                       "tetto_giorno": giorno, "tetto_mese": None, "origine": "file"}, chiave))
    paga = [x.strip() for x in os.environ.get("GEMINI_API_KEY_PAGAMENTO", "").split(",") if x.strip()]
    try:
        tetto = min(20.0, max(0.0, float(os.environ.get("GEMINI_TETTO_GIORNO") or 0)))
    except ValueError:
        tetto = 0.0
    for i, c in enumerate(paga, 1):
        metti("gemini", "pagamento", c, "Pagamento dal PC" + (f" {i}" if i > 1 else ""), tetto)
    for i, c in enumerate([x.strip() for x in os.environ.get("GEMINI_API_KEY", "").split(",") if x.strip()], 1):
        metti("gemini", "gratuita", c, f"Gratuita dal PC {i}")
    try:
        for x in Path(os.environ.get("TG_FILE") or Path(os.environ.get("SEGRETI", "/segreti")) / "telegram.env").read_text("utf-8-sig").splitlines():
            k, _, v = x.partition("=")
            if k.strip() == "TELEGRAM_TOKEN":
                metti("telegram", "gratuita", v.strip().strip('"'), "Bot dal PC")
    except (OSError, ValueError):
        pass
    return r


def _indirizzo(u):
    """Solo http(s) verso questo PC o la rete di casa: i testi non escono, e la spesa 0 e' vera."""
    try:
        p = urlsplit(u.strip().rstrip("/"))
        p.port
    except ValueError:
        return None
    try:
        casa = ipaddress.ip_address(p.hostname or "").is_private
    except ValueError:
        casa = p.hostname in ("localhost", "host.docker.internal")
    return f"{p.scheme}://{p.netloc}" if p.scheme in ("http", "https") and casa and "@" not in p.netloc and not p.path.strip("/") else None


def locali():
    """Indirizzi SOLO dall'ambiente: OLLAMA_URL=http://host:11434 e LOCALI=«LM Studio=http://host:1234,altro=...»"""
    r = []
    for servizio, pezzo in [("ollama", "Ollama=" + os.environ.get("OLLAMA_URL", ""))] + [("locale", x) for x in os.environ.get("LOCALI", "").split(",")]:
        nome, _, u = pezzo.partition("=")
        if u.strip() and (u := _indirizzo(u)):
            nome = STRANI.sub("", nome).strip()[:40] or "Locale"
            r.append({"id": "ollama" if servizio == "ollama" else "locale-" + sigla(nome), "servizio": servizio, "nome": nome, "tipo": "locale",
                      "creata": None, "ultime3": "", "tetto_giorno": None, "tetto_mese": None, "origine": "ambiente", "url": u})
    return r


def canale():
    """(canale Telegram scelto in .env, scritto bene). Senza canale non si manda niente: nessuno di serie."""
    x = os.environ.get("TG_CANALE", "").strip()
    return x, bool(re.fullmatch(r"@[A-Za-z]\w{3,31}|-\d{5,20}", x, re.A))


# ---- archivio ----

def _tutte(d):
    da_file = [v for v, _ in _da_file()]
    visti = {v["id"] for v in da_file}
    return da_file + [_pagante(c) for c in d["chiavi"] if c["id"] not in visti] + locali() + piano.voce()


def elenco():
    """Tutto quello che si puo' mostrare: mai la chiave, mai la busta, mai l'indirizzo dei locali."""
    d = _leggi()
    return [{k: v for k, v in x.items() if k != "url"} | {"predefinita": x["id"] == d["predefinita"], "modificabile": x["origine"] == "pagina"}
            for x in _tutte(d)]


def voce(i=None):
    """La voce con quell'id; senza id, la predefinita. Mai un ripiego su un'altra."""
    d = _leggi()
    i = i or d["predefinita"]
    if not i:
        raise Errore("Nessun servizio scelto: sceglierne uno, o metterne uno predefinito in Collegamenti.")
    for x in _tutte(d):
        if x["id"] == i:
            return x
    raise Errore("Questo collegamento non c'è più: sceglierne un altro.")


def valore(i):
    """La chiave in chiaro: solo per chi fa la richiesta, mai da stampare."""
    for v, c in _da_file():
        if v["id"] == i:
            return c
    for c in _leggi()["chiavi"]:                         # senza blocco: si legge e basta, e chi legge puo' avere la cartella in sola lettura
        if c["id"] == i:
            return _apri(_privata(), c["busta"], c["servizio"])
    raise Errore("Questo collegamento non c'è più: sceglierne un altro.")


def da_env():
    """Le sigle delle chiavi Gemini a pagamento di .env: hanno un tetto solo, in comune."""
    return {v["id"] for v, _ in _da_file() if v["tipo"] == "pagamento"}


def aggiungi(servizio, nome, tipo, busta, tetto_giorno=None, tetto_mese=None, predefinita=False, voce=False):
    """Torna (voce, avviso)."""
    if servizio not in SERVIZI:
        raise Errore("Servizio sconosciuto.")
    nome, tipo = _nome(nome), _tipo(servizio, tipo)
    giorno, mese = None, None
    if tipo == "pagamento":
        serie = [min(a, b) for a, b in zip((TETTO_GIORNO, TETTO_MESE), massimi())]
        giorno, mese = _tetto(serie[0] if tetto_giorno is None else tetto_giorno), _tetto(serie[1] if tetto_mese is None else tetto_mese, True)
    with _blocco():
        priv, d = _privata(), _leggi()
        chiave = _apri(priv, busta, servizio, BUSTA_SCADE)
        chiave = chiave.strip() if isinstance(chiave, str) else ""
        if not re.fullmatch(r"[\x21-\x7e]{8,400}", chiave):
            raise Errore("Chiave non valida: incollarla intera, senza spazi in mezzo.")
        if re.search(r"sk-ant-o[ar]t", chiave):
            raise Errore("Questo è l'accesso di un abbonamento Claude, non una chiave: qui non si incolla mai. L'abbonamento si collega dal PC.")
        if re.search(OPENAI, chiave):
            raise Errore("Questo è l'accesso di un conto ChatGPT, non una chiave: qui non si incolla mai. L'abbonamento si collega dal PC.")
        if re.search(GOOGLE, chiave):
            raise Errore("Questo è l'accesso di un conto Google, non una chiave: qui non si incolla mai. L'abbonamento si collega dal PC.")
        if re.match(r"sk-admin-|sk-ant-admin", chiave):
            raise Errore("Questa è una chiave di amministrazione: può troppo. Crearne una normale.")
        if servizio == "cloudflare" and not re.fullmatch(r"[0-9a-f]{32}:[\w-]{20,200}", chiave, re.A):
            raise Errore("Servono l'Account ID (32 fra lettere a-f e numeri) e il token di Workers AI.")
        if servizio == "telegram" and not re.fullmatch(r"\d{6,20}:[\w-]{20,100}", chiave, re.A):
            raise Errore("Token Telegram non valido: è fatto di numeri, due punti e una fila di lettere.")
        i = sigla(chiave)
        gia = next((x for x in _tutte(d) if x["id"] == i), None)
        if gia:
            raise Errore(f"Questa chiave c'è già: «{gia['nome']}».")
        _doppio(d, servizio, nome)
        if len(d["chiavi"]) >= 50:
            raise Errore("Troppe chiavi: toglierne qualcuna.")
        d["chiavi"].append({"id": i, "servizio": servizio, "nome": nome, "tipo": tipo, "creata": int(time.time()), "ultime4": chiave[-3:],
                            "tetto_giorno": giorno, "tetto_mese": mese, "pagata": tipo == "pagamento", "voce": voce is True and servizio == "gemini",
                            "busta": sigilla(_pub(priv), chiave, servizio)})
        if servizio not in MUTI and predefinita is True:
            d["predefinita"] = i
        _salva(d)
    return next(x for x in elenco() if x["id"] == i), avviso(servizio, chiave)


def modifica(i, **k):
    """nome, tipo, tetto_giorno, tetto_mese, voce (solo quelle messe dalla pagina), predefinita (tutte, tranne Telegram).
    Una chiave stata a pagamento resta segnata «pagata»: anche se poi la si dice gratuita, la sua spesa si continua a stimare."""
    if not k or set(k) - {"nome", "tipo", "tetto_giorno", "tetto_mese", "predefinita", "voce", "scade"}:
        raise Errore("Modifica non valida.")
    with _blocco():
        d = _leggi()
        v = next((x for x in _tutte(d) if x["id"] == i), None)
        if not v:
            raise Errore("Questo collegamento non c'è più.")
        if "predefinita" in k:
            if v["servizio"] in MUTI:
                raise Errore(f"{SERVIZI[v['servizio']][0]} non scrive testi: non può essere il predefinito.")
            scelta = k.pop("predefinita") is True
            d["predefinita"] = i if scelta else None if d["predefinita"] == i else d["predefinita"]
        if k:
            c = next((c for c in d["chiavi"] if c["id"] == i), None) if v["origine"] == "pagina" else None
            if not c:
                raise Errore("Questa chiave sta nei file del PC: si cambia solo lì.")
            if "nome" in k:
                nuovo = _nome(k["nome"])
                if nuovo != c["nome"]:
                    _doppio(d, c["servizio"], nuovo, i)
                c["nome"] = nuovo
            if "tipo" in k:
                era, c["tipo"] = c["tipo"], _tipo(c["servizio"], k["tipo"])
                if era != c["tipo"]:
                    c["pagata"] = True
                    c["tetto_giorno"], c["tetto_mese"] = (min(a, b) for a, b in zip((TETTO_GIORNO, TETTO_MESE), massimi())) if c["tipo"] == "pagamento" else (None, None)
            for t in ("tetto_giorno", "tetto_mese"):
                if t in k and c["tipo"] == "pagamento":
                    c[t] = _tetto(k[t], t == "tetto_mese")
            if "voce" in k:
                c["voce"] = k["voce"] is True and c["servizio"] == "gemini"
            if "scade" in k and c["servizio"] in SCADONO:
                if k["scade"] and not _data(k["scade"]):
                    raise Errore("Scadenza: una data, per esempio 2028-01-01. Vuoto: un anno da quando l'hai incollata.")
                c.pop("scade", None)
                if k["scade"]:
                    c["scade"] = k["scade"]
        _salva(d)
    return next(x for x in elenco() if x["id"] == i)


# ---- fonti di immagini senza chiave ----

def spente():
    """Quelle spente dalla pagina. Un file che non si legge le spegne tutte: chi le ha spente non deve ritrovarsele accese."""
    try:
        d = json.loads((SEGRETI / "fonti_immagini.json").read_text("utf-8"))
        return {x for x in d["spente"] if x in FONTI_LIBERE}
    except FileNotFoundError:
        return set()
    except (OSError, ValueError, KeyError, TypeError):
        return set(FONTI_LIBERE)


def fonte(nome, accesa):
    if nome not in FONTI_LIBERE or not isinstance(accesa, bool):
        raise Errore("Fonte sconosciuta.")
    with _blocco():
        _scrivi(SEGRETI / "fonti_immagini.json", json.dumps({"spente": sorted(spente() - {nome} if accesa else spente() | {nome})}))


def scollega(i):
    with _blocco():
        d = _leggi()
        resto = [c for c in d["chiavi"] if c["id"] != i]
        if len(resto) == len(d["chiavi"]):
            raise Errore("Questa chiave non si toglie da qui: sta nei file del PC, oppure non c'è più.")
        d["chiavi"] = resto
        if d["predefinita"] == i:
            d["predefinita"] = None
        _salva(d)
