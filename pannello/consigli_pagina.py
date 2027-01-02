"""Pagina «Consigli»: il report scritto dall'AI scelta, da tutto quello che il programma ha gia' sul PC, e sotto le idee della lettura settimanale.
Qui si raccolgono i dati e si ripuliscono (niente segreti, indirizzi, percorsi); li scrive app/ai.py (compito «rapporto») nella fila dei testi, e l'operaio
tiene il report in esiti/consigli/. La pagina non scrive niente: legge, mette in fila, mostra."""
import json, re, time
from datetime import datetime
from html import escape as t
from types import SimpleNamespace
from urllib.parse import urlencode
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse
from starlette.routing import Route
import numeri, scrivi, temi
from abbonamento import di as piano_di, sano
from collegamenti import allarmi, cerca, conti_di, manda, quadro, soldi, tutte
from comune import (AZIONI, CARICAMENTI_GIORNO, PROGETTI, PUNTI_GIORNO, RAPPORTI, RAPPORTO_DURA, RICHIESTA, STRANI, USCITE, Rotto, elementi, istante,
                    leggi_json, oscura, tiktok_fatti, tiktok_usciti)
from immagini_pagina import MUTI
from pagine import ROMA, fascia, in_cima, quando

C = SimpleNamespace()
GIORNI = "lun mar mer gio ven sab dom".split()
TETTO_DATI = 22_000                                      # caratteri: ci sta anche un modello sul PC (num_ctx di app/ai.py)
POCHI_VIDEO = 5
# indirizzi, posta, percorsi, IP: un titolo o una descrizione li puo' contenere, e al modello non servono
FUORI = [re.compile(x, re.I) for x in (r"[a-z][a-z0-9+.-]{0,20}://\S*", r"www\.\S+", r"[\w.+-]{1,64}@[\w.-]{1,200}", r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])",
                                       r"(?<![\w.-])(?:[\w-]{1,63}\.){1,6}(?:com|net|org|info|biz|it|eu|co|app|dev|shop|store|online|site|xyz|top|club|live|link|click|uk|us|de|fr|ly|gg|me|tv|io|ai)(?![\w-])(?:/\S*)?",
                                       r"[a-z]:[\\/]\S*", r"\\\\\S+", r"(?<![\w.])(?:~|\.{1,2})?/[\w.-]+(?:/[\w.-]*)*")]
CHIESTE = ("pubblica", "programma", "telegram", "tiktok", "instagram", "via", "sostituisci")


def pulito(x, n=200):
    x = oscura(x) if isinstance(x, str) else ""
    for r in FUORI:
        x = r.sub(" ", x)
    return " ".join(x.split())[:n]


def giorno(ts):
    """«gio 31/12/2026 18:05», ora italiana; "" se non si sa."""
    if type(ts) not in (int, float) or not 0 < ts < 4e9:
        return ""
    d = datetime.fromtimestamp(ts, ROMA)
    return f"{GIORNI[d.weekday()]} {d:%d/%m/%Y %H:%M}"


def intero(x):
    return x if type(x) is int and 0 <= x < 10 ** 12 else None


def senza_vuoti(d):
    return {k: x for k, x in d.items() if x not in (None, "", [])}


def argomenti(nome):
    try:
        tag = (leggi_json(PROGETTI / nome / "video.json") or {}).get("tag")
    except Rotto:
        return ""
    return pulito(", ".join(x for x in tag if isinstance(x, str)), 120) if isinstance(tag, list) else ""


def raccogli(q, ai):
    """(dati per il modello, righe «cosa ho guardato»). Solo quello che c'e' gia' sul PC: nessuna richiesta parte da qui."""
    d, fatti = {"oggi": giorno(time.time())}, tiktok_fatti()
    video = elementi()
    tm = temi.leggi()
    n_ = temi.conta(temi.video(tm))
    d["temi"] = [{"nome": pulito(x["nome"], temi.NOME_MAX) or "senza nome", "video": sum((c := n_.get(x["id"], (0, None, 0)))[::2])} for x in temi.accesi(tm)][:20]
    titolo = lambda e: pulito(e["titolo"], 150) or "senza titolo"
    s = numeri.leggi()
    if s and s.ora and 0 <= time.time() - s.ora < 30 * 86400:
        d["canale"] = {k: s.canale[k] for k in ("visite", "iscritti", "video") if intero(s.canale.get(k)) is not None}
        d["piu_visti"] = [senza_vuoti({"periodo": "ultimi 28 giorni", "titolo": pulito(n, 150) if isinstance(n, str) else "", "visite": intero(v)}) for _, n, v in (s.video.get("28") or [])]
    y = numeri.leggi_consigli()
    miei = y.miei if y and y.ora else []
    d["youtube"] = [senza_vuoti({"titolo": pulito(x.titolo, 150), "uscito": giorno(x.quando) or x.uscito.isoformat(), "secondi": x.secondi, "visite": x.visite, "mi_piace": x.mi_piace, "commenti": x.commenti}) for x in miei]
    d["altri"] = [senza_vuoti({"titolo": pulito(x.titolo, 150), "canale": pulito(x.canale, 60), "uscito": x.uscito.isoformat(), "secondi": x.secondi, "visite": x.visite})
                  for _, v in (y.argomenti if y and y.ora else []) for x in v]
    try:
        tk = leggi_json(USCITE / "tiktok_numeri.json", 4 << 20)
    except Rotto:
        tk = None
    salvati = tk.get("video") if isinstance(tk, dict) and isinstance(tk.get("video"), dict) else {}
    nomi = {"views": "visite", "reactions": "reazioni", "comments": "commenti", "shares": "condivisioni", "averageTimeWatched": "secondi_guardati_in_media"}
    righe = []
    for x in salvati.values():
        if not isinstance(x, dict):
            continue
        m, n = x.get("m") if isinstance(x.get("m"), dict) else {}, x.get("nome") if isinstance(x.get("nome"), str) else ""
        e = video.get(n)
        uscito = x.get("quando") if type(x.get("quando")) in (int, float) else 0
        righe.append((uscito, senza_vuoti({"titolo": titolo(e) if e else pulito(n, 100), "uscito": giorno(uscito)} | {v: int(m[k]) for k, v in nomi.items() if type(m.get(k)) in (int, float) and 0 <= m[k] < 10 ** 12})))
    d["tiktok"] = [x for _, x in sorted(righe, key=lambda r: r[0], reverse=True)[:30]]
    pubblicati, preparazione, mancano, problemi = [], [], [], []
    for e in sorted(video.values(), key=lambda e: e.get("stato_ora") or 0, reverse=True):
        progetto, tt = e["tipo"] == "progetto", (e.get("tiktok") or {}).get("stato")
        secondi = int(e["secondi"]) if type(e.get("secondi")) in (int, float) and 0 < e["secondi"] < 10 ** 6 else None
        ig = (e.get("instagram") or {}).get("stato")
        if e["stato"] in ("pubblico", "youtube") or e["telegram"] or tt or ig:
            dove = ["YouTube" if e["stato"] in ("pubblico", "youtube") else ""] + ["Telegram" if e["telegram"] else "", "TikTok" if tt == "pubblicato" else "in coda per TikTok" if tt == "programmato" else "",
                                                                                   "Instagram" if ig == "pubblicato" else "in coda per Instagram" if ig == "programmato" else ""]
            pubblicati.append(senza_vuoti({"titolo": titolo(e), "formato": ("Short verticale" if e.get("verticale") else "lungo") if progetto else "brano musicale", "secondi": secondi,
                                           "dove": ", ".join(filter(None, dove)), "argomento": argomenti(e["nome"]) if progetto else ""}))
        if progetto and e["stato"] in ("montare", "pronto", "privato"):
            preparazione.append({"titolo": titolo(e), "a_che_punto": {"montare": "da montare", "pronto": "montato, da caricare", "privato": "su YouTube, privato"}[e["stato"]]})
        if progetto and e["stato"] == "pubblico" and e.get("verticale") and (secondi or 0) <= 180 and not tt:
            mancano.append(titolo(e))
        if e.get("vuote"):
            problemi.append(f"Scene senza foto né video in «{titolo(e)}»")
        if e.get("problema"):
            problemi.append(f"«{titolo(e)}»: c'è qualcosa da controllare a mano")
        if tt in ("errore", "invio"):
            problemi.append(f"«{titolo(e)}»: l'invio a TikTok non è andato a buon fine, o non si sa com'è finito")
        if ig in ("errore", "invio"):
            problemi.append(f"«{titolo(e)}»: l'invio a Instagram non è andato a buon fine, o non si sa com'è finito")
    uscite = []
    for v in reversed(q["voci"]):
        a, fine = v.get("azione"), v.get("fine")
        if a not in CHIESTE and a not in ("carica", "monta", "voce", "immagini"):
            continue
        if v.get("stato") in ("fatto", "avvisi") and a in CHIESTE:
            uscite.append((fine, {"cosa": AZIONI[a][0], "titolo": pulito(v.get("titolo"), 150), "quando": giorno(fine)}))
        elif v.get("stato") in ("errore", "incerto", "meta") and type(fine) in (int, float) and time.time() - fine < 14 * 86400:
            problemi.append(f"«{pulito(v.get('titolo'), 150)}»: «{AZIONI[a][0]}» non riuscito o a metà, {giorno(fine)}")
    uscite += [(q_, {"cosa": "Uscito su TikTok", "titolo": titolo(video[n]) if n in video else pulito(n, 100), "quando": giorno(q_)}) for n, _, q_ in tiktok_usciti(fatti).values()]
    uscite += [(q_, {"cosa": "Uscito su Instagram", "titolo": titolo(video[n]) if n in video else pulito(n, 100), "quando": giorno(q_)}) for n, _, q_ in tiktok_usciti(tiktok_fatti("instagram")).values()]
    d["uscite"] = [x for _, x in sorted(uscite, key=lambda r: r[0] if type(r[0]) in (int, float) else 0, reverse=True)[:30]]
    d["pubblicati"], d["in_preparazione"], d["non_ancora_su_tiktok"] = pubblicati[:30], preparazione[:20], mancano[:20]
    if s and s.guasto:
        problemi.append("I numeri di YouTube non si stanno leggendo")
    d["problemi"] = list(dict.fromkeys(problemi))[:15]
    p, conti = q["punti"], conti_di(ai)
    d["consumi"] = {"punti_youtube_oggi": p["tutti"], "punti_youtube_al_giorno": PUNTI_GIORNO, "caricamenti_oggi": p["caricamenti"], "caricamenti_al_giorno": CARICAMENTI_GIORNO,
                    "servizi_ai": [{"tipo": v["tipo"], "richieste_oggi": c["oggi"]["richieste"], "richieste_nel_mese": c["mese"]["richieste"], "spesa_del_mese": soldi(c["mese"]["spesa"]), "finito_per_oggi": bool(c.get("esaurita"))}
                                   for v in ai["collegamenti"] if v["servizio"] not in MUTI and (c := conti.get(v["id"]))][:10]}
    d = senza_vuoti(d)
    while len(json.dumps(d, ensure_ascii=False, separators=(",", ":"))) > TETTO_DATI:      # via le voci piu' vecchie dall'elenco piu' pesante
        k = max((k for k, x in d.items() if isinstance(x, list) and x), key=lambda k: len(json.dumps(d[k], ensure_ascii=False)))
        d[k] = d[k][:-1]
    n = lambda k: len(d.get(k) or [])
    quanti = lambda x, uno, molti: f"{x} {uno if x == 1 else molti}"
    guardato = [quanti(n("youtube"), "video di YouTube coi suoi numeri", "video di YouTube coi loro numeri"), quanti(n("tiktok"), "video di TikTok coi numeri", "video di TikTok coi numeri"),
                quanti(sum("Telegram" in x.get("dove", "") for x in d.get("pubblicati", [])), "video mandato su Telegram", "video mandati su Telegram"),
                quanti(n("pubblicati"), "video pubblicato", "video pubblicati"), quanti(n("in_preparazione"), "video in preparazione", "video in preparazione"), quanti(n("problemi"), "problema", "problemi")]
    if n("youtube") + n("tiktok") < POCHI_VIDEO:
        guardato.append("Dati pochi: quello che c'è scritto vale come spunto, non come tendenza.")
    if not miei:
        guardato.append("I numeri dei video di YouTube non sono ancora letti: «Aggiorna i consigli», qui sotto, li legge.")
    return d, guardato


def niente(d):
    return not any(d.get(k) for k in ("youtube", "tiktok", "pubblicati", "in_preparazione"))


def di_serie(ai):
    """Mai a pagamento da sola, nemmeno se e' la predefinita: prima la predefinita che non costa, poi una gratuita, il PC, un abbonamento senza crediti extra."""
    conti = conti_di(ai)

    def va(v):
        if v["tipo"] == "pagamento":
            return False
        if v["tipo"] == "abbonamento":
            p = piano_di(ai, v["id"])
            return sano(p) and not p.get("extra")
        c = conti.get(v["id"]) or {}
        return not c.get("esaurita") and not c.get("guasta")
    vv = [v for v in scrivi.usabili(ai) if va(v)]
    return next((v["id"] for v in vv if v["predefinita"]), None) or next((v["id"] for x in ("gratuita", "locale", "abbonamento") for v in vv if v["tipo"] == x), "")


def costo(ai, chi, dati):
    """Quanto puo' costare al massimo, coi prezzi noti: due richieste (la seconda solo se la prima e' da buttare). None = prezzo del modello ignoto."""
    m = next((x for x in ai["modelli"].get(chi["id"]) or [] if x["id"] == chi.get("modello") or "modello" not in chi and x.get("consigliato")), None)
    if not m or any(type(m.get(k)) not in (int, float) for k in ("entrata", "uscita")):
        return None
    entrata = (len(json.dumps(dati, ensure_ascii=False).encode()) + 3500) / 2      # 2 byte a token, istruzioni comprese: stima larga, come i conti
    return 2 * (entrata * m["entrata"] + 4000 * m["uscita"]) / 1e6


# ---- i report salvati ----
def leggi_report(i):
    """Il report controllato campo per campo, o None se manca, e' scaduto o non si legge."""
    if not RICHIESTA.fullmatch(i):
        return None
    try:
        d = leggi_json(RAPPORTI / f"{i}.json", 1 << 20)
        if not d or not 0 <= time.time() - d["ora"] < RAPPORTO_DURA:
            return None
        testo = lambda x, n: STRANI.sub("", x)[:n] if isinstance(x, str) else ""
        elenco = lambda x: [y for z in (x or [])[:10] if (y := testo(z, 400))]
        r = d["report"]
        nuovi = [(testo(x.get("nome"), temi.NOME_MAX), testo(x.get("come"), temi.COME_MAX)) for x in (r.get("temi") or [])[:3] if isinstance(x, dict)]
        return SimpleNamespace(id=i, temi=[x for x in nuovi if x[0]], ora=d["ora"], nome=testo(d.get("nome"), 80), modello=testo(d.get("modello"), 100), guardato=elenco(d.get("guardato")), avvisi=elenco(d.get("avvisi")),
                               **{k: elenco(r.get(k)) for k in ("come_va", "funziona", "non_funziona", "fare")},
                               idee=[SimpleNamespace(titolo=testo(x["titolo"], 100), lungo=x["formato"] == "lungo", argomento=testo(x["argomento"], 600), perche=testo(x["perche"], 400)) for x in r["idee"][:5]])
    except (Rotto, ValueError, TypeError, KeyError, AttributeError):
        return None


def salvati():
    try:
        nomi = sorted((x.name[:-5] for x in RAPPORTI.iterdir() if x.name.endswith(".json")), reverse=True)
    except OSError:
        return []
    return [r for i in nomi[:60] if (r := leggi_report(i))]


def mostra_report(r, gettone):
    parte = lambda titolo, voci: f"<h3>{titolo}</h3><ul>" + "".join(f"<li>{t(x)}</li>" for x in voci) + "</ul>" if voci else ""
    idee = "".join(f'<li><h4>{t(x.titolo)}</h4><p>{t(x.argomento)}</p>' + (f'<p class="nota">{t(x.perche)}</p>' if x.perche else "")
                   + f'<a class="bottone piano" href="/scrivi?{t(urlencode({"argomento": f"{x.titolo}. {x.argomento}", "formato": "lungo" if x.lungo else "short"}))}">Scrivi il copione{" lungo" if x.lungo else " dello Short"}</a></li>' for x in r.idee)
    return (f'<article class="report"><h2>Report, {quando(r.ora)}</h2>' + parte("Come sta andando", r.come_va) + parte("Cosa funziona", r.funziona) + parte("Cosa non va", r.non_funziona)
            + parte("Cosa fare nei prossimi giorni", r.fare) + (f'<h3>Idee di video</h3><ul class="idee">{idee}</ul>' if idee else "")
            + f'<details><summary>Cosa ha guardato l\'AI</summary><ul>{"".join(f"<li>{t(x)}</li>" for x in [*r.guardato, *r.avvisi])}</ul></details>'
            + f'<p class="nota">Scritto da {t(r.nome)} ({t(r.modello)}). Ritmo, orari e idee sono proposte, non promesse. I fatti e i numeri vanno controllati da te. Si cancella da solo dopo 30 giorni.</p>'
            + f'<details><summary>Elimina questo report</summary><form method="post" action="/consigli/butta"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="report" value="{r.id}">'
            + '<button class="via">Sì, eliminalo per sempre</button></form></details></article>')


# ---- i temi ----
def _modulo(gettone, campi, dentro):
    return f'<form method="post" action="/consigli/temi"><input type="hidden" name="gettone" value="{gettone}">' + "".join(f'<input type="hidden" name="{k}" value="{t(v)}">' for k, v in campi.items()) + dentro + "</form>"


def _campi(x):
    return (f'<label>Nome<input name="nome" value="{t(x["nome"])}" maxlength="{temi.NOME_MAX}" required></label><label>Come trattarlo<textarea name="come" rows="3" maxlength="{temi.COME_MAX}">{t(x["come"])}</textarea></label>'
            f'<label>Formato di serie<select name="formato"><option value="short"{" selected" if x["formato"] == "short" else ""}>Short</option><option value="lungo"{" selected" if x["formato"] == "lungo" else ""}>Lungo</option></select></label>'
            f'<label class="casella"><input type="checkbox" name="acceso" value="si"{" checked" if x["acceso"] else ""}> Acceso: si può scegliere in «Scrivi»</label>')


def quanto_fatto(c):
    n, ultimo, prepara = c
    r = [f"{n} video, ultimo il {numeri.gg(datetime.fromtimestamp(ultimo, ROMA).date(), True)}" if ultimo else f"{n} video" if n else ""]
    return ", ".join(filter(None, [*r, f"{prepara} in preparazione" if prepara else ""])) or "nessun video ancora"


def sezione_temi(g, report):
    tm = temi.leggi()
    vv = temi.video(tm)
    conti = temi.conta(vv)
    scheda = lambda x: (f'<li><details class="tema"><summary><b>{t(x["nome"])}</b><span>{quanto_fatto(conti.get(x["id"], (0, None, 0)))}{"" if x["acceso"] else ", spento"}</span></summary>'
                        + _modulo(g, {"op": "salva", "id": x["id"]}, _campi(x) + "<button>Salva</button>")
                        + f'<details><summary>Togli questo tema</summary>{_modulo(g, {"op": "togli", "id": x["id"]}, "<button class=via>Sì, toglilo</button>")}<p class="nota">I video già fatti restano come sono.</p></details></details></li>')
    trattati = sorted((x for x in tm["temi"] if x["id"] in conti), key=lambda x: (conti[x["id"]][1] or 9e12))      # il più trascurato in cima
    consigliati = [x for x in tm["temi"] if x["id"] not in conti]
    gia = {x["nome"].casefold() for x in tm["temi"]}
    dal_report = [(n, c) for n, c in (report.temi if report else []) if n.casefold() not in gia]
    r = '<section id="temi"><h2>Temi</h2><p class="nota">Sono le tue serie. In «Scrivi» ne scegli uno e scrivi solo i dettagli.</p>'
    if trattati:
        r += f'<h3>Già trattati</h3><p class="nota">In cima quello che non fai da più tempo.</p><ul class="temi">{"".join(map(scheda, trattati))}</ul>'
    r += f'<h3>Consigliati</h3><ul class="temi">{"".join(map(scheda, consigliati))}</ul>' if consigliati else ""
    if dal_report:
        r += '<h3>Suggeriti dal report</h3><ul class="temi">' + "".join(f'<li class="suggerito"><b>{t(n)}</b><p class="nota">{t(c)}</p>' + _modulo(g, {"op": "salva", "id": "", "nome": n, "come": c, "formato": "short", "acceso": "si"}, '<button class="piano">Aggiungi ai temi</button>') + "</li>" for n, c in dal_report) + "</ul>"
    r += f'<details class="tema"><summary><b>+ Aggiungi un tema</b></summary>{_modulo(g, {"op": "salva", "id": ""}, _campi({"nome": "", "come": "", "formato": "short", "acceso": True}) + "<button>Aggiungi</button>")}</details>'
    opzioni = lambda ora, vuoto, lista: f'<option value="">{vuoto}</option>' + "".join(f'<option value="{t(x["id"])}"{" selected" if x["id"] == ora else ""}>{t(x["nome"])}</option>' for x in lista)
    oggi = datetime.now(ROMA).weekday()
    r += '<details class="tema" id="piano"><summary><b>Piano della settimana</b><span>facoltativo</span></summary><p class="nota">Il tema del giorno arriva già scelto in «Scrivi»: si cambia o si toglie.</p>' + _modulo(g, {"op": "piano"}, "".join(
        f'<label>{n}{", oggi" if k == oggi else ""}<select name="g{k}">{opzioni(tm["piano"][k], "nessuno", temi.accesi(tm))}</select></label>' for k, n in enumerate(temi.GIORNI)) + "<button>Salva il piano</button>") + "</details>"
    if vv and tm["temi"]:
        senza = sum(not temi.uno(tm, v["tema"]) and v["tema"] not in tm["tolti"] for v in vv)
        righe = sorted(vv, key=lambda v: (bool(v["tema"]), v["titolo"].casefold()))[:200]
        r += f'<details class="tema" id="assegna"><summary><b>Tema dei video fatti</b><span>{senza} senza tema</span></summary><p class="nota">Dallo solo a quelli che sai: gli altri restano senza.</p>' + _modulo(g, {"op": "assegna"}, "".join(
            f'<label>{t(v["titolo"])}<select name="v.{t(v["chiave"])}">{opzioni(v["tema"], "senza tema", tm["temi"])}</select></label>' for v in righe) + "<button>Salva</button>") + "</details>"
    return r + "</section>"


def cambia_temi(req):
    m = req.scope["modulo"]
    op, tm = m.get("op", ""), temi.leggi()
    no = lambda x, altro="": pagina(req, x, 409)
    if op == "salva":
        dati = {"op": op, "id": m.get("id", ""), "nome": m.get("nome", ""), "come": " ".join(m.get("come", "").split()), "formato": m.get("formato", ""), "acceso": m.get("acceso") == "si"}
    elif op == "togli":
        dati = {"op": op, "id": m.get("id", "")}
    elif op == "piano":
        dati = {"op": op, "giorni": [m.get(f"g{k}", "") for k in range(7)]}
    elif op == "assegna":
        prima = {v["chiave"]: v["tema"] for v in temi.video(tm)}
        dati = {"op": op, "voci": {k[2:]: x for k, x in m.items() if k.startswith("v.") and k[2:] in prima and x != prima[k[2:]] and (x or temi.uno(tm, prima[k[2:]]))}}
        if not dati["voci"]:
            return RedirectResponse("/consigli#temi", 303)
    else:
        raise HTTPException(404)
    try:
        temi.cambia(tm, dati)                             # la copia letta adesso: per dire subito cosa non va. Scrive solo l'operaio
    except temi.No as e:
        return no(str(e))
    return manda(req, "temi", dati, no=no)


# ---- la pagina ----
def pagina(req, errore="", stato=200, chi="", scelto=None, conferma=""):
    q, ai, g = C.quadro(), quadro(), req.scope["gettone"]
    req.scope["sezione"] = "/consigli"
    report = salvati()
    primo = scelto or (report[0] if report else None)
    in_corso = next((v for v in tutte() if v.get("compito") == "rapporto" and v["stato"] in ("coda", "in_corso")), None)
    if in_corso:
        genera = f'<p role="status">Sto scrivendo un report. <a href="/ai/{in_corso["id"]}">Guarda a che punto è</a>.</p>'
    elif not scrivi.usabili(ai):
        genera = "<p>Prima serve un servizio che scriva: Gemini ha un livello gratuito, oppure un modello sul tuo PC.</p><p class='lancio'><a class='bottone' href='/collegamenti/nuovo'>Collega un servizio</a></p>"
    else:
        genera = f'<form method="post" action="/consigli/genera" class="modulo largo"><input type="hidden" name="gettone" value="{g}">{scrivi.scelta(ai, chi, di_serie)}<button>Genera consigli</button></form>'
    altri = [r for r in report if primo and r.id != primo.id]
    return C.mostra(req, f"""{in_cima(q, g)}<h1>Consigli</h1><p class="nota"><a href="#temi">Vai ai temi</a></p>{allarmi(ai)}{f"<div class='allarme' role='alert'><p>{t(errore)}</p></div>" if errore else ""}{conferma}
<section id="genera"><h2>Nuovo report</h2><p>L'AI che scegli legge i dati che il programma ha già sul PC: numeri di YouTube e TikTok, cosa è uscito, dove e quando, i video in preparazione, i problemi e i consumi. Password, chiavi, indirizzi e percorsi non partono.</p>{genera}</section>
{mostra_report(primo, g) if primo else "<p>Non c'è ancora nessun report.</p>"}
{'<section><h2>Report di prima</h2><ul class="lavori">' + "".join(f'<li class="fatto"><b><a href="/consigli/{r.id}">Report, {quando(r.ora)}</a></b><span class="esito">{t(r.nome)}</span></li>' for r in altri) + "</ul></section>" if altri else ""}
{sezione_temi(g, primo)}
<section id="consigli"><div id="idee"><h2>Idee dalle ultime uscite</h2><p class="nota">Si preparano da sole una volta alla settimana, coi numeri letti da YouTube.</p>{numeri.consigli(numeri.leggi_consigli(), g, C.ferma("consigli", q))}</div></section>
{fascia(q, ai)}""", stato)


def elenco(req):
    return pagina(req)


def uno(req):
    r = leggi_report(req.path_params["id"])
    if not r:
        raise HTTPException(404)
    return pagina(req, scelto=r)


def genera(req):
    m = req.scope["modulo"]
    chi = scrivi.chi_scrive(m)
    if not chi:
        return pagina(req, "Scegli chi scrive.", 409)
    ai = quadro()
    v = cerca(chi["id"], ai)
    if v["servizio"] in MUTI:
        return pagina(req, "Quel servizio non scrive testi: scegline un altro.", 409)
    dati, guardato = raccogli(C.quadro(), ai)
    if niente(dati):
        return pagina(req, "Non c'è ancora niente da leggere: servono almeno un video o un progetto.", 409, m.get("chi", ""))
    if v["tipo"] == "pagamento" and m.get("spendo") != m.get("chi"):      # il si' vale per quella chiave e quel modello: cambiata la scelta, si richiede
        x = costo(ai, chi, dati)
        quanto = f"Al massimo circa {soldi(x)}, stima." if x is not None else "Il prezzo di questo modello non lo so: guardalo sul sito del servizio prima di dire sì."
        return pagina(req, chi=m.get("chi", ""), conferma=(
            f'<div class="allarme" role="alert"><p><b>«{t(v["nome"])}» è a pagamento.</b> {t(quanto)}</p><form method="post" action="/consigli/genera"><input type="hidden" name="gettone" value="{req.scope["gettone"]}">'
            f'<input type="hidden" name="chi" value="{t(m.get("chi", ""))}"><button name="spendo" value="{t(m.get("chi", ""))}">Sì, genera e paga</button></form><p><a href="/consigli">No, torna indietro</a></p></div>'))
    return manda(req, "scrivi", chi | {"compito": "rapporto", "dati": dati}, foglio={"guardato": guardato}, no=lambda x, altro="": pagina(req, x, 409, m.get("chi", "")))


def butta(req):
    i = req.scope["modulo"].get("report", "")
    if not leggi_report(i):
        raise HTTPException(404)
    return manda(req, "butta", {"report": i}, no=lambda x, altro="": pagina(req, x, 409))


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/consigli", elenco), Route("/consigli/genera", genera, methods=["POST"]), Route("/consigli/butta", butta, methods=["POST"]), Route("/consigli/temi", cambia_temi, methods=["POST"]), Route("/consigli/{id}", uno)]
