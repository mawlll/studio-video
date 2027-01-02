"""Indirizzi del canale. La pagina guarda i file e lascia richieste: non parla con YouTube e non ha segreti."""
import functools, re, secrets, time, unicodedata
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse, Response
from starlette.routing import Route
import canale_comune as cc
import canale_pagine as cp
from canale_comune import CHIESTE, COPIA, DESCRIZIONE, LINGUE, OGGETTO, PESO, TITOLO, TUTTO
import collegamenti
from comune import IDVIDEO, RICHIESTA, RICHIESTE, Rotto, scrivi_json
from sicurezza import Finestra

GRANDE = 200_000                                         # corpo del modulo coi testi: 5000 caratteri possono pesare 60 KB
PER_PAGINA, IN_ATTESA = 24, 5
VIE = re.compile(r"/(progetti|playlist(/[^/]+)?|aggiorna|canale/[^/]+(/[^/]+)?|c/[^/]+)")
anteprime, anteprime_ora, letture = Finestra(12, 60), Finestra(120, 3600), Finestra(6, 3600)
w = None                                                 # il modulo web, messo da rotte()


def tetto(via):
    return GRANDE if re.fullmatch(r"/canale/[A-Za-z0-9_-]{11}/anteprima", via) else 4096


def elenco():
    try:
        return cc.canale()
    except Rotto:
        return None


class SenzaElenco(Exception):
    """L'elenco manca o non si legge: la pagina lo dice, non «inesistente»."""


def o_lo_dice(f):
    @functools.wraps(f)
    def g(req):
        try:
            return f(req)
        except SenzaElenco:
            return w.mostra(req, w.pagine.avviso(*MANCA), 503)
    return g


MANCA = "L'elenco del canale non si legge", "Torna all'inizio e rifallo con «Aggiorna il canale», poi riprova."


def salvo(req, e, i, m, rimanda, guaio=""):
    """La scheda di questo video non si puo' fare, ma i testi scritti si': nella pagina, da copiare o da rimandare."""
    titolo, testo = MANCA if not e else ("Questo video non è più nell'elenco", "Nell'ultimo elenco letto da YouTube questo video non c'è.")
    testi = {k: ", ".join(m[k]) if isinstance(m[k], list) else m[k] for k in m}
    return w.mostra(req, cp.salvagente(i, testi, req.scope["gettone"], titolo, f"{guaio} {testo}".strip() + " Quello che hai scritto è qui sotto.", rimanda), 404 if e else 503)


def trova(req):
    e = elenco()
    if not e and IDVIDEO.fullmatch(req.path_params["i"]):
        raise SenzaElenco
    v = e and e["video"].get(req.path_params["i"])
    if not v:
        raise HTTPException(404)
    return e, v


# ---- guardare

def _piatto(x):
    return "".join(c for c in unicodedata.normalize("NFKD", x).casefold() if not unicodedata.combining(c))


def filtri(p, e):
    """Solo valori di un elenco chiuso; quello che non torna vale come non messo."""
    uno = lambda k, ammessi: p.get(k) if p.get(k) in ammessi else ""
    n = p.get("pagina", "")
    return {"cerca": re.sub(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]", " ", p.get("cerca", ""))[:80].strip(), "stato": uno("stato", cp.STATI_P), "playlist": uno("playlist", {"nessuna", *e["playlist"]}),
            "durata": uno("durata", cp.DURATE), "ordine": uno("ordine", cp.ORDINI) or "recenti", "pagina": int(n) if re.fullmatch(r"[1-9][0-9]{0,2}", n) else 1}


def scegli(e, f):
    parole = _piatto(f["cerca"]).split()
    r = [v for v in e["video"].values() if (not f["stato"] or v["stato"] == f["stato"])
         and (not f["playlist"] or (not v["playlist"] if f["playlist"] == "nessuna" else f["playlist"] in v["playlist"]))
         and (not f["durata"] or v["secondi"] is not None and (v["secondi"] <= 180) == (f["durata"] == "corti"))]
    if parole:
        r = [v for v in r if (x := _piatto("\n".join([v["titolo"], *v["tag"], v["descrizione"]]))) and all(q in x for q in parole)]
    if f["ordine"] in ("visite", "poche"):
        return sorted(r, key=lambda v: v["visite"] or 0, reverse=f["ordine"] == "visite")
    return sorted(r, key=lambda v: v["data"] or "", reverse=f["ordine"] == "recenti")


def casa(req):
    q, rotto = w.quadro(), False
    try:
        e = cc.canale()
    except Rotto:
        e, rotto = None, True
    if not e:
        return w.mostra(req, cp.casa(None, q, collegamenti.quadro(), req.scope["gettone"], None, [], [], 0, rotto))
    f = filtri(req.query_params, e)
    r = scegli(e, f)
    pagine = max(1, -(-len(r) // PER_PAGINA))
    f["pagina"] = min(f["pagina"], pagine)
    da = (f["pagina"] - 1) * PER_PAGINA
    return w.mostra(req, cp.casa(e, q, collegamenti.quadro(), req.scope["gettone"], f, r, r[da:da + PER_PAGINA], pagine, progetti=w.vista().values()))


def playlist(req):
    e = elenco()
    k = req.path_params.get("p")
    if not e:
        raise SenzaElenco
    if k and k not in e["playlist"]:
        raise HTTPException(404)
    return w.mostra(req, cp.playlist(e, e["playlist"][k], w.quadro(), collegamenti.quadro(), w.vista().values()) if k else cp.playlist_tutte(e, w.quadro()))


def copertina(req):
    try:
        trova(req)
    except SenzaElenco:
        raise HTTPException(404)
    p = cc.copertina(req.path_params["i"])
    try:
        b = p.read_bytes() if p and p.stat().st_size <= 4 << 20 else b""
    except OSError:
        b = b""
    if not b.startswith(b"\xff\xd8"):
        raise HTTPException(404)
    return Response(b, media_type="image/jpeg")


def _valori(base, sopra=None):
    """I campi del modulo: i testi di partenza, con sopra quelli scritti."""
    s = sopra or {}
    return {"titolo": s.get("titolo", base["titolo"]), "descrizione": s.get("descrizione", base["descrizione"]), "tag": s["tag"] if isinstance(s.get("tag"), str) else ", ".join(s.get("tag", base["tag"])), "lingua_audio": s.get("lingua_audio", "")}


def scheda(req, e, v, stato=200, base=None, valori=None, **k):
    legati = [x for x in w.vista().values() if x["id"] == v["id"]]
    return w.mostra(req, cp.video(v, e, w.quadro(), req.scope["gettone"], base or v, valori or _valori(base or v), cc.storia(v["id"]), legati, cc.ha_post(v["id"]), **k), stato)


def con_testo(req, e, v, p, **k):
    """La scheda col testo di un'anteprima rimesso nel modulo. Se i testi veri sono cambiati, accanto si vedono quelli di adesso."""
    m = p.get("modifica") or {}
    a = cc.adesso_di(p)
    if a and a["impronta"] != v["impronta"]:
        return scheda(req, e, v, base=a, valori=_valori(a, m), da=p["id"], rimesso=True, adesso=a, **k)
    base = cc.base_di(v, m.get("impronta"), p.get("da", ""))
    if base:
        return scheda(req, e, v, base=base, valori=_valori(base, m), da=p.get("da", "") if base is not v else "", rimesso=True, **k)
    return scheda(req, e, v, valori=_valori(v, m), rimesso=True, adesso=v, **k)      # nel modulo solo i campi scritti, il resto e' quello di adesso


def video(req):
    n = req.query_params.get("testo", "")
    p = cc.anteprima(req.path_params["i"], n) if RICHIESTA.fullmatch(n) else None
    try:
        e, v = trova(req)
    except (SenzaElenco, HTTPException):
        if p and p["azione"] == "modifica":
            return salvo(req, elenco(), p["video"], p["modifica"], False)
        raise
    if p and p["azione"] == "modifica":
        return con_testo(req, e, v, p)
    return scheda(req, e, v)


def _voce(oggetto, q):
    """La modifica confermata: in fila, in corso o finita. Una rifiutata lascia il posto a una conferma nuova."""
    v = [x for x in q["lavori"] + q["voci"] if x["oggetto"] == oggetto]
    return next((x for x in v if x["stato"] != "rifiutata"), v[-1] if v else None)


def operazione(req):
    """Un indirizzo solo per tutta la strada: attesa, anteprima, conferma, esito. Si regge sul file dell'anteprima: l'elenco puo' mancare."""
    i, n, q, e = req.path_params["i"], req.path_params["n"], w.quadro(), elenco()
    if not IDVIDEO.fullmatch(i) or not RICHIESTA.fullmatch(n):
        raise HTTPException(404)
    p, v = cc.anteprima(i, n), e and e["video"].get(i)
    intera, v = bool(v), v or {"id": i, "titolo": str(p and p["risposta"].get("titolo_ora") or "Questo video"), "copertina": False}
    if not p:
        if n not in cc.in_attesa() and not (p := cc.anteprima(i, n)):       # la risposta puo' essere arrivata adesso
            return w.mostra(req, w.pagine.avviso("Anteprima finita", "Questa anteprima non c'è più: riparti dal video."), 404)
        if not p:
            eta = time.time() - int(n[:19]) / 1e9
            r = w.mostra(req, cp.attesa(v, eta > 60, q))
            r.headers["refresh"] = "2" if eta < 60 else "10"
            return r
    x = _voce(f"{i}/{n}", q)
    if x:
        if x["stato"] == "errore" and p["azione"] == "modifica" and not intera:
            return salvo(req, e, i, p["modifica"], False, "Non è cambiato niente su YouTube. " + cp.bello(x["testo"]))
        if x["stato"] == "errore" and p["azione"] == "modifica":
            return con_testo(req, e, v, p, errore=cp.bello(x["testo"]) + (" Qui sotto c'è quello che avevi scritto, con accanto i testi di adesso." if x.get("tipo") == "cambiato" else " Quello che hai scritto è qui sotto."),
                             titolo_errore="Non è cambiato niente su YouTube")
        r = w.mostra(req, cp.esito(v, p, x, q))
        if x["stato"] in ("coda", "in_corso"):
            r.headers["refresh"] = "3"
        return r
    r = p["risposta"]
    if r.get("ok") is not True:
        testo = cp.bello(str(r.get("errore") or "Non riuscito."))
        if not intera:
            return salvo(req, e, i, p["modifica"], False, testo) if p["azione"] == "modifica" else w.rifiuto(req, testo)
        if r.get("tipo") == "cambiato":
            testo = "Nel frattempo i testi di questo video sono cambiati su YouTube. Non ho scritto niente. Qui sotto c'è quello che avevi scritto, con accanto i testi di adesso: controlla e rifai l'anteprima."
        if p["azione"] == "modifica":
            return con_testo(req, e, v, p, errore=testo, titolo_errore="L'anteprima non è riuscita")
        return scheda(req, e, v, errore=testo, titolo_errore="Non si può rimettere com'era")
    return w.mostra(req, cp.anteprima(v, p, q, _perche_no(q) or cc.blocco(p, q["voci"]), req.scope["gettone"]))


# ---- chiedere

def _perche_no(q):
    return ("Non si legge il registro delle azioni: va guardato dal PC." if not q["leggibile"] else "L'operaio è spento: va riacceso dal PC." if not q["vivo"] else
            None if q["collegato"] else "Il canale non è collegato.")


def _numero():
    return f"{time.time_ns():019d}-{secrets.token_hex(8)}"


def chiedi(req):
    """Il modulo coi testi, o «Rimetti com'era»: nasce una richiesta d'anteprima. Qualunque cosa vada storta, il testo torna nel modulo, o almeno nella pagina."""
    m, q, i = req.scope["modulo"], w.quadro(), req.path_params["i"]
    try:
        e, v = trova(req)
    except (SenzaElenco, HTTPException):
        if "copia" in m or not IDVIDEO.fullmatch(i):
            raise
        return salvo(req, elenco(), i, {k: m.get(k, "") for k in ("titolo", "descrizione", "tag", "impronta", "da", "base", "lingua_audio")}, True)
    if "copia" in m:
        if not COPIA.fullmatch(m["copia"]) or m["copia"] not in {c["ora"] for c in cc.storia(v["id"])}:
            raise HTTPException(404)
        d, no = {"azione": "ripristina", "video": v["id"], "quando": time.time(), "copia": m["copia"]}, lambda testo, stato: scheda(req, e, v, stato, errore=testo, titolo_errore="Non si può fare adesso")
    else:
        da = m.get("da", "") if RICHIESTA.fullmatch(m.get("da", "")) else ""
        scritti = {k: m.get(k, "") for k in ("titolo", "descrizione", "tag")} | {"lingua_audio": m["lingua_audio"] if m.get("lingua_audio") in LINGUE else ""}
        base = cc.base_di(v, m.get("impronta"), da)
        if not base:                                     # la pagina era aperta da prima: i campi mai toccati prendono i testi di adesso
            if re.fullmatch(r"[0-9a-f]{12}(\.[0-9a-f]{12}){2}", m.get("base", "")):
                miei = cc.segni({"titolo": scritti["titolo"], "descrizione": scritti["descrizione"], "tag": cc.elenco_tag(scritti["tag"])})
                scritti = _valori(v, {k: scritti[k] for k, a, b in zip(("titolo", "descrizione", "tag"), miei.split("."), m["base"].split(".")) if a != b} | {"lingua_audio": scritti["lingua_audio"]})
            return scheda(req, e, v, 409, valori=scritti, rimesso=True, adesso=v, titolo_errore="I testi sono cambiati",
                          errore="Da quando hai aperto la pagina i testi di questo video sono cambiati. Quello che hai scritto è qui sotto, con accanto i testi di adesso dove sono diversi. Controlla e rifai l'anteprima.")
        no = lambda testo, stato, titolo="Non si può fare adesso": scheda(req, e, v, stato, base=base, valori=scritti, da=da, rimesso=True, errore=testo, titolo_errore=titolo)
        tag = cc.elenco_tag(scritti["tag"])
        cambi = {k: cc.normale(scritti[k]) for k in ("titolo", "descrizione") if cc.normale(scritti[k]) != cc.normale(base[k])}
        if sorted(tag) != sorted(map(cc.normale, base["tag"])):
            cambi["tag"] = tag
        if scritti["lingua_audio"] and scritti["lingua_audio"] != base.get("lingua_audio"):
            cambi["lingua_audio"] = scritti["lingua_audio"]
        if not cambi:
            return no("I testi nel modulo sono uguali a quelli che ci sono già su YouTube.", 409, "Non hai cambiato niente")
        for k, massimo in (("titolo", TITOLO), ("descrizione", DESCRIZIONE)):      # senza spendere un punto; il resto lo controlla app/canale.py
            if len(cambi.get(k, "")) > massimo:
                return no(f"{cp.CAMPI[k]}: {cp.mila(len(cambi[k]))} caratteri, il massimo è {cp.mila(massimo)}. Togline {cp.mila(len(cambi[k]) - massimo)}.", 409, "È troppo lungo")
        if (n := cc.conto_tag(list(dict.fromkeys(cambi.get("tag", []))))) > cc.TAG:
            return no(f"Tag: {cp.mila(n)} caratteri in tutto, il massimo è {cc.TAG}. Contano anche le virgole, e due in più per ogni tag con spazi.", 409, "È troppo lungo")
        d = {"azione": "modifica", "video": v["id"], "quando": time.time(), "modifica": cambi | {"impronta": base["impronta"]}} | ({"da": da} if base is not v else {})
        if cc.pesa(d) > PESO:
            return no("Il testo pesa troppo.", 413, "È troppo lungo")
    if x := _perche_no(q):
        return no(x, 409)
    s = req.scope["sessione"]
    if anteprime.pieno(s) or anteprime_ora.pieno(s):
        return no("Troppe anteprime in poco tempo. Aspetta un minuto e riprova.", 429)
    with w.una_coda:
        if len(cc.in_attesa()) >= IN_ATTESA:
            return no("Ci sono già altre anteprime in attesa. Riprova fra poco.", 429)
        n = _numero()
        try:
            CHIESTE.mkdir(exist_ok=True)
            with cc.aperta(CHIESTE) as qui:
                scrivi_json(qui / f"{n}.json", d, 3)
        except OSError:
            return no("Non riesco a salvare la richiesta sul PC. Riprova fra poco.", 503)
    anteprime.segna(s); anteprime_ora.segna(s)
    return RedirectResponse(f"/canale/{v['id']}/{n}", 303)


def _in_fila(azione, oggetto, no):
    """Controllo e scrittura insieme: due clic, una richiesta. `no(q)`: perche' non si puo', o None."""
    with w.una_coda:
        q = w.quadro()
        if any(x["oggetto"] == oggetto for x in q["lavori"]):
            return None                                  # c'e' gia': si va a guardarla
        x = _perche_no(q) or no(q) or ("Ci sono già troppe azioni in fila." if len(q["lavori"]) >= 10 else None)
        if not x:
            scrivi_json(RICHIESTE / f"{_numero()}.json", {"azione": azione, "oggetto": oggetto, "quando": time.time(), "guardato": False}, 3)
        return x


def conferma(req):
    """Parte quello che c'e' nell'anteprima, che la pagina non puo' riscrivere."""
    i, n = req.path_params["i"], req.path_params["n"]
    p = cc.anteprima(i, n) if OGGETTO.fullmatch(f"{i}/{n}") else None
    if not p:
        raise HTTPException(404)
    q = w.quadro()
    fatta = _voce(f"{i}/{n}", q)
    if not (fatta and fatta["stato"] != "rifiutata"):    # secondo clic: si va a vedere com'e' finita
        if x := _in_fila("canale_" + p["azione"], f"{i}/{n}", lambda q: cc.blocco(p, q["voci"])):
            return w.mostra(req, cp.non_partita(p, x), 409)
    return RedirectResponse(f"/canale/{i}/{n}", 303)


def aggiorna(req):
    if x := _in_fila("canale_aggiorna", TUTTO, lambda q: None if letture.passa(req.scope["sessione"]) else "Il canale è già stato riletto tante volte in quest'ora. Riprova più tardi."):
        return w.rifiuto(req, x)
    return RedirectResponse("/", 303)


def rotte(modulo):
    global w
    w = modulo
    return [Route("/", casa), Route("/playlist", o_lo_dice(playlist)), Route("/playlist/{p}", o_lo_dice(playlist)), Route("/c/{i}", copertina), Route("/aggiorna", aggiorna, methods=["POST"]),
            Route("/canale/{i}", o_lo_dice(video)), Route("/canale/{i}/anteprima", o_lo_dice(chiedi), methods=["POST"]), Route("/canale/{i}/{n}", operazione), Route("/canale/{i}/{n}", conferma, methods=["POST"])]
