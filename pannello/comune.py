"""Cose che servono sia alla pagina sia all'operaio: elenco dei video, stati, azioni permesse. Solo lettura, niente segreti."""
import hashlib, json, os, re, stat, time, unicodedata
from pathlib import Path

PROGETTI, USCITE, CODA = (Path(os.environ.get(k, d)) for k, d in (("PROGETTI", "/progetti"), ("USCITE", "/uscite"), ("CODA", "/coda")))
RICHIESTE, ESITI, MONTAGGIO = CODA / "richieste", CODA / "esiti", CODA / "montaggio"
NOME = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}")            # come app/progetto.py
IDVIDEO = re.compile(r"[A-Za-z0-9_-]{11}")
RICHIESTA = re.compile(r"\d{19}-[0-9a-f]{16}")
SCADE = 30 * 60                                          # una richiesta ferma da mezz'ora non parte piu'

# azione: nome per chi legge, punti stimati (al massimo), caricamenti, vietato ripeterla senza aver guardato
AZIONI = {
    "monta": ("Monta il video", 0, 0, False),
    "carica": ("Carica privato", 452, 1, True),         # canale 1, sottotitoli 400, lettura 1, copertina 50
    "completa": ("Copertina e sottotitoli", 452, 0, False),
    "pubblica": ("Pubblica", 52, 0, True),              # letture 2, modifica 50
    "telegram": ("Manda su Telegram", 1, 0, True),
    "via": ("Togli da tutte e due", 52, 0, False),      # prima «privato», poi «togli»: rifarle non fa danni
    "privato": ("Metti privato", 52, 0, False),         # letture 2, modifica 50
    "togli": ("Togli da Telegram", 0, 0, False),
    "annulla": ("Annulla", 0, 0, False),                # ferma «Pubblica» o «Manda su Telegram» ancora in fila
}
FERMABILI = ("pubblica", "telegram")
URGENTI = {"via", "privato", "togli", "annulla"}                    # passano davanti alla fila, e non aspettano le azioni lunghe
CONFERMA = URGENTI - {"annulla"} | {"pubblica", "telegram"}
FRESCO = 120                                             # YouTube per un po' puo' ridare lo stato di prima: le letture cosi' vicine non contano
# Letture di tutto il canale, senza un video: stessa forma di AZIONI. Non cambiano niente su YouTube
LETTURE = {"stati": ("Aggiorna stati", 2, 0, False), "statistiche": ("Aggiorna i numeri", 7, 0, False)}
OGNI = 15 * 60                                           # ogni quanto l'operaio rilegge gli stati (1 punto ogni 50 video)
RIPETI = {"stati": 60, "statistiche": 15 * 60}           # prima di cosi' a mano non si rilegge: non cambierebbe niente
PUNTI_GIORNO, CARICAMENTI_GIORNO = 10000, 100

# Collegamenti e testi: fila a parte, non aspetta i montaggi. azione -> (nome per chi legge, serve l'id di un collegamento)
RICHIESTE_AI, ESITI_AI = RICHIESTE / "ai", ESITI / "ai"
AZIONI_AI = {"aggiungi": ("Collega", False), "modifica": ("Cambia", True), "scollega": ("Togli", True), "prova": ("Prova", True), "modelli": ("Leggi i modelli", True),
             "scrivi": ("Scrivi", False), "salva": ("Salva il progetto", False)}
IDCHIAVE = re.compile(r"[0-9a-f]{8}|ollama|locale-[0-9a-f]{8}")      # come app/ai.py
PESO_AI = 400_000                                        # byte di una richiesta: ci sta il copione piu' lungo


# --- l'unico filtro per quello che finisce in registri, file ed esiti: segreti e dati di casa via PRIMA di tagliare
STRANI = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\u00ad\ud800-\udfff\U000e0000-\U000e007f]")      # come app/chiavi.py
SEGRETI = [re.compile(x) for x in (
    r"(?<!\d)\d{8,}(?::|%3[aA])[\w-]{4,}",                                           # bot di Telegram, anche tagliato
    r"(?<![A-Za-z0-9])(?:ya29\.[\w.-]+|(?:AQ\.|AIza|GOCSPX-|xai-|eyJ|gh[pousr]_|github_pat_)[\w.-]{4,})",
    r"(?<![A-Za-z])sk-[\w-]{4,}", r"(?<!\d)1//[\w-]{4,}", r"(?<!\d)4/0[\w-]{10,}", r"(?i:bearer)\s+\S+", r"(?i)\bbasic\s+[\w+/=.-]{8,}", r"(?i)(?<!\w)authorization[\"']?\s*[:=]\s*[^,;]+",
    r"[^\s:/@]{1,64}:(?!//)\S{1,200}@[\w.:\[\]-]+",                                 # utente:password@host
    r"""(?i)(?:token|password|passwd|pwd|secret|api[_-]?key|chiave|psk)["']?\s*[=:]\s*["']?[^\s"'&,;]{3,}""",
    r"""(?i)(?:ssid|wi-?fi)\s*[=:]?\s*(?:"[^"]*"|'[^']*'|«[^»]*»)""", r"(?i)ssid\s*[=:]\s*[^,;]+", r"(?i)(?<!\w)(?:ssid|wi-?fi)(?:\s*[:=]\s*|\s+)[^,;]{1,64}",      # anche senza virgolette ne' uguale: via fino alla virgola
    r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|169\.254|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))(?:\.\d{1,3}){2}(?!\.?\d)",      # IP di casa
    r"(?i)(?<![\w:])f(?:[cd][0-9a-f]{2}|e[89ab][0-9a-f]):[0-9a-f:]{2,}",
    r"(?<![\w-])[0-9a-fA-F]{32,}", r"(?<![\w-])(?=[\w-]*[A-Z])(?=[\w-]*[a-z])(?=[\w-]*\d)[\w-]{30,}")]      # pezzi lunghi senza la loro sigla


def oscura(x):
    """I segni invisibili si tolgono prima, senza lasciare spazi: un gettone spezzato da uno di loro torna intero e si riconosce."""
    x = STRANI.sub(lambda m: "" if unicodedata.category(m[0]) == "Cf" else " ", str(x))
    for r in SEGRETI:
        x = r.sub("[tolto]", x)
    return x


def pulisci(x, massimo=200):
    """Una riga sola, senza segreti ne' caratteri invisibili. Il taglio e' l'ultima cosa."""
    return oscura(x).strip()[:massimo]


class Rotto(Exception):
    """Il file c'e' ma non si puo' leggere: chi decide deve fermarsi."""


def apri(p, modi=os.O_RDONLY):
    """Solo un file normale: dove scrive un altro contenitore, mai un collegamento e mai fermi ad aspettare su una coda messa al suo posto."""
    fd = os.open(p, modi | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), 0o600)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise OSError("non e' un file normale")
    return fd


def leggi_json(p, massimo=1 << 20):
    """None se manca. Mai collegamenti, mai file speciali, mai roba enorme."""
    try:
        fd = apri(p)
    except FileNotFoundError:
        return None
    except OSError as e:
        raise Rotto(p.name) from e
    if os.fstat(fd).st_size > massimo:
        os.close(fd)
        raise Rotto(p.name)
    with os.fdopen(fd, "rb") as f:
        try:
            d = json.loads(f.read(massimo + 1))
        except (ValueError, OSError, RecursionError) as e:
            raise Rotto(p.name) from e
    if not isinstance(d, dict):
        raise Rotto(p.name)
    return d


def scrivi_json(p, d, insisti=0):
    """Tutto o niente. Un file che Windows tiene aperto (backup, antivirus) non si sostituisce: si riprova per `insisti` secondi."""
    t, limite = p.with_name(p.name + ".part"), time.monotonic() + insisti
    while True:
        try:
            t.unlink(missing_ok=True)
            with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
                f.flush(); os.fsync(f.fileno())
            return t.replace(p)
        except PermissionError:
            if time.monotonic() >= limite:
                raise
        time.sleep(.2)


def battito(p, secondi=40):
    """Quello che ha scritto un altro contenitore se e' vivo, se no None."""
    for k in range(3):                                   # sui dischi di Windows un file appena sostituito per un attimo manca o non si apre: non vuol dire «spento»
        try:
            if d := leggi_json(p, 200):
                break
        except Rotto:
            d = None
        k < 2 and time.sleep(.05)
    d = d or {}
    return d if type(d.get("ora")) in (int, float) and -60 < time.time() - d["ora"] < secondi else None


def file_vero(radice, *parti):
    """Il file solo se e' normale e nessun pezzo della strada e' un collegamento."""
    p = radice.joinpath(*parti)
    try:
        return p if p.is_file() and p.resolve() == radice.resolve().joinpath(*parti) else None
    except OSError:
        return None


def cartelle(radice):
    try:
        return sorted(x.name for x in os.scandir(radice) if x.is_dir(follow_symlinks=False) and NOME.fullmatch(x.name))
    except OSError:
        return []


def _testo(d, *chiavi):
    x = next((d[k] for k in chiavi if isinstance(d.get(k), str)), "")
    return x


def _id(d):
    i = d.get("id")
    if i is None:
        return None
    if not isinstance(i, str) or not IDVIDEO.fullmatch(i):
        raise Rotto("id")
    return i


def _ora(c, chiave="stato_ora"):
    """Quando lo stato sul PC e' stato visto su YouTube da «Pubblica» o «Metti privato». `sparito`: quando YouTube ha detto che il video non c'e' piu'."""
    o = c.get(chiave)
    return o if type(o) in (int, float) and 0 < o < time.time() + 60 else 0


def _progetto(n):
    e = {"chiave": n, "nome": n, "id": None, "problema": None}
    out = USCITE / n
    try:
        d, s, c = leggi_json(PROGETTI / n / "video.json") or {}, leggi_json(out / "scheda.json") or {}, leggi_json(out / "caricato.json")
        e["id"] = _id(c) if c is not None else None
        if c is not None and (not e["id"] or c.get("stato") not in ("private", "public")):
            raise Rotto("caricato.json")
    except Rotto as x:
        d, s, c = {}, {}, None
        e["problema"] = f"Un file di questo video non si legge ({x}). Va guardato dal PC."
    e["video"], e["copertina"] = file_vero(USCITE, n, "video.mp4"), file_vero(USCITE, n, "miniatura.jpg")
    e["titolo"], e["descrizione"] = _testo(s, "titolo") or _testo(d, "titolo") or n, _testo(s, "descrizione") or _testo(d, "descrizione")
    e["verticale"], e["muto"], e["secondi"] = d.get("formato") == "short", bool(s.get("muto")), s.get("secondi")
    e["stato_ora"], e["sparito"] = _ora(c or {}), _ora(c or {}, "sparito")
    try:                                                 # file di prima, senza l'ora: vale da quando e' stato scritto
        e["pubblico_da"] = e["stato_ora"] or (out / "caricato.json").stat().st_mtime
    except OSError:
        e["pubblico_da"] = float("inf")
    fatti = (c or {}).get("fatti")
    e["mancano"] = [x for x in ("miniatura", "sottotitoli") if x not in (fatti if isinstance(fatti, list) else [])] if c else []
    montato = bool(e["video"] and s)
    e["cambiato"] = bool(montato and not c and _piu_nuovo(PROGETTI / n / "video.json", e["video"]))
    if c is None and not e["problema"] and os.path.lexists(out / "caricamento_in_corso"):
        e["problema"] = ("Un caricamento è in corso o è rimasto a metà. Se non sta girando, guarda in YouTube Studio se il video c'è: "
                         "si sblocca solo dal PC.")
    e["senza_voce"] = senza_voce(n, d) if c is None else 0
    e["stato"] = ("controllare" if e["problema"] else {"private": "privato", "public": "pubblico"}[c["stato"]] if c else
                  "pronto" if montato and not e["muto"] else "montare")
    return e


VOCE_DI_SERIE = "gemini-3.8-flash-tts", "Kore"          # come app/voce.py: il nome del file di una lettura viene da qui


def senza_voce(n, d):
    """Quante scene di un progetto hanno un testo da leggere e nessun audio: con anche una sola il montaggio si ferma."""
    base, manca = PROGETTI / n / "voce", 0
    for s in d.get("scene") if isinstance(d.get("scene"), list) else []:
        x = s.get("voce") if isinstance(s, dict) and not s.get("audio") else None
        if isinstance(x, str) and x.strip():
            k = "|".join((VOCE_DI_SERIE[0], d["voce"] if isinstance(d.get("voce"), str) and d["voce"] else VOCE_DI_SERIE[1], x.strip()))
            manca += not (base / (hashlib.sha256(k.encode("utf-8", "replace")).hexdigest()[:20] + ".wav")).is_file()
    return manca


def _piu_nuovo(a, b):
    try:
        return a.stat().st_mtime > b.stat().st_mtime + 2
    except OSError:
        return False


def stati_veri():
    """Stato letto da YouTube dall'operaio: (ora, {id: stato}). Se manca o e' rotto valgono i file sul PC."""
    try:
        d = leggi_json(USCITE / "stati_canale.json") or {}
    except Rotto:
        return 0, {}
    ora, v = d.get("ora"), d.get("video")
    if type(ora) not in (int, float) or not 0 < ora < 1e11 or not isinstance(v, dict):
        return 0, {}
    return ora, {k: {"private": "privato", "public": "pubblico"}[s] for k, s in v.items() if s in ("private", "public")}


def punti_usati(da):
    """Righe di uscite/punti.jsonl (app/punti.py) da un istante in poi: totale, parte della pagina, caricamenti, ultima riga. `finiti`: quando YouTube
    ha detto che lo sono, se da allora non ha piu' risposto; se invece ha risposto, `rifiuto` e `dopo` dicono quando."""
    r = {"tutti": 0, "pagina": 0, "caricamenti": 0, "finiti": None, "ultima": None, "dalle": None, "rifiuto": None, "dopo": None}
    try:
        with os.fdopen(apri(USCITE / "punti.jsonl"), "rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - (2 << 20)))
            righe = f.read(2 << 20).splitlines()
    except OSError:
        return r
    prima = None
    for x in righe:
        try:
            x = json.loads(x)
            ts, c = x["ts"], x["c"]
            if type(ts) is not int or type(c) is not int or not 0 <= c <= 1000 or not 0 < ts <= time.time() + 60:
                continue
        except (ValueError, KeyError, TypeError, RecursionError):
            continue
        prima = prima or ts
        if ts < da:
            continue
        r["dalle"] = prima if prima >= da else None          # registro nato oggi: di prima non si sa
        r["tutti"] += c
        r["pagina"] += c if x.get("da") == "pagina" else 0
        r["caricamenti"] += x.get("m") == "videos.insert" and not x.get("finiti")
        if x.get("finiti"):
            r["finiti"], r["rifiuto"], r["dopo"] = ts, ts, None
        elif c and not x.get("rete") and r["rifiuto"]:
            r["finiti"], r["dopo"] = None, ts
        r["ultima"] = ts
    return r


def elementi():
    """Elenco chiuso di tutto quello che la pagina puo' mostrare o comandare: chiave -> video."""
    try:
        tg = leggi_json(USCITE / "telegram_fatti.json") or {}
    except Rotto:
        tg = None                                        # non si sa cosa e' uscito: niente invii
    r = {}
    for n in cartelle(PROGETTI):
        if os.path.lexists(PROGETTI / n / "video.json"):
            r[n] = _progetto(n)
    letti, veri = stati_veri()
    for e in r.values():
        # vale la lettura, ma mai una piu' vecchia (o quasi) di «Metti privato» e «Pubblica»; e mai riaprire «Pubblica» per un file scritto dopo
        v = veri.get(e["id"]) if letti > max(e["stato_ora"], e["sparito"]) + FRESCO else None
        if v and (e["stato"] == "privato" or e["stato"] == "pubblico" and letti > e["pubblico_da"] + FRESCO):
            e["stato"] = v
        elif e["sparito"] > e["stato_ora"] and not v and e["stato"] != "controllare":
            e["stato"] = "sparito"
        # numero del messaggio = uscito; null = invio partito, esito ignoto (app/tg.py)
        e["telegram"] = None if tg is None or e["id"] in tg and tg[e["id"]] is None else e["id"] in tg
    return r


def ultimo_incerto(registro, azione, chiave):
    x = next((x for x in reversed(registro) if x["azione"] == azione and x["oggetto"] == chiave and x["stato"] != "rifiutata"), None)
    return bool(x and x["stato"] == "incerto")


def blocco(azione, e):
    """Perche' l'azione adesso non si puo' fare, in parole semplici. None = si puo'."""
    if azione not in AZIONI:
        return "Azione sconosciuta."
    if azione == "annulla":
        return None                                      # cosa c'e' in fila lo sa chi legge la fila
    if e["problema"]:
        return e["problema"]
    s = e["stato"]
    if s == "sparito" and azione != "togli" and not (azione == "via" and e["telegram"]):
        return "Su YouTube questo video non c'è più."
    if azione == "monta":
        return "È già su YouTube: rimontarlo qui non cambierebbe quello online." if e["id"] else "Prima serve la voce." if e["senza_voce"] else None
    if azione == "carica":
        return ("È già su YouTube." if e["id"] else "È una prova senza voce: va montato con la voce." if e["muto"] else
                "Prima va montato." if s != "pronto" else None)
    if not e["id"]:
        return "Prima va caricato su YouTube."
    if azione in URGENTI:
        su_yt, su_tg = e.get("vero", s) == "pubblico", e["telegram"]
        if azione == "privato" or azione == "via" and not su_tg:
            return None if su_yt else "È già privato."
        return ("Non si sa se il post è uscito: guarda il canale Telegram. Si sblocca solo dal PC." if su_tg is None else
                None if su_tg else "Non ha un post su Telegram.")
    if azione == "pubblica":
        return "È già pubblico." if s == "pubblico" else None
    if azione == "telegram":
        return ("Un invio è in corso, o non si sa com'è finito. Se non sta girando, guarda il canale Telegram: si sblocca solo dal PC." if e["telegram"] is None else
                "È già sul canale Telegram." if e["telegram"] else "Prima va reso pubblico." if s == "privato" else None)
    return None


def presto(azione, voci, adesso=None):
    """Perche' una lettura non riparte ancora, o None."""
    adesso = adesso or time.time()
    u = next((v for v in reversed(voci) if v["azione"] == azione and v["stato"] in ("in_corso", "fatto")), None)
    if u and u["stato"] == "in_corso":
        return "Sto già leggendo da YouTube."
    if u and 0 <= adesso - (u["fine"] or 0) < RIPETI[azione]:
        return f"Letti da YouTube meno di {'un minuto' if RIPETI[azione] == 60 else f'{RIPETI[azione] // 60} minuti'} fa: aspetta un momento."
    return None


def bottoni_telegram(id_, descrizione):
    """Come app/tg.py: (scritta, indirizzo o None se il video non e' ancora su YouTube)."""
    playlist = re.search(r"https://www\.youtube\.com/playlist\?list=[A-Za-z0-9_-]+", descrizione)
    return [("Guarda su YouTube", f"https://youtu.be/{id_}" if id_ else None)] + ([("Guarda la playlist", playlist.group())] if playlist else [])


def post_telegram(titolo, descrizione):
    """Come lo compone app/tg.py."""
    righe = [r for r in descrizione.splitlines() if r.strip() and not r.startswith("#")][:2]
    tag = " ".join(re.findall(r"(?<!\S)#\w+", descrizione))
    coda = "\n\n" + tag[:200] if tag else ""
    testo = (titolo + "\n\n" + "\n".join(righe))[:800].encode("utf-16-le")[:2048 - len(coda.encode("utf-16-le"))]
    return testo.decode("utf-16-le", "ignore") + coda
