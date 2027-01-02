"""Testi e pagine. Tutto quello che viene dai file passa da `t` prima di finire nell'HTML."""
import base64, hashlib, json, math, os, re, time
from datetime import datetime, timedelta
from html import escape as t
from pathlib import Path
from zoneinfo import ZoneInfo
import instagram_pagina, materiale_pagina, segnala, tiktok_pagina, tiktok_testo
from canale_comune import AZIONI_CANALE, COSTO, COSTO_LETTURA
import scadenza
from comune import FRESCO, USCITE, Rotto, apri, istante, leggi_json, programmati, stati_veri
from comune import RETI, AZIONI, CARICAMENTI_GIORNO, DAL_CESTINO, DA_SOLO, FERMABILI, GIORNI, LETTURE, OGNI, PUNTI_GIORNO, RIMONTA, STRANI, URGENTI, bottoni_telegram, passi_di, post_telegram, prossimo, quali, serve_si, testo_esito

ROMA, LA = ZoneInfo("Europe/Rome"), ZoneInfo("America/Los_Angeles")
S = Path(__file__).parent / "statici"
_b = lambda n: base64.b64encode((S / n).read_bytes()).decode()
NOME = t(STRANI.sub("", os.environ.get("TITOLO", "")).strip()[:40]) or "Il mio canale"      # solo dentro: chi e' fuori non lo vede

# --- fuori: una pagina sola, tutta in un file, uguale per ogni indirizzo
_STILE = """@font-face{font-family:T;src:url(data:font/woff2;base64,%s)}
*{box-sizing:border-box;margin:0}body{min-height:100vh;min-height:100dvh;background:#ffd23c;color:#111;font:17px/1.45 system-ui,sans-serif;display:grid;place-content:center;padding:20px}
main{width:min(352px,calc(100vw - 40px))}img{width:132px;height:auto;display:block}h1{font:44px/1 T,system-ui,sans-serif;font-weight:900;letter-spacing:-.03em;margin:18px 0 22px}
h1.lungo{font:800 30px/1.1 system-ui,sans-serif;letter-spacing:-.02em;margin-bottom:10px}
label{display:block;font-weight:600;margin:0 0 14px}input{display:block;width:100%%;margin-top:5px;padding:12px;font:inherit;color:#111;background:#fff;border:2px solid #111;border-radius:6px}
input:focus-visible,button:focus-visible,a:focus-visible{outline:3px solid #1c4fd6;outline-offset:2px}
button{width:100%%;padding:14px;font:inherit;font-weight:700;color:#fff;background:#111;border:0;border-radius:6px;cursor:pointer}
.no{background:#fff;border-left:6px solid #c4260b;padding:10px 12px;margin-bottom:16px}p{margin-top:16px}a{color:#111}""" % _b("accesso.woff2")
CSP_ACCESSO = ("default-src 'none'; img-src data:; font-src data:; style-src 'sha256-" + base64.b64encode(hashlib.sha256(_STILE.encode()).digest()).decode()
               + "'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
_FUORI = (f'<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Accesso</title>'
          f'<link rel="icon" href="data:,"><style>{_STILE}</style><main><img alt="" width="132" height="96" src="data:image/png;base64,{_b("marchio.png")}">')
_MODULO = """<h1>Entra</h1>%s<form method="post" action="/accesso">
<label>Nome utente<input name="utente" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="32" required></label>
<label>Password<input name="password" type="password" autocomplete="current-password" maxlength="200" required></label>
<label>Codice di 6 cifre, se l'hai attivato<input name="codice" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]{6,7}" maxlength="7"></label>
<button>Entra</button></form><p>Già entrato, ma vedi questa pagina? <a href="/">Apri di nuovo</a></p>
<p>Se eri già dentro, l'accesso è scaduto. I testi che stavi scrivendo sono salvati in questo browser: rientra e li ritrovi.</p></main></html>"""


def accesso(errore=""):
    return _FUORI + _MODULO % (f'<p class="no" role="alert">{t(errore)}</p>' if errore else "")


def messaggio(titolo, testo):
    return _FUORI + f'<h1 class="lungo">{t(titolo)}</h1><p>{t(testo)}</p><p><a href="/">Torna all\'inizio</a></p></main></html>'


# --- dentro
STATI = {"corso": "Al lavoro", "montare": "Da montare", "pronto": "Pronto", "privato": "Privato", "pubblico": "Pubblico", "sparito": "Non più su YouTube", "controllare": "Da controllare"}
GRUPPI = [("corso", "Al lavoro"), ("controllare", "Da controllare"), ("montare", "Da montare"), ("pronto", "Pronti da caricare"), ("privato", "Privati su YouTube"),
          ("non_in_elenco", "Non in elenco su YouTube"), ("pubblico", "Pubblici"), ("sparito", "Non più su YouTube")]
ESITI = {"coda": "In fila", "in_corso": "In corso", "fatto": "Fatto", "avvisi": "Fatto, da guardare", "meta": "Riuscito a metà", "errore": "Non riuscito", "incerto": "Incerto", "rifiutata": "Non partita"}


MENU = (("/", "Canale", ("/canale/", "/playlist")), ("/progetti", "Progetti sul PC", ("/v/", "/azione", "/conferma")), ("/numeri", "Numeri", ()), ("/consigli", "Consigli", ("/consigli/",)), ("/scrivi", "Scrivi", ("/scrivi/",)), ("/descrizioni", "Descrizioni", ("/descrizioni/",)), ("/musica", "Musica", ("/musica/",)),
        ("/collegamenti", "Collegamenti", ("/collegamenti/",)), ("/account", "Account", ("/account/",)), ("/aiuto", "Aiuto", ("/segnala",)))


def cornice(corpo, nonce, gettone, via="/"):
    """Nove voci non stanno in riga su un telefono: li' il menu si apre da un bottone che dice dove si e', senza JavaScript."""
    qui = next((n for v, n, sotto in MENU if via == v or via.startswith(sotto or ("//",))), "")
    h1 = re.sub(r"<[^>]*>", "", m[1]).strip() if (m := re.search(r"<h1[^>]*>(.*?)</h1>", corpo, re.S)) else ""      # gia' passato da `t`: qui si tolgono solo i segni
    voci = "".join(f'<a href="{v}"{" aria-current=page" if n == qui else ""}>{n}</a>' for v, n, _ in MENU)
    da = re.match(r"/(?:[a-z]{1,20}(?=/|\Z)|\Z)", via)
    sotto_ = f'<footer class="sotto"><a href="/segnala?da={da[0] if da else "/"}">Segnala un problema</a></footer>' if segnala.indirizzo() and not via.startswith("/segnala") else ""
    return f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#ffd23c"><title>{f"{h1} - {NOME}" if h1 and h1 != NOME else NOME}</title><link rel="icon" href="/s/marchio.png"><link rel="stylesheet" href="/s/stile.css"></head><body>
<header><a class="casa" href="/"><img src="/s/marchio.png" alt="" width="66" height="48"><span>{NOME}</span></a>
<form method="post" action="/esci"><input type="hidden" name="gettone" value="{gettone}"><button class="esci">Esci</button></form>
<nav class="barra" aria-label="Sezioni">{voci}</nav><details class="menu"><summary><b>{qui or "Sezioni"}</b><span>Menu</span></summary><nav aria-label="Sezioni">{voci}</nav></details></header>
<main>{corpo}</main>{sotto_}<script nonce="{nonce}" src="/s/app.js"></script><script nonce="{nonce}" src="/s/canale.js"></script>{f'<script nonce="{nonce}" src="/s/musica.js"></script>' if via == "/musica" or 'class="carica"' in corpo or 'class="sottofondo"' in corpo else ""}{f'<script nonce="{nonce}" src="/s/materiale.js"></script>' if 'class="materiale"' in corpo or 'class="allarme vuote"' in corpo or 'id="immagini"' in corpo and via != "/aiuto" else ""}</body></html>"""


def segno(e, breve=False):
    """`breve` = sotto un titolo che dice gia' lo stato: si scrive solo quello che non si sa ancora."""
    return (("" if breve else f'<span class="stato {e["stato"]}">{STATI[e["stato"]]}</span>')
            + ('<span class="stato tg">Su Telegram</span>' if e["telegram"] else "")
            + "".join({"pubblicato": f'<span class="stato tg">Su {n}</span>', "programmato": f'<span class="stato">In coda per {n}</span>', "in_corso": f'<span class="stato">In uscita su {n}</span>',
                       "invio": f'<span class="stato controllare">{n} da guardare</span>', "errore": f'<span class="stato controllare">{n} da guardare</span>'}.get((e.get(x) or {}).get("stato"), "") for x, n in RETI.items())
            + ('<span class="stato controllare">Scena vuota</span>' if e.get("vuote") else ""))


# ---- nell'elenco: chi puo' vederlo, e dove e' uscito. Sempre una parola e un segno, mai solo il colore
def etichetta(classe, testo):
    return f'<span class="stato {classe}">{testo}</span>'


def visibile(stato, quando_esce=None):
    """La visibilita' su YouTube. `stato`: pubblico, privato, non_in_elenco, programmato, assente, sparito; il resto non si sa."""
    if stato == "programmato":
        x = istante(quando_esce)
        testo = ("Programmato" if x is None else f"Programmato: {quando(x)}" if x > time.time() else "Programmato: data passata, da rileggere")
        return etichetta("vis programmato", testo)
    classe, testo = {"pubblico": ("pubblico", "Pubblico"), "privato": ("privato", "Privato"), "non_in_elenco": ("non_in_elenco", "Non in elenco"),
                     "assente": ("assente", "Non ancora caricato"), "sparito": ("assente", "Non più su YouTube")}.get(stato, ("ignoto", "Visibilità non letta"))
    return etichetta(f"vis {classe}", testo)


def dove_(chi, classe, testo):
    return etichetta(f"d-{classe}", f"{chi}: {testo}")


def _ultima(e, q, *azioni):
    """L'ultima di queste azioni su questo video che sia partita davvero."""
    return next((v for v in reversed(q["voci"]) if v["oggetto"] == e["chiave"] and v["azione"] in azioni and v["stato"] not in ("rifiutata", "in_corso", "coda")), {})


def _in_fila(e, q, azione):
    return next((v["stato"] for v in q["lavori"] if v["oggetto"] == e["chiave"] and v["azione"] == azione), None)


def postati():
    """Per un video del canale: ({id: numero del post, o None = esito ignoto} o None se non si legge, {id col post tolto})."""
    try:
        fatti = leggi_json(USCITE / "telegram_fatti.json") or {}
    except Rotto:
        fatti = None
    tolti = set()
    try:
        with os.fdopen(apri(USCITE / "telegram_tolti.jsonl"), "rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - (1 << 20)))
            for x in f.read(1 << 20).splitlines():
                try:
                    tolti.add(str(json.loads(x)["video"]))
                except (ValueError, KeyError, TypeError, RecursionError):
                    pass
    except OSError:
        pass
    return fatti, tolti


def su_telegram(uscito, tolto, e=None, q=None, mai="non ancora"):
    """`uscito`: True, False, None = invio partito o registro illeggibile. `e`: il progetto, se c'e'."""
    if uscito is None:
        if e and _in_fila(e, q, "telegram") == "in_corso":      # tg.py scrive «non si sa» prima di mandare
            return dove_("Telegram", "attesa", "in invio")
        return dove_("Telegram", "forse", "non si sa se è uscito")
    ultima = _ultima(e, q, "telegram", "togli", "via") if e else {}
    if uscito:
        if ultima.get("azione") in ("togli", "via") and ultima["stato"] == "incerto":
            return dove_("Telegram", "forse", "non si sa se il post è stato tolto")
        return dove_("Telegram", "si", "pubblicato")
    if e:
        if f := _in_fila(e, q, "telegram"):
            return dove_("Telegram", "attesa", "in invio" if f == "in_corso" else "in fila")
        if "telegram" in tiktok_pagina.attesi(e, q):
            return dove_("Telegram", "attesa", "parte da solo")
        if ultima.get("azione") == "telegram" and ultima["stato"] in ("errore", "incerto"):
            return dove_("Telegram", "guaio", "non riuscito") if ultima["stato"] == "errore" else dove_("Telegram", "forse", "non si sa se è uscito")
    return dove_("Telegram", "no", "post tolto" if tolto else mai)


def su_tiktok(e, q, rete="tiktok"):
    """"" se il video su TikTok (o Instagram: `rete`) non ci puo' andare (orizzontale, troppo lungo, brano) e non c'e' mai andato."""
    pagina, nome = (instagram_pagina, "Instagram") if rete == "instagram" else (tiktok_pagina, "TikTok")
    v = e.get(rete) or {}
    s, sec = v.get("stato"), e["secondi"]
    corto = type(sec) not in (int, float) or tiktok_testo.SECONDI[0] <= sec <= tiktok_testo.SECONDI[1] + .5
    if not v and not (e["tipo"] == "progetto" and e["verticale"] and corto):
        return ""
    d = lambda classe, testo: dove_(nome, classe, testo)
    if f := _in_fila(e, q, rete):
        return d("attesa", "in preparazione" if f == "in_corso" else "in fila")
    if pagina.via_da_li(e, q):
        return d("forse", "non si sa, lo sto togliendo") if s == "invio" else d("attesa", "lo sto togliendo dalla coda")
    if s == "pubblicato":
        return d("si", "pubblicato")
    if s == "programmato":
        return d("attesa", "in coda" + (f", esce {quando(v['quando'])}" if v["quando"] else ""))
    if s == "in_corso":
        return d("attesa", "in uscita")
    if s in ("invio", "rotto", "perso"):
        return d("forse", "esito ignoto" if s == "invio" else "non si sa, registro da guardare")
    if s == "errore" and re.search(rf"Guarda su {nome}|Non si sa", v.get("testo", "")):
        return d("forse", "non si sa se è uscito")
    if s == "errore" or s == "carico" and v["storto"]:
        return d("guaio", "non riuscito")
    if s == "annullato" and rete not in tiktok_pagina.attesi(e, q):      # richiesto di nuovo: vale quello
        return d("no", "tolto dalla coda, non uscito")
    if rete in tiktok_pagina.attesi(e, q):
        return d("attesa", "parte da solo")
    ultima = _ultima(e, q, rete).get("stato")
    if ultima in ("errore", "incerto"):
        return d("guaio", "non riuscito") if ultima == "errore" else d("forse", "esito ignoto")
    return d("no", "non ancora")


def dal_canale(e, canale):
    """Il video nell'elenco del canale, se l'elenco e' piu' nuovo di quello che si e' fatto da qui (`canale` ha gia' sopra gli stati riletti dopo)."""
    v = canale and e["id"] and canale["video"].get(e["id"])
    return v if v and canale["ora"] > max(e.get("stato_ora", 0), e.get("sparito", 0)) + FRESCO else None


def fuori_elenco(e, canale):
    """Era su YouTube da un'ora o piu' quando si e' letto il canale, e li' non c'e': probabilmente cancellato in YouTube Studio."""
    if not canale or not e["id"] or e["id"] in canale["video"] or canale["ora"] <= e.get("pubblico_da", float("inf")) + 3600:
        return False
    letti, veri = stati_veri()
    return not (letti > canale["ora"] and e["id"] in veri)


def visibilita(e, canale=None):
    """(stato per `visibile`, data di uscita) di un progetto. «fuori_elenco»: non si sa."""
    s, x = e.get("vero", e["stato"]), None
    if s != "sparito":
        if e["problema"] or s == "controllare":
            s = "ignoto"
        elif not e["id"]:
            s = "assente"
        elif v := dal_canale(e, canale):
            s, x = v["stato"], v.get("programmato")
        elif fuori_elenco(e, canale):
            s = "fuori_elenco"
        elif s == "privato" and (x := programmati().get(e["id"])):
            s = "programmato"
    return s, x


def gruppo(e, canale=None):
    """Sotto quale titolo sta nell'elenco: deve dire quello che dice la sua etichetta."""
    if e["stato"] not in ("pubblico", "privato", "youtube"):
        return e["stato"]
    return {"pubblico": "pubblico", "privato": "privato", "programmato": "privato", "non_in_elenco": "non_in_elenco",
            "fuori_elenco": "controllare"}.get(visibilita(e, canale)[0], e["stato"])


def stato_progetto(e, q, canale=None, manca=None, tolti=(), tiktok=True, manca_ig=None, instagram=False):
    """Le etichette di un progetto nell'elenco. `manca`: da tiktok_pagina.manca. `tiktok` = Buffer e' collegato: se no, di TikTok si dice solo quello che e' gia' successo."""
    s, x = visibilita(e, canale)
    yt = lambda classe, testo: dove_("YouTube", classe, testo)
    if s == "sparito":
        youtube = yt("guaio", "non c'è più")
    elif s == "fuori_elenco":
        youtube = yt("forse", "non è nell'elenco del canale")
    elif not e["id"]:
        f, ultima = _in_fila(e, q, "carica"), _ultima(e, q, "carica").get("stato")
        youtube = (yt("attesa", "in caricamento" if f == "in_corso" else "in fila") if f else yt("forse", "non si sa") if e["problema"] or ultima == "incerto"
                   else yt("guaio", "caricamento non riuscito") if ultima == "errore" else yt("no", "non ancora"))
    else:
        youtube = yt("si", "pubblicato") if s in ("pubblico", "non_in_elenco") else yt("attesa", "programmato") if s == "programmato" else yt("si", "caricato")
    tt = su_tiktok(e, q) if tiktok or e.get("tiktok") else ""
    if manca and 'class="stato d-no"' in tt:
        tt = etichetta("d-no", "Manca su TikTok")
    ig = su_tiktok(e, q, "instagram") if instagram or e.get("instagram") else ""
    if manca_ig and 'class="stato d-no"' in ig:
        ig = etichetta("d-no", "Manca su Instagram")
    tt += ig
    if manca and manca["pronta"] or manca_ig and manca_ig["pronta"]:
        tt += etichetta("d-pronta", "Copia pronta")
    return (f'<span class="etichette">{visibile(s, x)}{youtube}{su_telegram(e["telegram"], e["id"] in tolti, e, q)}{tt}'
            + (etichetta("controllare", "Scena vuota") if e.get("vuote") else "") + "</span>")


def stato_canale(v, progetti, q, post, tiktok=True, instagram=False):
    """Le etichette di un video del canale. `progetti`: {id: progetto sul PC}; `post`: postati()."""
    s, e = v["stato"], progetti.get(v["id"])
    fatti, tolti = post
    uscito = None if fatti is None or v["id"] in fatti and fatti[v["id"]] is None else v["id"] in fatti
    yt = (dove_("YouTube", "attesa", "programmato") if s == "programmato" else
          dove_("YouTube", "si", "pubblicato" if s in ("pubblico", "non_in_elenco") else "caricato"))
    return (f'<span class="etichette">{visibile(s, v.get("programmato"))}{yt}{su_telegram(uscito, v["id"] in tolti, e, q, "non ancora" if e else "non mandato da qui")}'
            f'{su_tiktok(e, q) if e and (tiktok or e.get("tiktok")) else ""}'
            f'{su_tiktok(e, q, "instagram") if e and (instagram or e.get("instagram")) else ""}</span>')


def da_qui(tiktok, instagram=False):
    dove = ["Telegram"] + ["TikTok"] * bool(tiktok) + ["Instagram"] * bool(instagram)
    return f"<p class='nota'>{', '.join(dove[:-1]) + ' e ' + dove[-1] if len(dove) > 1 else dove[0]}: si sa solo di quello che è passato da questo programma.</p>"


def copertina(e, pigra=True):
    if not e["copertina"]:
        return '<span class="vuota">Nessuna copertina</span>'
    return f'<img src="/f/{e["chiave"]}/copertina" alt="" {"loading=lazy" if pigra else ""} {"width=180 height=320" if e["verticale"] else "width=320 height=180"}>'


def timbro(e):
    """La firma della pagina: solo sui video pubblici, da nessun'altra parte."""
    return '<span class="timbro" aria-hidden="true"><img src="/s/marchio.png" alt="" width="66" height="48">Online</span>' if e["stato"] == "pubblico" else ""


def quando(x):
    d, ora = datetime.fromtimestamp(x, ROMA), datetime.now(ROMA)
    return ("oggi" if d.date() == ora.date() else "ieri" if d.date() == (ora - timedelta(days=1)).date() else f"{d.day}/{d.month}") + f" alle {d:%H:%M}"


def lavoro(v, titolo=True, ferma=""):
    nome = (AZIONI | LETTURE).get(v["azione"], ("Richiesta",))[0]
    if v["azione"] == "immagini" and type(v.get("scena")) is int:
        nome = f"{'La tua immagine' if v.get('materiale') else 'Cerca immagine'}, scena {v['scena']}"
    di = f'<a href="/v/{t(v["oggetto"])}">{t(v.get("titolo") or v["oggetto"])}</a>' if titolo and v["oggetto"] else ""
    if v["azione"] in ("elimina", *DAL_CESTINO):         # il video non e' piu' (o non e' ancora) al suo indirizzo
        di = f'<span>{t(v.get("titolo") or v["oggetto"].split(".")[0])}</span>' if titolo and v["oggetto"] else ""
    if v["azione"] in AZIONI_CANALE:
        nome, tutto = AZIONI_CANALE[v["azione"]], v["azione"] == "canale_aggiorna"
        di = f'<a href="/{"" if tutto else "canale/" + t(v["oggetto"])}">{"Tutto il canale" if tutto else t(v.get("titolo") or "Vedi la modifica")}</a>' if v["oggetto"] else ""
        if v["azione"] == "canale_blocchi":
            di = '<a href="/descrizioni">Descrizioni</a>'
    if v["stato"] in ("coda", "in_corso"):
        a = v["avanzamento"] if senza_numero(v) is False else None
        barra = f'<progress max="100" {"" if a is None else f"value={int(a)}"} data-lavoro="{v["id"]}" aria-label="Avanzamento"></progress>' if v["stato"] == "in_corso" else ""
        return f'<li class="vivo"><b>{nome}</b><span class="esito">{ESITI[v["stato"]]}</span>{di}{barra}{ferma}</li>'
    righe = "\n".join(v["righe"])
    sotto = f'<details><summary>Dettagli tecnici</summary><pre>{t(righe)}</pre></details>' if righe and v["stato"] != "fatto" else ""
    return (f'<li class="{v["stato"]}"><b>{nome}</b><span class="esito">{ESITI[v["stato"]]}, {quando(v["fine"] or v["inizio"])}</span>{di}'
            f'<p>{t(testo_esito(v))}</p>{sotto}</li>')


def fermare(v, q, gettone):
    """«Annulla» per quello che renderebbe pubblico qualcosa e non e' ancora partito."""
    si = v["stato"] == "coda" and v["azione"] in FERMABILI and q["leggibile"] and not any(x["oggetto"] == v["oggetto"] and x["azione"] in URGENTI for x in q["lavori"])
    altre = si and any(x["oggetto"] == v["oggetto"] and x["azione"] in FERMABILI and x["azione"] != v["azione"] and x["stato"] == "coda" for x in q["lavori"])
    testo = f"Annulla «{AZIONI[v['azione']][0]}»" if altre else ""      # ferma solo questa: se ce n'e' un'altra si dice quale
    return bottone("annulla", {"chiave": t(v["oggetto"])}, gettone, testo, altro=f'<input type="hidden" name="quale" value="{v["azione"]}">') if si else ""


def guai(q):
    r = ""
    if not q["vivo"]:
        r += "<p class='allarme'>L'operaio è spento: si può guardare, ma nessuna azione parte. Va riacceso dal PC.</p>"
    elif q.get("ferma"):
        r += "<p class='allarme'>La fila è ferma: un altro comando occupa il posto da più di cinque minuti. Mettere privato e togliere un post funzionano lo stesso. Se non passa, sul PC: <code>docker compose -f compose.pannello.yml restart montatore operaio</code></p>"
    if not q["leggibile"]:
        r += "<p class='allarme'>Il registro delle azioni non si legge. Va guardato dal PC prima di fare altro.</p>"
    return r + scadenza.allarme()


def in_cima(q, gettone):
    r = guai(q)
    if q["lavori"]:
        r += f'<section class="adesso"><h2>Adesso</h2><ul class="lavori">{"".join(lavoro(v, True, fermare(v, q, gettone)) for v in sorted(q["lavori"], key=lambda v: v["stato"] != "in_corso"))}</ul></section>'
    return f'<div data-firma="{t(q["firma"])}" {"data-vivo" if q["lavori"] or any(c.get("stato") == "attiva" for c in q["catene"].values()) else ""}></div>' + r


SCOLLEGATO = "Il canale non è collegato: <a href='/aiuto#youtube'>ecco i passi</a>."
NON_COLLEGATO = "Il canale non è collegato."             # lo stesso, dove il testo si ripulisce: la strada la mette `vai`
# perche' un passo e' fermo -> dove si sistema
VAI = {"Manca il bot di Telegram.": ("/collegamenti/nuovo/telegram", "Collega il bot"),
       "Manca il canale Telegram: si scrive sul PC, nel file .env.": ("/aiuto#telegram", "Come si sceglie il canale"),
       NON_COLLEGATO: ("/aiuto#youtube", "Ecco i passi")} | tiktok_pagina.VAI | instagram_pagina.VAI


def vai(no):
    """Il motivo, con la strada per sistemarlo se c'e'."""
    return t(no) + (" <a href=%s>%s</a>." % VAI[no] if no in VAI else "")


def comando(x):
    """Un comando da copiare: una riga sola che scorre, mai spezzata a meta' di un nome."""
    return f'<code class="comando" tabindex="0">{t(x)}</code>'


def fra(secondi):
    m = max(0, int(secondi)) // 60
    return f"{m // 60} h {m % 60} min" if m >= 60 else f"{m} min"


def mila(n):
    return "?" if n is None else f"{int(n):,}".replace(",", ".")


def costi(q, tiktok=False, instagram=False):
    """Sotto i limiti: quanto toglie ogni azione, e quante volte ci sta ancora oggi. I punti vengono dalle stesse voci che usa l'operaio."""
    p = q["punti"]
    resta = 0 if p["finiti"] else max(0, PUNTI_GIORNO - p["tutti"])
    lette = [x["punti"] for x in q["voci"] if x["azione"] == "canale_aggiorna" and x["stato"] == "fatto" and x.get("punti")]
    gruppi = {}
    for nome, c in [(AZIONI[a][0], AZIONI[a][1]) for a in AZIONI if (tiktok or AZIONI[a][0] not in tiktok_pagina.NASCOSTE) and (instagram or AZIONI[a][0] not in instagram_pagina.NASCOSTE)] + [(LETTURE[a][0], LETTURE[a][1]) for a in LETTURE if a != "tiktok_numeri"] + [
            ("Anteprima di una modifica", COSTO_LETTURA), (AZIONI_CANALE["canale_modifica"], COSTO), (AZIONI_CANALE["canale_ripristina"], COSTO)] + (
            [(AZIONI_CANALE["canale_aggiorna"], lette[-1])] if lette else []):
        gruppi.setdefault(c, []).append(nome)
    righe = ""
    for c in sorted(gruppi):
        volte = "sempre" if not c else mila(resta // c)
        if AZIONI["carica"][0] in gruppi[c]:
            volte = mila(min(resta // c, max(0, CARICAMENTI_GIORNO - p["caricamenti"])))
        righe += f'<tr><th scope="row">{t(", ".join(gruppi[c]))}</th><td>{mila(c) if c else "0"}</td><td>{volte}</td></tr>'
    minuto = 1500 * (18 if datetime.now(LA).year >= 2027 else 9) / 1e6          # 25 token al secondo; listino in app/conti_ai.py
    return f"""<div class="costi"><h3>Quanto costa ogni azione</h3>
<table><thead><tr><th scope="col">Azione</th><th scope="col">Punti, circa</th><th scope="col">Oggi ancora</th></tr></thead><tbody>{righe}</tbody></table>
<p class="nota">«{t(AZIONI["carica"][0])}» usa anche 1 dei {CARICAMENTI_GIORNO} caricamenti. Rimettere sottotitoli già presenti può costare fino a 500 punti in più.</p>
<p class="nota"><b>AI.</b> Copione, titolo, traduzione: gratis con Ollama o chiave gratuita; a pagamento dipende dal modello, mai oltre il tetto. Voce: gratis con chiave Gemini gratuita; a pagamento circa {f"{minuto * 100:.1f}".replace(".", ",")} centesimi di dollaro al minuto.</p></div>"""


def fascia(q, ai):
    """Quanto resta di oggi: punti di YouTube, caricamenti, AI. In cima, perche' decide cosa si puo' ancora fare."""
    p, ora = q["punti"], datetime.now(LA)
    zero = (datetime(ora.year, ora.month, ora.day, tzinfo=LA) + timedelta(days=1)).timestamp()
    alle = lambda s: f"{datetime.fromtimestamp(s, ROMA):%H:%M}"
    rifiuto = ""
    if p["finiti"]:
        usati, testo = PUNTI_GIORNO, f"<b>Finiti</b> alle {alle(p['finiti'])}: lo ha detto YouTube"
    elif p["ultima"]:
        usati, testo = min(p["tutti"], PUNTI_GIORNO), f"<b>{mila(p['tutti'])}</b> di {mila(PUNTI_GIORNO)}"
    else:
        usati, testo = 0, "Nessun uso registrato oggi"
    if not p["finiti"] and p.get("dopo"):
        rifiuto = f"<p class='nota'>Alle {alle(p['rifiuto'])} YouTube ha detto che i punti erano finiti, ma alle {alle(p['dopo'])} ha risposto di nuovo: si può riprovare.</p>"
    diviso = (f"Registrati: {mila(p['pagina'])} da qui, {mila(p['tutti'] - p['pagina'])} dal PC." + (f" Si conta da {quando(p['dalle'])}: quello di prima manca." if p["dalle"] else "")) if p["ultima"] else ""
    c, tot = (ai["conti"] or {}).get("chiavi"), ((ai["conti"] or {}).get("totale") or {}).get("oggi")
    if c is None:
        testi = "Conti non ancora pronti"
    elif not c and not (tot and any(tot.values())):
        testi = '<a href="/collegamenti/nuovo">Collega un servizio</a>'
    else:
        tot = tot or {"richieste": sum(x["oggi"]["richieste"] for x in c), "voce": 0, "spesa": sum(x["oggi"]["spesa"] for x in c)}
        n, l, spesa = tot["richieste"], tot["voce"], tot["spesa"]
        testi = f"<b>{mila(n)}</b> {'richiesta' if n == 1 else 'richieste'} di testo, " + (f"{mila(l)} {'lettura' if l == 1 else 'letture'}, " if l else "") + (f"circa {max(spesa, .01):.2f} $".replace(".", ",") if spesa else "nessuna spesa")
    return f"""<section class="punti" aria-label="Oggi"><dl>
<div><dt>Punti di YouTube</dt><dd>{testo}<progress max="{PUNTI_GIORNO}" value="{usati}" aria-label="Punti usati"></progress></dd></div>
<div><dt>Caricamenti</dt><dd><b>{p["caricamenti"]}</b> di {CARICAMENTI_GIORNO}<progress max="{CARICAMENTI_GIORNO}" value="{min(p["caricamenti"], CARICAMENTI_GIORNO)}" aria-label="Caricamenti fatti"></progress></dd></div>
<div><dt>AI</dt><dd>{testi}</dd></div></dl>{rifiuto}
{costi(q, bool(tiktok_pagina.chiave_di(ai)), bool(instagram_pagina.chiave_di(ai)))}{tiktok_pagina.piano(ai) or instagram_pagina.piano(ai)}
<p class="nota">Punti e caricamenti ripartono alle {alle(zero)}, fra <b data-fine="{int(zero)}">{fra(zero - time.time())}</b>. {diviso} Per l'AI ogni chiave ha la sua ora: è nella sua scheda, in <a href="/collegamenti">Collegamenti</a>. I punti sono una stima: il numero ufficiale è su Google Cloud, pagina delle quote.</p></section>"""


def elenco(tutti, q, ai, gettone, ferma, cesto={}, no=lambda e: None, canale=None):
    letti = q["letti"]
    letto = (f"{SCOLLEGATO} Pubblico o privato è quello salvato sul PC." if not q["collegato"] else (f"Pubblico o privato: letto da YouTube {quando(letti)}, si rilegge ogni {OGNI // 60} minuti. "
              + (f"Prossima lettura fra <span data-fine='{int(letti + OGNI)}'>{fra(letti + OGNI - time.time())}</span>." if letti + OGNI > time.time() else "La prossima è in arrivo.")) if letti else
             "Pubblico o privato: non ancora letto da YouTube, è quello salvato sul PC.") + ("" if not q["collegato"] else " Titoli, visite e tutti gli altri video si aggiornano in <a href='/'>Canale</a>.")
    rileggi = (f'<form method="post" action="/lettura"><input type="hidden" name="gettone" value="{gettone}"><button class="piano" name="cosa" value="stati">Aggiorna stati</button></form>'
               if not ferma else "")
    r = f"""{in_cima(q, gettone)}<div class="testa"><div><h1>Progetti sul PC</h1><p class="nota">{letto}</p></div>{rileggi}</div>{fascia(q, ai)}"""
    mancano = {m.NOME: {e["chiave"]: x for e in tutti.values() if (x := m.manca(e, q, ai)) and gruppo(e, canale) == "pubblico"} for m in PAGINE}
    for nome, loro in mancano.items():
        if not loro:
            continue
        pronte = sum(x["pronta"] for x in loro.values())
        voci = "".join(f'<li><a href="/v/{k}">{t(tutti[k]["titolo"])}</a>{"<span>copia pronta</span>" if x["pronta"] else ""}</li>' for k, x in loro.items())
        r += (f'<details class="mancano" open><summary>Da mandare su {nome}: {len(loro)}</summary><p class="nota">Pubblici su YouTube, non ancora su {nome}. '
              f'Copia già pronta: {pronte} su {len(loro)}.</p><ul>{voci}</ul></details>')
    tolti = postati()[1]
    collegate = [bool(m.chiave_di(ai)) for m in PAGINE]
    scheda = lambda e: (f'<li><a href="/v/{e["chiave"]}"><span class="riquadro">{copertina(e)}{timbro(e | {"stato": gruppo(e, canale)})}</span><span class="testo"><b>{t(e["titolo"])}</b>{stato_progetto(e, q, canale, mancano["TikTok"].get(e["chiave"]), tolti, collegate[0], mancano["Instagram"].get(e["chiave"]), collegate[1])}{barra(e, q, True)}</span></a></li>')
    if tutti:
        r += da_qui(*collegate)
    for s, nome in GRUPPI:
        e_ = [e for e in tutti.values() if gruppo(e, canale) == s]
        if e_:
            r += f'<section><h2>{nome} <small>{len(e_)}</small></h2>' + "".join(
                f'<ul class="video{classe}">{"".join(map(scheda, x))}</ul>' for classe, x in (("", [e for e in e_ if not e["verticale"]]), (" short", [e for e in e_ if e["verticale"]])) if x) + "</section>"
    if not tutti:
        r += "<p>Nessun video sul PC. Si creano con <a href='/scrivi'>Scrivi</a>, o dal PC.</p>"
    if q["voci"]:
        r += f'<section><h2>Ultime azioni</h2><ul class="lavori">{"".join(lavoro(v) for v in reversed([v for v in q["voci"] if v["stato"] != "in_corso"][-8:]))}</ul></section>'
    return r + ("<p class='nota'>Qui ci sono solo i video preparati sul PC: tutti gli altri sono in <a href='/'>Canale</a>. Per eliminarne uno mai pubblicato: aprilo, «Elimina» è in fondo. Eliminare un progetto non cancella il video da YouTube: succede solo con «Sostituisci», se scegli «Cancellalo per sempre».</p>" + nel_cestino(cesto, no, gettone))


def a_mano(azione, no, e, gettone, testo):
    """Una riga di «Fai a mano»: solo quello che adesso si puo' fare."""
    return "" if no[azione] else f"""<li><p>{testo}</p><form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}">
<button name="azione" value="{azione}" class="piano">{AZIONI[azione][0]}</button></form></li>"""


def programmare(e, no, gettone, esce):
    """Sotto il riquadro in cima, chiuso: chi vuole solo pubblicare ha il bottone nella prima schermata."""
    if e["tipo"] != "progetto" or not e["id"] or e["stato"] != "privato" or no["pubblica"] or no["programma"]:
        return ""
    dentro = scegli_data(e, gettone, "Cambia giorno e ora") + bottone("programma", e, gettone, "Annulla la programmazione") if esce else scegli_data(e, gettone, "Giorno e ora")
    return f"""<details class="quando" id="programma"><summary>{"Cambia o annulla la data" if esce else "Programma l'uscita"}</summary>{dentro}</details>"""


PAGINE = (tiktok_pagina, instagram_pagina)


def scegli_data(e, gettone, testo, azione="programma"):
    ora = datetime.now(ROMA) + timedelta(minutes=20)
    return f"""<form method="post" action="/azione" class="modulo"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}">
<label>{testo} (ora italiana)<input type="datetime-local" name="esce" min="{ora:%Y-%m-%dT%H:%M}" required></label><button name="azione" value="{azione}" class="piano">{"Programma" if azione in RETI else AZIONI[azione][0]}</button></form>"""


def bottone(azione, e, gettone, testo="", classe="piano", altro=""):
    return f"""<form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}">{altro}
<button name="azione" value="{azione}" class="{classe}">{testo or AZIONI[azione][0]}</button></form>"""


def studio(e, testo):
    return f'<a href="https://studio.youtube.com/video/{e["id"]}/edit" rel="noreferrer noopener" target="_blank">{testo}</a>'


def fuori(e):
    """Dove si vede adesso: (YouTube, Telegram)."""
    return bool(e["id"]) and not e["problema"] and e.get("vero", e["stato"]) == "pubblico", bool(e["telegram"]) and not e["problema"]


def togliere(e, no, gettone):
    """In fondo, lontano dalle azioni di tutti i giorni. Solo i pulsanti che servono."""
    yt, tg = fuori(e)
    if not yt and not tg:
        return ""
    voci = [("via", "Mette privato il video e poi toglie il post, con una conferma sola.")] * (yt and tg)
    voci += [("privato", "Solo YouTube. Il video non si cancella: si può ripubblicare.")] * yt
    voci += [("togli", "Solo il post. Il video resta dov'è.")] * tg
    righe = "".join(f"<li><p>{f"<b>{AZIONI[a][0]}.</b> {vai(no[a])}" if no[a] else testo}</p>{'' if no[a] else bottone(a, e, gettone)}</li>" for a, testo in voci)
    return f"""<section class="togliere" id="togli"><h2>Togliere il video</h2><ul>{righe}</ul>
{"".join(f"<p class='nota'>Su {n} il video resta: si toglie solo dal sito di {n}, dal tuo profilo.</p>" for x, n in RETI.items() if (e.get(x) or {}).get("stato") in ("pubblicato", "in_corso"))}<p class="nota">Passa davanti alle azioni in fila e non aspetta montaggi e caricamenti. Se in quel momento si sta pubblicando, sostituendo, mandando un post o cambiando i testi di un video, aspetta la fine: al massimo 5 minuti.{
f" Se da qui non funziona: {studio(e, 'YouTube Studio')}." if yt else ""}</p></section>"""


def sostituire(e, altri, gettone):
    """Il video nuovo al posto di uno gia' sul canale. `altri` = ({id: video}, id suggerito, quando si e' letto il canale), o None se adesso non si puo'."""
    if not altri:
        return ""
    letto = (f"Elenco del canale letto {quando(altri[2])}." if altri[2] else "L'elenco del canale non c'è ancora, o non si legge.") + ' Manca un video? In <a href="/">Canale</a> tocca «Aggiorna il canale».'
    if not altri[0]:
        return f'<section class="togliere" id="sostituisci"><h2>Sostituire un video vecchio</h2><p>{letto}</p></section>'
    nomi = {"pubblico": "pubblico", "privato": "privato", "non_in_elenco": "non in elenco", "programmato": "programmato"}
    voci = "".join(f'<option value="{t(i)}"{" selected" if i == altri[1] else ""}>{t(STRANI.sub("", v["titolo"])[:70])} ({nomi.get(v["stato"], "stato da rileggere")}{"" if v["visite"] is None else f", {v['visite']} visite"})</option>'
                   for i, v in sorted(altri[0].items(), key=lambda x: x[1]["data"] or "", reverse=True))
    return f"""<section class="togliere" id="sostituisci"><h2>Sostituire un video vecchio</h2><p>Questo diventa pubblico e il vecchio sparisce dal canale. Il vecchio si tocca per ultimo, solo se questo è uscito davvero.</p>
<form method="post" action="/azione" class="modulo largo"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}">
<label>Video vecchio<select name="vecchio" required><option value="">Scegli</option>{voci}</select></label>
<label class="casella"><input type="radio" name="modo" value="privato" checked> Mettilo privato: si può tornare indietro</label>
<label class="casella"><input type="radio" name="modo" value="cancella"> Cancellalo per sempre da YouTube</label>
<button name="azione" value="sostituisci" class="piano">Sostituisci</button></form>
<p class="nota">Prima ti chiedo conferma. Il collegamento cambia: visite, mi piace e commenti del vecchio non passano al nuovo. {letto}</p></section>"""


def rifare(e):
    """Un video gia' caricato non si cambia: si fa una versione nuova, che poi prende il suo posto."""
    if not e["id"] or e["tipo"] != "progetto" or e["problema"]:
        return ""
    return f"""<section class="togliere" id="rifai"><h2>Rifare questo video</h2><p>YouTube non lascia cambiare un video già caricato. Correggilo in <a href="/scrivi/progetto/{e["chiave"]}">Scrivi</a>: si salva come versione nuova. Quando è caricata, nella sua pagina trovi «Sostituisci».</p></section>""" if not e["file_suoi"] else """<section class="togliere" id="rifai"><h2>Rifare questo video</h2><p>YouTube non lascia cambiare un video già caricato. Questo usa file suoi (riprese, musica o immagini): la versione nuova si prepara dal PC, copiando la cartella del progetto con un altro nome. Quando è caricata, nella sua pagina trovi «Sostituisci».</p></section>"""


def eliminare(e, no, gettone):
    """Solo per chi non e' mai stato pubblico, e solo da fermo."""
    if no["elimina"]:
        return ""
    su = f" Su YouTube resta, privato: da lì si toglie in {studio(e, 'YouTube Studio')}." if e["id"] else ""
    return f"""<section class="togliere" id="elimina"><h2>Eliminare dal PC</h2><ul><li><p>Copione, voce, immagini e video vanno nel cestino. Per {GIORNI} giorni li puoi rimettere.{su}</p>{bottone("elimina", e, gettone)}</li></ul></section>"""


def sottotitoli(e):
    """Una riga: dove finiscono i sottotitoli."""
    if e["tipo"] != "progetto" or not e["parla"]:
        return ""
    return f"<p class='nota sotto_'><b>Sottotitoli:</b> {'scritti nel video e caricati' if e['scritti'] else 'caricati'} su YouTube.</p>"


def nel_cestino(cesto, no, gettone):
    """In fondo ai progetti: cosa c'e', fino a quando, e come si rimette."""
    if not cesto:
        return ""
    giorno = lambda x: f"{(d := datetime.fromtimestamp(x, ROMA)).day}/{d.month}/{d.year}"
    righe = "".join(f"""<li><p><b>{t(e["titolo"])}</b><span class="riga">Eliminato {quando(e["quando"])}. Si cancella da solo il {giorno(e["scade"])}.{f" È anche su YouTube, privato: si toglie in {studio(e, 'YouTube Studio')}." if e["id"] else ""}</span>{
        f'<span class="riga">{t(x)}</span>' if (x := no(e)) else ""}</p><div class="bottoni">{"" if x else bottone("rimetti", e, gettone)}{bottone("svuota", e, gettone)}</div></li>""" for e in cesto.values())
    return f'<section class="togliere" id="cestino"><h2>Cestino <small>{len(cesto)}</small></h2><ul>{righe}</ul></section>'


def rimasto(e, q, no, gettone):
    """L'ultima volta che si e' provato a togliere non e' andata del tutto: cosa e' ancora fuori, e il pulsante solo per quello."""
    r = ""
    for su, mia, altre, testo in zip(fuori(e), ("privato", "togli"), (("pubblica", "sostituisci"), ("telegram",)), (
            f"Il video risulta ancora pubblico su YouTube. Si può mettere privato a mano: {studio(e, 'apri YouTube Studio')}. Poi la pagina si mette a posto da sola alla prossima lettura, o premendo di nuovo «Metti privato».", "Il post risulta ancora sul canale Telegram.")):
        v = next((v for v in reversed(q["voci"]) if v["oggetto"] == e["chiave"] and v["azione"] in ("via", mia, *altre)
                  and (v["azione"] != "sostituisci" or v["stato"] in ("fatto", "avvisi", "meta"))), None)
        if su and v and v["azione"] not in altre and v["stato"] not in ("fatto", "avvisi", "in_corso"):
            if mia == "privato" and "non è del canale collegato" in v["testo"]:
                r += '<p class="allarme">Il video non è del canale collegato: da qui non si può mettere privato.</p>'
                continue
            r += f'<div class="allarme"><p>{testo}{" " + vai(no[mia]) if no[mia] in VAI else ""}</p>{"" if no[mia] else bottone(mia, e, gettone)}</div>'
    return r


def non_riuscita(e, q, incerti, detto):
    """L'ultima azione, se oggi e' andata male: il motivo si dice in cima, non solo in fondo alla pagina. `detto`: lo stesso guasto e' gia' spiegato da `rimasto`."""
    v = next((v for v in reversed(q["voci"]) if v["oggetto"] == e["chiave"]), None)
    if (not v or v["stato"] not in ("errore", "meta", "incerto", "rifiutata") or time.time() - (v["fine"] or 0) > 86400 or v["testo"].startswith("Annullata")
            or incerti.get(v["azione"]) and AZIONI[v["azione"]][3] or detto and v["azione"] in ("via", "privato", "togli") or any(x["oggetto"] == e["chiave"] for x in q["lavori"])
            or any(v["azione"] == m.R and m.da_guardare(e) for m in PAGINE)):
        return ""
    nome = AZIONI[v["azione"]][0] if v["azione"] in AZIONI else "Richiesta"
    return f'<div class="allarme" role="status"><p><b>{nome}: {ESITI[v["stato"]].lower()}, {quando(v["fine"])}.</b> {t(testo_esito(v))} <a href="#azioni">Vedi le azioni</a></p></div>'


def dollari(x):
    """Per eccesso, al centesimo."""
    return f"{max(.01, math.ceil(x * 100 - 1e-9) / 100):.2f} $".replace(".", ",")


FONTI = {"pixabay": "Pixabay", "coverr": "Coverr", "pexels": "Pexels", "commons": "Wikimedia Commons", "openverse": "Openverse", "met": "The Met", "cleveland": "Cleveland Museum of Art",
         "aic": "Art Institute of Chicago", "nasa": "NASA Images", "cloudflare": "Cloudflare (generata con AI)"}
SENZA_OCCHI = {"spento": "il controllo è spento in Collegamenti", "chiave": "serve una chiave Gemini gratuita, si mette in Collegamenti", "quota": "le richieste gratuite di oggi sono finite",
               "guasto": "Gemini non ha risposto bene", "miniatura": "la fonte non dà una miniatura"}


def immagini(e, scelte, no, q, gettone):
    """Una scheda per scena: miniatura dal nostro indirizzo, da dove viene, con che licenza, se l'AI l'ha guardata, e il bottone per averne un'altra."""
    scene, su = e.get("sfondi") or (e["scene_foto"] if scelte else []), bool(e["id"])      # gia' su YouTube: si guardano, non si cambiano
    if not scene:
        return ""
    k, vive, no, tutte_no = e["chiave"], materiale_pagina.vive(e, q), no["una_scena"], no["immagini"]
    doppie = {}
    for i, v in scelte.items():
        if isinstance(v.get("file"), str):
            doppie.setdefault(v["file"], []).append(i)
    ripetute = [i for i, _ in scene if scelte.get(i, {}).get("ripetuta") and len(doppie.get(scelte[i].get("file"), [])) > 1]
    campo = lambda v, c, n=80: t(STRANI.sub(" ", v[c])[:n]) if isinstance(v.get(c), str) else ""
    modulo = lambda testo, scena="": (f'<form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{k}">{scena}'
                                      f'<button name="azione" value="immagini" class="piano">{testo}</button></form>')
    r, mancano = "", 0
    for i, titolo in scene:
        v = scelte.get(i) or {}
        if i in e["rotte"]:
            v = {"tipo": "grafica", "perche": materiale_pagina.NON_SI_APRE if v else "nel video montato è rimasta senza"}
        if vera := v.get("tipo") in ("foto", "clip"):
            mia = v.get("fonte") == "mio"
            pagina, fonte = v.get("pagina"), FONTI.get(v.get("fonte"), "Fonte sconosciuta")
            fonte = f'<a href="{t(pagina)}" rel="noreferrer noopener" target="_blank">{fonte}</a>' if isinstance(pagina, str) and re.fullmatch(r"https://[\w.-]{4,80}/[^\s<>]{0,400}", pagina) else fonte
            figura = (f'<img src="/f/{k}/scena-{i}" alt="{campo(v, "titolo") or f"Immagine della scena {i}"}" loading="lazy">' if isinstance(v.get("mini"), str) else '<span class="vuota">La fonte non dà una miniatura</span>')
            detto = f'<p>{"Video" if v["tipo"] == "clip" else "Foto"} caricat{"o" if v["tipo"] == "clip" else "a"} da te.</p>' if mia else (f'<p>{"Clip" if v["tipo"] == "clip" else "Foto"} da {fonte}{", di " + campo(v, "autore") if v.get("autore") else ""}. Licenza: {campo(v, "licenza") or "non indicata"}.</p>'
                     + ('<p class="nota">Controllata dall\'AI' + (", un solo fotogramma" if v["tipo"] == "clip" else "") + (f": ci vede «{campo(v, 'vede')}»" if campo(v, "vede") else "") + ".</p>" if v.get("controllata") is True else
                        f'<p class="nota">Non controllata dall\'AI: {SENZA_OCCHI.get(v.get("perche_no"), "è stata scelta prima")}. Guardala bene.</p>'))
            if i in e["da_confermare"]:
                detto += '<p class="allarme">Hai cambiato il testo di questa scena dopo averla messa: controlla che vada ancora bene. Se no «Cambia», o «Metti la tua».</p>'
            if i in ripetute:
                altre = [str(j) for j in doppie[v["file"]] if j != i]
                detto += f'<p class="ripetuta"><b>Immagine ripetuta</b>, la stessa {"della scena" if len(altre) == 1 else "delle scene"} {" e ".join(altre)} ma {"da un altro punto" if v["tipo"] == "clip" else "tagliata diversa"}: per questa non c\'era altro. La puoi cambiare.</p>'
        elif v:
            figura, detto = '<span class="vuota">Scena vuota</span>', f'<p>Nessuna immagine: {campo(v, "perche", 160) or "niente di adatto"}. <a href="#vuote">Riempila</a></p>'
        else:
            figura, detto, mancano = f'<span class="vuota">{"Senza immagine" if su else "Da cercare"}</span>', "", mancano + 1
        if su or not vera:                               # le vuote hanno le loro due strade in cima
            leva = ""
        elif x := vive.get(i) or vive.get(None):
            leva = materiale_pagina.attesa(x)
        else:
            leva = "" if no else f'<div class="bottoni">{modulo("Cambia", f"""<input type="hidden" name="scena" value="{i}">""")}{materiale_pagina.campo(e, i, gettone, "Metti la tua")}</div>'
        r += f'<li><span class="riquadro">{figura}</span><div><h3>Scena {i}{": " + t(titolo[:80]) if titolo else ""}</h3>{detto}{leva}</div></li>'
    if su:
        return f'<section id="immagini"><h2>Immagini</h2><p>Quelle scelte per questo video. È già su YouTube: da qui si riempiono solo le scene vuote.</p><ul class="immagini">{r}</ul></section>'
    testa = "" if not ripetute else f'<p class="allarme">{"La scena" if len(ripetute) == 1 else "Le scene"} {", ".join(map(str, ripetute))} {"usa" if len(ripetute) == 1 else "usano"} un\'immagine già vista in un\'altra scena. Se non ti va, «Cambia» ne cerca un\'altra, o metti la tua.</p>'
    testa += ('<p class="allarme">Le immagini sono cambiate dopo il montaggio: il video va rimontato, se no restano quelle di prima.</p>' if e["rimontare"] else "")
    no = tutte_no
    tutte = "" if no or vive or not (mancano or e["vecchie"]) else modulo("Cerca le immagini" if mancano == len(scene) else "Cerca quelle che mancano" if mancano else "Aggiorna quelle delle scene cambiate")
    if not tutte and not no and not vive and any(v.get("riprova") is True for v in scelte.values()):
        tutte = modulo("Cerca di nuovo per le ripetute")      # ripetute per un guasto, la quota o il tempo finito: altro da cercare c'e' ancora
    if not tutte and not no and not vive and any(v.get("tipo") in ("foto", "clip") and v.get("metro") != 2 for v in scelte.values()):
        tutte = modulo("Ricontrolla tutte")              # scelte prima del controllo severo, o mai guardate
    return (f'<section id="immagini"><h2>Immagini</h2>{testa}<p>Una foto o una clip gratuita dietro ogni scena. Con una chiave Gemini gratuita l\'AI le guarda tutte: se una non mostra quello che dice la scena, la cambio da solo. «Cambia» ne cerca un\'altra e quella di adesso non torna più; con «Metti la tua» carichi una foto o un video. Se per una scena non c\'è niente, riuso '
            f'un\'immagine già buona di questo video, tagliata diversa, e te lo dico. «Fai tutto» cerca da solo quelle che mancano. Dopo un cambio il video va rimontato.</p>{f"<p>{vai(no)}</p>" if no and not vive else ""}{tutte}<ul class="immagini">{r}</ul></section>')


def quante(n, cosa="letture"):
    return f"1 {'lettura' if cosa == 'letture' else cosa}" if n == 1 else f"{n} {cosa}"


def costo_voce(n, stima, chiavi):
    """Prima di partire: quante letture e quanto possono costare al massimo. `chiavi` da collegamenti.per_la_voce."""
    if not n:
        return ""
    gratis, paga = chiavi or (True, True)
    return f"{'Manca' if n == 1 else 'Mancano'} {quante(n)} della voce. " + (
        "Uso prima quelle gratuite; se non bastano, spendo " if gratis and paga else "Spendo " if paga else "") + (
        f"al massimo circa {dollari(stima)}, sempre dentro il tuo tetto." if paga else "Uso solo quelle gratuite: non spendo niente.")


DICO = {"voce": "Sto facendo la voce", "immagini": "Sto cercando le immagini", "monta": "Sto montando il video", "carica": "Sto caricando il video su YouTube, privato", "completa": "Sto mandando copertina e sottotitoli",
        "pubblica": "Lo sto rendendo pubblico", "programma": "Sto impostando la data di uscita", "telegram": "Sto mandando il post su Telegram", "sostituisci": "Lo sto mettendo al posto del vecchio", "via": "Lo sto togliendo da YouTube e da Telegram", "privato": "Lo sto mettendo privato",
        "togli": "Sto togliendo il post da Telegram", "tiktok": "Sto mandando il video a Buffer, per TikTok", "tiktok_annulla": "Lo sto togliendo dalla coda di TikTok", "tiktok_sblocca": "Sto controllando in Buffer", "instagram": "Sto mandando il video a Buffer, per Instagram", "instagram_annulla": "Lo sto togliendo dalla coda di Instagram", "instagram_sblocca": "Sto controllando in Buffer", "elimina": "Lo sto spostando nel cestino"}
FA = {"voce": "faccio la voce", "immagini": "cerco le immagini", "monta": "monto il video", "carica": "lo carico su YouTube, privato"}


def fila_di(e, da, dopo=False):
    """Quello che «Fai tutto» fa dal passo `da` in poi (`dopo`: dopo quel passo), in parole. Le immagini solo se ce ne sono da cercare."""
    p = passi_di(e)
    r = [FA[a] for a in p[(p.index(da) if da in p else 0) + dopo:] if a != "immagini" or a == da or e["da_cercare"]]
    return ", ".join(r[:-1]) + " e " + r[-1] if len(r) > 1 else "".join(r)


def poi(e, a):
    return "Poi mi fermo: lo vedi solo tu." if a == "carica" else f"Dopo {fila_di(e, a, True)}, poi mi fermo." if a in DA_SOLO else ""


def occhi(e, dove=""):
    """Accanto a «Pubblica»: immagini che nessuno ha guardato. La licenza di una foto non copre marchi e volti."""
    n, mie = e["da_guardare"], e["da_confermare"]
    return ("" if not mie else f'<p class="allarme"><b>Scena {", ".join(map(str, mie))}:</b> hai cambiato il testo dopo aver messo la tua foto o il tuo video. Controlla che vada ancora bene. <a href="{dove}#immagini">Vedi le immagini</a></p>') + (
        "" if not n else f'<p class="allarme"><b>Guarda le immagini: marchi e volti.</b> L\'AI non ha controllato {n} foto o clip su {e["con_foto"]}. '
                             f'<a href="{dove}#immagini">Vedi le immagini</a></p>')


def lette(v):
    """(frasi gia' lette, frasi in tutto) di una voce in corso, comprese quelle che c'erano gia'."""
    n = v.get("letture") or v.get("totale") or 0
    return min(n, n - (v.get("totale") or 0) + (v.get("parti") or [0])[0]), n


def senza_numero(v):
    """Il comando non ha ancora detto a che punto e', o sta facendo un pezzo che non sa misurare: niente percentuale inventata."""
    p = v.get("parti")
    return v["avanzamento"] is None and not (v["azione"] == "voce" and lette(v)[1]) or v["azione"] == "monta" and (not p or p[0] == p[1]) or v["azione"] == "carica" and v["avanzamento"] == 100


def progresso(e, q):
    """La barra: {passi: una percentuale per passo (voce, immagini se servono, montaggio, caricamento), ora: quale, tutto: percento di tutto il lavoro o None se non si sa, testo, fermo}.
    Solo da quello che i comandi hanno scritto e dai file: mai dal tempo passato. None = niente da mostrare."""
    k, c = e["chiave"], q["catene"].get(e["chiave"], {})
    v = next(iter(sorted((x for x in q["lavori"] if x["oggetto"] == k and x["azione"] not in ("ferma", "annulla")), key=lambda x: x["stato"] != "in_corso")), None)
    if not q["vivo"] or e["tipo"] == "cestino":
        return None
    if v and (v["azione"] not in ("tutto", *DA_SOLO) or v.get("scena")):      # «Cambia» per una scena sola non e' un passo
        return {"passi": [0], "ora": 0, "tutto": None, "testo": "In fila" if v["stato"] == "coda" else "In corso", "fermo": False}
    if e["tipo"] != "progetto":
        return None
    resto = None if e["id"] else prossimo(e | {"stato": e.get("vero", e["stato"])})
    fila = passi_di(e)
    dove = lambda a: fila.index(a) if a in fila else len(fila)
    corre, fermo = v and v["stato"] == "in_corso", False
    if v and v["azione"] in DA_SOLO:
        i = dove(v["azione"])
    elif c.get("stato") == "attiva" and not e["problema"]:
        i = max(dove(c["passo"]) if c.get("passo") else 0, dove(resto))      # l'elenco puo' essere di qualche secondo fa: mai indietro
    elif v:
        i = dove(resto)
    elif c.get("stato") == "ferma" and resto and not superata(k, c, q):
        i, fermo = dove(resto), True
    else:
        return None
    a = fila[i] if i < len(fila) else ""
    x = v if corre else next((x for x in reversed(q["voci"]) if fermo and x["id"] == c.get("richiesta") and x["azione"] == a), None)
    fatte, n = lette(x) if corre and a == "voce" else (e["letture"] - e["senza_voce"], e["letture"])
    qui = (x.get("arrivato") if fermo else x["avanzamento"]) or 0 if x and a != "voce" else 0
    qui = fatte * 100 // n if a == "voce" and n else qui
    passi = [100 if j < i else min(99, int(qui)) if j == i else 0 for j in range(len(fila))]
    if fermo:
        testo = {"voce": "Fermo alla voce" + (f", {fatte} di {n} già fatte" if fatte else ""), "immagini": "Fermo alle immagini", "monta": "Fermo al montaggio", "carica": "Fermo al caricamento"}[a]
    elif not corre:
        testo = {"voce": "Voce, sto per partire", "immagini": "Immagini, sto per partire", "monta": "Montaggio, sto per partire", "carica": "Caricamento, sto per partire"}.get(a, "Quasi finito")
    elif a == "voce":
        testo = f"Voce {min(n, fatte + 1)} di {n}" if n else "Voce"
    elif a == "immagini":
        testo = "Immagini, comincio a cercare" if x["avanzamento"] is None else f"Immagini {int(x['avanzamento'])}%"
    elif a == "monta":
        p = x.get("parti")
        testo = "Montaggio, preparo le scene" if not p else f"Montaggio, scena {p[0] + 1} di {p[1]}" if p[0] < p[1] else "Montaggio, unisco le scene"
    else:
        testo = "Caricamento" if x["avanzamento"] is None else f"Caricamento {int(x['avanzamento'])}%" if x["avanzamento"] < 100 else "Caricato, metto copertina e sottotitoli"
    return {"passi": passi, "ora": i, "tutto": None if corre and senza_numero(x) else sum(passi) // len(passi), "testo": testo, "fermo": fermo}


def superata(k, c, q):
    """Dopo la fermata qualcosa e' stato fatto a mano: quel motivo non vale piu'."""
    return any(v["oggetto"] == k and v["azione"] in DA_SOLO and not v.get("scena") and v["stato"] in ("fatto", "avvisi") and (v["fine"] or 0) > c.get("ora", 0) for v in q["voci"])


def barra(e, q, piccola=False):
    """Dentro c'e' un tratto per passo. A righe = si lavora ma non si sa quanto manca. La aggiorna anche app.js, senza ricaricare."""
    if not (p := progresso(e, q)):
        return ""
    tutto = p["tutto"]
    tratti = "".join(f'<progress max="100" value="{x}"{" class=mosso" if j == p["ora"] and tutto is None else ""}></progress>' for j, x in enumerate(p["passi"]))
    return (f'<span class="avanti{" fermo" if p["fermo"] else ""}{" piccola" if piccola else ""}" data-barra="{e["chiave"]}" role="progressbar" aria-label="Avanzamento del video" aria-valuemin="0" aria-valuemax="100"'
            f'{"" if tutto is None else f" aria-valuenow={tutto}"} aria-valuetext="{t(p["testo"])}{"" if tutto is None else f", in tutto {tutto}%"}"><span class="tratti">{tratti}</span>'
            f'<span class="dice"><span>{t(p["testo"])}</span><span>{"" if tutto is None else f"{tutto}% in tutto"}</span></span></span>')


def detto(v, q):
    """Cosa succede adesso, per un'azione in fila o in corso. Lo rilegge anche app.js, senza ricaricare."""
    if v["azione"] == "ferma":
        return "Mi sto fermando."
    if v["stato"] == "coda":
        return "In fila: parto appena finisce un altro lavoro." if any(x["stato"] == "in_corso" for x in q["lavori"]) else "Sto per partire."
    c = q["catene"].get(v["oggetto"], {})
    if c.get("stato") == "ferma" and c.get("richiesta") == v["id"] and v["azione"] in ("voce", "immagini", "monta"):
        return "Mi sto fermando: finisco la lettura già chiesta." if v["azione"] == "voce" else "Mi sto fermando."
    che = f"{'Preparo quello che hai caricato' if v.get('materiale') else 'Sto cercando un' + chr(39) + 'immagine'} per la scena {int(v['scena'])}" if v.get("scena") else DICO.get(v["azione"], "Sto lavorando")
    if v["azione"] == "voce" and lette(v)[1]:
        fatte, n = lette(v)
        return f"{che}: {min(n, fatte + 1)} di {n}."
    if v["azione"] in RETI and v.get("fase") != "invio":
        return f"Sto preparando la copia per {RETI[v['azione']]}."
    if v["azione"] == "carica" and v["avanzamento"] == 100:
        return "Il video è su YouTube, privato: ora metto copertina e sottotitoli."
    if senza_numero(v):
        return f"{che}."
    return f"{che}: scena {v['parti'][0] + 1} di {v['parti'][1]}." if v["azione"] == "monta" else f"{che}: {int(v['avanzamento'])}%."


def strade(testo, k):
    """Dove si sistema quello che dice il motivo."""
    r = [x for parola, x in (("Collegamenti", '<a href="/collegamenti">Apri Collegamenti</a>'), ("tetto di spesa", '<a href="/collegamenti">Guarda i tetti in Collegamenti</a>'),
                             ("chiave Gemini.", '<a href="/collegamenti/nuovo/gemini">Collega Gemini</a>'), ("in Scrivi", f'<a href="/scrivi/progetto/{k}">Correggi il copione</a>'),
                             ("pagina Aiuto", '<a href="/aiuto#youtube">Come si collega il canale</a>'),
                             ("YouTube Studio", '<a href="https://studio.youtube.com" rel="noreferrer noopener" target="_blank">Apri YouTube Studio</a>')) if parola in testo]
    return f'<p class="strade">{" ".join(r)}</p>' if r else ""


def elenca(x):
    return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " e " + x[-1]


def maiuscola(x):
    return x[:1].upper() + x[1:]


def adesso(e, q, no, incerti, gettone, chiavi, esce, canale="", ai=None):
    """La frase in cima (vedi `_adesso`). Se su YouTube non e' pubblico ma TikTok c'entra, lo dice lo stesso."""
    r = _adesso(e, q, no, incerti, gettone, chiavi, esce, canale, ai)
    for m in PAGINE:
        come, frase = m.frase(e, q, ai)
        if e.get("vero", e["stato"]) in ("privato", "sparito") and r[4] != "lavora" and come in ("si", "altro"):
            nota = f"Su {m.NOME} il video c'è, e lì resta pubblico." if come == "si" else maiuscola(frase) + "."
            r = (r[0], f"{r[1]}<p>{nota}</p>", *r[2:])
    return r


def _adesso(e, q, no, incerti, gettone, chiavi, esce, canale, ai):
    """La frase in cima: cosa succede adesso e chi deve fare cosa, con un bottone solo. Torna (frase, sotto, bottone, azione del bottone, tono)."""
    k, s = e["chiave"], e.get("vero", e["stato"])
    miei = sorted((x for x in q["lavori"] if x["oggetto"] == k), key=lambda x: x["stato"] != "in_corso")
    c = q["catene"].get(k, {})
    fermo = lambda perche, sotto="", b="", a="": (f"Fermo: {perche[:1].lower() + perche[1:] if perche.startswith(('Il ', 'Le ', 'La ', 'Non ', 'Per ', 'Un ', 'Manca', 'Raggiunto')) else perche}", sotto, b, a, "fermo")
    premi = lambda a, testo="": (bottone(a, e, gettone, testo, ""), a)
    if not q["vivo"]:
        return fermo("sul PC il programma è spento.", "<p>Da qui non si può riaccendere. Quello che è già fatto resta.</p>")
    if miei:
        v = miei[0]
        dopo = poi(e, v["azione"]) if c.get("stato") == "attiva" else ""
        ferma = premi("ferma") if not no["ferma"] else (fermare(v, q, gettone), "annulla")
        return f'<span data-detto="{v["id"]}">{t(detto(v, q))}</span>', f"<p>Non devi fare niente. {dopo}</p>", *ferma, "lavora"
    if c.get("stato") == "attiva":
        altro = any(x["stato"] == "in_corso" for x in q["lavori"])
        return "In fila: parto appena finisce un altro lavoro." if altro else "Sto passando al prossimo passo.", "<p>Non devi fare niente.</p>", *premi("ferma"), "lavora"
    pronti = [x for x in tiktok_pagina.attesi(e, q) if s == "pubblico" and not (x == "telegram" and e["telegram"])]
    if pronti:
        su = [m.NOME for m in PAGINE if m.frase(e, q, ai)[0] == "si"]
        gia = (", e " if su else " e ").join(["è pubblico su YouTube" + "".join(f" e su {n}" for n in su)] + ["il post è su Telegram"] * bool(e["telegram"]))
        return f"{maiuscola(gia)}. Adesso va anche su {' e '.join(({'telegram': 'Telegram'} | RETI)[x] for x in pronti)}.", "<p>Non devi fare niente.</p>", "", "", "lavora"
    if s == "sparito":
        return "Su YouTube questo video non c'è più.", "<p>Quello che è sul PC resta.</p>", "", "", "fermo"
    if e["problema"]:
        return fermo(t(e["problema"]), strade(e["problema"], k))
    if not e["id"]:
        passo = prossimo(e | {"stato": s})
        if (passo == "carica" or passo == "immagini" and e["vuote"]) and incerti["carica"]:
            return fermo("non so se l'ultimo caricamento è riuscito.", "<p>Guarda in YouTube Studio se il video c'è già. Da solo non lo rifaccio, per non averne due copie. Se non c'è, tocca «Carica di nuovo».</p>"
                         + strade("YouTube Studio", k), *(("", "") if no["carica"] else premi("carica", "Carica di nuovo")))
        # fermata superata: dopo, qualcosa e' stato fatto a mano
        dopo = superata(k, c, q)
        costo = f'<p class="nota">{costo_voce(e["senza_voce"], e["stima"], chiavi)}</p>' if e["senza_voce"] else ""
        if no["tutto"]:
            return fermo(t(no["tutto"]), (f"<p>{vai(no['tutto'])}</p>" if no["tutto"] in VAI else "") + costo)
        if e["senza_voce"] and chiavi and not any(chiavi):
            return fermo("per fare la voce serve una chiave Gemini.", "<p>Ce n'è una gratuita. Collegala, poi torna qui.</p>", '<a class="bottone" href="/collegamenti/nuovo/gemini">Collega Gemini</a>', "")
        if c.get("stato") == "ferma" and not dopo:
            perche = c.get("perche") if isinstance(c.get("perche"), str) else ""
            if c.get("attende") == "vuote" and e["vuote"]:
                return fermo(f"{t(quali(e['vuote']))}. Non monto e non carico finché {'non è piena' if len(e['vuote']) == 1 else 'non sono piene'}.", f"<p>{'Riempila' if len(e['vuote']) == 1 else 'Riempile'} qui sopra: appena è fatto riparto da solo.</p>{costo}", *premi("tutto", "Cerca di nuovo"))
            return fermo(t(perche) if perche != FERMATO else "l'hai fermato tu. Quello che era già fatto resta.", f"<p>Tocca «Riprendi»: riparto {DA[passo]}.</p>{strade(perche, k)}{costo}", *premi("tutto", "Riprendi"))
        if e["vuote"] and passo == "immagini" and not e["da_cercare"]:      # montato prima, con la grafica al posto di un'immagine
            una = len(e["vuote"]) == 1
            return ("C'è una scena vuota: riempila, poi tocca «Fai tutto»." if una else "Ci sono scene vuote: riempile, poi tocca «Fai tutto»."), f"<p>Se tocchi «Fai tutto» {'la cerco io' if una else 'le cerco io'}, poi monto e carico, privato. Se non trovo niente mi fermo e te lo dico.</p>{costo}", *premi("tutto"), "tocca"
        fatto = s == "pronto"
        frase = ("Il video è montato: tocca «Fai tutto»." if passo == "carica" else "Il copione è pronto: tocca «Fai tutto»." if not fatto else
                 "Il video è montato, ma senza immagini: tocca «Fai tutto»." if passo == "immagini" and not e["con_foto"] and not e["vecchie"] else "Il video va rimontato: tocca «Fai tutto».")
        return frase, f"<p>Da solo {fila_di(e, passo)}: lo vedi solo tu. Poi mi fermo, e decidi tu se renderlo pubblico.</p><p>Vuoi una musica sotto? <a href='/scrivi/progetto/{k}#musica'>Caricala o sceglila</a> prima di partire.</p>{costo}", *premi("tutto"), "tocca"
    if s == "privato":
        if esce and not no["pubblica"]:
            return (f"Uscita programmata: {quando(esce)}.", f"<p>Fino ad allora lo vedi solo tu. YouTube lo pubblica da solo, anche a PC spento.{" Dopo mando il post su Telegram: a quell'ora serve il PC acceso." if "telegram" in tiktok_pagina.attesi(e, q) else ""}</p>{occhi(e)}", *premi("pubblica", "Pubblica subito"), "fatto")
        if e["mancano"] and not no["completa"]:
            return (f"Caricato, ma {'manca' if len(e['mancano']) == 1 and e['mancano'] != ['sottotitoli'] else 'mancano'} {' e '.join('la copertina' if x == 'miniatura' else 'i sottotitoli' for x in e['mancano'])}: tocca «{AZIONI['completa'][0]}».",
                    f"<p>Il video è su YouTube, privato: lo vedi solo tu. Se ti va bene così, per pubblicarlo c'è «Invia a YouTube», in «A che punto è».</p>{occhi(e)}" if not no["pubblica"] else "<p>Il video è su YouTube, privato: lo vedi solo tu.</p>", *premi("completa"), "tocca")
        if no["pubblica"]:
            return "È su YouTube, privato.", f"<p>{vai(no['pubblica'])}</p>", "", "", "fermo"
        return "Pronto da guardare: se ti piace, tocca «Pubblica».", f"<p>È su YouTube, privato: lo vedi solo tu. Prima di pubblicare ti chiedo conferma.</p>{occhi(e)}", *premi("pubblica"), "tocca"
    dove = "È pubblico su YouTube" if s == "pubblico" else "È su YouTube"
    da = [m.R for m in PAGINE if s == "pubblico" and m.R not in tiktok_pagina.attesi(e, q) and m.si_manda(e, no)]
    anche = "".join(bottone(x, e, gettone) for x in da)      # pubblico e non ancora li': il bottone sta in vista, non solo in fondo
    # la frase nomina ogni posto dove il video sta davvero, e quello che manca
    dette = [(m.NOME, *m.frase(e, q, ai)) for m in PAGINE]
    su = [n for n, come, _ in dette if come == "si"]
    qui = [dove[:1].lower() + dove[1:] + "".join(f" e su {n}" for n in su)] + ["il post è su Telegram"] * bool(e["telegram"])
    unite = (", e " if su else " e ").join(qui)
    altro = [frase for _, come, frase in dette if come == "altro"] + ["non si sa se il post è su Telegram"] * (e["telegram"] is None)
    mancano = ["Telegram"] * (e["telegram"] is False) + [n for n, come, _ in dette if come == "manca"]
    intera = " ".join([f"{maiuscola(unite)}."] + [f"{maiuscola(x)}." for x in altro] + ([f"{'Manca' if len(mancano) == 1 else 'Mancano'} {elenca(mancano)}."] if mancano else []))
    if e["telegram"] and da:
        return intera, "<p>Prima di mandarlo ti chiedo conferma.</p>", premi(da[0])[0] + "".join(bottone(x, e, gettone) for x in da[1:]), da[0], "fatto"
    if e["telegram"]:
        return (intera if altro or mancano else f"Finito: {unite}."), "", "", "", "fatto"
    if no["telegram"]:
        return intera, f"<p>Post su Telegram: {vai(no['telegram'])}</p>", anche, da[0] if da else "", "fatto"
    tasto, a = premi("telegram")
    return intera, f"<p>Se vuoi, manda anche il post su Telegram{', nel canale ' + t(canale) if canale else ''}. Prima ti chiedo conferma.</p>", tasto + anche, a, "fatto"


FERMATO = "L'hai fermato tu. Quello che era già fatto resta."      # come catena.py
DA = {"voce": "dalla voce", "immagini": "dalle immagini", "monta": "dal montaggio", "carica": "dal caricamento"}


def spesa(e, q):
    """Quanto e' costata la voce, dalle azioni fatte da qui."""
    x = [v for v in q["voci"] if v["oggetto"] == e["chiave"] and v["azione"] == "voce" and v["stato"] not in ("in_corso", "rifiutata")]
    if not x:
        return ""
    tot = sum(v.get("speso") or 0 for v in x)
    return (f", spesi circa {dollari(tot)}" if tot else ", senza spendere" if all("speso" in v for v in x) else "") + (". Una lettura interrotta può essere costata: il conto è in Collegamenti" if any("speso" not in v for v in x) else "")


def tappe(e, q, no, ai=None, gettone="", canale=""):
    """A che punto e': fatto, adesso, dopo. Gli ultimi tre passi sono gli invii, ognuno col suo stato e il suo bottone (con la conferma)."""
    k, s, y = e["chiave"], e.get("vero", e["stato"]), e["id"]
    c = q["catene"].get(k, {})
    vivo = next((x["azione"] for x in sorted(q["lavori"], key=lambda x: x["stato"] != "in_corso") if x["oggetto"] == k), "")
    vivo = (c.get("passo") or prossimo(e | {"stato": s})) if vivo in ("", "tutto") and c.get("stato") == "attiva" else vivo
    righe = []
    if e["tipo"] == "progetto":
        n, manca = e["letture"], e["senza_voce"]
        resto = None if y else prossimo(e | {"stato": s})
        passi = passi_di(e)
        fatti = passi[:passi.index(vivo if vivo in passi else resto)] if resto or vivo in passi else passi
        stato = lambda a: "ora" if a == vivo else "fatto" if a in fatti else "fermo" if a == resto and c.get("stato") == "ferma" and not vivo else "dopo"
        voce = "Non c'è testo da leggere." if not n else f"{quante(n)}{spesa(e, q)}." if stato("voce") == "fatto" else f"{quante(n - manca)} su {n} già fatte." if 0 < manca < n else ""
        foto, tutte = stato("immagini"), len(e["scene_foto"])
        if e["salto"]:
            foto, dice = "salto", e["salto"]
        elif not e["scelte"] and y:
            foto, dice = "salto", "Caricato senza cercarle."
        else:
            n_ = len(e["vuote"])
            dice = "" if not e["scelte"] else f"{e['con_foto']} su {tutte} con foto o clip{'' if not n_ else ', 1 scena vuota' if n_ == 1 else f', {n_} scene vuote'}." + (
                f" Non controllate dall'AI: {e['da_guardare']}." if e["da_guardare"] else "")
        rifare = "C'è già, ma va rifatto." if s == "pronto" and stato("monta") in ("dopo", "fermo") else ""
        righe = [("Copione", "fatto", ""), ("Voce", stato("voce"), voce), ("Immagini", foto, dice), ("Montaggio", stato("monta"), rifare), ("Caricamento privato", stato("carica"), "Lo vedi solo tu." if y or vivo == "carica" else "")]
    elif y:
        righe = [("Su YouTube", "fatto", "")]
    coda = {x["azione"] for x in q["lavori"] if x["oggetto"] == k and x["stato"] == "coda"}
    FILA = "In fila: parte appena finisce un altro lavoro."

    def invio(a, fatto, testo):
        """(stato, testo, bottone) di un invio: il bottone c'e' solo se adesso si puo'."""
        if fatto:
            return "fatto", "", False
        if vivo == a and a not in coda:
            return "ora", "", False
        if a in coda:
            return "coda", FILA, False
        return ("dopo", testo, False) if no[a] else ("manca", testo, True)
    pubblico = s == "pubblico"
    yt = invio("pubblica", pubblico, "Lo decidi tu." if y else "Si fa dopo il caricamento privato su YouTube.")
    if yt[2] and e["da_guardare"]:
        yt = (yt[0], yt[1] + " <b>Guarda le immagini: marchi e volti.</b>", True)
    tg, auto = no["telegram"], "telegram" in tiktok_pagina.attesi(e, q)
    post = invio("telegram", e["telegram"], "Parte da solo." if auto else vai(tg) if tg in VAI else "Lo decidi tu." + (f" Canale: {t(canale)}." if canale else ""))
    if auto and post[0] in ("manca", "dopo"):
        post = ("dopo", "Parte da solo.", False)
    elif post[2] and s == "youtube":
        post = (post[0], post[1] + " Se il video non è ancora pubblico, non parte niente.", True)
    elif e["telegram"] is None and post[0] not in ("ora", "coda"):      # mentre parte e' «non si sa» per forza
        post = ("fermo", vai(tg) if tg else "", False)
    righe = [(n, x, testo, "") for n, x, testo in righe]
    invii = [("Invia a YouTube", "pubblica", "Pubblica su YouTube", yt), ("Invia a Telegram", "telegram", "Manda su Telegram", post)]
    for m in PAGINE if ai else ():
        if x := m.riga(e, q, ai, no):
            if x[0] in ("manca", "dopo", "coda") and m.chiave_di(ai):
                x = (x[0], x[1] + m.limiti_brevi(ai), x[2])
            invii.append((f"Invia a {m.NOME}", m.R, f"Manda su {m.NOME}", x))
    righe += [(n, x, testo, bottone(a, e, gettone, b) if puo and e.get("vero", e["stato"]) != "sparito" else "") for n, a, b, (x, testo, puo) in invii]
    parola = {"fatto": "Fatto", "ora": "In corso", "fermo": "Fermo qui", "dopo": "Dopo", "salto": "Saltato", "no": "Non si manda", "manca": "Da fare", "coda": "In coda"}
    return "".join(f'<li class="{"salto" if x == "no" else x}"{" aria-current=step" if x == "ora" else ""}><h3>{n}</h3><span>{parola[x]}</span>{f"<p>{testo}</p>" if testo else ""}{tasto}</li>' for n, x, testo, tasto in righe)


def dettaglio(e, q, no, incerti, gettone, canale="", esce=None, chiavi=None, scelte=None, altri_=None, ai=None):
    import descrizioni_pagina                           # importa pagine: qui, non in cima
    k, y = e["chiave"], e["id"]
    intera, con_blocchi = descrizioni_pagina.su_youtube(e)
    video = (f'<video controls preload="none" playsinline {f"poster=/f/{k}/copertina" if e["copertina"] else ""} src="/f/{k}/video"></video>' if e["video"]
             else '<p class="vuota">Il video non c\'è ancora.</p>')
    via_ = e["stato"] == "sparito"
    frase, sotto, tasto, principale, tono = adesso(e, q, no, incerti, gettone, chiavi, esce, canale, ai)
    nuda = " Adesso è senza immagini: per averle, «Fai tutto»." if e["da_cercare"] and not e["con_foto"] and e["stato"] == "pronto" else ""
    ferma_ = f'<li><p><b>{AZIONI["carica"][0]}: bloccato.</b> {no["carica"]}</p></li>' if no["carica"] in RIMONTA.values() else ""
    mano = "" if via_ else "".join(a_mano(a, no, e, gettone, testo) for a, testo in (
        ("voce", f"Solo la voce, senza montare. {costo_voce(e['senza_voce'], e['stima'], chiavi)}"),
        ("monta", "Solo il montaggio: scene, voce e sottotitoli insieme." + (" Si rifà se hai cambiato qualcosa." if e["stato"] == "pronto" else "")),
        ("carica", f"Solo il caricamento, privato.{nuda}"),
        ("completa", "Rimanda copertina e sottotitoli a YouTube.")) if a != principale) + ferma_
    mano = f'<details class="mano"><summary>Fai a mano</summary><p class="nota">Di solito non serve: sono gli stessi passi, uno per volta.</p><ul>{mano}</ul></details>' if mano else ""
    miei = [v for v in q["voci"] if v["oggetto"] == k and v["stato"] != "in_corso"][-6:]
    storia = f'<section id="azioni"><h2>Azioni su questo video</h2><ul class="lavori">{"".join(lavoro(v, False) for v in reversed(miei))}</ul></section>' if miei else ""
    dubbi = "".join(f"<p class='allarme'>{AZIONI[a][0]}: l'ultima volta non si sa com'è finita. Guarda {'il canale Telegram' if a == 'telegram' else 'YouTube Studio'} prima di riprovare.</p>"
                    for a in incerti if AZIONI[a][3] and incerti[a] and a != "carica")
    ancora = rimasto(e, q, no, gettone)
    # quello che ha fermato «Fai tutto» e' gia' nella frase in cima
    gia = any(v["id"] == q["catene"].get(k, {}).get("richiesta") for v in miei[-1:]) and tono == "fermo"
    dubbi += "".join(m.da_guardare(e) for m in PAGINE)
    altri = [v for v in q["lavori"] if v["oggetto"] != k]
    altri = f'<section class="altri"><h2>Altri lavori in corso</h2><ul class="lavori">{"".join(lavoro(v, True, fermare(v, q, gettone)) for v in altri)}</ul></section>' if altri else ""
    bottoni = "".join(f'<a href="{t(v)}" rel="noreferrer noopener" target="_blank">{t(n)}</a>' if v else f"<span>{t(n)}</span>" for n, v in bottoni_telegram(y, e["descrizione"]))
    copertina_ = f'<figure><figcaption>Copertina</figcaption><span class="riquadro">{copertina(e, False)}{timbro(e)}</span></figure>' if e["copertina"] else ""
    vivo = any(v["oggetto"] == k for v in q["lavori"]) or q["catene"].get(k, {}).get("stato") == "attiva"
    segni = f"""<p class="segni">{segno(e)}{f'<a href="https://youtu.be/{y}" rel="noreferrer noopener" target="_blank">Apri su YouTube</a>' if y and not via_ else ""}{'<a href="#togli">Togliere il video</a>' if any(fuori(e)) else ""}</p>""" if y else ""
    return f"""<div data-firma="{t(q["firma"])}" {"data-vivo" if q["lavori"] or vivo else ""}></div>{guai(q)}<p class="indietro"><a href="/progetti">Progetti sul PC</a></p><h1>{t(e["titolo"])}</h1>{materiale_pagina.riquadro(e, scelte, no["una_scena"], q, gettone, vai)}
<section class="ora {tono}{" adesso" if vivo else ""}" role="status"><p class="frase">{frase}</p>{barra(e, q)}{sotto}{tasto}</section>{"" if vivo else programmare(e, no, gettone, esce)}{segni}{dubbi}{ancora}{"" if gia else non_riuscita(e, q, incerti, bool(ancora))}
<div class="due"><div class="guarda{" alto" if e["verticale"] else ""}">{video}{copertina_}</div><section class="passi"><h2>A che punto è</h2><ol>{tappe(e, q, no, ai, gettone, canale)}</ol>{sottotitoli(e)}{mano}</section></div>{immagini(e, scelte or {}, no, q, gettone)}{altri}
{descrizioni_pagina.riassunto(k, (k, y), {k: e})}
<div class="due testi"><section><h2>Descrizione</h2><div class="foglio">{t(intera) or "Vuota."}</div>{'<p class="nota">Con i blocchi di «Descrizioni» come sono adesso.</p>' if con_blocchi else ""}<p><a href="/descrizioni/video/{t(k)}">Blocchi di questo video</a></p></section>
<section><h2>Post su Telegram</h2><div class="post">{copertina(e)}<div class="foglio">{t(post_telegram(e["titolo"], e["descrizione"], (k, y)))}</div></div>
<div class="tastiera">{bottoni}</div>
<p class="nota">Anteprima. Il testo vero si prende da YouTube al momento dell'invio.</p></section></div>{"".join(m.riquadro(e, q, ai, no, gettone, esce) for m in PAGINE) if ai else ""}{storia}{sostituire(e, altri_, gettone)}{rifare(e)}{togliere(e, no, gettone)}{eliminare(e, no, gettone)}"""


def conferma(a, e, gettone_, dubbio, gettone, canale="", no_togli=None, tolto=None, modo="", post=False, data=None, dove=None, ai=None):
    # cosa succede a un video privato: support.google.com/youtube/answer/157177
    chiuso = ("Lo vedi solo tu e chi scegli su YouTube. Chi ha il collegamento non lo apre più, nemmeno da una playlist, e non esce nelle ricerche. "
              "I commenti non sono disponibili finché è privato. Non si cancella: si può ripubblicare.")
    vecchio = "Telegram può rifiutare se il post ha più di 48 ore: in quel caso si toglie a mano dal canale."
    costo = f"Costa circa {AZIONI[a][1]} punti di YouTube." if a in ("via", "privato", "pubblica", "programma", "sostituisci") else "Non costa punti di YouTube." if a == "togli" else ""
    if a == "elimina" and e["id"]:
        costo = f"</p><div class='allarme'><p>È già su YouTube, privato, e lì resta. Se non lo vuoi più, toglilo in {studio(e, 'YouTube Studio')}.</p></div><p>Se lo rimetti, la pagina si ricorda che è già caricato: non lo carica due volte."
    prima = ""
    if a == "privato" and e["telegram"]:
        prima = ('<div class="allarme"><p>Il post su Telegram resta, con un collegamento che non si apre.' + (f" {vai(no_togli)}</p>" if no_togli else "</p>" + bottone("togli", e, gettone, "Togli prima il post")) + "</div>")
    elif a == "privato" and e["telegram"] is None:
        prima = "<p>Non si sa se c'è un post su Telegram: se c'è, resta con un collegamento che non si apre.</p>"
    cosa = {"pubblica": ("Pubblicare questo video?", "Diventa visibile a tutti su YouTube, subito: se aveva una data di uscita, si perde.", "Sì, pubblica"),
            "programma": (("Programmare l'uscita?", f"Resta privato, e {quando(datetime.fromisoformat(data.replace('Z', '+00:00')).timestamp())} (ora italiana) YouTube lo rende pubblico da solo, anche a PC spento. "
                           f"Fino ad allora puoi cambiare la data o annullare.{'' if dove else ' Il post su Telegram non parte da solo.'}", "Sì, programma") if data else
                          ("Annullare la programmazione?", "Il video resta privato, senza data di uscita.", "Sì, annulla la data")),
            "telegram": ("Mandare il post su Telegram?", f"Lo ricevono tutti gli iscritti al canale{' ' + t(canale) if canale else ''}. Si può togliere, ma chi l'ha già letto l'ha letto.", "Sì, manda"),
            "privato": ("Mettere privato questo video?", chiuso, "Sì, metti privato"),
            "togli": ("Togliere il post da Telegram?", f"Il post sparisce dal canale. Il video su YouTube resta com'è. {vecchio}", "Sì, togli il post"),
            "via": ("Togliere il video da YouTube e da Telegram?", f"Prima il video diventa privato, poi sparisce il post. {chiuso}</p><p>Se una delle due non riesce, l'altra si fa lo stesso. {vecchio}", "Sì, togli da tutte e due"),
            "sostituisci": ("Sostituire il video vecchio?", f"Questo diventa pubblico. Poi il vecchio, «{t(STRANI.sub('', tolto['titolo'])) if tolto else ''}», {'si cancella per sempre' if modo == 'cancella' else 'diventa privato'}. "
                            "Se questo non riesce a uscire, il vecchio non si tocca.</p><p>Il collegamento è un altro: visite, mi piace e commenti del vecchio non passano al nuovo, e nemmeno le playlist.", "Sì, sostituisci"),
            "elimina": ("Eliminare questo progetto dal PC?", f"Copione, voce, immagini e video vanno nel cestino. Per {GIORNI} giorni li puoi rimettere da «Progetti sul PC», poi si cancellano da soli.", "Sì, elimina"),
            "svuota": ("Cancellare per sempre?", "Copione, voce, immagini e video si cancellano dal PC adesso. Non si possono più rimettere." + (f"</p><p>Su YouTube resta, privato: si toglie in {studio(e, 'YouTube Studio')}." if e["id"] else ""), "Sì, cancella per sempre"),
            "carica": ("Caricare di nuovo?", "Se il primo tentativo era riuscito, ne avresti due copie.", "Sì, carica") if dubbio else ("Caricare con una scena vuota?", "Va su YouTube privato, com'è adesso.", "Sì, carica così"),
            **{m.R: m.in_conferma(a, e, data, ai or {"collegamenti": []}) for m in PAGINE if a == m.R}}[a]
    if a == "pubblica" or a == "programma" and data:
        prima = occhi(e, "/v/" + e["chiave"])
    for m in PAGINE:
        if a == m.R:
            prima = occhi(e, "/v/" + e["chiave"]) + m.anteprima(e)
    if a == "sostituisci":
        n = (tolto or {}).get("visite")
        prima = occhi(e, "/v/" + e["chiave"]) + f"<p>Vecchio: <a href='https://youtu.be/{t(tolto['id']) if tolto else ''}' rel='noreferrer noopener' target='_blank'>guardalo su YouTube</a>{'' if n is None else f', {n} visite'}.</p>"
        prima += "<div class='allarme'><p>Il post del vecchio su Telegram resta, con un collegamento che non si apre: si toglie dalla pagina del vecchio video, o a mano dal canale.</p></div>" if post else ""
        prima += "<div class='allarme'><p>Cancellare è per sempre: video, visite e commenti non si recuperano. I file sul PC, se ci sono, restano.</p></div>" if modo == "cancella" else ""
    for m in PAGINE:
        prima += m.resta(a, e, data, dove)
        if e.get(f"gemello_{m.R}"):
            prima += f'<div class="allarme"><p><b>Attenzione:</b> c\'è un altro video con lo stesso titolo già mandato su {m.NOME}, o in coda.</p></div>'
    casella = (f"<label class='casella'><input type='checkbox' name='guardato' value='si' required> Ho guardato {'il canale Telegram' if a == 'telegram' else f'sul mio profilo {RETI[a]}, e non c' + chr(39) + 'è' if a in RETI else 'YouTube Studio'}: "
               "l'ultimo tentativo non era riuscito</label>" if dubbio else "")
    if serve_si(a, e, {"data": data}):
        prima += (f'<div class="allarme"><p><b>Attenzione, scena vuota:</b> {t(quali(e["vuote"]))}, senza foto né video.</p>' if e["vuote"] else '<div class="allarme"><p><b>Attenzione:</b> su YouTube c\'è ancora la versione con la scena vuota.</p>') + f'<p><a href="/v/{e["chiave"]}#vuote">Torna a sistemarla</a></p></div>'
        casella += "<label class='casella'><input type='checkbox' name='vuote' value='si' required> Va bene così, anche con la scena vuota</label>"
    if modo == "cancella":
        casella += "<label class='casella'><input type='checkbox' name='persempre' value='si' required> Ho capito: il vecchio si cancella per sempre</label>"
    return f"""<section class="conferma"><h1>{cosa[0]}</h1><div class="chi">{copertina(e, False)}<b>{t(e["titolo"])}</b></div><p>{cosa[1]}</p>{f"<p>{costo}</p>" if costo else ""}{prima}
<form method="post" action="/conferma" data-una><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="conferma" value="{gettone_}">{tiktok_pagina.spunte(dove, a, e, ai, canale, data, instagram_pagina) if dove else ""}{"".join(m.su_quale(ai) for m in PAGINE if a == m.R)}{casella}
<button>{cosa[2]}</button><a class="no" href="{'/progetti#cestino' if e["tipo"] == "cestino" else "/v/" + e["chiave"]}">No, torna indietro</a></form></section>"""


def avviso(titolo, testo, via="/"):
    torna = "Torna al video" if via.startswith("/v/") else "Torna al progetto" if via.startswith("/scrivi/progetto/") else "Torna ai progetti sul PC" if via.startswith("/progetti") else "Torna ai numeri" if via == "/numeri" else "Torna ai consigli" if via == "/consigli" else "Torna ai collegamenti" if via.startswith("/collegamenti") else ""
    return f"""<section class="conferma"><h1>{t(titolo)}</h1><p>{vai(testo)}</p><p>{f'<a href="{t(via)}">{torna}</a> ' if torna else ""}<a href="/">{"Vai al canale" if torna else "Torna all'inizio"}</a></p></section>"""
