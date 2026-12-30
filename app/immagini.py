"""Cerca e scarica una foto o una clip per ogni scena: il passo fra voce e montaggio. L'unico pezzo delle immagini che va in rete.

  python immagini.py <nome>                  sceglie dove manca. Si puo' interrompere e rilanciare: riprende da dove era
  python immagini.py <nome> --cambia 2       un'altra immagine per la scena 2 (quella di adesso non torna piu')
  python immagini.py <nome> --rifai          tutto da capo
  python immagini.py <nome> --elenco         cosa e' stato scelto, senza rete

Scrive progetti/<nome>/immagini/: i file e fonti.json (fonte, autore, pagina, licenza, data). Il montaggio (studio.py, sfondi.py) legge solo quello.
Uscita 0 anche se non trova niente: quella scena diventa grafica. 1 solo se il progetto non si legge o il disco non si scrive.
Qui i file scaricati NON si aprono: si guardano solo i primi byte (tipo vero e misure). Li decodifica il montatore, che non ha rete ne' segreti.
Le scene senza parole da cercare (copioni di prima) le ricevono qui, con UNA richiesta di testo in tutto e mai a pagamento; se non si puo', dal loro testo.
Prima di scegliere, Gemini guarda le miniature (occhio.py): passa solo chi mostra proprio quello di cui parla la scena, se no si cerca ancora con altre parole; quella dell'immagine scelta resta accanto al file, per la pagina.
Ambiente: COLLEGAMENTI (chiavi e interruttori), CONTI (richieste fatte e risposte conservate), WIKIMEDIA_CONTATTO (facoltativo: pagina o indirizzo
che Wikimedia chiede ai programmi; va solo a loro)."""
import contextlib, fcntl, hashlib, http.client, ipaddress, json, os, re, socket, ssl, struct, sys, threading, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode, urljoin, urlsplit
from zoneinfo import ZoneInfo
import ai, chiavi, conti_ai, occhio, piano, progetto, sfondi
from sfondi import FONTI, LIBERE, SERVIZI, nudo, parole, riga

MB = 1 << 20
TETTO = {"mini": MB, "api": 4 * MB, "foto": 25 * MB, "clip": 60 * MB, "tutto": 400 * MB}
SECONDI = {"mini": 15, "api": 25, "foto": 60, "clip": 180, "tutto": int(os.environ.get("IMMAGINI_SECONDI") or 900)}
SCENE, PROVE = 40, 4                       # scene al massimo, candidate da scaricare prima di arrendersi
QUANTE, GIRI = 6, 2                        # miniature in una richiesta all'AI, richieste al massimo per una ricerca (due ricerche per scena: la seconda con altre parole)
SENZA = {"chiave", "spento"}               # solo qui un'immagine non guardata puo' entrare: non c'e' chi la guardi, o l'ha deciso l'utente
# elenco chiuso: (dove si cerca, da dove si scarica). Si ricontrolla a ogni rimando
HOST = {"commons": ("commons.wikimedia.org", {"upload.wikimedia.org", "thumb.wikimedia.org"}), "openverse": ("api.openverse.org", {"live.staticflickr.com", "upload.wikimedia.org", "thumb.wikimedia.org"}),
        "pixabay": ("pixabay.com", {"pixabay.com", "cdn.pixabay.com"}), "pexels": ("api.pexels.com", {"images.pexels.com", "videos.pexels.com"}),
        "coverr": ("api.coverr.co", {"storage.coverr.co", "cdn.coverr.co"})}
LIMITI = {"openverse": (10, 86400), "pixabay": (90, 60), "pexels": (180, 3600), "coverr": (45, 3600)}      # richieste, in quanti secondi
CONSERVA = {"pixabay": 86400, "coverr": 3600}            # Pixabay: 24 ore, lo chiede lui. Coverr: gli indirizzi scadono
PROGRAMMA = "studio-video/1.0"


class Guasto(Exception):
    """Testo senza indirizzi: nell'indirizzo puo' esserci la chiave. tipo: rete, limite, chiave, rifiutato, risposta."""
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


def _scarica(url, ammessi, tetto, secondi, testate, dove, rimandi):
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
            c.request("GET", quote(p.path or "/", safe="/%:@!$&'()*+,;=~") + (f"?{quote(p.query, safe='/%:@!$&()*+,;=~?')}" if p.query else ""),
                      headers={"User-Agent": chi_sono(p.hostname), "Accept": "*/*", "Accept-Encoding": "identity"} | (testate or {}))
            r = c.getresponse()
            if r.status in (301, 302, 303, 307, 308):
                url = urljoin(url, r.getheader("Location") or "")
                continue
            if r.status != 200:
                corpo = r.read(2000).decode("utf-8", "replace").lower()
                raise Guasto("limite" if r.status == 429 else "chiave" if r.status in (401, 403) or "api key" in corpo else "rete", f"HTTP {r.status}",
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


def _json(fonte, strada, q, testate=None, segreto=None, sigla=""):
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
        if not isinstance(d, dict):
            raise ValueError
    except Guasto as g:
        if g.tipo == "limite":
            finita(fonte, sigla)
        raise
    except (ValueError, RecursionError):
        raise Guasto("risposta", "risposta incomprensibile") from None
    if "error" not in d:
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
                                f"https://commons.wikimedia.org/?curid={v.get('pageid')}", lic, k.get("duration") or 0, _voto(m), _mini(k.get("thumburl"))))
    return r


def _mini(u):
    """La stessa miniatura larga al massimo 500: una delle misure gia' pronte di Wikimedia. Il file intero no."""
    return re.sub(r"/(\d+)px-", lambda x: f"/{min(500, int(x[1]))}px-", u) if isinstance(u, str) and re.search(r"/\d{1,5}px-", u) else None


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
                                v.get("foreign_landing_url"), lic, mini=m and f"{m[1]}_z.jpg"))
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


CERCA = {"pixabay": pixabay, "pexels": pexels, "coverr": coverr, "commons": commons, "openverse": openverse}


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


# ---- tipo vero e misure, dai primi byte ----
def guarda(b):
    """(estensione, tipo, larghezza, altezza) oppure None. Le misure delle clip le guarda il montatore."""
    w = h = 0
    if b[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(b) and b[i] == 0xFF:
            m = b[i + 1]
            if m == 0xFF:
                i += 1
                continue
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                break
            i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
        tipo = "jpg"
    elif b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR":
        (w, h), tipo = struct.unpack(">II", b[16:24]), "png"
    elif b[:4] == b"RIFF" and b[8:12] == b"WEBP" and len(b) > 30:
        tipo = "webp"
        if b[12:16] == b"VP8X":
            w, h = int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1
        elif b[12:16] == b"VP8 ":
            w, h = (x & 0x3FFF for x in struct.unpack("<HH", b[26:30]))
        elif b[12:16] == b"VP8L":
            n = int.from_bytes(b[21:25], "little")
            w, h = (n & 0x3FFF) + 1, (n >> 14 & 0x3FFF) + 1
    elif b[4:8] == b"ftyp" and b[8:12] not in (b"avif", b"heic", b"mif1", b"M4A "):
        return "mp4", "clip", 0, 0
    elif b[:4] == b"\x1a\x45\xdf\xa3" and b"webm" in b[:64]:
        return "webm", "clip", 0, 0
    else:
        return None
    return (tipo, "foto", w, h) if 0 < w <= 12000 and 0 < h <= 12000 and w * h <= 60_000_000 else None


def prendi(c, casa, i):
    """Scarica la candidata e torna la voce per fonti.json. Il nome del file lo facciamo noi."""
    t = casa / f".{os.getpid()}.part"
    try:
        with open(t, "wb") as f:
            n = scarica(c["url"], HOST[c["fonte"]][1], TETTO[c["tipo"]], SECONDI[c["tipo"]], dove=f)
        with open(t, "rb") as f:
            vero = guarda(f.read(256 << 10))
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
        with contextlib.suppress(Guasto):
            b = _scarica(c["mini"], HOST[c["fonte"]][1], TETTO["mini"], SECONDI["mini"], None, None, 3) if c["mini"] else b""
            c["vista"] = (b, g[0]) if (g := guarda(b)) and g[1] == "foto" and max(g[2:]) <= 2000 else None
    return c["vista"]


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
    return [(f, k) for f, k in mie.items()] + [(f, None) for f in LIBERE if f not in spente]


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
        try:
            v = json.loads((self.dove / sfondi.ARCHIVIO).read_text("utf-8"))
            no = v.get("scartate")
        except (OSError, ValueError, AttributeError, RecursionError):
            no = None
        self.scartate = [x for x in no if isinstance(x, str)][-500:] if isinstance(no, list) else []
        self.scelte = sfondi.leggi(self.casa)
        self.scritto = json.dumps({"scene": {str(i): self.scelte[i] for i in sorted(self.scelte)}, "scartate": self.scartate}) if self.scelte else None

    def salva(self, stessa_ora=False):
        """Solo se e' cambiato qualcosa: dall'ora di questo file la pagina capisce che il video va rimontato. stessa_ora: le immagini sono le stesse, non va rimontato."""
        f = self.dove / sfondi.ARCHIVIO
        ora = f.stat().st_mtime_ns if stessa_ora and f.is_file() else None
        d = {"scene": {str(i): self.scelte[i] for i in sorted(self.scelte)}, "scartate": self.scartate}
        if (x := json.dumps(d)) != self.scritto or not (self.dove / sfondi.ARCHIVIO).is_file():
            scrivi(self.dove / sfondi.ARCHIVIO, {"versione": 1, "scritto": datetime.now(timezone.utc).isoformat(timespec="seconds")} | d)
            if ora:
                os.utime(f, ns=(ora, ora))
        self.scritto = x

    def parole_mancanti(self, scene):
        """«cerca» e «cerca_it» per le scene che non li hanno, scritti nel copione: una richiesta sola, comunque vada. Se non riesce si cerca dal testo, come prima."""
        senza = [(i, s) for i, s in scene if not sfondi.elenco(s.get("cerca")) and not sfondi.elenco(s.get("cerca_it"))]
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
        print(f"{int(100 * (self.fatte + parte) / self.tutte)}%", flush=True)

    def pronta(self, i, s):
        v = self.scelte.get(i)
        f = sfondi.file_di(self.casa, v)
        return bool(f) and v["chiave"] == sfondi.chiave(self.d, s) and f.stat().st_size == v.get("byte")

    def altre_parole(self, i, s, provate):
        """La seconda ricerca di una scena: parole nuove da una chiave che non costa, se no l'argomento del video. Non si scrivono nel copione."""
        r, v, testo = {}, chi_scrive(), lambda x, n: x[:n] if isinstance(x, str) else ""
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
        nudi = {k: x for k, x in s.items() if k not in ("cerca", "cerca_it")}
        a, b = sfondi.termini(self.d, nudi | r) if r else [], sfondi.termini(self.d, nudi)
        o = [(x, "en") for x in sfondi.elenco(ai._via(self.occhio.oggetto), 1)]      # come l'AI chiama la cosa di cui parla il video: la ricerca piu' sicura
        tt = o + a[:2] + b[:2] + a[2:] + b[2:]
        return [x for x in dict.fromkeys(tt) if x[0].lower() not in {p.lower() for p in provate}][:4]

    def ricontrolla(self, i, s):
        """Una scelta fatta con il metro di prima, o mai guardata: si riguarda la miniatura salvata. False = non c'entra, se ne cerca un'altra."""
        v = self.scelte[i]
        if v["tipo"] == "grafica" or v.get("metro") == occhio.METRO or self.occhio.chi()[1]:
            return True
        m = v.get("mini")
        f = self.dove / m if isinstance(m, str) and sfondi.FILE.fullmatch(m) else None
        if not f or f.is_symlink() or not f.is_file() or f.stat().st_size > TETTO["mini"]:
            return True                                  # niente da far guardare: resta com'era, e la pagina dice che non e' controllata
        b = f.read_bytes()
        g = guarda(b)
        esito, _ = self.occhio.guarda(self.scheda(s), [(b, g[0])]) if g and g[1] == "foto" else (None, "")
        if not esito:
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
                if fonte in self.zitte or fonte == "openverse" and k:      # dieci ricerche al giorno: una per scena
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

    def guardate(self, i, s, buone, limite):
        """(punti, candidata, parole, cosa ne ha detto l'AI), la migliore per prima. A gruppi: prima chi mostra proprio la cosa di cui parla la scena, poi l'oggetto principale del video; senza marchi ne' volti.
        Chi non si riesce a far guardare non passa. Senza chiave, o a controllo spento, bastano i filtri sulle parole, e si dice."""
        resto, giri, tema = buone, 0, []
        while resto := [x for x in resto if (x[1]["fonte"], x[1]["tipo"]) not in self.ferme]:      # clip negate poco fa: si passa alle foto, senza consumare le prove
            if giri == GIRI:
                break
            gruppo, resto = resto[:QUANTE], resto[QUANTE:]
            perche, visti = self.occhio.chi()[1], []
            if not perche and time.monotonic() < limite:
                con = [x for x in gruppo if miniatura(x[1])]
                self.avanza(.4)
                esito, perche = self.occhio.guarda(self.scheda(s), [miniatura(x[1]) for x in con]) if con else (None, "miniatura")
                self.avanza(.6)
                giri += bool(con)
                for x, v in zip(con, esito or []):
                    brutta = [k for k in ("marchi", "volti") if v[k] == "si"]
                    if brutta or v["voto"] < occhio.BUONO:
                        self.bocciate += 1
                        if brutta:                       # vale per qualunque scena: non si riguarda piu'
                            self.scartate.append(f"{x[1]['fonte']}:{x[1]['id']}")
                        print(f"scena {i}: l'AI scarta una {x[1]['tipo']} di {FONTI[x[1]['fonte']]}: {' e '.join(brutta) or 'non mostra quello che dice la scena'} ({riga(v['vede'], 80)}, voto {v['voto']})", flush=True)
                    else:
                        (visti if v["voto"] > 8 else tema).append((*x, {"controllata": True, "metro": occhio.METRO, "vede": riga(v["vede"], 80), "voto": v["voto"], "soggetto": [v["x"], v["y"]]}))
                gruppo = [x for x in gruppo if x not in con] if esito else gruppo
            yield from visti
            if perche in SENZA:
                yield from [(*x, {"controllata": False, "perche_no": perche}) for x in gruppo]
            elif gruppo:
                self.cieche = perche or "miniatura"
                if perche in ("quota", occhio.GUASTO):
                    break
        tema.sort(key=lambda x: -x[3]["voto"])
        yield from tema                                  # nessuna mostra proprio la scena: va bene l'oggetto di cui parla il video

    def scena(self, i, s, limite):
        """La voce nuova per una scena. Mai un errore: al peggio «grafica», col perche'."""
        altre = [v for j, v in self.scelte.items() if j != i and v["tipo"] != "grafica"]
        prese = {f"{v['fonte']}:{v.get('id')}" for v in altre} | {v["pagina"] for v in altre} | set(self.scartate) | self.via
        impronte, perche, chiave = {v.get("sha256") for v in altre}, "niente di adatto", sfondi.chiave(self.d, s)
        try:
            self.bocciate, self.cieche, tt, viste, prove = 0, "", sfondi.termini(self.d, s), set(), 0
            self.occhio.oggetto = ""
            for giro in (1, 2):
                if giro == 2:                            # niente che c'entri davvero: un'altra ricerca con altre parole, se qualcuno puo' guardare
                    if perche != "niente di adatto" or self.cieche in ("quota", occhio.GUASTO) or self.occhio.chi()[1] or time.monotonic() > limite:
                        break
                    if not (tt := self.altre_parole(i, s, [x[0] for x in tt])):
                        break
                    print(f"scena {i}: niente che c'entri davvero, cerco con altre parole: {', '.join(x[0] for x in tt)}", flush=True)
                buone = [x for x in self.candidate(s, tt) if f"{x[1]['fonte']}:{x[1]['id']}" not in prese | viste and x[1]["pagina"] not in prese]
                viste |= {f"{x[1]['fonte']}:{x[1]['id']}" for x in buone[:QUANTE * GIRI]}
                self.avanza(.2)
                for x, c, p, visto in self.guardate(i, s, buone, limite):
                    if (c["fonte"], c["tipo"]) in self.ferme:
                        continue
                    if (prove := prove + 1) > PROVE * giro:
                        break
                    if time.monotonic() > limite:
                        perche = "tempo finito"
                        break
                    if sum(v.get("byte") or 0 for v in altre) + TETTO[c["tipo"]] > TETTO["tutto"]:
                        perche = "spazio finito"
                        break
                    try:
                        v = prendi(c, self.dove, i)
                    except Guasto as g:
                        perche = f"{FONTI[c['fonte']]}: {g}"
                        if g.tipo == "limite" and c["tipo"] == "clip":
                            self.ferme.add((c["fonte"], "clip"))
                        print(f"scena {i}: scartata una {c['tipo']} di {perche}", flush=True)
                        continue
                    if v["sha256"] in impronte:
                        (self.dove / v["file"]).unlink(missing_ok=True)
                        continue
                    if m := miniatura(c):
                        v["mini"] = f"m{i}_{v['sha256'][:8]}.{m[1]}"
                        (self.dove / v["mini"]).write_bytes(m[0])
                    return v | visto | {"chiave": chiave, "cercato": p, "punti": round(x, 1)}
            if perche == "niente di adatto" and self.cieche:
                perche = {"quota": "l'AI non ha potuto controllare le immagini: richieste gratuite di oggi finite",
                          "miniatura": "le immagini trovate non hanno una miniatura da controllare"}.get(self.cieche, "l'AI non ha potuto controllare le immagini: Gemini non ha risposto bene")
            elif self.bocciate and perche == "niente di adatto":
                perche = "le immagini trovate avevano marchi o volti, o non c'entravano davvero"
        except (KeyError, TypeError, ValueError, AttributeError) as e:      # una risposta con una forma mai vista
            perche = f"errore del programma ({type(e).__name__})"
        return {"tipo": "grafica", "chiave": chiave, "perche": perche, "data": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    def togli_vecchi(self):
        """Nella cartella restano solo i file scelti e quelli messi a mano: si toccano solo i nomi che facciamo noi."""
        tieni = {v.get(k) for v in self.scelte.values() for k in ("file", "mini")}
        for x in self.dove.iterdir():
            if sfondi.FILE.fullmatch(x.name) and x.name not in tieni or re.fullmatch(r"\.\d+\.part", x.name):
                x.unlink(missing_ok=True)

    def vai(self, cambia=None, rifai=False):
        scene = [(i, s) for i, s in enumerate(self.d["scene"], 1) if s["tipo"] in ("titolo", "elenco")][:SCENE]
        if self.d.get("sopra") or self.d.get("immagini") is False or self.d.get("stile") and self.d.get("immagini") is not True:
            return print("niente da cercare: questo progetto ha le sue immagini o il suo stile")
        if cambia is not None and cambia not in dict(scene):
            raise progetto.Errore(f"scena {cambia}: non c'e', o non usa immagini cercate")
        self.dove.mkdir(exist_ok=True)
        with open(self.dove / ".blocco", "a") as b:
            try:
                fcntl.flock(b, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise progetto.Errore("le immagini di questo progetto le sta gia' cercando un altro comando") from None
            if rifai:
                self.scelte = {}
            vecchia = self.scelte.get(cambia)
            if vecchia and vecchia["tipo"] != "grafica":
                self.scartate.append(f"{vecchia['fonte']}:{vecchia.get('id')}")
            self.scelte = {i: v for i, v in self.scelte.items() if i in dict(scene)}
            pulisci()
            if cambia is None:
                self.parole_mancanti(scene)
                self.salva()
            self.tutte = len(scene) if cambia is None else 1
            self.fonti, limite = accese(), time.monotonic() + SECONDI["tutto"]
            for i, s in scene:
                if cambia == i or cambia is None and not (self.pronta(i, s) and self.ricontrolla(i, s)):
                    v = self.scena(i, s, limite) if time.monotonic() < limite else {"tipo": "grafica", "chiave": sfondi.chiave(self.d, s), "perche": "tempo finito"}
                    if cambia and v["tipo"] == "grafica" and self.zitte and vecchia and vecchia["tipo"] != "grafica":      # non e' che non c'e' altro: non si e' potuto cercare
                        self.scartate.remove(f"{vecchia['fonte']}:{vecchia.get('id')}")
                        print(f"ATTENZIONE: scena {i}: le fonti non rispondono, resta l'immagine di prima", flush=True)
                        v = vecchia
                    if v["tipo"] == "grafica" and (era := self.scelte.get(i)) and era["tipo"] == "grafica" and era["chiave"] == v["chiave"]:
                        v = era | {"perche": v["perche"]}      # non e' cambiato niente: il video non va rimontato
                    self.scelte[i] = v
                    self.salva()
                print(racconta(i, self.scelte[i]) if i in self.scelte else f"scena {i}: da cercare", flush=True)
                if cambia in (None, i):
                    self.fatte += 1
                    self.avanza()
            self.togli_vecchi()
            if cambia is None:
                os.utime(self.dove / ".blocco")           # tutte guardate adesso: la pagina non propone piu' di aggiornarle
        n, cieche = sum(v["tipo"] != "grafica" for v in self.scelte.values()), sum(v.get("controllata") is False for v in self.scelte.values())
        print(f"immagini: {n} scene su {len(scene)} con foto o clip" + (", le altre grafiche" if n < len(scene) else "") + (f"; {cieche} non controllate dall'AI" if cieche else ""))


def racconta(i, v):
    if v["tipo"] == "grafica":
        return f"scena {i}: grafica animata ({v.get('perche') or 'niente di adatto'})"
    return f"scena {i}: {v['tipo']} da {FONTI[v['fonte']]}, «{v['titolo'][:70]}», {v['licenza']}, {v['pagina']}"


def main(a):
    import argparse
    p = argparse.ArgumentParser(prog="immagini")
    p.add_argument("nome"); p.add_argument("--cambia", type=int, metavar="SCENA"); p.add_argument("--rifai", action="store_true"); p.add_argument("--elenco", action="store_true")
    a = p.parse_args(a)
    try:
        q = Passo(a.nome)
        if a.elenco:
            print("\n".join(racconta(i, v) for i, v in sorted(q.scelte.items())) or "ancora niente")
        else:
            q.vai(a.cambia, a.rifai)
    except progetto.Errore as e:
        sys.exit(f"ERRORE: {e}")
    except OSError as e:
        sys.exit(f"ERRORE: disco: non si scrive nella cartella del progetto o in conti ({type(e).__name__})")


if __name__ == "__main__":
    main(sys.argv[1:])
