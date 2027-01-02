"""Blocchi di «Descrizioni», dal PC:  python tests/collaudo_descrizioni.py  (circa due minuti; servono le immagini youtube-pannello e youtube-studio).
Due parti in container senza segreti e senza rete: «motore» (testi, caricamento, Telegram, TikTok, video gia' caricati) e «occhi» (pagina e operaio veri con Chromium, computer
e telefono; YouTube finto). PARTI="motore" solo quella; FOTO=<cartella> salva le immagini; PAGINA, STUDIO e PANNELLO come in collaudo_pannello.py."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI))

# tag inventati: quello vero e' un dato del proprietario
L1, L2 = "https://www.amazon.it/deals?tag=esempio-21", "https://www.amazon.it/s?k=portacandele&tag=esempio-21"
AFFILIATI = ("Ogni giorno le migliori offerte Amazon.\nIn qualità di Affiliato Amazon ricevo un guadagno dagli acquisti idonei. I prezzi possono variare: fa fede quello su Amazon al momento dell’acquisto."
             f"\n\nofferte amazon:\n{L1}\n\nofferte del giorno:\n{L2}")
SPONSOR = "Il nostro fornitore di lampade:\nhttps://example.org/lampade?a=1&b=2"
BASE = "Un faro nella notte.\nSeconda riga.\n\n0:00 Inizio\n\n#faro #mare"
CREDITI = "Immagini:\n«Faro», Qualcuno, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/): https://commons.example/faro"
INTERA = f"{BASE}\n\n{CREDITI}"


def bl(i, testo, **k):
    return {"id": i * 8, "nome": f"Blocco {i}", "testo": testo, "acceso": True, "posto": "dopo", "dove": ["youtube"]} | k


# ------------------------------------------------------------------ parte «motore»
def motore():
    T = Path(tempfile.mkdtemp())
    os.environ.update({"CODA": f"{T}/coda", "USCITE": f"{T}/u", "PROGETTI": f"{T}/p", "SEGRETI": f"{T}/s", "FUSO": "Europe/Rome"})
    sys.path.insert(0, "/app")
    import descrizioni as D, youtube, tg, tiktok_testo, canale, progetto
    from collaudo_pannello import esito, ok
    (T / "u").mkdir(); (T / "p").mkdir(); (T / "s").mkdir(); (T / "s/canale.json").write_text('{"id": "MIO"}')
    D.FILE.parent.mkdir(parents=True)

    def metti(**k):
        d = D.vuoto() | k
        D.FILE.write_text(json.dumps(d, ensure_ascii=False), "utf-8")
        return D.leggi()

    def storto(f):
        try:
            f()
        except D.Storto as e:
            return str(e)
        return ""

    gemello = Path("/pannello/descrizioni.py")
    ok("il gemello in pannello/ e' uguale", gemello.read_bytes() == Path("/app/descrizioni.py").read_bytes())
    ok("senza file: nessun blocco", D.leggi() == D.vuoto())
    D.FILE.write_text("{rotto")
    ok("file rotto: ci si ferma", "Descrizioni" in storto(D.leggi))

    for cosa, testo in (("minore", "a <b>"), ("ftp", "ftp://x/y"), ("javascript", "javascript:alert(1)"), ("token", "bot 123456789:" + "Ab" * 20), ("chiave", "sk-" + "a1" * 20), ("password nel link", "https://u:p@example.org/"),
                        ("invisibile", "a\u202eb"), ("crediti", "x\n\nImmagini:\ny"), ("lungo", "x" * 1501), ("vuoto", "  \n ")):
        ok(f"rifiutato: {cosa}", bool(storto(lambda: D.blocco(bl("a", testo)))))
    ok("i link di affiliazione passano, interi", D.blocco(bl("a", AFFILIATI.replace("\n", "\r\n") + "  \n"))["testo"] == AFFILIATI)
    lungo = "https://example.org/gp/B0CXYZ1234/ref=as_li_ss_tl?linkCode=ll1&linkId=0123456789abcdef0123456789abcdef&language=it_IT"
    ok("anche coi pezzi lunghi", D.blocco(bl("a", lungo))["testo"] == lungo)

    # --- composizione
    cfg = metti(blocchi=[bl("a", AFFILIATI), bl("b", "Prima di tutto", posto="prima")])
    ok("trasparenza non raddoppiata: la dicitura c'e' gia'", D.parti(cfg, "youtube") == (["Prima di tutto"], [AFFILIATI]))
    solo = metti(blocchi=[bl("a", SPONSOR)])
    ok("trasparenza proposta quando c'e' un link", D.parti(solo, "youtube") == ([D.PROPOSTA], [SPONSOR]))
    ok("lasciata vuota resta vuota", D.parti(solo | {"trasparenza": ""}, "youtube") == ([], [SPONSOR]))
    ok("scritta: si usa quella", D.parti(solo | {"trasparenza": "Pubblicità"}, "youtube") == (["Pubblicità"], [SPONSOR]))
    ok("TikTok e Telegram di serie niente", D.parti(solo, "tiktok") == ([], []) and D.parti(solo, "telegram") == ([], []))
    r, no = D.nuova(INTERA, cfg, None, ("v",))
    ok("prima e dopo, crediti in fondo interi", no is None and r == f"Prima di tutto\n\n{BASE}\n\n{AFFILIATI}\n\n{CREDITI}")
    ok("gli indirizzi arrivano intatti", L1 in r and L2 in r)
    m = {"ora": ["Prima di tutto", AFFILIATI], "forse": None, "pagato": False, "visto": False, "quando": 1}
    ok("rifatto non duplica", D.nuova(r, cfg, m, ("v",)) == (r, None) and D.nuova(r, cfg, None, ("v",)) == (r, None))
    cambiato = metti(blocchi=[bl("a", "Testo nuovo"), bl("b", "Prima di tutto", posto="prima")])
    ok("cambiato: sostituisce il vecchio", D.nuova(r, cambiato, m, ("v",))[0] == f"Prima di tutto\n\n{BASE}\n\nTesto nuovo\n\n{CREDITI}")
    spenti = metti(blocchi=[bl("a", AFFILIATI, acceso=False)])
    ok("spento: toglie e torna com'era, byte per byte", D.nuova(r, spenti, m, ("v",)) == (INTERA, None))
    ok("blocco eliminato: lo stesso", D.nuova(r, metti(), m, ("v",)) == (INTERA, None))
    ok("cambiato a mano: non si tocca", D.nuova(r.replace("offerte del giorno", "altro"), cambiato, m, ("v",))[0] is None)
    ok("senza blocchi e senza ricordo: identica", D.nuova("  x \n\n\n y ", metti(), None, ("v",)) == ("  x \n\n\n y ", None))
    ok("il resto non si tocca", D.nuova("A mano.\n\n\nTre a capo.  ", cambiato, None, ("v",))[0] == "Prima di tutto\n\nA mano.\n\n\nTre a capo.  \n\nTesto nuovo")
    x = metti(blocchi=[bl("a", "Uno"), bl("c", "Due")], esclusi={"v": ["c" * 8]})
    ok("esclusione per video", D.nuova(BASE, x, None, ("v",))[0] == f"{BASE}\n\nUno" and D.nuova(BASE, x, None, ("w",))[0] == f"{BASE}\n\nUno\n\nDue")
    ok("oltre 5000 byte: si dice, non si taglia", D.nuova("è" * 2400, metti(blocchi=[bl("a", "y" * 300)]), None, ("v",)) == (None, D.troppo_youtube("è" * 2400 + "\n\n" + "y" * 300)))
    p = metti(blocchi=[bl("a", "Uno")], promo=True, esclusi={"v": ["a" * 8]})
    ok("promozione: non se il video esclude tutto", D.pagato(p, ("w",)) and not D.pagato(p, ("v",)) and D.pagato(metti(promo=True), ("v",)))

    # --- Telegram
    def video(desc, i="AAAAAAAAAAA"):
        return {"id": i, "snippet": {"title": "Titolo", "description": desc, "thumbnails": {"a": {"width": 9, "url": "http://f/9"}}}}
    metti()
    ok("Telegram senza blocchi: come prima", tg.messaggio(video(BASE))["caption"] == "Titolo\n\nUn faro nella notte.\nSeconda riga.\n\n#faro #mare")
    cfg = metti(blocchi=[bl("a", "Solo YouTube https://www.youtube.com/playlist?list=PLsponsor #sponsor", posto="prima"), bl("b", AFFILIATI, dove=["telegram"])])
    su = D.nuova(BASE, cfg, None, ("v",))[0]
    m_ = tg.messaggio(video(su))
    ok("Telegram: i blocchi di YouTube non entrano nell'estratto, hashtag e bottoni", m_["caption"] == f"Titolo\n\nUn faro nella notte.\nSeconda riga.\n\n{AFFILIATI}\n\n#faro #mare" and len(m_["reply_markup"]["inline_keyboard"]) == 1)
    cfg = metti(blocchi=[bl("a", "z" * 1020, dove=["telegram"])])
    try:
        tg.messaggio(video("y" * 500))
        ok("Telegram troppo lungo: si ferma", False)
    except youtube.Errore as e:
        ok("Telegram troppo lungo: si ferma", "1024" in str(e))
    ok("estratto accorciato, blocco intero", ("z" * 900) in (c := D.post_telegram("T", "y" * 500, [], ["z" * 900])) and D.lungo(c) <= 1024)

    # --- TikTok
    d = {"titolo": "Titolo", "descrizione": "parola " * 400 + "\n\n" + CREDITI, "tag": ["faro"], "lingua": "it"}
    senza = tiktok_testo.testo(d)
    con = tiktok_testo.testo(d | {"blocchi": (["Apre"], ["Chiude " + L2])})
    ok("TikTok: blocchi interi, crediti interi, nei 2200", con.startswith("Apre\n\nTitolo") and L2 in con and con.endswith(CREDITI) and D.lungo(con) <= 2200 and tiktok_testo.testo(d | {"blocchi": ([], [])}) == senza)
    try:
        tiktok_testo.testo(d | {"blocchi": ([], ["x" * 2100])})
        ok("TikTok troppo lungo: si dice", False)
    except tiktok_testo.Storto as e:
        ok("TikTok troppo lungo: si dice", "Descrizioni" in str(e))

    # --- caricamento
    class R:
        def __init__(s, f): s.f = f
        def execute(s): return s.f()
    mandati = []

    class Y:
        def videos(s): return s
        def channels(s): return s
        def thumbnails(s): return s
        def captions(s): return s
        def set(s, **k): return R(dict)
        def insert(s, **k):
            mandati.append(k)
            return type("I", (), {"next_chunk": lambda self: (None, {"id": f"vid0000000{len(mandati)}"})})()
        def list(s, part, id=None, mine=None, videoId=None):
            return R(lambda: {"items": [{"id": "MIO", "snippet": {"title": "c"}}]} if mine else {"items": [{"processingDetails": {"processingStatus": "succeeded"}}]})

    def progettino(n, desc):
        o = T / "u" / n
        o.mkdir()
        (o / "video.mp4").write_bytes(b"v"); (o / "sottotitoli.srt").write_bytes(b""); (o / "miniatura.jpg").write_bytes(b"j")
        (o / "scheda.json").write_text(json.dumps({"titolo": "T", "descrizione": desc, "tag": [], "categoria": "1", "lingua": "it", "per_bambini": False, "muto": False}))
        return o
    metti()
    o = progettino("nudo", INTERA); youtube.carica("nudo", Y())
    ok("senza blocchi: richiesta di sempre", mandati[-1]["part"] == "snippet,status" and mandati[-1]["body"]["snippet"]["description"] == INTERA and "paidProductPlacementDetails" not in mandati[-1]["body"] and not D.cartella(T / "u").exists())
    metti(blocchi=[bl("a", AFFILIATI)], promo=True)
    o = progettino("pieno", INTERA); youtube.carica("pieno", Y())
    ok("caricamento: blocchi e dichiarazione ufficiale", mandati[-1]["part"] == "snippet,status,paidProductPlacementDetails" and mandati[-1]["body"]["paidProductPlacementDetails"] == {"hasPaidProductPlacement": True}
       and mandati[-1]["body"]["snippet"]["description"] == f"{BASE}\n\n{AFFILIATI}\n\n{CREDITI}")
    vid_ = json.loads((o / "caricato.json").read_text())["id"]
    ok("segnato cosa e' stato messo, scheda intatta", D.messe(T / "u", vid_, D.leggi())["ora"] == [AFFILIATI] and json.loads((o / "scheda.json").read_text())["descrizione"] == INTERA)
    metti(blocchi=[bl("a", AFFILIATI)], esclusi={"tolto": ["a" * 8]}, promo=True)
    progettino("tolto", INTERA); youtube.carica("tolto", Y())
    ok("video che esclude: come senza", mandati[-1]["part"] == "snippet,status" and mandati[-1]["body"]["snippet"]["description"] == INTERA)
    for nome, desc, fai in (("grosso", "x" * 4900, lambda: metti(blocchi=[bl("a", AFFILIATI)])), ("guasto", INTERA, lambda: D.FILE.write_text("{"))):
        o = progettino(nome, desc); fai(); n = len(mandati)
        try:
            youtube.carica(nome, Y())
            no = ""
        except progetto.Errore as e:
            no = str(e)
        ok(f"{nome}: non parte niente e si puo' rifare", "Descrizioni" in no and len(mandati) == n and not (o / "caricamento_in_corso").exists())

    # --- video gia' caricati: risposta persa e punti finiti
    import httplib2
    from googleapiclient.errors import HttpError
    stato = {i: {"id": i, "snippet": {"title": "t", "description": INTERA, "categoryId": "1", "channelId": "MIO"}} for i in ("BBBBBBBBBBB", "CCCCCCCCCCC")}
    modo, scritti = ["persa"], []

    class C:
        def videos(s): return s
        def list(s, part, id): return R(lambda: {"items": [json.loads(json.dumps(stato[id]))]})
        def update(s, part, body):
            def f():
                scritti.append((part, body))
                if modo[0] == "quota":
                    raise HttpError(httplib2.Response({"status": 403, "content-type": "application/json"}), json.dumps({"error": {"code": 403, "message": "x", "errors": [{"reason": "quotaExceeded", "message": "x"}]}}).encode())
                stato[body["id"]]["snippet"] |= body.get("snippet", {})
                if modo[0] == "persa":
                    raise ConnectionError("x")
                return {"id": body["id"]}
            return R(f)
    cfg = metti(blocchi=[bl("a", AFFILIATI)])

    def lancio():
        cfg = D.leggi()
        voci = [{"id": i, "impronta": canale.impronta(canale._testi(x))} for i, x in stato.items()]
        try:
            return canale.blocchi({"cfg": D.impronta(cfg), "video": voci}, C())
        except canale.Guasto as e:
            return {"tipo": e.tipo} | e.altro
    atteso = f"{BASE}\n\n{AFFILIATI}\n\n{CREDITI}"
    r = lancio()
    ok(f"risposta persa: incerta, ci si ferma {r}", r["tipo"] == "incerta" and len(scritti) == 1)
    modo[0] = ""
    r = lancio()
    ok(f"rifatto: riconosce il primo, niente doppioni {r}", r == {"cambiati": 1, "uguali": 1, "saltati": []} and all(x["snippet"]["description"] == atteso for x in stato.values()) and len(scritti) == 2)
    metti(blocchi=[bl("a", "Altro")]); modo[0] = "quota"
    r = lancio()
    ok(f"punti finiti: fermo, niente cambiato {r}", r["tipo"] == "quota" and r["cambiati"] == 0 and all(x["snippet"]["description"] == atteso for x in stato.values()))
    modo[0] = ""
    r = lancio()
    ok(f"poi si riprende {r}", r["cambiati"] == 2 and all(x["snippet"]["description"] == f"{BASE}\n\nAltro\n\n{CREDITI}" for x in stato.values()))
    n = len(scritti)
    try:
        canale.blocchi({"cfg": "vecchia", "video": [{"id": "BBBBBBBBBBB", "impronta": "x"}]}, C())
        ok("blocchi cambiati dopo l'elenco: non scrive", False)
    except canale.Guasto as e:
        ok("blocchi cambiati dopo l'elenco: non scrive", e.tipo == "cambiato" and len(scritti) == n)
    # --- Short e video lunghi collegati
    S, G = "SSSSSSSSSSS", "GGGGGGGGGGG"
    coppia = [{"lungo": G, "short": S}]
    cfg = metti(collegati=coppia)
    al_corto, al_lungo = f"Video completo:\nhttps://youtu.be/{G}", f"Lo Short di questo video:\nhttps://youtube.com/shorts/{S}"
    ok("collegamento: una riga per parte", D.legame(cfg, (S,)) == al_corto and D.legame(cfg, ("progetto", G)) == al_lungo and D.legame(cfg, ("altro",)) == "")
    ok("solo su YouTube", D.parti(cfg, "telegram", (S,)) == ([], []) and D.parti(cfg, "tiktok", (S,)) == ([], []) and D.parti(cfg, "youtube", (S,)) == ([], [al_corto]))
    r, c, no = D.solo_legame(INTERA, cfg, None, (S,))
    ok("la riga entra prima dei crediti", no is None and r == f"{BASE}\n\n{al_corto}\n\n{CREDITI}" and c == al_corto)
    m = {"ora": [c], "forse": None, "legami": [c], "pagato": False, "visto": False, "quando": 1}
    ok("rifatto non duplica, nemmeno dall'aggiornamento di tutto", D.solo_legame(r, cfg, m, (S,))[0] == r and D.nuova(r, cfg, m, (S,)) == (r, None))
    ok("scollegato: torna com'era", D.solo_legame(r, metti(), m, (S,))[0] == INTERA and D.nuova(r, metti(), m, (S,)) == (INTERA, None))
    coi_blocchi = f"{BASE}\n\nBlocco vecchio\n\n{CREDITI}"
    cfg = metti(collegati=coppia, blocchi=[bl("a", "Blocco nuovo")])
    ok("i blocchi restano come sono su YouTube", D.solo_legame(coi_blocchi, cfg, None, (S,))[0] == f"{BASE}\n\nBlocco vecchio\n\n{al_corto}\n\n{CREDITI}")
    ok("riga cambiata a mano: non si tocca", D.solo_legame(r.replace("completo", "intero"), cfg, m, (S,))[0] is None)
    ok("senza posto: si dice", D.solo_legame("x" * 4990, cfg, None, (S,))[2] and D.solo_legame("x" * 4990, cfg, None, (S,))[0] is None)
    cfg = metti(collegati=[{"lungo": G, "short": "@corto"}, {"lungo": G, "short": "@al.2"}])
    ok("Short non ancora caricato: nel lungo niente", D.legame(cfg, (G,)) == "" and D.legame(cfg, ("corto",)) == al_corto)
    (T / "u/corto").mkdir(); (T / "u/corto/caricato.json").write_text(json.dumps({"id": S}))
    (T / "u/al").mkdir(); (T / "u/al/2.stato.json").write_text(json.dumps({"id": "BRANOBRANO1"}))
    ok("caricato (anche un brano): entra", D.legame(cfg, (G,)) == f"Gli Short di questo video:\nhttps://youtube.com/shorts/{S}\nhttps://youtube.com/shorts/BRANOBRANO1")
    ok("nomi che escono dalla cartella: niente", D.id_di("@..") is None and D.id_di("@.x") is None)
    for cosa, brutto in (("indirizzo al posto dell'id", [{"lungo": "http://x", "short": S}]), ("due lunghi per uno Short", coppia + [{"lungo": "HHHHHHHHHHH", "short": S}]), ("chiavi in piu'", [coppia[0] | {"x": 1}])):
        ok(f"rifiutato: {cosa}", bool(storto(lambda: metti(collegati=brutto))))
    metti(collegati=[{"lungo": G, "short": "@dashort"}])
    o = progettino("dashort", INTERA); youtube.carica("dashort", Y())
    ok("al caricamento la riga c'e', ed e' segnata", mandati[-1]["body"]["snippet"]["description"] == f"{BASE}\n\n{al_corto}\n\n{CREDITI}"
       and D.messe(T / "u", json.loads((o / "caricato.json").read_text())["id"], D.leggi())["legami"] == [al_corto])
    stato.clear(); stato.update({i: {"id": i, "snippet": {"title": "t", "description": INTERA, "categoryId": "1", "channelId": "MIO"}} for i in (S, G)})
    metti(collegati=coppia, blocchi=[bl("a", AFFILIATI)], promo=True)

    def legami():
        cfg = D.leggi()
        voci = [{"id": i, "impronta": canale.impronta(canale._testi(x))} for i, x in stato.items()]
        return canale.blocchi({"cfg": D.impronta(cfg), "video": voci, "solo": "collegamenti"}, C())
    n = len(scritti)
    r = legami()
    ok(f"scritti: solo le righe, niente blocchi ne' dichiarazione {r}", r["cambiati"] == 2 and stato[S]["snippet"]["description"] == f"{BASE}\n\n{al_corto}\n\n{CREDITI}"
       and stato[G]["snippet"]["description"] == f"{BASE}\n\n{al_lungo}\n\n{CREDITI}" and all(p == "snippet" for p, _ in scritti[n:]))
    r = legami()
    ok(f"rifatto: niente {r}", r["cambiati"] == 0 and r["uguali"] == 2 and len(scritti) == n + 2)
    metti()
    r = legami()
    ok(f"scollegati: identici a prima {r}", r["cambiati"] == 2 and all(x["snippet"]["description"] == INTERA for x in stato.values()))
    esito()


# ------------------------------------------------------------------ parte «occhi»
def finto_con_dichiarazione(cpc):
    """Il YouTube finto del canale, che ora accetta anche la sola dichiarazione di promozione."""
    v = 's = y["video"][body["id"]]["snippet"]; s |= body["snippet"]; s["tags"] = sorted(s.get("tags", [])); s.setdefault("defaultAudioLanguage", "en-US")'
    assert v in cpc.FINTO
    return cpc.FINTO.replace(v, 'x = y["video"][body["id"]]\n            if "snippet" in body: x["snippet"] |= body["snippet"]\n            if "paidProductPlacementDetails" in body: x["paidProductPlacementDetails"] = body["paidProductPlacementDetails"]')


def occhi():
    from playwright.sync_api import sync_playwright
    import collaudo_pagina_canale as cpc
    from collaudo_pannello import PAROLA, accesso, ambiente, codice, esito, ok
    t, foto_ = Path("/dati"), Path("/foto") if Path("/foto").is_dir() else None
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180", "-frames:v", "1", "/tmp/m.jpg"], check=True)
    cpc.mondo(t, Path("/tmp/m.jpg").read_bytes()); accesso(t / "segreti_pannello/pannello.json")
    (t / "app/canale.py").write_text(finto_con_dichiarazione(cpc), "utf-8")
    C = t / "uscite/canale"; (C / "copertine").mkdir(parents=True)
    os.environ.update(ambiente(t)); sys.path.insert(0, "/pannello")
    A, B, LUNGO = cpc.vid(20), cpc.vid(21), cpc.vid(22)
    y = cpc.yt(t)
    for x in y["video"].values():
        x["snippet"]["description"] = BASE
    y["video"][A]["snippet"]["description"] = INTERA
    y["video"][LUNGO]["snippet"]["description"] = "x" * 4800
    cpc.yt(t, video=y["video"])
    subprocess.run([sys.executable, f"{t}/app/canale.py", "aggiorna"], capture_output=True, stdin=subprocess.DEVNULL, check=True)
    (t / "pronto").touch()
    op = subprocess.Popen([sys.executable, "-c", cpc.OPERAIO], env=os.environ)
    su, guai, usati = "http://localhost:8000", [], []
    desc = lambda i: cpc.yt(t)["video"][i]["snippet"]["description"]
    salvato = lambda: json.loads((t / "coda/richieste/descrizioni/blocchi.json").read_text("utf-8"))
    prima_di_tutto = {i: x["snippet"]["description"] for i, x in cpc.yt(t)["video"].items()}
    with sync_playwright() as p:
        br = p.chromium.launch()
        for chi, vista in (("computer", {"viewport": {"width": 1280, "height": 900}}), ("telefono", {"viewport": {"width": 360, "height": 780}, "is_mobile": True, "has_touch": True})):
            cx = br.new_context(**vista); pg = cx.new_page()
            pg.on("console", lambda m: m.type in ("error", "warning") and "409" not in m.text and guai.append(m.text))
            pg.on("pageerror", lambda e: guai.append(str(e)))

            def vedi(nome):
                largo = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                ok(f"{chi} {nome}: niente scorrimento di lato ({largo})", largo <= 0)
                if foto_:
                    pg.screenshot(path=str(foto_ / f"{chi}_{nome}.png"), full_page=True)
            for _ in range(200):                          # la pagina ci mette un momento ad aprirsi
                try:
                    senza = cx.request.get(su + "/descrizioni").text()
                    break
                except Exception:
                    time.sleep(.1)
            ok(f"{chi}: senza accesso solo la porta", "name=\"password\"" in senza and "Descrizioni" not in senza)
            pg.goto(su)
            while (c := codice()) in usati:
                time.sleep(1)
            usati.append(c); pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.fill("[name=codice]", c); pg.click("button"); pg.wait_for_selector("header")
            r = pg.goto(su + "/descrizioni"); h = r.headers
            ok(f"{chi}: 200, CSP col nonce e i cinque header", r.status == 200 and "script-src 'nonce-" in h["content-security-policy"] and "unsafe" not in h["content-security-policy"]
               and all(k in h for k in ("strict-transport-security", "x-content-type-options", "referrer-policy", "permissions-policy")))
            ok(f"{chi}: nel menu", pg.locator("nav a[aria-current=page]:text('Descrizioni')").count() >= 1); vedi("vuota")

            nuovo = lambda: pg.locator("#nuovo form")
            nuovo().locator("[name=nome]").fill("Affiliazioni"); nuovo().locator("[name=testo]").fill(AFFILIATI); nuovo().locator("button[value=salva]").click(); pg.wait_for_selector(".bene")
            b = salvato()["blocchi"]
            ok(f"{chi}: salvato coi suoi a capo e gli indirizzi interi", len(b) == 1 and b[0]["testo"] == AFFILIATI and b[0]["dove"] == ["youtube"] and salvato()["trasparenza"] is None)
            ok(f"{chi}: nel campo torna uguale", pg.locator(".blocco [name=testo]").first.input_value() == AFFILIATI)
            fogli = pg.locator("#anteprima .foglio").all_inner_texts()
            ok(f"{chi}: anteprima coi link interi e crediti in fondo", L1 in fogli[0] and L2 in fogli[0] and fogli[0].endswith("i crediti, quando ci sono") and D_PROPOSTA not in fogli[0])
            ok(f"{chi}: nessuna riga di trasparenza doppia", pg.input_value("[name=trasparenza]") == "")

            nuovo().locator("[name=nome]").fill("Sponsor \"&'"); nuovo().locator("[name=testo]").fill("Ciao <script>alert(1)</script>"); nuovo().locator("button[value=salva]").click(); pg.wait_for_selector("[role=alert]")
            ok(f"{chi}: < > rifiutati, il testo resta nel campo", "< e >" in pg.inner_text("[role=alert]") and "<script>" in nuovo().locator("[name=testo]").input_value() and len(salvato()["blocchi"]) == 1)
            nuovo().locator("[name=testo]").fill("ftp://example.org/x"); nuovo().locator("button[value=salva]").click(); pg.wait_for_selector("[role=alert]")
            ok(f"{chi}: solo http(s)", "http" in pg.inner_text("[role=alert]") and len(salvato()["blocchi"]) == 1)
            nuovo().locator("[name=testo]").fill("😀" * 700); nuovo().locator("button[value=salva]").click(); pg.wait_for_selector(".bene")
            ok(f"{chi}: un blocco lungo di emoji passa il modulo", len(salvato()["blocchi"]) == 2)
            f2 = pg.locator(".blocco").nth(1)
            f2.locator("[name=testo]").fill(SPONSOR); f2.locator("[name=d_telegram]").check(); f2.locator("button[value=salva]").click(); pg.wait_for_selector(".bene")
            ok(f"{chi}: nome con virgolette intatto", salvato()["blocchi"][1]["nome"] == "Sponsor \"&'" and pg.locator(".blocco").nth(1).locator("[name=nome]").input_value() == "Sponsor \"&'")
            vedi("due_blocchi")

            # un video di meno: solo le affiliazioni
            pg.goto(su + f"/descrizioni/video/{B}"); pg.locator("label.casella:has-text('Sponsor') input").uncheck(); pg.click("button[value=salva]"); pg.wait_for_selector(".bene")
            ok(f"{chi}: escluso per quel video", salvato()["esclusi"] == {B: [salvato()["blocchi"][1]["id"]]}); vedi("video")
            pg.goto(su + "/v/privato"); ok(f"{chi}: nel progetto, la descrizione coi blocchi", L2 in pg.inner_text(".due.testi .foglio >> nth=0")); vedi("progetto")

            # i video gia' caricati
            pg.goto(su + "/descrizioni"); pg.click("text=Aggiorna i video già caricati >> nth=-1"); pg.wait_for_selector("h1:text('Aggiorna i video')")
            testo = pg.inner_text("main")
            ok(f"{chi}: elenco, costo e quelli che non si toccano", "68 da cambiare" in testo and "3.468" in testo and "senza parole" in testo and "5.000" not in testo.split("Non si toccano")[0] and "byte" in testo)
            ok(f"{chi}: niente scritto prima della conferma", desc(A) == INTERA); vedi("aggiorna")
            pg.click("button:text('Aggiorna 68 video')"); time.sleep(.5)
            ok(f"{chi}: senza la spunta non parte", "/descrizioni/aggiorna" in pg.url and desc(A) == INTERA)
            pg.check("[name=si]"); pg.click("button:text('Aggiorna 68 video')"); pg.wait_for_selector("#lavori")
            pg.wait_for_selector("#lavori li.avvisi, #lavori li.fatto, #lavori li.errore, #lavori li.incerto", timeout=120000)
            fine = pg.inner_text("#lavori")
            atteso = f"{BASE}\n\n{AFFILIATI}\n\n{SPONSOR}\n\n{CREDITI}"
            ok(f"{chi}: fatto {fine[:200]}", "68 video" in fine and desc(A) == atteso)
            ok(f"{chi}: il video escluso ha solo le affiliazioni", desc(B) == f"{BASE}\n\n{AFFILIATI}")
            ok(f"{chi}: quello senza posto e quello senza parole intatti", desc(LUNGO) == "x" * 4800 and desc(cpc.vid(5)) == BASE); vedi("fatto")
            pg.goto(su + "/descrizioni/aggiorna"); ok(f"{chi}: rifatto, niente da cambiare", "0 da cambiare" in pg.inner_text("main") and "68 già a posto" in pg.inner_text("main"))

            # a mano su YouTube, poi il blocco cambia e si dichiara la promozione
            y = cpc.yt(t); y["video"][cpc.vid(30)]["snippet"]["description"] = desc(cpc.vid(30)).replace("offerte del giorno", "ritoccato a mano"); cpc.yt(t, video=y["video"])
            mano = desc(cpc.vid(30))
            subprocess.run([sys.executable, f"{t}/app/canale.py", "aggiorna"], capture_output=True, stdin=subprocess.DEVNULL, check=True)

            def aggiorna(n):
                pg.goto(su + "/descrizioni/aggiorna"); pg.check("[name=si]"); pg.click(f"button:text('Aggiorna {n} video')"); pg.wait_for_selector("#lavori li.avvisi, #lavori li.fatto, #lavori li.errore, #lavori li.incerto", timeout=120000)
            pg.goto(su + "/descrizioni"); pg.check("[name=promo]"); pg.locator("section:has(h2:text('Trasparenza')) button").click(); pg.wait_for_selector(".bene")
            pg.locator(".blocco").nth(1).locator("[name=testo]").fill("Sponsor nuovo https://example.org/n"); pg.locator(".blocco").nth(1).locator("button[value=salva]").click(); pg.wait_for_selector(".bene")
            pg.goto(su + "/descrizioni/aggiorna"); ok(f"{chi}: quello cambiato a mano e' fra i saltati", "cambiato a mano" in pg.inner_text("main") and "67 da cambiare" in pg.inner_text("main"))
            aggiorna(67)
            ok(f"{chi}: sostituito, non aggiunto", desc(A) == f"{BASE}\n\n{AFFILIATI}\n\nSponsor nuovo https://example.org/n\n\n{CREDITI}" and desc(cpc.vid(30)) == mano)
            ok(f"{chi}: dichiarazione messa", cpc.yt(t)["video"][A].get("paidProductPlacementDetails") == {"hasPaidProductPlacement": True})

            # tutto spento: torna com'era
            for n in (0, 1):
                pg.goto(su + "/descrizioni"); pg.locator(".blocco").nth(n).locator("[name=acceso]").uncheck(); pg.locator(".blocco").nth(n).locator("button[value=salva]").click(); pg.wait_for_selector(".bene")
            pg.locator("[name=promo]").uncheck(); pg.locator("section:has(h2:text('Trasparenza')) button").click(); pg.wait_for_selector(".bene")
            aggiorna(67)
            diversi = [i for i, d in prima_di_tutto.items() if desc(i) != d]
            ok(f"{chi}: spenti, le descrizioni tornano identiche {diversi[:3]}", diversi == [cpc.vid(30)])
            ok(f"{chi}: e la dichiarazione messa da qui si toglie", cpc.yt(t)["video"][A]["paidProductPlacementDetails"] == {"hasPaidProductPlacement": False})

            # Short e video lungo: collega, scrivi, spunta, scollega
            S, G = cpc.vid(10), cpc.vid(50)
            al_corto, al_lungo = f"Video completo:\nhttps://youtu.be/{G}", f"Lo Short di questo video:\nhttps://youtube.com/shorts/{S}"
            salva = lambda: (pg.check("form.modulo [name=si]"), pg.click("button[value=salva]"), pg.wait_for_selector(".bene, [role=alert]"))

            def scrivi_due():
                pg.check("section.conferma [name=si]"); pg.click("button:text('Scrivi il collegamento su 2 video')")
                pg.wait_for_url("**/descrizioni#lavori"); pg.wait_for_selector("#lavori li.avvisi, #lavori li.fatto, #lavori li.errore, #lavori li.incerto", timeout=120000)
            subprocess.run([sys.executable, f"{t}/app/canale.py", "aggiorna"], capture_output=True, stdin=subprocess.DEVNULL, check=True)
            prima_s, prima_g = desc(S), desc(G)
            pg.goto(su + f"/canale/{S}"); pg.click("text=Collega il video lungo"); pg.wait_for_selector("select[name=v]")
            ok(f"{chi}: dice che nello Short il link non si clicca", "non rende cliccabili" in pg.inner_text("main"))
            pg.select_option("select[name=v]", G); pg.click("button[value=salva]"); time.sleep(.3)
            ok(f"{chi}: senza conferma non si salva", not (t / "coda/richieste/descrizioni/blocchi.json").exists() or not salvato()["collegati"])
            ok(f"{chi}: la scelta resta dopo l'errore", "spunta" in pg.inner_text("[role=alert]") and pg.input_value("select[name=v]") == G)
            pg.check("form.modulo [name=si]"); pg.click("button[value=salva]"); pg.wait_for_selector(".bene")
            ok(f"{chi}: salvato, su YouTube ancora niente", salvato()["collegati"] == [{"lungo": G, "short": S}] and desc(S) == prima_s and "102" in pg.inner_text("section.conferma"))
            ok(f"{chi}: Studio dello Short", pg.locator(f"a[href='https://studio.youtube.com/video/{S}/edit']").count() == 1); vedi("collega_short")
            scrivi_due()
            ok(f"{chi}: le due righe sono su YouTube", desc(S) == f"{prima_s}\n\n{al_corto}" and desc(G) == f"{prima_g}\n\n{al_lungo}")
            pg.goto(su + f"/descrizioni/collega/{S}"); pg.check("[name=fatto]"); pg.click("button[value=fatto]"); pg.wait_for_selector(".bene")
            ok(f"{chi}: fatto ricordato", salvato()["fatti"] == [S] and pg.is_checked("[name=fatto]") and "Nessuna riga" in pg.inner_text("main"))
            pg.goto(su + f"/canale/{G}"); ok(f"{chi}: nel lungo si vede lo Short", pg.locator(f".legati a[href='https://youtu.be/{S}']").count() == 1); vedi("canale_lungo")
            pg.click("text=Collega gli Short"); pg.wait_for_selector(f"[name=v_{S}]")
            ok(f"{chi}: gia' spuntato", pg.is_checked(f"[name=v_{S}]")); vedi("collega_lungo")
            pg.uncheck(f"[name=v_{S}]"); salva(); scrivi_due()
            ok(f"{chi}: scollegati, descrizioni identiche", desc(S) == prima_s and desc(G) == prima_g and salvato()["collegati"] == [] and salvato()["fatti"] == [])
            pg.goto(su + "/v/privato"); ok(f"{chi}: anche nel progetto c'e' il bottone", pg.locator("a[href='/descrizioni/collega/privato']").count() == 1); vedi("progetto_legame")

            # si ricomincia pulito per il telefono
            y = cpc.yt(t); y["video"][cpc.vid(30)]["snippet"]["description"] = BASE; cpc.yt(t, video=y["video"])
            subprocess.run([sys.executable, f"{t}/app/canale.py", "aggiorna"], capture_output=True, stdin=subprocess.DEVNULL, check=True)
            for _ in range(2):
                pg.goto(su + "/descrizioni"); pg.locator(".blocco").first.locator("button[value=togli]").click(); pg.wait_for_selector(".bene")
            ok(f"{chi}: blocchi tolti", salvato()["blocchi"] == [])
            pg.goto(su + "/aiuto"); vedi("aiuto")
            shutil.rmtree(C / "descrizioni", ignore_errors=True); (t / "coda/richieste/descrizioni/blocchi.json").unlink()
            pg.goto(su + "/descrizioni"); cx.close()
        br.close()
    op.kill()
    ok(f"console pulita {guai[:4]}", not guai)
    esito()


D_PROPOSTA = "Contiene link di affiliazione"


def servi():
    import collaudo_pagina_canale as cpc
    cpc.servi()


# ------------------------------------------------------------------ dal PC
def fuori():
    casa = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve()
    tmp, sigla = Path(tempfile.mkdtemp(prefix="descrizioni")), f"descrizioni_{os.getpid()}"
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
              "-e", "AVVISI_ERRORI=false", "-e", "SICUREZZA_LOG=/tmp/s.log", "-v", f"{casa}:/pannello:ro", "-v", f"{QUI}:/tests:ro", "-v", f"{QUI.parent / 'app'}:/app:ro"]
    web_, studio = os.environ.get("PANNELLO_IMG") or os.environ.get("PAGINA", "youtube-pannello:latest"), os.environ.get("STUDIO", "youtube-studio:latest")

    def parte(nome, immagine, *altro):
        return subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, "/tests/collaudo_descrizioni.py", nome],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    parti, pezzi, tot, servo = os.environ.get("PARTI", "motore occhi").split(), {}, [0, 0], None
    try:
        if "motore" in parti:
            pezzi["motore"] = parte("motore", studio, "--network", "none")
        if "occhi" in parti:
            tmp.chmod(0o777)
            servo = parte("servi", web_, "--network", "none", "-v", f"{tmp}:/dati")
            for _ in range(100):
                if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_servi"], capture_output=True, text=True).stdout.strip() == "true":
                    break
                time.sleep(.2)
            mostra = ["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []
            pezzi["occhi"] = parte("occhi", studio, "--network", f"container:{sigla}_servi", "-v", f"{tmp}:/dati", *mostra)
        for nome, p in pezzi.items():
            try:
                o = p.communicate(timeout=900)[0]
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "rm", "-f", f"{sigla}_{nome}"], capture_output=True); o = p.communicate()[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{nome}: {u[0] if u else 'NON FINITO'}", flush=True)
            if p.returncode or not u:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-4000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
    finally:
        for x in ("motore", "occhi", "servi"):
            subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True)
        if servo:
            log = servo.communicate()[0]
            if tot[0] != tot[1]:
                print("\n".join(r for r in log.splitlines() if "SICUREZZA {" not in r)[-2000:])
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{tot[0]}/{tot[1]} verdi")
    sys.exit(tot[0] != tot[1])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"motore": motore, "occhi": occhi, "servi": servi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
