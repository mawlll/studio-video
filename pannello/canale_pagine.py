"""Pagine del canale. Tutto quello che viene da YouTube o da chi scrive passa da `t` prima di finire nell'HTML."""
import difflib, json, re, time
from collections import Counter
from datetime import datetime, timedelta
from html import escape as t
from urllib.parse import urlencode
import canale_comune as cc
from canale_comune import COSTO, COSTO_LETTURA, DESCRIZIONE, LINGUE, ROMA, SENZA_PAROLE, TAG, TITOLO, conto_tag
from comune import PUNTI_GIORNO
from pagine import SCOLLEGATO, comando, da_qui, fascia, fuori, guai, lavoro, mila, postati, quando, stato_canale, timbro
from pagine import instagram_pagina        # dopo pagine: le due pagine si importano a vicenda
from tiktok_pagina import chiave_di      # dopo pagine: le due si importano a vicenda

STATI_V = {"pubblico": "Pubblico", "privato": "Privato", "non_in_elenco": "Non in elenco", "programmato": "Programmato"}
STATI_P = {"pubblico": "Pubblici", "privato": "Privati", "non_in_elenco": "Non in elenco", "programmato": "Programmati"}
DURATE = {"corti": "Fino a 3 minuti", "lunghi": "Più di 3 minuti"}
ORDINI = {"recenti": "Dal più recente", "vecchi": "Dal più vecchio", "visite": "Dal più visto", "poche": "Dal meno visto"}
CATEGORIE = {"1": "Film e animazione", "2": "Auto e motori", "10": "Musica", "15": "Animali", "17": "Sport", "19": "Viaggi ed eventi", "20": "Giochi", "22": "Persone e blog", "23": "Commedia",
             "24": "Intrattenimento", "25": "Notizie e politica", "26": "Guide e stile", "27": "Istruzione", "28": "Scienza e tecnologia", "29": "Non profit e attivismo"}
CAMPI = {"titolo": "Titolo", "descrizione": "Descrizione", "tag": "Tag", "lingua_audio": "Lingua dell'audio"}
COPIE = {"fatta": "", "incerta": "Non si sa se quella modifica è passata.", "rifiutata": "YouTube aveva rifiutato la modifica.", "non passata": "Quella modifica non era passata."}


def quanti(n, uno, tanti):
    return f"{mila(n)} {uno if n == 1 else tanti}"


def durata(s):
    return "durata ignota" if s is None else f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


MESI = "gen feb mar apr mag giu lug ago set ott nov dic".split()


def giorno(testo):
    x = cc.istante(testo)
    if x is None:
        return "data ignota"
    try:
        d = datetime.fromtimestamp(x, ROMA)
    except (OverflowError, ValueError, OSError):
        return "data ignota"
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def poi(x, adesso=None):
    d, ora = datetime.fromtimestamp(x, ROMA), datetime.fromtimestamp(adesso or time.time(), ROMA)
    if x <= ora.timestamp():
        return "appena non c'è altro in corso"
    return ("oggi" if d.date() == ora.date() else "domani" if d.date() == (ora + timedelta(days=1)).date() else f"il {d.day}/{d.month}") + f" alle {d:%H:%M}"


def lingua(k):
    return "non indicata" if not k else "senza parole" if k == SENZA_PAROLE else LINGUE.get(k, k)


def bello(x):
    """Gli avvisi di app/canale.py con gli accenti e le parole della pagina; quello che sta fra «» non si tocca."""
    x = x.replace("Indicarla insieme (lingua_audio).", "Per evitarlo scegli la lingua giusta alla voce «Lingua dell'audio».")
    pezzi = re.split(r"(«[^»]*»)", x)
    for n in range(0, len(pezzi), 2):
        for a, b in (("perche'", "perché"), ("ne'", "né"), ("E'", "È"), ("a'", "à"), ("e'", "è"), ("i'", "ì"), ("o'", "ò"), ("u'", "ù")):
            pezzi[n] = re.sub(re.escape(a) + r"(?!\w)", b, pezzi[n])
    return "".join(pezzi)


# ---- pezzi comuni

def esiti(q):
    """Per canale.js: com'e' finita ogni modifica confermata, cosi' una bozza gia' passata non risulta «non finita»."""
    v = [x for x in q["voci"] + q["lavori"] if x["azione"] == "canale_modifica"][-60:]
    return t(json.dumps({x["oggetto"]: x["stato"] for x in v}))


def operazione(p):
    """Per canale.js: quali testi porta questa anteprima. Solo se la bozza del browser e' proprio quella la si segna confermata, o finita."""
    if p["azione"] != "modifica":
        return ""
    m = {k: ", ".join(x) if k == "tag" else x for k, x in p["modifica"].items() if k in CAMPI}
    return f' data-op="{t(json.dumps({"video": p["video"], "n": p["id"], "testi": m}, ensure_ascii=False))}"'


def foto(v, pigra=True):
    return (f'<img src="/c/{v["id"]}" alt="" {"loading=lazy" if pigra else ""} width="320" height="180">' if v["copertina"] else '<span class="vuota">Nessuna copertina</span>')


def pillola(s):
    return f'<span class="stato {t(s or "")}">{STATI_V.get(s, "Altro")}</span>'


def numeri(v):
    piace = "Mi piace nascosti" if v["mi_piace"] is None else f"{mila(v['mi_piace'])} Mi piace"
    return f'{quanti(v["visite"], "visita", "visite") if v["visite"] is not None else "visite ignote"}, {piace}'


def per_id(progetti):
    """{id di YouTube: progetto sul PC}; con due per lo stesso video vale quello che ha gia' una storia su TikTok."""
    return {x["id"]: x for x in sorted(progetti, key=lambda x: bool(x.get("tiktok"))) if x["id"]}


def scheda_breve(v, e, stato, numero=None):
    liste = [e["playlist"][p]["titolo"] for p in v["playlist"] if p in e["playlist"]]
    return (f'<li><a href="/canale/{v["id"]}"><span class="riquadro">{foto(v)}</span><span class="testo"><b>{f"{numero}. " if numero else ""}{t(v["titolo"])}</b>{stato(v)}'
            f'<span class="riga">{durata(v["secondi"])}, {giorno(v["data"])}</span><span class="riga">{numeri(v)}</span>'
            + (f'<span class="riga">Playlist: {t(", ".join(liste))}</span>' if liste else "") + "</span></a></li>")


# ---- canale

def scelte(nome, etichetta, voci, qui):
    return (f'<label>{etichetta}<select name="{nome}">' + "".join(f'<option value="{t(k)}"{" selected" if k == qui else ""}>{t(n)}</option>' for k, n in voci) + "</select></label>")


def lettura(e, q, gettone):
    """Quando e' stato letto, quando si rilegge, e il bottone."""
    ora = e and e["ora"]
    viva = next((x for x in q["lavori"] if x["azione"] == "canale_aggiorna"), None)
    ultima = next((x for x in reversed(q["voci"]) if x["azione"] == "canale_aggiorna" and x["stato"] != "in_corso"), None)
    guasto = ""
    if ultima and ultima["stato"] in ("errore", "rifiutata") and (ultima["fine"] or 0) > (ora or 0):
        guasto = f"<p class='allarme'>L'ultima lettura, {quando(ultima['fine'])}, non è riuscita. {t(bello(ultima['testo']))} Qui sotto c'è l'elenco di prima.</p>" if e else \
                 f"<p class='allarme'>La lettura, {quando(ultima['fine'])}, non è riuscita. {t(bello(ultima['testo']))}</p>"
    costo = f"circa {e['punti']} punti" if e and e["punti"] else "di solito meno di 100 punti"
    dopo = cc.prossima(ora, q["voci"], time.time())
    if not q["collegato"] and not viva:
        return f'<div class="lettura"><p>{SCOLLEGATO}{f" Qui sotto c’è l’elenco letto {quando(ora)}." if e else ""}</p></div>'
    letto = f"Letto da YouTube {quando(ora)}." if e else "Il canale non è ancora stato letto da YouTube."
    if viva:
        fare = f'<p class="vivo" data-attesa="{t(q["firma"])}" role="status"><b>{"Sto leggendo il canale da YouTube." if viva["stato"] == "in_corso" else "Lettura in fila: parte quando finisce quello che c\'è prima."}</b> <a href="/">Ricarica</a></p>'
    else:
        fare = (f'<form method="post" action="/aggiorna"><input type="hidden" name="gettone" value="{gettone}"><button class="piano">Aggiorna il canale</button> '
                f'<span class="riga">Rilegge tutti i video: titoli, stati, visite, playlist. Costa {costo} dei {mila(PUNTI_GIORNO)} di oggi.</span></form>')
    avvisi = "".join(f"<li>{t(bello(a))}</li>" for a in e["avvisi"]) if e else ""
    return (f'<div class="lettura"><p>{letto} Si rilegge da solo una volta al giorno, dopo le 9: la prossima volta {poi(dopo)}.</p>{fare}</div>{guasto}'
            + (f"<details><summary>Avvisi dell'ultima lettura</summary><ul class='avvisi'>{avvisi}</ul></details>" if avvisi else ""))


def casa(e, q, ai, gettone, f, trovati, pagina, pagine_, rotto=False, progetti=()):
    """`f`: filtri gia' ripuliti. `trovati`: tutti; `pagina`: quelli da mostrare."""
    if not e:
        return guai(q) + f"<h1>Tutto il canale</h1>{'<p class=allarme>L’elenco salvato non si legge: rifallo con «Aggiorna il canale».</p>' if rotto else ''}{lettura(None, q, gettone)}{fascia(q, ai)}<div class=\"bozze\" data-fogli></div>"
    tutti = e["video"].values()
    conta = lambda s: sum(v["stato"] == s for v in tutti)
    stati = ", ".join(f"{conta(s)} {n.lower() if conta(s) != 1 else STATI_V[s].lower()}" for s, n in STATI_P.items() if conta(s))
    totali = (f'<p class="totali"><b>{quanti(len(e["video"]), "video", "video")}</b> ({stati}), <a href="/playlist"><b>{len(e["playlist"])}</b> playlist</a>, '
              f'<b>{mila(sum(v["visite"] or 0 for v in tutti))}</b> visite, <b>{mila(sum(v["mi_piace"] or 0 for v in tutti))}</b> Mi piace</p>') if e["video"] else ""
    qui = Counter(k for v in tutti for k in set(v["playlist"]))      # quelli che il filtro mostra: in una playlist ci possono essere video di altri
    liste = [("", "Tutte"), ("nessuna", "In nessuna playlist")] + [(p["id"], f'{p["titolo"]} ({qui[p["id"]]})') for p in sorted(e["playlist"].values(), key=lambda p: p["titolo"].lower())]
    cerca = f"""<form class="cerca" method="get" action="/#lista" role="search"><label class="largo">Cerca un video<input type="search" name="cerca" value="{t(f["cerca"])}" maxlength="80" enterkeyhint="search"
placeholder="Titolo, tag o descrizione"></label><button>Cerca</button>
<details{" open" if any(f[k] for k in ("stato", "playlist", "durata")) or f["ordine"] != "recenti" else ""}><summary>Filtri e ordine</summary><div class="filtri">{scelte("stato", "Stato", [("", "Tutti")] + [(s, n) for s, n in STATI_P.items() if conta(s) or s in ("pubblico", "privato")], f["stato"])}{
scelte("playlist", "Playlist", liste, f["playlist"])}{scelte("durata", "Durata", [("", "Tutte"), *DURATE.items()], f["durata"])}{scelte("ordine", "Ordine", ORDINI.items(), f["ordine"])}<button class="piano">Mostra</button></div></details></form>"""
    filtrato = any(f[k] for k in ("cerca", "stato", "playlist", "durata"))
    esito = f'<h2 id="lista">{quanti(len(trovati), "video", "video")}{" trovati" if filtrato and len(trovati) != 1 else " trovato" if filtrato else ""}</h2>' + ('<p class="indietro"><a href="/">Togli i filtri</a></p>' if filtrato else "")
    if f["durata"]:
        esito += "<p class='nota'>Un video corto non è per forza uno Short: YouTube guarda anche il formato, che qui non si vede.</p>"
    if f["playlist"] in e["playlist"]:
        p = e["playlist"][f["playlist"]]
        if altri := sum(i not in e["video"] for i in p["video"]):
            esito += f"<p class='nota'>Qui si vedono solo i video del tuo canale. In questa playlist {'c’è anche un video di un altro canale o non più disponibile' if altri == 1 else f'ci sono anche {altri} video di altri canali o non più disponibili'}. <a href='/playlist/{p['id']}'>Vedi la playlist intera</a></p>"
    miei, post, tt, ig = per_id(progetti), postati(), bool(chiave_di(ai)), bool(instagram_pagina.chiave_di(ai))
    stato = lambda v: stato_canale(v, miei, q, post, tt, ig)
    schede = f'<ul class="video">{"".join(scheda_breve(v, e, stato) for v in pagina)}</ul>' if pagina else "<p>Nessun video così. Prova con meno parole o togli i filtri.</p>" if filtrato else "<p>Sul canale non c'è ancora nessun video.</p>"
    return (f'{guai(q)}<h1>{t(e["titolo"])}</h1>{totali}{lettura(e, q, gettone)}{fascia(q, ai)}<div id="bozze" class="bozze" data-esiti="{esiti(q)}" data-fogli></div>{cerca}<section class="lista">{esito}{da_qui(tt, ig) if pagina else ""}{schede}{sfoglia(f, pagine_)}</section>')


def sfoglia(f, pagine_):
    if pagine_ < 2:
        return ""
    va = lambda n: "/?" + t(urlencode({k: v for k, v in (f | {"pagina": n}).items() if v and (k, v) not in (("pagina", 1), ("ordine", "recenti"))})) + "#lista"
    n = f["pagina"]
    return (f'<nav class="sfoglia" aria-label="Pagine">{f"<a href={chr(34)}{va(n - 1)}{chr(34)} rel=prev>Precedente</a>" if n > 1 else "<span></span>"}<span>Pagina {n} di {pagine_}</span>'
            f'{f"<a href={chr(34)}{va(n + 1)}{chr(34)} rel=next>Successiva</a>" if n < pagine_ else "<span></span>"}</nav>')


def playlist_tutte(e, q):
    voci = ""
    for p in sorted(e["playlist"].values(), key=lambda p: p["titolo"].lower()):
        prima = next((e["video"][i] for i in p["video"] if i in e["video"] and e["video"][i]["copertina"]), None)
        voci += (f'<li><a href="/playlist/{p["id"]}"><span class="riquadro">{foto(prima) if prima else "<span class=vuota>Nessuna copertina</span>"}</span><span class="testo"><b>{t(p["titolo"])}</b>'
                 f'{pillola(p["stato"])}<span class="riga">{quanti(len(p["video"]), "video", "video")}</span></span></a></li>')
    return f'{guai(q)}<p class="indietro"><a href="/">Tutto il canale</a></p><h1>Playlist</h1><p class="totali">{len(e["playlist"])} in tutto, in ordine alfabetico.</p><ul class="video">{voci}</ul>'


def playlist(e, p, q, ai, progetti=()):
    voci, miei, post, tt, ig = "", per_id(progetti), postati(), bool(chiave_di(ai)), bool(instagram_pagina.chiave_di(ai))
    stato = lambda v: stato_canale(v, miei, q, post, tt, ig)
    for n, i in enumerate(p["video"], 1):
        if i in e["video"]:
            voci += scheda_breve(e["video"][i], e, stato, n)
        else:
            spento = i in p["spariti"]
            corpo = (f'<span class="riquadro"><span class="vuota">{"Non disponibile" if spento else "Di un altro canale"}</span></span><span class="testo"><b>{n}. {t(str(p["altrui"].get(i) or p["spariti"].get(i) or "Senza titolo"))}</b>'
                     f'<span class="riga">{"Cancellato o privato: da qui non si apre." if spento else "Di un altro canale: si apre su YouTube, non si modifica."}</span></span>')
            voci += f"<li>{corpo if spento else f'<a href={chr(34)}https://youtu.be/{i}{chr(34)} rel={chr(34)}noreferrer noopener{chr(34)} target=_blank>{corpo}</a>'}</li>"
    manca = f"<p class='allarme'>YouTube dice che ce ne sono altri {p['mancanti']}, ma non li ha elencati.</p>" if type(p["mancanti"]) is int and p["mancanti"] > 0 else ""
    testo = f'<details><summary>Descrizione</summary><div class="foglio">{t(p["descrizione"])}</div></details>' if p["descrizione"] else ""
    return (f'{guai(q)}<p class="indietro"><a href="/playlist">Tutte le playlist</a></p><h1>{t(p["titolo"])}</h1><p class="segni">{pillola(p["stato"])}'
            f'<a href="https://www.youtube.com/playlist?list={p["id"]}" rel="noreferrer noopener" target="_blank">Apri su YouTube</a></p>{testo}{manca}'
            f'<section class="lista"><h2>{quanti(len(p["video"]), "video", "video")}{", nell’ordine della playlist" if len(p["video"]) > 1 else ""}</h2>{f"{da_qui(tt, ig)}<ul class=video>{voci}</ul>" if voci else "<p>È vuota.</p>"}</section>')


# ---- un video

def modulo(v, gettone, base, valori, da="", rimesso=False, adesso=None, finite="{}"):
    """`base`: i testi da cui si parte. `valori`: quelli nel modulo. `adesso`: da far vedere sotto ai campi diversi, dopo un conflitto."""
    tag, zxx = valori["tag"], base.get("lingua_audio") == SENZA_PAROLE
    ora = lambda c, x: (f'<details open class="adesso_yt"><summary>Adesso su YouTube</summary><div class="foglio">{t(x) or "Vuoto."}</div></details>'
                        if adesso is not None and cc.normale(x) != cc.normale(valori["tag"] if c == "tag" else valori[c]) else "")
    parte = lambda x: f'data-partenza="{t(x)}"'         # i testi da cui si parte, per la bozza: anche quando nel modulo ce ne sono altri
    n_tag = conto_tag(cc.elenco_tag(tag))
    conto = lambda c, n, m: f'<span class="conto{" troppo" if n > m else ""}" data-conto="{c}" data-massimo="{m}">{mila(n)} di {mila(m)} caratteri</span>'
    voci = [("", f"Lascia com'è: {lingua(base.get('lingua_audio'))}")] + [(k, n) for k, n in LINGUE.items() if k != base.get("lingua_audio")]
    muto = f"""<div class="spiega"><p><b>Questo video è segnato «senza parole».</b> Vuol dire che nessuno parla o canta. YouTube non lascia cambiare i testi da un programma finché c'è questo segno.</p>
<p>Puoi cambiarli in <a href="https://studio.youtube.com/video/{v["id"]}/edit" rel="noreferrer noopener" target="_blank">YouTube Studio</a>, e il segno resta. Oppure scegli qui sotto una lingua: il segno «senza parole» si perde, e si rimette solo da YouTube Studio.</p></div>""" if zxx else ""
    return f"""<form class="modulo" method="post" action="/canale/{v["id"]}/anteprima" data-video="{v["id"]}" data-impronta="{t(base["impronta"])}" data-esiti="{finite}"{" data-rimesso" if rimesso else ""}>
<input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="impronta" value="{t(base["impronta"])}"><input type="hidden" name="da" value="{t(da)}"><input type="hidden" name="base" value="{cc.segni(base)}">{muto}
<div class="campo"><label for="c_titolo">Titolo</label><textarea id="c_titolo" name="titolo" rows="2" data-campo="titolo" {parte(base["titolo"])}>
{t(valori["titolo"])}</textarea>{conto("titolo", len(cc.normale(valori["titolo"])), TITOLO)}{ora("titolo", adesso["titolo"]) if adesso else ""}</div>
<div class="campo"><label for="c_descrizione">Descrizione</label><textarea id="c_descrizione" name="descrizione" rows="12" data-campo="descrizione" {parte(base["descrizione"])}>
{t(valori["descrizione"])}</textarea>{conto("descrizione", len(cc.normale(valori["descrizione"])), DESCRIZIONE)}{ora("descrizione", adesso["descrizione"]) if adesso else ""}</div>
<div class="campo"><label for="c_tag">Tag, separati da virgole</label><textarea id="c_tag" name="tag" rows="4" data-campo="tag" {parte(", ".join(base["tag"]))} autocapitalize="none">
{t(tag)}</textarea>{conto("tag", n_tag, TAG)}{ora("tag", ", ".join(map(str, adesso["tag"]))) if adesso else ""}</div>
<div class="campo">{scelte("lingua_audio", "Lingua dell'audio", voci, valori["lingua_audio"])}<span class="riga">La lingua che si sente nel video.</span></div>
<button>Vedi l'anteprima</button><p class="nota">Non cambia ancora niente su YouTube: prima vedi com'è e come diventa. L'anteprima costa {COSTO_LETTURA} punto.</p></form>"""


def dati(v, e):
    liste = ", ".join(f'<a href="/playlist/{p}">{t(e["playlist"][p]["titolo"])}</a>' for p in v["playlist"] if p in e["playlist"]) or "Nessuna"
    righe = [("Data", giorno(v["data"]))] + ([("Esce il", quando(cc.istante(v["programmato"])))] if cc.istante(v["programmato"]) else []) + [
        ("Durata", durata(v["secondi"])), ("Visite", mila(v["visite"])), ("Mi piace", "Nascosti" if v["mi_piace"] is None else mila(v["mi_piace"])),
        ("Commenti", "Spenti" if v["commenti"] is None else mila(v["commenti"])), ("Playlist", liste), ("Categoria", CATEGORIE.get(v["categoria"], "Altra")),
        ("Lingua dei testi", t(lingua(v["lingua"]))), ("Lingua dell'audio", t(lingua(v["lingua_audio"])))] + ([("Traduzioni", t(", ".join(map(lingua, v["lingue"]))))] if v["lingue"] else [])
    if v["caricamento"] not in ("processed", None):
        righe.append(("Elaborazione", "Caricato, YouTube lo sta ancora preparando" if v["caricamento"] == "uploaded" else "YouTube segnala un problema: guardare in YouTube Studio"))
    return '<dl class="dati">' + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in righe) + f'</dl><p class="nota">Numeri letti da YouTube {quando(e["ora"])}.</p>'


def storia(v, copie, gettone):
    if not copie:
        return "<section><h2>Modifiche fatte da qui</h2><p>Ancora nessuna. Prima di ogni modifica si salva una copia dei testi, e da qui si rimettono.</p></section>"
    voci = ""
    for c in copie:
        cambi = ", ".join(CAMPI.get(x, x).lower() for x in c["campi"]) or "niente"
        voci += (f'<li class="{"" if c["esito"] == "fatta" else "incerto"}"><b>{quando(c["quando"]).capitalize()}</b><p>Cambiati: {t(cambi)}. {COPIE.get(c["esito"], "")}</p><p>Prima il titolo era: {t(c["titolo"])}</p>'
                 + (f'<form method="post" action="/canale/{v["id"]}/anteprima"><input type="hidden" name="gettone" value="{gettone}"><button class="piano" name="copia" value="{c["ora"]}">Rimetti com\'era</button></form>'
                    if c["esito"] in ("fatta", "incerta") else "") + "</li>")
    return (f'<section><h2>Modifiche fatte da qui</h2><p class="nota">«Rimetti com\'era» riporta i testi a prima di quella modifica. Anche qui prima c\'è l\'anteprima.</p><ul class="copie">{voci}</ul></section>')


def legame(v, legati, post):
    """Da qui si cambiano solo i testi: se il video e' anche fra i progetti, o ha un post, si dice subito dove si pubblica e dove si toglie."""
    r = ""
    for k in legati:
        yt, tg = fuori(k)
        togli = " e ".join(["il video"] * yt + ["il post"] * tg)
        dove = "Si pubblica da lì, non da questa pagina." + (f" Da lì si toglie {togli}." if togli else "")
        cosa = "Copertina, sottotitoli, pubblicazione e post su Telegram" + (": il post c'è" if tg else "")
        r += (f'<div class="legame"><p><b>Questo video è fra i progetti sul PC</b></p><p>{cosa}. {dove}</p>'
              f'<p class="bottoni"><a class="bottone" href="/v/{t(k["chiave"])}">Apri il progetto</a>'
              + (f'<a class="bottone piano" href="/v/{t(k["chiave"])}#togli">{"Togli il video o il post" if yt and tg else "Metti privato" if yt else "Togli il post"}</a>' if yt or tg else "") + "</p></div>")
    if post and not legati:
        r = (f'<div class="legame"><p><b>Questo video ha un post su Telegram</b></p><p>Non è fra i progetti, quindi da qui non si toglie. Si fa dal PC, nella cartella del programma: '
             f'</p>{comando(f"docker compose run --rm --entrypoint python youtube /app/tg.py togli {v["id"]} --si")}</div>')
    return r


def video(v, e, q, gettone, base, valori, copie, legati, post=False, da="", errore="", titolo_errore="", rimesso=False, adesso=None):
    import descrizioni_pagina                           # importa pagine: qui, non in cima
    legato = descrizioni_pagina.riassunto(v["id"], (legati[0]["chiave"] if legati else None, v["id"]), {x["chiave"]: x for x in legati})
    guaio = f'<div class="allarme" role="alert"><p><b>{t(titolo_errore)}</b></p><p>{t(errore)}</p></div>' if errore else ""
    oggetti = [x for x in q["lavori"] if x["oggetto"].startswith(v["id"] + "/")]
    corso = f'<section class="adesso"><h2>Adesso</h2><ul class="lavori">{"".join(lavoro(x) for x in oggetti)}</ul></section>' if oggetti else ""
    ultima = next((x for x in reversed(q["voci"]) if x["oggetto"].startswith(v["id"] + "/") and x["stato"] not in ("in_corso", "rifiutata")), None)
    dubbio = ("<p class='allarme'>L'ultima modifica non si sa com'è finita, e i testi qui sotto potrebbero essere vecchi. L'anteprima legge quelli veri da YouTube.</p>"
              if ultima and ultima["stato"] == "incerto" and (ultima["fine"] or 0) > e["ora"] else "")
    return f"""{guai(q)}{corso}<p class="indietro"><a href="/">Tutto il canale</a></p><h1>{t(v["titolo"])}</h1><p class="segni">{pillola(v["stato"])}
<a href="https://youtu.be/{v["id"]}" rel="noreferrer noopener" target="_blank">Apri su YouTube</a><a href="https://studio.youtube.com/video/{v["id"]}/edit" rel="noreferrer noopener" target="_blank">Apri in YouTube Studio</a><a class="salta" href="#testi">Cambia i testi</a><a href="/descrizioni/video/{v["id"]}">Blocchi in descrizione</a></p>
{legame(v, legati, post)}{legato}{dubbio}{guaio}<div class="due scheda{" prima_testi" if errore or rimesso else ""}"><div class="lato"><span class="riquadro">{foto(v, False)}{timbro(v)}</span>{dati(v, e)}</div>
<section id="testi"><h2>Cambia i testi</h2><div class="bozza" hidden></div>{modulo(v, gettone, base, valori, da, rimesso, adesso, esiti(q))}</section></div>{storia(v, copie, gettone)}"""


def salvagente(i, m, gettone, titolo, testo, rimanda):
    """I testi scritti, quando la scheda non si puo' fare. `rimanda`: sono quelli del modulo intero, si possono mandare di nuovo."""
    campi = "".join(f'<div class="campo"><label for="s_{k}">{CAMPI[k]}</label><textarea id="s_{k}" name="{k}" rows="{r}"{"" if rimanda else " readonly"}>\n{t(m[k])}</textarea></div>'
                    for k, r in (("titolo", 2), ("descrizione", 12), ("tag", 4)) if k in m)
    nascosti = "".join(f'<input type="hidden" name="{k}" value="{t(m.get(k, ""))}">' for k in ("impronta", "da", "base", "lingua_audio"))
    corpo = (f'<form class="modulo" method="post" action="/canale/{i}/anteprima"><input type="hidden" name="gettone" value="{gettone}">{nascosti}{campi}<button>Riprova l\'anteprima</button></form>'
             if rimanda else f'<div class="modulo">{campi}</div>')
    return (f'<p class="indietro"><a href="/">Tutto il canale</a></p><h1>{t(titolo)}</h1><div class="allarme" role="alert"><p>{t(testo)}</p></div>'
            f'<section class="salvo"><h2>Quello che hai scritto</h2>{corpo}</section>')


def non_partita(p, testo):
    """La conferma non e' partita: si torna all'anteprima o al testo, mai in un vicolo cieco."""
    via = f"/canale/{p['video']}"
    altro = f'<a href="{via}?testo={p["id"]}#testi">Riprendi il testo</a>' if p["azione"] == "modifica" else f'<a href="{via}">Torna al video</a>'
    return (f'<section class="conferma" data-ferma{operazione(p)}><h1>Non si può fare adesso</h1><p>{t(testo)}{" Il testo che hai scritto è salvato." if p["azione"] == "modifica" else ""}</p>'
            f'<p><a href="{via}/{p["id"]}">Torna all\'anteprima</a></p><p>{altro}</p></section>')


# ---- anteprima, conferma, esito

def _pezzi(a, b):
    """Dentro un pezzo cambiato, le parole cambiate."""
    x, y = re.findall(r"\s+|\w+|[^\w\s]", a), re.findall(r"\s+|\w+|[^\w\s]", b)
    if len(x) * len(y) > 1_000_000:                      # troppo lungo da confrontare parola per parola: tutto cambiato
        return (f"<del>{t(a)}</del>" if a else ""), (f"<ins>{t(b)}</ins>" if b else "")
    p, d, passi = "", "", []
    tutti = difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes()
    for n, (come, i, j, k, m) in enumerate(tutti):       # uno spazio uguale fra due parole cambiate e' cambiato anche lui
        if passi and (come != "equal" or 0 < n < len(tutti) - 1 and not "".join(x[i:j]).strip(" ")) and passi[-1][0] != "equal":
            passi[-1] = ["replace", passi[-1][1], j, passi[-1][3], m]
        else:
            passi.append([come, i, j, k, m])
    for come, i, j, k, m in passi:
        u, w = t("".join(x[i:j])), t("".join(y[k:m]))
        p += u if come == "equal" else f"<del>{u}</del>" if u else ""
        d += w if come == "equal" else f"<ins>{w}</ins>" if w else ""
    return p, d


def confronto(a, b):
    """(prima, dopo) in HTML: righe uguali lunghe raccolte, parole cambiate segnate."""
    x, y = a.split("\n"), b.split("\n")
    p, d = [], []
    for come, i, j, k, m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        if come != "equal":
            u, w = _pezzi("\n".join(x[i:j]), "\n".join(y[k:m]))
            if j > i:
                p.append(u)
            if m > k:
                d.append(w)
        elif j - i > 4:
            testa, coda = (x[i:i + 1] if i else []), (x[j - 1:j] if j < len(x) else [])
            salto = f'<span class="salto">{j - i - len(testa) - len(coda)} righe uguali</span>'
            for r in p, d:
                r += [*map(t, testa), salto, *map(t, coda)]
        else:
            for r in p, d:
                r += map(t, x[i:j])
    return "\n".join(p), "\n".join(d)


def differenze(diff):
    r = ""
    for x in diff:
        c, k = x["campo"], x.get("lingua")
        nome = CAMPI.get(c, c) + (f", traduzione in {lingua(k)}" if k else "")
        if c == "tag":
            tolti, nuovi = set(x.get("tolti") or []), set(x.get("aggiunti") or [])
            fila = lambda tutti, segnati, come: ", ".join(f"<{come}>{t(y)}</{come}>" if y in segnati else t(y) for y in tutti)
            prima, dopo = fila(x["prima"], tolti, "del"), fila(x["dopo"], nuovi, "ins")
        elif c == "lingua_audio":
            prima, dopo = f"<del>{t(lingua(x['prima']))}</del>", f"<ins>{t(lingua(x['dopo']))}</ins>"
        else:
            prima, dopo = confronto(x["prima"] or "", x["dopo"] or "")
        r += (f'<section class="cambio"><h2>{t(nome)}</h2><div class="coppia"><div><h3>Prima</h3><div class="foglio">{prima or "Vuoto."}</div></div>'
              f'<div><h3>Dopo</h3><div class="foglio">{dopo or "Vuoto."}</div></div></div></section>')
    return r


def attesa(v, vecchia, q):
    """In attesa della risposta dell'operaio. La pagina si ricarica da sola, anche senza JavaScript."""
    davanti = next((x for x in q["lavori"] if x["stato"] == "in_corso" and x["azione"] != "monta"), None)
    perche = ("L'operaio è spento: l'anteprima parte quando lo riaccendi dal PC, entro mezz'ora. Il testo che hai scritto è salvato." if not q["vivo"] else
              "Prima finisce un'altra azione su YouTube, poi tocca a questa." if davanti else
              "Ci sta mettendo più del solito. Puoi aspettare o tornare al video: il testo è salvato." if vecchia else "Di solito bastano pochi secondi.")
    return f"""{guai(q)}<section class="conferma"><h1>Leggo i testi di adesso da YouTube</h1><progress aria-label="In attesa"></progress><p role="status">{perche}</p>
<p><a href="/canale/{v["id"]}">Torna al video</a></p></section>"""


def anteprima(v, p, q, no, gettone):
    r, n = p["risposta"], p["id"]
    rimette, diff = p["azione"] == "ripristina", r["differenze"]
    avvisi = "".join(f"<li>{t(bello(str(a)))}</li>" for a in r.get("avvisi") or [])
    avvisi = f'<div class="allarme"><p><b>Da sapere prima</b></p><ul class="avvisi">{avvisi}</ul></div>' if avvisi else ""
    ancora = f'<a href="/canale/{v["id"]}">No, torna al video</a>' if rimette else f'<a href="/canale/{v["id"]}?testo={n}#testi">No, torna a modificare</a>'
    testa = f'<p class="indietro"><a href="/canale/{v["id"]}">Torna al video</a></p><h1>{"Rimettere com’era?" if rimette else "Così cambia"}</h1><div class="chi">{foto(v, False)}<b>{t(str(r.get("titolo_ora") or v["titolo"]))}</b></div>'
    if not diff:
        return f'{guai(q)}{testa}<p>Su YouTube è già così: non c\'è niente da cambiare.</p>{avvisi}<p>{ancora.replace("No, t", "T")}</p>'
    usati = q["punti"]["tutti"]
    finiti = q["punti"]["finiti"]
    pochi = f"<p class='allarme'>{'Oggi YouTube ha già detto che i punti sono finiti' if finiti else f'Oggi risultano usati {mila(usati)} punti su {mila(PUNTI_GIORNO)}'}: potrebbe rifiutare. In quel caso non cambia niente.</p>" if usati + COSTO > PUNTI_GIORNO or finiti else ""
    dietro = "<p class='nota'>C'è un'altra azione in corso: la modifica parte quando finisce. Se resta in fila più di mezz'ora non parte, e il testo resta salvato.</p>" if q["lavori"] else ""
    fare = (f'<p class="allarme">{t(no)}</p><p>{ancora.replace("No, t", "T")}</p>' if no else
            f'<form method="post" action="/canale/{v["id"]}/{n}"{operazione(p)}><input type="hidden" name="gettone" value="{gettone}"><button>{"Sì, rimetti com’era" if rimette else "Sì, cambia su YouTube"}</button>{ancora}</form>')
    return f"""{guai(q)}{testa}{differenze(diff)}{avvisi}{pochi}<section class="conferma"><p>Costa circa {COSTO} punti dei {mila(PUNTI_GIORNO)} di oggi.{"" if finiti else f" Usati finora: {mila(usati)}."} Prima si salva una copia dei testi di adesso, per poterli rimettere.</p>
{dietro}{fare}</section>"""


def esito(v, p, x, q):
    """Dopo la conferma: in fila, in corso, com'e' finita."""
    rimette = p["azione"] == "ripristina"
    torna = f'<p><a href="/canale/{v["id"]}">Torna al video</a></p>'
    if x["stato"] in ("coda", "in_corso"):
        davanti = x["stato"] == "coda" and any(y["stato"] == "in_corso" for y in q["lavori"])
        return f"""{guai(q)}<section class="conferma"><h1>{"In fila" if x["stato"] == "coda" else "Sto cambiando i testi su YouTube"}</h1><progress aria-label="In corso"></progress>
<p role="status">{"Parte appena finisce l'azione in corso. Se aspetta più di mezz'ora non parte: il testo resta salvato e puoi riprovare." if davanti else "Di solito bastano pochi secondi. Puoi anche chiudere la pagina."}</p>{torna}</section>"""
    avvisi = "".join(f"<li>{t(bello(a))}</li>" for a in x.get("avvisi") or [])
    avvisi = f'<div class="allarme"><p><b>Da guardare</b></p><ul class="avvisi">{avvisi}</ul></div>' if avvisi else ""
    if x["stato"] in ("fatto", "avvisi"):
        return f"""{guai(q)}<section class="conferma" data-fatto{operazione(p)}><h1>Fatto</h1><div class="chi">{foto(v, False)}<b>{t(v["titolo"])}</b></div><p>{t(x["testo"])}</p>{avvisi}
<p><a href="https://youtu.be/{v["id"]}" rel="noreferrer noopener" target="_blank">Guarda su YouTube</a></p>{torna}</section>"""
    # non riuscita di un ripristino, o incerta: niente si ripete da solo
    ancora = "" if rimette else f'<p><a href="/canale/{v["id"]}?testo={p["id"]}#testi">Riprendi il testo che avevi scritto</a></p>'
    return f"""{guai(q)}<section class="conferma"><h1>{"Non si sa com’è finita" if x["stato"] == "incerto" else "Non è partita" if x["stato"] == "rifiutata" else "Non riuscita"}</h1><div class="allarme"><p>{t(bello(x["testo"]))}</p></div>
{"<p>Non riprovo da solo. Rifai l'anteprima: legge i testi veri da YouTube, e se la modifica era passata te lo dice.</p>" if x["stato"] == "incerto" else ""}{ancora}{torna}</section>"""
