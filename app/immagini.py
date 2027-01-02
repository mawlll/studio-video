"""Cerca e scarica una foto o una clip per ogni scena: il passo fra voce e montaggio. L'unico pezzo delle immagini che va in rete.

  python immagini.py <nome>                  sceglie dove manca. Si puo' interrompere e rilanciare: riprende da dove era
  python immagini.py <nome> --cambia 2       un'altra immagine per la scena 2 (quella di adesso non torna piu')
  python immagini.py <nome> --rifai          tutto da capo
  python immagini.py <nome> --vuote          solo le scene rimaste senza immagine
  python immagini.py <nome> --metti 2 <id>   nella scena 2 la foto o la clip caricata dalla pagina (coda/materiale/<id>), passata prima dal montatore
  python immagini.py <nome> --elenco         cosa e' stato scelto, senza rete

Scrive progetti/<nome>/immagini/: i file e fonti.json (fonte, autore, pagina, licenza, data). Il montaggio (studio.py, sfondi.py) legge solo quello.
NESSUNA SCENA VUOTA, in ordine: le parole della scena; altre parole; l'oggetto del video; se era un guasto passeggero, un altro giro dopo una pausa; un'immagine gia' accettata per
un'altra scena, tagliata o presa da un altro punto, che l'AI riguarda con la scena nuova davanti (Passo.riempi). Mai una fuori tema per riempire. Resta «grafica» solo se nel video non ce n'e' nemmeno una buona: la pagina avvisa, e
«Fai tutto» si ferma prima del montaggio. Uscita 0 anche allora; 1 solo se il progetto non si legge o il disco non si scrive.
Qui i file scaricati NON si aprono: si guardano solo i primi byte (tipo vero e misure). Li decodifica il montatore, che non ha rete ne' segreti: per provare che ogni file scelto si apra
davvero, e per fare una miniatura che la fonte non da' (pannello/fotografo.py). Se il montatore non c'e', la candidata senza miniatura si lascia, e i file rovinati si scoprono al montaggio (scheda.json, «vuote»).
Le scene senza parole da cercare (copioni di prima) le ricevono qui, con UNA richiesta di testo in tutto e mai a pagamento; se non si puo', dal loro testo.
Prima di scegliere, Gemini guarda le miniature (occhio.py): passa solo chi mostra proprio quello di cui parla la scena, se no si cerca ancora con altre parole; quella dell'immagine scelta resta accanto al file, per la pagina.
Ambiente: COLLEGAMENTI (chiavi e interruttori), CONTI (richieste fatte e risposte conservate), WIKIMEDIA_CONTATTO (facoltativo: pagina o indirizzo
che Wikimedia chiede ai programmi; va solo a loro), CODA (dove si parla col montatore)."""
import base64, contextlib, fcntl, hashlib, http.client, ipaddress, json, os, re, secrets, socket, ssl, stat, sys, threading, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit
from zoneinfo import ZoneInfo
import ai, chiavi, conti_ai, occhio, piano, progetto, sfondi
from sfondi import FONTI, LIBERE, MIO, SERVIZI, guarda, nudo, parole, riga

MB = 1 << 20
TETTO = {"mini": MB, "api": 4 * MB, "foto": 25 * MB, "clip": 60 * MB, "mio": 120 * MB, "tutto": 400 * MB}
SECONDI = {"mini": 15, "api": 25, "foto": 60, "clip": 180, "tutto": int(os.environ.get("IMMAGINI_SECONDI") or 900)}
SCENE, PROVE = 40, 4                       # scene cercate al massimo in un giro (le altre riusano quelle trovate), candidate da scaricare prima di arrendersi
QUANTE, GIRI = 6, (2, 2, 1)                # miniature in una richiesta all'AI; richieste al massimo per ognuna delle tre ricerche di una scena: sue parole, altre parole, oggetto del video
CALMA = (20, 60)                           # secondi di pausa prima di riprovare le scene rimaste senza per un guasto passeggero (Gemini, siti)
SUBITO = 1                                 # e prima di richiedere una miniatura non arrivata
MUTE = 6                                   # miniature mancate di fila da una fonte: poi non le si chiedono piu', si passa subito ai file interi delle migliori
A_SCENA = 120                              # secondi che una scena puo' sempre usare; di piu' solo se alle altre ne resta
DAL_FILE = 3                               # per una scena: miniature da farsi dal file intero, quando la fonte non la da'
SENZA = {"chiave", "spento"}               # solo qui un'immagine non guardata puo' entrare: non c'e' chi la guardi, o l'ha deciso l'utente
# elenco chiuso: (dove si cerca, da dove si scarica). Si ricontrolla a ogni rimando
HOST = {"commons": ("commons.wikimedia.org", {"upload.wikimedia.org", "thumb.wikimedia.org"}), "openverse": ("api.openverse.org", {"live.staticflickr.com", "upload.wikimedia.org", "thumb.wikimedia.org"}),
        "pixabay": ("pixabay.com", {"pixabay.com", "cdn.pixabay.com"}), "pexels": ("api.pexels.com", {"images.pexels.com", "videos.pexels.com"}),
        "coverr": ("api.coverr.co", {"storage.coverr.co", "cdn.coverr.co"}),
        "nasa": ("images-api.nasa.gov", {"images-assets.nasa.gov"}), "nasa_file": ("images-assets.nasa.gov", set()),
        "met": ("collectionapi.metmuseum.org", {"images.metmuseum.org", "images2.metmuseum.org"}), "cleveland": ("openaccess-api.clevelandart.org", {"openaccess-cdn.clevelandart.org"}),
        "aic": ("api.artic.edu", {"www.artic.edu"}), "cloudflare": ("api.cloudflare.com", set())}
LIMITI = {"openverse": (10, 86400), "pixabay": (90, 60), "pexels": (180, 3600), "coverr": (45, 3600),      # richieste, in quanti secondi
          "aic": (50, 60), "cloudflare": (100, 86400)}      # AIC: 60 al minuto senza registrarsi. Cloudflare: 10.000 neuroni al giorno gratis, un'immagine ne costa circa 60: 100 stanno sotto
CONSERVA = {"pixabay": 86400, "coverr": 3600}            # Pixabay: 24 ore, lo chiede lui. Coverr: gli indirizzi scadono
PROGRAMMA = "studio-video/1.0"
PER_HOST = {h: {"AIC-User-Agent": PROGRAMMA} for h in ("api.artic.edu", "www.artic.edu")}      # lo chiede l'Art Institute of Chicago: nome del programma, mai una persona
SOBRIE = {"openverse", "nasa", "met", "cleveland", "aic"}      # poche richieste: una ricerca per scena, e una per il tema del video. I musei ne costano piu' d'una a ricerca
AI_MODELLO, AI_PAGINA = "@cf/black-forest-labs/flux-1-schnell", "https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/"
AI_PROVE, AI_GIRO = 2, 12                  # immagini generate al massimo per una scena, e in un giro intero


class Guasto(Exception):
    """Testo senza indirizzi: nell'indirizzo puo' esserci la chiave. tipo: rete, assente (non c'e', inutile richiederlo), limite, chiave, rifiutato, risposta."""
    def __init__(self, tipo, testo, attesa=None):
        self.tipo, self.attesa = tipo, attesa
        super().__init__(testo)


# ---- rete ----
def pubblici(host):
    """Gli indirizzi di un host, tutti pubblici: se anche uno solo e' di casa, niente."""
    try:
        r = list(dict.fromkeys(x[4][0].split("%")[0] for x in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    except OSError:
        raise Guasto("rete", f"{host} non si trova") from None
    for x in r:
        a = ipaddress.ip_address(x)
        a = getattr(a, "ipv4_mapped", None) or a
        if not a.is_global or a.is_multicast or a in ipaddress.ip_network("64:ff9b::/96"):
            raise Guasto("rifiutato", f"{host} porta a un indirizzo non pubblico")
    if not r:
        raise Guasto("rete", f"{host} non si trova")
    return r


class _Https(http.client.HTTPSConnection):
    """Si collega proprio all'indirizzo controllato, non a quello che il DNS direbbe un attimo dopo."""
    def connect(self):
        for k, ip in enumerate(ips := pubblici(self.host)):
            try:
                s = socket.create_connection((ip, 443), self.timeout)
                break
            except OSError:
                if k == len(ips) - 1:
                    raise
        self.sock = self._context.wrap_socket(s, server_hostname=self.host)


def collega(host):
    return _Https(host, timeout=20, context=ssl.create_default_context())


_ultima, PAUSA = {}, 2.0                                 # Wikimedia chiede richieste in fila, non a raffica


def _con_calma(host):
    if host.endswith(".wikimedia.org"):
        time.sleep(max(0, _ultima.get("wikimedia", -9e9) + PAUSA - time.monotonic()))
        _ultima["wikimedia"] = time.monotonic()


def scarica(url, ammessi, tetto, secondi, testate=None, dove=None, rimandi=3):
    """Come _scarica; se il sito chiede di aspettare poco, si aspetta e si riprova una volta sola."""
    try:
        return _scarica(url, ammessi, tetto, secondi, testate, dove, rimandi)
    except Guasto as g:
        if g.tipo != "limite" or not g.attesa or g.attesa > ASPETTA:
            raise
        time.sleep(g.attesa)
        if dove:
            dove.seek(0); dove.truncate()
        return _scarica(url, ammessi, tetto, secondi, testate, dove, rimandi)


ASPETTA = 45


def _scarica(url, ammessi, tetto, secondi, testate, dove, rimandi, corpo=None):
    """Byte della risposta, o quanti ne ha scritti in `dove`. Solo https, porta 443, host nell'elenco, a ogni passo."""
    limite = time.monotonic() + secondi
    for _ in range(rimandi + 1):
        try:
            p = urlsplit(url)
            storto = p.scheme != "https" or p.hostname not in ammessi or p.port not in (None, 443) or p.username is not None or p.password is not None
        except ValueError:
            storto = True
        if storto:
            raise Guasto("rifiutato", "indirizzo fuori dall'elenco")
        _con_calma(p.hostname)
        c = collega(p.hostname)
        # anche chi manda le intestazioni a goccia finisce qui
        guardia = threading.Timer(max(.1, limite - time.monotonic()), lambda c=c: c.sock and c.sock.shutdown(socket.SHUT_RDWR))
        guardia.daemon = True
        guardia.start()
        try:
            c.request("GET" if corpo is None else "POST", quote(p.path or "/", safe="/%:@!$&'()*+,;=~") + (f"?{quote(p.query, safe='/%:@!$&()*+,;=~?')}" if p.query else ""), corpo,
                      headers={"User-Agent": chi_sono(p.hostname), "Accept": "*/*", "Accept-Encoding": "identity"} | PER_HOST.get(p.hostname, {}) | (testate or {}))
            r = c.getresponse()
            if r.status in (301, 302, 303, 307, 308):
                url = urljoin(url, r.getheader("Location") or "")
                continue
            if r.status != 200:
                corpo = r.read(2000).decode("utf-8", "replace").lower()
                raise Guasto("limite" if r.status == 429 else "chiave" if r.status in (401, 403) or "api key" in corpo else "assente" if r.status in (404, 410) else "rete", f"HTTP {r.status}",
                             int(a) if (a := (r.getheader("Retry-After") or "10" * p.hostname.endswith(".wikimedia.org")).strip()).isdecimal() and len(a) < 7 else None)
            n = r.getheader("Content-Length") or ""
            if n.isdecimal() and int(n) > tetto:
                raise Guasto("rifiutato", f"file oltre {tetto // MB} MB")
            tot, pezzi = 0, []
            while b := r.read1(65536):
                tot += len(b)
                if tot > tetto:
                    raise Guasto("rifiutato", f"file oltre {tetto // MB} MB")
                if time.monotonic() > limite:
                    raise TimeoutError
                dove.write(b) if dove else pezzi.append(b)
            if time.monotonic() > limite or n.isdecimal() and tot != int(n):
                raise Guasto("rete", "scaricamento a meta'")
            return tot if dove else b"".join(pezzi)
        except (OSError, http.client.HTTPException, ValueError) as e:
            raise Guasto("rete", f"non risponde ({type(e).__name__})") from None
        finally:
            guardia.cancel()
            c.close()
    raise Guasto("rifiutato", "troppi rimandi")


def chi_sono(host):
    c = os.environ.get("WIKIMEDIA_CONTATTO", "").strip()
    return f"{PROGRAMMA} ({c})" if host.endswith(".wikimedia.org") and re.fullmatch(r"[A-Za-z0-9@:/._+-]{5,120}", c) else PROGRAMMA


# ---- richieste fatte e risposte conservate: in conti/, che il montatore non vede ----
def deposito():
    p = progetto.conti() / "immagini"
    p.mkdir(parents=True, exist_ok=True)
    return p


def scrivi(p, d):
    t = p.with_name(f"{p.name}.{os.getpid()}.part")
    t.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    t.replace(p)


@contextlib.contextmanager
def _uso():
    p = deposito()
    with open(p / ".blocco", "a") as b:
        fcntl.flock(b, fcntl.LOCK_EX)
        try:
            d = json.loads((p / "uso.json").read_text("utf-8"))
            d = {k: [t for t in v if type(t) in (int, float)] for k, v in d.items() if isinstance(v, list)}
        except FileNotFoundError:
            d = {}
        except (OSError, ValueError, AttributeError):    # non si sa quante ne restano: si conta come finite, e si ricomincia a contare
            d = {k: [time.time()] * n for k, (n, _) in LIMITI.items()}
        yield d
        scrivi(p / "uso.json", d)


def _conto(fonte, sigla):
    return fonte + (f":{sigla}" if sigla else "")


def prenota(fonte, sigla=""):
    """Una richiesta in piu', contata PRIMA di farla. False se il limite di oggi (o dell'ora) e' raggiunto."""
    n, finestra = LIMITI.get(fonte, (0, 0))
    if not n:
        return True
    with _uso() as d:
        k = _conto(fonte, sigla)
        d[k] = [t for t in d.get(k, []) if t > time.time() - finestra]
        if len(d[k]) >= n:
            return False
        d[k].append(time.time())
        return True


def finita(fonte, sigla=""):
    """L'ha detto il servizio (429): per questa finestra basta."""
    if fonte in LIMITI:
        with _uso() as d:
            d[_conto(fonte, sigla)] = [time.time()] * LIMITI[fonte][0]


def _json(fonte, strada, q, testate=None, segreto=None, sigla="", forma=dict):
    """Risposta di una ricerca, conservata. `segreto` = parametri con la chiave: mai nel nome del file ne' nel registro."""
    casa = deposito() / "risposte"
    casa.mkdir(exist_ok=True)
    f = casa / (fonte + "_" + hashlib.sha256(json.dumps([strada, q], sort_keys=True).encode()).hexdigest()[:32] + ".json")
    with contextlib.suppress(OSError, ValueError):
        if time.time() - f.stat().st_mtime < CONSERVA.get(fonte, 7 * 86400):
            return json.loads(f.read_text("utf-8"))
    if not prenota(fonte, sigla):
        raise Guasto("limite", "limite di richieste raggiunto")
    host = HOST[fonte][0]
    try:
        # con una chiave nessun rimando: non va portata altrove
        b = scarica(f"https://{host}{strada}?{urlencode(q | (segreto or {}))}", {host}, TETTO["api"], SECONDI["api"], testate, rimandi=0 if segreto or testate else 2)
        d = json.loads(b)
        if not isinstance(d, forma):
            raise ValueError
    except Guasto as g:
        if g.tipo == "limite":
            finita(fonte, sigla)
        raise
    except (ValueError, RecursionError):
        raise Guasto("risposta", "risposta incomprensibile") from None
    if forma is not dict or "error" not in d:
        with contextlib.suppress(OSError):
            scrivi(f, d)
    return d


def pulisci():
    """Risposte vecchie via."""
    with contextlib.suppress(OSError):
        for x in (deposito() / "risposte").iterdir():
            if time.time() - x.stat().st_mtime > 7 * 86400:
                x.unlink()


# ---- fonti: ognuna torna [candidata]. Quello che arriva non e' fidato: si prende solo cio' che ha la forma giusta ----
def _candidata(fonte, tipo, i, url, w, h, titolo="", testo="", autore="", pagina="", lic=None, secondi=0, voto=0, mini=None):
    try:
        i, w, h, secondi = str(i), int(w), int(h), float(secondi or 0)
    except (TypeError, ValueError):
        return None
    if not isinstance(url, str) or not isinstance(pagina, str) or not re.fullmatch(r"https://[\w.-]{4,80}/[^\s<>]{0,400}", pagina) or not re.fullmatch(r"[\w.:-]{1,80}", i):
        return None
    nome, dove, credito = lic or (f"Licenza {SERVIZI[fonte][0]}", {"pixabay": "https://pixabay.com/service/license-summary/", "pexels": "https://www.pexels.com/license/",
                                                                     "coverr": "https://coverr.co/license"}[fonte], fonte == "coverr")
    return {"fonte": fonte, "tipo": tipo, "id": i, "url": url, "larghezza": w, "altezza": h, "secondi": round(secondi, 2), "titolo": riga(titolo), "testo": riga(testo, 1500), "autore": riga(autore, 80),
            "pagina": pagina, "licenza": nome, "licenza_url": dove, "credito": credito, "voto": voto, "mini": mini if isinstance(mini, str) else None}


def _ogg(x):
    return x if isinstance(x, dict) else {}


def _voci(x):
    return [y for y in x if isinstance(y, dict)] if isinstance(x, list) else []


ATTESE, _piena = (3, 8, 15), []             # attese quando la ricerca di Wikimedia e' piena; _piena = per questo giro non ci si torna
COMMONS = {"action": "query", "format": "json", "formatversion": "2"}
INFO = {"prop": "videoinfo", "viprop": "url|size|mime|extmetadata|derivatives", "viextmetadatalanguage": "en", "viurlwidth": "1920"}      # vale anche per le foto


def _wiki(q, attese=()):
    """«Troppo occupato» arriva con HTTP 200."""
    for attesa in (*attese, None):
        d = _json("commons", "/w/api.php", COMMONS | q)
        if "error" not in d:
            return _ogg(d.get("query"))
        if attesa is None or "busy" not in str(_ogg(d["error"]).get("code")) and _ogg(d["error"]).get("code") not in ("maxlag", "ratelimited"):
            raise Guasto("rete", "Wikimedia e' occupata")
        time.sleep(attesa)


def _categorie(p):
    """Le categorie che si chiamano proprio come quello che si cerca («moka pot», «Coffee cups», «Videos of coffee»): le hanno riempite persone, sono piu'
    precise della ricerca e funzionano anche quando la ricerca e' piena."""
    chieste, r = parole(p), []
    base = p[:-1] if p.endswith("s") else p
    for inizio in (f"{base[:1].upper()}{base[1:]}", f"Videos of {base}"):
        for c in _voci(_wiki({"list": "allcategories", "acprefix": inizio, "aclimit": "30", "acprop": "size", "acmin": "3"}).get("allcategories")):
            nome = c.get("category")
            sue = [x for x in parole(nome) if x not in ("videos", "close", "ups")] if isinstance(nome, str) else []
            if sue and c.get("files") and all(_trovata(x, sue) for x in chieste) and all(_trovata(x, chieste) or _trovata(x[:-1], chieste) for x in sue) and nome not in r:
                r.append(nome)
    return r[:3]


def commons(p, lingua, chiavi_=None):
    r = []
    for nome in _categorie(p):
        q = {"generator": "categorymembers", "gcmtitle": f"Category:{nome}", "gcmtype": "file", "gcmlimit": "50", "gcmsort": "timestamp", "gcmdir": "desc"}      # le piu' nuove sono anche le piu' grandi
        r += _pagine(_wiki(q | INFO), nome)
    for tipo in ("video", "bitmap") if len([x for x in r if x]) < 6 and not _piena else ():
        try:
            r += _pagine(_wiki({"generator": "search", "gsrnamespace": "6", "gsrlimit": "40", "gsrsearch": f"{p} filetype:{tipo}"} | INFO, ATTESE))
        except Guasto:
            _piena.append(1)
            print("ATTENZIONE: la ricerca di Wikimedia Commons e' piena, uso solo le sue categorie", flush=True)
            break
    return r


def _pagine(d, nome=""):
    r = []
    for v in sorted(_voci(d.get("pages")), key=lambda v: v.get("index") if isinstance(v.get("index"), int) else 99):
        k = _ogg((_voci(v.get("videoinfo")) or [{}])[0])
        m = {a: _ogg(b).get("value") for a, b in _ogg(k.get("extmetadata")).items()}
        lic = sfondi.licenza(m.get("LicenseShortName"), m.get("LicenseUrl") or "")
        if not lic or isinstance(m.get("Restrictions"), str) and re.search("trademark|personality|insignia", m["Restrictions"]):
            continue
        if DUBBIE.search(str(m.get("Categories") or "")):    # licenza contestata o non ancora controllata
            continue
        if k.get("mime") in ("image/jpeg", "image/png", "image/webp"):
            tipo, x = "foto", (k.get("thumburl") or k.get("url"), k.get("thumbwidth") or k.get("width"), k.get("thumbheight") or k.get("height"))
        elif str(k.get("mime")).startswith(("video/", "application/ogg")):
            tipo, x = "clip", _misura([(y.get("src"), y.get("width"), y.get("height"), (y.get("bandwidth") or 0) / 8 * (k.get("duration") or 0)) for y in _voci(k.get("derivatives"))
                                       if str(y.get("type")).startswith(("video/webm", "video/mp4"))] + [(k.get("url"), k.get("width"), k.get("height"), k.get("size"))] * (k["mime"] in ("video/webm", "video/mp4")))
        else:
            continue
        if x:
            titolo = re.sub(r"^File:|\.\w{3,4}$", "", str(v.get("title") or ""))
            r.append(_candidata("commons", tipo, v.get("pageid"), *x, titolo, f"{nome} {m.get('ImageDescription') or ''} {str(m.get('Categories') or '').replace('|', ' ')}", m.get("Artist"),
                                f"https://commons.wikimedia.org/?curid={v.get('pageid')}", lic, k.get("duration") or 0, _voto(m), _mini(k.get("thumburl")) or (_ridotta(k.get("url"), k.get("width")) if tipo == "foto" else None)))
    return r


def _mini(u):
    """La stessa miniatura larga al massimo 500: una delle misure gia' pronte di Wikimedia. Il file intero no."""
    return re.sub(r"/(\d+)px-", lambda x: f"/{min(500, int(x[1]))}px-", u) if isinstance(u, str) and re.search(r"/\d{1,5}px-", u) else None


def _ridotta(u, largo):
    """La miniatura di una foto di Wikimedia dall'indirizzo del file intero. Fino a 1920 punti di larghezza Commons da' come miniatura il file stesso, senza misura nel nome:
    quelle foto risultavano «senza miniatura», e a volte erano proprio le migliori."""
    m = re.fullmatch(r"(https://upload\.wikimedia\.org/wikipedia/commons)/([0-9a-f]/[0-9a-f]{2})/([^/\s?]+\.(?:jpe?g|png))(?:\?\S*)?", u if isinstance(u, str) else "", re.I)
    if not m or type(largo) is not int:
        return None
    if largo <= 500:
        return u
    return f"{m[1]}/thumb/{m[2]}/{m[3]}/500px-{m[3] if len(unquote(m[3]).encode()) <= 160 else 'thumbnail' + m[3][m[3].rindex('.'):].lower()}"


DUBBIE = re.compile(r"disputed copyright|missing permission|permission pending|deletion request|possibly unfree|copyright violation|(?:license|human) review|unreviewed|without a (?:license|source)", re.I)


def _voto(m):
    """Quello che Commons sa della foto: giudicata bella dalle persone, o vecchia (scansioni sgranate, e diritti piu' incerti)."""
    anno = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", riga(m.get("DateTimeOriginal")))
    return 12 * bool(re.search("featured|quality|valued", str(m.get("Assessments") or ""))) - 30 * bool(anno and int(anno[1]) < 1990)


def _misura(voci):
    """Fra le misure di una clip: la piu' grande fino a 1080 che ci sta nel tetto. (url, larghezza, altezza)."""
    buone = [x for x in voci if isinstance(x[0], str) and all(type(y) is int for y in x[1:3]) and min(x[1:3]) >= 480 and (type(x[3]) not in (int, float) or x[3] < TETTO["clip"] * .9)]
    return min(buone, key=lambda x: (min(x[1:3]) > 1440, abs(min(x[1:3]) - 1080)))[:3] if buone else None


def openverse(p, lingua, chiavi_=None):
    d = _json("openverse", "/v1/images/", {"q": p, "license": "cc0,pdm,by", "source": "flickr,wikimedia", "page_size": "20"})
    r = []
    for v in _voci(d.get("results")):
        lic = sfondi.licenza({"cc0": "CC0", "pdm": "Public domain", "by": f"CC BY {v.get('license_version')}"}.get(v.get("license")), "")
        if lic and v.get("mature") is not True:
            m = re.fullmatch(r"(https://live\.staticflickr\.com/[\w/]+?)(?:_[bcz])?\.jpg", str(v.get("url")))      # le misure di Flickr con lo stesso codice
            r.append(_candidata("openverse", "foto", v.get("id"), v.get("url"), v.get("width"), v.get("height"), v.get("title"), " ".join(str(t.get("name")) for t in _voci(v.get("tags"))), v.get("creator"),
                                v.get("foreign_landing_url"), lic, mini=f"{m[1]}_z.jpg" if m else _ridotta(v.get("url"), v.get("width"))))
    return r


def pixabay(p, lingua, k):
    r, comuni = [], {"q": p[:100], "lang": lingua, "safesearch": "true", "per_page": "40"}
    for strada, q in (("/api/videos/", {}), ("/api/", {"image_type": "photo"})):
        for v in _voci(_json("pixabay", strada, comuni | q, segreto={"key": k[1]}, sigla=k[0]).get("hits")):
            if v.get("isAiGenerated") is True:
                continue
            if q:
                w, h = v.get("imageWidth"), v.get("imageHeight")
                if type(w) is int and type(h) is int and w > 0 and h > 0:
                    f = min(1, 1280 / max(w, h))         # l'API da' al massimo 1280
                    r.append(_candidata("pixabay", "foto", v.get("id"), v.get("largeImageURL"), w * f, h * f, v.get("tags"), "", v.get("user"), v.get("pageURL"), mini=v.get("webformatURL")))
            elif x := _misura([(y.get("url"), y.get("width"), y.get("height"), y.get("size")) for y in _ogg(v.get("videos")).values() if isinstance(y, dict)]):
                r.append(_candidata("pixabay", "clip", v.get("id"), *x, v.get("tags"), "", v.get("user"), v.get("pageURL"), secondi=v.get("duration"),
                                    mini=next((y["thumbnail"] for k_ in ("tiny", "small", "medium", "large") if (y := _ogg(_ogg(v.get("videos")).get(k_))).get("thumbnail")), None)))
    return r


PICCOLA = "?auto=compress&cs=tinysrgb&w=500"            # intera, non tagliata: se no il soggetto non e' piu' dov'e' nella foto vera


def pexels(p, lingua, k):
    r, comuni, t = [], {"query": p[:100], "locale": "it-IT" if lingua == "it" else "en-US", "per_page": "30"}, {"Authorization": k[1]}
    for v in _voci(_json("pexels", "/v1/videos/search", comuni, t, sigla=k[0]).get("videos")):
        if x := _misura([(y.get("link"), y.get("width"), y.get("height"), y.get("size")) for y in _voci(v.get("video_files")) if y.get("file_type") == "video/mp4"]):
            titolo = re.sub(r"[-/]|\d{4,}", " ", urlsplit(str(v.get("url"))).path.removeprefix("/video/"))       # le clip non hanno titolo: e' nell'indirizzo
            r.append(_candidata("pexels", "clip", v.get("id"), *x, titolo, "", _ogg(v.get("user")).get("name"), v.get("url"), secondi=v.get("duration"),
                                mini=isinstance(v.get("image"), str) and v["image"].split("?")[0] + PICCOLA or None))
    for v in _voci(_json("pexels", "/v1/search", comuni, t, sigla=k[0]).get("photos")):
        w, h, u = v.get("width"), v.get("height"), _ogg(v.get("src")).get("original")
        if type(w) is int and type(h) is int and w > 0 and h > 0 and isinstance(u, str):
            f = min(1, 2200 / max(w, h))
            r.append(_candidata("pexels", "foto", v.get("id"), f"{u.split('?')[0]}?auto=compress&cs=tinysrgb&{'w' if w > h else 'h'}=2200", w * f, h * f, v.get("alt"), "", v.get("photographer"), v.get("url"), mini=u.split("?")[0] + PICCOLA))
    return r


def coverr(p, lingua, k):
    r = []
    for v in _voci(_json("coverr", "/videos", {"query": p, "urls": "true", "page_size": "30", "filter": "-is_ai_generated:true"}, {"Authorization": f"Bearer {k[1]}"}, sigla=k[0]).get("hits")):
        u = _ogg(v.get("urls"))
        if v.get("is_premium") is not True and v.get("is_ai_generated") is not True and re.fullmatch(r"[\w-]{4,40}", str(v.get("id"))):
            r.append(_candidata("coverr", "clip", v.get("id"), u.get("mp4_download") or u.get("mp4"), v.get("max_width"), v.get("max_height"), v.get("title"),
                                f"{v.get('description') or ''} {' '.join(map(str, v.get('tags') or []))}", "", f"https://coverr.co/videos/{v.get('id')}", secondi=v.get("duration"),
                                mini=v.get("thumbnail") or v.get("poster")))
    return r


# ---- archivi pubblici senza chiave: solo in inglese, e solo cio' che e' di pubblico dominio o CC0 ----
ALTRUI = re.compile(r"\u00a9|copyright|courtesy|\b(?:ESA|ESO|JAXA|ISRO|CSA|Roscosmos|SpaceX|Getty|AFP|Reuters|Associated Press)\b", re.I)      # roba di altri dentro l'archivio della NASA
LOGHI = re.compile(r"logo|insignia|meatball|emblem|\bpatch\b|\bseal\b", re.I)      # il marchio NASA non e' di pubblico dominio
RIPRESE = re.compile(r"b[- _]?roll|time[- ]?lapse|footage", re.I)            # i video prodotti dalla NASA hanno logo e titoli: si prendono solo le riprese grezze


def _int(x):
    return x if type(x) is int and x > 0 else 0


def nasa(p, lingua, chiavi_=None):
    if lingua != "en":
        return []
    r, clip = [], 0
    voci = _voci(_ogg(_json("nasa", "/search", {"q": p[:100], "media_type": "image,video", "page_size": "20"}).get("collection")).get("items"))
    for v in voci:
        d, link = _ogg((_voci(v.get("data")) or [{}])[0]), _voci(v.get("links"))
        testi = " ".join(str(d.get(k) or "") for k in ("title", "description", "secondary_creator", "photographer", "nasa_id"))
        nid = d.get("nasa_id")
        if not isinstance(nid, str) or ALTRUI.search(testi) or LOGHI.search(f"{d.get('title')} {d.get('keywords')}"):
            continue
        i = nid if re.fullmatch(r"[\w.:-]{1,80}", nid) else hashlib.sha1(nid.encode()).hexdigest()[:16]
        pagina, titolo = f"https://images.nasa.gov/details/{quote(nid, safe='')}", d.get("title")
        testo = " ".join(map(str, d.get("keywords"))) if isinstance(d.get("keywords"), list) else ""
        autore, lic = "NASA", ("Pubblico dominio", "", False)
        figure = [x for x in link if x.get("render") == "image" and isinstance(x.get("href"), str) and x["href"].startswith("https://") and _int(x.get("width")) and _int(x.get("height"))]
        mini = next((x["href"] for suffisso in ("~small.", "~thumb.", "~medium.") for x in figure if suffisso in x["href"]), None)
        if d.get("media_type") == "image":
            buone = [x for x in figure if x["href"].lower().endswith((".jpg", ".jpeg", ".png")) and (_int(x.get("size")) or 0) < TETTO["foto"] * .8 and max(x["width"], x["height"]) <= 4096]
            if buone:
                x = min(buone, key=lambda x: (max(x["width"], x["height"]) < 1600, abs(max(x["width"], x["height"]) - 2000)))
                r.append(_candidata("nasa", "foto", i, x["href"], x["width"], x["height"], titolo, testo, autore, pagina, lic, mini=mini))
        elif d.get("media_type") == "video" and clip < 3 and RIPRESE.search(f"{d.get('title')} {nid} {testo}"):
            clip += 1
            try:
                base = f"/video/{quote(nid, safe='')}"
                file = _json("nasa_file", f"{base}/collection.json", {}, forma=list)
                m = _json("nasa_file", f"{base}/metadata.json", {})
            except Guasto as g:
                if g.tipo == "limite":
                    raise
                continue
            u = next((x for x in file if isinstance(x, str) and x.endswith("~medium.mp4")), None)      # visto dal vivo il 01/01/2027: 1280 x 720
            w, h = _int(m.get("QuickTime:ImageWidth")), _int(m.get("QuickTime:ImageHeight"))
            t = re.fullmatch(r"(\d+):(\d\d):(\d\d)|([\d.]{1,8}) s", str(m.get("QuickTime:Duration")))
            if u and w and h and t:
                sec = int(t[1]) * 3600 + int(t[2]) * 60 + int(t[3]) if t[1] else float(t[4])
                k = min(1, 1280 / max(w, h))
                r.append(_candidata("nasa", "clip", i, re.sub(r"^http://", "https://", u), w * k, h * k, titolo, testo, autore, pagina, lic, sec, mini=mini))
    return r


def met(p, lingua, chiavi_=None):
    if lingua != "en":
        return []
    r = []
    ids = _json("met", "/public/collection/v1.1/search", {"q": p[:100], "hasImages": "true", "limit": "12"}).get("objectIDs")
    for i in [x for x in ids if type(x) is int][:8] if isinstance(ids, list) else []:
        if len(r) >= 5:
            break
        try:
            v = _json("met", f"/public/collection/v1/objects/{i}", {})
            u, piccolo = v.get("primaryImage"), v.get("primaryImageSmall")
            if v.get("isPublicDomain") is not True or not isinstance(u, str) or not isinstance(piccolo, str) or not u or not piccolo:
                continue
            vista = piccola(_scarica(piccolo, HOST["met"][1], TETTO["mini"], SECONDI["mini"], None, None, 3))
        except Guasto as g:
            if g.tipo == "limite":
                raise
            continue
        if not vista:
            continue
        w, h = guarda(vista[0])[2:]
        k = 2000 / max(w, h)                             # il Met non dice le misure del file grande: si stimano dalle proporzioni della miniatura; quelle vere si leggono dopo lo scarico
        c = _candidata("met", "foto", i, u, w * k, h * k, v.get("title"), f"{v.get('objectName') or ''} {' '.join(str(x.get('term')) for x in _voci(v.get('tags')))}", v.get("artistDisplayName"),
                       v.get("objectURL"), sfondi.licenza("cc0"), mini=piccolo)
        if c:
            r.append(c | {"vista": vista})
    return r


def cleveland(p, lingua, chiavi_=None):
    if lingua != "en":
        return []
    r = []
    for v in _voci(_json("cleveland", "/api/artworks/", {"q": p[:100], "cc0": "1", "has_image": "1", "limit": "20"}).get("data")):
        if v.get("share_license_status") != "CC0":
            continue
        foto = _ogg(v.get("images"))
        grande, web = _ogg(foto.get("print")), _ogg(foto.get("web"))
        x = grande if grande.get("url") else web
        r.append(_candidata("cleveland", "foto", v.get("id"), x.get("url"), x.get("width"), x.get("height"), v.get("title"), f"{v.get('type') or ''}", (_voci(v.get("creators")) or [{}])[0].get("description"),
                            v.get("url"), sfondi.licenza("cc0"), mini=web.get("url")))
    return r


def aic(p, lingua, chiavi_=None):
    if lingua != "en":
        return []
    r = []
    d = _json("aic", "/api/v1/artworks/search", {"q": p[:100], "query[term][is_public_domain]": "true", "fields": "id,title,image_id,is_public_domain,artist_title,thumbnail,subject_titles", "limit": "20"},
              {"AIC-User-Agent": PROGRAMMA})
    for v in _voci(d.get("data")):
        img, t = v.get("image_id"), _ogg(v.get("thumbnail"))
        w, h = _int(t.get("width")), _int(t.get("height"))
        if v.get("is_public_domain") is True and isinstance(img, str) and re.fullmatch(r"[0-9a-f-]{36}", img) and w >= 843 and h:      # 843 e' la misura che chiedono loro
            base = f"https://www.artic.edu/iiif/2/{img}/full"
            r.append(_candidata("aic", "foto", v.get("id"), f"{base}/843,/0/default.jpg", 843, 843 * h / w, v.get("title"), " ".join(map(str, v.get("subject_titles") or [])), v.get("artist_title"),
                                f"https://www.artic.edu/artworks/{v.get('id')}", sfondi.licenza("cc0"), mini=f"{base}/400,/0/default.jpg"))
    return r


CERCA = {"pixabay": pixabay, "pexels": pexels, "coverr": coverr, "commons": commons, "openverse": openverse, "met": met, "cleveland": cleveland, "aic": aic, "nasa": nasa}


# ---- immagini generate: solo quando di vere non ce n'e' ----
def genera(k, testo):
    """Un'immagine da Cloudflare Workers AI (FLUX schnell): i byte, controllati come tutti. `k` = (sigla, «account:token»). Nessun rimando: il token va solo li'."""
    sigla_, chiave = k
    conto, _, gettone = chiave.partition(":")
    if not re.fullmatch(r"[0-9a-f]{32}", conto) or not gettone:
        raise Guasto("chiave", "Account ID o token non validi")
    if not prenota("cloudflare", sigla_):
        raise Guasto("limite", "limite di immagini generate di oggi raggiunto")
    try:
        b = _scarica(f"https://api.cloudflare.com/client/v4/accounts/{conto}/ai/run/{AI_MODELLO}", {"api.cloudflare.com"}, 8 * MB, 90,
                     {"Authorization": f"Bearer {gettone}", "Content-Type": "application/json"}, None, 0, json.dumps({"prompt": testo[:600], "steps": 4, "seed": secrets.randbelow(2**31)}).encode())
        d = json.loads(b)
        if d.get("success") is not True:
            raise ValueError
        foto = base64.b64decode(d["result"]["image"], validate=True)
    except Guasto as g:
        if g.tipo == "limite":
            finita("cloudflare", sigla_)
        raise
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise Guasto("risposta", "risposta incomprensibile") from None
    g = guarda(foto)
    if not g or g[1] != "foto" or min(g[2:]) < 480 or len(foto) > TETTO["foto"]:
        raise Guasto("risposta", "l'immagine arrivata non va")
    return foto


# ---- quale ----
NO = set("""logo logos brand marchio trademark coat arms map mappa diagram diagramma chart grafico stamp poster locandina cover copertina screenshot book libro newspaper giornale magazine sheet portrait ritratto selfie politician politico
president presidente minister ministro actor attore singer cantante nude naked nudo nuda nudes erotic erotico sex sexy sesso bikini lingerie topless porn corpse cadavere blood sangue gun pistola nazi swastika advertisement advertising pubblicita
painting dipinto engraving incisione drawing disegno illustration illustrazione clipart icon icona flag bandiera banner infographic qr barcode manuscript patent
war guerra protest protests protesta manifestazione election elections elezioni military militare army esercito soldier soldiers soldato soldati weapon weapons flotilla gaza refugee refugees profughi terrorist riot""".split())
GENTE = set("""man woman men women people person girl boy face faces crowd child children kid kids baby lady guy uomo donna uomini donne persone persona ragazza ragazzo volto viso faccia bambino bambina bambini folla family famiglia couple coppia model
interview intervista lecture conference conferenza talk speech discorso wikimania presenter podcast vlog news trailer film movie cartoon animation animazione episode gameplay tutorial documentary signage sign insegna""".split())
MERCE = set("""package packages packaging pack packs packet box boxes shop shops store stores supermarket shelf shelves product products sale market vending confezione confezioni scatola scaffale scaffali negozio supermercato prodotti
museum museo postcard cartolina historical vintage antique archive archives visualization visualisation twitter exhibit exhibition monochrome""".split())      # quasi sempre etichette in vista, o roba da archivio
MARCHE = set("bialetti nestle nespresso lavazza illy starbucks coca pepsi apple iphone samsung google microsoft sony nike adidas ikea ferrari disney lego mcdonald amazon facebook instagram youtube tiktok nintendo playstation xbox tesla bmw audi mercedes".split())


def _trovata(p, dentro):
    """La parola c'e', anche al plurale: «caffettiera» e «caffettiere», «cup» e «cups». Non basta che comincino uguali: «mente» non e' «Mentewab»."""
    return any(_uguali(p, x) for x in dentro)


def _uguali(a, b):
    if len(a) > len(b):
        a, b = b, a
    if a == b or b in (a + "s", a + "es") or a[-1:] == "y" and b == a[:-1] + "ies":
        return True
    if min(len(a), len(b)) < 4:
        return False
    fine = [re.sub(r"(ch|gh|[cg]i|i)?[aeio]$", lambda m: (m[1] or "").strip("hi"), x) for x in (a, b)]      # fuoco e fuochi, spiaggia e spiagge
    return fine[0] == fine[1] and len(fine[0]) > 2 and a[-1] in "aeio" and b[-1] in "aeio"


def punti(c, p, contesto, posto, k, sec):
    """Quanto e' adatta: prima di tutto se c'entra (0-100), poi forma, misura, gente e marchi. None = da scartare."""
    titolo, tutto = parole(c["titolo"]), parole(f"{c['titolo']} {c['testo']}")
    chieste = parole(p) or [nudo(p)]
    visti = {x for x in re.findall(r"[^\W_]+", nudo(f"{c['titolo']} {c['testo']}"))}
    if (visti & NO) - set(chieste):
        return None
    centra = sum(1 if _trovata(x, titolo) else .8 if _trovata(x, tutto) else 0 for x in chieste) / len(chieste)
    if centra < .6:
        return None
    if len(chieste) == 1 and not any(_trovata(x, tutto) for x in contesto - set(chieste)):
        centra *= .5                                     # «moka» da sola e' anche un cognome, un gatto, una citta'
    w, h = c["larghezza"], c["altezza"]
    if min(w, h) < (480 if c["tipo"] == "clip" else 500) or max(w, h) < 800 or not .3 < w / h < 2.6:
        return None
    clip, alta = c["tipo"] == "clip", h > w
    if clip and not max(4, sec * .75) <= c["secondi"] <= 900:
        return None
    x = 100 * centra + ((25 if alta else 14) if clip else (10 if alta else 5)) - 4 * k - .25 * posto + (3 if min(w, h) >= 1000 else 0)
    x -= 35 * bool(visti & GENTE - set(chieste)) + 25 * bool(visti & MARCHE) + 10 * (clip and c["secondi"] > 120)
    x -= 20 * bool(visti & MERCE - set(chieste)) + 5 * min(5, sum(y.isalpha() and not _trovata(y, set(chieste) | contesto) for y in titolo)) - c.get("voto", 0)      # titolo che parla d'altro
    return x if x >= 45 else None


def prendi(c, casa, i):
    """Scarica la candidata e torna la voce per fonti.json. Il nome del file lo facciamo noi."""
    t = casa / f".{os.getpid()}.part"
    try:
        with open(t, "wb") as f:
            n = scarica(c["url"], HOST[c["fonte"]][1], TETTO[c["tipo"]], SECONDI[c["tipo"]], dove=f)
        with open(t, "rb") as f:
            vero = guarda(f.read(256 << 10), lambda da, n: (f.seek(da), f.read(n))[1])
            f.seek(0)
            impronta = hashlib.file_digest(f, "sha256").hexdigest()
        if not vero or vero[1] != c["tipo"]:
            raise Guasto("rifiutato", "il file non e' quello che dice di essere")
        w, h = vero[2:] if vero[2] else (c["larghezza"], c["altezza"])
        if min(w, h) < 480:
            raise Guasto("rifiutato", "troppo piccola")
        nome = f"s{i}_{c['fonte']}_{impronta[:8]}.{vero[0]}"
        t.replace(casa / nome)
        return {k: c[k] for k in ("tipo", "fonte", "id", "titolo", "autore", "pagina", "licenza", "licenza_url", "credito", "secondi")} | {
            "file": nome, "larghezza": w, "altezza": h, "byte": n, "sha256": impronta, "data": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    finally:
        t.unlink(missing_ok=True)


def miniatura(c):
    """(byte, estensione) della miniatura che da' la fonte, o None. Stessi controlli dei file: host in elenco, peso, tipo vero, misure."""
    if "vista" not in c:
        c["vista"] = None
        for volta in (1, 2) if c["mini"] else ():        # una rete che singhiozza non deve costare l'immagine
            try:
                c["vista"] = piccola(_scarica(c["mini"], HOST[c["fonte"]][1], TETTO["mini"], SECONDI["mini"], None, None, 3))
                break
            except Guasto as g:
                if volta == 2 or g.tipo not in ("rete", "limite"):
                    break
                time.sleep(min(g.attesa or 2, 10) if g.tipo == "limite" else SUBITO)
    return c["vista"]


def piccola(b):
    """(byte, estensione) se sono una foto che si puo' mandare cosi' com'e' a chi guarda."""
    return (b, g[0]) if len(b) <= TETTO["mini"] and (g := guarda(b)) and g[1] == "foto" and max(g[2:]) <= 2000 else None


# ---- quello che apre solo il montatore ----
def montatore(d, tempo):
    """Chiede a pannello/fotografo.py di aprire un file: (esito, prendi(nome del pezzo, tetto)). None se non c'e' o non risponde. Quello che torna viene da chi apre file di chiunque:
    forma chiusa, file normali, tetto, e i byte si riguardano."""
    casa = Path(os.environ.get("CODA", "/coda")) / "montaggio"

    def leggi(p, tetto):
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(fd).st_mode) or os.fstat(fd).st_size > tetto:
                raise OSError("file strano")
            return f.read(tetto + 1)

    def vivo():
        for k in range(3):                               # sui dischi di Windows un file appena sostituito per un attimo manca
            with contextlib.suppress(OSError, ValueError, TypeError, KeyError, RecursionError):
                return -60 < time.time() - json.loads(leggi(casa / "battito.json", 200))["ora"] < 40
            time.sleep(.1)
        return False
    qui, i, fine = casa / "foto", f"{time.time_ns():019d}-{secrets.token_hex(8)}", time.monotonic() + tempo
    if qui.is_symlink() or not qui.is_dir() or not vivo():
        return None
    scrivi(qui / f"{i}.json", d)
    while time.monotonic() < fine:
        with contextlib.suppress(OSError, ValueError, RecursionError):
            e = json.loads(leggi(qui / f"{i}.esito", 4096))
            if isinstance(e, dict):
                (qui / f"{i}.esito").unlink(missing_ok=True)

                def prendi_pezzo(nome, tetto):
                    f = qui / f"{i}.{nome}"
                    try:
                        return leggi(f, tetto)
                    except OSError:
                        return b""
                    finally:
                        f.unlink(missing_ok=True)
                return e, prendi_pezzo
        time.sleep(.3)
        if not vivo():
            break
    (qui / f"{i}.json").unlink(missing_ok=True)
    return None


# ---- fonti accese ----
def accese():
    """[(fonte, chiavi o None)]: prima quelle con chiave, poi le libere non spente. Un archivio che non si legge = solo le libere."""
    mie, r = {}, []
    try:
        for v in chiavi.elenco():
            if v["servizio"] in SERVIZI:
                mie.setdefault(v["servizio"], []).append((v["id"], chiavi.valore(v["id"])))
        spente = chiavi.spente()
    except (chiavi.Errore, OSError) as e:
        print(f"ATTENZIONE: collegamenti non letti, uso solo le fonti senza chiave ({e if isinstance(e, chiavi.Errore) else type(e).__name__})")
        mie, spente = {}, set()
    return [(f, k) for f, k in mie.items() if f in CERCA] + [(f, None) for f in LIBERE if f not in spente]      # chi genera non si interroga: Passo.genera


def chiavi_ai():
    """Le chiavi di chi genera immagini. Nessuna collegata, o archivio che non si legge: niente immagini generate."""
    try:
        return [(v["id"], chiavi.valore(v["id"])) for v in chiavi.elenco() if v["servizio"] == "cloudflare"]
    except (chiavi.Errore, OSError):
        return []


def cerca(fonte, chiavi_, p, lingua):
    """Le candidate di una fonte. Con piu' chiavi passa alla seconda se la prima e' finita o rifiutata."""
    ultimo = None
    for k in chiavi_ or [None]:
        try:
            return [c for c in CERCA[fonte](p, lingua, k) if c]
        except Guasto as g:
            ultimo = g
            if g.tipo not in ("limite", "chiave"):
                break
    raise ultimo


def chi_scrive():
    """La chiave che ricava le parole: quella scelta per i testi se non costa, se no una Gemini gratuita. None nel dubbio: da qui non si spende mai."""
    try:
        try:
            v = chiavi.voce()
        except chiavi.Errore:
            v = None
        if v and v["servizio"] not in chiavi.MUTI and v["tipo"] != "pagamento" and not conti_ai.paga(v, conti_ai._righe()):
            if v["tipo"] == "abbonamento":               # coi crediti extra accesi, oltre il limite del piano si paga
                s = piano.stato(v["id"]) or {}
                if s.get("accesso") == "collegato" and not s.get("extra"):
                    return v
            elif not any(c["esaurita"] or c["guasta"] for c in conti_ai.riepilogo([v])["chiavi"]):
                return v
        return next(iter(occhio.gratuite()[0]), None)
    except (chiavi.Errore, conti_ai.Fuori, OSError):
        return None


class Passo:
    def __init__(self, nome):
        self.casa = progetto.cartella(nome)
        try:
            f = self.casa / "video.json"
            if self.casa.is_symlink() or f.stat().st_size > 2 * MB:
                raise ValueError
            self.d = json.loads(f.read_text("utf-8"))
            if not isinstance(self.d["scene"], list) or not self.d["scene"] or not all(isinstance(s, dict) and isinstance(s.get("tipo"), str) for s in self.d["scene"]):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            raise progetto.Errore(f"progetti/{nome}/video.json manca o non si legge") from None
        self.dove = self.casa / sfondi.CARTELLA
        if self.dove.is_symlink():
            raise progetto.Errore("la cartella immagini di questo progetto e' un collegamento")
        self.fonti, self.zitte, self.ferme, self.occhio, self.bocciate, self.fatte, self.tutte, self.via = [], {}, set(), occhio.Occhio(), 0, 0, 1, set()
        self.nome, self.tema, self.passa, self.cieche, self.visto = nome, "", {}, "", 0
        self.dette, self.mute, self.sospese = {}, {}, {}      # mute: miniature mancate di fila, per fonte. sospese: {scena: perche'} con una ripetuta provvisoria, che si tiene solo se non c'e' di meglio
        self.muto, self.rotti = False, set()             # muto: il montatore non risponde. rotti: file che non si aprono
        self.generate, self.ai_ferma = 0, ""             # immagini chieste all'AI in questo giro; perche' non se ne chiedono piu'
        self.giro = 1                                    # tema: come l'AI chiama l'oggetto del video. passa: scene rimaste senza per un guasto che puo' passare
        try:
            v = json.loads((self.dove / sfondi.ARCHIVIO).read_text("utf-8"))
            no = v.get("scartate")
        except (OSError, ValueError, AttributeError, RecursionError):
            no = None
        self.scartate = [x for x in no if isinstance(x, str)][-500:] if isinstance(no, list) else []
        self.scelte = sfondi.leggi(self.casa)
        self.scritto = json.dumps({"scene": {str(i): self.scelte[i] for i in sorted(self.scelte)}, "scartate": self.scartate}) if self.scelte else None
        self.visibile = self.si_vede()

    def si_vede(self):
        """Quello che cambia nel video: il resto (chi le ha guardate, perche') si puo' riscrivere senza doverlo rimontare."""
        return {i: [v.get(k) for k in ("tipo", "file", "variante", "soggetto")] for i, v in self.scelte.items()}

    def butta(self, nome):
        """Via un file scaricato e non scelto, se non e' lo stesso che usa gia' una scena: stessi byte, stesso nome."""
        if not any(nome in (v.get("file"), v.get("mini")) for v in self.scelte.values()):
            (self.dove / nome).unlink(missing_ok=True)

    def apre(self, v):
        """Il file si apre davvero? Lo prova il montatore, una volta sola a file. False = rovinato, None = adesso non si sa."""
        if v["file"] in self.rotti:
            return False
        if v.get("aperta") is True:
            return True
        x = None if self.muto else montatore({"cosa": "prova", "progetto": self.nome, "file": v["file"]}, 90)
        self.muto = not x
        if not x or x[0].get("ok") is not True:
            return None
        if x[0].get("apre") is False:
            self.guasto(v)
            return False
        for y in (v, *(y for y in self.scelte.values() if y.get("file") == v["file"])):
            y["aperta"] = True
        return True

    def guasto(self, v):
        self.rotti.add(v["file"])
        if v["fonte"] != MIO:
            self.scartate.append(f"{v['fonte']}:{v.get('id')}")

    def dal_montaggio(self):
        """Le scene che nell'ultimo video sono uscite con la sola grafica (scheda.json): quello che qui risultava scelto non si e' aperto, o non era per loro. Tornano vuote, tutte insieme: da adesso lo dice fonti.json."""
        f = progetto.USCITE / self.nome / "scheda.json"
        try:
            if f.is_symlink() or f.stat().st_size > MB or f.stat().st_mtime_ns < (self.dove / sfondi.ARCHIVIO).stat().st_mtime_ns:
                return
            vuote = json.loads(f.read_text("utf-8")).get("vuote")
        except (OSError, ValueError, AttributeError, RecursionError):
            return
        for i in vuote if isinstance(vuote, list) else []:
            v = self.scelte.get(i) if type(i) is int else None
            if v and v["tipo"] != "grafica" and i in self.scene:
                if sfondi.file_di(self.casa, v) and sfondi.vale(self.d, self.scene[i], v):
                    self.guasto(v)
                print(f"scena {i}: l'immagine scelta non si apriva al montaggio, la cambio", flush=True)
                self.scelte[i] = {"tipo": "grafica", "chiave": v["chiave"], "perche": "l'immagine scelta non si apriva"}

    def salva(self, stessa_ora=False):
        """Solo se e' cambiato qualcosa: dall'ora di questo file la pagina capisce che il video va rimontato. stessa_ora: le immagini sono le stesse, non va rimontato; se si vede da solo non serve dirlo."""
        f = self.dove / sfondi.ARCHIVIO
        ora = f.stat().st_mtime_ns if (stessa_ora or self.si_vede() == self.visibile) and f.is_file() else None
        d = {"scene": {str(i): self.scelte[i] for i in sorted(self.scelte)}, "scartate": self.scartate}
        if (x := json.dumps(d)) != self.scritto or not (self.dove / sfondi.ARCHIVIO).is_file():
            scrivi(self.dove / sfondi.ARCHIVIO, {"versione": 1, "scritto": datetime.now(timezone.utc).isoformat(timespec="seconds")} | d)
            if ora:
                os.utime(f, ns=(ora, ora))
        self.scritto, self.visibile = x, self.si_vede()

    def parole_mancanti(self, scene):
        """«cerca» e «cerca_it» per le scene che non li hanno, scritti nel copione: una richiesta sola, comunque vada. Se non riesce si cerca dal testo, come prima."""
        senza = [(i, s) for i, s in scene[:SCENE] if not sfondi.elenco(s.get("cerca")) and not sfondi.elenco(s.get("cerca_it"))]
        if not senza:
            return
        v, r, f = chi_scrive(), None, self.casa / "video.json"
        if not v:
            return print("parole da cercare: nessuna chiave gratuita adesso, le ricavo dal testo", flush=True)
        prima = ai.ATTESA, ai.ATTESA_LOCALE
        ai.ATTESA_LOCALE = 240     # e' un di piu': non deve tenere fermo il video
        try:
            testo = lambda x, n: x[:n] if isinstance(x, str) else ""
            r = ai.scrivi(v["id"], None, "cerca", {"titolo": testo(self.d.get("titolo"), 300), "scene": [
                {"n": i, "titolo": testo(s.get("titolo"), 300), "detto": testo(s.get("voce"), 700)} for i, s in senza]}, 1)["risultato"]
        except (ai.Guasto, chiavi.Errore, conti_ai.Fuori, OSError) as e:
            return print(f"parole da cercare: {v['nome']} non le ha date ({getattr(e, 'tipo', type(e).__name__)}), le ricavo dal testo", flush=True)
        finally:
            ai.ATTESA, ai.ATTESA_LOCALE = prima
        era = f.read_bytes()
        try:
            ora = json.loads(era)
        except (ValueError, RecursionError):
            ora = None
        if ora != self.d or f.is_symlink():
            raise progetto.Errore("il copione e' cambiato mentre cercavo le immagini")
        for i, s in senza:
            s.update(r.get(i, {}))
        t = f.with_name(f"video.json.{os.getpid()}.part")
        try:
            t.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), "utf-8", newline="\n")
            f.with_name(f"video.json.prima_{datetime.now(ZoneInfo(os.environ.get('FUSO') or 'Europe/Rome')):%Y%m%d_%H%M%S}").write_bytes(era)      # come bozza.py
            t.replace(f)
        finally:
            t.unlink(missing_ok=True)
        print(f"parole da cercare: date da {v['nome']} per {len(r)} scene su {len(senza)}", flush=True)

    def avanza(self, parte=0.0):
        """La barra non torna indietro e non dice «finito» finche' c'e' ancora da riprovare."""
        self.visto = max(self.visto, min(97, int(100 * (self.fatte + parte) / self.tutte)))
        print(f"{self.visto}%", flush=True)

    def pronta(self, i, s):
        v = self.scelte.get(i)
        f = sfondi.file_di(self.casa, v)
        if not f or v.get("riprova") or not sfondi.vale(self.d, s, v) or f.stat().st_size != v.get("byte"):
            return False
        if self.apre(v) is False:
            print(f"scena {i}: il file dell'immagine è rovinato, ne cerco un'altra", flush=True)
            return False
        return True

    def peso(self, altre):
        """I byte gia' scaricati per questo video. Quelli caricati a mano non contano: hanno il loro tetto, e non devono togliere la ricerca alle altre scene."""
        return sum({v["file"]: v.get("byte") or 0 for v in altre if v.get("fonte") != MIO}.values())

    def altre_parole(self, i, s, provate):
        """La seconda ricerca di una scena: parole nuove da una chiave che non costa, se no l'argomento del video. Non si scrivono nel copione."""
        r, v, testo = self.dette.get(i, {}), None if i in self.dette else chi_scrive(), lambda x, n: x[:n] if isinstance(x, str) else ""
        prima = ai.ATTESA, ai.ATTESA_LOCALE
        ai.ATTESA_LOCALE = 240
        try:
            if v:
                r = ai.scrivi(v["id"], None, "cerca", {"titolo": testo(self.d.get("titolo"), 300), "scene": [
                    {"n": i, "titolo": testo(s.get("titolo"), 300), "detto": testo(s.get("voce"), 700), "provate": ", ".join(provate)[:400]}]}, 1)["risultato"].get(i, {})
        except (ai.Guasto, chiavi.Errore, conti_ai.Fuori, OSError):
            r = {}
        finally:
            ai.ATTESA, ai.ATTESA_LOCALE = prima
        self.dette[i] = r                                # una domanda sola a scena: nei giri con calma non si rifa'
        nudi = {k: x for k, x in s.items() if k not in ("cerca", "cerca_it")}
        a, b = sfondi.termini(self.d, nudi | r) if r else [], sfondi.termini(self.d, nudi)
        o = [(x, "en") for x in sfondi.elenco(ai._via(self.occhio.oggetto or self.tema), 1)]      # come l'AI chiama la cosa di cui parla il video: la ricerca piu' sicura
        tt = o + a[:2] + b[:2] + a[2:] + b[2:]
        return [x for x in dict.fromkeys(tt) if x[0].lower() not in {p.lower() for p in provate}][:4]

    def ricontrolla(self, i, s):
        """Una scelta fatta con il metro di prima, o mai guardata: si riguarda la miniatura salvata. False = non c'entra, se ne cerca un'altra."""
        v = self.scelte[i]
        if v["tipo"] == "grafica" or v["fonte"] == MIO or v.get("metro") == occhio.METRO or self.occhio.chi()[1]:
            return True
        m = v.get("mini")
        f = self.dove / m if isinstance(m, str) and sfondi.FILE.fullmatch(m) else None
        if not f or f.is_symlink() or not f.is_file() or f.stat().st_size > TETTO["mini"]:
            return True                                  # niente da far guardare: resta com'era, e la pagina dice che non e' controllata
        b = f.read_bytes()
        g = guarda(b)
        esito, _ = self.occhio.guarda(self.scheda(s), [(b, g[0])]) if g and g[1] == "foto" else (None, "")
        if not esito:                                    # non si e' potuta guardare
            return True
        x = esito[0]
        if x["voto"] >= occhio.BUONO and "si" not in (x["marchi"], x["volti"]):
            v.update(controllata=True, metro=occhio.METRO, vede=riga(x["vede"], 80), voto=x["voto"])
            v.pop("perche_no", None)
            self.salva(stessa_ora=True)
            return True
        print(f"scena {i}: quella di prima non va ({riga(x['vede'], 80)}), ne cerco un'altra", flush=True)
        self.via |= {f"{v['fonte']}:{v.get('id')}", v["pagina"]}
        return False

    def scheda(self, s):
        """Quello che l'AI sa della scena mentre guarda le miniature. Le parole cercate no: se sono sbagliate loro, darebbe ragione a loro."""
        return {k: riga(v, 700) for k, v in {"video": self.d.get("titolo"), "titolo": s.get("titolo"), "detto": s.get("voce")}.items()}

    def candidate(self, s, tt=None):
        """[(punti, candidata, parole)] da tutte le fonti accese, la migliore per prima. Una che non risponde si salta."""
        testo = s.get("voce") if isinstance(s.get("voce"), str) else ""
        sec = max(len(testo) / 14 + .5, float(s["secondi"]) if type(s.get("secondi")) in (int, float) else 0)
        tt = tt or sfondi.termini(self.d, s)
        contesto = {x for t, _ in tt for x in parole(t)} | {x for t in [self.d.get("titolo"), *(self.d.get("tag") or [])] if isinstance(t, str) for x in parole(t)}
        r = {}
        for k, (p, lingua) in enumerate(tt[:4]):
            for fonte, chiavi_ in self.fonti:
                if fonte in self.zitte or fonte in SOBRIE and (k or self.giro == 2):
                    continue
                try:
                    trovate = cerca(fonte, chiavi_, p, lingua)
                except Guasto as g:
                    self.zitte[fonte] = str(g)
                    print(f"ATTENZIONE: {FONTI[fonte]} saltata: {g}", flush=True)
                    continue
                for posto, c in enumerate(trovate):
                    x = punti(c, p, contesto, posto, k, sec)
                    if x is not None and x > r.get(c["fonte"] + c["id"], (0,))[0]:
                        r[c["fonte"] + c["id"]] = (x, c, p)
            if sum(x[0] >= 95 for x in r.values()) >= 3:  # abbastanza da scegliere: niente richieste in piu'
                break
        return sorted(r.values(), key=lambda x: -x[0])

    def tema_del_video(self, provate):
        """L'ultima ricerca: la cosa di cui parla tutto il video. Se ne trova una che la mostra, va bene per qualunque sua scena."""
        d = self.d
        tag = [t for t in d.get("tag") or [] if isinstance(t, str)]
        lingua = "en" if str(d.get("lingua") or "it").startswith("en") else "it"
        tt = [(x, "en") for x in sfondi.elenco(ai._via(self.occhio.oggetto or self.tema), 1)] + [(x, lingua) for t in tag[:2] for x in sfondi.elenco(t, 1)] + [
            (x, lingua) for x in sfondi.elenco(" ".join(parole(d.get("titolo") if isinstance(d.get("titolo"), str) else "")[:2]), 1)]
        return [x for x in dict.fromkeys(tt) if x[0].lower() not in {p.lower() for p in provate}][:3]

    def dal_file(self, c, i, altre, limite):
        """La fonte non da' una miniatura che si legga: si scarica il file, coi controlli di sempre, e la si fa da li'. Una foto gia' piccola va bene com'e'; il resto lo apre il montatore."""
        if time.monotonic() > limite or (c["fonte"], c["tipo"]) in self.ferme or self.peso(altre) + TETTO[c["tipo"]] > TETTO["tutto"]:
            return
        try:
            v = prendi(c, self.dove, i)
        except Guasto as g:
            if g.tipo == "limite" and c["tipo"] == "clip":
                self.ferme.add((c["fonte"], "clip"))
            return
        f = self.dove / v["file"]
        c["vista"] = piccola(f.read_bytes()) if c["tipo"] == "foto" and v["byte"] <= TETTO["mini"] else None
        if not c["vista"] and (x := montatore({"cosa": "mini", "progetto": self.nome, "file": v["file"]}, 60)):
            c["vista"] = piccola(x[1]("mini.jpg", TETTO["mini"])) if x[0].get("ok") is True else None
        if c["vista"]:
            c["presa"] = v
        else:
            self.butta(v["file"])

    def mini(self, c):
        """miniatura(), ma una fonte che non ne da' piu' nemmeno una non si continua a chiamare: a due secondi l'una finiva il tempo di tutte le scene."""
        if "vista" not in c and self.mute.get(c["fonte"], 0) >= MUTE:
            return None
        nuova = "vista" not in c
        m = miniatura(c)
        if nuova and c["mini"]:
            self.mute[c["fonte"]] = 0 if m else self.mute.get(c["fonte"], 0) + 1
        return m

    def guardate(self, i, s, buone, limite, altre=(), massimo=2):
        """(punti, candidata, parole, cosa ne ha detto l'AI), la migliore per prima. A gruppi: prima chi mostra proprio la cosa di cui parla la scena, poi l'oggetto principale del video; senza marchi ne' volti.
        Chi non si riesce a far guardare non passa. Senza chiave, o a controllo spento, bastano i filtri sulle parole, e si dice."""
        resto, giri, tema, orbe = buone, 0, [], []
        while resto := [x for x in resto if (x[1]["fonte"], x[1]["tipo"]) not in self.ferme]:      # clip negate poco fa: si passa alle foto, senza consumare le prove
            if giri >= massimo and orbe is not None:
                break
            if orbe is None:                             # le migliori rimaste senza miniatura, adesso con la loro
                gruppo, resto = resto, []
            else:
                gruppo, resto = resto[:QUANTE], resto[QUANTE:]
            perche, visti = self.occhio.chi()[1], []
            if not perche and time.monotonic() < limite:
                con = [x for x in gruppo if self.mini(x[1])]
                self.avanza(.4)
                esito, perche = self.occhio.guarda(self.scheda(s), [miniatura(x[1]) for x in con]) if con else (None, "miniatura")
                self.avanza(.6)
                giri += bool(con)
                fatti = [x for x, v in zip(con, esito or []) if v]
                for x, v in zip(con, esito or []):
                    if not v:
                        continue
                    self.tema = self.occhio.oggetto or self.tema
                    brutta = [k for k in ("marchi", "volti") if v[k] == "si"]
                    if brutta or v["voto"] < occhio.BUONO:
                        self.bocciate += 1
                        if brutta:                       # vale per qualunque scena: non si riguarda piu'
                            self.scartate.append(f"{x[1]['fonte']}:{x[1]['id']}")
                        print(f"scena {i}: l'AI scarta una {x[1]['tipo']} di {FONTI[x[1]['fonte']]}: {' e '.join(brutta) or 'non mostra quello che dice la scena'} ({riga(v['vede'], 80)}, voto {v['voto']})", flush=True)
                    else:
                        (visti if v["voto"] > 8 else tema).append((*x, {"controllata": True, "metro": occhio.METRO, "vede": riga(v["vede"], 80), "voto": v["voto"], "soggetto": [v["x"], v["y"]]}))
                if orbe is not None and self.occhio.chi()[1] == "":
                    orbe += [x for x in gruppo if x not in con]
                gruppo = [x for x in gruppo if x not in fatti]
            yield from visti
            if perche in SENZA:
                yield from [(*x, {"controllata": False, "perche_no": perche}) for x in gruppo]
            elif gruppo:
                self.cieche = perche or self.cieche or ("miniatura" if any(not self.mini(x[1]) for x in gruppo) else occhio.GUASTO)
                if perche in ("quota", occhio.GUASTO):
                    break
            if orbe and not tema and (not resto or giri >= massimo):      # nessuna va bene fra quelle con la miniatura: adesso vale la pena di farsela dal file
                for x in orbe[:DAL_FILE]:
                    self.dal_file(x[1], i, altre, limite)
                if all(x[1].get("presa") for x in orbe):
                    self.cieche = ""
                resto, orbe = [x for x in orbe if x[1].get("presa")], None
        tema.sort(key=lambda x: -x[3]["voto"])
        yield from tema                                  # nessuna mostra proprio la scena: va bene l'oggetto di cui parla il video

    def scena(self, i, s, limite):
        """La voce nuova per una scena. Mai un errore: al peggio «grafica», col perche'."""
        altre = [v for j, v in self.scelte.items() if j != i and v["tipo"] != "grafica"]
        prese = {f"{v['fonte']}:{v.get('id')}" for v in altre} | {v["pagina"] for v in altre} | set(self.scartate) | self.via
        impronte, perche, chiave = {v.get("sha256") for v in altre}, "niente di adatto", sfondi.chiave(self.d, s)
        try:
            self.bocciate, self.cieche, tt, viste, prove, provate = 0, "", sfondi.termini(self.d, s), set(), 0, []
            self.occhio.oggetto = ""
            self.mute = {k: min(n, MUTE - 2) for k, n in self.mute.items()}      # scena nuova: altre due prove
            self.passa.pop(i, None)
            for giro, massimo in enumerate(GIRI, 1):
                self.giro = giro
                if giro > 1:                             # niente che c'entri davvero: altre parole, poi l'oggetto del video. Senza nessuno che possa guardare non serve
                    if time.monotonic() > limite:
                        perche = "tempo finito"
                    if perche in ("tempo finito", "spazio finito") or self.cieche == "quota" or self.occhio.chi()[1] not in SENZA | {""}:
                        break
                    if not (tt := self.altre_parole(i, s, provate) if giro == 2 else self.tema_del_video(provate)):
                        continue
                    print(f"scena {i}: niente che c'entri davvero, cerco con altre parole: {', '.join(x[0] for x in tt)}", flush=True)
                provate += [x[0] for x in tt]
                buone = [x for x in self.candidate(s, tt) if f"{x[1]['fonte']}:{x[1]['id']}" not in prese | viste and x[1]["pagina"] not in prese]
                viste |= {f"{x[1]['fonte']}:{x[1]['id']}" for x in buone[:QUANTE * massimo]}
                self.avanza(.2)
                for x, c, p, visto in self.guardate(i, s, buone, limite, altre, massimo):
                    if (c["fonte"], c["tipo"]) in self.ferme:
                        continue
                    if time.monotonic() > limite:
                        perche = "tempo finito"
                        break
                    if self.peso(altre) + TETTO[c["tipo"]] > TETTO["tutto"]:
                        if c["tipo"] == "clip":          # una foto pesa meno: puo' starci ancora
                            perche = "spazio finito per le clip"
                            continue
                        perche = "spazio finito"
                        break
                    if (prove := prove + 1) > PROVE * giro:
                        break
                    try:
                        v = c.pop("presa", None) or prendi(c, self.dove, i); self.rotti.discard(v["file"])      # appena riscaricato: si riprova
                    except Guasto as g:
                        perche = f"{FONTI[c['fonte']]}: {g}"
                        if g.tipo == "limite" and c["tipo"] == "clip":
                            self.ferme.add((c["fonte"], "clip"))
                        print(f"scena {i}: scartata una {c['tipo']} di {perche}", flush=True)
                        continue
                    if v["sha256"] in impronte:
                        self.butta(v["file"])
                        continue
                    if self.apre(v) is False:
                        self.butta(v["file"])
                        perche = "le immagini trovate erano rovinate"
                        print(f"scena {i}: scartata una {c['tipo']} di {FONTI[c['fonte']]}: il file è rovinato", flush=True)
                        continue
                    if m := self.mini(c):
                        v["mini"] = f"m{i}_{v['sha256'][:8]}.{m[1]}"
                        (self.dove / v["mini"]).write_bytes(m[0])
                    return v | visto | {"chiave": chiave, "cercato": p, "punti": round(x, 1)}
            if perche == "tempo finito" or self.cieche == occhio.GUASTO or self.occhio.chi()[1] == occhio.GUASTO or perche.startswith(tuple(FONTI.values())) or any("limite" not in x for x in self.zitte.values()):
                self.passa[i] = True
            if perche == "niente di adatto":
                no = {"quota": "l'AI non ha potuto controllare le immagini: richieste gratuite di oggi finite", "miniatura": "le immagini trovate non hanno una miniatura da controllare",
                      occhio.GUASTO: "l'AI non ha potuto controllare le immagini: Gemini non ha risposto bene"}.get(self.cieche)
                perche = ("le immagini trovate avevano marchi o volti, o non c'entravano davvero" + (f"; altre non si sono potute guardare ({no.split(': ')[-1] if ': ' in no else 'senza miniatura'})" if no else "")
                          if self.bocciate else no or ("i siti delle immagini non rispondono" if self.zitte and len(self.zitte) >= len(self.fonti) else perche))
        except (KeyError, TypeError, ValueError, AttributeError) as e:      # una risposta con una forma mai vista
            perche = f"errore del programma ({type(e).__name__})"
        return {"tipo": "grafica", "chiave": chiave, "perche": perche, "data": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    def genera(self, i, s, limite):
        """La voce per una scena rimasta senza foto e clip vere: un'immagine generata, se c'e' chi la genera. None = niente (resta com'era)."""
        k = chiavi_ai()
        if not k or self.ai_ferma:
            return None
        testo = next((t for t, lingua in sfondi.termini(self.d, s) if lingua == "en"), "") or ai._via(self.occhio.oggetto or self.tema) or riga(s.get("titolo") or self.d.get("titolo"), 120)
        if not testo:
            return None
        richiesta = f"Realistic photograph of {riga(testo, 200)}. Natural light, sharp focus. No text, no letters, no logos, no watermarks, no recognizable faces."
        for _ in range(AI_PROVE):
            if self.generate >= AI_GIRO or time.monotonic() > limite:
                return None
            self.generate += 1
            foto = None
            for chiave in k:
                try:
                    foto = genera(chiave, richiesta)
                    break
                except Guasto as g:
                    motivo = str(g)
                    if g.tipo not in ("limite", "chiave"):
                        break
            if not foto:
                self.ai_ferma = motivo
                print(f"ATTENZIONE: immagini generate saltate: {motivo}", flush=True)
                return None
            g, impronta = guarda(foto), hashlib.sha256(foto).hexdigest()
            visto, m = None, piccola(foto)
            perche = self.occhio.chi()[1]
            if not perche:
                esito, perche = self.occhio.guarda(self.scheda(s), [m]) if m else (None, "miniatura")
                x = esito[0] if esito else None
                if x:
                    if x["voto"] < occhio.BUONO or "si" in (x["marchi"], x["volti"]):
                        print(f"scena {i}: l'AI scarta un'immagine generata ({riga(x['vede'], 80)}, voto {x['voto']})", flush=True)
                        continue
                    visto = {"controllata": True, "metro": occhio.METRO, "vede": riga(x["vede"], 80), "voto": x["voto"], "soggetto": [x["x"], x["y"]]}
            if not visto:
                if perche not in SENZA:
                    return None                          # c'e' chi guarda ma adesso non puo': non entra, come le altre
                visto = {"controllata": False, "perche_no": perche}
            nome = f"s{i}_cloudflare_{impronta[:8]}.{g[0]}"
            (self.dove / nome).write_bytes(foto)
            v = {"tipo": "foto", "fonte": "cloudflare", "id": impronta[:16], "titolo": riga(testo, 80), "autore": "", "pagina": AI_PAGINA, "licenza": "Generata con AI (FLUX.1 schnell)", "licenza_url": AI_PAGINA,
                 "credito": False, "secondi": 0, "file": nome, "larghezza": g[2], "altezza": g[3], "byte": len(foto), "sha256": impronta, "data": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "chiave": sfondi.chiave(self.d, s), "cercato": testo} | visto
            if self.apre(v) is False:
                self.butta(nome)
                return None
            if m:
                v["mini"] = f"m{i}_{impronta[:8]}.{m[1]}"
                (self.dove / v["mini"]).write_bytes(m[0])
            return v
        return None

    def possibili(self, i, s, no, limite):
        """[(scena, voce, cosa ne ha detto l'AI)] fra le immagini gia' accettate di questo video, la migliore per prima. Vanno bene per un'altra scena, non per forza per questa: l'AI le riguarda con questa davanti,
        dalle miniature salvate. Se l'AI c'e' ma adesso non puo', si tengono «non controllate» e il prossimo giro cerca ancora. Quelle caricate a mano a Google non vanno: con l'AI accesa non si riusano da sole."""
        c_e = lambda v: (f := sfondi.file_di(self.casa, v)) and f.stat().st_size == v.get("byte") and self.apre(v) is not False
        tutte = sfondi.candidati(self.d, self.scene.items(), {k: v for k, v in self.scelte.items() if k == i or k not in self.sospese}, i, {*no, *self.rotti}, c_e)
        perche, con = self.occhio.chi()[1], []
        if not perche and time.monotonic() > limite + 120:
            perche = occhio.GUASTO
        if not perche:
            for j, v in tutte:
                m = v.get("mini")
                f = self.dove / m if v["fonte"] != MIO and isinstance(m, str) and sfondi.FILE.fullmatch(m) else None
                b = f.read_bytes() if f and not f.is_symlink() and f.is_file() and f.stat().st_size <= TETTO["mini"] else b""
                if x := piccola(b):
                    con.append((j, v, x))
            for k in range(0, min(len(con), 2 * QUANTE), QUANTE):
                gruppo = con[k:k + QUANTE]
                esito, perche = self.occhio.guarda(self.scheda(s), [x for _, _, x in gruppo])
                if perche:
                    break
                bene = [(j, v, {"controllata": True, "metro": occhio.METRO, "vede": riga(g["vede"], 80), "voto": g["voto"], "soggetto": [g["x"], g["y"]]})
                        for (j, v, _), g in zip(gruppo, esito) if g and g["voto"] >= occhio.BUONO and "si" not in (g["marchi"], g["volti"])]
                if bene:
                    return sorted(bene, key=lambda x: -x[2]["voto"])
            if not perche and (con or all(v["fonte"] == MIO for _, v in tutte)):
                return []
            perche = perche or occhio.GUASTO             # nessuna miniatura da mostrarle: non ha detto di no, non ha guardato
        return [(j, v, {"controllata": False, "perche_no": perche} | ({} if perche in SENZA else {"riprova": True})) for j, v in tutte]

    def riempi(self, mancano, limite, no=()):
        """L'ultimo gradino, per tutte le scene rimaste senza ({scena: perche'}) insieme: un'immagine gia' accettata di questo video. Torna {scena: voce}; chi non c'e' resta vuota."""
        trovate = {i: self.possibili(i, self.scene[i], no, limite) for i in mancano}
        messe, r = sfondi.spartisci({k: v for k, v in self.scelte.items() if k not in mancano}, {i: [v["file"] for _, v, _ in x] for i, x in trovate.items()}), {}
        scelte = {k: v for k, v in self.scelte.items() if k not in mancano}
        for i, file in sorted(messe.items()):
            j, v, visto = next(x for x in trovate[i] if x[1]["file"] == file)
            era = self.scelte.get(i, {})
            n = sfondi.ripeti(self.d, self.scene[i], self.scelte | scelte, i, j, v) | visto | {"perche": mancano[i], "data": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            if era.get("file") == file and era.get("ripetuta"):      # la stessa di prima: il video non va rimontato
                n |= {k: era[k] for k in ("variante", "soggetto", "data") if k in era}
            if mancano[i] in ("tempo finito", TROPPE) or i in self.passa:
                n["riprova"] = True
            scelte[i] = r[i] = n
            print(f"scena {i}: {mancano[i]}. Uso di nuovo quella della scena {j}, {'tagliata in un altro modo' if v['tipo'] == 'foto' else 'da un altro punto'}", flush=True)
        return r

    def rimetti_mie(self, scene):
        """Il copione e' cambiato: quello che ha caricato una persona segue la sua scena, riconosciuta da quello che dice o dalle parole cercate. Prima si decide per tutte, poi si sposta: se no due foto vicine
        si danno fastidio. Testo cambiato sul posto: resta li', «da confermare». Scena tolta: la foto non passa di nascosto a un'altra; il file resta sul disco."""
        mie = {i: v for i, v in sorted(self.scelte.items()) if v.get("fonte") == MIO and not v.get("ripetuta") and v["tipo"] != "grafica"}
        dove = {}
        for uguale in (lambda s, v: isinstance(v.get("detta"), str) and v["detta"] == sfondi.detta(s), lambda s, v: v["chiave"] == sfondi.chiave(self.d, s)):
            for i, v in mie.items():
                if i not in dove and (j := next((j for j in sorted(scene, key=lambda j: abs(j - i)) if j not in dove.values() and uguale(scene[j], v)), None)):
                    dove[i] = j
        vecchie = {v["chiave"] for i, v in self.scelte.items() if i not in mie}
        for i, v in mie.items():
            if i in dove:
                continue
            if i in scene and i not in dove.values() and sfondi.chiave(self.d, scene[i]) not in vecchie:
                dove[i], mie[i] = i, v | {"confermare": True, "chiave": sfondi.chiave(self.d, scene[i]), "detta": sfondi.detta(scene[i])}
                print(f"ATTENZIONE: scena {i}: il testo è cambiato, controlla che quello che hai caricato vada ancora bene", flush=True)
            else:
                print(f"ATTENZIONE: scena {i}: la foto o il video caricati da te non hanno più la loro scena, li tolgo dal video (il file resta sul PC)", flush=True)
        if any(dove.get(i) != i or mie[i] is not self.scelte[i] for i in mie):
            self.scelte = {i: v for i, v in self.scelte.items() if i not in mie} | {j: mie[i] for i, j in dove.items()}

    def metti(self, i, ident):
        """Una foto o una clip caricata dalla pagina, nella scena `i`. La apre e la riscrive il montatore; qui si ricontrollano i byte."""
        x = montatore({"cosa": "mio", "materiale": ident}, 900)
        if not x:
            raise progetto.Errore("materiale: il programma che apre i file non risponde. Sul PC rilancia il programma di avvio, poi ricarica il file.")
        e, pezzo = x
        if e.get("ok") is not True:
            raise progetto.Errore(f"materiale: {riga(e.get('testo'), 200) or 'questo file non si apre'}")
        b, m = pezzo("mio", TETTO["mio"]), pezzo("mini.jpg", TETTO["mini"])
        g, sec, w, h = guarda(b), e.get("secondi"), e.get("larghezza"), e.get("altezza")
        if not g or g[0] not in ("jpg", "mp4") or not all(type(k) is int and 0 < k <= 4096 for k in (w, h)) or type(sec) not in (int, float) or not 0 <= sec <= 900:
            raise progetto.Errore("materiale: questo file non si apre")
        impronta = hashlib.sha256(b).hexdigest()
        v = {"tipo": g[1], "fonte": MIO, "id": impronta[:16], "titolo": "", "autore": "", "pagina": "", "licenza": "", "licenza_url": "", "credito": False, "secondi": sec, "file": f"s{i}_{MIO}_{impronta[:8]}.{g[0]}",
             "larghezza": w, "altezza": h, "byte": len(b), "sha256": impronta, "aperta": True, "chiave": sfondi.chiave(self.d, self.scene[i]), "detta": sfondi.detta(self.scene[i]), "data": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        nomi = [(v["file"], b)]
        if m := piccola(m):
            v["mini"] = f"m{i}_{impronta[:8]}.{m[1]}"
            nomi.append((v["mini"], m[0]))
        for n, x in nomi:
            t = self.dove / f".{os.getpid()}.part"
            t.write_bytes(x)
            t.replace(self.dove / n)
        return v

    def togli_vecchi(self):
        """Nella cartella restano solo i file scelti e quelli messi a mano: si toccano solo i nomi che facciamo noi. Un file usato da due scene resta finche' lo usa una; quelli caricati da chi fa il video restano sempre."""
        tieni = {v.get(k) for v in self.scelte.values() for k in ("file", "mini")}
        for x in self.dove.iterdir():
            if sfondi.FILE.fullmatch(x.name) and x.name not in tieni and f"_{MIO}_" not in x.name or re.fullmatch(r"\.\d+\.part", x.name):
                x.unlink(missing_ok=True)

    def vai(self, cambia=None, rifai=False, vuote=False, mio=None):
        scene = [(i, s) for i, s in enumerate(self.d["scene"], 1) if s["tipo"] in ("titolo", "elenco")]
        if self.d.get("sopra") or self.d.get("immagini") is False or self.d.get("stile") and self.d.get("immagini") is not True:
            return print("niente da cercare: questo progetto ha le sue immagini o il suo stile")
        if cambia is not None and cambia not in dict(scene):
            raise progetto.Errore(f"scena {cambia}: non c'e', o non usa immagini cercate")
        self.scene = dict(scene)
        self.dove.mkdir(exist_ok=True)
        with open(self.dove / ".blocco", "a") as b:
            try:
                fcntl.flock(b, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise progetto.Errore("le immagini di questo progetto le sta gia' cercando un altro comando") from None
            if rifai:
                self.scelte = {i: v for i, v in self.scelte.items() if v.get("fonte") == MIO}
            self.dal_montaggio()
            self.rimetti_mie(self.scene)
            vecchia = self.scelte.get(cambia)
            comune = vecchia and any(v.get("file") == vecchia.get("file") for i, v in self.scelte.items() if i != cambia)      # la usa anche un'altra scena: li' va bene
            if vecchia and vecchia["tipo"] != "grafica" and vecchia["fonte"] != MIO and not comune:
                self.scartate.append(f"{vecchia['fonte']}:{vecchia.get('id')}")
            self.scelte = {i: v for i, v in self.scelte.items() if i in self.scene}
            if mio:
                self.scelte[cambia] = self.metti(cambia, mio)
                self.salva()
                print(racconta(cambia, self.scelte[cambia]), flush=True)
            else:
                self.cerca_tutte(scene, cambia, vuote, vecchia, comune)
            self.togli_vecchi()
            if cambia is None and not vuote:
                os.utime(self.dove / ".blocco")           # tutte guardate adesso: la pagina non propone piu' di aggiornarle
        print("100%", flush=True)
        vere = [v for v in self.scelte.values() if v["tipo"] != "grafica"]
        cieche, doppie = sum(v.get("controllata") is False for v in vere), sum(bool(v.get("ripetuta")) for v in vere)
        print(f"immagini: {len(vere)} scene su {len(scene)} con foto o clip" + (f", {len(scene) - len(vere)} VUOTE" if len(vere) < len(scene) else "") + (f"; {doppie} ripetute da un'altra scena" if doppie else "")
              + (f"; {cieche} non controllate dall'AI" if cieche else ""))

    def cerca_tutte(self, scene, cambia, vuote, vecchia, comune):
        era = dict(self.scelte)
        manca = lambda i: i in self.sospese or self.scelte.get(i, {}).get("tipo", "grafica") == "grafica"
        mie = [(i, s) for i, s in scene if cambia == i or cambia is None and (not vuote or manca(i) or self.scelte[i].get("riprova"))]
        pulisci()
        if cambia is None:
            self.parole_mancanti(mie)
            self.salva()
        self.tutte = len(mie) or 1
        self.fonti, limite = accese(), time.monotonic() + SECONDI["tutto"]
        cercate = 0
        for n, (i, s) in enumerate(mie):
            if cambia == i or not (self.pronta(i, s) and self.ricontrolla(i, s)):
                cercate += 1
                perche = "tempo finito" if time.monotonic() >= limite else TROPPE if cercate > SCENE else ""
                v = {"tipo": "grafica", "chiave": sfondi.chiave(self.d, s), "perche": perche} if perche else self.scena(i, s, self.fino_a(limite, len(mie) - n))
                if v["tipo"] == "grafica":
                    if cambia and vecchia and vecchia["tipo"] != "grafica":
                        v = self.genera(i, s, limite) or self.resta(i, s, v, vecchia, comune, limite)
                    elif (p := era.get(i)) and p.get("ripetuta") and p["chiave"] == v["chiave"] and p["file"] not in self.rotti and sfondi.file_di(self.casa, p):
                        self.sospese[i], v = v["perche"], p      # quella di adesso resta finche' non si sa se c'e' di meglio
                    elif (p := era.get(i)) and p["tipo"] == "grafica" and p["chiave"] == v["chiave"]:
                        v = p | {"perche": v["perche"]}  # non e' cambiato niente: il video non va rimontato
                self.scelte[i] = v
                self.salva()
            print(f"scena {i}: per ora niente ({self.sospese.get(i) or self.scelte[i].get('perche') or 'niente di adatto'})" if manca(i) else racconta(i, self.scelte[i]), flush=True)
            self.fatte += 1
            self.avanza()
        # chi e' rimasta senza per un guasto che passa da solo: con calma, un'altra volta
        for pausa in CALMA:
            ancora = [(i, s) for i, s in mie if manca(i) and i in self.passa]
            if not ancora or time.monotonic() + pausa > limite:
                break
            print(f"scene ancora senza immagine: {', '.join(str(i) for i, _ in ancora)}. Aspetto {pausa} secondi e riprovo", flush=True)
            time.sleep(pausa)
            self.occhio.guai = 0
            self.zitte, self.mute = {k: x for k, x in self.zitte.items() if "limite" in x}, {}
            _piena.clear()
            for n, (i, s) in enumerate(ancora):
                if self.occhio.chieste >= sum(GIRI) * self.tutte + 5:      # le richieste gratuite del giorno servono anche agli altri video
                    break
                if (v := self.scena(i, s, self.fino_a(limite, len(ancora) - n)))["tipo"] != "grafica":
                    self.scelte[i] = v
                    self.sospese.pop(i, None)
                    self.salva()
                    print(racconta(i, v), flush=True)
                elif i in self.sospese:
                    self.sospese[i] = v["perche"]
                else:
                    self.scelte[i] |= {"perche": v["perche"]}
        # di vere non ce n'e': prima di ripetere l'immagine di un'altra scena, o di lasciarla vuota, una generata
        for i, s in mie:
            if manca(i) and self.scelte[i].get("perche") not in ("tempo finito", TROPPE) and (v := self.genera(i, s, limite)):
                if i in self.passa:
                    v["riprova"] = True                  # le fonti non rispondevano: il prossimo giro cerca di nuovo una foto vera
                self.scelte[i] = v
                self.sospese.pop(i, None)
                self.salva()
                print(racconta(i, v), flush=True)
        # le ultime, tutte insieme: cosi' si sceglie fra tutte quelle trovate
        mancano = {i: self.sospese.get(i) or self.scelte[i].get("perche") or "niente di adatto" for i, _ in mie if manca(i)}
        if mancano:
            ci_sono, r = any(v["tipo"] != "grafica" for k, v in self.scelte.items() if k not in mancano), self.riempi(mancano, limite)
            for i, perche in mancano.items():
                if i not in r and (i in self.sospese or ci_sono and CENTRANO not in perche):
                    r[i] = {"tipo": "grafica", "chiave": sfondi.chiave(self.d, self.scene[i]), "perche": perche + (CENTRANO if ci_sono and CENTRANO not in perche else ""), "data": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            self.scelte |= r
            self.sospese.clear()
        self.salva()
        if male := [i for i, _ in scene if manca(i)]:
            print("\n".join(racconta(i, self.scelte.get(i) or {"tipo": "grafica"}) for i in male))
            print(f"ATTENZIONE: {'scena vuota' if len(male) == 1 else 'scene vuote'}: {', '.join(map(str, male))}", flush=True)

    def fino_a(self, limite, scene):
        """Fino a quando puo' lavorare questa scena: il doppio della sua parte. Una sola con le fonti lente non deve mangiarsi il tempo di tutte."""
        ora = time.monotonic()
        return min(limite, ora + max(A_SCENA, 2 * (limite - ora) / max(1, scene)))

    def resta(self, i, s, v, vecchia, comune, limite):
        """«Cambia» senza niente di nuovo: la scena non resta vuota. Prima un'altra immagine del video, se no quella che c'era."""
        if self.zitte or i in self.passa:                # non e' che non c'e' altro: non si e' potuto cercare
            if (x := f"{vecchia['fonte']}:{vecchia.get('id')}") in self.scartate and not comune:
                self.scartate.remove(x)
            print(f"ATTENZIONE: scena {i}: le fonti non rispondono, resta l'immagine di prima", flush=True)
            return vecchia
        altra = self.riempi({i: v["perche"]}, limite, {vecchia["file"]}).get(i) if vecchia["fonte"] != MIO else None
        if not altra:
            print(f"ATTENZIONE: scena {i}: non trovo altro, resta l'immagine di prima", flush=True)
        return altra or vecchia


CENTRANO, TROPPE = "; nessun'altra immagine del video va bene per questa scena", f"cerco per {SCENE} scene alla volta"


def racconta(i, v):
    if v["tipo"] == "grafica":
        return f"scena {i}: VUOTA, resta la grafica animata ({v.get('perche') or 'niente di adatto'})"
    if v["fonte"] == MIO:
        return f"scena {i}: {v['tipo']} caricata da te" + (f", la stessa della scena {v['ripetuta']}" if v.get("ripetuta") else "")
    return f"scena {i}: {v['tipo']} da {FONTI[v['fonte']]}, «{v['titolo'][:70]}», {v['licenza']}, {v['pagina']}"


def main(a):
    import argparse
    p = argparse.ArgumentParser(prog="immagini")
    p.add_argument("nome"); p.add_argument("--cambia", type=int, metavar="SCENA"); p.add_argument("--vuote", action="store_true"); p.add_argument("--metti", nargs=2, metavar=("SCENA", "ID")); p.add_argument("--rifai", action="store_true"); p.add_argument("--elenco", action="store_true")
    a = p.parse_args(a)
    if a.metti and not (re.fullmatch(r"[1-9]\d{0,2}", a.metti[0]) and re.fullmatch(r"\d{19}-[0-9a-f]{16}", a.metti[1])):
        p.error("--metti: numero della scena e id del materiale")
    try:
        q = Passo(a.nome)
        if a.elenco:
            print("\n".join(racconta(i, v) for i, v in sorted(q.scelte.items())) or "ancora niente")
        else:
            q.vai(int(a.metti[0]) if a.metti else a.cambia, a.rifai, a.vuote, a.metti and a.metti[1])
    except progetto.Errore as e:
        sys.exit(f"ERRORE: {e}")
    except OSError as e:
        sys.exit(f"ERRORE: disco: non si scrive nella cartella del progetto o in conti ({type(e).__name__})")


if __name__ == "__main__":
    main(sys.argv[1:])
