"""Testi e pagine. Tutto quello che viene dai file passa da `t` prima di finire nell'HTML."""
import base64, hashlib, os, re, time
from datetime import datetime, timedelta
from html import escape as t
from pathlib import Path
from zoneinfo import ZoneInfo
from canale_comune import AZIONI_CANALE, COSTO, COSTO_LETTURA
from comune import AZIONI, CARICAMENTI_GIORNO, FERMABILI, LETTURE, OGNI, PUNTI_GIORNO, STRANI, URGENTI, bottoni_telegram, post_telegram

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
          ("pubblico", "Pubblici"), ("sparito", "Non più su YouTube")]
ESITI = {"coda": "In fila", "in_corso": "In corso", "fatto": "Fatto", "avvisi": "Fatto, da guardare", "meta": "Riuscito a metà", "errore": "Non riuscito", "incerto": "Incerto", "rifiutata": "Non partita"}


MENU = (("/", "Canale", ("/canale/", "/playlist")), ("/progetti", "Progetti sul PC", ("/v/", "/azione", "/conferma")), ("/numeri", "Numeri", ()), ("/scrivi", "Scrivi", ("/scrivi/",)),
        ("/collegamenti", "Collegamenti", ("/collegamenti/",)), ("/account", "Account", ("/account/",)), ("/aiuto", "Aiuto", ()))


def cornice(corpo, nonce, gettone, via="/"):
    """Sette voci non stanno in riga su un telefono: li' il menu si apre da un bottone che dice dove si e', senza JavaScript."""
    qui = next((n for v, n, sotto in MENU if via == v or via.startswith(sotto or ("//",))), "")
    h1 = re.sub(r"<[^>]*>", "", m[1]).strip() if (m := re.search(r"<h1[^>]*>(.*?)</h1>", corpo, re.S)) else ""      # gia' passato da `t`: qui si tolgono solo i segni
    voci = "".join(f'<a href="{v}"{" aria-current=page" if n == qui else ""}>{n}</a>' for v, n, _ in MENU)
    return f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#ffd23c"><title>{f"{h1} - {NOME}" if h1 and h1 != NOME else NOME}</title><link rel="icon" href="/s/marchio.png"><link rel="stylesheet" href="/s/stile.css"></head><body>
<header><a class="casa" href="/"><img src="/s/marchio.png" alt="" width="66" height="48"><span>{NOME}</span></a>
<form method="post" action="/esci"><input type="hidden" name="gettone" value="{gettone}"><button class="esci">Esci</button></form>
<nav class="barra" aria-label="Sezioni">{voci}</nav><details class="menu"><summary><b>{qui or "Sezioni"}</b><span>Menu</span></summary><nav aria-label="Sezioni">{voci}</nav></details></header>
<main>{corpo}</main><script nonce="{nonce}" src="/s/app.js"></script><script nonce="{nonce}" src="/s/canale.js"></script></body></html>"""


def segno(e, breve=False):
    """`breve` = sotto un titolo che dice gia' lo stato: si scrive solo quello che non si sa ancora."""
    return (("" if breve else f'<span class="stato {e["stato"]}">{STATI[e["stato"]]}</span>')
            + ('<span class="stato tg">Su Telegram</span>' if e["telegram"] else ""))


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
    di = f'<a href="/v/{t(v["oggetto"])}">{t(v.get("titolo") or v["oggetto"])}</a>' if titolo and v["oggetto"] else ""
    if v["azione"] in AZIONI_CANALE:
        nome, tutto = AZIONI_CANALE[v["azione"]], v["azione"] == "canale_aggiorna"
        di = f'<a href="/{"" if tutto else "canale/" + t(v["oggetto"])}">{"Tutto il canale" if tutto else t(v.get("titolo") or "Vedi la modifica")}</a>' if v["oggetto"] else ""
    if v["stato"] in ("coda", "in_corso"):
        a = v["avanzamento"]
        barra = f'<progress max="100" {"" if a is None else f"value={int(a)}"} data-lavoro="{v["id"]}" aria-label="Avanzamento"></progress>' if v["stato"] == "in_corso" else ""
        return f'<li class="vivo"><b>{nome}</b><span class="esito">{ESITI[v["stato"]]}</span>{di}{barra}{ferma}</li>'
    righe = "\n".join(v["righe"])
    sotto = f'<details><summary>Dettagli tecnici</summary><pre>{t(righe)}</pre></details>' if righe and v["stato"] != "fatto" else ""
    return (f'<li class="{v["stato"]}"><b>{nome}</b><span class="esito">{ESITI[v["stato"]]}, {quando(v["fine"] or v["inizio"])}</span>{di}'
            f'<p>{t(v["testo"])}</p>{sotto}</li>')


def fermare(v, q, gettone):
    """«Annulla» per quello che renderebbe pubblico qualcosa e non e' ancora partito."""
    si = v["stato"] == "coda" and v["azione"] in FERMABILI and q["leggibile"] and not any(x["oggetto"] == v["oggetto"] and x["azione"] in URGENTI for x in q["lavori"])
    return bottone("annulla", {"chiave": t(v["oggetto"])}, gettone) if si else ""


def guai(q):
    r = ""
    if not q["vivo"]:
        r += "<p class='allarme'>L'operaio è spento: si può guardare, ma nessuna azione parte. Va riacceso dal PC.</p>"
    elif q.get("ferma"):
        r += "<p class='allarme'>La fila è ferma: un altro comando occupa il posto da più di cinque minuti. Mettere privato e togliere un post funzionano lo stesso. Se non passa, sul PC: <code>docker compose -f compose.pannello.yml restart montatore operaio</code></p>"
    if not q["leggibile"]:
        r += "<p class='allarme'>Il registro delle azioni non si legge. Va guardato dal PC prima di fare altro.</p>"
    return r


def in_cima(q, gettone):
    r = guai(q)
    if q["lavori"]:
        r += f'<section class="adesso"><h2>Adesso</h2><ul class="lavori">{"".join(lavoro(v, True, fermare(v, q, gettone)) for v in sorted(q["lavori"], key=lambda v: v["stato"] != "in_corso"))}</ul></section>'
    return f'<div data-firma="{t(q["firma"])}" {"data-vivo" if q["lavori"] else ""}></div>' + r


SCOLLEGATO = "Il canale non è collegato: <a href='/aiuto#youtube'>ecco i passi</a>."
NON_COLLEGATO = "Il canale non è collegato."             # lo stesso, dove il testo si ripulisce: la strada la mette `vai`
# perche' un passo e' fermo -> dove si sistema
VAI = {"Prima serve la voce.": ("/aiuto#voce", "Dove si lancia il comando"), "Manca il bot di Telegram.": ("/collegamenti/nuovo/telegram", "Collega il bot"),
       "Manca il canale Telegram: si scrive sul PC, nel file .env.": ("/aiuto#telegram", "Come si sceglie il canale"),
       NON_COLLEGATO: ("/aiuto#youtube", "Ecco i passi")}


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


def costi(q):
    """Sotto i limiti: quanto toglie ogni azione, e quante volte ci sta ancora oggi. I punti vengono dalle stesse voci che usa l'operaio."""
    p = q["punti"]
    resta = 0 if p["finiti"] else max(0, PUNTI_GIORNO - p["tutti"])
    lette = [x["punti"] for x in q["voci"] if x["azione"] == "canale_aggiorna" and x["stato"] == "fatto" and x.get("punti")]
    gruppi = {}
    for nome, c in [(AZIONI[a][0], AZIONI[a][1]) for a in AZIONI] + [(LETTURE[a][0], LETTURE[a][1]) for a in LETTURE] + [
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
{costi(q)}
<p class="nota">Punti e caricamenti ripartono alle {alle(zero)}, fra <b data-fine="{int(zero)}">{fra(zero - time.time())}</b>. {diviso} Per l'AI ogni chiave ha la sua ora: è nella sua scheda, in <a href="/collegamenti">Collegamenti</a>. I punti sono una stima: il numero ufficiale è su Google Cloud, pagina delle quote.</p></section>"""


def elenco(tutti, q, ai, gettone, ferma):
    letti = q["letti"]
    letto = (f"{SCOLLEGATO} Pubblico o privato è quello salvato sul PC." if not q["collegato"] else (f"Pubblico o privato: letto da YouTube {quando(letti)}, si rilegge ogni {OGNI // 60} minuti. "
              + (f"Prossima lettura fra <span data-fine='{int(letti + OGNI)}'>{fra(letti + OGNI - time.time())}</span>." if letti + OGNI > time.time() else "La prossima è in arrivo.")) if letti else
             "Pubblico o privato: non ancora letto da YouTube, è quello salvato sul PC.") + ("" if not q["collegato"] else " Titoli, visite e tutti gli altri video si aggiornano in <a href='/'>Canale</a>.")
    rileggi = (f'<form method="post" action="/lettura"><input type="hidden" name="gettone" value="{gettone}"><button class="piano" name="cosa" value="stati">Aggiorna stati</button></form>'
               if not ferma else "")
    r = f"""{in_cima(q, gettone)}<div class="testa"><div><h1>Progetti sul PC</h1><p class="nota">{letto}</p></div>{rileggi}</div>{fascia(q, ai)}"""
    scheda = lambda e: (f'<li><a href="/v/{e["chiave"]}"><span class="riquadro">{copertina(e)}{timbro(e)}</span><span class="testo"><b>{t(e["titolo"])}</b>{segno(e, True)}</span></a></li>')
    for s, nome in GRUPPI:
        e_ = [e for e in tutti.values() if e["stato"] == s]
        if e_:
            r += f'<section><h2>{nome} <small>{len(e_)}</small></h2>' + "".join(
                f'<ul class="video{classe}">{"".join(map(scheda, x))}</ul>' for classe, x in (("", [e for e in e_ if not e["verticale"]]), (" short", [e for e in e_ if e["verticale"]])) if x) + "</section>"
    if not tutti:
        r += "<p>Nessun video sul PC. Si creano con <a href='/scrivi'>Scrivi</a>, o dal PC.</p>"
    if q["voci"]:
        r += f'<section><h2>Ultime azioni</h2><ul class="lavori">{"".join(lavoro(v) for v in reversed([v for v in q["voci"] if v["stato"] != "in_corso"][-8:]))}</ul></section>'
    return r + ("<p class='nota'>Qui ci sono solo i video preparati sul PC: tutti gli altri sono in <a href='/'>Canale</a>. Da qui non si cancella nessun video da YouTube e non si crea la voce dei video: "
                "la voce può costare, <a href='/aiuto#voce'>si fa dal PC</a>.</p>")


def passo(n, azione, fatto, no, e, gettone, testo, forte):
    if fatto:
        corpo = f"<p>{fatto}</p>"
    elif no:
        corpo = f"<p>{vai(no)}</p>"
    else:
        corpo = f"""<p>{testo}</p><form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}">
<button name="azione" value="{azione}" {"" if forte else 'class="piano"'}>{AZIONI[azione][0]}</button></form>"""
    return f'<li class="{"fatto" if fatto else "fermo" if no else "libero"}"><h3>{n}</h3>{corpo}</li>'


def bottone(azione, e, gettone, testo="", classe="piano"):
    return f"""<form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}">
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
<p class="nota">Passa davanti alle azioni in fila e non aspetta montaggi e caricamenti. Se in quel momento si sta pubblicando, mandando un post o cambiando i testi di un video, aspetta la fine: al massimo 5 minuti.{
f" Se da qui non funziona: {studio(e, 'YouTube Studio')}." if yt else ""}</p></section>"""


def rimasto(e, q, no, gettone):
    """L'ultima volta che si e' provato a togliere non e' andata del tutto: cosa e' ancora fuori, e il pulsante solo per quello."""
    r = ""
    for su, mia, altre, testo in zip(fuori(e), ("privato", "togli"), ("pubblica", "telegram"), (
            f"Il video risulta ancora pubblico su YouTube. Si può mettere privato a mano: {studio(e, 'apri YouTube Studio')}. Poi la pagina si mette a posto da sola alla prossima lettura, o premendo di nuovo «Metti privato».", "Il post risulta ancora sul canale Telegram.")):
        v = next((v for v in reversed(q["voci"]) if v["oggetto"] == e["chiave"] and v["azione"] in ("via", mia, altre)), None)
        if su and v and v["azione"] != altre and v["stato"] not in ("fatto", "avvisi", "in_corso"):
            if mia == "privato" and "non è del canale collegato" in v["testo"]:
                r += '<p class="allarme">Il video non è del canale collegato: da qui non si può mettere privato.</p>'
                continue
            r += f'<div class="allarme"><p>{testo}{" " + vai(no[mia]) if no[mia] in VAI else ""}</p>{"" if no[mia] else bottone(mia, e, gettone)}</div>'
    return r


def non_riuscita(e, q, incerti, detto):
    """L'ultima azione, se oggi e' andata male: il motivo si dice in cima, non solo in fondo alla pagina. `detto`: lo stesso guasto e' gia' spiegato da `rimasto`."""
    v = next((v for v in reversed(q["voci"]) if v["oggetto"] == e["chiave"]), None)
    if (not v or v["stato"] not in ("errore", "meta", "incerto", "rifiutata") or time.time() - (v["fine"] or 0) > 86400 or v["testo"].startswith("Annullata")
            or incerti.get(v["azione"]) and AZIONI[v["azione"]][3] or detto and v["azione"] in ("via", "privato", "togli") or any(x["oggetto"] == e["chiave"] for x in q["lavori"])):
        return ""
    nome = AZIONI[v["azione"]][0] if v["azione"] in AZIONI else "Richiesta"
    return f'<div class="allarme" role="status"><p><b>{nome}: {ESITI[v["stato"]].lower()}, {quando(v["fine"])}.</b> {t(v["testo"])} <a href="#azioni">Vedi le azioni</a></p></div>'


def dettaglio(e, q, no, incerti, gettone, canale=""):
    k, y = e["chiave"], e["id"]
    video = (f'<video controls preload="none" playsinline {f"poster=/f/{k}/copertina" if e["copertina"] else ""} src="/f/{k}/video"></video>' if e["video"]
             else '<p class="vuota">Il video non c\'è ancora.</p>')
    passi, via_ = "", e["stato"] == "sparito"
    if via_:
        passi = '<li class="fermo"><h3>YouTube</h3><p>Su YouTube questo video non c\'è più. Quello che è sul PC resta.</p></li>'
    else:
        montato = e["stato"] == "pronto"
        if n := e.get("senza_voce"):
            passi += (f'<li class="fermo"><h3>Voce</h3><p>{"Manca una lettura" if n == 1 else f"Mancano {n} letture"}. Si fa dal PC, perché può costare: apri il terminale nella cartella del programma e scrivi</p>'
                      f'{comando(f"docker compose run --rm voce {k}")}</li>')
        passi += passo("Montaggio", "monta", "È già su YouTube: qui non si rimonta." if y else "", no["monta"], e, gettone,
                       ("Il testo è cambiato dopo il montaggio: conviene rimontare." if e["cambiato"] else "È montato. Si rifà solo se hai cambiato qualcosa.") if montato
                       else "Mette insieme scene, voce e sottotitoli. Può volerci qualche minuto.", not montato or e["cambiato"])
        passi += passo("Caricamento privato", "carica", "Caricato." if y else "", no["carica"], e, gettone, "Lo vedi solo tu finché non lo pubblichi.", not e["cambiato"])
        if y:
            passi += passo("Copertina e sottotitoli", "completa", "", no["completa"], e, gettone,
                           "Mancano: " + " e ".join("copertina" if x == "miniatura" else x for x in e["mancano"]) + "." if e["mancano"] else "Sono a posto. Si rimandano solo se li hai cambiati.",
                           bool(e["mancano"]))
        passi += passo("Pubblicazione", "pubblica", "È pubblico." if e["stato"] == "pubblico" else "", no["pubblica"], e, gettone, "Diventa visibile a tutti. Prima ti chiede conferma.", not e["mancano"])
    passi += passo("Canale Telegram", "telegram", "Il post è uscito." if e["telegram"] else "", no["telegram"], e, gettone,
                   "Manda il post che vedi in anteprima. Prima ti chiede conferma." + (f" Canale: {t(canale)}." if canale else ""), True)
    miei = [v for v in q["voci"] if v["oggetto"] == k and v["stato"] != "in_corso"][-6:]
    storia = f'<section id="azioni"><h2>Azioni su questo video</h2><ul class="lavori">{"".join(lavoro(v, False) for v in reversed(miei))}</ul></section>' if miei else ""
    dubbi = "".join(f"<p class='allarme'>{AZIONI[a][0]}: l'ultima volta non si sa com'è finita. Guarda {'il canale Telegram' if a == 'telegram' else 'YouTube Studio'} prima di riprovare.</p>"
                    for a in incerti if AZIONI[a][3] and incerti[a])
    guasto = f'<p class="allarme">{t(e["problema"])}</p>' if e["problema"] and not any(v["oggetto"] == k for v in q["lavori"]) else ""
    ancora = rimasto(e, q, no, gettone)
    bottoni = "".join(f'<a href="{t(v)}" rel="noreferrer noopener" target="_blank">{t(n)}</a>' if v else f"<span>{t(n)}</span>" for n, v in bottoni_telegram(y, e["descrizione"]))
    copertina_ = f'<figure><figcaption>Copertina</figcaption><span class="riquadro">{copertina(e, False)}{timbro(e)}</span></figure>' if e["copertina"] else ""
    return f"""{in_cima(q, gettone)}<p class="indietro"><a href="/progetti">Progetti sul PC</a></p><h1>{t(e["titolo"])}</h1><p class="segni">{segno(e)}{
f'<a href="https://youtu.be/{y}" rel="noreferrer noopener" target="_blank">Apri su YouTube</a>' if y and not via_ else ""}{'<a href="#togli">Togliere il video</a>' if any(fuori(e)) else ""}</p>{guasto}{dubbi}{ancora}{non_riuscita(e, q, incerti, bool(ancora))}
<div class="due"><div class="guarda{" alto" if e["verticale"] else ""}">{video}{copertina_}</div><section class="passi"><h2>Cosa fare</h2><ol>{passi}</ol></section></div>
<div class="due testi"><section><h2>Descrizione</h2><div class="foglio">{t(e["descrizione"]) or "Vuota."}</div></section>
<section><h2>Post su Telegram</h2><div class="post">{copertina(e)}<div class="foglio">{t(post_telegram(e["titolo"], e["descrizione"]))}</div></div>
<div class="tastiera">{bottoni}</div>
<p class="nota">Anteprima. Il testo vero si prende da YouTube al momento dell'invio.</p></section></div>{storia}{togliere(e, no, gettone)}"""


def conferma(a, e, gettone_, dubbio, gettone, canale="", no_togli=None):
    # cosa succede a un video privato: support.google.com/youtube/answer/157177
    chiuso = ("Lo vedi solo tu e chi scegli su YouTube. Chi ha il collegamento non lo apre più, nemmeno da una playlist, e non esce nelle ricerche. "
              "I commenti non sono disponibili finché è privato. Non si cancella: si può ripubblicare.")
    vecchio = "Telegram può rifiutare se il post ha più di 48 ore: in quel caso si toglie a mano dal canale."
    costo = f"Costa circa {AZIONI[a][1]} punti di YouTube." if a in ("via", "privato", "pubblica") else "Non costa punti di YouTube." if a == "togli" else ""
    prima = ""
    if a == "privato" and e["telegram"]:
        prima = ('<div class="allarme"><p>Il post su Telegram resta, con un collegamento che non si apre.' + (f" {vai(no_togli)}</p>" if no_togli else "</p>" + bottone("togli", e, gettone, "Togli prima il post")) + "</div>")
    elif a == "privato" and e["telegram"] is None:
        prima = "<p>Non si sa se c'è un post su Telegram: se c'è, resta con un collegamento che non si apre.</p>"
    cosa = {"pubblica": ("Pubblicare questo video?", "Diventa visibile a tutti su YouTube, subito: se aveva una data di uscita, si perde.", "Sì, pubblica"),
            "telegram": ("Mandare il post su Telegram?", f"Lo ricevono tutti gli iscritti al canale{' ' + t(canale) if canale else ''}. Si può togliere, ma chi l'ha già letto l'ha letto.", "Sì, manda"),
            "privato": ("Mettere privato questo video?", chiuso, "Sì, metti privato"),
            "togli": ("Togliere il post da Telegram?", f"Il post sparisce dal canale. Il video su YouTube resta com'è. {vecchio}", "Sì, togli il post"),
            "via": ("Togliere il video da YouTube e da Telegram?", f"Prima il video diventa privato, poi sparisce il post. {chiuso}</p><p>Se una delle due non riesce, l'altra si fa lo stesso. {vecchio}", "Sì, togli da tutte e due"),
            "carica": ("Caricare di nuovo?", "Se il primo tentativo era riuscito, ne avresti due copie.", "Sì, carica")}[a]
    casella = (f"<label class='casella'><input type='checkbox' name='guardato' value='si' required> Ho guardato {'il canale Telegram' if a == 'telegram' else 'YouTube Studio'}: "
               "l'ultimo tentativo non era riuscito</label>" if dubbio else "")
    return f"""<section class="conferma"><h1>{cosa[0]}</h1><div class="chi">{copertina(e, False)}<b>{t(e["titolo"])}</b></div><p>{cosa[1]}</p>{f"<p>{costo}</p>" if costo else ""}{prima}
<form method="post" action="/conferma" data-una><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="conferma" value="{gettone_}">{casella}
<button>{cosa[2]}</button><a class="no" href="/v/{e["chiave"]}">No, torna indietro</a></form></section>"""


def avviso(titolo, testo, via="/"):
    torna = "Torna al video" if via.startswith("/v/") else "Torna al progetto" if via.startswith("/scrivi/progetto/") else "Torna ai progetti sul PC" if via == "/progetti" else "Torna ai numeri" if via == "/numeri" else "Torna ai collegamenti" if via.startswith("/collegamenti") else ""
    return f"""<section class="conferma"><h1>{t(titolo)}</h1><p>{vai(testo)}</p><p>{f'<a href="{t(via)}">{torna}</a> ' if torna else ""}<a href="/">{"Vai al canale" if torna else "Torna all'inizio"}</a></p></section>"""
