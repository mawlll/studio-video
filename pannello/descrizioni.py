"""I blocchi di «Descrizioni» (affiliazioni, sponsor): dove vanno, come si aggiungono e come si tolgono senza toccare il resto. Solo testo e file letti, niente rete.
Questo file sta UGUALE in app/ (chi carica e manda) e in pannello/ (la pagina): cambiarne uno e' cambiare l'altro, e tests/collaudo_descrizioni.py lo controlla.

Le impostazioni le scrive la pagina in coda/richieste/descrizioni/blocchi.json: chi le usa le ricontrolla tutte, e se il file non torna si ferma.
Quello che e' stato messo in un video di YouTube si ricorda in uscite/canale/descrizioni/<id>.json: nella descrizione non c'e' nessun segno nascosto, si tolgono
solo paragrafi interi identici a quelli ricordati, e mai niente dalla riga dei crediti delle immagini in giu'."""
import hashlib, json, os, re, stat, unicodedata
from pathlib import Path

FILE = Path(os.environ.get("CODA", "/coda")) / "richieste" / "descrizioni" / "blocchi.json"
DOVE = ("youtube", "telegram", "tiktok", "instagram")
BLOCCHI, NOME_MAX, TESTO_MAX, RIGA_MAX, PESO = 8, 40, 1500, 200, 256_000
SHORT_PER_LUNGO, LEGAMI = 10, 500
RIF = re.compile(r"[A-Za-z0-9_-]{11}|@[A-Za-z0-9_.-]{1,130}")       # un video: id di YouTube, o «@progetto» finche' non e' caricato
YOUTUBE_BYTE, TELEGRAM, ESTRATTO = 5000, 1024, 800
PROPOSTA = "Contiene link di affiliazione"
LINK = re.compile(r"(?i)\bhttps?://|\bwww\.")
DICHIARA = re.compile(r"(?i)affiliat|affiliazion|affiliate|sponsor|pubblicit|#adv\b")
CREDITI = re.compile(r"(?:\A|\n\n)((?:Immagini|Images):\n[\s\S]*)\Z")
ID, CHIAVE, VIDEO = re.compile(r"[0-9a-f]{8}"), re.compile(r"[A-Za-z0-9_.-]{1,130}"), re.compile(r"[A-Za-z0-9_-]{11}")
# solo quello che ha la forma sicura di un segreto: i link di affiliazione hanno pezzi lunghi di lettere e numeri, e devono passare
SEGRETI = re.compile(r"(?<!\d)\d{8,}(?::|%3[aA])[A-Za-z0-9_-]{30,}|(?<![A-Za-z0-9])(?:ya29\.[\w.-]{8}|AIza[\w-]{30}|GOCSPX-[\w-]{8}|gh[pousr]_\w{30}|github_pat_\w{20}|sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20}|xai-\w{20})|"
                     r"(?<![\d/])1//[\w-]{30}|(?i:bearer\s+[\w.=-]{16,})|://[^\s/?#]*@")
INVISIBILI = {0xAD, 0x180E, 0x200B, 0x200C, 0x200E, 0x200F, 0x2060, 0xFEFF, *range(0x202A, 0x202F), *range(0x2066, 0x206A)}


class Storto(Exception):
    """Cosi' non va, con le parole per chi legge."""


def vuoto():
    return {"blocchi": [], "trasparenza": None, "promo": False, "esclusi": {}, "azzera": {}, "collegati": [], "fatti": []}


def lungo(x):
    """Come conta Telegram e TikTok: unita' UTF-16, un'emoji ne vale due."""
    return len(x.encode("utf-16-le", "replace")) // 2


# ---- controlli ----
def pulito(t, massimo, che, righe=True):
    """Il testo scritto dall'utente, come si salva: a capo rispettati, niente spazi in coda alle righe."""
    if not isinstance(t, str):
        raise Storto(f"{che}: serve un testo.")
    t = unicodedata.normalize("NFC", t).replace("\r\n", "\n").replace("\r", "\n")
    t = "\n".join(r.rstrip() for r in t.split("\n")).strip("\n").strip()
    if "<" in t or ">" in t:
        raise Storto(f"{che}: YouTube non accetta i segni < e >.")
    if any(ord(c) in INVISIBILI or unicodedata.category(c) in ("Cc", "Cs") and not (righe and c in "\n\t") for c in t):
        raise Storto(f"{che}: ci sono caratteri non validi o invisibili" + ("." if righe else ", o un a capo."))
    if len(t) > massimo:
        raise Storto(f"{che}: {len(t)} caratteri, il massimo è {massimo}.")
    if re.search(r"(?i)\b(?!https?://)[a-z][a-z0-9+.-]*://|\b(?:javascript|data|vbscript|file):(?=\S)", t):
        raise Storto(f"{che}: nei link vanno solo indirizzi http o https.")
    if SEGRETI.search(t):
        raise Storto(f"{che}: sembra esserci una chiave o una password. Qui il testo diventa pubblico: toglierla.")
    return t


def blocco(b):
    if not isinstance(b, dict) or not isinstance(b.get("id"), str) or not ID.fullmatch(b["id"]) or type(b.get("acceso")) is not bool or b.get("posto") not in ("prima", "dopo"):
        raise Storto("Un blocco salvato non torna.")
    nome = pulito(b.get("nome"), NOME_MAX, "Nome", False)
    testo = pulito(b.get("testo"), TESTO_MAX, "Testo")
    if not nome or not testo:
        raise Storto("Nome e testo del blocco non possono essere vuoti.")
    if any(CREDITI.match(p) for p in testo.split("\n\n")):
        raise Storto("Testo: una riga «Immagini:» da sola è quella dei crediti delle immagini. Scriverla in un altro modo.")
    dove = b.get("dove")
    if not isinstance(dove, list) or any(x not in DOVE for x in dove):
        raise Storto("Un blocco salvato non torna.")
    return {"id": b["id"], "nome": nome, "testo": testo, "acceso": b["acceso"], "posto": b["posto"], "dove": [x for x in DOVE if x in dove]}


def controlla(d):
    try:
        if not isinstance(d, dict) or set(d) - set(vuoto()):
            raise Storto("Le impostazioni delle descrizioni non tornano.")
        d = vuoto() | d
        if not isinstance(d["blocchi"], list) or len(d["blocchi"]) > BLOCCHI:
            raise Storto(f"Al massimo {BLOCCHI} blocchi.")
        blocchi = [blocco(b) for b in d["blocchi"]]
        t = None if d["trasparenza"] is None else pulito(d["trasparenza"], RIGA_MAX, "Riga di trasparenza", False)
        if type(d["promo"]) is not bool or len({b["id"] for b in blocchi}) != len(blocchi):
            raise Storto("Le impostazioni delle descrizioni non tornano.")
        esclusi = {k: [x for x in v if isinstance(x, str) and ID.fullmatch(x)] for k, v in d["esclusi"].items() if CHIAVE.fullmatch(k)}
        azzera = {k: float(v) for k, v in d["azzera"].items() if VIDEO.fullmatch(k)}
        rif = lambda x: isinstance(x, str) and bool(RIF.fullmatch(x))
        if not isinstance(d["collegati"], list) or not isinstance(d["fatti"], list) or len(d["collegati"]) > LEGAMI or not all(isinstance(c, dict) and set(c) == {"lungo", "short"} and rif(c["lungo"]) and rif(c["short"]) for c in d["collegati"]):
            raise Storto("I collegamenti fra video salvati non tornano.")
        corti = [c["short"] for c in d["collegati"]]
        if len(set(corti)) != len(corti):
            raise Storto("I collegamenti fra video salvati non tornano.")
    except (TypeError, AttributeError, ValueError):
        raise Storto("Le impostazioni delle descrizioni non tornano.") from None
    return {"blocchi": blocchi, "trasparenza": t, "promo": d["promo"], "esclusi": esclusi, "azzera": azzera, "collegati": d["collegati"], "fatti": [x for x in d["fatti"] if rif(x)][:LEGAMI]}


def _json(f, massimo):
    """None se manca. Mai collegamenti ne' file speciali."""
    try:
        fd = os.open(f, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as h:
        if not stat.S_ISREG(os.fstat(fd).st_mode) or os.fstat(fd).st_size > massimo:
            raise OSError("non e' un file leggibile")
        return json.loads(h.read(massimo + 1))


def leggi(f=None):
    """Senza file: nessun blocco. File che non torna: Storto, e chi manda si ferma (mai un video senza la dichiarazione per un guasto)."""
    try:
        d = _json(f or FILE, PESO)
    except (OSError, ValueError, RecursionError):
        raise Storto("Non riesco a leggere i blocchi di «Descrizioni»: apri la pagina Descrizioni e salvali di nuovo.") from None
    return vuoto() if d is None else controlla(d)


def impronta(cfg):
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]


# ---- cosa va su un video ----
def attivi(cfg, dove, chiavi=()):
    """I blocchi accesi per quel posto, senza quelli esclusi per questo video (nome del progetto, o id di YouTube)."""
    via = {x for k in chiavi if k for x in cfg["esclusi"].get(k, [])}
    return [b for b in cfg["blocchi"] if b["acceso"] and dove in b["dove"] and b["id"] not in via]


def riga(cfg, blocchi):
    """La riga di trasparenza per questi blocchi, o "". Mai scritta (None): si propone se c'e' un link e nessun testo lo dichiara gia'."""
    if not blocchi:
        return ""
    if cfg["trasparenza"] is not None:
        return cfg["trasparenza"]
    t = "\n".join(b["testo"] for b in blocchi)
    return PROPOSTA if LINK.search(t) and not DICHIARA.search(t) else ""


def parti(cfg, dove, chiavi=()):
    """(pezzi prima, pezzi dopo). La trasparenza apre; su YouTube in fondo c'e' il collegamento fra Short e video lungo."""
    q = attivi(cfg, dove, chiavi)
    r = riga(cfg, q)
    c = legame(cfg, chiavi) if dove == "youtube" else ""
    return ([r] if r else []) + [b["testo"] for b in q if b["posto"] == "prima"], [b["testo"] for b in q if b["posto"] == "dopo"] + ([c] if c else [])


# ---- Short e video lunghi collegati ----
def id_di(ref):
    """L'id di YouTube di un riferimento, o None se quel video non e' ancora caricato."""
    if not ref.startswith("@"):
        return ref
    u, n = Path(os.environ.get("USCITE", "/uscite")), ref[1:]
    album, _, brano = n.rpartition(".")
    if n.startswith(".") or album.startswith("."):
        return None
    for f in (u / n / "caricato.json", *([u / album / f"{brano}.stato.json"] if album and brano else [])):
        try:
            i = _json(f, 256_000)["id"]
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            continue
        if isinstance(i, str) and VIDEO.fullmatch(i):
            return i
    return None


def miei(chiavi):
    """Tutti i modi di nominare questo video (nome del progetto, id di YouTube)."""
    return {x for c in chiavi if c for x in (c, f"@{c}") if RIF.fullmatch(x)}


def legame(cfg, chiavi):
    """Il paragrafo col link all'altro video, o "". Un collegamento vale nelle due descrizioni."""
    io = miei(chiavi)
    if not io:
        return ""
    for c in cfg["collegati"]:
        if c["short"] in io:
            i = id_di(c["lungo"])
            return f"Video completo:\nhttps://youtu.be/{i}" if i else ""
    corti = [f"https://youtube.com/shorts/{i}" for c in cfg["collegati"] if c["lungo"] in io and (i := id_di(c["short"]))]
    return ("\n".join(["Gli Short di questo video:" if len(corti) > 1 else "Lo Short di questo video:", *corti])) if corti else ""


def solo_legame(desc, cfg, m, chiavi):
    """Come nuova(), ma cambia solo il paragrafo del collegamento: i blocchi restano come stanno su YouTube.
    (descrizione, paragrafo, None) oppure (None, "", perche')."""
    desc = desc.replace("\r\n", "\n")
    vecchi, c = (m or {}).get("legami") or [], legame(cfg, chiavi)
    if vecchi and not any(presenti(desc, [p]) for p in vecchi):
        return None, "", "il collegamento messo l'altra volta è stato cambiato a mano"
    base = togli(desc, [*vecchi, c])
    r = componi(base, [], [c]) if c else base
    if r != desc and (no := troppo_youtube(r)):
        return None, "", no
    return r, c, None


def pagato(cfg, chiavi=()):
    """Va dichiarata la promozione a pagamento? Spuntata, e il video non ha escluso tutti i blocchi di YouTube."""
    return cfg["promo"] and (not attivi(cfg, "youtube") or bool(attivi(cfg, "youtube", chiavi)))


# ---- il testo ----
def spezza(desc):
    """(testo, crediti delle immagini): i crediti stanno in fondo, e li' non si tocca niente."""
    m = CREDITI.search(desc)
    return (desc[:m.start()], m[1]) if m else (desc, "")


def _paragrafo(p):
    return re.compile(r"(?:\A|\n\n)" + re.escape(p) + r"(?=\n\n|\Z)")


def presenti(desc, pezzi):
    testo = spezza(desc)[0]
    return all(_paragrafo(p).search(testo) for p in pezzi)


def togli(desc, pezzi):
    """La descrizione senza quei paragrafi interi. Senza niente da togliere resta identica."""
    testo, crediti = spezza(desc)
    for p in sorted({p for p in pezzi if p}, key=len, reverse=True):
        nuovo, n = _paragrafo(p).subn("", testo)
        if n:
            testo = nuovo.strip("\n")
    return "\n\n".join(x for x in (testo, crediti) if x)


def componi(base, prima, dopo):
    """I blocchi intorno al testo: «dopo» va prima dei crediti delle immagini."""
    if not prima and not dopo:
        return base
    testo, crediti = spezza(base)
    return "\n\n".join(x for x in (*prima, testo.strip("\n"), *dopo, crediti) if x)


def troppo_youtube(desc):
    n = len(desc.encode("utf-8", "replace"))
    return (f"con i blocchi di «Descrizioni» la descrizione è di {n} byte, YouTube ne accetta {YOUTUBE_BYTE}: accorcia un blocco o la descrizione" if n > YOUTUBE_BYTE else
            "la descrizione con i blocchi di «Descrizioni» ha i segni < o >, che YouTube non accetta" if "<" in desc or ">" in desc else None)


# ---- quello che e' gia' su YouTube ----
def cartella(uscite):
    return Path(uscite) / "canale" / "descrizioni"


def messe(uscite, video, cfg):
    """{ora, forse, pagato, visto, quando} di quello che e' stato messo in quel video, o None. `forse`: scritto a YouTube senza sapere se e' passato."""
    if not VIDEO.fullmatch(video):
        return None
    try:
        d = _json(cartella(uscite) / f"{video}.json", 64_000)
        if d is None or d["quando"] <= cfg["azzera"].get(video, 0):
            return None
        lista = lambda x: [p for p in x if isinstance(p, str) and p][:BLOCCHI + 4]
        return {"ora": lista(d["ora"]), "forse": None if d.get("forse") is None else lista(d["forse"]), "pagato": d.get("pagato") is True, "visto": d.get("visto") is True, "legami": lista(d.get("legami") or []), "quando": float(d["quando"])}
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None                          # senza il ricordo: si riconoscono solo i blocchi come sono adesso


def noti(cfg, m, dove, chiavi):
    """I paragrafi che possono essere nostri: quelli ricordati, e i blocchi di adesso."""
    prima, dopo = parti(cfg, dove, chiavi)
    return [*((m or {}).get("ora") or []), *((m or {}).get("forse") or []), *prima, *dopo]


def nuova(desc, cfg, m, chiavi):
    """(descrizione come deve essere, None), oppure (None, perche' quel video non si tocca). Rifarlo da' lo stesso risultato."""
    desc = desc.replace("\r\n", "\n")
    if m and m["ora"] and not presenti(desc, m["ora"]) and not (m["forse"] is not None and presenti(desc, m["forse"])):
        return None, "il testo messo l'altra volta è stato cambiato a mano"
    prima, dopo = parti(cfg, "youtube", chiavi)
    if not prima and not dopo and not m:
        return desc, None
    r = componi(togli(desc, noti(cfg, m, "youtube", chiavi)), prima, dopo)
    if r != desc and (no := troppo_youtube(r)):
        return None, no
    return r, None


# ---- Telegram ----
def post_telegram(titolo, descrizione, prima=(), dopo=()):
    """Il testo del post: titolo, due righe della descrizione, hashtag (i 200 di sempre) e i blocchi, che non si tagliano mai: si accorcia l'estratto.
    `descrizione` senza i blocchi di YouTube."""
    righe = [r for r in descrizione.splitlines() if r.strip() and not r.startswith("#")][:2]
    tag = " ".join(re.findall(r"(?<!\S)#\w+", descrizione))
    coda = "\n\n" + tag[:200] if tag else ""
    taglia = lambda t, n: t.encode("utf-16-le", "replace")[:2 * max(0, n)].decode("utf-16-le", "ignore")
    testo = (titolo + "\n\n" + "\n".join(righe))[:ESTRATTO]
    fissi = sum(lungo(x) + 2 for x in (*prima, *dopo))
    posto = TELEGRAM - lungo(coda) - fissi
    if (prima or dopo) and posto < lungo(titolo):
        raise Storto(f"i blocchi di «Descrizioni» per Telegram non stanno nel post: con titolo e hashtag servono {fissi + lungo(coda) + lungo(titolo)} caratteri, il massimo è {TELEGRAM}")
    return "\n\n".join(x for x in (*prima, taglia(testo, posto).rstrip("\n"), *dopo) if x) + coda if prima or dopo else taglia(testo, posto) + coda
