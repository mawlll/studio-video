"""Salva un testo scritto nella dashboard come progetti/<nome>/video.json. Lo lancia l'operaio, una riga JSON in uscita come ai.py.

  python bozza.py < {"nome", "video", "base"?, "sopra"?, "invito"?, "da"?, "impronta"?}
      video   titolo, descrizione, tag, lingua, formato, scene: solo testi; titolo_video: si' o no; musica: solo della libreria, "" = nessuna. Niente percorsi, niente stili: quelli restano del progetto di partenza
      base    progetto da cui si parte: senza «da», scene uguali per numero e tipo, cambiano solo i testi
      da      una voce per scena: il suo numero nella base (0 se non c'e' base), null = aggiunta a mano. Le scene tolte non ci sono; le immagini seguono la loro scena
      impronta  del copione di base quando si e' aperto il foglio: se e' cambiato, «da» non vale piu'
      sopra   true = l'utente ha confermato di sostituire «nome»; il file di prima resta accanto, con data e ora nel nome
      invito  true = se in fondo manca «iscriviti e metti mi piace», si aggiunge una scena; false = video senza; assente = non si tocca niente

Mai i file del progetto (riprese, musica): qui non si aprono, li controlla il montaggio, che non ha rete ne' segreti."""
import hashlib, json, os, re, shutil, sys
from datetime import datetime
from zoneinfo import ZoneInfo
import ai, progetto, sfondi

TESTATA = {"titolo", "descrizione", "tag", "lingua", "formato", "scene", "titolo_video", "musica", "volume_musica", "tema"}
SCENE = {"titolo": ("titolo", "sotto", "voce", "cerca", "cerca_it"), "elenco": ("titolo", "punti", "voce", "cerca", "cerca_it"), "codice": ("titolo", "codice", "voce"),
         "clip": ("scritta", "voce"), "immagine": ("scritta", "voce"), "battuta": ("voce",)}
NUOVE = ("titolo", "elenco", "codice")


class Fermo(Exception):
    """tipo: dati, esiste, youtube, file."""
    def __init__(self, tipo, testo):
        self.tipo = tipo
        super().__init__(testo)


def _file(d):
    """Il progetto usa file suoi? Allora il testo da solo in un'altra cartella non si monterebbe."""
    m = d.get("musica")
    return bool(m and not progetto.LIBRERIA.fullmatch(str(m))) or any(d.get(k) for k in ("sopra", "stile")) or bool((d.get("miniatura") or {}).get("file")) or any(
        s.get(k) for s in d["scene"] for k in ("file", "figura", "audio"))


def impronta(scene):
    """Come pannello/scrivi.py."""
    x = [[s.get(k) for k in ("tipo", "titolo", "scritta", "sotto", "punti", "voce")] for s in scene]
    return hashlib.sha256(json.dumps(x, ensure_ascii=False).encode("utf-8", "replace")).hexdigest()[:16]


def unisci(base, v, da=None, segno=None):
    """(video.json nuovo, avvisi). Con `da` le scene nuove sono quelle senza numero."""
    if not isinstance(v, dict) or set(v) - TESTATA or not isinstance(v.get("scene"), list) or not 1 <= len(v["scene"]) <= 200:
        raise Fermo("dati", "Testo non valido: ricaricare la pagina.")
    if any(not isinstance(s, dict) or not isinstance(s.get("tipo"), str) or s["tipo"] not in SCENE or set(s) - {"tipo", *SCENE[s["tipo"]]} for s in v["scene"]):
        raise Fermo("dati", "Scene non valide: ricaricare la pagina.")
    if da is not None and (not isinstance(da, list) or len(da) != len(v["scene"]) or any(o is not None and type(o) is not int for o in da)):
        raise Fermo("dati", "Scene non valide: ricaricare la pagina.")
    cambiato = Fermo("dati", "Il progetto di partenza è cambiato nel frattempo: riaprirlo da «Scrivi».")
    if base is None:
        if any(s["tipo"] not in NUOVE for s in v["scene"]):
            raise Fermo("dati", "Un progetto nuovo da qui ha solo scene di testo.")
        d = {"scene": [{} for _ in v["scene"]]}
    else:
        d = json.loads(json.dumps(base))
        if v.get("formato") not in (None, d.get("formato")) or segno and segno != impronta(d["scene"]):
            raise cambiato
        if da is not None:
            vecchi = [o for o in da if o is not None]
            if any(not 1 <= o <= len(d["scene"]) for o in vecchi) or vecchi != sorted(set(vecchi)):
                raise cambiato
            if any(o is None and (s["tipo"] not in ("titolo", "elenco") or d.get("sopra")) for s, o in zip(v["scene"], da)):
                raise Fermo("dati", "A questo video si possono aggiungere solo scene con titolo o elenco.")
            d["scene"] = [d["scene"][o - 1] if o else {"tipo": s["tipo"]} for s, o in zip(v["scene"], da)]
        if [s["tipo"] for s in v["scene"]] != [s.get("tipo") for s in d["scene"]]:
            raise cambiato
    if v.get("musica") and not (isinstance(v["musica"], str) and progetto.LIBRERIA.fullmatch(v["musica"])):
        raise Fermo("dati", "Musica non valida: ricaricare la pagina.")
    if "musica" in v and (d.get("sopra") or d.get("musica") and not progetto.LIBRERIA.fullmatch(str(d["musica"]))):
        raise Fermo("dati", "Questo video ha già il suo audio: la musica da qui non si mette.")
    if v.get("volume_musica") is not None and not (type(v["volume_musica"]) in (int, float) and 0 <= v["volume_musica"] <= 2):      # nan e infinito non passano il confronto
        raise Fermo("dati", "Volume della musica non valido: ricaricare la pagina.")
    avvisi = []
    for k in TESTATA - {"scene"}:
        if v.get(k) is not None:
            d[k] = v[k]
    if v.get("tema") == "":                              # «nessuno», scelto apposta
        d.pop("tema", None)
    if v.get("musica") == "":
        d.pop("musica", None); d.pop("volume_musica", None)
    for i, (s, n) in enumerate(zip(d["scene"], v["scene"]), 1):
        prima = s.get("voce")
        s["tipo"] = n["tipo"]
        for k in SCENE[n["tipo"]]:
            if n.get(k):
                s[k] = n[k]
            else:
                s.pop(k, None)
        if s.get("audio") and s.get("voce") != prima:
            avvisi.append(f"Scena {i}: usa una voce registrata, il testo nuovo cambia solo i sottotitoli.")
        if "quando" in s:                                # parole della voce a cui si accende ogni punto
            w, voce = s["quando"], s.get("voce", "").strip()
            pos = [voce.find(x) for x in w] if isinstance(w, list) and all(isinstance(x, str) for x in w) else [-1]
            if -1 in pos or pos != sorted(set(pos)) or len(w) != len(s.get("punti", [])):
                del s["quando"]
                avvisi.append(f"Scena {i}: i punti non si accendono più a tempo con la voce, perché le parole sono cambiate.")
    if da is not None:
        parla = any((s.get("voce") or "").strip() for s, o in zip(d["scene"], da) if o is not None)
        for i, (s, o) in enumerate(zip(d["scene"], da), 1):
            if o is None and (not s.get("titolo") or s["tipo"] == "elenco" and not s.get("punti") or parla and not s.get("voce")):
                raise Fermo("dati", f"La scena {i} è nuova ma è incompleta: servono titolo{', punti' if s['tipo'] == 'elenco' else ''}{' e voce' if parla else ''}.")
    return d, avvisi


def _controlla(d):
    """Le regole di progetto.py sui testi, senza toccare i file."""
    finto = {k: x for k, x in d.items() if k not in ("musica", "sopra", "stile", "miniatura", "volume_originale", "fermo")}
    finto["scene"] = [{k: x for k, x in s.items() if k not in ("figura", "audio")} if s["tipo"] in NUOVE else
                      {"tipo": "titolo", "titolo": s.get("scritta") or "x", "voce": s.get("voce", "")} for s in d["scene"]]
    if difetti := ai._controlla(finto):
        raise Fermo("dati", "Non si può salvare così: " + difetti[0])


def _su_tiktok(u, nome, rete="tiktok"):
    """Il segno di app/tiktok.py c'e' e l'invio non e' finito male. Registro illeggibile: come se ci fosse."""
    if not os.path.lexists(u / f"{rete}_mandato.json"):
        return False
    try:
        return json.loads((progetto.USCITE / f"{rete}_fatti.json").read_text("utf-8"))[nome]["stato"] not in ("carico", "errore", "annullato")
    except (OSError, ValueError, KeyError, TypeError):
        return True


def _rinnova(s, d, lingua):
    """Il testo fisso dell'invito, messo dal programma, col titolo di adesso e nella lingua di adesso. True = era rimasto indietro. Un testo scritto da una persona o dall'AI non si tocca."""
    di, (lunga, breve, scritta, sotto), prima = ai._argomento(d), ai.testi_invito(lingua), dict(s)
    for l, b, t, u in ai.INVITI.values():
        uguale = lambda modello, x: re.fullmatch(re.escape(modello).replace(re.escape("{}"), "(.+)"), x or "", re.S)
        for q in range(3):
            if uguale(l[q], s.get("voce")):
                s["voce"] = lunga[q].format(di) if di else breve[q]
            if s.get("titolo") == t[q]:
                s["titolo"] = scritta[q]
        if uguale(u, s.get("sotto")):
            s["sotto"] = sotto.format(di) if di else ""
    return s != prima


def finale(d, invito, casa, prima=None, nuove=()):
    """La casella «Invito finale» della pagina. Avvisi da mostrare; mai una modifica che non si dica. prima = il progetto di partenza; nuove = id() delle scene aggiunte a mano."""
    scene, lingua = d["scene"], d.get("lingua") or "it"
    if type(invito) is not bool or d.get("sopra") or any(s.get("audio") for s in scene):      # il video ha gia' il suo audio: niente voce sopra
        return []
    if not invito:
        d["invito"] = False                              # si ricorda: la casella resta spenta anche la prossima volta
        u, avvisi = scene[-1], []
        if len(scene) > 1 and ai.solo_invito(u, d):
            scene.pop()
            avvisi = [f"Invito finale spento: ho tolto l'ultima scena, che era solo quello. Diceva: «{u.get('voce') or ai.scritto(u)}»"]
        if restano := [str(i) for i, s in enumerate(scene, 1) if any(ai.invita(s))]:
            avvisi.append(f"La casella «Invito finale» è spenta, ma {'nella scena' if len(restano) == 1 else 'nelle scene'} {', '.join(restano)} si invita ancora a iscriversi o a mettere mi piace. Tolgo da solo soltanto un'ultima scena che dice quello e basta: se non lo vuoi, cancella tu la frase.")
        return avvisi
    d.pop("invito", None)
    if not any((s.get("voce") or "").strip() for s in scene):
        return ["Questo video non ha voce: l'invito finale non l'ho aggiunto."]
    dura = lambda: sum(len((s.get("voce") or "").split()) for s in scene) / ai.AL_SECONDO
    c = next((i for i in range(len(scene), max(0, len(scene) - 2), -1) if any(ai.invito_di(scene[i - 1], lingua))), None)
    if not c and nuove:                                  # dopo l'invito solo scene aggiunte a mano, anche piu' d'una: mai un secondo invito
        i = next((i for i in range(len(scene), 0, -1) if id(scene[i - 1]) not in nuove), 0)
        c = i if i and any(ai.invito_di(scene[i - 1], lingua)) else None
    if c:
        s, avvisi = scene[c - 1], []
        di, era = ai._argomento(d), ai._argomento(prima or {})
        if ai.testi_invito(lingua) and _rinnova(s, d, lingua):
            if d.get("formato") == "short" and dura() > 180:
                s["voce"] = ai.testi_invito(lingua)[1][0]
            avvisi.append(f"L'invito finale c'era già, nella scena {c}, ma col titolo o la lingua di prima: l'ho aggiornato. Adesso dice: «{s.get('voce') or ''}»")
        else:
            solo = {(True, False): " Chiede solo di iscriversi: se vuoi anche il mi piace, scrivilo lì.", (False, True): " Chiede solo il mi piace: se vuoi anche l'iscrizione, scrivila lì."}.get(ai.invito_di(s, lingua), "")
            avvisi.append(f"L'invito finale c'era già, nella scena {c}: l'ho lasciato com'è.{solo}")
        detto = f"{s.get('voce') or ''} {ai.scritto(s)}"
        citati = [x for x in re.findall(r"(?:v[ií]d[eé]o|piaciuto|enjoy|gustado|gefallen)\s*[«“„]\s*([^»”“]+?)\s*[»”“]", detto, re.I) + ([era] if era and era in detto else []) if di and x.lower() not in (di.lower(), str(d.get("titolo")).lower()) and x.lower() not in di.lower()]
        if citati:
            avvisi.append(f"Attenzione: l'invito nomina «{citati[0]}», ma adesso il titolo è «{d.get('titolo')}». Correggilo nella scena {c}.")
        if c < len(scene):                               # dopo l'invito ce n'e' un'altra: il video non chiude piu' con quello
            if (prima is None or all(id(x) in nuove for x in scene[c:])) and ai.solo_invito(s, d):      # le immagini seguono la loro scena (salva)
                scene.append(scene.pop(c - 1))
                avvisi.append(f"Dopo l'invito c'era un'altra scena: l'ho spostato in fondo, adesso è la scena {len(scene)}.")
            else:
                avvisi.append(f"L'invito non è più in fondo: dopo c'è la scena {len(scene)}. Per chiudere con l'invito, scambia i testi delle scene {c} e {len(scene)}.")
        return avvisi
    if not ai.testi_invito(lingua):
        return ["In questa lingua non so scrivere l'invito finale: se manca, aggiungilo tu nell'ultima scena."]
    durava = dura()
    ai.chiudi(scene, lingua, d, corto=d.get("formato") == "short")
    if d.get("formato") == "short" and durava <= 180 < dura():
        raise Fermo("dati", "Con l'invito finale lo Short passa i 3 minuti, e YouTube non lo tratta più come Short: accorcia una scena, o spegni «Invito finale».")
    if not any(scene[-1].get(k) for k in ("cerca", "cerca_it")) and sfondi.attivo(casa, d):      # niente parole da copiare: l'argomento del video, mai «iscriviti»
        if x := sfondi.elenco((d.get("tag") or [""])[0]) or sfondi.elenco(" ".join(sfondi.parole(d.get("titolo") or "")[:3])):
            scene[-1]["cerca" if lingua.startswith("en") else "cerca_it"] = x[0]
    return [f"Ho aggiunto l'invito finale, scena {len(scene)}: «{scene[-1]['voce']}» Per cambiarla tocca «Continua a correggere»."]


def _spostate(scelte, vecchio, d, da):
    """({scena: scelta} rinumerate, avvisi). da = per ogni scena di adesso il suo numero di prima, o None. La scelta resta con la sua scena, mai con chi ne prende il posto."""
    nuovo = {o: i for i, o in enumerate(da, 1) if o}
    r, perse = {}, []
    for o, v in scelte.items():
        if o not in nuovo:
            if v.get("fonte") == sfondi.MIO and not v.get("ripetuta"):
                perse.append(o)
            continue
        i, v = nuovo[o], dict(v)
        if j := v.pop("ripetuta", None):
            if j in nuovo:
                v["ripetuta"] = nuovo[j]
            elif v.get("fonte") == sfondi.MIO:          # una copia messa dal programma di una foto tolta: la scena si riempie da capo
                continue
        s, z = vecchio["scene"][o - 1], d["scene"][i - 1]
        # le parole ricavate dal testo cambiano anche se cambiano le ALTRE scene: a questa non e' successo niente
        if all(s.get(k) == z.get(k) for k in ("titolo", "sotto", "punti", "voce", "cerca", "cerca_it")):
            if v.get("chiave") == sfondi.chiave(vecchio, s):
                v["chiave"] = sfondi.chiave(d, z)
        elif v.get("fonte") == sfondi.MIO:
            v |= {"confermare": True, "chiave": sfondi.chiave(d, z), "detta": sfondi.detta(z)}
        r[i] = v
    return r, [f"La foto o il video che avevi caricato per la scena {', '.join(map(str, perse))} (tolta) non è più nel video: il file resta sul PC."] if perse else []


def _rinumera(casa, vecchio, d, da):
    """Lo stesso progetto con le scene spostate: immagini/fonti.json va riscritto, se no scivolano sulla scena accanto. Se non si riesce si toglie: si cercano da capo."""
    dove = casa / sfondi.CARTELLA
    f, t = dove / sfondi.ARCHIVIO, dove / f".{os.getpid()}.part"
    if dove.is_symlink() or f.is_symlink() or not f.is_file():
        return []
    try:
        prima = sfondi.leggi(casa)
        scelte, avvisi = _spostate(prima, vecchio, d, da)
        if scelte == prima:
            return avvisi
        try:
            altro = json.loads(f.read_text("utf-8")).get("scartate")
        except (ValueError, AttributeError, RecursionError):
            altro = None
        t.write_text(json.dumps({"versione": 1, "scritto": datetime.now().astimezone().isoformat(timespec="seconds"), "scene": {str(i): v for i, v in sorted(scelte.items())},
                                 "scartate": altro if isinstance(altro, list) else []}, ensure_ascii=False, indent=1), "utf-8")
        t.replace(f)
        return avvisi
    except OSError:
        try:
            f.unlink(missing_ok=True)
        except OSError:
            return ["Attenzione: le immagini non si sono potute spostare insieme alle scene. Controllale una per una."]
        return ["Le immagini non si sono potute spostare insieme alle scene: vanno cercate di nuovo."]
    finally:
        t.unlink(missing_ok=True)


def _porta_immagini(da, a, sposta=None):
    """Una versione nuova parte con le immagini gia' scelte, comprese quelle caricate a mano: senza, il materiale di chi fa il video resterebbe nel progetto vecchio. Il passo delle immagini
    riguarda solo le scene cambiate. Se non riesce non e' un guaio: si cercano da capo."""
    try:
        scelte = sposta(sfondi.leggi(da))[0] if sposta else sfondi.leggi(da)
        scelte = {i: v for i, v in scelte.items() if v["tipo"] != "grafica" and sfondi.file_di(da, v)}
        if not scelte:
            return
        t = a / f".{sfondi.CARTELLA}.part"
        shutil.rmtree(t, ignore_errors=True)
        t.mkdir()
        for n in {v.get(k) for v in scelte.values() for k in ("file", "mini")}:
            x = da / sfondi.CARTELLA / n if isinstance(n, str) and sfondi.FILE.fullmatch(n) else None
            if x and x.is_file() and not x.is_symlink():
                shutil.copyfile(x, t / n)
        (t / sfondi.ARCHIVIO).write_text(json.dumps({"versione": 1, "scritto": datetime.now().astimezone().isoformat(timespec="seconds"), "scene": {str(i): v for i, v in scelte.items()}, "scartate": []}, ensure_ascii=False, indent=1), "utf-8")
        (t / ".blocco").touch()
        os.utime(t / ".blocco", (1, 1))                  # il copione e' piu' nuovo: la pagina sa che vanno riguardate
        t.replace(a / sfondi.CARTELLA)
    except OSError:
        shutil.rmtree(a / f".{sfondi.CARTELLA}.part", ignore_errors=True)


def salva(nome, video, base=None, sopra=False, invito=None, da=None, segno=None):
    if not isinstance(nome, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}", nome):
        raise Fermo("dati", "Nome del progetto: lettere minuscole senza accenti, numeri, _ e -, senza spazi.")
    prima = None
    if base is not None:
        if not isinstance(base, str):
            raise Fermo("dati", "Progetto di partenza non valido.")
        try:
            prima = json.loads((progetto.cartella(base) / "video.json").read_text("utf-8"))
            assert isinstance(prima, dict) and isinstance(prima["scene"], list) and all(isinstance(s, dict) for s in prima["scene"])
        except (OSError, ValueError, KeyError, AssertionError, progetto.Errore):
            raise Fermo("dati", "Il progetto di partenza non si legge.") from None
    d, avvisi = unisci(prima, video, da, segno)
    origine = {id(s): o for s, o in zip(d["scene"], da or range(1, len(d["scene"]) + 1))}      # prima di finale(), che puo' spostare o togliere
    nuove = {id(s) for s, o in zip(d["scene"], da or ()) if o is None}
    if base not in (None, nome) and _file(d):
        raise Fermo("file", "Questo progetto usa riprese, musica o immagini sue: il testo si può salvare solo dentro lo stesso progetto.")
    avvisi += finale(d, invito, progetto.cartella(base or nome), prima, nuove)
    _controlla(d)
    ordine = [origine.get(id(s)) or None for s in d["scene"]]
    spostate = prima is not None and ordine != list(range(1, len(prima["scene"]) + 1))      # scene tolte, aggiunte o spostate
    casa, u = progetto.PROGETTI / nome, progetto.USCITE / nome
    if casa.is_symlink() or any(os.path.lexists(u / x) for x in ("caricato.json", "caricamento_in_corso")):
        raise Fermo("youtube", "Questo progetto è già su YouTube, o ci sta andando: scegliere un altro nome.")
    if _su_tiktok(u, nome):
        raise Fermo("tiktok", "Questo progetto è già su TikTok, o ci sta andando: scegliere un altro nome.")
    if _su_tiktok(u, nome, "instagram"):
        raise Fermo("instagram", "Questo progetto è già su Instagram, o ci sta andando: scegliere un altro nome.")
    testo = json.dumps(d, ensure_ascii=False, indent=1)
    if sopra is not True:
        try:
            casa.mkdir()                                 # chi arriva secondo trova la cartella: mai sopra per caso
        except FileExistsError:
            raise Fermo("esiste", f"C'è già un progetto «{nome}»: cambiare nome, oppure confermare di sostituirlo.") from None
    casa.mkdir(exist_ok=True)
    f, t = casa / "video.json", casa / f"video.json.{os.getpid()}.part"
    if f.is_symlink():
        raise Fermo("file", "Il file di questo progetto è un collegamento: va guardato dal PC.")
    try:
        with open(t, "x", encoding="utf-8", newline="\n") as h:
            h.write(testo)
            h.flush(); os.fsync(h.fileno())
        if f.exists():
            copia = casa / f"video.json.prima_{datetime.now(ZoneInfo(os.environ.get('FUSO') or 'Europe/Rome')):%Y%m%d_%H%M%S}"      # ora di FUSO: il contenitore sta su UTC
            copia.write_bytes(f.read_bytes())
            avvisi.append(f"Il testo di prima è in {copia.name}, nella cartella del progetto.")
        t.replace(f)
        if spostate and base == nome:
            avvisi += _rinumera(casa, prima, d, ordine)
        elif base not in (None, nome) and not os.path.lexists(casa / sfondi.CARTELLA):
            sposta = (lambda x: _spostate(x, prima, d, ordine)) if spostate else None
            _porta_immagini(progetto.cartella(base), casa, sposta)
    finally:
        t.unlink(missing_ok=True)
        if sopra is not True and not f.exists():         # non riuscito: niente cartella vuota che poi risulta «gia' presa»
            casa.rmdir()
    return {"nome": nome, "avvisi": avvisi}


def main():
    try:
        d = json.loads(sys.stdin.buffer.read(400_001))
        if not isinstance(d, dict) or set(d) - {"nome", "video", "base", "sopra", "invito", "da", "impronta"}:
            raise ValueError
        r = {"ok": True} | salva(d.get("nome"), d.get("video"), d.get("base"), d.get("sopra", False), d.get("invito"), d.get("da"), d.get("impronta"))
    except Fermo as e:
        r = {"ok": False, "tipo": e.tipo, "errore": str(e)}
    except (ValueError, RecursionError):
        r = {"ok": False, "tipo": "dati", "errore": "Richiesta non valida."}
    except OSError as e:
        r = {"ok": False, "tipo": "disco", "errore": f"Non si riesce a scrivere nella cartella progetti ({type(e).__name__})."}
    except Exception as e:                               # mai la traccia
        r = {"ok": False, "tipo": "interno", "errore": f"Errore del programma ({type(e).__name__})."}
    print(json.dumps(r))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
