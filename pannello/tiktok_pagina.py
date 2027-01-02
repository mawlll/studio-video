"""TikTok nella pagina: il riquadro nella pagina del video, «Dove va» nella conferma, il canale in Collegamenti. Si legge e basta: chiave e rete le ha solo l'operaio.
Senza Buffer collegato, e senza niente di mandato prima, qui non esce nessuna parola: la dashboard resta quella di sempre."""
import asyncio, re, sys, time
from html import escape as t
import pagine
from comune import ANCHE, AZIONI, CANALE_TIKTOK, FERMO, SU, anteprima_tiktok, blocco, buffer_limiti, chiave_buffer, copia_tiktok_pronta, istante, tiktok_dubbio, tiktok_fatti, tiktok_usciti, USCITE, Rotto, elementi, leggi_json

R = globals().get("R", "tiktok")                        # instagram_pagina.py la mette prima di eseguire questo file: stessa pagina, altra rete
IG = R == "instagram"
NOME = "Instagram" if IG else "TikTok"
CAMPO = "canale_ig" if IG else "canale"                  # nella conferma i due canali viaggiano insieme

MANCA, SCEGLI, GUASTO, PRESTO = (f"Manca il collegamento a {NOME}.", f"Va scelto il canale {NOME}.", f"Il collegamento a {NOME} non funziona.", f"Sto ancora leggendo i canali {NOME} da Buffer: riprova fra poco.")
VAI = {MANCA: ("/collegamenti/nuovo/buffer", "Collegalo"), SCEGLI: (f"/collegamenti/{R}", "Scegli il canale"), GUASTO: (f"/collegamenti/{R}", "Guarda perché")}


# ---- collegamento
def chiave_di(ai):
    """Per Instagram la chiave conta solo se in Buffer c'e' un canale Instagram: se no la dashboard non ne parla.
    TikTok tace allo stesso modo se in Buffer c'e' solo Instagram (lettura riuscita) e da qui non e' mai partito niente."""
    k = chiave_buffer(ai.get("collegamenti") or [])
    letto = lambda rete: x if isinstance(x := ai.get(rete), dict) and x.get("chiave") == k else {}
    if IG:
        return k if letto(R).get("canali") else None
    solo_ig = letto(R).get("canali") == [] and not letto(R).get("guasto") and letto("instagram").get("canali")
    return None if solo_ig and tiktok_fatti(R) == {} else k


def canali(ai):
    """(canali, quello che si usa o None, guasto). Dal quadro dell'operaio, solo se e' della chiave di adesso."""
    x = ai.get(R)
    if not isinstance(x, dict) or x.get("chiave") != chiave_di(ai):
        return None, None, ""
    c = [y for y in x.get("canali") or [] if isinstance(y, dict) and isinstance(y.get("id"), str) and CANALE_TIKTOK.fullmatch(y["id"]) and isinstance(y.get("nome"), str)]
    scelto = next((y for y in c if y.get("scelto") is True), None)
    return c, scelto or (c[0] if len(c) == 1 else None), x["guasto"] if isinstance(x.get("guasto"), str) else ""


def senza(ai):
    """Cosa manca per mandare su TikTok, o None."""
    if not chiave_di(ai):
        return MANCA if ai["ora"] and not ai["guasto"] else PRESTO
    c, mio, guasto = canali(ai)
    if c is None:
        return PRESTO
    if mio and not mio.get("intoppo") and not (guasto and "chiave" in guasto.lower()):
        return None                                      # un guasto passeggero di Buffer non spegne niente: se dura lo dice l'invio
    return GUASTO if guasto or mio or not c else SCEGLI


def dove(ai):
    """Una frase per Collegamenti: su quale canale si va, o cosa non va."""
    c, mio, guasto = canali(ai)
    if c is None:
        return "I canali non sono ancora stati letti da Buffer: ricarica fra qualche secondo."
    if guasto:
        return f"<b>Non funziona:</b> {t(guasto)}"
    if not c:
        return f"<b>In Buffer non c'è nessun canale {NOME}.</b> <a href='/collegamenti/nuovo/buffer'>Rifai il passo 3</a>."
    if not mio:
        return f"<b>In Buffer ci sono più canali {NOME}: scegli quale usare.</b>"
    return f"Gli Short vanno su <b>{t(mio['nome'])}</b>." + (f" <b>Così non può:</b> {t(mio['intoppo'])}" if mio.get("intoppo") else "")


def scegli_canale(ai, gettone):
    """I canali trovati; con uno solo non c'e' niente da scegliere."""
    c, mio, _ = canali(ai)
    if not c or len(c) == 1 and mio:
        return ""
    voci = "".join(f'<label class="casella"><input type="radio" name="canale" value="{y["id"]}" required{" checked" if y is mio else ""}> <span>{t(y["nome"])}{f"<small> {t(y["intoppo"])}</small>" if y.get("intoppo") else ""}</span></label>' for y in c)
    return f"""<section><h2>Quale canale {NOME}</h2><form method="post" action="/collegamenti/{R}" class="modulo"><input type="hidden" name="gettone" value="{gettone}">{voci}<button>Usa questo</button></form></section>"""


def rotta(manda, quadro):
    from starlette.exceptions import HTTPException
    from starlette.responses import RedirectResponse     # qui e non in cima: pagine.py si legge anche dove starlette non c'e'

    async def scelto(req):
        ai = quadro()
        if req.method != "POST":
            return RedirectResponse(f"/collegamenti/{chiave_di(ai) or 'nuovo/buffer'}", 303)
        c = req.scope["modulo"].get("canale", "")
        if not any(y["id"] == c for y in canali(ai)[0] or []):
            raise HTTPException(404)
        return await asyncio.to_thread(manda, req, f"canale_{R}", {"canale": c})
    return scelto


# ---- i tetti del piano gratuito di Buffer
PIANO = (("15m", "15 minuti", "150"), ("24h", "24 ore", "600"), ("30d", "30 giorni", "1.000"))
CODA = 10                                                 # video in attesa per canale


def restano(ai):
    """[(finestra, frase)]: i numeri sono solo quelli letti da Buffer; senza, si dice il tetto del piano e che non e' letto."""
    letti, ora, r = buffer_limiti(chiave_di(ai))[0], time.time(), []
    for k, nome, tetto in PIANO:
        x = letti.get(k)
        if not x:
            r.append((nome, f"non ancora letto (tetto del piano: {tetto})"))
        elif x["ora"] + x["t"] <= ora:
            r.append((nome, f"ripartito dopo l'ultima lettura (tetto {pagine.mila(x['q'])}), non ancora riletto"))
        else:
            r.append((nome, f"restano {pagine.mila(x['r'])} di {pagine.mila(x['q'])} (letto {pagine.quando(x['ora'])})"))
    return r


def in_coda(ai):
    """Quanti video messi in coda da qui aspettano di uscire; None se il registro non si legge. Quelli messi dal sito di Buffer non si vedono."""
    fatti, mio = tiktok_fatti(R), canali(ai)[1]
    return None if fatti is None else sum(v["stato"] == "programmato" and (not mio or v.get("canale") == mio["nome"]) for v in fatti.values())


def aspettare(ai):
    fino = buffer_limiti(chiave_di(ai))[1]
    return f" <b>Buffer ha detto di aspettare fino a {pagine.quando(fino)}.</b>" if fino > time.time() else ""


def limiti_brevi(ai):
    letti, ora = buffer_limiti(chiave_di(ai))[0], time.time()
    v = [f"{pagine.mila(x['r'])} di {pagine.mila(x['q'])} in {nome}" if (x := letti.get(k)) and x["ora"] + x["t"] > ora else f"non ancora letto in {nome} (tetto {tetto})" for k, nome, tetto in PIANO]
    n = in_coda(ai)
    return f'<small>Richieste Buffer rimaste: {", ".join(v)}. In coda da qui: {"non si sa" if n is None else n} di {CODA}.{aspettare(ai)}</small>'


def piano(ai):
    """Accanto a punti e caricamenti di YouTube. I tetti sono della chiave: si dicono una volta, col primo."""
    if not chiave_di(ai):
        return ""
    n = in_coda(ai)
    voci = "".join(f"<li><b>Richieste in {nome}:</b> {testo}.</li>" for nome, testo in restano(ai))
    return f"""<div class="costi"><h3>{NOME} con Buffer, piano gratuito</h3><ul class="punti_">{voci}<li><b>Video in coda:</b> {"non si sa" if n is None else n} di {CODA} (quelli messi dal sito di Buffer qui non si vedono).</li></ul>
<p class="nota">Un invio usa circa 3-7 richieste, la lettura dei canali 2 al giorno. Il file non conta fra le richieste: ha tetti suoi, 30 al minuto e 300 all'ora. C'è anche un limite di pubblicazioni al giorno, che si controlla a ogni invio.{aspettare(ai)}</p></div>"""


# ---- i numeri, nella pagina «Numeri»
GUASTI_NUMERI = {"chiave": "La chiave di Buffer manca o viene rifiutata: si rimette in <a href='/collegamenti'>Collegamenti</a>.",
                 "permesso": "Alla chiave di Buffer manca il permesso di leggere i numeri (insightsRead). Sul sito di Buffer, in Settings, API, si preme «Regenerate» nel menu «⋮» della chiave, lasciando accesi tutti i permessi; poi la chiave nuova va in <a href='/collegamenti'>Collegamenti</a>.",
                 "troppe": "Buffer ha detto che le richieste sono troppe. Si riprova da solo domani.", "rete": "Buffer non ha risposto bene. Si riprova da solo domani.",
                 "richiesta": "Buffer non ha accettato la richiesta dei numeri. Si riprova da solo domani."}
MISURE = (("views", "Visite", ""), ("reactions", "Reazioni", ""), ("comments", "Commenti", ""), ("shares", "Condivisioni", ""), ("totalTimeWatched", "Guardato in tutto", " min"), ("averageTimeWatched", "Guardato in media", " s"))
LINK = re.compile(r"https://(?:www\.|vm\.)?tiktok\.com/[\w@./?=&%-]{1,300}")      # solo TikTok: i numeri di Instagram non si leggono


def misura(v, unita):
    if type(v) not in (int, float) or not 0 <= v < 1e12:
        return "?"
    return (pagine.mila(int(v)) if v == int(v) else f"{v:.1f}".replace(".", ",")) + unita


def numeri(ai, gettone, ferma):
    """La sezione TikTok di «Numeri»; "" se Buffer non e' collegato e non ci sono numeri salvati."""
    try:
        d = leggi_json(USCITE / "tiktok_numeri.json", 4 << 20)
    except Rotto:
        d = False
    rotto = d is False
    d = d if isinstance(d, dict) else {}
    salvati = {k: x for k, x in d["video"].items() if isinstance(x, dict)} if isinstance(d.get("video"), dict) else {}
    chiave, fatti = chiave_di(ai), tiktok_fatti(R)
    if not chiave and not salvati:
        return ""
    momento = lambda x: type(x) in (int, float) and 0 <= x <= time.time() + 86400
    qui = tiktok_usciti(fatti)
    righe = {p: {"nome": n, "quando": q, "link": v.get("link"), "m": {}} for p, (n, v, q) in qui.items()} | salvati
    titoli, corpo, mancano = elementi() if righe else {}, "", False
    for post, x in sorted(righe.items(), key=lambda r: r[1]["quando"] if momento(r[1].get("quando")) else 0, reverse=True):
        nome = x.get("nome") if isinstance(x.get("nome"), str) else ""
        titolo = (post in qui and (titoli.get(nome) or {}).get("titolo")) or nome or "Video senza nome"
        m = x.get("m") if isinstance(x.get("m"), dict) else {}
        link = x.get("link") if isinstance(x.get("link"), str) and LINK.fullmatch(x.get("link")) else ""
        uscito = x.get("quando") if momento(x.get("quando")) else None
        mancano |= not m and bool(uscito) and time.time() - uscito > 2 * 86400
        corpo += (f'<tr><th scope="row">' + (f'<a href="{t(link)}" rel="noreferrer noopener" target="_blank">{t(titolo)}</a>' if link else t(titolo)) + (f"<br><small>uscito {pagine.quando(uscito)}</small>" if uscito else "") +
                  "</th>" + "".join(f"<td>{misura(m.get(k), u)}</td>" for k, _, u in MISURE) + "</tr>")
    guasto = d.get("guasto") if isinstance(d.get("guasto"), str) else ""
    r = f'<section id={R}><h2>{NOME}</h2>'
    if rotto:
        r += f"<p class='allarme'>I numeri di {NOME} salvati non si leggono: va guardato dal PC.</p>"
    if guasto:
        r += f"<p class='allarme'>{GUASTI_NUMERI.get(guasto, GUASTI_NUMERI['richiesta'])}</p>"
    r += f'<p class="nota">Solo i video mandati su {NOME} da qui: quelli caricati in altro modo non ci sono.</p>'
    if corpo:
        r += ('<div class="scorri"><table class="conti larga"><tr><th scope="col">Video</th>' + "".join(f'<th scope="col">{n}</th>' for _, n, _ in MISURE) + f"</tr>{corpo}</table></div>" +
              f'<p class="nota">Vengono da Buffer: arrivano circa un giorno dopo l\'uscita, si rileggono una volta al giorno e dopo 30 giorni restano fermi. «?» vuol dire non ancora arrivato; uno 0 può voler dire che {NOME} quel numero non l\'ha dato. Quanti seguono il profilo Buffer non lo dice.' +
              (f" Letti l'ultima volta {pagine.quando(d['letto'])}." if momento(d.get("letto")) else "") + "</p>")
        if mancano:
            r += '<p class="nota">C\'è un video uscito da più di due giorni senza numeri: conviene controllare che la chiave di Buffer abbia il permesso insightsRead.</p>'
    else:
        r += f"<p>Non c'è ancora nessun video uscito su {NOME} mandato da qui.</p>"
    if chiave and tiktok_usciti(fatti, 31):
        r += f'<p class="nota">{t(ferma)}</p>' if ferma else f'<form method="post" action="/lettura"><input type="hidden" name="gettone" value="{gettone}"><button class="piano" name="cosa" value="tiktok_numeri">Aggiorna i numeri di {NOME}</button></form>'
    return r + "</section>"


# ---- pagina del video
def attesi(e, q):
    """Dove deve ancora andare da solo questo video, dopo «Pubblica» o «Programma»: ["telegram", "tiktok", "instagram"]."""
    c = q.get("seguiti", {}).get(e["nome"] if e["tipo"] == "progetto" else e["chiave"]) or {}
    # dopo un errore su una rete di Buffer non si rimanda da solo (l'operaio lo rifiuta: prima si guarda), quindi non lo si promette
    return [x for x in c.get("anche", []) if x == "telegram" or x in ANCHE and not tiktok_dubbio(e, x)]


def dopo_uscita(e, q):
    """Per Buffer era troppo tardi: lo manda l'operaio quando il video e' uscito."""
    return R in attesi(e, q) and q["seguiti"].get(e["nome"], {}).get("dopo_ig" if IG else "dopo") is True


def frase(e, q, ai):
    """TikTok per le frasi di stato: ("si" | "altro" | "manca" | "no" = non c'entra, frase senza maiuscola ne' punto)."""
    v = e.get(R) or {}
    s = v.get("stato")
    if e["tipo"] != "progetto":
        return "no", ""
    if via_da_li(e, q):
        return "altro", f"lo sto togliendo dalla coda di {NOME}"
    if s == "pubblicato":
        return "si", f"è su {NOME}"
    if s == "programmato":
        return "altro", f"su {NOME} è in coda" + (f": esce {pagine.quando(v['quando'])}" if v.get("quando") else "")
    if s in ("in_corso", "invio", "errore", "perso", "rotto"):
        return "altro", {"in_corso": f"Buffer lo sta mandando su {NOME}", "invio": f"non si sa se è uscito su {NOME}", "errore": f"su {NOME} non è andata bene"}.get(s, f"non si sa com'è andata su {NOME}")
    if R in attesi(e, q):
        return "altro", f"{NOME} parte da solo"
    return ("manca", "") if e["verticale"] and chiave_di(ai or {}) else ("no", "")


def via_da_li(e, q):
    """Il proprietario l'ha tolto, e Buffer non ha ancora confermato."""
    return e["nome"] in q.get(f"{R}_no", ()) and (e[R] or {}).get("stato") in ("programmato", "invio")


def serve(e, ai):
    return e["tipo"] == "progetto" and (e[R] is not None or bool(chiave_di(ai)) and e["verticale"])


def perche_no(azione, e, q, ai):
    """Quello che la pagina sa in piu' di blocco(): collegamento, montatore, copia."""
    if azione == f"{R}_sblocca" or azione == f"{R}_annulla":
        return senza(ai) if senza(ai) == MANCA else None
    return senza(ai) or ("Il montaggio è spento: va riacceso dal PC." if not q["montaggio"] else None) or anteprima_tiktok(e, R)["no"]


def cambia(e, a):
    """Cosa cambia nella copia, rispetto al video che si vede qui."""
    v = [f"Tolta {'la scena' if len(a['tolte']) == 1 else 'le scene'} {', '.join(map(str, a['tolte']))}: su {NOME} non ci si iscrive al canale."] * bool(a["tolte"]) + ["Tolto il logo del canale."] * a["logo"]
    if x := a.get("restano"):
        v.append(f"{'La scena' if len(x) == 1 else 'Le scene'} {', '.join(map(str, x))} va com'è, con l'invito a iscriversi: è insieme ad altro.")
    return "".join(f"<li>{x}</li>" for x in (["Con le immagini e il testo di adesso, non quelli del video già su YouTube."] * bool(a.get("nuova")) + v or ["Il video è lo stesso."]) + [f"Con l'etichetta di {NOME} «generato con AI»."])


def anteprima(e):
    a = anteprima_tiktok(e, R)
    return "" if a["no"] else f"""<details class="quando"><summary>Cosa parte per {NOME}</summary><ul class="punti_">{cambia(e, a)}</ul><div class="foglio">{t(a["testo"])}</div></details>"""


def riga(e, q, ai, no):
    """«Invia a TikTok» in «A che punto è»: (stato, testo, c'e' il bottone), o None."""
    if not serve(e, ai) or not e["verticale"] and not e[R]:
        # orizzontale, col collegamento fatto: si dice perche' li' non va
        return ("no", f"Non va: {NOME} accetta solo video verticali.", False) if chiave_di(ai) and not e["verticale"] else None
    s = (e[R] or {}).get("stato")
    mie = [x for x in q["lavori"] if x["oggetto"] == e["chiave"] and x["azione"] == R]
    if mie:
        return ("ora", "", False) if any(x["stato"] == "in_corso" for x in mie) else ("coda", "In fila: parte appena finisce un altro lavoro.", False)
    if s == "pubblicato":
        return "fatto", "", False
    if via_da_li(e, q):
        return "ora", "Lo sto togliendo dalla coda.", False
    if s == "programmato":
        return "coda", f"In coda: esce {pagine.quando(e[R]['quando'])}." if e[R]["quando"] else "In coda.", False
    if s == "in_corso":
        return "ora", "Buffer lo sta mandando.", False
    if s in ("invio", "errore", "rotto", "perso"):
        return "fermo", f'<a href="#{R}">Guarda cosa fare</a>', False
    if R in attesi(e, q):
        return "dopo", "Parte da solo.", False
    copia = f" La copia per {NOME} è già pronta." if copia_tiktok_pronta(e) and not anteprima_tiktok(e, R)["no"] else ""
    if senza(ai) in VAI:
        return "dopo", pagine.vai(senza(ai)) + copia, False
    if not no[R] and not tiktok_dubbio(e, R):
        return "manca", "Lo decidi tu." + copia, True
    # gia' pubblico e non si puo': il motivo va detto qui
    return "dopo", pagine.vai(no[R]) if no[R] and e.get("vero", e["stato"]) == "pubblico" else "Lo decidi tu." + copia, False


def si_manda(e, no):
    """Il bottone TikTok in cima alla pagina: Short pubblico, mai mandato, e adesso si puo'."""
    return e["tipo"] == "progetto" and e["verticale"] and not no[R] and not tiktok_dubbio(e, R)


def manca(e, q, ai):
    """Nell'elenco: pubblico su YouTube e non ancora su TikTok. None = no; se no {"pronta": c'e' gia' la copia}."""
    if not chiave_di(ai) or e["tipo"] != "progetto" or e.get("vero", e["stato"]) != "pubblico" or R in attesi(e, q) or blocco(R, e):
        return None
    if any(x["oggetto"] == e["chiave"] and x["azione"] == R for x in q["lavori"]):
        return None
    return {"pronta": copia_tiktok_pronta(e) and not anteprima_tiktok(e, R)["no"]}


def gemello(e, tutti, q):
    """Un altro video con lo stesso titolo e' gia' andato su TikTok, o sta per andarci."""
    nome = lambda x: " ".join(x["titolo"].split()).casefold()
    return any(x["chiave"] != e["chiave"] and nome(x) == nome(e) and ((x[R] or {}).get("stato") in ("programmato", "in_corso", "pubblicato", "invio")
               or R in attesi(x, q) or any(v["oggetto"] == x["chiave"] and v["azione"] == R for v in q["lavori"])) for x in tutti.values())


def da_guardare(e):
    """In cima alla pagina, finche' qualcuno non dice com'e' andata: senza, il riquadro in fondo non lo vede nessuno."""
    s = (e[R] or {}).get("stato")
    if s == "invio":
        return f'<p class="allarme">Non si sa se l\'ultimo invio a {NOME} è uscito. <a href="#{R}">Dimmi se c\'è o no</a></p>'
    return f'<p class="allarme">Su {NOME} non è andata bene. <a href="#{R}">Guarda perché</a></p>' if s == "errore" else ""


def modulo(azione, e, gettone, testo="", classe="piano", altro=""):
    return f"""<form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}"><input type="hidden" name="azione" value="{azione}">{altro}
<button class="{classe}">{testo or AZIONI[azione][0]}</button></form>"""


def riquadro(e, q, ai, no, gettone, esce=None):
    if not serve(e, ai):
        return ""
    v = e[R] or {"stato": None, "testo": "", "link": "", "quando": None, "canale": ""}
    s, link = v["stato"], f' <a href="{t(v["link"])}" rel="noreferrer noopener" target="_blank">Apri su {NOME}</a>' if v["link"] else ""
    su = f" su {t(v['canale'])}" if v["canale"] else ""
    li = lambda testo, bottoni="": f"<li><p>{testo}</p>{bottoni}</li>"
    puo, sotto, ora = lambda a, testo="": "" if no[a] else modulo(a, e, gettone, testo), "", False
    detto = f" {t(v['testo'])}" if v["testo"] else ""
    mie = [x for x in q["lavori"] if x["oggetto"] == e["chiave"] and x["azione"] == R]
    if mie:
        r = li("Ci sto lavorando: a che punto sono è scritto in cima.") if any(x["stato"] == "in_corso" for x in mie) else li("In fila: parte appena finisce un altro lavoro.", pagine.fermare(mie[0], q, gettone))
    elif s == "programmato" and via_da_li(e, q):
        r = li(f"<b>Lo sto togliendo dalla coda.</b> Buffer non ha ancora confermato: ci riprovo da solo." + (f" Se non ci riesco, esce {pagine.quando(v['quando'])}: puoi toglierlo anche dal sito di <a href='https://publish.buffer.com' rel='noreferrer noopener' target='_blank'>Buffer</a>." if v["quando"] else ""), puo(f"{R}_annulla", "Riprova adesso"))
    elif s == "programmato":
        r = li(f"<b>In coda{su}.</b> Esce {pagine.quando(v['quando']) if v['quando'] else 'da solo'} (ora italiana), anche a PC spento." + ("" if not no[f"{R}_annulla"] else f" {pagine.vai(no[f'{R}_annulla'])}"), puo(f"{R}_annulla"))
        sotto = "Per un'altra ora cambia la data del video, o annulla e rimandalo."
    elif s == "in_corso":
        r = li(f"<b>Buffer lo sta mandando{su}.</b> Com'è finita lo guardo da solo.{detto}{link}")
    elif s == "pubblicato":
        r = li(f"<b>È su {NOME}{su}.</b>{link}{detto}")
        sotto = f"Da qui non si può togliere: si fa sul sito di {NOME}, dal tuo profilo."
    elif s == "invio":
        r = li(f"<b>Non si sa se è uscito.</b>{detto} Da solo non lo rimando, per non averne due copie. Guarda sul tuo profilo {NOME} e in <a href='https://publish.buffer.com' rel='noreferrer noopener' target='_blank'>Buffer</a>, poi dimmi com'è." + (" Intanto lo cerco anch'io: se è in coda lo tolgo, come hai chiesto." if via_da_li(e, q) else "")
               + (f" {pagine.vai(no[f'{R}_sblocca'])}" if no[f"{R}_sblocca"] else ""),
               "" if no[f"{R}_sblocca"] else '<div class="bottoni">' + modulo(f"{R}_sblocca", e, gettone, f"Sì, su {NOME} c'è", altro='<input type="hidden" name="come" value="presente">')
               + modulo(f"{R}_sblocca", e, gettone, "No, non c'è", altro='<input type="hidden" name="come" value="assente">') + "</div>")
    elif s in ("rotto", "perso"):
        r = li(t(FERMO[R][s]))
    elif R in attesi(e, q):
        r = li("Parte da solo, appena il video è pubblico: serve il PC acceso." if dopo_uscita(e, q) else "Parte da solo, appena il video è pubblicato o programmato su YouTube.")
    else:
        prima = f"<b>Non è uscito.</b>{detto} " if tiktok_dubbio(e, R) else "Tolto dalla coda: non è uscito. " if s == "annullato" else ""
        manca = senza(ai)                                # si dice subito, anche se il video e' ancora privato
        if manca or no[R]:
            r = li(prima + (pagine.vai(manca) if manca else f"Lo Short può uscire anche su {NOME}: te lo chiedo quando tocchi «Pubblica» o «Programma»." if no[R] == "Prima va reso pubblico." and not anteprima_tiktok(e, R)["no"] else pagine.vai(no[R])))
        else:
            r = li(prima + (f"Va in coda per la stessa ora di YouTube, {pagine.quando(esce)}." if esce and e.get("vero", e["stato"]) == "privato" else f"Manda questo Short su {NOME}, da solo. Prima ti chiedo conferma."), puo(R, "Riprova" if tiktok_dubbio(e, R) else ""))
            ora = e.get("vero", e["stato"]) == "pubblico"
        r += f"<li class='largo'>{x}</li>" if (x := anteprima(e)) and not manca else ""
    dopo = f'<details class="quando"><summary>A un\'altra ora</summary>{pagine.scegli_data(e, gettone, "Giorno e ora", R)}</details>' if ora else f'<p class="nota">{sotto}</p>' if sotto else ""
    return f'<section class="togliere" id={R}><h2>{NOME}</h2><ul>{r}</ul>{dopo}</section>'


# ---- conferma
def vanno(a, e, q, ai, data=None):
    """Dove altro puo' andare con la stessa conferma: {telegram: None o perche' no, tiktok: ...}. {} se TikTok non e' collegato: allora «Pubblica» resta solo YouTube."""
    if a not in ("pubblica", "programma") or a == "programma" and not data or e["tipo"] != "progetto" or not chiave_di(ai):
        return {}
    x = e | {"stato": "pubblico", "vero": "pubblico"}
    r = {} if e["telegram"] else {"telegram": blocco("telegram", x) or q["senza_telegram"]}
    v = e[R] or {}
    if v.get("stato") in ("pubblicato", "in_corso"):
        return r
    no = blocco(R, x | ({R: None} if v.get("stato") == "programmato" else {})) or ("L'ultima volta non è andata bene: si rimanda dalla pagina del video, dopo aver guardato." if tiktok_dubbio(e, R) else None)
    return r | {R: no or perche_no(R, e, q, ai)}


def su_quale(ai):
    """Il canale scritto nella conferma viaggia con lei: se intanto cambia, non si manda."""
    mio = canali(ai)[1]
    return f'<input type="hidden" name="{CAMPO}" value="{mio["id"]}">' if mio else ""


def spunte(v, a, e, ai, canale, data=None, altra=None):
    """«Dove va», nella conferma. `altra`: la pagina dell'altra rete di Buffer (instagram_pagina)."""
    if not v:
        return ""
    dopo = a == "programma"
    voce = _voce(v)
    reti = [m for m in (sys.modules[__name__], altra) if m]
    return f"""<fieldset class="dove"><legend>Dove va</legend><p><b>YouTube</b><small>{"A quell'ora" if dopo else "Subito"}.</small></p>{
        voce("telegram", "Telegram", ("Il post parte da qui quando il video è uscito: a quell'ora serve il PC acceso" if dopo else "Il post parte appena il video è pubblico") + (f", nel canale {t(canale)}." if canale else "."))}{
        "".join(m.spunta(v, a, ai, data) for m in reti)}</fieldset>{"".join(m.dopo_spunta(v, e, ai) for m in reti)}"""


def _voce(v):
    return lambda x, nome, testo: (f'<p class="nota"><b>{nome}:</b> {pagine.vai(v[x])}</p>' if v[x] else
                                   f'<label class="casella"><input type="checkbox" name="su_{x}" value="si" checked> <span><b>{nome}</b><small>{testo}</small></span></label>') if x in v else ""


def spunta(v, a, ai, data=None):
    if R not in v:
        return ""
    dopo, mio = a == "programma", canali(ai)[1]
    poco = dopo and (istante(data) or 0) < time.time() + 3600      # Buffer vuole 5 minuti, e prima ci sono la fila, la copia e l'invio
    return _voce(v)(R, NOME, f"Su {t(mio['nome']) if mio else NOME}. Manca poco: alla stessa ora se Buffer fa in tempo, se no appena il video è uscito, e allora serve il PC acceso." if poco else ("Alla stessa ora, anche a PC spento" if dopo else "Parte appena il video è pubblico") + (f", su {t(mio['nome'])}." if mio else "."))


def dopo_spunta(v, e, ai):
    return "" if v.get(R, "no") else su_quale(ai) + anteprima(e)


def in_conferma(a, e, data, ai):
    """(domanda, testo, bottone) della conferma di «Manda su TikTok»."""
    mio = canali(ai)[1]
    su = f" su {t(mio['nome'])}" if mio else ""
    x = istante(data) if data else None
    return (f"Mandare questo Short su {NOME}?", f"Va in coda ed esce {pagine.quando(x)} (ora italiana){su}, anche a PC spento. Fino ad allora si può annullare." if x else f"Lo vedono tutti{su}, appena Buffer l'ha mandato: di solito pochi minuti. Poi si toglie solo dal sito di {NOME}.",
            "Sì, metti in coda" if x else "Sì, manda")


def resta(a, e, data=None, dove=None):
    """Nella conferma di chi toglie, pubblica o cambia data: cosa succede su TikTok."""
    s = (e.get(R) or {}).get("stato")
    if s == "programmato" and (a == "pubblica" or a == "programma" and data):      # l'operaio toglie quello con l'ora di prima
        coda = f"È già in coda per {NOME}" + (f": esce {pagine.quando(e[R]['quando'])}" if e[R].get("quando") else "")
        if (dove or {}).get(R, "no") is None:
            return f"<p>{coda}. Se togli la spunta a {NOME} lo tolgo dalla coda, e lì non esce.</p>"
        return f'<div class="allarme"><p>{coda}. Con questa conferma lo tolgo dalla coda e adesso non lo posso rimandare: su {NOME} non esce.</p></div>'
    if a in ("via", "privato", "programma") and s == "programmato" and not data:
        return f"<p>È anche in coda per {NOME}: lo tolgo pure da lì. Se Buffer non risponde ci riprovo da solo.</p>"
    if a in ("via", "privato", "programma", "pubblica") and s == "invio" and e[R]["quando"]:
        return f'<div class="allarme"><p>Non si sa se è in coda per {NOME}. Lo cerco in Buffer: se c\'è lo tolgo, e su {NOME} non esce. Se è già uscito, si toglie solo dal sito di {NOME}.</p></div>'
    if a == "sostituisci" and e.get(f"{R}_vecchio") in ("programmato", "invio"):
        return f"<p>Il vecchio è anche in coda per {NOME}, o può esserci: lo tolgo pure da lì.</p>"
    if a in ("via", "privato") and s in ("pubblicato", "in_corso"):
        return f'<div class="allarme"><p>Su {NOME} resta: si toglie solo dal sito di {NOME}, dal tuo profilo.</p></div>'
    if a in ("via", "privato") and s == "invio":
        return f'<div class="allarme"><p>Non si sa se è anche su {NOME}: guarda sul tuo profilo. Da qui non si può togliere.</p></div>'
    return ""


NASCOSTE = {AZIONI[a][0] for a in SU[R]}
