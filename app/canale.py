"""Motore del canale YouTube gia' pubblicato: legge tutto e cambia i testi di un video per volta. Un comando = una riga JSON in uscita.

  python canale.py aggiorna                             tutti i video e le playlist in uscite/canale/elenco.json, copertine in uscite/canale/copertine
  python canale.py anteprima <id>          < {modifica} differenze e costo, non scrive niente
  python canale.py modifica <id> --si      < {modifica} scrive su YouTube; senza --si e' un'anteprima
  python canale.py storia <id>                          copie di prima: {"copie": [{ora, esito, titolo}]}, dalla piu' nuova
  python canale.py ripristina <id> <ora> [--si] < {"impronta"}   rimette i testi di quella copia, come una modifica normale
  python canale.py blocchi --si        < {"cfg", "video": [{"id", "impronta"}], "solo"?: "collegamenti"}   mette, cambia o toglie i blocchi di «Descrizioni» nei video indicati
                                     (con «solo» cambia soltanto la riga che collega Short e video lunghi)

{modifica} = {"impronta", "titolo"?, "descrizione"?, "tag"?: [...], "traduzioni"?: {"en": {"titolo"?, "descrizione"?}}, "lingua_audio"?: "it"}
impronta: quella del video in elenco.json, o dell'anteprima. Obbligatoria con --si: se nel frattempo i testi sono cambiati si ferma (tipo «cambiato»).
traduzioni: solo lingue che il video ha gia'. Campo uguale a prima = come non mandarlo.
Video «senza parole» (lingua_audio zxx, messa da Studio): YouTube rifiuta zxx dai programmi, quindi ogni modifica si ferma (tipo «limiti») se non si indica un'altra lingua_audio.

Bene: {"ok": true, ..., "punti"}, uscita 0. Male: {"ok": false, "tipo", "errore" (da mostrare), "attesa" (secondi o null), "punti", ...}, uscita 1.
tipo: dati, limiti, cambiato (con «adesso»), non_trovato, collegamento, occupato, quota, rete, rifiuto, non_passata, incerta, disco, interno.
Testi mai negli argomenti: solo da stdin. punti = quota spesa secondo i costi ufficiali. Ambiente: SEGRETI, FUSO."""
import contextlib, errno, fcntl, hashlib, http.client, json, logging, os, re, stat, subprocess, sys, threading, time, unicodedata
import urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import descrizioni, progetto, youtube

VIDEO, ORA = re.compile(r"[A-Za-z0-9_-]{11}"), re.compile(r"\d{8}-\d{6}-\d{6}")
LINGUA = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}")
# videos.update sostituisce lo snippet: tutto quello che si puo' scrivere va rimandato. Il resto e' «Output only» nella documentazione
SCRIVIBILI = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
SOLO_LETTURA = {"publishedAt", "channelId", "channelTitle", "thumbnails", "liveBroadcastContent", "localized"}
NOMI = {"titolo": "title", "descrizione": "description", "tag": "tags", "lingua_audio": "defaultAudioLanguage"}
PARTI = "snippet,localizations,status"
SCRITTURA, TOTALE = 50, 52                 # videos.update; con la lettura di prima e quella di dopo
TITOLO, DESCRIZIONE, TAG = 100, 5000, 500
ENTRATA = 400_000
COPERTINA_HOST = re.compile(r"i[0-9]?\.ytimg\.com|img\.youtube\.com")
COPERTINA_PESO, COPERTINA_ATTESA, COPERTINA_LATO = 2 << 20, 10, 4096
SENZA_PAROLE = "zxx"
# non si vedono ma per Unicode sono lettere o simboli: riempitivi coreani, braille vuoto
VUOTI = {0x115F, 0x1160, 0x3164, 0xFFA0, 0x2800}
DIREZIONE = {*range(0x202A, 0x202F), *range(0x2066, 0x206A)}
LARGHI_ZERO = {0xAD, 0x180E, *range(0x200B, 0x2010), 0x2060, 0xFEFF}
dormi = time.sleep
punti = 0


class Guasto(Exception):
    def __init__(self, tipo, testo, attesa=None, **altro):
        self.tipo, self.attesa, self.altro = tipo, attesa, altro
        super().__init__(testo)


_aperte = {}


def ferma(d, crea=False):
    """La cartella aperta davvero, come strada da usare al posto di `d`. In uscite/ scrive anche il montatore, che legge riprese altrui: se al posto di una
    cartella ci mette un collegamento, chi passa dal nome scriverebbe, o cancellerebbe, fuori. Qui da' OSError, e un cambio fatto dopo non conta."""
    if crea:
        with contextlib.suppress(FileExistsError):
            os.mkdir(d)
    n = os.open(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    a, x = _aperte.get(str(d)), os.fstat(n)
    if a and os.path.samestat(os.fstat(a), x):
        os.close(n)
        n = a
    elif a:
        os.close(a)
    _aperte[str(d)] = n
    return Path(f"/proc/self/fd/{n}")


def base(crea=False):
    if crea:
        progetto.USCITE.mkdir(parents=True, exist_ok=True)
    return ferma(progetto.USCITE / "canale", crea)


def leggi(f):
    """Un JSON di quelle cartelle, senza seguire un collegamento."""
    with os.fdopen(os.open(f, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), encoding="utf-8") as h:
        if not stat.S_ISREG(os.fstat(h.fileno()).st_mode):
            raise OSError(errno.EINVAL, "non e' un file normale", str(f))
        return json.loads(h.read())


# ---- chiamate ----

def _azzeramento():
    """La quota riparte a mezzanotte del Pacifico: (ora da dire, secondi)."""
    ora = datetime.now(ZoneInfo("America/Los_Angeles"))
    z = (ora + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    try:
        qui = z.astimezone(ZoneInfo(os.environ.get("FUSO") or "Europe/Rome"))
    except (ValueError, OSError, KeyError):
        qui = z.astimezone(ZoneInfo("Europe/Rome"))
    return qui.strftime("%H:%M del %d/%m"), max(60, int((z - datetime.now(timezone.utc)).total_seconds()))


RIFIUTI = {"invalidTitle": "YouTube non accetta questo titolo.", "invalidDescription": "YouTube non accetta questa descrizione.",
           "invalidTags": "YouTube non accetta questi tag.", "invalidCategoryId": "La categoria del video non e' valida: sceglierla in YouTube Studio.",
           "invalidVideoMetadata": "YouTube non accetta le lingue o le traduzioni di questo video.",
           "defaultLanguageNotSet": "Al video manca la lingua dei testi: metterla in YouTube Studio.",
           "UPDATE_TITLE_NOT_ALLOWED_DURING_TEST_AND_COMPARE": "Su questo video c'e' una prova di titoli in corso: il titolo si cambia quando finisce.",
           "conflict": "Un'altra modifica allo stesso video e' in corso: aggiornare e riprovare.",
           "forbidden": "YouTube non permette di modificare questo video.", "videoNotFound": "YouTube non trova questo video."}


def _guasto(e):
    """Dall'errore di Google a parole nostre: del suo messaggio non passa niente, solo la sigla se e' una sigla."""
    st, m = int(getattr(getattr(e, "resp", None), "status", 0) or 0), [x for x in youtube.motivi(e) if re.fullmatch(r"[A-Za-z_]{1,60}", x)]
    if any("quota" in x.lower() or x == "dailyLimitExceeded" for x in m):
        quando, attesa = _azzeramento()
        return Guasto("quota", f"Punti YouTube di oggi finiti. Si azzerano alle {quando}.", attesa)
    if st == 429 or any("ratelimit" in x.lower() for x in m):
        return Guasto("rete", "Troppe richieste a YouTube in poco tempo. Riprovare fra un minuto.", 60)
    if st >= 500:
        return Guasto("rete", f"YouTube ha un guasto ({st}). Riprovare fra poco.", 60)
    if st == 401 or {"authError", "insufficientPermissions", "youtubeSignupRequired", "accessNotConfigured"} & set(m):
        return Guasto("collegamento", "YouTube non accetta il collegamento: rifare «collega».")
    noto = next((RIFIUTI[x] for x in m if x in RIFIUTI), None)
    return Guasto("rifiuto", noto or f"YouTube ha rifiutato la richiesta ({' '.join([str(st), *m[:3]])}).")


def _esegui(r, costo=1):
    global punti
    punti += costo
    x = r.execute()
    if not isinstance(x, dict):            # 200 col corpo vuoto o che non e' un oggetto
        raise Guasto("rete", "YouTube ha dato una risposta vuota. Riprovare fra poco.", 60)
    return x


def _voci(x):
    v = x.get("items") or []
    if not isinstance(v, list) or not all(isinstance(q, dict) for q in v):
        raise Guasto("rete", "YouTube ha dato una risposta illeggibile. Riprovare fra poco.", 60)
    return v


def _tutte(risorsa, **k):
    """(voci, quante dice YouTube che sono o None). Conta i punti e non gira in tondo."""
    r, visti, voci, totale = risorsa.list(maxResults=50, **k), set(), [], None
    while r is not None:
        x = _esegui(r)
        voci += _voci(x)
        n = (x.get("pageInfo") or {}).get("totalResults")
        if isinstance(n, int):
            totale = max(n, totale or 0)
        t = x.get("nextPageToken")
        if t in visti:
            raise Guasto("rete", "YouTube ripete la stessa pagina. Riprovare fra poco.", 60)
        visti.add(t)
        r = risorsa.list_next(r, x)
    return voci, totale


class _UnaVolta:
    """httplib2 rimanda da solo la richiesta quando la risposta si perde: per una scrittura no. L'errore arriva qui e si rilegge."""
    def __init__(self, h):
        self.h, self.dentro = h, getattr(h, "http", h)

    def request(self, uri, *a, **k):
        import httplib2

        class Una(httplib2.SCHEME_TO_CONNECTION[uri.split(":", 1)[0]]):
            def getresponse(self):
                try:
                    return super().getresponse()
                except http.client.HTTPException:
                    raise ConnectionError("risposta persa") from None
        self.dentro.connections.clear()    # nessuna connessione vecchia, che puo' essere gia' chiusa dall'altra parte
        try:
            return self.h.request(uri, *a, connection_type=Una, **k)
        finally:
            self.dentro.connections.clear()


@contextlib.contextmanager
def _blocco():
    with progetto.accoda(base(True) / ".blocco") as h:
        try:
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Guasto("occupato", "Un altro lavoro sul canale e' in corso. Riprovare fra un minuto.", 60)
        yield


# ---- forma dei dati ----

def _testo(t):
    return unicodedata.normalize("NFC", t or "").replace("\r\n", "\n").strip()


def _testi(x):
    """Quello che si vede e si cambia, da una risorsa video."""
    s, base_ = x["snippet"], x["snippet"].get("defaultLanguage")
    return {"titolo": s.get("title", ""), "descrizione": s.get("description", ""), "tag": s.get("tags") or [], "lingua_audio": s.get("defaultAudioLanguage"),
            "traduzioni": {k: {"titolo": v.get("title", ""), "descrizione": v.get("description", "")}
                           for k, v in sorted((x.get("localizations") or {}).items()) if k != base_}}


def impronta(t):
    """Titolo, descrizione, tag (in ordine qualsiasi: YouTube li riordina) e traduzioni. Non la lingua dell'audio, che YouTube cambia da solo."""
    q = [_testo(t["titolo"]), _testo(t["descrizione"]), sorted(map(_testo, t["tag"])),
         {k: [_testo(v["titolo"]), _testo(v["descrizione"])] for k, v in t["traduzioni"].items()}]
    return hashlib.sha256(json.dumps(q, sort_keys=True).encode()).hexdigest()[:32]


def _scheda(x):
    t = _testi(x)
    return t | {"categoria": x["snippet"].get("categoryId"), "lingua": x["snippet"].get("defaultLanguage"), "impronta": impronta(t)}


def _uguale(campo, a, b):
    if campo == "tag":
        return sorted(map(_testo, a)) == sorted(map(_testo, b))
    return _testo(a) == _testo(b)


def _differenze(prima, dopo):
    r = []
    for c in NOMI:
        if not _uguale(c, prima[c], dopo[c]):
            r.append({"campo": c, "lingua": None, "prima": prima[c], "dopo": dopo[c]})
            if c == "tag":
                r[-1] |= {"aggiunti": [x for x in dopo[c] if x not in prima[c]], "tolti": [x for x in prima[c] if x not in dopo[c]]}
    for k, v in dopo["traduzioni"].items():
        v0 = prima["traduzioni"].get(k, {"titolo": "", "descrizione": ""})
        r += [{"campo": c, "lingua": k, "prima": v0[c], "dopo": v[c]} for c in ("titolo", "descrizione") if not _uguale(c, v0[c], v[c])]
    return r


# ---- controlli, prima di spendere punti ----

def conto_tag(tag):
    """Come lo conta YouTube: uno per ogni separatore, due virgolette per i tag con spazi."""
    return sum(len(x) + 2 * (" " in x) for x in tag) + max(0, len(tag) - 1)


def _visibile(t):
    return any(ord(c) not in VUOTI and unicodedata.category(c)[0] not in "MZ" and unicodedata.category(c) not in ("Cf", "Cc") for c in t)


def _nascosti(t, che, avvisi):
    """Segni che non si vedono: si avvisa e basta. Il congiuntore dentro un'emoji composta (simbolo, congiuntore, simbolo) e' normale."""
    trovati = set()
    for n, c in enumerate(t):
        o = ord(c)
        if o == 0x200D:
            prima = t[:n].rstrip(chr(0xFE0F))[-1:]
            if prima and unicodedata.category(prima)[0] == "S" and unicodedata.category(t[n + 1:n + 2] or " ")[0] == "S":
                continue
        if o in DIREZIONE or o in LARGHI_ZERO:
            trovati.add(o)
    if trovati:
        avvisi.append(f"{che}: ci sono segni che non si vedono ({', '.join(f'U+{o:04X}' for o in sorted(trovati))})" +
                      (", e rovesciano l'ordine delle lettere." if trovati & DIREZIONE else "."))


def _stringa(t, che):
    if not isinstance(t, str):
        raise Guasto("dati", f"{che}: serve un testo.")
    return unicodedata.normalize("NFC", t).replace("\r\n", "\n").strip()


def _scritto(t, che, massimo, a_capo=False):
    t = _stringa(t, che)
    if "<" in t or ">" in t:
        raise Guasto("limiti", f"{che}: YouTube non accetta i segni < e >.")
    if any(unicodedata.category(c) in ("Cc", "Cs") and not (a_capo and c in "\n\t") for c in t):
        raise Guasto("limiti", f"{che}: ci sono caratteri non validi" + ("." if a_capo else " o un a capo."))
    if len(t) > massimo:
        raise Guasto("limiti", f"{che}: {len(t)} caratteri, il massimo e' {massimo}. Toglierne {len(t) - massimo}.")
    return t


def _titolo(t, avvisi, che="Titolo"):
    t = _scritto(t, che, TITOLO)
    if not _visibile(t):
        raise Guasto("limiti", f"{che}: non puo' essere vuoto" + (", ci sono solo segni che non si vedono." if t else "."))
    _nascosti(t, che, avvisi)
    return t


def _descrizione(t, avvisi, che="Descrizione"):
    t = _scritto(t, che, DESCRIZIONE, a_capo=True)
    if len(t.encode()) > DESCRIZIONE:
        avvisi.append(f"{che}: {len(t)} caratteri ma {len(t.encode())} byte. La documentazione di oggi conta i caratteri; se YouTube rifiuta, accorciarla.")
    _nascosti(t, che, avvisi)
    return t


def _tag(v, avvisi):
    if not isinstance(v, list) or len(v) > 500:
        raise Guasto("dati", "Tag: serve un elenco.")
    r = []
    for x in v:
        x = _scritto(x, "Tag", 10_000)
        if not x:
            continue
        if not _visibile(x):
            raise Guasto("limiti", "Tag: ce n'e' uno fatto solo di segni che non si vedono. Toglierlo.")
        if "," in x:
            raise Guasto("limiti", f"Tag «{x[:40]}»: niente virgole, un tag per volta.")
        # YouTube questi li butta senza dirlo
        if len(x) > 100:
            raise Guasto("limiti", f"Tag «{x[:40]}...»: {len(x)} caratteri, il massimo per un tag e' 100.")
        if len(x) == 1 and ord(x) < 256:
            raise Guasto("limiti", f"Tag «{x}»: di una lettera sola YouTube non lo tiene.")
        if x in r:
            avvisi.append(f"Tag «{x}» doppio: messo una volta sola.")
        else:
            r.append(x)
            _nascosti(x, f"Tag «{x[:40]}»", avvisi)
    if conto_tag(r) > TAG:
        raise Guasto("limiti", f"Tag: {conto_tag(r)} caratteri in tutto, il massimo e' {TAG} (contano i separatori e due virgolette per ogni tag con spazi).")
    return r


def _nuovi(ora, d, avvisi):
    """I testi come saranno: controlla solo quello che cambia davvero, il resto l'ha gia' accettato YouTube."""
    dopo = ora | {"traduzioni": {k: dict(v) for k, v in ora["traduzioni"].items()}}
    if "titolo" in d:
        t = _stringa(d["titolo"], "Titolo")
        dopo["titolo"] = ora["titolo"] if _uguale("titolo", t, ora["titolo"]) else _titolo(t, avvisi)
    if "descrizione" in d:
        t = _stringa(d["descrizione"], "Descrizione")
        dopo["descrizione"] = ora["descrizione"] if _uguale("descrizione", t, ora["descrizione"]) else _descrizione(t, avvisi)
    if "tag" in d:
        come_prima = isinstance(d["tag"], list) and all(isinstance(x, str) for x in d["tag"]) and _uguale("tag", d["tag"], ora["tag"])
        nuovi = ora["tag"] if come_prima else _tag(d["tag"], avvisi)
        dopo["tag"] = ora["tag"] if _uguale("tag", nuovi, ora["tag"]) else nuovi
    if "lingua_audio" in d and d["lingua_audio"] != ora["lingua_audio"]:
        x = d["lingua_audio"]
        if not isinstance(x, str) or not LINGUA.fullmatch(x):
            raise Guasto("dati", "Lingua dell'audio non valida (esempi: it, en, ja).")
        if x.lower() == SENZA_PAROLE:
            raise Guasto("limiti", "«Senza parole» si mette solo da YouTube Studio, in Dettagli.")
        dopo["lingua_audio"] = x
    tr = d.get("traduzioni", {})
    if not isinstance(tr, dict) or any(not isinstance(v, dict) or set(v) - {"titolo", "descrizione"} for v in tr.values()):
        raise Guasto("dati", "Traduzioni: struttura non valida.")
    for k, v in tr.items():
        if k not in ora["traduzioni"]:
            raise Guasto("dati", "Traduzioni: il video non ha questa lingua. Le lingue nuove si aggiungono in YouTube Studio.")
        q = dopo["traduzioni"][k]
        for c, x in v.items():
            che = f"{c.capitalize()} in «{k}»"
            t = _stringa(x, che)
            if not _uguale(c, t, q[c]):
                q[c] = _titolo(t, avvisi, che) if c == "titolo" else _descrizione(t, avvisi, che)
    return dopo


def _avvisi(x, ora, dopo, diff):
    r = []
    cambiati = {(d["campo"], d["lingua"]) for d in diff}
    for c in ("titolo", "descrizione"):
        ferme = [k for k in ora["traduzioni"] if (c, None) in cambiati and (c, k) not in cambiati and ora["traduzioni"][k][c]]
        if ferme:
            r.append(f"{c.capitalize()}: resta vecchio nelle traduzioni ({', '.join(ferme)}). Chi guarda in quelle lingue vede ancora il testo di prima.")
    if diff and not dopo["lingua_audio"]:
        r.append("Al video manca la lingua dell'audio: YouTube mettera' da solo «en-US». Indicarla insieme (lingua_audio).")
    segni = [c for c in ("titolo", "descrizione") if any(q in dopo[c] for q in "<>")]     # nuovi non possono averli: sono testi vecchi
    if diff and segni:
        r.append(f"{' e '.join(segni).capitalize()}: ci sono gia' i segni < o >, che oggi YouTube non accetta. Se rifiuta la modifica, toglierli.")
    ignoti = sorted(set(x["snippet"]) - SOLO_LETTURA - set(SCRIVIBILI))
    if diff and ignoti:
        r.append("YouTube ha campi nuovi che questo programma non conosce, potrebbero azzerarsi: " + ", ".join(i[:40] for i in ignoti[:5]))
    return r


# ---- un video ----

def _leggi(yt, i):
    x = next((x for x in _voci(_esegui(yt.videos().list(part=PARTI, id=i))) if x.get("id") == i), None)
    if x and not isinstance(x.get("snippet"), dict):
        raise Guasto("rete", "YouTube ha dato una risposta illeggibile. Riprovare fra poco.", 60)
    return x


def _collegato():
    f = youtube.SEGRETI / "canale.json"
    if not f.is_file():
        raise Guasto("collegamento", "Canale non collegato: lanciare «collega».")
    return json.loads(f.read_text("utf-8"))["id"]


def _corpo(x, dopo, diff):
    """Dalla lettura appena fatta, con sopra solo i cambi."""
    s = {k: x["snippet"][k] for k in SCRIVIBILI if k in x["snippet"]}
    s |= {NOMI[d["campo"]]: d["dopo"] for d in diff if not d["lingua"]}
    b = {"id": x["id"], "snippet": s}
    if any(d["lingua"] for d in diff):     # la mappa sostituisce tutte le traduzioni: si rimandano tutte
        b["localizations"] = {k: {"title": v["titolo"], "description": v["descrizione"]} for k, v in dopo["traduzioni"].items()}
    return b


def _passati(x, diff):
    """Differenze chieste che su YouTube ancora non si vedono."""
    ora = _testi(x)
    return [d for d in diff if not _uguale(d["campo"], (ora["traduzioni"].get(d["lingua"], {}).get(d["campo"]) if d["lingua"] else ora[d["campo"]]) or "", d["dopo"])]


def _rileggi(yt, i, diff):
    """(video, differenze mancanti). Subito dopo una modifica YouTube puo' dare ancora il testo vecchio: fino a tre letture."""
    x, manca = None, diff
    for attesa in (0, 2, 5):
        if attesa:
            dormi(attesa)
        x = _leggi(yt, i) or x
        manca = _passati(x, diff) if x else diff
        if not manca:
            break
    return x, manca


def _copia(i, x, d):
    """La copia di prima, sul disco PRIMA della chiamata. esito resta «incerta» se il programma muore a meta'."""
    ora = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S-%f}"
    v = {"id": i, "ora": ora, "esito": "incerta", "cambi": [{k: q[k] for k in ("campo", "lingua", "dopo")} for q in d],
         "prima": {"snippet": {"title": "", "description": ""} | {k: x["snippet"][k] for k in x["snippet"] if k != "thumbnails"}, "localizations": x.get("localizations") or {}}}
    try:
        f = ferma(ferma(base(True) / "storia", True) / i, True) / f"{ora}.json"
        youtube.scrivi(f, json.dumps(v, ensure_ascii=False, indent=1))
    except OSError as e:
        raise Guasto("disco", f"Non riesco a salvare la copia di prima ({type(e).__name__}): niente e' stato scritto su YouTube.") from None

    def esito(e):
        with contextlib.suppress(OSError):     # la modifica su YouTube e' gia' decisa: il disco pieno non cambia la risposta
            youtube.scrivi(f, json.dumps(v | {"esito": e}, ensure_ascii=False, indent=1))
    return ora, esito


def _ritocca_elenco(i, x):
    """La pagina vede subito i testi nuovi, senza rileggere tutto il canale."""
    try:
        f = base() / "elenco.json"
        e = leggi(f)
        for v in e["video"]:
            if v["id"] == i:
                v |= _scheda(x)
        youtube.scrivi(f, json.dumps(e, ensure_ascii=False, indent=1))
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return True


def modifica(i, d, si=False, yt=None, da_copia=None):
    from googleapiclient.errors import HttpError
    from google.auth.exceptions import GoogleAuthError, TransportError
    if si and not isinstance(d.get("impronta"), str):
        raise Guasto("dati", "Manca l'impronta di quello che si stava guardando: rifare l'anteprima.")
    if not da_copia and not set(d) - {"impronta"}:
        raise Guasto("dati", "Niente da cambiare: indicare titolo, descrizione o tag.")
    mio = _collegato()
    with _blocco() if si else contextlib.nullcontext():
        yt = yt or youtube.servizio()
        x = _leggi(yt, i)
        if not x:
            raise Guasto("non_trovato", "Video non trovato: forse cancellato. Aggiornare l'elenco.")
        if x["snippet"].get("channelId") != mio:
            raise Guasto("non_trovato", "Questo video non e' del canale collegato.")
        s, avvisi = _scheda(x), []
        ora = {k: s[k] for k in (*NOMI, "traduzioni")}
        if d.get("impronta") is not None and d["impronta"] != s["impronta"]:
            raise Guasto("cambiato", "Nel frattempo i testi di questo video sono cambiati su YouTube. Niente e' stato scritto: guardare come sono adesso e rifare.", adesso=s)
        if da_copia:
            d = _da_copia(da_copia, ora, avvisi)
        dopo = _nuovi(ora, d, avvisi)
        diff = _differenze(ora, dopo)
        if diff and dopo["lingua_audio"] == SENZA_PAROLE:      # rimandarla = rifiuto, 51 punti persi; non mandarla = YouTube mette en-US
            raise Guasto("limiti", "Questo video e' segnato «senza parole», e YouTube non accetta questo segno dai programmi: niente e' stato scritto. "
                         "Cambiare i testi in YouTube Studio" + ("." if da_copia else ", oppure indicare insieme un'altra lingua dell'audio."))
        r = {"id": i, "titolo_ora": ora["titolo"], "impronta": s["impronta"], "differenze": diff, "avvisi": avvisi + _avvisi(x, ora, dopo, diff),
             "costo": TOTALE if diff else 0, "scritto": False}
        if not si or not diff:
            return r
        q, esito = _copia(i, x, diff)
        r["copia"] = q
        b = _corpo(x, dopo, diff)
        richiesta = yt.videos().update(part=",".join(k for k in ("snippet", "localizations") if k in b), body=b)
        if getattr(richiesta, "http", None) is not None:
            richiesta.http = _UnaVolta(richiesta.http)
        persa = False
        try:
            _esegui(richiesta, SCRITTURA)
        except HttpError as e:
            if e.resp.status < 500:
                esito("rifiutata")
                g = _guasto(e)
                g.altro |= {"copia": q}
                raise g
            persa = True
        except TransportError:
            persa = True
        except GoogleAuthError:            # permesso tolto: la modifica non e' mai stata accettata
            esito("rifiutata")
            raise
        except (*youtube.rete(), ValueError, Guasto):   # ValueError e Guasto: risposta arrivata ma illeggibile o vuota
            persa = True
        try:
            y, manca = _rileggi(yt, i, diff)
        except Exception as e:             # la scrittura e' partita: qualunque guasto qui non deve nasconderlo
            y, manca, perche = None, diff, _guasto(e) if isinstance(e, HttpError) else None
            fine = f" {perche}" if perche and perche.tipo == "quota" else ""
            if persa:
                raise Guasto("incerta", "La risposta di YouTube si e' persa e non riesco a rileggere: la modifica puo' essere passata o no. "
                             "Aggiornare l'elenco e guardare, prima di riprovare." + fine, perche.attesa if perche else None, copia=q)
            esito("fatta")
            r["avvisi"].append("YouTube ha accettato la modifica, ma non sono riuscito a rileggerla per controllo." + fine)
            return r | {"scritto": True, "verificata": False, "recuperata": False}
        if persa and manca:
            if y and impronta(_testi(y)) == s["impronta"] and len(manca) == len(diff):
                esito("non passata")
                raise Guasto("non_passata", "La risposta di YouTube si e' persa. Ho riletto il video: ha ancora i testi di prima. "
                             "Aspettare un minuto, aggiornare l'elenco e riprovare solo se e' ancora cosi'.", 60, copia=q)
            raise Guasto("incerta", "La risposta di YouTube si e' persa e il video non e' ne' come prima ne' come chiesto: guardarlo in YouTube Studio.", copia=q)
        esito("fatta")
        if manca:
            r["avvisi"].append("YouTube ha accettato, ma rileggendo risulta ancora diverso: " + ", ".join(sorted({m["campo"].replace("_", " ") for m in manca})) +
                               ". Puo' tardare qualche minuto: aggiornare e ricontrollare.")
        elif y:
            r["avvisi"] += _di_troppo(x, y, diff)
            r["impronta"] = _scheda(y)["impronta"]
            if not _ritocca_elenco(i, y):
                r["avvisi"].append("Elenco non aggiornato: lanciare «aggiorna».")
        return r | {"scritto": True, "verificata": not manca, "recuperata": persa}


def _di_troppo(x, y, diff):
    """Quello che e' cambiato senza chiederlo."""
    chiesti = {(d["campo"], d["lingua"]) for d in diff}
    a, b = _testi(x), _testi(y)
    r = [c for c in ("titolo", "descrizione", "tag") if (c, None) not in chiesti and not _uguale(c, a[c], b[c])]
    if ("lingua_audio", None) not in chiesti and a["lingua_audio"] != b["lingua_audio"]:
        r.append(f"lingua dell'audio (ora {b['lingua_audio'] or 'nessuna'})")
    r += [n for k, n in (("categoryId", "categoria"), ("defaultLanguage", "lingua dei testi")) if x["snippet"].get(k) != y["snippet"].get(k)]
    if any(a["traduzioni"].get(k, {}).get(c) != b["traduzioni"].get(k, {}).get(c) and (c, k) not in chiesti
           for k in {*a["traduzioni"], *b["traduzioni"]} for c in ("titolo", "descrizione")):
        r.append("traduzioni")
    if (x.get("status") or {}).get("privacyStatus") != (y.get("status") or {}).get("privacyStatus"):
        r.append("visibilita'")
    return ["Cambiato anche senza chiederlo: " + ", ".join(r) + "."] if r else []


# ---- copie di prima ----

def storia(i):
    r = []
    try:
        copie = sorted(ferma(ferma(base() / "storia") / i).glob("*.json"), reverse=True)
    except OSError:                        # nessuna copia, o non e' una cartella vera
        return r
    for f in copie:
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            v = leggi(f)
            if v["id"] == i and ORA.fullmatch(f.stem):
                r.append({"ora": f.stem, "esito": v["esito"], "titolo": v["prima"]["snippet"]["title"], "cambi": [{k: c[k] for k in ("campo", "lingua")} for c in v["cambi"]]})
    return r


def _intera(p):
    """La copia ha tutto e della forma giusta? Quello che manca verrebbe preso per vuoto, e cancellato dal video."""
    s, tr = p["snippet"], p.get("localizations", {})
    return (all(isinstance(s[k], str) for k in ("title", "description")) and isinstance(tr, dict) and
            isinstance(s.get("tags", []), list) and all(isinstance(x, str) for x in s.get("tags", [])) and
            all(s.get(k) is None or isinstance(s[k], str) and LINGUA.fullmatch(s[k]) for k in ("defaultLanguage", "defaultAudioLanguage")) and
            all(isinstance(v["title"], str) and isinstance(v.get("description", ""), str) for v in tr.values()))


def _da_copia(v, ora, avvisi):
    """Un pezzo per volta: quello che oggi YouTube non accetta resta com'e' adesso e si dice, il resto si rimette."""
    t, d = _testi(v["prima"]), {"traduzioni": {}}

    def ammesso(pezzo, come="resta quello di adesso"):
        try:
            _nuovi(ora, pezzo, [])
        except Guasto as e:
            avvisi.append(f"Non rimesso dalla copia, {come}. {e}")
            return False
        return True
    d |= {c: t[c] for c in ("titolo", "descrizione") if ammesso({c: t[c]})}
    tag = t["tag"] if _uguale("tag", t["tag"], ora["tag"]) else [x for x in t["tag"] if ammesso({"tag": [x]}, "tag saltato")]
    if (tag or not t["tag"]) and ammesso({"tag": tag}):
        d["tag"] = tag
    for k, q in t["traduzioni"].items():
        if k in ora["traduzioni"]:
            d["traduzioni"][k] = {c: x for c, x in q.items() if ammesso({"traduzioni": {k: {c: x}}})}
    a, b = t["lingua_audio"], ora["lingua_audio"]
    if a == SENZA_PAROLE != b:
        avvisi.append(f"Nella copia l'audio era «senza parole» (zxx): si rimette solo da YouTube Studio, in Dettagli. Resta «{b or 'nessuna lingua'}».")
    elif a:
        d["lingua_audio"] = a
    elif b:
        avvisi.append(f"Lingua dell'audio: resta «{b}», nella copia non c'era. Da qui non si puo' togliere.")
    if perse := sorted(set(t["traduzioni"]) - set(ora["traduzioni"])):
        avvisi.append(f"Traduzioni tolte nel frattempo e non rimesse: {', '.join(perse)}.")
    return d


def ripristina(i, quando, d, si=False, yt=None):
    try:
        v = leggi(ferma(ferma(base() / "storia") / i) / f"{quando}.json")
        if v["id"] != i or not _intera(v["prima"]):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise Guasto("non_trovato", "Copia non trovata o rovinata.")
    return modifica(i, d, si, yt, da_copia=v)


# ---- i blocchi di «Descrizioni» nei video gia' caricati ----
PARTI_BLOCCHI = PARTI + ",paidProductPlacementDetails"
BLOCCHI_VIDEO = 200


def _blocchi_video(yt, mio, cfg, v, solo=False):
    """Un video: (cosa, testo) con cosa in «cambiato», «uguale», «saltato». Rifarlo non duplica niente."""
    from googleapiclient.errors import HttpError
    from google.auth.exceptions import TransportError
    i = v["id"]
    x = next((x for x in _voci(_esegui(yt.videos().list(part=PARTI_BLOCCHI, id=i))) if x.get("id") == i and isinstance(x.get("snippet"), dict)), None)
    if not x or x["snippet"].get("channelId") != mio:
        return "saltato", "non è più sul canale"
    t = _testi(x)
    if impronta(t) != v["impronta"]:
        return "saltato", "i testi sono cambiati su YouTube: aggiorna il canale e riguarda l'anteprima"
    if t["lingua_audio"] == SENZA_PAROLE:
        return "saltato", "è segnato «senza parole»: YouTube non lascia cambiarlo da un programma"
    chiavi = (i, youtube.di_chi(i))
    m = descrizioni.messe(progetto.USCITE, i, cfg)
    vecchi, c = (m or {}).get("legami") or [], descrizioni.legame(cfg, chiavi)
    if solo:
        nuova, c, no = descrizioni.solo_legame(t["descrizione"], cfg, m, chiavi)
    else:
        nuova, no = descrizioni.nuova(t["descrizione"], cfg, m, chiavi)
    if no:
        return "saltato", no
    pezzi = ([p for p in (m or {}).get("ora") or [] if p not in vecchi] + ([c] if c else []) if solo else
             [p for q in descrizioni.parti(cfg, "youtube", chiavi) for p in q])
    legami = [c] if c else []
    ora_ = (x.get("paidProductPlacementDetails") or {}).get("hasPaidProductPlacement") is True
    voluto, nostro = descrizioni.pagato(cfg, chiavi), bool(m and m["pagato"])
    # la dichiarazione si toglie solo se l'avevamo messa noi
    segna_ = None if solo else True if voluto and not ora_ else False if not voluto and ora_ and nostro else None
    finale = {"pagato": segna_ if segna_ is not None else nostro, "visto": segna_ if segna_ is not None else ora_, "legami": legami}
    uguale = _uguale("descrizione", nuova, t["descrizione"])
    try:
        if uguale and segna_ is None:
            youtube.ricorda(i, pezzi, **finale)
            return "uguale", ""
        youtube.ricorda(i, m["ora"] if m else [], forse=pezzi, pagato=nostro or segna_ is True, visto=ora_, legami=vecchi + legami)      # PRIMA di scrivere: se si perde la risposta si riconoscono tutti e due
    except OSError as e:
        raise Guasto("disco", f"Non riesco a segnare sul PC cosa sto per scrivere ({type(e).__name__}): non scrivo.") from None
    diff = [] if uguale else [{"campo": "descrizione", "lingua": None, "prima": t["descrizione"], "dopo": nuova}]
    esito = _copia(i, x, diff)[1] if diff else lambda e: None
    b = _corpo(x, t, diff) if diff else {"id": i}
    if segna_ is not None:
        b["paidProductPlacementDetails"] = {"hasPaidProductPlacement": segna_}
    richiesta = yt.videos().update(part=",".join(k for k in ("snippet", "paidProductPlacementDetails") if k in b), body=b)
    if getattr(richiesta, "http", None) is not None:
        richiesta.http = _UnaVolta(richiesta.http)
    try:
        _esegui(richiesta, SCRITTURA)
    except HttpError as e:
        if e.resp.status >= 500:
            raise Guasto("incerta", "La risposta di YouTube si è persa: rifare l'aggiornamento, che riconosce quello che è passato.") from None
        esito("rifiutata")
        g = _guasto(e)
        if g.tipo != "rifiuto":
            raise g
        return "saltato", str(g)
    except (TransportError, *youtube.rete(), ValueError):
        raise Guasto("incerta", "La risposta di YouTube si è persa: rifare l'aggiornamento, che riconosce quello che è passato.") from None
    esito("fatta")
    youtube.ricorda(i, pezzi, **finale)
    if diff:
        x["snippet"]["description"] = nuova
        _ritocca_elenco(i, x)
    return "cambiato", ""


def blocchi(d, yt=None):
    voci = d.get("video")
    if not (isinstance(voci, list) and 0 < len(voci) <= BLOCCHI_VIDEO and all(isinstance(v, dict) and isinstance(v.get("id"), str) and VIDEO.fullmatch(v["id"]) and isinstance(v.get("impronta"), str) for v in voci)):
        raise Guasto("dati", "Richiesta non valida.")
    try:
        cfg = descrizioni.leggi()
    except descrizioni.Storto as e:
        raise Guasto("dati", str(e)) from None
    if descrizioni.impronta(cfg) != d.get("cfg"):
        raise Guasto("cambiato", "I blocchi sono cambiati dopo l'elenco che hai confermato: riguardalo e conferma di nuovo.")
    if d.get("solo") not in (None, "collegamenti"):
        raise Guasto("dati", "Richiesta non valida.")
    mio = _collegato()
    r = {"cambiati": 0, "uguali": 0, "saltati": []}
    with _blocco():
        yt = yt or youtube.servizio()
        for v in voci:
            try:
                cosa, perche = _blocchi_video(yt, mio, cfg, v, d.get("solo") == "collegamenti")
            except Guasto as e:
                e.altro |= r
                raise
            except Exception as e:
                from googleapiclient.errors import HttpError
                if not isinstance(e, HttpError):
                    raise
                g = _guasto(e)                     # la lettura: quota finita o rete
                g.altro |= r
                raise g from None
            if cosa == "saltato":
                r["saltati"].append([v["id"], perche])
            else:
                r["cambiati" if cosa == "cambiato" else "uguali"] += 1
    return r


# ---- tutto il canale ----

class _Fermo(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


RETE = urllib.request.build_opener(_Fermo, urllib.request.ProxyHandler({}))


UNA_PER_VOLTA = threading.Lock()


def _misure(b):
    """(larghezza, altezza) scritte nel JPEG, senza aprirlo: pochi byte possono chiedere mezzo giga."""
    n = 2
    while n + 9 <= len(b) and b[n] == 0xFF:
        m = b[n + 1]
        if m == 0xFF:                      # riempitivo
            n += 1
        elif 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(b[n + 7:n + 9], "big"), int.from_bytes(b[n + 5:n + 7], "big")
        else:
            n += 2 + int.from_bytes(b[n + 2:n + 4], "big")
    return 0, 0


def _jpeg(b):
    """Un JPEG che si apre davvero, non solo i primi byte."""
    if b[:3] != b"\xff\xd8\xff" or not all(16 <= x <= COPERTINA_LATO for x in _misure(b)):
        return False
    try:
        with UNA_PER_VOLTA:                # max_pixels: una seconda misura piu' avanti nel file
            p = subprocess.run(["ffprobe", "-v", "error", "-max_pixels", str(COPERTINA_LATO ** 2), "-f", "jpeg_pipe", "-show_entries", "frame=width,height", "-of", "json", "-"], input=b, capture_output=True, timeout=20)
        q = json.loads(p.stdout or b"{}").get("frames") or [{}]
        return p.returncode == 0 and not p.stderr.strip() and all(16 <= q[0].get(k, 0) <= COPERTINA_LATO for k in ("width", "height"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def _copertina(d, i, url, vecchia):
    """(voce dell'indice, a posto?, scritta?). Se va male resta quella di prima, se c'e'."""
    f = d / f"{i}.jpg"
    c = f.exists() and vecchia or None
    try:
        u = urllib.parse.urlsplit(url or "")
        if u.scheme != "https" or u.port not in (None, 443) or u.username or not COPERTINA_HOST.fullmatch(u.hostname or ""):
            return c, False, False
        h = {"User-Agent": "studio-video", "Accept": "image/jpeg"}
        if c and c.get("strada") == u.path and c.get("etag"):
            h["If-None-Match"] = c["etag"]
        fine, b = time.monotonic() + COPERTINA_ATTESA, b""
        with RETE.open(urllib.request.Request(url, headers=h), timeout=COPERTINA_ATTESA) as r:
            etag = r.headers.get("ETag") or ""
            while pezzo := r.read1(65536):
                b += pezzo
                if len(b) > COPERTINA_PESO or time.monotonic() > fine:
                    return c, False, False
            if r.length:                   # chiusa a meta'
                return c, False, False
        v = {"strada": u.path, "etag": etag[:200], "v": hashlib.sha256(b).hexdigest()[:16]}
        if c and c.get("v") == v["v"]:
            return v, True, False
        if not _jpeg(b):
            return c, False, False
        t = f.with_suffix(".part")
        t.unlink(missing_ok=True)
        with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644), "wb") as h:
            h.write(b)
        t.replace(f)
        return v, True, True
    except urllib.error.HTTPError as e:
        e.close()
        return c, bool(c) and e.code == 304, False
    except (OSError, http.client.HTTPException, ValueError):
        return c, False, False


def _copertine(indirizzi):
    d = ferma(base(True) / "copertine", True)
    try:
        indice = leggi(d / "indice.json")
        indice = {k: v for k, v in indice.items() if isinstance(v, dict)}
    except (OSError, ValueError, AttributeError):
        indice = {}
    with ThreadPoolExecutor(6) as p:
        r = dict(zip(indirizzi, p.map(lambda i: _copertina(d, i, indirizzi[i], indice.get(i)), indirizzi)))
    nuovo = {i: v for i, (v, _, _) in r.items() if v}
    youtube.scrivi(d / "indice.json", json.dumps(nuovo, indent=1))
    return nuovo, sum(n for _, _, n in r.values()), sum(not b for _, b, _ in r.values())


def _secondi(t):
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", t or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else None


def _video(x):
    s, st, n = x["snippet"], x["status"], x.get("statistics") or {}
    num = lambda k: int(n[k]) if str(n.get(k, "")).isdigit() else None
    stato = {"public": "pubblico", "private": "privato", "unlisted": "non_in_elenco"}.get(st["privacyStatus"], "altro")
    return {"id": x["id"]} | _scheda(x) | {
        "stato": "programmato" if stato == "privato" and st.get("publishAt") else stato, "programmato": st.get("publishAt"), "caricamento": st.get("uploadStatus"),
        "data": s.get("publishedAt"), "secondi": _secondi((x.get("contentDetails") or {}).get("duration")),
        "visite": num("viewCount"), "mi_piace": num("likeCount"), "commenti": num("commentCount"), "playlist": [], "copertina": None}


def _soglia(n):
    """Quanti possono mancare prima di non credere alla risposta."""
    return max(2, n // 10)


def _tengo(che, visti, attesi):
    return Guasto("rete", f"YouTube ha dato solo {visti} {che} su {attesi}: tengo l'elenco di prima. Riprovare fra poco.", 60)


def _di_prima(canale):
    """(id dei video, playlist per id) dell'ultimo elenco buono dello stesso canale."""
    try:
        e = leggi(base() / "elenco.json")
        if e["canale"]["id"] == canale:
            return [v["id"] for v in e["video"]], {p["id"]: {"titolo": str(p["titolo"]), "video": list(p["video"]), "mancanti": p.get("mancanti")} for p in e["playlist"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return [], {}


def _schede(yt, ids):
    r = {}
    for n in range(0, len(ids), 50):
        for x in _voci(_esegui(yt.videos().list(part="snippet,status,statistics,contentDetails,localizations", id=",".join(ids[n:n + 50])))):
            r[x["id"]] = x
    return r


def _ritrovati(che, trovati, voci, totale, prima, chiedi, avvisi):
    """L'elenco dato da YouTube e' intero? Chi c'era e non c'e' piu' si chiede per id: se esiste ancora torna indietro {id: risorsa}, da tenere."""
    if voci < (totale or 0):
        if not voci or totale - voci > _soglia(totale):
            raise _tengo(che, voci, totale)
        avvisi.append(f"YouTube conta {totale} {che} ma ne ha elencati {voci}.")
    spariti = [i for i in prima if i not in trovati]
    vivi = chiedi(spariti) if spariti else {}
    morti = [i for i in spariti if i not in vivi]
    if len(vivi) > _soglia(len(prima)) or totale is None and len(spariti) > _soglia(len(prima)):
        raise _tengo(che, len(trovati), len(prima))
    if len(morti) == len(prima) > 2:
        raise Guasto("rete", f"Per YouTube sono spariti tutti i {len(prima)} {che}: tengo l'elenco di prima. Riprovare; se e' vero, cancellare uscite/canale/elenco.json.", 60)
    if vivi:
        avvisi.append(f"{len(vivi)} {che} non elencati ma ancora su YouTube, tenuti: {', '.join(vivi)}")
    if morti:
        avvisi.append(f"{len(morti)} {che} non ci sono piu' su YouTube: {', '.join(morti)}")
    return vivi


def _contenuto(yt, p, prima, avvisi):
    """(voci di una playlist, quante ne mancano)."""
    conto, titolo = p["contentDetails"].get("itemCount"), p["snippet"]["title"]
    vecchi = prima["video"] if prima else []
    if conto == 0 and not vecchi:
        return [], 0
    voci, totale = _tutte(yt.playlistItems(), part="snippet,contentDetails", playlistId=p["id"])
    attesi, qui = max(conto or 0, totale or 0), {x["contentDetails"]["videoId"] for x in voci}
    mancano, persi = max(0, attesi - len(voci)), [i for i in dict.fromkeys(vecchi) if i not in qui]
    # una playlist puo' nascondere sempre le stesse voci: ferma solo se ne mancano piu' di prima
    peggio = prima and isinstance(prima["mancanti"], int) and mancano > max(prima["mancanti"], _soglia(attesi))
    if attesi and not voci or peggio or conto is None and totale is None and len(persi) > _soglia(len(vecchi)):
        raise _tengo(f"video della playlist «{titolo}»", len(voci), attesi or len(vecchi))
    if mancano:
        avvisi.append(f"Playlist «{titolo}»: YouTube ha dato {len(voci)} video su {attesi}." + (f" Non ci sono piu': {', '.join(persi)}" if persi else ""))
    elif len(persi) > _soglia(len(vecchi)):
        avvisi.append(f"Playlist «{titolo}»: {len(persi)} video in meno di prima: {', '.join(persi)}")
    return voci, mancano


def aggiorna(yt=None):
    from googleapiclient.errors import HttpError
    with _blocco():
        yt = yt or youtube.servizio()
        global punti
        punti += 1
        try:
            youtube.stesso_canale(yt)
        except (AttributeError, KeyError, TypeError, IndexError):      # risposta vuota o di forma strana
            raise Guasto("rete", "YouTube ha dato una risposta vuota. Riprovare fra poco.", 60) from None
        c = (_esegui(yt.channels().list(part="snippet,contentDetails,statistics", mine=True)).get("items") or [None])[0]
        if not c:
            raise Guasto("rete", "YouTube non ha dato il canale. Riprovare fra poco.", 60)
        quanti, avvisi = int(c["statistics"].get("videoCount") or 0), []
        video_prima, liste_prima = _di_prima(c["id"])
        try:
            voci, totale = _tutte(yt.playlistItems(), part="contentDetails", playlistId=c["contentDetails"]["relatedPlaylists"]["uploads"])
        except HttpError as e:
            if "playlistNotFound" not in youtube.motivi(e) or quanti:
                raise
            voci, totale = [], 0           # canale senza video
        ids = list(dict.fromkeys(x["contentDetails"]["videoId"] for x in voci))
        vivi = _ritrovati("video", set(ids), len(voci), totale, video_prima,
                          lambda q: {i: x for i, x in _schede(yt, q).items() if x["snippet"].get("channelId") == c["id"]}, avvisi)
        crudi = _schede(yt, ids)
        if resto := [i for i in ids if i not in crudi]:       # chi manca si chiede una seconda volta
            crudi |= _schede(yt, resto)
        manca = [i for i in ids if i not in crudi]
        if ids and not crudi or len(manca) > _soglia(len(ids)) or len(crudi) + len(vivi) < quanti - _soglia(quanti):
            raise _tengo("video", len(crudi), max(len(ids), quanti))
        if manca:
            avvisi.append(f"{len(manca)} video senza scheda, forse cancellati da poco: {', '.join(manca)}")
        ids, crudi = [*ids, *vivi], crudi | vivi
        video = {i: _video(crudi[i]) for i in ids if i in crudi}
        liste, parti = [], "snippet,status,contentDetails"
        crude, totale = _tutte(yt.playlists(), part=parti, mine=True)
        per_id = lambda q: {x["id"]: x for n in range(0, len(q), 50) for x in _voci(_esegui(yt.playlists().list(part=parti, id=",".join(q[n:n + 50]))))}
        crude += _ritrovati("playlist", {p["id"] for p in crude}, len(crude), totale, liste_prima, per_id, avvisi).values()
        for p in crude:
            q = {"id": p["id"], "titolo": p["snippet"]["title"], "descrizione": p["snippet"].get("description", ""), "stato":
                 {"public": "pubblico", "private": "privato", "unlisted": "non_in_elenco"}.get(p["status"]["privacyStatus"], "altro"), "video": [], "altrui": {}, "non_disponibili": {}}
            voci, q["mancanti"] = _contenuto(yt, p, liste_prima.get(p["id"]), avvisi)
            for x in voci:
                i = x["contentDetails"]["videoId"]
                q["video"].append(i)
                if i not in video:         # senza proprietario: cancellato, o privato di altri. Nostro ma senza scheda: nemmeno quello si apre
                    q["altrui" if x["snippet"].get("videoOwnerChannelId") not in (None, c["id"]) else "non_disponibili"][i] = x["snippet"].get("title", "")
                elif p["id"] not in video[i]["playlist"]:
                    video[i]["playlist"].append(p["id"])
            liste.append(q)
        # da qui YouTube ha dato tutto: le copertine che mancano non fermano l'elenco
        mini = {i: crudi[i]["snippet"].get("thumbnails") or {} for i in video}
        indice, nuove, guaste = _copertine({i: next((m[k].get("url") for k in ("medium", "high", "default") if k in m), None) for i, m in mini.items()})
        for i, v in video.items():
            if i in indice:
                v["copertina"] = {"file": f"copertine/{i}.jpg", "v": indice[i]["v"]}
        if guaste:
            avvisi.append(f"{guaste} copertine non scaricate: resta quella di prima, dove c'era.")
        conti = {"video": len(video), "playlist": len(liste)} | {k: sum(v["stato"] == k for v in video.values()) for k in ("pubblico", "privato", "non_in_elenco", "programmato")}
        r = {"ora": datetime.now(timezone.utc).isoformat(timespec="seconds"), "canale": {"id": c["id"], "titolo": c["snippet"]["title"]}, "conteggi": conti, "punti": punti, "avvisi": avvisi}
        youtube.scrivi(base() / "elenco.json", json.dumps(r | {"video": list(video.values()), "playlist": liste}, ensure_ascii=False, indent=1))
        for f in ferma(base() / "copertine").glob("*.jpg"):
            if f.stem not in video and f.stem not in manca:
                f.unlink(missing_ok=True)
        return {"ora": r["ora"], "conteggi": conti, "copertine_nuove": nuove, "avvisi": avvisi}


# ---- riga di comando ----

def _entrata(ammesse):
    b = sys.stdin.buffer.read(ENTRATA + 1)
    try:
        d = json.loads(b) if len(b) <= ENTRATA else None
    except (ValueError, RecursionError):
        d = None
    if not isinstance(d, dict) or set(d) - set(ammesse) or not isinstance(d.get("impronta", ""), str):
        raise Guasto("dati", "Richiesta non valida.")
    return d


def _comando(a):
    c, si = a[0] if a else "", a[-1:] == ["--si"]
    r = a[1:-1] if si else a[1:]
    if a == ["blocchi", "--si"]:
        return blocchi(_entrata(("cfg", "video", "solo")))
    if len(r) != {"aggiorna": 0, "ripristina": 2}.get(c, 1) or r and not VIDEO.fullmatch(r[0]) or len(r) == 2 and not ORA.fullmatch(r[1]) or si and c not in ("modifica", "ripristina"):
        raise Guasto("dati", "Comando non valido.")
    if c == "aggiorna":
        return aggiorna()
    if c == "storia":
        return {"copie": storia(r[0])}
    if c == "ripristina":
        return ripristina(*r, _entrata(("impronta",)), si)
    if c in ("anteprima", "modifica"):
        return modifica(r[0], _entrata(("impronta", "titolo", "descrizione", "tag", "traduzioni", "lingua_audio")), si)
    raise Guasto("dati", "Comando non valido.")


def main(a):
    global punti
    punti = 0
    logging.disable(logging.CRITICAL)      # googleapiclient scrive da solo gli errori di Google
    male = lambda tipo, testo, attesa=None, **k: {"ok": False, "tipo": tipo, "errore": testo, "attesa": attesa} | k
    try:
        r = {"ok": True} | _comando(a)
    except Guasto as e:
        r = male(e.tipo, str(e), e.attesa, **e.altro)
    except progetto.Errore as e:           # solo testi di youtube.py
        r = male("collegamento", str(e))
    except Exception as e:                 # mai il messaggio: puo' portarsi dietro la richiesta
        from google.auth.exceptions import GoogleAuthError, TransportError
        from googleapiclient.errors import HttpError
        if isinstance(e, HttpError):
            g = _guasto(e)
            r = male(g.tipo, str(g), g.attesa)
        elif isinstance(e, GoogleAuthError) and not isinstance(e, TransportError):
            r = male("collegamento", "Permesso di YouTube scaduto o tolto: rifare «collega».")
        elif isinstance(e, OSError) and (e.filename or e.errno in (errno.ENOSPC, errno.EDQUOT, errno.EROFS, errno.EIO)):
            r = male("disco", f"Non riesco a leggere o scrivere i file del canale ({type(e).__name__}).")
        elif isinstance(e, youtube.rete()):
            r = male("rete", "YouTube non risponde. Riprovare fra poco.", 60)
        else:
            r = male("interno", f"Errore del programma ({type(e).__name__}).")
    print(json.dumps(r | {"punti": punti}))    # solo ASCII: nessun carattere puo' fermare la stampa
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
