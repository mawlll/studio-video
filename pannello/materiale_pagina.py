"""Le scene vuote e le foto o i video caricati a mano. Come per la musica (musica_pagina.py) qui un file si riceve e basta, a pezzi sul disco: lo apre il montatore (fotografo.py), che non ha rete
ne' segreti. La pagina guarda solo i primi byte, per dire subito quando un file non va."""
import asyncio, hmac, os, re, secrets, shutil, time
from html import escape as t
from comune import FOTO_CLIP, FOTO_PESO, FOTO_SECONDI, HEIC, MATERIALE, STRANI

NON_SI_APRE = "l'immagine scelta non si apre, nel video montato è rimasta la grafica"
INSIEME, IN_ATTESA, LIBERO, FERMO, TUTTO, FRESCO = 2, 10, 3 << 30, 30, 1800, 60      # come per la musica
in_carico = []
ACCETTA = "image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm"      # senza heic: cosi' l'iPhone le manda gia' in jpeg
FORMATI = (f"Foto jpg, png, webp; video mp4, mov, webm. Fino a {FOTO_PESO >> 20} MB. Di un video uso al massimo {FOTO_CLIP} secondi, dall'inizio e senza il suo audio (fino a {FOTO_SECONDI // 60} minuti). "
           "Posizione e altri dati nascosti li tolgo. Usa solo cose tue, o che puoi usare.")


def strano(b):
    """Perche' questi primi byte non vanno, o None. Il controllo vero e' in fotografo.py."""
    if b[4:8] == b"ftyp" and b[8:12] in HEIC:
        return "È una foto HEIC, che qui non so aprire. Salvala come JPEG, o fanne uno screenshot."
    if b[:3] == b"\xff\xd8\xff" or b[:8] == b"\x89PNG\r\n\x1a\n" or b[:4] == b"RIFF" and b[8:12] == b"WEBP" or b[4:8] in (b"ftyp", b"moov", b"wide", b"mdat", b"free", b"skip") or b[:4] == b"\x1a\x45\xdf\xa3":
        return None
    return "Non è una foto né un video che so leggere: vanno bene jpg, png, webp, mp4, mov, webm."


def spazza(attesi):
    """Via i file arrivati che nessuno aspetta piu': la loro richiesta e' finita, male, senza che il montatore li abbia aperti. Se no dieci cosi' bloccavano i caricamenti per un giorno.
    `attesi` = id ancora in fila o al lavoro; quelli arrivati da meno di un minuto si lasciano, la loro richiesta puo' stare per partire."""
    for x in os.scandir(MATERIALE):
        i = x.name.removesuffix(".file")
        if i != x.name and i not in attesi and i not in in_carico and x.is_file(follow_symlinks=False) and time.time() - x.stat(follow_symlinks=False).st_mtime > FRESCO:
            os.unlink(x.path)


async def carica(h, gettone, receive, pronto, attesi=None):
    """Chiamata da Cancello, con la sessione e l'origine gia' controllate. `pronto(progetto, scena, id)`: senza id dice se si puo' (testo o None), con l'id mette in fila.
    `attesi()` = gli id dei file che servono ancora, o None se non si sa."""
    from starlette.responses import JSONResponse         # qui: chi importa solo i testi (l'operaio, nelle prove) non ce l'ha

    def no(testo, stato=409):
        return JSONResponse({"ok": False, "testo": testo}, stato)
    uno = lambda k: h.get(k, [""])[0]
    if not hmac.compare_digest(uno("x-gettone").encode("utf-8", "replace"), gettone.encode()):
        return no("Pagina vecchia: ricaricala e riprova.", 403)
    n, progetto, scena = uno("content-length"), uno("x-progetto"), uno("x-scena")
    if not re.fullmatch(r"[1-9]\d{0,9}", n) or int(n) > FOTO_PESO or uno("content-type") != "application/octet-stream":
        return no(f"File vuoto, o più grande di {FOTO_PESO >> 20} MB.", 413)
    if not re.fullmatch(r"[1-9]\d{0,2}", scena):
        return no("Questa scena non c'è.", 404)
    if perche := await asyncio.to_thread(pronto, progetto, int(scena), None):
        return no(perche)
    if not MATERIALE.is_dir():
        return no("Manca la cartella per le foto: sul PC rilancia il programma di avvio.")
    try:
        if attesi and (servono := await asyncio.to_thread(attesi)) is not None:
            await asyncio.to_thread(spazza, servono)
    except OSError:
        pass                                             # lo rifa' il prossimo caricamento
    if len(in_carico) >= INSIEME:
        return no("Ne sto già ricevendo altri: riprova fra poco.", 429)
    if len(os.listdir(MATERIALE)) >= IN_ATTESA:
        return no(f"Ce ne sono già {IN_ATTESA} arrivati e ancora da preparare: riprova quando sono finiti.", 429)
    if shutil.disk_usage(MATERIALE).free - int(n) < LIBERO:
        return no("Manca spazio sul disco del PC.")
    i, avuti, testa = f"{time.time_ns():019d}-{secrets.token_hex(8)}", 0, b""
    parte, intero = MATERIALE / f"{i}.part", MATERIALE / f"{i}.file"
    in_carico.append(i)
    try:
        async with asyncio.timeout(TUTTO):
            with os.fdopen(os.open(parte, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600), "wb") as f:
                guardato = False
                while True:
                    m = await asyncio.wait_for(receive(), FERMO)
                    b = m.get("body", b"")
                    avuti += len(b)
                    if m["type"] == "http.disconnect" or avuti > int(n):
                        return no("Il caricamento si è interrotto.", 400)
                    if not guardato:
                        testa += b[:16]
                        if len(testa) >= 12 or not m.get("more_body"):
                            guardato = True
                            if perche := strano(testa):
                                return no(perche, 415)
                    f.write(b)
                    if not m.get("more_body"):
                        break
        if avuti != int(n):
            return no("Il caricamento si è interrotto.", 400)
        parte.replace(intero)
        if perche := await asyncio.to_thread(pronto, progetto, int(scena), i):
            intero.unlink(missing_ok=True)
            return no(perche)
        return JSONResponse({"ok": True, "testo": "Arrivato: lo preparo e lo metto nella scena."})
    except TimeoutError:
        return no("Troppo lento: riprova con una rete migliore.", 408)
    except OSError:
        return no("Non riesco a scrivere sul disco.", 500)
    finally:
        in_carico.remove(i)
        parte.unlink(missing_ok=True)


def modulo(e, gettone, testo, dentro, classe="piano"):
    return (f'<form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}">{dentro}'
            f'<button name="azione" value="immagini" class="{classe}">{testo}</button></form>')


def campo(e, scena, gettone, testo):
    """Il bottone per caricare: scelto il file, parte da solo. Lo muove materiale.js; senza JavaScript non si vede."""
    return (f'<div class="materiale" data-gettone="{gettone}" data-progetto="{e["chiave"]}" data-scena="{scena}" data-peso="{FOTO_PESO}"><label class="bottone piano">{testo}'
            f'<input type="file" accept="{ACCETTA}" aria-label="{testo}, scena {scena}"></label><progress max="100" value="0" aria-label="Caricamento" hidden></progress><p class="nota" role="status"></p></div>')


def vive(e, q):
    """{scena o None: richiesta} delle ricerche in fila o in corso per questo video."""
    return {x.get("scena"): x for x in q["lavori"] if x["oggetto"] == e["chiave"] and x["azione"] == "immagini"}


def attesa(v):
    return f'<p class="stato corso" role="status">{"Preparo quello che hai caricato" if v.get("materiale") else "Sto cercando, può volerci qualche minuto"}</p>'


def riquadro(e, scelte, no, q, gettone, vai):
    """«Attenzione, scena vuota», in cima alla pagina del video: per ogni scena senza immagine, le due strade. Niente se sono tutte piene."""
    su = bool(e["id"])
    if not e["vuote"]:
        if not e["da_rifare"]:
            return '<p class="nota" id="vuote">Tieni versioni diverse: su YouTube c\'è il video di prima. <a href="#rifai">Rifare questo video</a></p>' if e.get("diverse") else ""
        return """<section class="allarme vuote" id="vuote"><h2>Il video su YouTube è ancora quello di prima</h2><p>Hai cambiato le immagini dopo averlo caricato: lì non cambia niente da solo. Per metterle online serve una versione nuova:
<a href="#rifai">Rifare questo video</a>. Si porta dietro le immagini di qui; montala e caricala, poi nella sua pagina tocca «Sostituisci».</p>""" + (
            "" if any(x["oggetto"] == e["chiave"] for x in q["lavori"]) else f"""<p>Oppure lascia online quello: TikTok e Instagram, se ancora mancano, avranno le immagini di adesso.</p><form method="post" action="/azione"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="oggetto" value="{e["chiave"]}"><button name="azione" value="tieni" class="piano">Va bene così: tengo versioni diverse</button></form>""") + "</section>"
    una, corre, voci = len(e["vuote"]) == 1, vive(e, q), ""
    if None in corre:                                    # le sta gia' cercando tutte: niente allarme finche' non ha finito
        return f"""<section class="nota" id="vuote"><p class="stato corso" role="status">{"Una scena è ancora vuota" if una else f"{len(e['vuote'])} scene sono ancora vuote"}: sto cercando, può volerci qualche minuto. Se non trovo niente te lo dico qui.</p></section>"""
    for i, titolo in e["vuote"]:
        v = (scelte or {}).get(i) or {}
        perche = NON_SI_APRE if v and i in e["rotte"] else STRANI.sub(" ", v["perche"])[:200] if isinstance(v.get("perche"), str) else ""
        x = corre.get(i)
        leve = attesa(x) if x else "" if no else (f'<div class="bottoni">{modulo(e, gettone, "Riempi automaticamente", f"""<input type="hidden" name="scena" value="{i}">""", "")}{campo(e, i, gettone, "Riempi manualmente")}</div>')
        voci += f'<li><h3>Scena {i}{": " + t(titolo[:80]) if titolo else ""}</h3>{f"<p>Finora: {t(perche)}.</p>" if perche else ""}{leve}</li>'
    tutte = "" if una or no or corre else modulo(e, gettone, f"Riempi automaticamente tutte e {len(e['vuote'])}", '<input type="hidden" name="vuote" value="tutte">', "")
    dopo = ("È già su YouTube: riempire qui non cambia il video online. Dopo ti dico come mettere la versione nuova al posto di quella." if su else
            "Appena sono piene, «Fai tutto» riparte da solo da dove era." if q["catene"].get(e["chiave"], {}).get("attende") == "vuote" else "Finché resta così non monto e non carico da solo.")
    return f"""<section class="allarme vuote" id="vuote"><h2>{"Attenzione, scena vuota" if una else f"Attenzione, {len(e['vuote'])} scene vuote"}</h2>
<p>{"Dietro questa scena" if una else "Dietro queste scene"} non c'è né una foto né un video. «Riempi automaticamente» cerca di nuovo; con «Riempi manualmente» carichi tu una foto o un video. {dopo}</p>
{f"<p>{vai(no)}</p>" if no and not corre else ""}<ul>{voci}</ul>{tutte}{"" if no else f'<p class="nota">{FORMATI}</p><noscript><p class="nota">Per caricare un file serve JavaScript. «Riempi automaticamente» funziona anche senza.</p></noscript>'}</section>"""
