"""Pagina «Musica»: la libreria dei brani da mettere sotto i video. Qui un file si riceve e basta: lo apre il montatore (musicista.py), che non ha rete ne' segreti.
Il caricamento non passa da `corpo()` di web.py: arriva a pezzi e finisce sul disco, mai tutto in memoria."""
import asyncio, hmac, os, re, secrets, shutil, time
import comune
from html import escape as t
from types import SimpleNamespace
from urllib.parse import unquote
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Route
from comune import ARRIVI, BRANI_MASSIMO, BRANO, MUSICA, MUSICA_PESO, NOME, PROGETTI, RICHIESTA, VOLUME, VOLUME_PAROLE, VOLUME_SERIE, IMPRONTA_VOCE, Rotto, brani, cartelle, leggi_json, pulisci, scrivi_json, voci_da_sentire, volume_al_passo, volume_detto, volume_fuori

C = SimpleNamespace()
INSIEME, IN_FILA, LIBERO, FERMO, TUTTO = 2, 10, 3 << 30, 30, 1800      # caricamenti insieme, richieste in attesa, disco che resta, secondi senza un byte, secondi in tutto
SUFFISSI = ".mp3,.wav,.m4a,.aac,.flac,.ogg,.opus,.aiff"
in_carico = []


def durata(s):
    s = round(s)
    return f"{s // 60}:{s % 60:02d}"


def attese():
    """[(id, richiesta)] ancora da fare, dalla piu' vecchia."""
    r = []
    try:
        nomi = sorted(x for x in os.listdir(ARRIVI) if x.endswith(".json") and RICHIESTA.fullmatch(x[:-5]))
    except OSError:
        return r
    for n in nomi:
        try:
            r.append((n[:-5], leggi_json(ARRIVI / n, 4096) or {}))
        except Rotto:
            pass
    return r


def esiti():
    try:
        v = (leggi_json(MUSICA / "esiti.json") or {}).get("voci")
        return [x for x in v if isinstance(x, dict) and isinstance(x.get("testo"), str) and type(x.get("ora")) in (int, float)] if isinstance(v, list) else []
    except (Rotto, AttributeError):
        return []


def metti(d):
    i = f"{time.time_ns()}-{secrets.token_hex(8)}"
    scrivi_json(ARRIVI / f"{i}.json", d, 3)


def pagina(req):
    g = req.scope["gettone"]
    if not MUSICA.is_dir() or not ARRIVI.is_dir():
        return C.mostra(req, "<h1>Musica</h1><p class='allarme'>Manca la cartella della musica. Sul PC rilancia il programma di avvio: la crea lui.</p>")
    tutti, coda = brani(), attese()
    detti = "".join(f'<p class="{"bene" if x.get("ok") is True else "allarme"}">{t(pulisci(x["testo"], 300))}</p>' for x in reversed(esiti()[-4:]) if 0 <= time.time() - x["ora"] < 900)
    vecchia = coda and time.time() - int(coda[0][0][:19]) / 1e9 > 300
    nome = lambda d: f"«{t(pulisci(d['titolo'], 80))}»" if isinstance(d.get("titolo"), str) and d["titolo"] else "una richiesta"
    fila = "".join(f'<p class="nota" role="status">Sto preparando {nome(d)}.</p>' for _, d in coda if not di_serie(d))
    if vecchia:
        fila += "<p class='allarme'>Ci mette troppo: forse il programma che prepara i brani è spento. Sul PC rilancia il programma di avvio.</p>"
    def azione(n, cosa, dentro):
        return f'<form method="post" action="/musica/azione" class="modulo"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="cosa" value="{cosa}"><input type="hidden" name="brano" value="{n}">{dentro}</form>'
    suo = (comune.predefinito(tutti) or {}).get("brano")
    voci = "".join(f"""<li><h3>{t(b["titolo"])}</h3><p class="chi_e">{durata(b["secondi"])}</p><audio controls preload="none" src="/m/{n}"></audio>
<details><summary>Cambia nome o elimina</summary>{azione(n, "nome", f'<label>Titolo<input name="titolo" value="{t(b["titolo"])}" maxlength="80" required></label><button class="piano">Salva il titolo</button>')}
{azione(n, "elimina", "<p class='nota'>Sparisce dal PC e non torna. I video già montati restano come sono.{' È il predefinito: i prossimi video partiranno senza musica.' if n == suo else ''}</p><button class='via'>Elimina il brano</button>")}</details></li>""" for n, b in tutti.items())
    return C.mostra(req, f"""<h1>Musica</h1><p>I brani che carichi qui li scegli in <a href="/scrivi">Scrivi</a>, quando prepari un video.</p>
<section><h2>Carica</h2>{caricatore(g)}<noscript><p class="allarme">Per caricare serve JavaScript.</p></noscript></section>
{prossimi(g, tutti, coda)}
<section id="brani"{" data-attesa" if coda else ""}><h2>I tuoi brani <small>{len(tutti)}</small></h2>{detti}{fila}{f'<ul class="chiavi brani">{voci}</ul>' if tutti else "" if coda else "<p>Ancora nessuno.</p>"}</section>""")


def di_serie(d):
    return d.get("cosa") in ("predefinito", "togli_predefinito")


def prossimi(g, tutti, coda):
    """Il brano e il volume di tutti i video nuovi. «.ora» e la tendina le tiene aggiornate musica.js, insieme all'elenco dei brani."""
    p = comune.predefinito(tutti)
    preso, vol = (p["brano"], p["volume"]) if p else ("", VOLUME_SERIE)
    chieste = [d for _, d in coda if di_serie(d)]
    messo = preso, vol                                   # quello gia' scelto nel modulo: se la richiesta e' ancora in fila, quello appena chiesto
    if chieste:
        d = chieste[-1]
        messo = (d["brano"], d["volume"]) if isinstance(d.get("brano"), str) and d["brano"] in tutti and comune.volume_del_cursore(d.get("volume")) else ("", VOLUME_SERIE)
    togli = f"""<form method="post" action="/musica/azione" class="modulo"><input type="hidden" name="gettone" value="{g}"><button name="cosa" value="togli_predefinito" class="piano">Togli il predefinito</button></form>"""
    if chieste:
        ora = '<p role="status">Sto salvando la scelta.</p>'
    elif not p:
        ora = "<p>Adesso: nessuno. I video nuovi partono senza musica.</p>"
    elif not preso:
        ora = f"<p class='allarme'>Il predefinito era «{t(p['titolo'])}», ma non c'è più: i video nuovi partono senza musica. Scegline un altro.</p>{togli}"
    else:
        ora = f"<p>Adesso: <b>«{t(p['titolo'])}»</b>, volume {[x for da, x in VOLUME_PAROLE if vol >= da][-1]}, {round(vol * 100)}.</p>{togli}"
    voci = "".join(f"""<option value="libreria:{n}"{" selected" if n == messo[0] else ""}>{t(b["titolo"])} ({durata(b["secondi"])})</option>""" for n, b in tutti.items())
    cursore = sottofondo({"musica": f"libreria:{messo[0]}", "volume_musica": messo[1]} if messo[0] else {}, None).replace('data-voce="altra"', 'data-voce="esempio"', 1)
    return f"""<section id="predefinito"><h2>Per tutti i prossimi video</h2><p>Scegli un brano e il volume: ogni video nuovo parte già così. In «Scrivi» lo cambi o lo togli per quel video. I video che hai già non cambiano.</p><div class="ora">{ora}</div>
<div data-scegli{"" if tutti else " hidden"}><form method="post" action="/musica/azione" class="modulo"><input type="hidden" name="gettone" value="{g}"><label>Brano<select name="musica" required><option value="">Scegli un brano</option>{voci}</select></label>
{cursore}<button name="cosa" value="predefinito">Usa per tutti i prossimi video</button></form></div></section>"""


def scegli_di_serie(req, m):
    no = lambda x: C.rifiuto(req, x, via="/musica")
    d = {"cosa": m["cosa"]}
    if m["cosa"] == "predefinito":
        x, vol = m.get("musica", ""), comune.volume_letto(m.get("volume_musica"))
        if not x:
            return no("Scegli un brano.")
        if not re.fullmatch(r"libreria:[0-9a-f]{16}", x) or vol is None:
            return no("La pagina è cambiata o è arrivata a metà: ricaricala e riprova.")
        if x[9:] not in brani():
            return no("Questo brano non c'è più.")
        d |= {"brano": x[9:], "volume": vol}
    if len(attese()) >= IN_FILA:
        return no("Ho già troppe cose in fila: riprova fra poco.")
    metti(d)
    return RedirectResponse("/musica#predefinito", 303)


def nota_predefinito(base):
    """Nel foglio di un video nuovo: da dove viene la musica gia' scelta."""
    p = None if base else comune.predefinito()
    if not p:
        return ""
    if not p["brano"]:
        return f"""<p class="allarme">Il brano predefinito, «{t(p["titolo"])}», non c'è più. Scegline un altro in <a href="/musica">Musica</a>.</p>"""
    return f"""<p class="nota">Il brano predefinito è «{t(p["titolo"])}», volume {round(p["volume"] * 100)}. Quello che cambi qui vale solo per questo video; con «Nessuna» resta senza.</p>"""


def azione(req):
    m = req.scope["modulo"]
    if di_serie(m):
        return scegli_di_serie(req, m)
    cosa, n, titolo = m.get("cosa"), m.get("brano", ""), pulisci(m.get("titolo", ""), 80)
    if cosa not in ("nome", "elimina") or not BRANO.fullmatch(n):
        raise HTTPException(404)
    if n not in brani():
        return C.rifiuto(req, "Questo brano non c'è più.", via="/musica")
    if cosa == "nome" and not titolo:
        return C.rifiuto(req, "Scrivi un titolo.", via="/musica")
    if len(attese()) >= IN_FILA:
        return C.rifiuto(req, "Ho già troppe cose in fila: riprova fra poco.", via="/musica")
    metti({"cosa": cosa, "brano": n, "titolo": titolo or brani().get(n, {}).get("titolo", "")})
    return RedirectResponse("/musica", 303)


def ascolta(req):
    n = req.path_params["brano"]
    if not BRANO.fullmatch(n):
        raise HTTPException(404)
    return C.manda_file(req, MUSICA / f"{n}.m4a", "audio/mp4")


def voce(req):
    """Una lettura gia' fatta (app/voce.py), per l'ascolto di prova in «Scrivi». Sola lettura, e solo progetti/<nome>/voce/<impronta>.wav."""
    n, k = req.path_params["nome"], req.path_params["impronta"]
    if not NOME.fullmatch(n) or not IMPRONTA_VOCE.fullmatch(k) or n not in cartelle(PROGETTI) or (PROGETTI / n / "voce").is_symlink():
        raise HTTPException(404)
    return C.manda_file(req, PROGETTI / n / "voce" / f"{k}.wav", "audio/wav")


async def carica(h, gettone, receive):
    """Chiamata da Cancello, con la sessione e l'origine gia' controllate."""
    def no(testo, stato=409):
        return JSONResponse({"ok": False, "testo": testo}, stato)
    uno = lambda k: h.get(k, [""])[0]
    if not hmac.compare_digest(uno("x-gettone").encode("utf-8", "replace"), gettone.encode()):
        return no("Pagina vecchia: ricaricala e riprova.", 403)
    n = uno("content-length")
    if not re.fullmatch(r"[1-9]\d{0,9}", n) or int(n) > MUSICA_PESO or uno("content-type") != "application/octet-stream":
        return no(f"File vuoto, o più grande di {MUSICA_PESO >> 20} MB.", 413)
    if not ARRIVI.is_dir() or not MUSICA.is_dir():
        return no("Manca la cartella della musica: sul PC rilancia il programma di avvio.")
    if len(in_carico) >= INSIEME or len(attese()) >= IN_FILA:
        return no("Ne sto già ricevendo altri: riprova fra poco.", 429)
    if len(brani()) >= BRANI_MASSIMO or shutil.disk_usage(ARRIVI).free - int(n) < LIBERO:
        return no("La libreria è piena, o manca spazio sul disco.")
    titolo = pulisci(unquote(uno("x-titolo")[:1000], errors="replace"), 80)
    i, avuti = f"{time.time_ns()}-{secrets.token_hex(8)}", 0
    parte = ARRIVI / f"{i}.part"
    in_carico.append(i)
    try:
        async with asyncio.timeout(TUTTO):
            with os.fdopen(os.open(parte, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600), "wb") as f:
                while True:
                    m = await asyncio.wait_for(receive(), FERMO)
                    b = m.get("body", b"")
                    avuti += len(b)
                    if m["type"] == "http.disconnect" or avuti > int(n):
                        return no("Il caricamento si è interrotto.", 400)
                    f.write(b)
                    if not m.get("more_body"):
                        break
        if avuti != int(n):
            return no("Il caricamento si è interrotto.", 400)
        parte.replace(ARRIVI / f"{i}.audio")
        scrivi_json(ARRIVI / f"{i}.json", {"cosa": "aggiungi", "titolo": titolo}, 3)
        return JSONResponse({"ok": True, "testo": "Arrivato."})
    except TimeoutError:
        return no("Troppo lento: riprova con una rete migliore.", 408)
    except OSError:
        return no("Non riesco a scrivere sul disco.", 500)
    finally:
        in_carico.remove(i)
        parte.unlink(missing_ok=True)


def caricatore(gettone):
    """Il campo per caricare un file, lo stesso in «Musica» e nel foglio di «Scrivi». Lo muove musica.js."""
    return f"""<div class="carica" data-gettone="{gettone}" data-peso="{MUSICA_PESO}"><label>File audio, anche più di uno<input type="file" multiple accept="audio/*,{SUFFISSI}"></label>
<p class="bottoni"><button type="button" class="piano" disabled>Carica</button></p><div hidden><progress max="100" value="0" aria-label="Caricamento"></progress></div><p class="nota" role="status"></p>
<p class="nota">mp3, wav, m4a, aac, flac, ogg, opus. Fino a {MUSICA_PESO >> 20} MB e un'ora l'uno. Il volume lo pareggio io.</p>
<p class="nota">Usa solo musica che puoi usare: tua, o con una licenza che lo permette. YouTube riconosce i brani altrui e può bloccare il video o darne gli incassi ad altri.</p></div>"""


def sottofondo(v, base):
    """Il volume e l'ascolto di prova. Senza musica scelta lo nasconde stile.css; «Ascolta» lo accende musica.js, il cursore va anche senza."""
    vero = v.get("volume_musica", 0.12 if v.get("musica") else VOLUME_SERIE)      # 0.12: quello del montaggio per chi ha scritto la musica a mano senza volume
    vol, detto = volume_al_passo(vero), volume_detto(vero)
    tieni = f"""<label class="casella tieni"><input type="checkbox" name="volume_tieni" value="si" data-volume="{vero}" checked> <span>Tieni il volume di adesso, {round(vero * 100)}. È {"più alto" if vero > vol else "più basso"} di quanto arriva il cursore: per scegliere col cursore togli la spunta.</span></label>""" if volume_fuori(vero) else ""
    di_chi, voci = voci_da_sentire(base)
    return f"""<div class="sottofondo" data-voce="{di_chi}" data-voci="{" ".join(voci)}" data-parole="{"|".join(f"{da} {x}" for da, x in VOLUME_PAROLE)}">
<p class="volume"><label for="volume_musica">Volume della musica</label> <output for="volume_musica" hidden>{detto}</output></p>
<input type="range" id="volume_musica" name="volume_musica" min="{VOLUME[0]}" max="{VOLUME[1]}" step="0.01" value="{vol}">
<p class="estremi" aria-hidden="true"><span>Appena sotto</span><span>Molto forte</span></p><noscript><p class="nota">Adesso: {detto}.</p></noscript>{tieni}
<div data-ascolto hidden><audio loop preload="none" hidden></audio><div class="prova_volume"><button type="button" class="piano">Ascolta voce e musica</button><label class="casella"><input type="checkbox" checked> Con la musica</label></div>
<p class="nota" role="status"></p><p class="nota">Muovi il cursore mentre ascolti. È un'indicazione: nel video finito l'equilibrio è molto vicino, non identico. Se nel video non parla nessuno la musica va sempre a volume pieno.</p></div></div>"""


def scelta(v, base, gettone):
    """La musica nel foglio di «Scrivi», subito prima di partire: si carica li' e si sceglie. Niente per un video che ha gia' un suo audio."""
    if base and "musica" not in v:
        return ""
    ora, tutti = v.get("musica") or "", brani()
    voci = [("", "Nessuna")] + ([(ora, "Quella di prima, che non c'è più")] if ora and ora[9:] not in tutti else []) + [(f"libreria:{n}", f"{b['titolo']} ({durata(b['secondi'])})") for n, b in tutti.items()]
    tendina = lambda nome, voci, qui: f'<select name="{nome}">{"".join(f"""<option value="{t(k)}"{" selected" if k == qui else ""}>{t(x)}</option>""" for k, x in voci)}</select>'
    return (f'<h3 id="musica">Musica</h3><label>Musica sotto{tendina("musica", voci, ora)}</label>{nota_predefinito(base)}{sottofondo(v, base)}'
            '<p class="nota">Una musica corta ricomincia da capo, e nel video le due parti si fondono senza stacco. Si abbassa da sola quando la voce parla.</p>'
            + (caricatore(gettone) if MUSICA.is_dir() and ARRIVI.is_dir() else ""))


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/musica", pagina, methods=["GET"]), Route("/musica/azione", azione, methods=["POST"]), Route("/m/{brano}", ascolta, methods=["GET"]), Route("/voce/{nome}/{impronta}", voce, methods=["GET"])]
