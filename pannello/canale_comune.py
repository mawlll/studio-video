"""Canale YouTube: cose che servono sia alla pagina sia all'operaio. Solo lettura, niente segreti, nessuna chiamata a YouTube.
Anteprima: la pagina lascia coda/richieste/anteprime/<n>.json (coi testi), l'operaio risponde in coda/esiti/anteprime/<n>.json, che la pagina non puo'
riscrivere. Una modifica e' una richiesta normale della coda e porta solo il numero dell'anteprima: parte quello che si e' visto, niente altro."""
import contextlib, hashlib, json, os, re, time, unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from comune import ESITI, IDVIDEO, RICHIESTA, RICHIESTE, SCADE, USCITE, Rotto, file_vero, leggi_json, programmati, spariti, stati_veri

CANALE = USCITE / "canale"
CHIESTE, LETTE = RICHIESTE / "anteprime", ESITI / "anteprime"
AZIONI_CANALE = {"canale_aggiorna": "Aggiorna il canale", "canale_modifica": "Modifica dei testi", "canale_ripristina": "Rimetti com'era", "canale_blocchi": "Descrizioni sui video caricati"}
TUTTO = "canale/tutto"                                   # oggetto di «aggiorna»; delle altre: <id del video>/<numero dell'anteprima>
OGGETTO = re.compile(rf"({IDVIDEO.pattern})/({RICHIESTA.pattern})")
COPIA = re.compile(r"\d{8}-\d{6}-\d{6}")                 # come app/canale.py
TITOLO, DESCRIZIONE, TAG = 100, 5000, 500
PESO = 400_000                                           # file di una richiesta coi testi, come ENTRATA di app/canale.py
COSTO, COSTO_LETTURA = 52, 1                             # modifica con le due letture; anteprima
ROMA, ORA_LETTURA, PROVE = ZoneInfo("Europe/Rome"), 9, 3
DAL, AL = 1104537600, 4102444800                        # 2005-2100: fuori di qui non e' una data di YouTube
SENZA_PAROLE = "zxx"
LINGUE = {"it": "italiano", "ar": "arabo", "zh": "cinese", "ko": "coreano", "fr": "francese", "ja": "giapponese", "hi": "hindi", "en": "inglese", "en-GB": "inglese (Regno Unito)",
          "en-US": "inglese (Stati Uniti)", "pt": "portoghese", "pt-BR": "portoghese (Brasile)", "ru": "russo", "es": "spagnolo", "de": "tedesco"}
_letto = {"segno": None, "e": None}


def pulito(x):
    """Mezze faccine (surrogati soli): valide in JSON, impossibili da scrivere in una pagina."""
    if isinstance(x, str):
        return re.sub(r"[\ud800-\udfff]", "\N{REPLACEMENT CHARACTER}", x)
    return [pulito(y) for y in x] if isinstance(x, list) else {pulito(k): pulito(y) for k, y in x.items()} if isinstance(x, dict) else x


def _data(v, k):
    x = istante(v.get(k))
    return v[k] if x is not None and DAL <= x < AL else None


def _video(v):
    """Solo quello che la pagina usa, del tipo giusto. Se non torna salta il video, non la pagina."""
    n = lambda k: v[k] if type(v.get(k)) is int else None
    s = lambda k: v[k] if isinstance(v.get(k), str) else None
    if not IDVIDEO.fullmatch(v["id"]) or not all(isinstance(x, str) for x in (v["titolo"], v["descrizione"], v["impronta"], *v["tag"], *v["playlist"])):
        raise TypeError
    return {"id": v["id"], "titolo": v["titolo"], "descrizione": v["descrizione"], "tag": list(v["tag"]), "impronta": v["impronta"], "playlist": list(v["playlist"]),
            "lingue": [k for k in v.get("traduzioni") or {} if isinstance(k, str)], "copertina": bool(v.get("copertina"))} | {
            k: n(k) for k in ("secondi", "visite", "mi_piace", "commenti")} | {k: s(k) for k in ("stato", "lingua", "lingua_audio", "categoria", "caricamento")} | {k: _data(v, k) for k in ("data", "programmato")}


def istante(t):
    """Data di YouTube -> secondi. None se manca o non e' una data."""
    try:
        d = datetime.fromisoformat(t)
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except (TypeError, ValueError, OverflowError):
        return None


def canale():
    """L'ultimo elenco letto, con sopra gli stati riletti dopo dall'operaio: un video appena messo privato non deve risultare ancora pubblico."""
    e = _elenco()
    if e and (via := {i for i, x in spariti().items() if x > e["ora"] and i in e["video"]}):
        e = e | {"video": {i: v for i, v in e["video"].items() if i not in via}}
    ora, veri = stati_veri()
    if not e or ora <= e["ora"]:
        return e
    # privato con una data di uscita: gli stati dicono solo «privato», ma quel giorno esce
    date = {i: x for i, x in programmati().items() if veri.get(i) == "privato" and _data({"d": x}, "d") and istante(x) > time.time()}
    return e | {"video": {i: v | ({"stato": "programmato", "programmato": date[i]} if i in date else {"stato": veri[i]}) if i in veri else v for i, v in e["video"].items()}}


def _elenco():
    """L'ultimo elenco letto: {ora, titolo, video {id: v}, playlist {id: p}, punti, avvisi}. None = mai letto. Rotto = c'e' ma non si legge."""
    f = CANALE / "elenco.json"
    try:
        s = f.stat()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise Rotto(f.name) from e
    segno = s.st_mtime_ns, s.st_size, s.st_ino
    if _letto["segno"] == segno:
        return _letto["e"]
    d = leggi_json(f, 32 << 20)
    if d is None:
        return None
    d = pulito(d)
    video, liste, saltati = {}, {}, 0
    try:
        for v in d["video"]:
            try:
                video[v["id"]] = _video(v)
            except (KeyError, TypeError, AttributeError):
                saltati += 1
        for p in d["playlist"]:
            if re.fullmatch(r"[A-Za-z0-9_-]{2,80}", p["id"]):
                liste[p["id"]] = {"id": p["id"], "titolo": str(p["titolo"]), "descrizione": str(p.get("descrizione") or ""), "stato": p["stato"] if isinstance(p.get("stato"), str) else None, "mancanti": p.get("mancanti"),
                                  "video": [i for i in p["video"] if isinstance(i, str) and IDVIDEO.fullmatch(i)], "altrui": dict(p.get("altrui") or {}), "spariti": dict(p.get("non_disponibili") or {})}
        ora = istante(d["ora"])
        if ora is None or not DAL <= ora < AL:
            raise ValueError
        e = {"ora": ora, "titolo": str(d["canale"]["titolo"]), "video": video, "playlist": liste, "punti": d["punti"] if type(d.get("punti")) is int else None,
             "avvisi": [str(x) for x in d.get("avvisi") or []] + ([f"{saltati} video non si leggono nell'elenco salvato."] if saltati else [])}
    except (KeyError, TypeError, ValueError, AttributeError) as x:
        raise Rotto(f.name) from x
    _letto.update(segno=segno, e=e)
    return e


def ha_post(i):
    """Un post uscito su Telegram per questo video, anche mandato dal PC per uno che non e' fra i progetti."""
    try:
        return type((leggi_json(USCITE / "telegram_fatti.json") or {}).get(i)) is int
    except Rotto:
        return False


def copertina(i):
    return file_vero(CANALE, "copertine", f"{i}.jpg")


def storia(i):
    """Le copie di prima scritte da app/canale.py, dalla piu' nuova."""
    r = []
    try:
        nomi = sorted((x.name for x in os.scandir(CANALE / "storia" / i) if x.name.endswith(".json") and COPIA.fullmatch(x.name[:-5])), reverse=True)
    except OSError:
        return r
    for n in nomi[:50]:
        try:
            v = pulito(leggi_json(CANALE / "storia" / i / n) or {})
            r.append({"ora": n[:-5], "quando": datetime.strptime(n[:-5], "%Y%m%d-%H%M%S-%f").replace(tzinfo=timezone.utc).timestamp(), "esito": str(v["esito"]),
                      "titolo": str(v["prima"]["snippet"]["title"]), "campi": list(dict.fromkeys(str(c["campo"]) for c in v["cambi"]))})
        except (Rotto, KeyError, TypeError, ValueError):
            continue
    return r


# ---- anteprime ----

def anteprima(i, n):
    """La risposta dell'operaio, solo se e' di quel video. None se non c'e'."""
    if not IDVIDEO.fullmatch(i) or not RICHIESTA.fullmatch(n):
        return None
    try:
        p = pulito(leggi_json(LETTE / f"{n}.json", 4 << 20))
    except Rotto:
        return None
    return p if p and p.get("video") == i and p.get("id") == n else None


def adesso_di(p):
    """I testi veri trovati da un'anteprima o da una modifica che si e' fermata perche' erano cambiati."""
    a = (p or {}).get("adesso") or (p or {}).get("risposta", {}).get("adesso")
    return a if isinstance(a, dict) and all(isinstance(a.get(k), str) for k in ("titolo", "descrizione", "impronta")) and isinstance(a.get("tag"), list) else None


def base_di(v, impronta, da=""):
    """I testi da cui e' partito chi scrive: quelli dell'elenco, o quelli trovati cambiati. None se non sono piu' ne' gli uni ne' gli altri."""
    a = adesso_di(anteprima(v["id"], da)) if da else None
    return v if impronta == v["impronta"] else a if a and a["impronta"] == impronta else None


def normale(t):
    return unicodedata.normalize("NFC", t).replace("\r\n", "\n").strip()


def segni(base):
    """Tre impronte dei testi di partenza, nel modulo: se l'elenco cambia mentre si scrive dicono quali campi sono stati toccati davvero."""
    h = lambda x: hashlib.sha256(x.encode("utf-8", "replace")).hexdigest()[:12]
    return ".".join((h(normale(base["titolo"])), h(normale(base["descrizione"])), h("\n".join(sorted(map(normale, base["tag"]))))))


def elenco_tag(t):
    return [x for x in map(normale, re.split(r"[,\n]", t.replace("\r\n", "\n"))) if x]


def conto_tag(tag):
    """Come app/canale.py: i separatori, e due virgolette per i tag con spazi."""
    return sum(len(x) + 2 * (" " in x) for x in tag) + max(0, len(tag) - 1)


@contextlib.contextmanager
def aperta(d):
    """La cartella aperta davvero, come strada da usare al posto di `d`. La pagina puo' scrivere in coda/richieste: se al posto di una cartella ci mette un
    collegamento, chi legge o cancella passando dal nome finirebbe fuori. Qui da' OSError, e un cambio fatto dopo non conta."""
    fd = os.open(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        yield Path(f"/proc/self/fd/{fd}")
    finally:
        os.close(fd)


def in_attesa():
    try:
        with aperta(CHIESTE) as d:
            return sorted(x.name[:-5] for x in os.scandir(d) if x.name.endswith(".json") and RICHIESTA.fullmatch(x.name[:-5]) and x.is_file(follow_symlinks=False))
    except OSError:
        return []


def richiesta_buona(d):
    """Una richiesta d'anteprima fatta come si deve: {azione, video, quando, modifica | copia}. `da`: l'anteprima che ha trovato i testi cambiati."""
    if not isinstance(d, dict) or not isinstance(d.get("video"), str) or not IDVIDEO.fullmatch(d["video"]) or type(d.get("quando")) not in (int, float):
        return False
    if d.get("azione") == "ripristina":
        return set(d) == {"azione", "video", "quando", "copia"} and isinstance(d["copia"], str) and bool(COPIA.fullmatch(d["copia"]))
    m = d.get("modifica")
    return (d.get("azione") == "modifica" and set(d) - {"da"} == {"azione", "video", "quando", "modifica"} and isinstance(d.get("da", ""), str) and isinstance(m, dict) and "impronta" in m and len(m) > 1
            and not set(m) - {"impronta", "titolo", "descrizione", "tag", "lingua_audio"} and all(isinstance(v, str) for k, v in m.items() if k != "tag")
            and isinstance(m.get("tag", []), list) and all(isinstance(x, str) for x in m.get("tag", [])))


def blocco(p, voci, adesso=None):
    """Perche' questa anteprima non si puo' piu' confermare. None = si puo'. Lo chiedono sia la pagina sia l'operaio."""
    r = p["risposta"]
    if r.get("ok") is not True or not r.get("differenze"):
        return "Non c'è niente da cambiare."
    if not 0 <= (adesso or time.time()) - p["letta"] <= SCADE:
        return "Questa anteprima è vecchia: rifalla, così vedi i testi di adesso."
    oggetto = f"{p['video']}/{p['id']}"
    if any(v["oggetto"] == oggetto and v["stato"] != "rifiutata" for v in voci):
        return "Questa modifica è già stata confermata."
    if any(v["oggetto"].startswith(p["video"] + "/") and v["stato"] == "incerto" and (v["fine"] or v["inizio"]) >= p["letta"] for v in voci):
        return "Dopo questa anteprima c'è stata una modifica che non si sa com'è finita. Rifai l'anteprima: legge i testi veri da YouTube."
    return None


# ---- lettura di ogni giorno ----

def prossima(ora_elenco, voci, adesso):
    """Quando tocca alla lettura da sola: una al giorno dopo le 9, quando i punti sono ripartiti. Se manca la rete riprova dopo un'ora, tre volte in tutto."""
    d = datetime.fromtimestamp(adesso, ROMA)
    alle = lambda g: datetime(g.year, g.month, g.day, ORA_LETTURA, tzinfo=ROMA).timestamp()
    oggi, domani = alle(d), alle(d + timedelta(days=1))
    if adesso < oggi:
        return oggi
    prove = [v for v in voci if v["azione"] == "canale_aggiorna" and v.get("sola") and v["inizio"] >= oggi]
    if (ora_elenco or 0) >= oggi or len(prove) >= PROVE or prove and not prove[-1].get("ritenta"):
        return domani
    return min(domani, (prove[-1]["fine"] or prove[-1]["inizio"]) + 3600) if prove else adesso


def pesa(d):
    return len(json.dumps(d, ensure_ascii=False).encode("utf-8", "replace"))
