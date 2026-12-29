"""La pagina. Comanda un canale vero ma non ha nessun segreto del canale: lascia una richiesta, la esegue l'operaio."""
import asyncio, hmac, os, re, secrets, sys, threading, time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl
from zoneinfo import ZoneInfo
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route
import account, aiuto, canale_comune, canale_web, collegamenti, comune, numeri, pagine, scrivi
from avvisi import log, prepara
from comune import (AZIONI, CONFERMA, ESITI, FERMABILI, LETTURE, RICHIESTA, RICHIESTE, URGENTI, USCITE, Rotto, battito, blocco, elementi, leggi_json, presto, scrivi_json,
                    ultimo_incerto)
from sicurezza import DISPOSITIVO, DURATA, Accesso, Finestra, apri_registro, chi_e, evento

def origini(testo):
    """Gli indirizzi da cui si comanda la pagina: solo «http(s)://nome[:porta]». Una voce scritta male non conta; se non ne resta nessuna, non si comanda niente."""
    return [x for x in (y.strip().rstrip("/").lower() for y in testo.split(",")) if re.fullmatch(r"https?://(?:[a-z0-9.-]+|\[[0-9a-f:.]+\])(?::\d{1,5})?", x)]


ORIGINI = origini(os.environ.get("ORIGINE") or "http://127.0.0.1:8790,http://[::1]:8790")
BISCOTTO, NOTO = "__Host-pannello", "__Host-dispositivo"
CASA = {x[7:] for x in ORIGINI if re.fullmatch(r"http://(127\.0\.0\.1|\[::1\]|localhost)(:\d+)?", x)}
STATICI = {p.name: p.read_bytes() for p in (Path(__file__).parent / "statici").iterdir()}
TIPO = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2", ".png": "image/png", ".svg": "image/svg+xml"}
NOTI = re.compile(r"/(accesso|azione|conferma(/[\w-]{32})?|lettura|numeri|aiuto|esci|stato\.json|favicon\.ico|v/[^/]+|f/[^/]+/[^/]+|s/[^/]+|(account|collegamenti|scrivi)(/[\w/.-]*)?|ai/[^/]+)?|"
                  + canale_web.VIE.pattern)

FISSI = [(k.encode(), v.encode()) for k, v in {
    "strict-transport-security": "max-age=31536000; includeSubDomains", "x-content-type-options": "nosniff", "x-frame-options": "DENY",
    "referrer-policy": "same-origin", "cross-origin-opener-policy": "same-origin", "cross-origin-resource-policy": "same-origin",
    "permissions-policy": "accelerometer=(), camera=(), display-capture=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), "
                          "usb=(), fullscreen=(self)", "cache-control": "no-store", "x-robots-tag": "noindex, nofollow"}.items()]
CHIUSA = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

accesso = Accesso()
anonimi, dentro, file_, tentativi = Finestra(30, 60), Finestra(120, 60), Finestra(600, 60), Finestra(10, 60)
colpi, falliti, lento = Finestra(10, 900), Finestra(40, 900), Finestra(6, 60)      # lento: accessi al minuto in tutto, quando i falliti sono tanti
bloccati = {}
in_lettura = []                                          # IP di chi, da fuori, sta ancora mandando il modulo di accesso
conferme, una_coda = {}, threading.Lock()


def protocollo():
    """uvicorn risponde da solo alle richieste malformate, prima della nostra applicazione: anche li' header nostri e nessun dettaglio."""
    import h11
    from uvicorn.protocols.http.h11_impl import H11Protocol

    class Protocollo(H11Protocol):
        def send_400_response(self, msg):
            corpo_ = porta(400).body
            h = [*FISSI, (b"content-security-policy", pagine.CSP_ACCESSO.encode()), (b"content-type", b"text/html; charset=utf-8"), (b"content-length", str(len(corpo_)).encode()), (b"connection", b"close")]
            try:
                for x in (h11.Response(status_code=400, headers=h, reason=b"Bad Request"), h11.Data(data=corpo_), h11.EndOfMessage()):
                    self.transport.write(self.conn.send(x))
            except h11.LocalProtocolError:               # una risposta era gia' partita: si chiude e basta
                pass
            self.transport.close()
    return Protocollo


def pagina(html, stato=200, csp=CHIUSA, **h):
    return Response(html, stato, {"content-security-policy": csp, **h}, "text/html")


def porta(stato=200, errore="", **h):
    return pagina(pagine.accesso(errore), stato, pagine.CSP_ACCESSO, **h)


def avviso(stato, titolo, testo):
    return pagina(pagine.messaggio(titolo, testo), stato, pagine.CSP_ACCESSO)


# --- strato esterno: header su tutto, errori propri, tetto alle richieste insieme
class Guscio:
    def __init__(self, app):
        self.app, self.vive = app, 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app.app(scope, receive, send) if scope["type"] == "lifespan" else None
        partita = False

        async def manda(m):
            nonlocal partita
            if m["type"] == "http.response.start":
                partita = True
                h = [x for x in m.get("headers", []) if x[0].lower() not in {k for k, _ in FISSI}]
                if not any(k.lower() == b"content-security-policy" for k, _ in h):
                    h.append((b"content-security-policy", CHIUSA.encode()))
                m = m | {"headers": h + FISSI}
            await send(m)
        self.vive += 1
        try:
            if self.vive > 100:
                await avviso(503, "Troppe richieste insieme", "Riprova fra poco.")(scope, receive, manda)
            else:
                await self.app(scope, receive, manda)
        except Exception:                                # nel registro va solo tipo e punto del codice: vedi avvisi.py
            log.error("errore", exc_info=True)
            if not partita:
                await avviso(500, "Qualcosa non ha funzionato", "Ricarica la pagina.")(scope, receive, manda)
        finally:
            self.vive -= 1


class Grande(Exception):
    pass


def biscotto(h, nome):
    """Il valore, solo se ce n'e' uno."""
    v = [x.strip().split("=", 1)[1] for r in h.get("cookie", []) for x in r.split(";") if x.strip().startswith(nome + "=")]
    return v[0] if len(v) == 1 else None


def di_casa(h):
    """Richiesta in http da questo computer: Safari li' rifiuta i cookie Secure. Al primo segno di un tunnel: no."""
    return (h.get("host", [""])[0].lower() in CASA and len(h["host"]) == 1
            and not any(k.startswith(("cf-", "x-forwarded-", "x-real-")) or k in ("cdn-loop", "forwarded", "via") for k in h))


def di_qui(nome):
    return nome.replace("__Host-", "casa-")


def validi(h, nome, controlla, casa):
    """Quello che dicono i cookie buoni con questo nome. In casa vale anche quello Secure: un browser che lo manda l'ha avuto da qui."""
    return [x for x in ([controlla(biscotto(h, di_qui(nome)), True)] if casa else []) + [controlla(biscotto(h, nome))] if x]


def scritto(nome, x, dura, casa):
    return f"{di_qui(nome) if casa else nome}={x}; Path=/; Max-Age={dura}; {'' if casa else 'Secure; '}HttpOnly; SameSite=Strict"


def limiti(via):
    """Quanto puo' pesare il modulo di questo indirizzo: byte, secondi per mandarlo, campi (quello dei testi del canale ne usa 8)."""
    return (400_000, 20, 1200) if via == "/scrivi/foglio" else (60_000 if via == "/scrivi/copione" else canale_web.tetto(via), 10, 16)


async def corpo(h, receive, massimo, attesa=10, campi=16):
    """Letto con un tetto, prima di qualunque calcolo."""
    n = h.get("content-length", ["0"])[0]
    if not re.fullmatch(r"\d{1,9}", n) or int(n) > massimo:
        raise Grande
    b = b""
    async with asyncio.timeout(attesa):
        while True:
            m = await receive()
            b += m.get("body", b"")
            if len(b) > massimo or m["type"] == "http.disconnect":      # chi stacca a meta' non fa calcolare niente
                raise Grande
            if not m.get("more_body"):
                break
    if h.get("content-type", [""])[0].split(";")[0].strip().lower() != "application/x-www-form-urlencoded":
        return {}
    try:
        return dict(parse_qsl(b.decode("latin-1"), keep_blank_values=True, max_num_fields=campi, errors="replace"))
    except ValueError:
        return {}


# --- strato interno: senza sessione si vede solo la porta
class Cancello:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        await (await self.decidi(scope, receive))(scope, receive, send)

    async def decidi(self, scope, receive):
        h, chi = chi_e(scope)
        via, posta = scope["path"], scope["method"] == "POST"
        casa = di_casa(h)
        scope["casa"] = casa and h.get("origin", []) in ([], ["http://" + h["host"][0].lower()])      # che cookie dare: col modulo arrivato da un indirizzo pubblico, quelli Secure
        tutte = scope["sessioni"] = validi(h, BISCOTTO, accesso.sessione, casa)
        s = tutte[0] if tutte else None
        if s and via != "/robots.txt":
            if not (file_ if via.startswith(("/f/", "/s/", "/c/")) else dentro).passa(s[0]):
                evento("troppe", chi)
                return avviso(429, "Troppe richieste", "Aspetta un minuto e ricarica.")
            scope["sessione"], scope["chi"], scope["modulo"] = s[0], chi, {}
            scope["gettone"] = s[1]
            if posta:
                if h.get("origin", []) not in [[x] for x in ORIGINI]:
                    evento("origine_negata", chi)
                    return avviso(403, "Richiesta rifiutata", "Non arriva da questa pagina.")
                try:
                    m = await corpo(h, receive, *limiti(via))
                except (Grande, TimeoutError):
                    evento("troppo_grande", chi)
                    return avviso(413, "Richiesta rifiutata", "È troppo grande o troppo lenta.")
                if via == "/accesso":                    # seconda scheda rimasta sulla porta: e' gia' dentro
                    return RedirectResponse("/", 303)
                if not hmac.compare_digest(m.get("gettone", "").encode("utf-8", "replace"), s[1].encode()):
                    evento("gettone_sbagliato", chi)
                    return avviso(403, "Pagina vecchia", "Torna indietro, ricarica e riprova.")
                scope["modulo"] = m
            return self.app
        if any(bloccati.get(k, 0) > time.monotonic() for k, _ in chi["freni"]):
            evento("bloccato", chi)
            return avviso(429, "Accesso fermo", "Troppi tentativi sbagliati. Riprova fra mezz'ora.")
        if not all(anonimi.passa(*k) for k in chi["freni"]):
            evento("troppe", chi)
            return avviso(429, "Troppe richieste", "Aspetta un minuto e ricarica.")
        if via == "/robots.txt":
            return Response("User-agent: *\nDisallow: /\n", media_type="text/plain")
        if not (posta and via == "/accesso"):
            if not NOTI.fullmatch(via) or scope["method"] not in ("GET", "HEAD", "POST"):
                evento("sonda", chi)
            return porta()
        return await self.entra(h, chi, receive, scope["casa"])

    async def entra(self, h, chi, receive, casa):
        if not all(tentativi.passa(*k) for k in chi["freni"]):
            evento("troppe", chi)
            return avviso(429, "Troppe richieste", "Aspetta un minuto e ricarica.")
        if h.get("origin", []) not in [[x] for x in ORIGINI]:
            evento("origine_negata", chi)
            return avviso(403, "Richiesta rifiutata", "Non arriva da questa pagina.")
        # chi da qui e' gia' entrato salta i freni che contano tutti insieme; restano i suoi, per IP e per dispositivo
        noto, ip = next(iter(validi(h, NOTO, accesso.dispositivo, casa)), None), chi["freni"][0][0]
        if noto and colpi.pieno(noto):
            noto = None
        if in_lettura.count(ip) >= 2 or len(in_lettura) >= 20 and not noto:      # moduli lenti: non devono occupare i posti di chi e' dentro
            evento("troppe", chi)
            return avviso(503, "Troppe richieste insieme", "Riprova fra poco.")
        in_lettura.append(ip)
        try:
            m = await corpo(h, receive, 2048, 3)
        except (Grande, TimeoutError):
            evento("troppo_grande", chi)
            return avviso(413, "Richiesta rifiutata", "È troppo grande o troppo lenta.")
        finally:
            in_lettura.remove(ip)
        if not noto and falliti.pieno("tutti") and not lento.passa("tutti"):
            evento("accessi_chiusi", chi)
            return avviso(429, "Accesso rallentato", "Troppi tentativi sbagliati nel mondo. Riprova fra un minuto.")
        c = await accesso.entra(m.get("utente", ""), m.get("password", ""), re.sub(r"\s", "", m.get("codice", ""))[:12], noto, casa)
        if c is False:
            evento("troppe", chi)
            return avviso(429, "Troppe richieste", "Aspetta un minuto e ricarica.")
        if c is None:
            falliti.segna("tutti")
            evento("login_fallito", chi)
            for k, volte in chi["freni"] + [(noto, 1)] * bool(noto):
                colpi.segna(k)
                if k != noto and colpi.pieno(k, volte):
                    if len(bloccati) > 20000:
                        bloccati.clear()
                    bloccati[k] = time.monotonic() + 1800
                    evento("blocco", chi, secondi=1800)
            return porta(401, "Nome, password o codice non giusti. Ogni codice vale una volta sola.")
        evento("accesso_riuscito", chi)
        r = RedirectResponse("/", 303)
        biscotti(r, c, casa)
        return r


def biscotti(r, c, casa):
    for nome, x, dura in (NOTO, c[1], DISPOSITIVO), (BISCOTTO, c[0], DURATA):
        r.headers.append("set-cookie", scritto(nome, x, dura, casa))


# --- coda
_visto = []                                              # il registro c'e' gia' stato: se adesso manca, forse e' solo un attimo


def registro():
    """Le azioni segnate dall'operaio. Su Windows un file appena sostituito per un attimo manca o non si apre: si riprova."""
    for n in range(3):
        try:
            d = leggi_json(ESITI / "registro.json", 8 << 20)
            voci = d["voci"] if d else []
            if d or not _visto:
                _visto[:] = [True] if d else []
                return voci
        except (Rotto, KeyError):
            voci = None                                  # non si sa cosa e' stato fatto: niente azioni
        n < 2 and time.sleep(.05)
    return voci


def in_coda():
    """Le richieste sul disco."""
    r = []
    for n in sorted(x.name for x in os.scandir(RICHIESTE) if x.name.endswith(".json") and RICHIESTA.fullmatch(x.name[:-5])):
        try:
            d = leggi_json(RICHIESTE / n, 2048)
        except Rotto:
            continue
        if d:
            r.append(d | {"id": n[:-5], "stato": "coda", "avanzamento": None, "testo": ""})
    return r


def titolo(x):
    """Di una richiesta ancora in fila: il nome interno non dice niente a chi legge."""
    chiave = x.get("oggetto") if isinstance(x.get("oggetto"), str) else ""
    if x.get("azione") in AZIONI:
        return vista().get(chiave, {}).get("titolo", "")
    try:
        e = canale_comune.canale() if canale_comune.OGGETTO.fullmatch(chiave) else None
    except Rotto:
        e = None
    return e["video"].get(chiave[:11], {}).get("titolo", "") if e else ""


def quadro():
    # prima la fila, poi il registro: l'operaio scrive nel registro e solo dopo toglie dalla fila, cosi' una richiesta non sparisce mai in mezzo
    coda = in_coda()
    voci = registro()
    prese = {v["id"] for v in voci or []}
    coda = [x | {"titolo": titolo(x)} for x in coda if x["id"] not in prese]
    b = battito(ESITI / "battito.json")
    vivo, montaggio, fila_ferma = bool(b), bool(b and b.get("montaggio") is True), bool(b and b.get("ferma") is True)
    collegato = not (b and b.get("collegato") is False)      # a operaio spento non si sa: si dice solo quello
    punti = comune.punti_usati(int(datetime.now(ZoneInfo("America/Los_Angeles")).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()))
    letti = comune.stati_veri()[0]
    try:
        numeri_ = (USCITE / "statistiche.json").stat().st_mtime_ns // 10 ** 9
    except OSError:
        numeri_ = 0
    lavori = coda + [v for v in voci or [] if v["stato"] == "in_corso"]
    return {"voci": voci or [], "leggibile": voci is not None, "lavori": lavori, "vivo": vivo, "montaggio": montaggio, "ferma": fila_ferma, "collegato": collegato, "punti": punti, "letti": letti,
            "firma": "-".join([f"{vivo:d}{montaggio:d}{fila_ferma:d}{collegato:d}", *(f"{v['id'][-6:]}{v['stato']}" for v in lavori + (voci or [])[-1:]), str(punti["tutti"]), str(int(letti)), str(numeri_)])}


def ferma(cosa, q):
    """Perche' una lettura da YouTube adesso non si puo' chiedere, o None."""
    if not q["leggibile"]:
        return "Non si legge il registro delle azioni: va guardato dal PC."
    if not q["collegato"]:
        return pagine.NON_COLLEGATO
    if any(x["azione"] == cosa for x in q["lavori"]):
        return "Sto già leggendo da YouTube."
    return presto(cosa, q["voci"]) if q["vivo"] else "L'operaio è spento: va riacceso dal PC."


def senza_telegram():
    """Cosa manca per mandare o togliere un post, o None. Se l'operaio non ha ancora scritto l'elenco non si blocca: controlla lui."""
    ai = collegamenti.quadro()
    if not ai["ora"] or ai["guasto"]:
        return None
    if not any(v["servizio"] == "telegram" for v in ai["collegamenti"]):
        return "Manca il bot di Telegram."
    return None if collegamenti.canale(ai)[0] else "Manca il canale Telegram: si scrive sul PC, nel file .env."


def perche_no(azione, e, q):
    if not q["leggibile"]:
        return "Non si legge il registro delle azioni: va guardato dal PC."
    if any(x["oggetto"] == e["chiave"] and (azione not in URGENTI or x["azione"] in URGENTI) for x in q["lavori"]):      # chi toglie non aspetta
        return "Aspetta che finisca l'azione in corso."
    fermabile = any(x["oggetto"] == e["chiave"] and x["azione"] in FERMABILI and x["stato"] == "coda" for x in q["lavori"])
    if azione == "annulla":                              # anche a operaio spento: quando si riaccende la legge per prima
        return None if fermabile else "Non c'è più niente in fila da annullare: è già partito o finito. Guarda com'è adesso il video."
    if fermabile and azione in ("via", "privato") and (no := blocco(azione, e)):
        return f"{no} Per fermare quello che è in fila usa «Annulla»."
    if not q["vivo"]:
        return "L'operaio è spento: va riacceso dal PC."
    return blocco(azione, e) or (pagine.NON_COLLEGATO if not q["collegato"] and azione in ("carica", "completa", "pubblica", "privato", "via") else None) or (senza_telegram() if azione in ("telegram", "togli") or azione == "via" and e["telegram"] else None) or ("Il montaggio è spento: va riacceso dal PC." if azione == "monta" and not q["montaggio"] else None)


# --- pagine
def mostra(req, corpo_, stato=200):
    n = secrets.token_urlsafe(18)
    csp = (f"default-src 'none'; script-src 'nonce-{n}'; style-src 'self'; img-src 'self'; media-src 'self'; font-src 'self'; connect-src 'self'; "
           "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
    return pagina(pagine.cornice(corpo_, n, req.scope["gettone"], req.scope.get("sezione") or req.scope["path"]), stato, csp)


_vista, _uno = {"ora": -99, "firma": "", "e": {}}, threading.Lock()


def vista(firma=None):
    """Elenco per guardare: rileggerlo ogni volta dal disco può essere lento. Si rifà a ogni azione e ogni 10 secondi."""
    with _uno:
        if time.monotonic() - _vista["ora"] > 10 or firma not in (None, _vista["firma"]):
            _vista.update(e=elementi(), ora=time.monotonic(), firma=firma or _vista["firma"])
        return _vista["e"]


def al_lavoro(e, q):
    """Mentre un'azione gira i file sono a metà: lo stato vero si dice alla fine."""
    return e | {"stato": "corso", "vero": e["stato"]} if any(x["oggetto"] == e["chiave"] and x["stato"] == "in_corso" for x in q["lavori"]) else e


def casa(req):
    q = quadro()
    return mostra(req, pagine.elenco({k: al_lavoro(e, q) for k, e in vista(q["firma"]).items()}, q, collegamenti.quadro(), req.scope["gettone"], ferma("stati", q)))


def lettura(req):
    """Rileggere da YouTube, a mano: non cambia niente, quindi nessuna conferma."""
    cosa = req.scope["modulo"].get("cosa", "")
    if cosa not in LETTURE:
        raise HTTPException(404)
    with una_coda:
        q = quadro()
        if no := ferma(cosa, q) or ("Ci sono già troppe azioni in fila." if len(q["lavori"]) >= 10 else None):
            return rifiuto(req, no, via="/progetti" if cosa == "stati" else "/numeri")
        in_fila(cosa, "", False)
    return RedirectResponse("/progetti" if cosa == "stati" else "/numeri", 303)


def in_fila(a, chiave, guardato):
    scrivi_json(RICHIESTE / f"{time.time_ns():019d}-{secrets.token_hex(8)}.json", {"azione": a, "oggetto": chiave, "quando": time.time(), "guardato": guardato}, 3)


def trova(chiave, tutti=None):
    """Per decidere si legge sempre dal disco; `tutti` = l'elenco per guardare."""
    e = (elementi() if tutti is None else tutti).get(chiave)
    if not e:
        raise HTTPException(404)
    return e


def video(req):
    q = quadro()
    e = al_lavoro(trova(req.path_params["chiave"], vista(q["firma"])), q)
    no = {a: perche_no(a, e, q) for a in AZIONI}
    return mostra(req, pagine.dettaglio(e, q, no, {a: ultimo_incerto(q["voci"], a, e["chiave"]) for a in AZIONI}, req.scope["gettone"], collegamenti.quadro().get("canale") or ""))


def rifiuto(req, testo, stato=409, via="/"):
    return mostra(req, pagine.avviso("Non si può fare adesso", testo, via), stato)


def azione(req):
    m = req.scope["modulo"]
    a = m.get("azione", "")
    e = trova(m.get("oggetto", ""))
    if a not in AZIONI:
        raise HTTPException(404)
    q = quadro()
    if no := perche_no(a, e, q):
        return rifiuto(req, no, via=f"/v/{e['chiave']}")
    dubbio = AZIONI[a][3] and ultimo_incerto(q["voci"], a, e["chiave"])
    if a in CONFERMA or dubbio:
        t = secrets.token_urlsafe(24)
        with una_coda:
            for k in [k for k, v in conferme.items() if v[3] < time.monotonic()] + list(conferme)[:-50]:
                conferme.pop(k, None)
            conferme[t] = req.scope["sessione"], a, e["chiave"], time.monotonic() + 300, e["titolo"], dubbio
        return RedirectResponse(f"/conferma/{t}", 303)   # un indirizzo che si puo' ricaricare: la conferma si consuma solo col bottone
    return accoda(req, a, e["chiave"], False)


def domanda(req):
    """La pagina della conferma. Vale solo per la sessione che l'ha chiesta, e finche' non si e' premuto."""
    with una_coda:
        c = conferme.get(req.path_params["t"])
    if not c or c[0] != req.scope["sessione"] or c[3] < time.monotonic():
        return rifiuto(req, "La conferma è già stata usata o è scaduta. Riparti dal video.", via=f"/v/{c[2]}" if c and c[0] == req.scope["sessione"] else "/progetti")
    e = trova(c[2])
    return mostra(req, pagine.conferma(c[1], e, req.path_params["t"], c[5], req.scope["gettone"], collegamenti.quadro().get("canale") or "", perche_no("togli", e, quadro())))


def conferma(req):
    m = req.scope["modulo"]
    with una_coda:
        c = conferme.pop(m.get("conferma", ""), None)    # vale una volta sola
    if not c or c[0] != req.scope["sessione"] or c[3] < time.monotonic():
        return rifiuto(req, "La conferma è già stata usata o è scaduta. Riparti dal video.", via="/progetti")
    via = f"/v/{c[2]}"
    if c[4] != trova(c[2])["titolo"]:
        return rifiuto(req, "Il titolo è cambiato mentre confermavi. Riparti dal video.", via=via)
    if c[5] and m.get("guardato") != "si":
        return rifiuto(req, "Prima va guardato com'è finita l'ultima volta, poi si spunta la casella.", via=via)
    return accoda(req, c[1], c[2], bool(c[5]))


def accoda(req, a, chiave, guardato):
    with una_coda:                                       # controllo e scrittura insieme: due clic, una richiesta
        q = quadro()
        no = perche_no(a, trova(chiave), q) or ("Ci sono già troppe azioni in fila." if len(q["lavori"]) >= (20 if a in URGENTI else 10) else None)
        if no:
            return rifiuto(req, no, via=f"/v/{chiave}")
        in_fila(a, chiave, guardato)
    return RedirectResponse(f"/v/{chiave}", 303)


def stato(req):
    q = quadro()
    return JSONResponse({"firma": q["firma"], "lavori": [{"id": v["id"], "avanzamento": v["avanzamento"]} for v in q["lavori"]], "ai": collegamenti.segni()})


def esci(req):
    for s, _ in req.scope["sessioni"]:                   # tutte quelle di questo browser: in casa possono essere due
        accesso.esci(s)
    r = RedirectResponse("/", 303)
    r.headers["set-cookie"] = scritto(BISCOTTO, "", 0, req.scope["casa"])
    return r


def statico(req):
    n = req.path_params["nome"]
    if n not in STATICI:
        raise HTTPException(404)
    return Response(STATICI[n], media_type=TIPO[Path(n).suffix])


def file(req):
    """Solo video e copertina di un video dell'elenco. L'indirizzo sceglie una voce, mai un percorso."""
    e = trova(req.path_params["chiave"], vista())
    cosa = req.path_params["cosa"]
    p = e[cosa] if cosa in ("video", "copertina") else None
    if not p:
        raise HTTPException(404)
    try:
        fd = comune.apri(p)
    except OSError:
        raise HTTPException(404)
    f = os.fdopen(fd, "rb")
    n = os.fstat(fd).st_size
    da, a, stato_ = 0, n - 1, 200
    if r := req.headers.get("range"):
        m = re.fullmatch(r"bytes=(\d{0,15})-(\d{0,15})", r.strip())
        if m and (m[1] or m[2]):                         # un pezzo solo; altre forme: file intero
            da, a = (int(m[1]), min(int(m[2] or n), n - 1)) if m[1] else (max(0, n - int(m[2])), n - 1)
            if da > a:
                f.close()
                return Response(status_code=416, headers={"content-range": f"bytes */{n}"})
            stato_ = 206

    def pezzi():
        with f:
            f.seek(da)
            resta = a - da + 1
            while resta > 0 and (b := f.read(min(resta, 1 << 18))):
                resta -= len(b)
                yield b
    h = {"accept-ranges": "bytes", "content-length": str(max(0, a - da + 1))} | ({"content-range": f"bytes {da}-{a}/{n}"} if stato_ == 206 else {})
    if req.method == "HEAD":
        f.close()
        return Response(status_code=stato_, headers=h, media_type="video/mp4" if cosa == "video" else "image/jpeg")
    return StreamingResponse(pezzi(), stato_, h, "video/mp4" if cosa == "video" else "image/jpeg")


def errore(req, e):
    t = {404: ("Pagina inesistente", "Qui non c'è niente."), 405: ("Richiesta rifiutata", "Questo indirizzo non si usa così.")}
    return mostra(req, pagine.avviso(*t.get(e.status_code, ("Richiesta rifiutata", "Non è valida."))), e.status_code)


stelle = Starlette(routes=[
    *canale_web.rotte(sys.modules[__name__]), Route("/progetti", casa), Route("/v/{chiave}", video), Route("/f/{chiave}/{cosa}", file), Route("/s/{nome}", statico), Route("/stato.json", stato),
    Route("/azione", azione, methods=["POST"]), Route("/conferma/{t}", domanda, methods=["GET"]), Route("/conferma", conferma, methods=["POST"]), Route("/lettura", lettura, methods=["POST"]), *numeri.rotte(mostra=mostra, quadro=quadro, ferma=ferma), *aiuto.rotte(mostra=mostra),
    Route("/esci", esci, methods=["POST"]),
    *account.rotte(mostra=mostra, accesso=accesso, tentativi=tentativi, colpi=colpi, biscotti=biscotti), *collegamenti.rotte(mostra=mostra, rifiuto=rifiuto, testi=scrivi.testi),
    *scrivi.rotte(mostra=mostra, rifiuto=rifiuto, dimentica=lambda: _vista.update(ora=-99))],
    exception_handlers={HTTPException: errore, Exception: lambda req, e: avviso(500, "Qualcosa non ha funzionato", "Ricarica la pagina.")})
stelle.router.redirect_slashes = False
app = Guscio(Cancello(stelle))

if __name__ == "__main__":
    import uvicorn
    prepara("pannello")
    apri_registro()
    uvicorn.run(app, log_config=None, host=os.environ.get("ASCOLTA", "0.0.0.0"), port=8000, server_header=False, date_header=False, access_log=False, log_level="warning",
                proxy_headers=False, ws="none", http=protocollo(), timeout_keep_alive=15, timeout_graceful_shutdown=5)
