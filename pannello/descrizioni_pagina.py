"""Pagina «Descrizioni»: i blocchi di testo (affiliazioni, sponsor) che vanno nei video. La pagina scrive solo le impostazioni e l'elenco confermato;
su YouTube scrive l'operaio (app/canale.py «blocchi»)."""
import hashlib, json, secrets, time
from datetime import datetime
from html import escape as t
from zoneinfo import ZoneInfo
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse
from starlette.routing import Route
import canale_comune as cc
import comune, descrizioni, pagine, tiktok_testo
from comune import RICHIESTE, USCITE, Rotto, scrivi_json

PER_VIDEO, PER_VOLTA = 51, 150                          # una lettura e una modifica; video per conferma
ESEMPIO = "Qui va la descrizione del video.\n\nImmagini:\ni crediti, quando ci sono"
NOMI = {"youtube": "YouTube", "telegram": "Telegram", "tiktok": "TikTok", "instagram": "Instagram"}
VUOTE = "Gli indirizzi con ? = & restano come li scrivi; gli a capo e le righe vuote anche."
w = None


def salvate():
    """(impostazioni, None) oppure (vuote, perche' non si leggono)."""
    try:
        return descrizioni.leggi(), None
    except descrizioni.Storto as e:
        return descrizioni.vuoto(), str(e)


def scrivi(cfg):
    cfg = descrizioni.controlla(cfg)
    if len(json.dumps(cfg, ensure_ascii=False).encode()) > descrizioni.PESO:
        raise descrizioni.Storto("Troppa roba da salvare: togli qualche blocco.")
    descrizioni.FILE.parent.mkdir(parents=True, exist_ok=True)
    scrivi_json(descrizioni.FILE, cfg, 3)


def chiavi_di(chiave, tutti):
    """(nome del progetto o del brano, id di YouTube) di questo video, da uno dei due. None = non c'e'."""
    if e := tutti.get(chiave):
        return chiave, e["id"]
    if not descrizioni.VIDEO.fullmatch(chiave):
        return None
    nome = next((k for k, e in tutti.items() if e["id"] == chiave), None)
    try:
        c = cc.canale()
    except Rotto:
        c = None
    return (nome, chiave) if nome or c and chiave in c["video"] else None


def titolo_di(chiavi, tutti):
    nome, i = chiavi
    if nome:
        return tutti[nome]["titolo"]
    return cc.canale()["video"][i]["titolo"]


# ---- cosa dire prima di mandare ----
def troppo(azione, e):
    """Perche' con i blocchi questa azione non puo' riuscire, o None: si dice prima di premere."""
    cfg, guasto = salvate()
    if azione not in ("carica", "telegram") and not (azione == "tutto" and not e["id"]):
        return None
    if guasto:
        return guasto
    chiavi = (e["chiave"], e["id"])
    if azione == "telegram":
        try:
            descrizioni.post_telegram(e["titolo"], e["descrizione"], *descrizioni.parti(cfg, "telegram", chiavi))
        except descrizioni.Storto as x:
            return f"{str(x)[:1].upper()}{str(x)[1:]}."
        return None
    prima, dopo = descrizioni.parti(cfg, "youtube", chiavi)
    no = (prima or dopo) and descrizioni.troppo_youtube(descrizioni.componi(e["descrizione"], prima, dopo))
    return f"{no[:1].upper()}{no[1:]}." if no else None


def su_youtube(e):
    """La descrizione come andrebbe su YouTube adesso, e se ha blocchi."""
    cfg = salvate()[0]
    prima, dopo = descrizioni.parti(cfg, "youtube", (e["chiave"], e["id"]))
    return descrizioni.componi(e["descrizione"], prima, dopo), bool(prima or dopo)


# ---- anteprima ----
def anteprima(cfg, titolo, base, chiavi=()):
    """Il risultato nei tre posti, coi conti. Se non ci sta, si dice qui."""
    r = ""
    for dove, nome in NOMI.items():
        prima, dopo = descrizioni.parti(cfg, dove, chiavi)
        no = conto = ""
        if dove == "youtube":
            testo = descrizioni.componi(base, prima, dopo)
            n = len(testo.encode("utf-8", "replace"))
            conto, no = f"{pagine.mila(n)} di {pagine.mila(descrizioni.YOUTUBE_BYTE)} byte", descrizioni.troppo_youtube(testo) or ""
        elif dove == "telegram":
            try:
                testo = descrizioni.post_telegram(titolo, base, prima, dopo)
                conto = f"{pagine.mila(descrizioni.lungo(testo))} di {pagine.mila(descrizioni.TELEGRAM)} caratteri"
            except descrizioni.Storto as x:
                testo, no = "", str(x)
        else:
            if not prima and not dopo:
                r += f"<h3>{nome}</h3><p class='nota'>Nessun blocco va su {nome}: il testo resta quello di sempre.</p>"
                continue
            try:
                d = {"titolo": titolo, "descrizione": base, "tag": [], "lingua": "it"}
                testo = tiktok_testo.testo(d | {"blocchi": (prima, dopo), "rete": nome})
                conto = f"{pagine.mila(descrizioni.lungo(testo))} di 2.200 caratteri"
                if "…" in testo and "…" not in tiktok_testo.testo(d):
                    no = "per far stare i blocchi si accorcia la descrizione del video"
            except tiktok_testo.Storto as x:
                testo, no = "", comune.accenti(str(x))
        r += (f"<h3>{nome}</h3>" + (f"<div class='foglio'>{t(testo)}</div>" if testo else "") + (f"<p class='nota'>{conto}</p>" if conto else "")
              + (f"<p class='allarme'>Attenzione: {t(no)}.</p>" if no else ""))
    return r


# ---- la pagina ----
def _casella(nome, testo, si, piccolo=""):
    return f"<label class='casella'><input type='checkbox' name='{nome}' value='si'{' checked' if si else ''}><span>{testo}{f'<small>{piccolo}</small>' if piccolo else ''}</span></label>"


def _blocco(b, gettone, nuovo=False):
    posti = "".join(f"<option value='{v}'{' selected' if b['posto'] == v else ''}>{n}</option>" for v, n in (("prima", "Prima della descrizione"), ("dopo", "Dopo la descrizione")))
    return f"""<form method="post" action="/descrizioni" class="modulo blocco"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="id" value="{t(b['id'])}">
<label>Nome (lo vedi solo tu)<input name="nome" maxlength="{descrizioni.NOME_MAX}" value="{t(b['nome'])}" required></label>
<label>Testo<textarea name="testo" rows="{4 if nuovo else 9}" maxlength="{descrizioni.TESTO_MAX}" required>
{t(b['testo'])}</textarea></label>
<label>Dove sta<select name="posto">{posti}</select></label>
{_casella("acceso", "Acceso", b["acceso"])}
{_casella("d_youtube", "YouTube", "youtube" in b["dove"])}{_casella("d_telegram", "Telegram", "telegram" in b["dove"])}{_casella("d_tiktok", "TikTok", "tiktok" in b["dove"], "Su TikTok i link non si aprono.")}{_casella("d_instagram", "Instagram", "instagram" in b["dove"], "Su Instagram i link nella didascalia non si aprono.")}
<div class="bottoni"><button name="fai" value="salva">{"Aggiungi" if nuovo else "Salva"}</button>{"" if nuovo else '<button class="piano" name="fai" value="togli" formnovalidate>Togli il blocco</button>'}</div></form>"""


def _proposta(cfg):
    """La riga da far vedere gia' scritta: quella salvata, o quella proposta se c'e' un link che nessun testo dichiara."""
    if cfg["trasparenza"] is not None:
        return cfg["trasparenza"]
    return next((r for d in descrizioni.DOVE if (r := descrizioni.riga(cfg, descrizioni.attivi(cfg, d)))), "")


def _scelte(tutti, scelto):
    voci = {k: e["titolo"] for k, e in tutti.items() if not e["problema"]}
    try:
        c = cc.canale()
    except Rotto:
        c = None
    gia = {e["id"] for e in tutti.values() if e["id"]}
    voci |= {i: v["titolo"] for i, v in (c or {"video": {}})["video"].items() if i not in gia}
    return "".join(f"<option value='{t(k)}'{' selected' if k == scelto else ''}>{t(n)}</option>" for k, n in voci.items())


def pagina(req, stato=200, errore="", bozza=None):
    cfg, guasto = salvate()
    g, q, tutti = req.scope["gettone"], w.quadro(), w.vista()
    req.scope["sezione"] = "/descrizioni"
    errore = errore or guasto or ""
    detto = f"<p class='allarme' role='alert'>{t(errore)}</p>" if errore else "<p class='bene'>Salvato.</p>" if req.query_params.get("fatto") == "1" else ""
    lavori = [x for x in q["lavori"] if x["azione"] == "canale_blocchi"]
    ultimi = lavori or [v for v in q["voci"] if v["azione"] == "canale_blocchi"][-1:]
    vivo = f'<div data-firma="{t(q["firma"])}" data-vivo></div>' if lavori else ""
    stato_ = f'<section id="lavori"><h2>Aggiornamento dei video già caricati</h2><ul class="lavori">{"".join(pagine.lavoro(v, False) for v in ultimi)}</ul></section>' if ultimi else ""
    if guasto:
        return w.mostra(req, f"<h1>Descrizioni</h1>{detto}<p>Finché il file non torna non si carica e non si manda niente.</p><form method='post' action='/descrizioni'>"
                             f"<input type='hidden' name='gettone' value='{g}'>{_casella('sicuro', 'Cancella tutti i blocchi salvati e ricomincia', False)}"
                             "<div class='bottoni'><button name='fai' value='azzera'>Ricomincia</button></div></form>", 409 if stato == 200 else stato)
    blocchi = "".join(f"<section><h2>{t(b['nome'])}{'' if b['acceso'] else ' (spento)'}</h2>{_blocco(b, g)}</section>" for b in cfg["blocchi"])
    nuovo = bozza or {"id": "", "nome": "", "testo": "", "acceso": True, "posto": "dopo", "dove": ["youtube"]}
    if len(cfg["blocchi"]) < descrizioni.BLOCCHI:
        blocchi += f"<section id='nuovo'><h2>Aggiungi un blocco</h2><p class='nota'>Per esempio affiliazioni o sponsor. {VUOTE}</p>{_blocco(nuovo, g, True)}</section>"
    proposta = _proposta(cfg)
    generali = f"""<section><h2>Trasparenza</h2><form method="post" action="/descrizioni" class="modulo"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="proposta" value="{t(proposta)}">
<label>Riga che apre i blocchi<input name="trasparenza" maxlength="{descrizioni.RIGA_MAX}" value="{t(proposta)}"></label>
<p class="nota">Proposta quando c'è un link e nessun testo lo dichiara già. Lasciala vuota se la dicitura è nel testo del blocco.</p>
{_casella("promo", "Promozione a pagamento", cfg["promo"], "Al caricamento YouTube riceve la sua dichiarazione ufficiale e lo scrive sul video.")}
<div class="bottoni"><button name="fai" value="generali">Salva</button></div></form></section>"""
    scelto = req.query_params.get("video", "")
    chiavi = chiavi_di(scelto, tutti) if scelto else None
    base, titolo = ESEMPIO, "Titolo del video"
    if chiavi:
        nome, i = chiavi
        titolo = titolo_di(chiavi, tutti)
        base = tutti[nome]["descrizione"] if nome else cc.canale()["video"][i]["descrizione"]
        cosa = f"<p><a href='/descrizioni/video/{t(scelto)}'>Scegli i blocchi di questo video</a></p>"
    else:
        cosa = ""
    vista_ = f"""<section id="anteprima"><h2>Anteprima</h2><form method="get" action="/descrizioni"><label>Video<select name="video"><option value="">Un esempio</option>{_scelte(tutti, scelto)}</select></label>
<div class="bottoni"><button class="piano">Guarda</button></div></form>{cosa}{anteprima(cfg, titolo, base, chiavi or ())}</section>"""
    gia = """<section><h2>Video già caricati</h2><p>Salvare qui vale per i video che caricherai da adesso. Quelli già su YouTube cambiano solo se lo chiedi: prima vedi l'elenco e quanto costa.</p>
<p><a href="/descrizioni/aggiorna">Aggiorna i video già caricati</a></p></section>"""
    return w.mostra(req, f"{vivo}<h1>Descrizioni</h1>{detto}<p>Testi che vanno su tutti i video, prima o dopo la descrizione. I crediti delle immagini restano sempre in fondo, interi.</p>{stato_}{blocchi}{generali}{vista_}{gia}", stato)


def salva(req):
    m = req.scope["modulo"]
    fai = m.get("fai", "")
    req.scope["sezione"] = "/descrizioni"
    nuovo = None
    try:
        with w.una_coda:
            if fai == "azzera":
                if m.get("sicuro") != "si" or not salvate()[1]:
                    raise descrizioni.Storto("Spunta la casella per cancellare e ricominciare.")
                scrivi(descrizioni.vuoto())
                return RedirectResponse("/descrizioni?fatto=1", 303)
            cfg = descrizioni.leggi()
            if fai == "generali":
                x = m.get("trasparenza", "").strip()
                if cfg["trasparenza"] is not None or x != m.get("proposta", "") or "proposta" not in m:
                    cfg["trasparenza"] = x
                elif not x:
                    cfg["trasparenza"] = None
                cfg["promo"] = m.get("promo") == "si"
            elif fai in ("salva", "togli"):
                i = m.get("id", "")
                n = next((k for k, b in enumerate(cfg["blocchi"]) if b["id"] == i), None)
                if i and n is None:
                    raise descrizioni.Storto("Questo blocco non c'è più: ricarica la pagina.")
                if fai == "togli":
                    if n is None:
                        raise HTTPException(404)
                    del cfg["blocchi"][n]
                else:
                    nuovo = {"id": i, "nome": m.get("nome", ""), "testo": m.get("testo", "").replace("\r\n", "\n"), "acceso": m.get("acceso") == "si",
                             "posto": m.get("posto", ""), "dove": [d for d in descrizioni.DOVE if m.get(f"d_{d}") == "si"]}
                    b = descrizioni.blocco(nuovo | {"id": i or secrets.token_hex(4)})
                    if n is None:
                        cfg["blocchi"].append(b)
                    else:
                        cfg["blocchi"][n] = b
            else:
                raise HTTPException(404)
            scrivi(cfg)
    except descrizioni.Storto as e:
        return pagina(req, 409, str(e), nuovo)
    except OSError:
        return pagina(req, 503, "Non riesco a salvare sul PC. Riprova fra poco.", nuovo)
    return RedirectResponse("/descrizioni?fatto=1", 303)


# ---- un video ----
def _trova(req):
    tutti = w.vista()
    chiavi = chiavi_di(req.path_params["chiave"], tutti)
    if not chiavi:
        raise HTTPException(404)
    return chiavi, tutti


def video(req):
    chiavi, tutti = _trova(req)
    cfg, guasto = salvate()
    chiave, g = req.path_params["chiave"], req.scope["gettone"]
    req.scope["sezione"] = "/descrizioni"
    nome, i = chiavi
    torna = f"/v/{nome}" if nome else f"/canale/{i}"
    testa = f'<p class="indietro"><a href="{t(torna)}">Torna al video</a></p><h1>Blocchi di questo video</h1><p><b>{t(titolo_di(chiavi, tutti))}</b></p>'
    if guasto or not cfg["blocchi"]:
        return w.mostra(req, testa + (f"<p class='allarme'>{t(guasto)}</p>" if guasto else "<p>Non hai ancora nessun blocco. <a href='/descrizioni'>Aggiungine uno</a>.</p>"))
    via = {x for k in chiavi if k for x in cfg["esclusi"].get(k, [])}
    voci = "".join(_casella(f"b_{b['id']}", t(b["nome"]), b["id"] not in via, "" if b["acceso"] else "Adesso è spento per tutti.") for b in cfg["blocchi"])
    detto = "<p class='bene'>Salvato.</p>" if req.query_params.get("fatto") == "1" else ""
    m = descrizioni.messe(USCITE, i, cfg) if i else None
    mano = f"""<section><h2>Testo cambiato a mano?</h2><p class="nota">Se su YouTube hai cambiato o tolto il testo messo da qui, quel video viene saltato. Con questo bottone il programma dimentica cosa aveva messo:
prima togli a mano i pezzi vecchi rimasti, se no restano doppi.</p><form method="post"><input type="hidden" name="gettone" value="{g}"><div class="bottoni"><button class="piano" name="fai" value="dimentica">Dimentica</button></div></form></section>""" if m else ""
    base = tutti[nome]["descrizione"] if nome else cc.canale()["video"][i]["descrizione"]
    dopo = f" Per un video già su YouTube il cambio va confermato in <a href='/descrizioni/aggiorna'>Aggiorna i video già caricati</a>." if i else ""
    return w.mostra(req, f"""{testa}{detto}<form method="post" class="modulo"><input type="hidden" name="gettone" value="{g}"><p>Togli la spunta ai blocchi che qui non vuoi.{dopo}</p>{voci}
<div class="bottoni"><button name="fai" value="salva">Salva</button></div></form>{mano}<section><h2>Anteprima</h2>{anteprima(cfg, titolo_di(chiavi, tutti), base, chiavi)}</section>""")


def salva_video(req):
    chiavi, _ = _trova(req)
    m, chiave = req.scope["modulo"], req.path_params["chiave"]
    try:
        with w.una_coda:
            cfg = descrizioni.leggi()
            if m.get("fai") == "dimentica" and chiavi[1]:
                cfg["azzera"][chiavi[1]] = time.time()
            elif m.get("fai") == "salva":
                for k in chiavi:
                    cfg["esclusi"].pop(k, None)
                if via := [b["id"] for b in cfg["blocchi"] if m.get(f"b_{b['id']}") != "si"]:
                    cfg["esclusi"][chiavi[0] or chiavi[1]] = via
            else:
                raise HTTPException(404)
            scrivi(cfg)
    except (descrizioni.Storto, OSError) as e:
        return w.rifiuto(req, str(e) if isinstance(e, descrizioni.Storto) else "Non riesco a salvare sul PC.", via="/descrizioni")
    return RedirectResponse(f"/descrizioni/video/{chiave}?fatto=1", 303)


# ---- quelli gia' caricati ----
def piano(cfg):
    """(da cambiare, saltati, uguali, quando e' stato letto il canale). Dall'ultima lettura del canale: non costa punti."""
    e = cc.canale()
    if not e:
        return None
    nomi = {x["id"]: k for k, x in w.vista().items() if x["id"]}
    cambi, saltati, uguali = [], [], 0
    for i, v in e["video"].items():
        chiavi = (nomi.get(i), i)
        m = descrizioni.messe(USCITE, i, cfg)
        desc = v["descrizione"].replace("\r\n", "\n")
        nuova, no = descrizioni.nuova(desc, cfg, m, chiavi)
        if no:
            saltati.append((v["titolo"], no))
            continue
        voluto = descrizioni.pagato(cfg, chiavi)
        flag = True if voluto and not (m and m["visto"]) else False if not voluto and m and m["pagato"] else None
        if nuova == desc and flag is None:
            uguali += 1
        elif v.get("lingua_audio") == cc.SENZA_PAROLE:
            saltati.append((v["titolo"], "è segnato «senza parole»: si cambia solo da YouTube Studio"))
        else:
            cambi.append({"id": i, "titolo": v["titolo"], "impronta": v["impronta"], "prima": desc, "dopo": nuova, "flag": flag})
    return cambi, saltati, uguali, e["ora"]



# ---- Short e video lunghi collegati ----
def _id(ref):
    return descrizioni.id_di(ref)


def _canale():
    try:
        return (cc.canale() or {}).get("video") or {}
    except Rotto:
        return {}


def formato(chiavi, tutti, canale):
    """«short», «lungo» o None. Per un video che non sta sul PC si va per durata: fino a 3 minuti e' preso per Short."""
    nome, i = chiavi
    if nome:
        return "short" if tutti[nome]["verticale"] else "lungo"
    s = canale.get(i, {}).get("secondi")
    return None if s is None else "short" if s <= 180 else "lungo"


def scelte_di(altro, tutti, canale):
    """{id: titolo} dei propri video caricati di quel formato."""
    nomi = {e["id"]: k for k, e in tutti.items() if e["id"] and e.get("stato") != "sparito"}
    r = {i: tutti[k]["titolo"] for i, k in nomi.items() if formato((k, i), tutti, canale) == altro}
    r |= {i: v["titolo"] for i, v in canale.items() if i not in nomi and formato((None, i), tutti, canale) == altro}
    return r


def titolo_rif(ref, tutti, canale):
    i = _id(ref)
    e = tutti.get(ref[1:]) if ref.startswith("@") else next((e for e in tutti.values() if e["id"] == i), None)
    return e["titolo"] if e else canale.get(i, {}).get("titolo") or i or ref[1:]


def partner(cfg, chiavi):
    """(riferimenti dell'altro formato collegati a questo video, True se questo e' lo Short)."""
    io = descrizioni.miei(chiavi)
    if x := [c["lungo"] for c in cfg["collegati"] if c["short"] in io]:
        return x, True
    return [c["short"] for c in cfg["collegati"] if c["lungo"] in io], False


def da_scrivere(cfg):
    """I video caricati la cui riga di collegamento su YouTube non e' quella salvata: (da cambiare, saltati)."""
    nomi = {x["id"]: k for k, x in w.vista().items() if x["id"]}
    cambi, saltati = [], []
    for i, v in _canale().items():
        chiavi = (nomi.get(i), i)
        m = descrizioni.messe(USCITE, i, cfg)
        desc = v["descrizione"].replace("\r\n", "\n")
        nuova, _, no = descrizioni.solo_legame(desc, cfg, m, chiavi)
        if not no and nuova == desc:
            continue
        if not no and v.get("lingua_audio") == cc.SENZA_PAROLE:
            no = "è segnato «senza parole»: si cambia solo da YouTube Studio"
        if no:
            saltati.append((v["titolo"], no))
        else:
            cambi.append({"id": i, "titolo": v["titolo"], "impronta": v["impronta"], "prima": desc, "dopo": nuova, "flag": None})
    return cambi, saltati


def riassunto(chiave, chiavi, tutti):
    """Il riquadro per le pagine del video: a cosa e' collegato e il bottone."""
    cfg, guasto = salvate()
    canale, tutti = _canale(), w.vista() | tutti
    f = formato(chiavi, tutti, canale)
    if guasto or not f:
        return ""
    refs, _ = partner(cfg, chiavi)
    voci = "".join(f"<li>{f'<a href=\"https://youtu.be/{i}\" rel=\"noreferrer noopener\" target=\"_blank\">{t(n)}</a>' if (i := _id(r)) else t(n)}</li>" for r in refs for n in (titolo_rif(r, tutti, canale),))
    bottone = "Collega il video lungo" if f == "short" else "Collega gli Short"
    return (f"<section class='legati'><h2>{'Video lungo collegato' if f == 'short' else 'Short collegati'}</h2>{f'<ul>{voci}</ul>' if voci else '<p class=\"nota\">Nessuno.</p>'}"
            f"<p><a href='/descrizioni/collega/{t(chiave)}'>{bottone}</a></p></section>")


def _studio(ref, cfg, gettone, titolo):
    """Lo Short: il «Video correlato» si sceglie solo a mano in YouTube Studio."""
    i = _id(ref)
    if not i:
        return f"<li><b>{t(titolo)}</b>: non è ancora caricato.</li>"
    fatto = ref in cfg["fatti"] or i in cfg["fatti"]
    return (f"<li><p><b>{t(titolo)}</b>: <a href='https://studio.youtube.com/video/{i}/edit' rel='noreferrer noopener' target='_blank'>Apri lo Short in YouTube Studio</a></p>"
            f"<form method='post'><input type='hidden' name='gettone' value='{gettone}'><input type='hidden' name='short' value='{t(ref)}'>"
            f"{_casella('fatto', 'Fatto: ho scelto il Video correlato', fatto)}<div class='bottoni'><button class='piano' name='fai' value='fatto'>Ricorda</button></div></form></li>")


def collega(req, stato=200, errore="", scelti=None):
    chiavi, tutti = _trova(req)
    req.scope["sezione"] = "/descrizioni"
    chiave, g = req.path_params["chiave"], req.scope["gettone"]
    cfg, guasto = salvate()
    canale = _canale()
    nome, i = chiavi
    torna = f"/v/{nome}" if nome else f"/canale/{i}"
    f = formato(chiavi, tutti, canale)
    testa = f'<p class="indietro"><a href="{t(torna)}">Torna al video</a></p><h1>{"Collega il video lungo" if f == "short" else "Collega gli Short"}</h1><p><b>{t(titolo_di(chiavi, tutti))}</b></p>'
    if errore:
        testa += f"<p class='allarme' role='alert'>{t(errore)}</p>"
    elif req.query_params.get("fatto") == "1":
        testa += "<p class='bene'>Salvato.</p>"
    if guasto or not f:
        return w.mostra(req, testa + f"<p class='allarme'>{t(guasto or 'Non so la durata di questo video: premi «Aggiorna il canale».')}</p>", 409 if stato == 200 else stato)
    scelte = scelte_di("lungo" if f == "short" else "short", tutti, canale)
    refs, _ = partner(cfg, chiavi)
    ora_ = {_id(r) for r in refs} - {None}
    messi = ora_ if scelti is None else scelti          # dopo un errore resta quello che si era scelto
    altrove = {_id(c["short"]) for c in cfg["collegati"] if c["lungo"] not in descrizioni.miei(chiavi)} if f == "lungo" else set()
    if f == "short":
        voci = "".join(f"<option value='{k}'{' selected' if k in messi else ''}>{t(n)}</option>" for k, n in scelte.items())
        campo = f"<label>Video lungo<select name='v'><option value=''>Nessuno</option>{voci}</select></label>"
    else:
        campo = "".join(_casella(f"v_{k}", t(n), k in messi, "Adesso è collegato a un altro video lungo: si sposta qui." if k in altrove else "") for k, n in scelte.items()) or "<p>Non hai Short caricati.</p>"
    r = f"""{testa}<p class="nota">Il link va in tutte e due le descrizioni. Nel video lungo si può cliccare; nella descrizione di uno Short YouTube non rende cliccabili i link: per quello c'è il «Video correlato», che si sceglie a mano.</p>
<form method="post" class="modulo"><input type="hidden" name="gettone" value="{g}">{campo}{_casella('si', 'Confermo il collegamento', False, 'Si salva sul PC. Su YouTube non si scrive niente finché non lo chiedi qui sotto.')}
<div class="bottoni"><button name="fai" value="salva">Salva il collegamento</button></div></form>"""
    corti = [x for x in ([nome and f"@{nome}" if not i else i] if f == "short" else refs) if x] if refs else []
    if corti:
        righe = "".join(_studio(x, cfg, g, titolo_rif(x, tutti, canale)) for x in corti)
        r += f"""<section><h2>Video correlato (a mano)</h2><p>In YouTube Studio, nella pagina dello Short, apri <b>Video correlato</b> e scegli il video lungo. Poi salva.
Torna qui e spunta «Fatto».</p><ul>{righe}</ul></section>"""
    if not i and refs:
        r += "<p class='nota'>Questo video non è ancora caricato: la sua riga entra al caricamento. Dopo, torna qui per scrivere il link anche nell'altro video.</p>"
    cambi, saltati = da_scrivere(cfg)
    no = "".join(f"<li><b>{t(x)}</b>: {t(p)}.</li>" for x, p in saltati)
    if no:
        r += f"<section><h2>Non si toccano</h2><ul>{no}</ul></section>"
    mancano = [x for x in ([i] if i else []) + sorted(ora_) if x not in canale]
    if mancano:
        r += "<p class='allarme'>Qualche video non è ancora nell'elenco del canale: premi «Aggiorna il canale» e torna qui.</p>"
    if not cambi:
        return w.mostra(req, r + "<section><h2>Su YouTube</h2><p>Nessuna riga di collegamento da scrivere.</p></section>", stato)
    righe = "".join(f"<li><p><b>{t(c['titolo'])}</b></p><div class='foglio'>{t(c['dopo'])}</div></li>" for c in cambi)
    r += f"""<section class="conferma"><h2>Da scrivere su YouTube</h2><p>Cambia solo la riga del collegamento. Costa {PER_VIDEO} punti di YouTube a video: {pagine.mila(len(cambi) * PER_VIDEO)} in tutto.</p><ul class="cambi">{righe}</ul>"""
    q = w.quadro()
    resta = 0 if q["punti"]["finiti"] else max(0, comune.PUNTI_GIORNO - q["punti"]["tutti"])
    if not q["vivo"] or resta < len(cambi[:PER_VOLTA]) * PER_VIDEO:
        return w.mostra(req, r + f"<p class='allarme'>{'L’operaio è spento: va riacceso dal PC.' if not q['vivo'] else 'I punti di YouTube di oggi non bastano: riprova domani.'}</p></section>", stato)
    r += (f"<form method='post'><input type='hidden' name='gettone' value='{g}'><input type='hidden' name='firma' value='{_firma(cfg, cambi)}'>"
          f"{_casella('si', 'Ho guardato: scrivi su YouTube', False)}<div class='bottoni'><button name='fai' value='scrivi'>Scrivi il collegamento su {len(cambi[:PER_VOLTA])} video</button></div></form></section>")
    return w.mostra(req, r, stato)


def salva_collega(req):
    chiavi, tutti = _trova(req)
    req.scope["sezione"] = "/descrizioni"
    m, chiave = req.scope["modulo"], req.path_params["chiave"]
    fai = m.get("fai", "")
    if fai == "scrivi":
        return _scrivi_legami(req, chiave, m)
    scelti = {m["v"]} - {""} if "v" in m else {k[2:] for k in m if k.startswith("v_")}
    try:
        with w.una_coda:
            cfg = descrizioni.leggi()
            canale = _canale()
            if fai == "fatto":
                x = m.get("short", "")
                if not descrizioni.RIF.fullmatch(x) or not any(c["short"] == x or _id(c["short"]) == x for c in cfg["collegati"]):
                    raise HTTPException(404)
                cfg["fatti"] = [k for k in cfg["fatti"] if k not in (x, _id(x))] + ([x] if m.get("fatto") == "si" else [])
            elif fai == "salva":
                if m.get("si") != "si":
                    raise descrizioni.Storto("Prima spunta «Confermo il collegamento».")
                f = formato(chiavi, tutti, canale)
                if not f:
                    raise descrizioni.Storto("Non so la durata di questo video: premi «Aggiorna il canale».")
                scelte = scelte_di("lungo" if f == "short" else "short", tutti, canale)
                io = chiavi[1] or f"@{chiavi[0]}"
                presi = [m["v"]] if f == "short" and m.get("v") else [k for k in scelte if m.get(f"v_{k}") == "si"] if f == "lungo" else []
                if any(k not in scelte for k in presi):
                    raise descrizioni.Storto("Quel video non c'è più fra i tuoi: ricarica la pagina.")
                if len(presi) > descrizioni.SHORT_PER_LUNGO:
                    raise descrizioni.Storto(f"Al massimo {descrizioni.SHORT_PER_LUNGO} Short per video.")
                miei = descrizioni.miei(chiavi)
                if f == "short":
                    resto = [c for c in cfg["collegati"] if c["short"] not in miei]
                    nuovi = [{"lungo": k, "short": io} for k in presi]
                else:
                    via = miei | set(presi)
                    resto = [c for c in cfg["collegati"] if c["lungo"] not in miei and c["short"] not in via and _id(c["short"]) not in presi]
                    # uno Short non ancora caricato, collegato dalla sua pagina, resta
                    resto += [c for c in cfg["collegati"] if c["lungo"] in miei and not _id(c["short"])]
                    nuovi = [{"lungo": io, "short": k} for k in presi]
                prima = {(c["short"], _id(c["lungo"])) for c in cfg["collegati"]}
                cfg["collegati"] = resto + nuovi
                cambiati = {c["short"] for c in cfg["collegati"] if (c["short"], _id(c["lungo"])) not in prima}
                rimasti = {x for c in cfg["collegati"] for x in (c["short"], _id(c["short"]))} - cambiati
                cfg["fatti"] = [k for k in cfg["fatti"] if k in rimasti]          # cambiato il video lungo: il «Video correlato» e' da rifare
            else:
                raise HTTPException(404)
            scrivi(cfg)
    except descrizioni.Storto as e:
        return collega(req, 409, str(e), scelti if fai == "salva" else None)
    except OSError:
        return collega(req, 503, "Non riesco a salvare sul PC. Riprova fra poco.", scelti if fai == "salva" else None)
    return RedirectResponse(f"/descrizioni/collega/{chiave}?fatto=1", 303)


def _scrivi_legami(req, chiave, m):
    if m.get("si") != "si":
        return collega(req, 409, "Prima spunta la casella.")
    with w.una_coda:
        cfg, guasto = salvate()
        cambi = [] if guasto else da_scrivere(cfg)[0]
        q = w.quadro()
        if any(x["azione"] == "canale_blocchi" for x in q["lavori"]):
            return RedirectResponse("/descrizioni#lavori", 303)
        resta = 0 if q["punti"]["finiti"] else max(0, comune.PUNTI_GIORNO - q["punti"]["tutti"])
        no = ("Non si legge il registro delle azioni: va guardato dal PC." if not q["leggibile"] else "L'operaio è spento: va riacceso dal PC." if not q["vivo"] else
              "Ci sono già troppe azioni in fila." if len(q["lavori"]) >= 10 else
              "I collegamenti o i video sono cambiati da quando hai guardato: riguarda qui sotto." if not cambi or _firma(cfg, cambi) != m.get("firma") else
              "I punti di YouTube di oggi non bastano: riprova domani." if resta < len(cambi[:PER_VOLTA]) * PER_VIDEO else None)
        if not no:
            _accoda(cfg, cambi[:PER_VOLTA], solo="collegamenti")
    if no:
        return collega(req, 409, no)
    return RedirectResponse("/descrizioni#lavori", 303)


def _accoda(cfg, cambi, **altro):
    n = f"{time.time_ns():019d}-{secrets.token_hex(8)}"
    d = RICHIESTE / "descrizioni" / "piani"
    d.mkdir(parents=True, exist_ok=True)
    scrivi_json(d / f"{n}.json", {"cfg": descrizioni.impronta(cfg), "video": [{"id": c["id"], "impronta": c["impronta"]} for c in cambi]} | altro, 3)
    scrivi_json(RICHIESTE / f"{n}.json", {"azione": "canale_blocchi", "oggetto": cc.TUTTO, "quando": time.time(), "guardato": False}, 3)


def _firma(cfg, cambi):
    return hashlib.sha256(json.dumps([descrizioni.impronta(cfg), [(c["id"], c["impronta"], c["flag"]) for c in cambi]]).encode()).hexdigest()[:24]


def _cosa(c):
    n = len(c["dopo"]) - len(c["prima"])
    testo = [] if c["prima"] == c["dopo"] else ["si aggiunge testo" if n > 0 else "si toglie testo" if n < 0 else "si cambia testo"]
    if c["flag"] is not None:
        testo.append("si dichiara la promozione a pagamento" if c["flag"] else "si toglie la dichiarazione di promozione a pagamento")
    return ", ".join(testo)


def aggiorna(req, stato=200, errore=""):
    req.scope["sezione"] = "/descrizioni"
    testa = '<p class="indietro"><a href="/descrizioni">Descrizioni</a></p><h1>Aggiorna i video già caricati</h1>'
    if errore:
        testa += f"<p class='allarme' role='alert'>{t(errore)}</p>"
    cfg, guasto = salvate()
    try:
        p = None if guasto else piano(cfg)
    except Rotto:
        p, guasto = None, "L'elenco del canale non si legge: premi «Aggiorna il canale» nella pagina Canale."
    if not p:
        return w.mostra(req, testa + f"<p>{t(guasto or 'Non ho ancora l’elenco del canale: nella pagina Canale premi «Aggiorna il canale».')}</p>", stato)
    cambi, saltati, uguali, ora = p
    q = w.quadro()
    resta = 0 if q["punti"]["finiti"] else max(0, comune.PUNTI_GIORNO - q["punti"]["tutti"])
    quanti = min(len(cambi), PER_VOLTA, resta // PER_VIDEO)
    letto = datetime.fromtimestamp(ora, ZoneInfo("Europe/Rome")).strftime("%d/%m alle %H:%M")
    righe = "".join(f"<li><p><b>{t(c['titolo'])}</b>: {_cosa(c)}.</p>" + (f"<details><summary>Come diventa</summary><div class='foglio'>{t(c['dopo'])}</div></details>" if c["prima"] != c["dopo"] else "") + "</li>" for c in cambi)
    no = "".join(f"<li><b>{t(x)}</b>: {t(perche)}.</li>" for x, perche in saltati)
    r = f"""{testa}<p class="nota">Elenco del canale letto il {letto}. Se hai caricato o cambiato video dopo, prima premi «Aggiorna il canale».</p>
<p><b>{len(cambi)} da cambiare</b>, {uguali} già a posto, {len(saltati)} che non si toccano.</p>"""
    if no:
        r += f"<section><h2>Non si toccano</h2><ul>{no}</ul></section>"
    if not cambi:
        return w.mostra(req, r, stato)
    r += f"<section><h2>Cosa cambia</h2><ul class='cambi'>{righe}</ul></section>"
    r += (f"<section class='conferma'><p>Costa {PER_VIDEO} punti di YouTube a video: {pagine.mila(len(cambi) * PER_VIDEO)} in tutto. Oggi ne restano circa {pagine.mila(resta)} su {pagine.mila(comune.PUNTI_GIORNO)}.</p>")
    if quanti < len(cambi):
        r += f"<p class='allarme'>Adesso se ne fanno {quanti}. Gli altri {len(cambi) - quanti} la prossima volta: questa pagina li ripropone.</p>"
    if not q["vivo"]:
        return w.mostra(req, r + "<p class='allarme'>L'operaio è spento: va riacceso dal PC.</p></section>", stato)
    if not quanti:
        return w.mostra(req, r + "</section>", stato)
    r += (f"<form method='post' action='/descrizioni/aggiorna'><input type='hidden' name='gettone' value='{req.scope['gettone']}'><input type='hidden' name='firma' value='{_firma(cfg, cambi)}'>"
          f"{_casella('si', 'Ho guardato l’elenco: scrivi su YouTube', False)}<div class='bottoni'><button>Aggiorna {quanti} video</button></div></form></section>")
    return w.mostra(req, r, stato)


def conferma(req):
    m = req.scope["modulo"]
    if m.get("si") != "si":
        return aggiorna(req, 409, "Prima spunta la casella.")
    with w.una_coda:
        cfg, guasto = salvate()
        try:
            p = None if guasto else piano(cfg)
        except Rotto:
            p = None
        q = w.quadro()
        if any(x["azione"] == "canale_blocchi" for x in q["lavori"]):
            return RedirectResponse("/descrizioni#lavori", 303)
        no = ("Non si legge il registro delle azioni: va guardato dal PC." if not q["leggibile"] else "L'operaio è spento: va riacceso dal PC." if not q["vivo"] else
              "Ci sono già troppe azioni in fila." if len(q["lavori"]) >= 10 else
              "I blocchi o i video sono cambiati da quando hai guardato: riguarda l'elenco qui sotto." if not p or _firma(cfg, p[0]) != m.get("firma") else None)
        if not no:
            resta = 0 if q["punti"]["finiti"] else max(0, comune.PUNTI_GIORNO - q["punti"]["tutti"])
            voci = [{"id": c["id"], "impronta": c["impronta"]} for c in p[0][:min(PER_VOLTA, resta // PER_VIDEO)]]
            if not voci:
                no = "I punti di YouTube di oggi non bastano: riprova domani."
        if not no:
            _accoda(cfg, p[0][:len(voci)])
    if no:
        return aggiorna(req, 409, no)
    return RedirectResponse("/descrizioni#lavori", 303)


def rotte(modulo):
    global w
    w = modulo
    return [Route("/descrizioni", pagina), Route("/descrizioni", salva, methods=["POST"]), Route("/descrizioni/aggiorna", aggiorna), Route("/descrizioni/aggiorna", conferma, methods=["POST"]),
            Route("/descrizioni/video/{chiave}", video), Route("/descrizioni/video/{chiave}", salva_video, methods=["POST"]),
            Route("/descrizioni/collega/{chiave}", collega), Route("/descrizioni/collega/{chiave}", salva_collega, methods=["POST"])]
