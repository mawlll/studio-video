"""Pagine «Collegamenti»: chiavi dei servizi, conti, procedura guidata. La chiave entra e basta: qui si chiude in una busta che apre solo l'operaio,
non si riscrive in nessuna pagina, non finisce in coda, registri o errori. Tutto il resto si legge da esiti/collegamenti.json, scritto dall'operaio."""
import asyncio, re, secrets, threading, time
from datetime import datetime
from html import escape as t
from types import SimpleNamespace
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse
from starlette.routing import Route
import abbonamento, account, scadenza
from avvisi import log
from busta import riconosci, sigilla
from comune import AZIONI_AI, ESITI, ESITI_AI, IDCHIAVE, RICHIESTA, RICHIESTE_AI, Rotto, battito, leggi_json, scrivi_json
from guide import LETTE, LOCALI, SERVIZI
import immagini_pagina, instagram_pagina, tiktok_pagina
from immagini_pagina import CON_CHIAVE, MUTI
from pagine import ROMA, quando
from sicurezza import leggi_accesso

C, _uno = SimpleNamespace(), threading.Lock()
PUBBLICA = ("telegram", "buffer")                    # dove vanno i video: il loro gruppo in Collegamenti, con YouTube
GRATIS = ("gemini", *MUTI)                          # come app/chiavi.py: gli altri non hanno un livello gratuito
GOOGLE = r'^ya29\.|"ya29\.|refresh_token|^"?1//0|^4/0[\w-]'      # accessi di Google, non chiavi. Come app/chiavi.py
OPENAI = r'^eyJ[\w-]+\.[\w-]+\.|"auth_mode"|"id_token"|"account_id"|^rt_[\w-]{20}'      # accesso di un conto ChatGPT (gettoni o auth.json), non una chiave. Come app/chiavi.py
TIPI = {"gratuita": "Gratuita", "pagamento": "A pagamento", "locale": "Su questo PC", "abbonamento": "Abbonamento"}
ERRORI = {"chiave": "chiave non riconosciuta", "permesso": "chiave rifiutata", "credito": "credito esaurito", "tetto_servizio": "tetto del sito raggiunto", "modello": "modello non disponibile",
          "quota": "richieste di oggi finite", "troppe": "troppe richieste insieme", "carico": "servizio in difficoltà", "rete": "non si raggiunge", "risposta": "risposta strana", "memoria": "memoria della scheda piena",
          "occupata": "programma o memoria occupati", "formato": "testo da buttare", "rifiuto": "il modello ha rifiutato", "richiesta": "richiesta non accettata", "accesso": "abbonamento non collegato", "limite": "limite del piano raggiunto"}


# ---- dati ----
def quadro():
    """Quello che ha scritto l'operaio. Se manca o non si legge: vuoto, e lo si dice."""
    try:
        q = leggi_json(ESITI / "collegamenti.json", 4 << 20)
    except Rotto:
        q = None
    return q or {"ora": 0, "pubblica": None, "collegamenti": [], "conti": None, "modelli": {}, "guasto": None}


def voci():
    for k in range(3):                                   # come per il battito: un attimo illeggibile non e' un elenco vuoto
        try:
            return (leggi_json(ESITI / "ai.json", 4 << 20) or {"voci": []})["voci"]
        except (Rotto, KeyError):
            k < 2 and time.sleep(.05)
    return []


def in_coda():
    """Non ancora prese: solo id e azione. Il contenuto puo' essere una busta e non serve a nessuna pagina."""
    r = []
    try:
        nomi = sorted(x.name[:-5] for x in RICHIESTE_AI.iterdir() if x.name.endswith(".json") and RICHIESTA.fullmatch(x.name[:-5]))
    except OSError:
        return []
    for i in nomi:
        try:
            d = leggi_json(RICHIESTE_AI / f"{i}.json", 1 << 20)
        except Rotto:
            continue
        if d and d.get("azione") in AZIONI_AI:
            r.append({"id": i, "azione": d["azione"], "chi": d.get("chi"), "nome": "", "stato": "coda", "testo": "", "compito": (d.get("dati") or {}).get("compito", "")})
    return r


_appena = {}                                             # mandate da questa pagina negli ultimi secondi


def tutte():
    """Prima la fila e poi gli esiti: una richiesta va dall'una agli altri. Fra le due, per un attimo, non c'e' da nessuna parte
    (l'operaio la toglie prima di lavorarla): in quel momento la si conosce da `_appena`, altrimenti la sua pagina sarebbe un 404."""
    coda, v = in_coda(), voci()
    for i in [i for i, x in list(_appena.items()) if time.monotonic() > x["fino"]]:
        _appena.pop(i, None)
    viste = {x["id"] for x in v}
    coda = [x for x in coda if x["id"] not in viste]
    viste |= {x["id"] for x in coda}
    return v + coda + [x for i, x in list(_appena.items()) if i not in viste]


def segni():
    """Per /stato.json: a che punto sono le ultime richieste, senza testi."""
    return {v["id"]: v["stato"] for v in tutte()[-12:]}


def cerca(i, q=None):
    v = next((x for x in (q or quadro())["collegamenti"] if x["id"] == i), None)
    if not v:
        raise HTTPException(404)
    return v


def manda(req, azione, dati, chi=None, foglio=None, no=None):
    """La richiesta in fila, o la pagina che dice perche' no. Una scrittura per volta: due clic non costano due volte.
    `no(motivo, altro)`: la pagina da ridare, per chi ha dei testi da non perdere; `altro` e' HTML pronto."""
    no = no or (lambda x, altro="": C.rifiuto(req, x, via=f"/collegamenti/{chi}" if chi else "/collegamenti"))
    with _uno:
        vive = [v for v in tutte() if v["stato"] in ("coda", "in_corso")]
        if not battito(ESITI / "battito.json"):
            return no("L'operaio è spento: va riacceso dal PC.")
        if azione == "scrivi" and (v := next((v for v in vive if v["azione"] == "scrivi"), None)):
            return no("Sto già scrivendo un altro testo: una scrittura per volta. Quando ha finito riprova da qui.", f"<p><a href='/ai/{v['id']}' target='_blank' rel='noopener'>Guarda a che punto è</a></p>")
        if len(vive) >= 10:
            return no("Ci sono già troppe richieste in fila: aspetta un momento.")
        i = f"{time.time_ns():019d}-{secrets.token_hex(8)}"
        try:
            RICHIESTE_AI.mkdir(exist_ok=True)
            scrivi_json(RICHIESTE_AI / f"{i}.json", {"azione": azione, "quando": time.time(), "dati": dati} | ({"chi": chi} if chi else {}) | ({"foglio": foglio} if foglio else {}), 3)
        except OSError:
            log.error("richiesta dei testi non scritta", exc_info=True)
            return no("Non riesco a salvare la richiesta sul PC. Riprova fra poco.")
        _appena[i] = {"id": i, "azione": azione, "chi": chi, "nome": "", "stato": "coda", "testo": "", "compito": dati.get("compito") or "", "fino": time.monotonic() + 10}
    return RedirectResponse(f"/ai/{i}", 303)


# ---- numeri ----
def migliaia(n):
    return f"{int(n or 0):,}".replace(",", ".")


def soldi(x, cifre=4):
    """Dollari: i prezzi dei servizi sono quelli. Le frazioni di centesimo contano, una richiesta costa meno di uno."""
    x = float(x or 0)
    return (f"{x:.2f}" if x == 0 or x >= 1 or round(x, 2) == round(x, cifre) else f"{x:.{cifre}f}").replace(".", ",") + " $"


def orario(iso):
    try:
        d = datetime.fromisoformat(iso).astimezone(ROMA)
    except (TypeError, ValueError):
        return ""
    oggi = datetime.now(ROMA).date()
    return f"{'oggi' if d.date() == oggi else 'domani' if (d.date() - oggi).days == 1 else f'il {d.day}/{d.month}'} alle {d:%H:%M}"


def servizio(v):
    return SERVIZI[v["servizio"]]["nome"] if v["servizio"] in SERVIZI else abbonamento.nome(v["id"]) if v["tipo"] == "abbonamento" else "Modelli su questo PC"


def per_la_voce(q):
    """(c'e' una chiave Gemini gratuita, ce n'e' una a pagamento usabile per la voce). None = non si sa ancora. Come app/voce.py: una detta gratuita
    ma gia' stata a pagamento puo' costare; una col tetto a zero non si usa."""
    if not q["ora"] or q["guasto"]:
        return None
    g = [v for v in q["collegamenti"] if v["servizio"] == "gemini"]
    paga = [v for v in g if v["tipo"] == "pagamento" or v.get("pagata")]
    return len(paga) < len(g), any((v.get("origine") == "file" or v.get("voce")) and v.get("tetto_giorno") != 0 for v in paga)


def guasto(g):
    """Credito a zero: la chiave va bene, basta ricaricare. Non si dice «non funziona»."""
    return "credito esaurito" if g == "credito" else "non funziona"


def segno(v, c=None):
    return (f'<span class="stato controllare">{guasto(c["guasta"]).capitalize()}</span>' if c and c.get("guasta") else "") + (f'<span class="stato">{TIPI[v["tipo"]]}</span>' if v["servizio"] not in MUTI else "") + ('<span class="stato pronto">Predefinita per i testi</span>' if v["predefinita"] else "")


def finale(v):
    """Le ultime tre lettere, per riconoscerla. L'elenco scritto da una versione di prima non le ha: niente."""
    return f'finisce con <b>...{t(v["ultime3"])}</b>' if v.get("ultime3") else ""


def leva(req, v):
    """«Togli» accanto alla chiave (poi si conferma), o perche' da qui non si puo'."""
    if v["modificabile"]:
        return f'<form method="post" action="/collegamenti/azione"><input type="hidden" name="gettone" value="{req.scope["gettone"]}"><input type="hidden" name="chi" value="{v["id"]}"><button class="via" name="cosa" value="togli" aria-label="Togli {t(v["nome"])}">Togli</button></form>'
    if v["origine"] != "file":
        return ""
    return "<p class='nota'>" + ("Sta nel file segreti/telegram.env sul PC: si toglie lì, <a href='/aiuto#telegram'>come si fa</a>." if v["servizio"] == "telegram" else "Sta nel file .env sul PC: si toglie lì, <a href='/aiuto#env'>come si fa</a>.") + "</p>"


def di_buffer(q):
    """Su quali canali si va. Instagram si nomina solo se in Buffer c'e' un suo canale."""
    ig = f"Instagram: {instagram_pagina.dove(q)}" if instagram_pagina.chiave_di(q) else ""
    return " ".join(x for x in (tiktok_pagina.dove(q) if tiktok_pagina.chiave_di(q) or not ig else "", ig) if x)


def scelte_buffer(q, g):
    return tiktok_pagina.scegli_canale(q, g) + instagram_pagina.scegli_canale(q, g)


def riga_conto(v, c):
    """Una frase: oggi, quanto resta, quando riparte."""
    if v["servizio"] == "telegram":
        return "Non scrive testi: manda i post sul canale."
    if v["servizio"] == "buffer":
        return "Non scrive testi: manda gli Short su TikTok e Instagram."
    if v["servizio"] in CON_CHIAVE:
        return CON_CHIAVE[v["servizio"]]
    if not c:
        return "Conti non disponibili."
    o = c["oggi"]
    guasta = ""
    if c.get("guasta") and c["ultimo_errore"]:
        che, poi = ("Credito esaurito", "Ricaricalo sul sito del servizio, poi") if c["guasta"] == "credito" else (f"Non funziona: {ERRORI.get(c['guasta'], 'errore')}", "Sistemata,")
        guasta = f"<b>{che}</b>, {quando(c['ultimo_errore']['ts'])}. {poi} premi «Prova». "
    r = guasta + f"Oggi {migliaia(o['richieste'])} {'richiesta' if o['richieste'] == 1 else 'richieste'} di testo"
    if v["tipo"] == "pagamento":
        r += f", {soldi(o['spesa'])} spesi" + (f" su {soldi(o['tetto'])}: restano {soldi(o['resta'])}" if o["tetto"] is not None else ", nessun tetto al giorno")
    elif v["tipo"] == "locale":
        r += ", gratis"
    elif v["tipo"] == "abbonamento":
        r += f", {migliaia(o['token_entrata'] + o['token_uscita'])} token: compresi nel piano"
    if (voce := c.get("voce")) and voce["resta"] is not None:
        r += f"; voce, {'resta circa 1 lettura' if voce['resta'] == 1 else f"restano circa {voce['resta']} letture"} su {voce['limite']}"
    return r + "." + (" <b>Finita per oggi.</b>" if c["esaurita"] else "")


def tabella(v, c):
    o, m = c["oggi"], c["mese"]
    paga = v["tipo"] == "pagamento"
    righe = [("Richieste di testo", *(migliaia(x["richieste"]) for x in (o, m))), ("Token letti", *(migliaia(x["token_entrata"]) for x in (o, m))),
             ("Token scritti", *(migliaia(x["token_uscita"]) for x in (o, m)))]
    if v["tipo"] != "abbonamento":
        righe += [("Spesa stimata", *(soldi(x["spesa"]) for x in (o, m)))]
    if paga:
        righe += [("Tetto", *(soldi(x["tetto"]) if x["tetto"] is not None else "nessuno" for x in (o, m))), ("Quanto resta", *(soldi(x["resta"]) if x["resta"] is not None else "senza limite" for x in (o, m)))]
    if v["tipo"] == "locale":
        righe += [("Tempo di lavoro", *(f"{x['secondi'] / 60:.1f} min".replace(".", ",") for x in (o, m)))]
    righe += [("Errori", *(migliaia(x["errori"]) for x in (o, m)))]
    r = '<table class="conti"><tr><th scope="col"></th><th scope="col">Oggi</th><th scope="col">Questo mese</th></tr>' + "".join(f'<tr><th scope="row">{a}</th><td>{b}</td><td>{d}</td></tr>' for a, b, d in righe) + "</table>"
    if paga and o["tetto"]:
        r += f'<progress max="{o["tetto"]}" value="{min(o["spesa"], o["tetto"])}" aria-label="Spesa di oggi sul tetto"></progress>'
    note = []
    if voce := c.get("voce"):
        note.append(f"Voce dei video con questa chiave: {voce['richieste_oggi']} {'lettura' if voce['richieste_oggi'] == 1 else 'letture'} oggi" + (f", ne restano circa {voce['resta']} su {voce['limite']}" if voce["resta"] is not None else f", {soldi(voce['spesa_oggi'])} oggi e {soldi(voce['spesa_mese'])} nel mese, già dentro la spesa") + ".")
    if v["servizio"] == "gemini" and paga and v["origine"] == "pagina":
        note.append("Voce dei video: " + ("si usa anche questa, quando le gratuite sono finite." if v.get("voce") else "questa chiave non si usa. Si accende nelle impostazioni qui sotto."))
    if c.get("insieme", 1) > 1:
        note.append(f"Il tetto al giorno è uno solo per tutte le {c['insieme']} chiavi a pagamento del file .env.")
    if v["servizio"] == "gemini" and v["tipo"] == "gratuita":
        note.append("Quante richieste di testo restano non si sa: Google non pubblica il limite.")
    if v["tipo"] == "abbonamento":
        note += abbonamento.note(v["id"])
    if c["azzeramento"]:
        note.append(f"I conti di oggi ripartono {orario(c['azzeramento'])}.")
    if o["stimate"] or m["stimate"]:
        note.append(f"Risposte perse, contate con la stima più alta: {m['stimate']} nel mese.")
    if m["senza_prezzo"]:
        note.append(f"Richieste con un modello di cui non si conosce il prezzo: {m['senza_prezzo']} nel mese, non sono nella spesa.")
    note.append(f"Ultimo uso: {quando(c['ultimo_uso'])}." if c["ultimo_uso"] else "Mai usata da qui.")
    if e := c["ultimo_errore"]:
        note.append(f"Ultimo errore: {ERRORI.get(e['tipo'], 'altro')}, {quando(e['ts'])}.")
    return r + "".join(f"<p>{x}</p>" for x in note)


def conti_di(q):
    return {c["id"]: c for c in (q["conti"] or {}).get("chiavi", [])}


def quanto(x):
    """«3 testi, 1 lettura, 0,12 $» da una riga di conti."""
    n, l = x["richieste"], x["voce"]
    return f"{migliaia(n)} {'testo' if n == 1 else 'testi'}, {migliaia(l)} {'lettura' if l == 1 else 'letture'} della voce, {soldi(x['spesa'])}"


def totale(q):
    """Tutte le chiavi, tolte comprese: togliere una chiave non fa sparire quello che ha speso."""
    c = q["conti"] or {}
    if not c.get("totale"):
        return ""
    m = c.get("massimi") or {}
    tetto = f" Tutte le chiavi messe da qui, insieme, non passano mai {soldi(m['giorno'])} al giorno e {soldi(m['mese'])} al mese: si cambia solo <a href='/aiuto#env'>sul PC</a>." if m else ""
    return f"<p class='somma'><b>Totale del mese: {soldi(c['totale']['mese']['spesa'])}</b>, stimato. Oggi {quanto(c['totale']['oggi'])}.{tetto}</p>"


def canale(q):
    """(si puo' mandare, frase). Il canale si sceglie solo sul PC: qui si vede quale."""
    if "canale" not in q:
        return True, ""
    if q["canale"]:
        return True, f"I post vanno su <b>{t(q['canale'])}</b>."
    return False, ("Il canale scritto in .env non è valido" if q["canale"] == "" else "Canale non scelto") + ": finché manca i post non partono e non si tolgono. <a href='/aiuto#telegram'>Come si sceglie</a>."


STIMA = "Sono stime contate da questo programma. La fattura vera è sul sito di ogni servizio."


# ---- pagine ----
def allarmi(q):
    r = ""
    if not battito(ESITI / "battito.json"):
        r += "<p class='allarme'>L'operaio è spento: si può guardare, ma non cambiare niente. Va riacceso dal PC.</p>"
    if q["guasto"]:
        r += f"<p class='allarme'>{t(q['guasto'])}</p>"
    if x := (q["conti"] or {}).get("dimenticati"):
        r += f"<p class='allarme'>Spese non contate: {t(' e '.join(map(str, x)))} {'è ancora' if len(x) == 1 else 'sono ancora'} nella cartella uscite, di prima. I tetti non ne tengono conto. Sul PC lancia avvia: sposta i registri nella cartella conti.</p>"
    return r


def elenco(req):
    q = quadro()
    c, r, foto, fuori = conti_di(q), "", "", ""
    for v in q["collegamenti"]:
        x = (f'<li><h3><a href="/collegamenti/{v["id"]}">{t(v["nome"])}</a></h3><p class="chi_e">{servizio(v)}{", " + finale(v) if finale(v) else ""}{(", messo sul PC" if v["servizio"] == "telegram" else ", messa sul PC") if v["origine"] == "file" else ""}</p>'
              f'<p class="segni">{segno(v, c.get(v["id"]))}</p><p>{f"<b>{abbonamento.come(abbonamento.di(q, v['id']))}.</b> " if v["tipo"] == "abbonamento" else ""}{riga_conto(v, c.get(v["id"]))}{" " + canale(q)[1] if v["servizio"] == "telegram" else " " + di_buffer(q) if v["servizio"] == "buffer" else ""}</p>{scade(v)}{leva(req, v)}</li>')
        if v["servizio"] in CON_CHIAVE:
            foto += x
        elif v["servizio"] in PUBBLICA:
            fuori += x
        else:
            r += x
    pronto = "<p>L'elenco non è ancora pronto: ricarica fra qualche secondo.</p>"
    r = f'<ul class="chiavi">{r}</ul>' if r else "<p>Ancora nessun servizio. Per montare i video non serve: serve per farsi scrivere i testi e per la voce.</p>" if q["ora"] else pronto
    fuori = f'<ul class="chiavi">{fuori}</ul>' if fuori else "<p>Telegram e TikTok non sono ancora collegati: <a href='/collegamenti/nuovo#pubblicazione'>collegali qui</a>.</p>" if q["ora"] else pronto
    altro = ""
    via = ((q["conti"] or {}).get("scollegate") or {}).get("mese")
    if via and (via["richieste"] or via["voce"] or via["spesa"]):
        altro += f"<p class='nota'>Chiavi tolte, questo mese: {quanto(via)}. Sono già nel totale.</p>"
    return C.mostra(req, f"""{allarmi(q)}<h1>Collegamenti</h1><p class="lancio"><a class="bottone" href="/collegamenti/nuovo">Collega un servizio</a></p>
<section class="gruppo" id="ai"><h2>Servizi AI</h2>{totale(q)}{r}
<p class="nota">{STIMA}{f" Prezzi letti a {t(q['conti']['prezzi_letti'])}. Aggiornato {quando(q['ora'])}." if q["conti"] else ""}</p>{altro}</section>
{immagini_pagina.gruppo(q, req.scope["gettone"], foto)}
<section class="gruppo" id="pubblicazione"><h2>Pubblicazione</h2>{fuori}<h3>YouTube</h3><p>Il canale si collega dal PC, una volta sola: <a href="/aiuto#youtube">ecco i passi</a>.</p></section>""")


def scade(v):
    return f"<p>{x}</p>" if v["servizio"] == "buffer" and (x := scadenza.frase(v)) else ""


def tetti(v=None, gemini=False):
    g, m = (v["tetto_giorno"], v["tetto_mese"]) if v and v["tipo"] == "pagamento" else (.5, 5)
    f = lambda x: "" if x is None else f"{x:g}".replace(".", ",")
    voce = f"""<label class="casella"><input type="checkbox" name="voce" value="si"{" checked" if v and v.get("voce") else ""}> Usala anche per la voce dei video, quando le chiavi gratuite sono finite</label>""" if gemini else ""
    return f"""<fieldset data-solo="pagamento"><legend>Tetto di spesa, in dollari</legend><p class="nota">Vale solo per le chiavi a pagamento. Arrivati lì, da qui non parte più niente.</p>
<div class="fila"><label>Al giorno<input name="tetto_giorno" inputmode="decimal" value="{f(g)}" maxlength="8"></label><label>Al mese<input name="tetto_mese" inputmode="decimal" value="{f(m)}" maxlength="8"></label></div>{voce}</fieldset>"""


def data_scadenza(v):
    """Il campo per correggere la scadenza: proposta quella che si stima."""
    if v["servizio"] != "buffer" or not (x := scadenza.di(v)):
        return ""
    return (f'<label>La chiave scade il<input type="date" name="scade" value="{x[0].isoformat()}"></label>'
            "<p class='nota'>Buffer non lo dice ai programmi: è un anno da quando l'hai incollata. Se in Buffer hai scelto un'altra durata (30 giorni è quella di serie), scrivi qui la data che leggi là.</p>")


def scheda(req, avviso="", stato=200):
    i = req.path_params.get("id") or req.scope["modulo"].get("chi", "")
    q = quadro()
    v, g = cerca(i, q), req.scope["gettone"]
    c = conti_di(q).get(i)
    bottone = lambda cosa, testo, piano=True: f'<form method="post" action="/collegamenti/azione"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="chi" value="{i}"><button name="cosa" value="{cosa}"{" class=piano" if piano else ""}>{testo}</button></form>'
    tele, muta = v["servizio"] == "telegram", v["servizio"] in MUTI
    r = f'<div class="fila bottoni">{bottone("prova", "Prova", False)}{"" if muta else bottone("modelli", "Aggiorna i modelli")}' + ("" if muta else bottone("lascia", "Non è più la predefinita") if v["predefinita"] else bottone("predefinita", "Usa come predefinita")) + "</div>"
    if m := q["modelli"].get(i):
        r += ('<section><h2>Modelli per i testi</h2><ul class="modelli">' + "".join(f"<li><b>{t(x['id'])}</b> {'consigliato, ' if x['consigliato'] else ''}{'gratis, resta sul PC' if v['tipo'] == 'locale' else 'compreso nel piano' if v['tipo'] == 'abbonamento' else 'prezzo non noto' if x['entrata'] is None else ('gratis entro i limiti; a pagamento ' if v['tipo'] == 'gratuita' else '') + f'{soldi(x["entrata"])} letti e {soldi(x["uscita"])} scritti per milione di token'}</li>" for x in m[:40 if v["tipo"] == "abbonamento" else 12])
              + "</ul>" + (f"<p class='nota'>E altri {len(m) - 12}.</p>" if len(m) > 12 else "") + "</section>")
    if v["modificabile"]:
        solo = v["servizio"] not in GRATIS
        r += f"""<section><h2>Impostazioni</h2><form method="post" action="/collegamenti/azione" class="modulo"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="chi" value="{i}">
<label>Nome<input name="nome" value="{t(v["nome"])}" maxlength="40" required></label>{data_scadenza(v)}{"" if muta else tipo(v["tipo"], solo) + tetti(v, v["servizio"] == "gemini")}<button name="cosa" value="modifica">Salva</button></form></section>
<section><h2>Togli</h2><p>Da qui sparisce la chiave. Sul sito del servizio resta valida: {t(SERVIZI[v["servizio"]]["spegni"])}</p>{bottone("togli", "Togli questa chiave")}</section>"""
    elif v["tipo"] == "abbonamento":
        p = abbonamento.di(q, i)
        r += f"<section><h2>Abbonamento</h2><p><b>{abbonamento.come(p)}.</b> {abbonamento.frase(p, i)}</p><p>Si collega e si scollega solo dal PC: <a href='/collegamenti/nuovo/{v['servizio']}'>ecco i passi</a>.</p></section>"
    elif v["origine"] == "file":
        r += "<p class='nota'>Questo bot sta in un file sul PC: si cambia o si toglie lì (<a href='/aiuto#telegram'>come si fa</a>).</p>" if tele else "<p class='nota'>Questa chiave sta in un file sul PC: nome, tetto e rimozione si cambiano lì, nel file .env (<a href='/aiuto#env'>come si fa</a>). Resta valida anche senza questa pagina.</p>"
    else:
        r += "<p class='nota'>L'indirizzo si cambia solo sul PC, nel file .env: <a href='/aiuto#env'>come si fa</a>.</p>"
    if v["servizio"] in SERVIZI and (x := SERVIZI[v["servizio"]]["tetto"]):
        r += f'<p class="nota">Metti un tetto anche sul sito: <a href="{x[0]}" target="_blank" rel="noreferrer noopener">{SERVIZI[v["servizio"]]["nome"]}</a>, {t(x[1])}.</p>'
    dati = f"<p>{canale(q)[1]}</p>" if tele else f"<p>{di_buffer(q)}</p>{scelte_buffer(q, g)}" if v["servizio"] == "buffer" else f"<p>{CON_CHIAVE[v['servizio']]}</p>" if muta else f'<section><h2>Conti</h2>{tabella(v, c) if c else "<p>Conti non disponibili.</p>"}{"" if v["tipo"] == "abbonamento" else f'<p class="nota">{STIMA}</p>'}</section>'
    dati = scade(v) + dati
    return C.mostra(req, f"""{allarmi(q)}{f"<p class='allarme' role='alert'>{t(avviso)}</p>" if avviso else ""}<p class="indietro"><a href="/collegamenti">Collegamenti</a></p><h1>{t(v["nome"])}</h1>
<p class="chi_e">{servizio(v)}{", " + finale(v) if finale(v) else ""}</p><p class="segni">{segno(v, c)}</p>{f"<p class='allarme'>{riga_conto(v, c)}</p>" if c and c.get("guasta") else ""}{dati}{r}""", stato)


def tipo(ora, solo):
    if solo:
        return '<input type="hidden" name="tipo" value="pagamento">'
    return ('<fieldset><legend>Che chiave è</legend>' + "".join(f'<label class="casella"><input type="radio" name="tipo" value="{k}"{" checked" if k == ora else ""}> {x}</label>' for k, x in
            (("gratuita", "Gratuita: il progetto Google non ha la fatturazione"), ("pagamento", "A pagamento: il progetto Google ha la fatturazione attiva"))) + "</fieldset>")


def gia(k, q, c):
    """La spunta su un servizio gia' collegato. Se nessuna chiave funziona, niente spunta: lo si dice."""
    v = [x for x in q["collegamenti"] if (x["tipo"] == "locale" if k == "locale" else x["servizio"] == k)]
    if not v:
        return ""
    guai = [g for x in v if (g := (c.get(x["id"]) or {}).get("guasta"))]
    vuote = guai.count("credito")
    rotte = len(guai) - vuote
    if len(guai) == len(v):
        return f'<em class="gia rotta">Collegato, {"ma non funziona" if rotte else "credito esaurito"}</em>'
    n = [sum(x["tipo"] == y for x in v) for y in ("gratuita", "pagamento")]
    quante = "" if k == "locale" or k in MUTI else ": " + " e ".join(y for y in (n[0] and f"{n[0]} {'chiave gratuita' if n[0] == 1 else 'chiavi gratuite'}", n[1] and f"{n[1]} a pagamento") if y)
    return f'<em class="gia">Già collegato{quante}{f", {rotte} non funziona" if rotte == 1 else f", {rotte} non funzionano" if rotte else ""}{f", {vuote} con credito esaurito" if vuote else ""}</em>'


def chiavette(req, k, q):
    """Le chiavi di un servizio, sotto il suo nome: come si chiama, che tipo e', come finisce, e come si toglie."""
    r = "".join(f'<li><p><b>{t(v["nome"])}</b><small>{"Token del bot" if k == "telegram" else TIPI[v["tipo"]]}{", " + finale(v) if finale(v) else ""}</small></p>{leva(req, v)}</li>' for v in q["collegamenti"] if v["servizio"] == k)
    return f'<ul class="chiavette">{r}</ul>' if r else ""


def scegli(req):
    """Passo 1. Tutti i passi sono pagine: si salta avanti e indietro quando si vuole."""
    q = quadro()
    c = conti_di(q)
    r, fuori = "", ""
    for k, s in SERVIZI.items():
        if k in CON_CHIAVE:
            continue
        x = f'<li><a href="/collegamenti/nuovo/{k}"><b>{s["nome"]}</b><span>{s["per"]}</span>{gia(k, q, c)}</a>{chiavette(req, k, q)}</li>'
        if k in PUBBLICA:
            fuori += x
            continue
        r += x
        for i, p in abbonamento.PIANI.items():
            if p["accanto"] == k:
                r += abbonamento.scelta(q, i)
    return C.mostra(req, f"""{passi(1)}<h1>Quale servizio?</h1><p>Se non sai da dove partire: Gemini, gratis, fa sia i testi sia la voce.</p>
<section class="gruppo" id="ai"><h2>Servizi AI</h2><ul class="scelte">{r}<li><a href="/collegamenti/nuovo/locale"><b>Ollama e altri programmi sul PC</b><span>Testi. Gratis, i testi non escono di casa.</span>{gia("locale", q, c)}</a></li></ul></section>
<section class="gruppo">{immagini_pagina.scelte(SERVIZI, lambda k: gia(k, q, c), lambda k: chiavette(req, k, q))}</section>
<section class="gruppo" id="pubblicazione"><h2>Pubblicazione</h2><ul class="scelte">{fuori}</ul><p class='nota'>YouTube si collega dal PC: <a href="/aiuto#youtube">ecco i passi</a>.</p></section>""")


def passi(n, s=""):
    nomi = [("Servizio", "/collegamenti/nuovo"), ("Crea il bot" if s == "telegram" else "Crea la chiave", f"/collegamenti/nuovo/{s}"), ("Incolla", f"/collegamenti/nuovo/{s}/chiave"), ("Prova", "")]
    return '<ol class="tappe">' + "".join(f'<li{" aria-current=step" if i == n else ""}>' + (f'<a href="{v}">{x}</a>' if v and i != n and (s or i == 1) else x) + "</li>" for i, (x, v) in enumerate(nomi, 1)) + "</ol>"


def guida(req):
    """Passo 2."""
    k = req.path_params["servizio"]
    if k == "locale":
        q, g = quadro(), req.scope["gettone"]
        qui = [v for v in q["collegamenti"] if v["tipo"] == "locale"]
        prove = "".join(f'<li><form method="post" action="/collegamenti/azione"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="chi" value="{v["id"]}"><button name="cosa" value="prova">Prova {t(v["nome"])}</button></form></li>' for v in qui)
        return C.mostra(req, f"""<p class="indietro"><a href="/collegamenti/nuovo">Scegli un altro servizio</a></p><h1>Modelli sul tuo PC</h1><ul class="punti_">{"".join(f"<li>{t(x)}</li>" for x in LOCALI["prima"])}</ul>
<ol class="istruzioni">{"".join(f"<li>{t(x)}</li>" for x in LOCALI["passi"])}</ol><ul class="bottoni">{prove or "<li>Nessun indirizzo impostato sul PC.</li>"}</ul><p class="nota">Dov'è il file .env e come si cambia: <a href="/aiuto#env">Aiuto</a>.</p>""")
    if k in abbonamento.SERVIZI:
        return abbonamento.guida(req, C, quadro(), abbonamento.SERVIZI[k])
    if k not in SERVIZI:
        raise HTTPException(404)
    s = SERVIZI[k]
    passo = lambda x: f"<li>{t(x)}</li>" if isinstance(x, str) else f'<li><b>{t(x[0])}</b><br>{t(x[1])}{f"""<br><a href="{x[2]}" target="_blank" rel="noreferrer noopener">{t(x[3])}</a>""" if len(x) > 2 else ""}</li>'
    return C.mostra(req, f"""{passi(2, k)}<h1>{s.get("titolo") or s["nome"] + ": crea " + ("il bot" if k == "telegram" else "la chiave")}</h1><div class="prima"><h2>Prima di cominciare</h2><ul class="punti_">{"".join(f"<li>{t(x)}</li>" for x in s["prima"])}</ul></div>
{f"""<p class="lancio"><a class="bottone piano" href="{s["url"]}" target="_blank" rel="noreferrer noopener">Apri {s["sito"]}</a></p>""" if s["url"] else ""}
<ol class="istruzioni">{"".join(map(passo, s["passi"]))}</ol>
<p class="lancio"><a class="bottone" href="/collegamenti/nuovo/{k}/chiave">Ho {"il token" if k == "telegram" else "la chiave"}</a></p>{'<p class="nota">I passi sul PC, col numero del canale privato: <a href="/aiuto#telegram">Aiuto</a>.</p>' if k == "telegram" else ""}
{f'<p class="nota">Consigliato: metti un tetto di spesa anche sul sito. <a href="{s["tetto"][0]}" target="_blank" rel="noreferrer noopener">Aprilo qui</a>: {t(s["tetto"][1])}.</p>' if s["tetto"] else ""}
<p class="nota">{t(s["guai"])}</p><p class="nota">Istruzioni lette dalle pagine ufficiali a {s.get("lette", LETTE)}: i nomi dei bottoni possono cambiare.</p>""")


def chiave(req, errore="", stato=200, m=None, dubbio=False):
    """Passo 3. In caso d'errore si riscrivono nome e tetti, mai la chiave."""
    k = req.path_params.get("servizio") or (m or {}).get("servizio")
    if k not in SERVIZI:
        raise HTTPException(404)
    s, m, tele, muta = SERVIZI[k], m or {}, k == "telegram", k in MUTI
    codice = "senza_codice" not in (leggi_accesso() or {})
    v = {"tipo": "pagamento", "tetto_giorno": numero(m.get("tetto_giorno", ".5"))[0], "tetto_mese": numero(m.get("tetto_mese", "5"))[0], "voce": m.get("voce") == "si"}
    sicuro = f'<label class="casella"><input type="checkbox" name="sicuro" value="si"> Ho controllato: è proprio di {s["nome"]}</label>' if dubbio else ""
    return C.mostra(req, f"""{passi(3, k)}<h1>{s["nome"]}: incolla {"il token" if tele else "la chiave"}</h1>{f"<p class='allarme' role='alert'>{t(errore)}</p>" if errore else ""}
<form method="post" action="/collegamenti/aggiungi" class="modulo" autocomplete="off"><input type="hidden" name="gettone" value="{req.scope["gettone"]}"><input type="hidden" name="servizio" value="{k}">
{'<label>Account ID<input name="conto" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="32" required></label>' if k == "cloudflare" else ""}<label>{"Token" if tele or k == "cloudflare" else "Chiave"}<input name="chiave" type="password" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="400" required data-chiave="{k}"></label><p class="nota" data-forma></p>{sicuro}
<label>Nome, per riconoscerla<input name="nome" value="{t(m.get("nome") or libero(k))}" maxlength="40" required></label>
{"" if muta else tipo(m.get("tipo", "gratuita"), k not in GRATIS) + tetti(v, k == "gemini")}
{"" if muta else f'<label class="casella"><input type="checkbox" name="predefinita" value="si"{" checked" if m.get("predefinita") else ""}> Usala come predefinita per i testi</label>'}
{account.campi(codice, False)}<button>Collega</button></form>
<p class="nota">Da qui in poi {"il token" if tele else "la chiave"} non si rivede più: se ne mostrano solo le ultime 3 lettere. Ti chiedo {"il codice" if codice else "la password"} perché una pagina lasciata aperta non deve bastare.</p>
<p class="dopo"><a href="/collegamenti">Lascia stare, lo faccio dopo</a></p>""", stato)


def doppio(k, nome, q=None, i=None):
    """Due chiavi dello stesso servizio con lo stesso nome non si distinguono piu', e una puo' costare. L'archivio ricontrolla."""
    return any(v["servizio"] == k and v["id"] != i and v["nome"].casefold() == nome.casefold() for v in (q or quadro())["collegamenti"])


def libero(k):
    """Il nome proposto: «OpenAI», poi «OpenAI 2»."""
    q, n = quadro(), SERVIZI[k]["nome"]
    return next(x for x in [n, *(f"{n} {i}" for i in range(2, 99))] if not doppio(k, x, q))


def numero(x):
    """(valore, ok). Vuoto non e' «senza tetto»: togliere il tetto per sbaglio costerebbe."""
    try:
        n = float(str(x).strip().replace(",", "."))
        return (n, True) if 0 <= n <= 1000 else (None, False)
    except ValueError:
        return None, False


def leggi_tetti(m, d):
    """Mette i due tetti in `d`; torna la frase da mostrare se non vanno. Il massimo vero lo rifa' l'operaio, da .env."""
    mm = (quadro()["conti"] or {}).get("massimi") or {}
    for x, quale in (("tetto_giorno", "giorno"), ("tetto_mese", "mese")):
        d[x], bene = numero(m.get(x, ""))
        massimo = mm.get(quale, 1000)
        if not bene or d[x] > massimo:
            return f"Il tetto al {quale} è un numero di dollari fra 0 e {massimo:g}, per esempio 0,50. Il massimo si alza solo sul PC, nel file .env."
    return ""


async def aggiungi(req):
    m = req.scope["modulo"]
    k, segreto = m.get("servizio", ""), m.pop("chiave", "").strip()
    if k not in SERVIZI:
        raise HTTPException(404)
    no = lambda x, **y: chiave(req, x, 409, m, **y)
    if not re.fullmatch(r"[\x21-\x7e]{8,400}", segreto):
        return no("La chiave non sembra intera: va copiata tutta, senza spazi in mezzo.")
    if re.search(r"sk-ant-o[ar]t", segreto):              # l'accesso di un abbonamento: non si tiene e non si passa a nessuno, nemmeno chiuso nella busta
        return no("Questo è l'accesso di un abbonamento Claude, non una chiave: non l'ho tenuto. Qui non va incollato mai: l'abbonamento si collega dal PC, alla voce «Claude, abbonamento».")
    if re.search(OPENAI, segreto):                       # gettoni o auth.json di un conto ChatGPT: lo stesso
        return no("Questo è l'accesso di un conto ChatGPT, non una chiave: non l'ho tenuto. Qui non va incollato mai: l'abbonamento si collega dal PC, alla voce «ChatGPT, abbonamento».")
    if re.search(GOOGLE, segreto):                       # gettone o codice d'accesso di un conto Google: lo stesso
        return no("Questo è l'accesso di un conto Google, non una chiave: non l'ho tenuto. Qui non va incollato mai: l'abbonamento si collega dal PC, alla voce «Gemini, abbonamento».")
    forma = riconosci(segreto)
    if (forma and k not in forma) and m.get("sicuro") != "si":
        return no(f"Questa sembra una chiave di {' o '.join(SERVIZI[x]['nome'] for x in forma)}, non di {SERVIZI[k]['nome']}. Per sicurezza non l'ho tenuta: controlla e incollala di nuovo.", dubbio=True)
    if k == "cloudflare":                                # account e token nella stessa busta
        if not re.fullmatch(r"[0-9a-f]{32}", conto := m.pop("conto", "").strip().lower()):
            return no("L'Account ID è fatto di 32 fra numeri e lettere da a a f. Il token va incollato di nuovo.")
        segreto = f"{conto}:{segreto}"
    tipo_ = m.get("tipo") if k in GRATIS and k not in MUTI else "gratuita" if k in MUTI else "pagamento"
    d = {"servizio": k, "nome": m.get("nome", "").strip(), "tipo": tipo_}
    if tipo_ not in ("gratuita", "pagamento") or not d["nome"]:
        return no("Scegli un nome e il tipo di chiave.")
    if doppio(k, d["nome"]):
        return no(f"C'è già «{d['nome']}» per {SERVIZI[k]['nome']}: scegli un altro nome, poi incolla di nuovo la chiave.")
    if tipo_ == "pagamento":
        if storto := leggi_tetti(m, d):
            return no(storto + " La chiave va incollata di nuovo.")
        d |= {"voce": True} if k == "gemini" and m.get("voce") == "si" else {}
    pubblica = quadro()["pubblica"]
    if not pubblica:
        return no("L'operaio non ha ancora preparato la cassaforte delle chiavi: riprova fra qualche secondo.")
    a, perche = await account.conferma(req, False)
    if not a:
        return chiave(req, f"{perche} {'Il token va incollato' if k == 'telegram' else 'La chiave va incollata'} di nuovo.", 403, m)
    if m.get("predefinita") == "si" and k not in MUTI:
        d["predefinita"] = True
    try:
        d["busta"] = sigilla(pubblica, segreto, k)
    except ValueError:
        return no("La chiave è troppo lunga.")
    return await asyncio.to_thread(manda, req, "aggiungi", d)


async def azione(req):
    """Prova, predefinita, impostazioni, togli."""
    m = req.scope["modulo"]
    i, cosa = m.get("chi", ""), m.get("cosa", "")
    if not IDCHIAVE.fullmatch(i):
        raise HTTPException(404)
    v = cerca(i)
    if cosa == "prova" or cosa == "modelli" and v["servizio"] not in MUTI:
        return await asyncio.to_thread(manda, req, cosa, {}, i)
    if cosa in ("predefinita", "lascia") and v["servizio"] not in MUTI:
        return await asyncio.to_thread(manda, req, "modifica", {"predefinita": cosa == "predefinita"}, i)
    if not v["modificabile"]:
        raise HTTPException(404)
    if cosa == "modifica":
        d = {"nome": m.get("nome", "").strip()}
        if v["servizio"] == "buffer" and "scade" in m:
            x = scadenza.di(v | {"scade": None})         # la data stimata proposta e non toccata non si salva
            d["scade"] = "" if x and m["scade"] == x[0].isoformat() else m["scade"].strip()
        if v["servizio"] not in MUTI:
            d["tipo"] = m.get("tipo") if v["servizio"] in GRATIS else "pagamento"
        if d["nome"] != v["nome"] and doppio(v["servizio"], d["nome"], i=i):
            return scheda(req, f"C'è già un'altra chiave che si chiama «{d['nome']}»: scegli un altro nome.", 409)
        if d.get("tipo") == "pagamento" and (storto := leggi_tetti(m, d)):
            return scheda(req, storto, 409)
        if v["servizio"] == "gemini":
            d["voce"] = d["tipo"] == "pagamento" and m.get("voce") == "si"
        if cambi := aumenti(v, d):                       # una sessione rubata non deve poter spendere di piu'
            a, perche = await account.conferma(req, False) if m.get("sicuro") == "si" else (None, "")
            if not a:
                return alza(req, v, d, cambi, perche)
        return await asyncio.to_thread(manda, req, "modifica", d, i)
    if cosa == "togli":
        return togli(req, v)
    if cosa == "togli_davvero":
        a, perche = await account.conferma(req, False)
        return (await asyncio.to_thread(manda, req, "scollega", {}, i)) if a else togli(req, v, perche, 403)
    raise HTTPException(404)


def aumenti(v, d):
    """Le modifiche che possono far spendere di piu', a parole. Abbassare un tetto e cambiare nome sono liberi."""
    r = []
    if "tipo" in d and d["tipo"] != v["tipo"]:
        r.append(f"Tipo di chiave: da «{TIPI[v['tipo']]}» a «{TIPI.get(d['tipo'], '?')}»")
    if d.get("tipo") == "pagamento":
        for x, quale in (("tetto_giorno", "giorno"), ("tetto_mese", "mese")):
            prima = v[x] if v["tipo"] == "pagamento" else 0
            if prima is not None and d[x] > prima:
                r.append(f"Tetto al {quale}: da {soldi(prima)} a {soldi(d[x])}")
        if d.get("voce") and not v.get("voce"):
            r.append("Usata anche per la voce dei video")
    return r


def alza(req, v, d, cambi, errore=""):
    codice = "senza_codice" not in (leggi_accesso() or {})
    campi = {k: "si" if x is True else "" if x is False else x for k, x in d.items()} | {"chi": v["id"], "sicuro": "si", "gettone": req.scope["gettone"]}
    nascosti = "".join(f'<input type="hidden" name="{k}" value="{t(str(x))}">' for k, x in campi.items())
    return C.mostra(req, f"""<section class="conferma"><h1>Confermi il cambio?</h1>{f"<p class='allarme' role='alert'>{t(errore)}</p>" if errore else ""}<div class="chi"><b>{t(v["nome"])}</b><p>{servizio(v)}, {finale(v)}</p></div>
<ul class="punti_">{"".join(f"<li>{t(x)}</li>" for x in cambi)}</ul><p>Questa chiave può costare di più: per questo serve {"il codice" if codice else "la password"}.</p>
<form method="post" action="/collegamenti/azione" class="modulo">{nascosti}{account.campi(codice, False)}<button name="cosa" value="modifica">Sì, salva</button><a class="no" href="/collegamenti/{v["id"]}">No, torna indietro</a></form></section>""", 403 if errore else 200)


def togli(req, v, errore="", stato=200):
    codice = "senza_codice" not in (leggi_accesso() or {})
    return C.mostra(req, f"""<section class="conferma"><h1>Togliere questa chiave?</h1>{f"<p class='allarme' role='alert'>{t(errore)}</p>" if errore else ""}<div class="chi"><b>{t(v["nome"])}</b><p>{servizio(v)}, {finale(v)}</p></div>
<p>Per usarla ancora andrà incollata di nuovo: qui non resta nessuna copia. Quello che ha speso resta nel totale. Se sta scrivendo un testo proprio adesso, la richiesta già partita finisce e si paga; dopo non ne partono altre.</p>
<form method="post" action="/collegamenti/azione" class="modulo"><input type="hidden" name="gettone" value="{req.scope["gettone"]}"><input type="hidden" name="chi" value="{v["id"]}">
{account.campi(codice, False)}<button name="cosa" value="togli_davvero">Sì, togli</button><a class="no" href="/collegamenti/{v["id"]}">No, torna indietro</a></form></section>""", stato)


# ---- com'e' andata una richiesta ----
def richiesta(req):
    i = req.path_params["id"]
    v = next((x for x in tutte() if x["id"] == i), None) if RICHIESTA.fullmatch(i) else None
    if not v:
        raise HTTPException(404)
    req.scope["sezione"] = "/consigli" if v.get("compito") == "rapporto" or v["azione"] in ("butta", "temi") else "/scrivi" if v["azione"] in ("scrivi", "salva") else "/collegamenti"
    nome = {"scrivi": {"titolo_descrizione_tag": "Titolo, descrizione e tag", "traduzione": "Traduzione", "rapporto": "Report dei consigli", "proponi": "Proposte di argomenti"}.get(v.get("compito"), "Copione")}.get(v["azione"], AZIONI_AI.get(v["azione"], ("Richiesta",))[0])
    if v["stato"] in ("coda", "in_corso"):
        lento = " Un modello sul PC può metterci qualche minuto." if v["azione"] == "scrivi" else ""
        return C.mostra(req, f"""<section class="adesso" data-ai="{i}" data-stato="{v["stato"]}"><h1>{nome}</h1><p role="status">{("In fila." if v["stato"] == "coda" else "Al lavoro." + lento)}</p><progress aria-label="Al lavoro"></progress></section>
<p class="nota">La pagina si aggiorna da sola. Puoi anche chiuderla: il risultato resta qui. <a href="/ai/{i}">Aggiorna adesso</a></p>""")
    if v["azione"] in ("scrivi", "salva"):
        try:
            d = leggi_json(ESITI_AI / f"{i}.json", 4 << 20)
        except Rotto:
            d = None
        if d:
            return C.testi(req, v, d)
    if v["azione"] == "temi":
        if v["stato"] == "fatto":
            return RedirectResponse("/consigli#temi", 303)
        return C.mostra(req, f'<h1>Non salvato</h1><p>{t(v["testo"])}</p><p><a href="/consigli#temi">Torna ai temi</a></p>')
    if v["azione"] == "butta":
        return C.mostra(req, f'<h1>{"Report eliminato" if v["stato"] == "fatto" else "Non eliminato"}</h1><p>{t(v["testo"])}</p><p><a href="/consigli">Torna ai consigli</a></p>')
    bene, g = v["stato"] == "fatto", req.scope["gettone"]
    testo = f"<p>{t(v['testo'])}</p>" if v["testo"] else ""
    seguito, tappe = '<p><a href="/collegamenti">Collegamenti</a></p>', ""
    if v["azione"] == "aggiungi":
        if bene and v.get("nuovo") and IDCHIAVE.fullmatch(v["nuovo"]):
            tele = any(x["id"] == v["nuovo"] and x["servizio"] == "telegram" for x in quadro()["collegamenti"])
            tappe, avviso = passi(4, "telegram" if tele else ""), f"<p class='allarme'>{t(v['testo'])}</p>" if v["testo"] else ""
            return C.mostra(req, f"""{tappe}<h1>{"Collegato" if tele else "Collegata"}</h1>{avviso}<p>«{t(v["nome"])}» è al sicuro. Proviamo se il servizio {"lo" if tele else "la"} riconosce: non costa niente.</p>{f"<p>{canale(quadro())[1]}</p>" if tele else ""}
<form method="post" action="/collegamenti/azione"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="chi" value="{v["nuovo"]}"><button name="cosa" value="prova">Prova</button></form>
<p><a href="/collegamenti">Salta la prova</a></p>""")
        nome = "Non collegata"
    elif v["azione"] == "prova":
        nome = ("Collegato" if v["chi"] in abbonamento.PIANI else "Funziona") if bene else guasto(v.get("tipo")).capitalize()      # col piano la prova non manda richieste
        if v["chi"]:
            suo = next((x["servizio"] for x in quadro()["collegamenti"] if x["id"] == v["chi"]), "")
            tele = suo == "telegram"
            testo += f"<p>{canale(quadro())[1]}</p>" if tele else scelte_buffer(quadro(), g) if suo == "buffer" else ""
            seguito = f'<p class="lancio">{"<a class=bottone href=/scrivi>Scrivi un testo</a>" if bene and suo not in MUTI else ""}<a class="bottone piano" href="/collegamenti/{v["chi"]}">Vedi {t(v["nome"]) or "la chiave"}</a></p>'
    elif v["azione"] in ("canale_tiktok", "canale_instagram") and bene:
        nome = "Canale scelto"
    elif v["azione"] == "fonte" and bene:
        nome, seguito = "Salvato", '<p><a href="/collegamenti#immagini">Torna alle immagini</a></p>'
    elif bene:
        nome = {"scollega": "Chiave tolta", "modifica": "Salvato", "modelli": "Modelli aggiornati"}.get(v["azione"], nome)
        if v["azione"] != "scollega" and v["chi"]:
            seguito = f'<p><a href="/collegamenti/{v["chi"]}">Torna a {t(v["nome"]) or "la chiave"}</a></p>'
    else:
        nome = "Non riuscito"
    return C.mostra(req, f"""<h1>{nome}</h1>{testo if bene else f"<div class='allarme' role='alert'>{testo}</div>"}{seguito}""")


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/collegamenti", elenco), Route("/collegamenti/nuovo", scegli), Route("/collegamenti/nuovo/{servizio}", guida), Route("/collegamenti/nuovo/{servizio}/chiave", chiave),
            Route("/collegamenti/aggiungi", aggiungi, methods=["POST"]), Route("/collegamenti/azione", azione, methods=["POST"]), Route("/collegamenti/fonte", immagini_pagina.rotta(manda), methods=["POST"]), Route("/collegamenti/tiktok", tiktok_pagina.rotta(manda, quadro), methods=["GET", "POST"]), Route("/collegamenti/instagram", instagram_pagina.rotta(manda, quadro), methods=["GET", "POST"]), Route("/collegamenti/{id}", scheda), Route("/ai/{id}", richiesta)]
