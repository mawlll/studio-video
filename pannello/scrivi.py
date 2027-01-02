"""«Scrivi con AI»: copione, titolo descrizione e tag, traduzione. Il risultato e' un foglio modificabile che diventa un progetto nuovo;
sopra uno esistente solo con la casella spuntata. Il foglio viaggia nel modulo: qui non si conserva niente, i testi usciti li tiene l'operaio."""
import hashlib, json, os, re, unicodedata
from html import escape as t
from urllib.parse import urlencode
from types import SimpleNamespace
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse
from starlette.routing import Route
import abbonamento, numeri
from collegamenti import TIPI, allarmi, cerca, conti_di, guasto, manda, per_la_voce, quadro, servizio, soldi, voci
from immagini_pagina import MUTI
from comune import IDCHIAVE, NOME, PROGETTI, RICHIESTA, USCITE, Rotto, cartelle, file_suoi, leggi_json, letture, stima_voce
from comune import brani, predefinito, volume_giusto, volume_letto
import musica_pagina, temi
from pagine import costo_voce, quando

C = SimpleNamespace()
SCENE = {"titolo": ("titolo", "sotto", "voce", "cerca", "cerca_it"), "elenco": ("titolo", "punti", "voce", "cerca", "cerca_it"), "codice": ("titolo", "codice", "voce"),
         "clip": ("scritta", "voce"), "immagine": ("scritta", "voce"), "battuta": ("voce",)}      # come app/bozza.py
ETICHETTE = {"titolo": "Titolo sullo schermo", "sotto": "Riga sotto", "punti": "Punti, uno per riga", "codice": "Codice", "scritta": "Scritta sullo schermo", "voce": "Voce",
             "cerca": "Immagini da cercare, in inglese (separate da virgola)", "cerca_it": "Le stesse, in italiano"}
FORME = {"titolo": "titolo", "elenco": "elenco", "codice": "codice", "clip": "ripresa", "immagine": "immagine", "battuta": "battuta"}
LINGUE = {"it": "Italiano", "en": "Inglese", "es": "Spagnolo", "fr": "Francese", "de": "Tedesco", "pt": "Portoghese", "pt-BR": "Portoghese del Brasile"}
SIGLA = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})?")
RILEGGI = "Rileggi tutto prima di usarlo: l'AI può sbagliare fatti, numeri e nomi, e lo fa con sicurezza."
MASSIMO, MASSIMO_LUNGO = 14, 60                          # scene che si arriva ad avere aggiungendole: come i tetti di app/ai.py
# la scena che invita a iscriversi o a mettere mi piace, vista da qui: app/ai.py in questo contenitore non c'e'
INVITA = re.compile(r"iscriv|\bsubscri|\bsuscr[ií]|\babonn|\binscrev|\bsubscrev|mi piace|\blikes?\b|me gusta|j['’]aime|\bgostei\b|\bgosto\b|daumen|pollice in su|thumbs? up", re.I)


# ---- scelta della chiave ----
def usabili(q):
    return [v for v in q["collegamenti"] if v["servizio"] not in MUTI]


def di_serie(q):
    """La predefinita; se non c'e', una gratuita o il PC. Una a pagamento non si propone mai da sola."""
    vv, c = usabili(q), conti_di(q)
    sana = lambda v: not (c.get(v["id"]) or {}).get("esaurita") and not (c.get(v["id"]) or {}).get("guasta")
    return next((v["id"] for v in vv if v["predefinita"]), None) or next((v["id"] for x in ("gratuita", "locale") for v in vv if v["tipo"] == x and sana(v)), "")


def scelta(q, ora="", serie=None):
    """Un solo elenco: chiave e modello insieme, «id modello». Senza modello vale il consigliato."""
    c, r, preso = conti_di(q), "", False
    ora = ora or (serie or di_serie)(q)
    for v in usabili(q):
        m = q["modelli"].get(v["id"]) or []
        o = c.get(v["id"])
        guasta = f", {guasto(o['guasta'])}" if o and o.get("guasta") else ", finita per oggi" if o and o["esaurita"] else ""
        if v["tipo"] == "abbonamento":
            guasta = "" if abbonamento.sano(p := abbonamento.di(q, v["id"])) else ", " + abbonamento.come(p).lower()
        resta = guasta or (f", restano {soldi(o['oggi']['resta'])} oggi" if v["tipo"] == "pagamento" and o and o["oggi"]["resta"] is not None else "")
        voci_ = [("", "modello consigliato")] if not m else [(x["id"], x["id"] + (" (consigliato)" if x["consigliato"] else "")) for x in m[:40 if v["tipo"] == "abbonamento" else 12]]
        tipo = TIPI[v["tipo"]][0].lower() + TIPI[v["tipo"]][1:]
        costa = {"pagamento": "a pagamento", "abbonamento": "abbonamento"}.get(v["tipo"], "")      # nella scelta chiusa si vede solo questa riga: qui resta quello che puo' far spendere
        r += f'<optgroup label="{t(v["nome"])}: {servizio(v)}, {tipo}{resta}">'
        for k, x in voci_:
            val = f"{v['id']} {k}".strip()
            si = not preso and (ora == val or ora == v["id"])
            preso |= si
            r += f'<option value="{t(val)}"{" selected" if si else ""}>{t(v["nome"])}{f" ({(costa + guasta).removeprefix(', ')})" if costa + guasta else ""}: {t(x)}</option>'
        r += "</optgroup>"
    vuoto = "" if preso else '<option value="" selected disabled>Scegli</option>'
    return f'<label>Chi scrive<select name="chi" required>{vuoto}{r}</select></label><p class="nota">Il testo va al servizio scelto. Con un modello sul PC resta qui. Se la scelta non funziona te lo dico: non passo mai da solo a un\'altra, tanto meno a una a pagamento.</p>' + (
        "".join(f'<p class="nota">{p["voce"]} è il tuo abbonamento: niente costo a richiesta. {p["limiti"]}{p["scrivi"]}</p>' for i, p in abbonamento.PIANI.items() if any(v["id"] == i for v in usabili(q))))


def chi_scrive(m):
    """{"id", "modello"?} dalla scelta, oppure None."""
    i, _, k = m.get("chi", "").partition(" ")
    return {"id": i} | ({"modello": k} if k else {}) if IDCHIAVE.fullmatch(i) and len(k) <= 100 else None


def lingue(nome, ora, etichetta):
    x = LINGUE if ora in LINGUE else LINGUE | {ora: ora}
    return f'<label>{etichetta}<select name="{nome}">' + "".join(f'<option value="{t(k)}"{" selected" if k == ora else ""}>{t(v)}</option>' for k, v in x.items()) + "</select></label>"


# ---- pagina d'inizio ----
def inizio(req, errore="", stato=200, d=None, chi="", altro=""):
    q, g = quadro(), req.scope["gettone"]
    idea = False
    tm, proposta = temi.leggi(), False
    if d is None and (x := req.query_params.get("argomento", "")):      # un'idea da «Consigli», o una proposta: riempie il modulo e basta
        lungo = req.query_params.get("formato") == "lungo"
        d = {"argomento": " ".join(x.split())[:1000], "formato": "lungo" if lungo else "short", "tema": req.query_params.get("tema", "")} | ({"secondi": 180} if lungo else {})
        idea, proposta = True, "proposta" in req.query_params
    d = d or {}
    tema = d["tema"] if "tema" in d else temi.oggi(tm)
    suo = temi.uno(tm, tema)
    tema = tema if suo and suo["acceso"] else ""
    f = d.get("formato") or (suo["formato"] if tema else "short")
    sec = d.get("secondi", 180 if f == "lungo" else 40)
    corpo = f"""{allarmi(q)}<h1>Scrivi con l'AI</h1>{f"<div class='allarme' role='alert'><p>{t(errore)}</p>{altro}</div>" if errore else ""}<div class="bozze" data-fogli></div>"""
    if not usabili(q):
        corpo += "<p>Prima serve un servizio che scriva: Gemini ha un livello gratuito, oppure un modello sul tuo PC.</p><p class='lancio'><a class='bottone' href='/collegamenti/nuovo'>Collega un servizio</a></p>"
    else:
        corpo += f"""<form method="post" action="/scrivi/copione" class="modulo largo" data-bozza="/scrivi"{" data-idea" if idea else " data-rimesso" if d else ""}{" data-proposta" if proposta else ""}><input type="hidden" name="gettone" value="{g}"><button hidden tabindex="-1" aria-hidden="true"></button>
{menu_temi(tm, tema)}<button class="piano" name="cosa" value="proponi" formaction="/scrivi/proponi" formnovalidate>Proponi un argomento</button><p class="nota">Tre idee del tema scelto, senza ripetere i video già fatti. Le scrive l'AI di «Chi scrive», qui sotto.</p>
<label>Di cosa parla il video, e i dettagli<textarea name="argomento" rows="5" maxlength="4000" placeholder="{t(temi.esempio(tema) if tema else temi.ESEMPIO)}" required>{t(d.get("argomento", ""))}</textarea></label><p class="nota">Metti qui i fatti veri: quello che non scrivi, il modello può inventarlo.</p>
<div class="fila"><label>Formato<select name="formato"><option value="short"{" selected" if f == "short" else ""}>Short</option><option value="lungo"{" selected" if f == "lungo" else ""}>Lungo</option></select></label>
<label>Durata in secondi<input name="secondi" inputmode="numeric" value="{t(str(sec))}" maxlength="3" required></label>{lingue("lingua", d.get("lingua", "it"), "Lingua")}</div>
<label>Note, se servono<textarea name="note" rows="2" maxlength="2000">{t(d.get("note", ""))}</textarea></label>
<label class="casella"><input type="checkbox" name="codice" value="si"{" checked" if d.get("codice") else ""}> Il video mostra comandi o codice</label>
{scelta(q, chi)}<button>Scrivi il copione</button><p class="nota">Poi lo rileggi e lo correggi tu. Quando lo salvi faccio il resto da solo, fino a YouTube, privato.</p></form>"""
    nomi = [n for n in cartelle(PROGETTI) if os.path.lexists(PROGETTI / n / "video.json")]
    if nomi:
        corpo += f"""<section><h2>Parti da un progetto</h2><p>Per rifare titolo, descrizione e tag, tradurlo o correggerlo a mano.</p><form method="post" action="/scrivi/apri" class="modulo"><input type="hidden" name="gettone" value="{g}">
<label>Progetto<select name="progetto">{"".join(f"<option>{n}</option>" for n in nomi)}</select></label><button class="piano">Apri</button></form></section>"""
    fatte = [v for v in reversed(voci()) if v["azione"] == "scrivi" and v["stato"] == "fatto" and v.get("compito") not in ("rapporto", "proponi")][:8]
    if fatte:
        corpo += '<section><h2>Testi già scritti</h2><ul class="lavori">' + "".join(
            f'<li class="fatto"><b><a href="/ai/{v["id"]}">{ {"copione": "Copione", "traduzione": "Traduzione"}.get(v.get("compito"), "Titolo e descrizione")}</a></b><span class="esito">{t(v["nome"])}, {quando(v["fine"])}</span></li>' for v in fatte) + "</ul><p class='nota'>Restano gli ultimi 40, poi si cancellano: quello che serve va salvato come progetto.</p></section>"
    return C.mostra(req, corpo, stato)


def menu_temi(tm, ora, sceglie=True):
    """Il menu «Tema»: solo quelli dell'elenco. Sul foglio (`sceglie` = False) resta anche quello che il video ha gia', pure spento o tolto."""
    voci_ = [(x["id"], x["nome"], x["formato"]) for x in temi.accesi(tm)]
    if ora and ora not in [i for i, *_ in voci_] and not sceglie and temi.nome(tm, ora):
        voci_.append((ora, temi.nome(tm, ora) + " (non più in elenco)", ""))
    return (f'<label>Tema, se vuoi<select name="tema"{" data-tema" if sceglie else ""}><option value="">nessuno</option>' + "".join(
        f'<option value="{t(i)}"{" selected" if i == ora else ""}{f" data-formato={chr(34)}{fo}{chr(34)} data-esempio={chr(34)}{t(temi.esempio(i))}{chr(34)}" if sceglie else ""}>{t(n)}</option>' for i, n, fo in voci_) + "</select></label>")


def proponi(req):
    m = req.scope["modulo"]
    chi, tm = chi_scrive(m), temi.leggi()
    d = {"argomento": righe(m.get("argomento", "")).strip()[:4000], "formato": m.get("formato") if m.get("formato") in ("short", "lungo") else "short", "lingua": m.get("lingua", "it"), "tema": m.get("tema", "")}
    no = lambda x, altro="": inizio(req, x, 409, d, m.get("chi", ""), altro)
    x = temi.uno(tm, d["tema"])
    if not x or not x["acceso"]:
        return no("Scegli prima un tema: le proposte partono da lì.")
    if not chi or not SIGLA.fullmatch(d["lingua"]):
        return no("Scegli chi scrive.")
    cerca(chi["id"])
    from consigli_pagina import pulito                   # qui dentro: consigli_pagina importa questo modulo
    fatti = [v["titolo"] for v in temi.video(tm)]
    y = numeri.leggi_consigli()
    fatti += [v.titolo[:150] for v in (y.miei if y and y.ora else [])]
    return manda(req, "scrivi", chi | {"compito": "proponi", "dati": {"taglio": pulito(temi.taglio(x), 260), "fatti": list(dict.fromkeys(filter(None, (pulito(y, 150) for y in fatti))))[:60], "lingua": d["lingua"]}}, foglio={"tema": x["id"]}, no=no)


def proposte(req, r, tema):
    tm = temi.leggi()
    x = temi.uno(tm, tema)
    voci_ = "".join(f'<li><p>{t(a[:300])}</p><a class="bottone piano" href="/scrivi?{t(urlencode({"argomento": a[:300], "tema": tema, "formato": x["formato"] if x else "short", "proposta": 1}))}">Usa questo</a></li>' for a in r["risultato"]["argomenti"][:3])
    return C.mostra(req, f"""<h1>Proposte{f": {t(x['nome'])}" if x else ""}</h1><ul class="idee">{voci_}</ul><p class="nota">Scritte da {t(str(r.get('nome')))}. Sono proposte: i fatti vanno controllati da te.</p><p><a href="/scrivi">Torna a Scrivi</a></p>""")


def copione(req):
    m, chi = req.scope["modulo"], chi_scrive(req.scope["modulo"])
    d = {"argomento": righe(m.get("argomento", "")).strip(), "formato": m.get("formato", ""), "lingua": m.get("lingua", "it"), "codice": m.get("codice") == "si"}
    if n := righe(m.get("note", "")).strip():
        d["note"] = n
    s = m.get("secondi", "").strip()
    no = lambda x: inizio(req, x, 409, d | {"secondi": s}, m.get("chi", ""))
    if not s.isascii() or not s.isdigit() or not 15 <= int(s[:4]) <= (180 if d["formato"] == "short" else 600):
        return no("Durata: da 15 a 180 secondi per uno Short, fino a 600 per un video lungo.")
    d["secondi"] = int(s)
    tm = temi.leggi()
    d["tema"], x = m.get("tema", ""), temi.uno(tm, m.get("tema", ""))
    if d["tema"] and not (x and x["acceso"]):              # dal menu arriva solo un nome dell'elenco, mai testo
        return no("Quel tema non c'è più: scegline un altro, o «nessuno».")
    if not chi:
        return no("Scegli chi scrive.")
    if not d["argomento"] or len(d["argomento"]) > 4000 or len(d.get("note", "")) > 2000 or d["formato"] not in ("short", "lungo") or not SIGLA.fullmatch(d["lingua"]):
        return no("Serve l'argomento, al massimo 4000 caratteri.")
    cerca(chi["id"])
    tema = d.pop("tema")
    from consigli_pagina import pulito
    dati = d | ({"taglio": pulito(temi.taglio(x), 260)} if tema else {})
    return manda(req, "scrivi", chi | {"compito": "copione", "dati": dati}, foglio={"tema": tema} if tema else None, no=lambda y, altro="": inizio(req, y, 409, d | {"tema": tema}, m.get("chi", ""), altro))


# ---- il foglio: {"base": progetto o None, "video": solo testi, "nome"} ----
def righe(x):
    return x.replace("\r\n", "\n").replace("\r", "\n")


def nome_da(titolo):
    x = unicodedata.normalize("NFKD", titolo).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", x).strip("_")[:40].strip("_") or "video"


def libero(n):
    """Un nome che non c'e' ancora."""
    if not (PROGETTI / n).exists():
        return n
    return next(x for i in range(2, 999) if not (PROGETTI / (x := f"{n}_{i}")).exists())


def da_libreria(d):
    return isinstance(d.get("musica"), str) and bool(re.fullmatch(r"libreria:[0-9a-f]{16}", d["musica"]))


def da_progetto(n):
    try:
        d = leggi_json(PROGETTI / n / "video.json")
    except Rotto:
        d = None
    if not d or not isinstance(d.get("scene"), list) or not d["scene"] or any(not isinstance(s, dict) or not isinstance(s.get("tipo"), str) or s["tipo"] not in SCENE for s in d["scene"]):
        return None
    testo = lambda x: x if isinstance(x, str) else ""
    v = {"formato": testo(d.get("formato")), "lingua": testo(d.get("lingua")) or "it", "titolo": testo(d.get("titolo")), "descrizione": testo(d.get("descrizione")), "tag": [x for x in d.get("tag") or [] if isinstance(x, str)],
         "scene": [{"tipo": s["tipo"]} | {k: ([x for x in s.get(k) or [] if isinstance(x, str)] if k == "punti" else testo(s.get(k))) for k in SCENE[s["tipo"]]} for s in d["scene"]]}
    if temi.ID.fullmatch(testo(d.get("tema"))):
        v["tema"] = d["tema"]
    if not d.get("sopra"):
        v["titolo_video"] = d["titolo_video"] if isinstance(d.get("titolo_video"), bool) else not d.get("stile")
    di_libreria = da_libreria(d)
    if not d.get("sopra") and (di_libreria or not d.get("musica")):
        v["musica"] = d.get("musica") or ""
        if di_libreria and (x := volume_giusto(d.get("volume_musica"))) is not None:
            v["volume_musica"] = x
    suoi = file_suoi(d)
    return {"base": n, "video": v, "nome": n if suoi or not su_youtube(n) else libero(n), "file": suoi, "invito": d.get("invito") is not False,
            "orig": list(range(1, len(v["scene"]) + 1)), "impronta": impronta(d["scene"])}


def su_youtube(n):
    return any(os.path.lexists(USCITE / n / x) for x in ("caricato.json", "caricamento_in_corso"))


def dal_modulo(m):
    """Il foglio com'e' adesso nella pagina; None se il modulo e' stato manomesso."""
    base = m.get("base") or None
    if base and not NOME.fullmatch(base):
        return None
    scene, orig, i = [], [], 1
    while (tipo := m.get(f"s{i}_tipo")) and i <= 200:
        if tipo not in SCENE:
            return None
        s = {"tipo": tipo}
        for k in SCENE[tipo]:
            x = righe(m.get(f"s{i}_{k}", ""))
            s[k] = [y.strip() for y in x.split("\n") if y.strip()] if k == "punti" else x.strip("\n").rstrip() if k == "codice" else x.strip()
        o = m.get(f"s{i}_orig", "")
        if o and o != "nuova" and not re.fullmatch(r"\d{1,3}", o):
            return None
        orig.append(None if o == "nuova" else int(o) if o else -1)
        scene.append(s); i += 1
    if not scene:
        return None
    v = {"formato": m.get("formato", ""), "lingua": m.get("lingua", "it"), "titolo": m.get("titolo", "").strip(), "descrizione": righe(m.get("descrizione", "")).strip(),
         "tag": [x.strip() for x in m.get("tag", "").split(",") if x.strip()], "scene": scene}
    if "tema" in m:
        if m["tema"]:
            tm = temi.leggi()
            try:
                gia = (leggi_json(PROGETTI / base / "video.json") or {}).get("tema") if base else None
            except Rotto:
                gia = None
            if not temi.ID.fullmatch(m["tema"]) or not temi.uno(tm, m["tema"]) and m["tema"] not in (gia, *tm["tolti"]):
                return None
        v["tema"] = m["tema"]
    if m.get("titolo_video") in ("si", "no"):
        v["titolo_video"] = m["titolo_video"] == "si"
    if "musica" in m:
        if m["musica"] and not re.fullmatch(r"libreria:[0-9a-f]{16}", m["musica"]):
            return None
        v["musica"] = m["musica"]
        if m["musica"] and "volume_musica" in m:
            try:
                d = (leggi_json(PROGETTI / base / "video.json") if base else None) or {}
            except Rotto:
                d = {}
            prima = d.get("volume_musica") if da_libreria(d) else None      # un volume rimasto nel file senza musica la pagina non lo mostra
            if (x := volume_letto(m["volume_musica"], prima, m.get("volume_tieni") == "si")) is None:
                return None
            v["volume_musica"] = x
    return {"base": base, "video": v, "nome": m.get("nome", "").strip(), "file": m.get("file") == "si", "invito": m.get("invito") == "si" if "invito_qui" in m else None,
            "orig": None if -1 in orig else orig, "impronta": m.get("impronta", "")[:32]}


# ---- scene tolte e aggiunte ----
def impronta(scene):
    """Di che copione e' il foglio: se nel frattempo e' cambiato, le scene tolte o aggiunte finirebbero al posto sbagliato. Come app/bozza.py."""
    x = [[s.get(k) for k in ("tipo", "titolo", "scritta", "sotto", "punti", "voce")] for s in scene]
    return hashlib.sha256(json.dumps(x, ensure_ascii=False).encode("utf-8", "replace")).hexdigest()[:16]


def origini(f):
    """Per ogni scena del foglio: il suo numero nel progetto di partenza, 0 se e' di un testo appena scritto, None se l'ha aggiunta chi legge."""
    n = len(f["video"]["scene"])
    return f["orig"] if len(f.get("orig") or []) == n else list(range(1, n + 1)) if f["base"] else [0] * n


def invita(s):
    return bool(INVITA.search(" ".join([s.get(k) or "" for k in ("titolo", "sotto", "scritta", "voce")] + list(s.get("punti") or []))))


def toglie_invito(scene, orig, i):
    """Togliendo la scena `i` se ne va l'invito finale? Allora e' un no: non si rimette."""
    resto = scene[:i] + scene[i + 1:]
    return invita(scene[i]) and not any(map(invita, resto[-2:])) and (i >= len(scene) - 2 or all(o is None for o in orig[i + 1:]))


def tetto_scene(v):
    return MASSIMO if v["formato"] == "short" else MASSIMO_LUNGO


def cambia_scene(f, cosa):
    """«togli:N» oppure «agg:DOPO:forma». (foglio nuovo, cosa dire) o (None, perche' no)."""
    v, orig = f["video"], list(origini(f))
    scene = list(v["scene"])
    if m := re.fullmatch(r"togli:(\d{1,3})", cosa):
        i = int(m[1]) - 1
        if not 0 <= i < len(scene):
            return None, "Quella scena non c'è più."
        if len(scene) == 1:
            return None, "Almeno una scena deve restare."
        spegne = f["invito"] is True and toglie_invito(scene, orig, i)
        era = orig[i] is None
        del scene[i], orig[i]
        detto = f"Ho tolto la scena {i + 1}." + ("" if era or not f["base"] else " Vale quando salvi: finché non salvi il progetto è com'era.")
        if spegne:
            f = f | {"invito": False}
            detto += " Era l'invito finale: ho spento «Invito finale» e non lo rimetto. Se lo vuoi, riaccendilo in fondo alla pagina."
    elif m := re.fullmatch(r"agg:(\d{1,3}):(titolo|elenco)", cosa):
        i, forma = int(m[1]), m[2]
        if i > len(scene) or any(s["tipo"] == "battuta" for s in scene):
            return None, "Lì non si può aggiungere una scena."
        if len(scene) >= tetto_scene(v):
            return None, f"Sono già {len(scene)} scene: in questo formato al massimo {tetto_scene(v)}. Togline una prima."
        scene.insert(i, {"tipo": forma} | {k: [] if k == "punti" else "" for k in SCENE[forma]})
        orig.insert(i, None)
        detto = f"Ho aggiunto la scena {i + 1}: scrivila tu."
        if f["invito"] is True and any(invita(s) for s in scene[:i]) and not any(invita(s) for s in scene[i:]):
            detto += " È dopo l'invito finale: salvando, se quella scena è solo l'invito la riporto in fondo, e la tua resta prima. Per tenere quest'ordine spegni «Invito finale»."
    else:
        return None, "Richiesta non valida."
    return f | {"video": v | {"scene": scene}, "orig": orig}, detto


def incomplete(f):
    """Le scene aggiunte a mano e rimaste a meta': cosa manca, o None."""
    scene, orig = f["video"]["scene"], origini(f)
    parla = any((s.get("voce") or "").strip() for s, o in zip(scene, orig) if o is not None)
    for i, (s, o) in enumerate(zip(scene, orig), 1):
        if o is None:
            manca = [x for k, x in (("titolo", "il titolo"), ("punti", "almeno un punto"), ("voce", "la voce")) if k in SCENE[s["tipo"]] and not s.get(k) and (k != "voce" or parla)]
            if manca:
                return f"La scena {i} è nuova e le manca {', '.join(manca)}. Scrivi lì, oppure toglila con la ✕."
    return None


def scheda_scena(f, i, s, o, sola):
    """Il riquadro di una scena, con la ✕ e la sua domanda."""
    n = f"s{i}_"
    domanda = f"Togliere la scena {i}{f', «{t((s.get('titolo') or s.get('scritta') or '')[:60])}»' if s.get('titolo') or s.get('scritta') else ''}?"
    if f["invito"] is True and toglie_invito(f["video"]["scene"], origini(f), i - 1):
        domanda += " <b>Contiene l'invito finale: se la togli spengo «Invito finale» e non lo rimetto.</b>"
    togli = "" if sola else (f'<details class="togli"><summary aria-label="Togli la scena {i}" title="Togli la scena {i}">✕</summary><div class="chiedi"><p>{domanda}</p>'
                             f'<button class="via" name="cosa" value="togli:{i}" formaction="/scrivi/foglio#posto-{i - 1}" formnovalidate>Sì, togli la scena {i}</button>'
                             '<p class="nota">Per tenerla tocca di nuovo la ✕.</p></div></details>')
    campi = "".join(campo(i, k, s.get(k) or ("" if k != "punti" else [])) for k in SCENE[s["tipo"]])
    if o is None and "cerca" in SCENE[s["tipo"]]:
        campi += '<p class="nota">Le parole per le immagini puoi lasciarle vuote: le ricavo dal testo. Se non trovo niente riuso un\'altra immagine del video, o ti avviso che la scena è vuota.</p>'
    return (f'<fieldset id="scena-{i}" class="scena"><legend>Scena {i}, {FORME[s["tipo"]]}{", nuova" if o is None else ""}</legend><input type="hidden" name="{n}tipo" value="{s["tipo"]}">'
            f'<input type="hidden" name="{n}orig" value="{"nuova" if o is None else o}">{togli}{campi}</fieldset>')


def posto(k, v):
    """«Aggiungi scena» fra la `k` e la successiva (0 = prima di tutte)."""
    dove = "prima della scena 1" if not k else f"dopo la scena {k}"
    if any(s["tipo"] == "battuta" for s in v["scene"]):
        return f'<span id="posto-{k}"></span>'
    if len(v["scene"]) >= tetto_scene(v):
        return f'<span id="posto-{k}"></span>'
    return (f'<details class="aggiungi" id="posto-{k}"><summary>+ Aggiungi scena {dove}</summary><div class="bottoni">'
            + "".join(f'<button class="piano" name="cosa" value="agg:{k}:{x}" formaction="/scrivi/foglio#scena-{k + 1}" formnovalidate>{y}</button>' for x, y in (("titolo", "Con un titolo"), ("elenco", "Con un elenco")))
            + "</div></details>")


def campo(i, k, x):
    n = f"s{i}_{k}"
    if k in ("voce", "punti", "codice"):
        x = "\n".join(x) if k == "punti" else x
        return f'<label>{ETICHETTE[k]}<textarea name="{n}" rows="{min(12, max(2, x.count(chr(10)) + 1 + len(x) // 70))}" maxlength="5000"{" class=codice" if k == "codice" else ""}>{chr(10)}{t(x)}</textarea></label>'
    return f'<label>{ETICHETTE[k]}<input name="{n}" value="{t(x)}" maxlength="300"></label>'


def casella(n, si=False):
    return (f'<label class="casella"><input type="checkbox" name="sopra" value="{t(n)}" form="foglio"{" checked" if si else ""}> Sì, sostituisci il testo di «{t(n)}». Quello di prima resta in una copia sul PC</label>')


def invito(f):
    """La casella dell'invito finale. Le regole sono in app/bozza.py; un video col suo audio non ce l'ha."""
    try:
        d = (leggi_json(PROGETTI / f["base"] / "video.json") if f["base"] else None) or {}
    except Rotto:
        d = {}
    if d.get("sopra") or any(isinstance(s, dict) and s.get("audio") for s in d.get("scene") or []):
        return ""
    return (f'<input type="hidden" name="invito_qui" value="si"><label class="casella"><input type="checkbox" name="invito" value="si"{"" if f.get("invito") is False else " checked"}> Invito finale: iscriviti e metti mi piace</label>'
            '<p class="nota">Accesa: se in fondo manca, salvando aggiungo una scena di pochi secondi, a voce (una lettura breve in più) e scritta, col titolo del video dentro: «Se il video «…» ti è piaciuto, iscriviti al canale e metti mi piace.» Per cambiarla: «Salva soltanto», poi «Continua a correggere». Se c\'è già resta com\'è; se è questo testo e hai cambiato il titolo, lo aggiorno. Spenta: se l\'ultima scena è solo l\'invito la tolgo; se dice anche altro la lascio, e te lo dico.</p>')


def da_solo(f, q):
    """Cosa succede salvando: si legge prima di toccare. Le letture gia' fatte non si contano."""
    try:
        d = (leggi_json(PROGETTI / f["base"] / "video.json") if f["base"] else None) or {}
    except Rotto:
        d = {}
    suoi = [bool(isinstance(s, dict) and s.get("audio")) for s in d.get("scene") or []] if isinstance(d.get("scene"), list) else []
    scene = [s | {"audio": suoi[i] if i < len(suoi) else False} for i, s in enumerate(f["video"]["scene"])]
    _, mancano = letture(f["nome"] if NOME.fullmatch(f["nome"]) else "video", {"scene": scene, "voce": d.get("voce")})
    costo = costo_voce(len(mancano), stima_voce(mancano), per_la_voce(q))
    return ('<div class="prima"><p><b>Se tocchi «Salva e fai tutto» parto da solo.</b> Faccio la voce, cerco le immagini, monto il video e lo carico su YouTube, privato: lo vedi solo tu. '
            f'Poi mi fermo: decidi tu se renderlo pubblico.</p><p class="nota">{costo} Puoi fermarmi dalla pagina del video.</p></div>')


SALVA = {"salva": "Salva e fai tutto", "salva_solo": "Salva soltanto"}


def in_alto(v, base):
    if base and "titolo_video" not in v:                 # video finito con la voce sopra: le scritte sono gia' dentro
        return ""
    no = v.get("titolo_video") is False
    return (f'<label>Titolo del video a schermo<select name="titolo_video"><option value="si"{"" if no else " selected"}>Sì, piccolo in alto mentre la voce spiega</option>'
            f'<option value="no"{" selected" if no else ""}>No, solo il titolo di ogni scena</option></select></label>')


def esiste(n):
    return bool(NOME.fullmatch(n)) and os.path.lexists(PROGETTI / n) and not su_youtube(n)


def foglio(req, f, sopra="", stato=200, chi="", sostituisci=False, titolo="Rileggi e correggi", spunta=False, come="salva", cambiato=False):
    """`sopra` = HTML gia' pronto da mettere in cima. `sostituisci`: la domanda e la risposta stanno li', non in fondo al foglio."""
    q, v = quadro(), f["video"]
    if sostituisci:
        sopra = f"<div class='allarme' role='alert'>{sopra}{casella(f['nome'], spunta)}<p class='bottoni'><button form='foglio' name='cosa' value='{come}'>{SALVA[come]}</button></p></div>"
    # la bozza nel browser (canale.js): una per indirizzo. Dopo un invio la pagina ha un altro indirizzo: `da` ricorda da quale risultato si era partiti
    da = req.path_params.get("id") or req.scope["modulo"].get("da", "")
    da = da if RICHIESTA.fullmatch(da) else ""
    bozza = f"/ai/{da}" if da else f"/scrivi/progetto/{f['base']}" if f["base"] else "/scrivi/foglio"
    orig = origini(f)
    struttura = ",".join(f"{s['tipo']}.{'n' if o is None else o}" for s, o in zip(v["scene"], orig))
    scene = posto(0, v) + "".join(scheda_scena(f, i, s, o, len(v["scene"]) == 1) + posto(i, v) for i, (s, o) in enumerate(zip(v["scene"], orig), 1))
    if len(v["scene"]) >= tetto_scene(v):
        scene += f'<p class="nota">Sono {len(v["scene"])} scene, il massimo per aggiungerne: per metterne un\'altra toglierne una.</p>'
    parole = sum(len(s.get("voce", "").split()) for s in v["scene"])
    qui = casella(f["nome"], spunta) if not sostituisci and f["nome"] == f["base"] and esiste(f["nome"]) else ""      # si corregge lo stesso progetto: lo si sa gia'
    meta = "en" if v["lingua"].startswith("it") else "it"
    ai = "" if not usabili(q) else f"""<section class="aiuto"><h2>Fallo cambiare all'AI</h2>{scelta(q, chi)}<div class="fila bottoni"><button name="cosa" value="testata" class="piano">Rifai titolo, descrizione e tag</button></div>
<div class="fila bottoni">{lingue("verso", meta, "Traduci in")}<button name="cosa" value="traduci" class="piano">Traduci tutto</button></div><p class="nota">Lavora su quello che vedi adesso, correzioni comprese.</p></section>"""
    return C.mostra(req, f"""<p class="indietro"><a href="/scrivi">Scrivi con l'AI</a></p><h1>{titolo}</h1>{sopra}
<form method="post" action="/scrivi/foglio" class="modulo largo" id="foglio" data-foglio data-bozza="{bozza}" data-struttura="{struttura}"{" data-rimesso" if req.method == "POST" else ""}{" data-cambiato" if cambiato else ""}><input type="hidden" name="impronta" value="{t(f.get("impronta") or "")}"><input type="hidden" name="gettone" value="{req.scope["gettone"]}"><input type="hidden" name="da" value="{da}"><input type="hidden" name="base" value="{f["base"] or ""}"><input type="hidden" name="formato" value="{t(v["formato"])}"><input type="hidden" name="file" value="{"si" if f.get("file") else ""}"><button name="cosa" value="salva_solo" hidden tabindex="-1">Salva soltanto</button>
<label>Titolo del video<input name="titolo" value="{t(v["titolo"])}" maxlength="100" required></label><label>Descrizione<textarea name="descrizione" rows="5" maxlength="5000">{chr(10)}{t(v["descrizione"])}</textarea></label>
<label>Tag, separati da virgola<input name="tag" value="{t(", ".join(v["tag"]))}" maxlength="600"></label>{lingue("lingua", v["lingua"], "Lingua del testo")}{menu_temi(temi.leggi(), v.get("tema", ""), False)}{in_alto(v, f["base"])}
<section><h2>Scene <small>{len(v["scene"])}, circa {round(parole / 2.4)} secondi di voce</small></h2>{scene}</section>
<section class="salva"><h2>Salva</h2><label>Nome del progetto<input name="nome" value="{t(f["nome"])}" pattern="[a-z0-9][a-z0-9_\\-]{{0,60}}" maxlength="61" autocapitalize="none" spellcheck="false" required></label>
<p class="nota">Minuscole, numeri, _ e -. Diventa una cartella sul PC. Se il nome c'è già, prima te lo chiedo.{" Questo progetto usa file suoi: si salva solo con il suo nome." if f.get("file") else ""}</p>{qui}{musica_pagina.scelta(v, f["base"], req.scope["gettone"])}{invito(f)}{da_solo(f, q)}<div class="fila bottoni"><button name="cosa" value="salva">{SALVA["salva"]}</button><button name="cosa" value="salva_solo" class="piano">{SALVA["salva_solo"]}</button></div></section>{ai}</form>""", stato)


def apri(req):
    n = req.scope["modulo"].get("progetto", "")
    if n not in cartelle(PROGETTI):
        raise HTTPException(404)
    return RedirectResponse(f"/scrivi/progetto/{n}", 303)


def progetto(req):
    n = req.path_params["nome"]
    f = da_progetto(n) if n in cartelle(PROGETTI) else None
    if not f:
        if n in cartelle(PROGETTI):
            return C.rifiuto(req, "Il testo di questo progetto non si legge da qui: va guardato dal PC.", via=f"/v/{n}")
        raise HTTPException(404)
    sopra = f"<p class='allarme'>{'È già su YouTube: qui puoi leggerlo e tradurlo, ma si salva solo con un altro nome.' if not f['file'] else 'È già su YouTube e usa file suoi: da qui si guarda e si copia, non si salva.'}</p>" if su_youtube(n) else ""
    return foglio(req, f, sopra, titolo=t(f["video"]["titolo"]) or n)


def testi_di(v):
    """[(dove, testo)] da tradurre, nell'ordine in cui si leggono."""
    r = [(("titolo",), v["titolo"]), (("descrizione",), v["descrizione"])] + [(("tag", i), x) for i, x in enumerate(v["tag"])]
    for i, s in enumerate(v["scene"]):
        for k in SCENE[s["tipo"]]:
            if k == "punti":
                r += [(("scene", i, k, j), x) for j, x in enumerate(s.get(k) or [])]
            elif k not in ("codice", "cerca", "cerca_it"):       # comandi e parole da cercare non si traducono
                r.append((("scene", i, k), s.get(k) or ""))
    return [(d, x) for d, x in r if x.strip()]


def lavora(req):
    """Il modulo del foglio: salva, o chiede una riscrittura."""
    m = req.scope["modulo"]
    f, cosa = dal_modulo(m), m.get("cosa", "")
    if not f or not SIGLA.fullmatch(f["video"]["lingua"]):
        return C.rifiuto(req, "La pagina è cambiata o è arrivata a metà: torna indietro e riprova.")
    def no(x, altro="", sostituisci=False):
        testo = f"<p>{t(x)}</p>{altro}"
        return foglio(req, f, testo if sostituisci else f"<div class='allarme' role='alert'>{testo}</div>", 409, m.get("chi", ""), sostituisci=sostituisci, spunta=m.get("sopra") == f["nome"], come=cosa if cosa in SALVA else "salva")
    v = f["video"]
    if cosa.startswith(("togli:", "agg:")):
        nuovo, detto = cambia_scene(f, cosa)
        if not nuovo:
            return no(detto)
        return foglio(req, nuovo, f"<p class='nota fatto_scena' role='status'>{t(detto)}</p>", chi=m.get("chi", ""), cambiato=True)
    if cosa == "rivedi":                                  # la bozza del browser con scene tolte o aggiunte (canale.js)
        return foglio(req, f, "<p class='nota' role='status'>Ho rimesso le scene come le avevi lasciate. Non sono ancora salvate sul PC.</p>", chi=m.get("chi", ""), cambiato=True)
    if cosa in SALVA:
        n = f["nome"]
        if not NOME.fullmatch(n):
            return no("Nome del progetto: minuscole senza accenti, numeri, _ e -, senza spazi.")
        if f["file"] and n != f["base"]:
            return no(f"Questo progetto usa riprese, musica o immagini sue: si salva solo con il suo nome, «{f['base']}».")
        if v.get("musica") and v["musica"][9:] not in brani():
            return no("La musica scelta non c'è più: scegline un'altra, o «Nessuna».")
        if manca := incomplete(f):
            return no(manca)
        if su_youtube(n):
            return no("Con questo nome c'è già un video su YouTube, o ci sta andando: scegline un altro.")
        if os.path.lexists(PROGETTI / n) and m.get("sopra") != n:      # la casella vale per il nome che si vedeva
            return no(f"C'è già un progetto «{n}». Cambia nome, oppure spunta la casella per sostituirlo.", sostituisci=True)
        return manda(req, "salva", {"nome": n, "video": v, "base": f["base"], "sopra": m.get("sopra") == n, "invito": f["invito"], "parti": cosa == "salva", "da": f["orig"], "impronta": f["impronta"]}, no=lambda x, altro="": no(x, altro, esiste(n)))
    chi = chi_scrive(m)
    if cosa not in ("testata", "traduci"):
        raise HTTPException(404)
    if not chi:
        return no("Scegli chi scrive.")
    cerca(chi["id"])
    if cosa == "testata":
        testo = "\n".join(x for s in v["scene"] for x in (s.get("titolo"), s.get("scritta"), *(s.get("punti") or []), s.get("voce")) if x)
        if not testo.strip() or len(testo) > 20000:
            return no("Il copione è vuoto, o è troppo lungo (al massimo 20.000 caratteri).")
        d = {"testo": testo, "lingua": v["lingua"]} | ({"formato": v["formato"]} if v["formato"] in ("short", "lungo") else {})
        return manda(req, "scrivi", chi | {"compito": "titolo_descrizione_tag", "dati": d}, foglio=f, no=no)
    a, tutti = m.get("verso", ""), testi_di(v)
    if not SIGLA.fullmatch(a) or a == v["lingua"]:
        return no("Scegli una lingua diversa da quella del testo.")
    if not tutti or len(tutti) > 150 or sum(len(x) for _, x in tutti) > 12000:
        return no("Troppo testo per una traduzione sola: al massimo 150 pezzi e 12.000 caratteri.")
    return manda(req, "scrivi", chi | {"compito": "traduzione", "dati": {"testi": [x for _, x in tutti], "a": a, "da": v["lingua"]}}, foglio=f, no=no)


# ---- il risultato ----
def musica_di_serie():
    """Il brano e il volume scelti in «Musica» per tutti i video nuovi: gia' scelti nel foglio, dove si cambiano o si tolgono."""
    p = predefinito()
    return {"musica": f"libreria:{p['brano']}", "volume_musica": p["volume"]} if p and p["brano"] else {}


def applica(f, compito, r, dati):
    """Il testo dell'AI dentro il foglio."""
    if compito == "copione":
        v = r["video"]
        return {"base": None, "video": {"formato": v["formato"], "lingua": v["lingua"], "titolo": v["titolo"], "descrizione": v["descrizione"], "tag": v["tag"], "scene": v["scene"]} | musica_di_serie(), "nome": libero(nome_da(v["titolo"])), "file": False, "invito": r.get("invito") is not False,
                "orig": [0] * len(v["scene"]), "impronta": ""}
    f = f | {"video": f["video"] | {"scene": [dict(s) for s in f["video"]["scene"]], "tag": list(f["video"]["tag"])}}
    v = f["video"]
    if compito == "titolo_descrizione_tag":
        v |= {k: r[k] for k in ("titolo", "descrizione", "tag")}
        return f
    for (d, _), x in zip(testi_di(f["video"]), r["testi"], strict=True):
        if d[0] == "scene":
            s = v["scene"][d[1]]
            if d[2] == "punti":
                s["punti"] = [x if j == d[3] else y for j, y in enumerate(s["punti"])]
            else:
                s[d[2]] = x
        elif d[0] == "tag":
            v["tag"][d[1]] = x.replace(",", " ")
        else:
            v[d[0]] = x
    v["lingua"] = dati["a"]
    if f["base"] and re.fullmatch(re.escape(f["base"]) + r"_\d{1,3}", f["nome"]):       # «video_2» proposto da qui: la traduzione si chiama «video_en»
        f["nome"] = f["base"]
    return f | ({} if f.get("file") else {"nome": libero(f"{f['nome'][:50]}_{dati['a'].lower().replace('-', '_')}")})


def altre(r):
    a = [x for x in r.get("alternative") or [] if isinstance(x, dict)]
    return "" if not a else "<p>Puoi riprovare scegliendo qui sotto: " + ", ".join(f"{t(str(x.get('nome')))} ({'a pagamento' if x.get('costa') else 'con l&#x27;abbonamento' if x.get('id') in abbonamento.PIANI else 'gratis'})" for x in a[:6]) + ".</p>"


def testi(req, v, d):
    """Pagina di una richiesta «scrivi» o «salva» finita."""
    r, dati, f = d.get("risposta") or {}, d.get("dati") or {}, d.get("foglio")
    try:
        if v["azione"] == "salva":
            base = dati.get("base")
            f = {"base": base, "video": dati["video"], "nome": dati["nome"], "file": bool(base) and base == dati["nome"], "invito": dati.get("invito"), "orig": dati.get("da"), "impronta": dati.get("impronta") or ""}
            if not r.get("ok"):
                testo, gia = f"<p>{t(r.get('errore') or 'Non salvato.')}</p>", r.get("tipo") == "esiste"
                return foglio(req, f, testo if gia else f"<div class='allarme' role='alert'>{testo}</div>", sostituisci=gia, spunta=dati.get("sopra") is True, titolo="Non salvato", come="salva" if dati.get("parti") is True else "salva_solo")
            C.dimentica()                                # l'elenco dei video si rilegge
            n = r["nome"]
            avvisi = "".join(f"<p class='nota'>{t(x)}</p>" for x in r.get("avvisi") or [])
            cosa = ("<p>Adesso faccio tutto da solo: voce, immagini, montaggio e caricamento su YouTube, privato. Non devi fare niente.</p><p>Poi mi fermo: guardi il video e decidi tu se renderlo pubblico.</p>" if r.get("partito") else
                    "<p class='allarme'>Non sono riuscito a partire da solo: apri il video e tocca «Fai tutto».</p>" if dati.get("parti") is True else "<p>Il resto non è partito: quando vuoi, apri il video e tocca «Fai tutto».</p>")
            return C.mostra(req, f"""<h1>Salvato</h1><p>Il progetto è «{t(n)}».</p>{cosa}{avvisi}
<p class="lancio"><a class="bottone" href="/v/{t(n)}">{"Guarda a che punto sono" if r.get("partito") else "Apri il video"}</a><a class="bottone piano" href="/scrivi/progetto/{t(n)}">Continua a correggere</a></p>""")
        compito, chi = dati["compito"], f"{dati['id']} {dati.get('modello') or ''}".strip()
        if compito == "rapporto":                        # il report sta in «Consigli»
            if r.get("ok"):
                return RedirectResponse(f"/consigli/{v['id']}", 303)
            return C.mostra(req, f"<h1>Report non scritto</h1><div class='allarme' role='alert'><p>{t(r.get('errore') or 'Non riuscito.')}</p>{altre(r)}</div><p><a href='/consigli'>Torna ai consigli</a></p>")
        tema = f.get("tema", "") if compito in ("copione", "proponi") and isinstance(f, dict) else ""
        if compito == "proponi" and r.get("ok"):
            return proposte(req, r, tema)
        if not r.get("ok"):
            errore = r.get("errore") or "Non riuscito."
            if compito in ("copione", "proponi"):
                d_ = dati["dati"] if compito == "copione" else {}
                return inizio(req, errore, 200, {k: x for k, x in d_.items() if k != "taglio"} | {"tema": tema}, chi, altre(r))
            return foglio(req, f, f"<div class='allarme' role='alert'><p>{t(errore)}</p>{altre(r)}</div>", chi=chi, titolo="Non riuscito")
        f = applica(f, compito, r["risultato"], dati["dati"])
        if tema:
            f["video"]["tema"] = tema
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return C.rifiuto(req, "Questo risultato non si legge più: rifallo.")
    nota = f"Scritto da {t(str(r.get('modello')))} ({t(str(r.get('nome')))}) in {t(str(r.get('secondi'))).replace('.', ',')} secondi, {int(r.get('token_entrata') or 0) + int(r.get('token_uscita') or 0)} token."
    senza = ["Niente invito finale, come hai chiesto. Se invece lo vuoi, accendi «Invito finale» in fondo alla pagina."] if compito == "copione" and f["invito"] is False else []
    avvisi = "".join(f"<li>{t(str(x))}</li>" for x in [*(r.get("avvisi") or []), *senza])
    return foglio(req, f, f"<div class='prima'><p><b>{RILEGGI}</b></p>{f'<ul class=punti_>{avvisi}</ul>' if avvisi else ''}<p class='nota'>{nota}</p></div>", chi=chi)


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/scrivi", inizio), Route("/scrivi/progetto/{nome}", progetto), Route("/scrivi/copione", copione, methods=["POST"]), Route("/scrivi/proponi", proponi, methods=["POST"]), Route("/scrivi/apri", apri, methods=["POST"]), Route("/scrivi/foglio", lavora, methods=["POST"])]
