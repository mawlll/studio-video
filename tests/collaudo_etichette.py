"""Le etichette dell'elenco (chi vede il video, dove e' uscito):  python tests/collaudo_etichette.py  (circa un minuto).
«pagina»: le frasi per ogni stato. «occhi»: Chromium a 360 e 1200 sulle pagine vere (Canale, playlist, Progetti sul PC). Container senza rete, YouTube finto.
PANNELLO_IMG e STUDIO: altre immagini. FOTO=<cartella> salva le schermate."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_pannello as cp
import collaudo_pagina_canale as pc
from collaudo_pannello import accesso, ambiente, dati, ok

IO = "/tests/collaudo_etichette.py"


def testo(x):
    """Le etichette, una per voce, senza i segni."""
    return re.findall(r'<span class="stato [^"]*">([^<]*)</span>', x)


def pagina():
    t = Path(tempfile.mkdtemp()); dati(t); accesso(t / "segreti_pannello/pannello.json")
    os.environ.update(ambiente(t)); sys.path.insert(0, "/pannello")
    import comune, pagine
    U = t / "uscite"
    q = {"lavori": [], "voci": [], "seguiti": {}, "catene": {}}
    base = {"chiave": "v", "tipo": "progetto", "nome": "v", "id": "AAAAAAAAAA1", "problema": None, "stato": "pubblico", "verticale": True, "secondi": 30, "telegram": False, "tiktok": None}
    tt = lambda s, **k: {"stato": s, "quando": None, "link": "", "testo": "", "canale": "", "storto": False} | k
    voce = lambda azione, stato: {"oggetto": "v", "azione": azione, "stato": stato}
    st = lambda e={}, q_={}, **k: testo(pagine.stato_progetto(base | e, q | q_, **k))

    ok("pubblico, mai mandato altrove", st() == ["Pubblico", "YouTube: pubblicato", "Telegram: non ancora", "TikTok: non ancora"])
    ok("privato: caricato, non «pubblicato»", st({"stato": "privato"})[:2] == ["Privato", "YouTube: caricato"])
    ok("non caricato", st({"id": None, "stato": "montare"})[:2] == ["Non ancora caricato", "YouTube: non ancora"])
    ok("caricamento in fila, in corso", st({"id": None, "stato": "pronto"}, {"lavori": [voce("carica", "coda")]})[1] == "YouTube: in fila"
       and st({"id": None, "stato": "corso", "vero": "pronto"}, {"lavori": [voce("carica", "in_corso")]})[1] == "YouTube: in caricamento")
    ok("caricamento fallito o incerto: detto", st({"id": None, "stato": "pronto"}, {"voci": [voce("carica", "errore")]})[1] == "YouTube: caricamento non riuscito"
       and st({"id": None, "stato": "pronto"}, {"voci": [voce("carica", "incerto")]})[1] == "YouTube: non si sa")
    ok("file rovinato: niente stati inventati", st({"id": None, "problema": "x", "stato": "controllare"})[:2] == ["Visibilità non letta", "YouTube: non si sa"])
    ok("non piu' su YouTube", st({"stato": "sparito"})[:2] == ["Non più su YouTube", "YouTube: non c'è più"])
    ok("stato solo «su YouTube»: visibilita' non letta", st({"stato": "youtube"})[:2] == ["Visibilità non letta", "YouTube: caricato"])
    g = lambda s: (U / "stati_canale.json").write_text(json.dumps({"ora": 1, "video": {}, "programmati": {"AAAAAAAAAA1": s}}))
    g("2099-01-31T08:00:00Z"); x = st({"stato": "privato"})
    ok(f"programmato con la data {x}", x[0] == "Programmato: 31/1 alle 09:00" and x[1] == "YouTube: programmato")
    g("2020-01-01T08:00:00Z"); ok("data passata: non si dice ne' programmato per dopo ne' pubblico", st({"stato": "privato"})[0] == "Programmato: data passata, da rileggere"); (U / "stati_canale.json").unlink()
    canale = {"ora": 1000, "video": {"AAAAAAAAAA1": {"stato": "non_in_elenco"}}}
    ok("non in elenco dall'elenco del canale, se piu' nuovo", st(canale=canale)[:2] == ["Non in elenco", "YouTube: pubblicato"] and st({"stato_ora": 2000}, canale=canale)[0] == "Pubblico")

    tg = lambda e={}, q_={}, **k: st(e, q_, **k)[2]
    ok("Telegram: si', ignoto, tolto", (tg({"telegram": True}), tg({"telegram": None}), tg(tolti={"AAAAAAAAAA1"})) == ("Telegram: pubblicato", "Telegram: non si sa se è uscito", "Telegram: post tolto"))
    ok("Telegram: in fila, da solo, fallito", (tg(q_={"lavori": [voce("telegram", "coda")]}), tg(q_={"seguiti": {"v": {"anche": ["telegram"]}}}), tg(q_={"voci": [voce("telegram", "errore")]}))
       == ("Telegram: in fila", "Telegram: parte da solo", "Telegram: non riuscito"))
    ok("Telegram: «togli» dall'esito ignoto non dice «pubblicato»", tg({"telegram": True}, {"voci": [voce("togli", "incerto")]}) == "Telegram: non si sa se il post è stato tolto")

    k = lambda s=None, q_={}, e={}, **v: (st({"tiktok": tt(s, **v) if s else None} | e, q_) + [None] * 4)[3]
    attesi = {"pubblicato": "pubblicato", "in_corso": "in uscita", "invio": "esito ignoto", "rotto": "non si sa, registro da guardare", "perso": "non si sa, registro da guardare",
              "errore": "non riuscito", "carico": "non ancora", "annullato": "tolto dalla coda, non uscito", "programmato": "in coda"}
    for s, a in attesi.items():
        ok(f"TikTok {s}", k(s) == f"TikTok: {a}")
    ok("TikTok in coda con l'ora", re.fullmatch(r"TikTok: in coda, esce .+ alle \d\d:\d\d", k("programmato", quando=4e9) or ""))
    ok("TikTok: invio a meta' andato storto", k("carico", storto=True) == "TikTok: non riuscito")
    ok("TikTok: errore che non dice se e' uscito", k("errore", testo="In Buffer non c'è più. Guarda su TikTok se era già uscito.") == "TikTok: non si sa se è uscito")
    ok("TikTok: fila, da solo, copia fallita", (k(q_={"lavori": [voce("tiktok", "in_corso")]}), k(q_={"seguiti": {"v": {"anche": ["tiktok"]}}}), k(q_={"voci": [voce("tiktok", "errore")]}))
       == ("TikTok: in preparazione", "TikTok: parte da solo", "TikTok: non riuscito"))
    ok("TikTok non si applica: orizzontale, lungo, brano", k(e={"verticale": False}) is None and k(e={"secondi": 400}) is None and k(e={"tipo": "brano", "verticale": False}) is None)
    ok("orizzontale gia' andato su TikTok: si dice", k("pubblicato", e={"verticale": False}) == "TikTok: pubblicato")
    x = st(manca={"pronta": True}); ok("manca e copia pronta", x[3:] == ["Manca su TikTok", "Copia pronta"] and 'class="stato d-pronta">Copia pronta' in pagine.stato_progetto(base, q, manca={"pronta": True}))
    ok("senza Buffer: di TikTok niente, ma quello che e' successo resta", len(st(tiktok=False)) == 3 and st({"tiktok": tt("pubblicato")}, tiktok=False)[3] == "TikTok: pubblicato")
    ok("manca ma l'ultima volta e' fallito: resta il fallito", st({"tiktok": tt("errore")}, manca={"pronta": False})[3:] == ["TikTok: non riuscito"])

    # Instagram: si vede solo se e' collegato o se c'e' gia' andato
    ok("Instagram non collegato: niente", not any(x.startswith("Instagram") for x in st()))
    ok("Instagram collegato, mai mandato", st(instagram=True)[4] == "Instagram: non ancora")
    ok("Instagram: pubblicato anche se scollegato", st({"instagram": tt("pubblicato")})[4] == "Instagram: pubblicato")
    ok("Instagram: parte da solo, non TikTok", st(q_={"seguiti": {"v": {"anche": ["instagram"]}}}, instagram=True)[3:] == ["TikTok: non ancora", "Instagram: parte da solo"])
    ok("Instagram: errore che dice di guardare", st({"instagram": tt("errore", testo="In Buffer non c'è più. Guarda su Instagram se era già uscito.")}, instagram=True)[4] == "Instagram: non si sa se è uscito")
    ok("manca su Instagram, una sola «Copia pronta»", st(manca={"pronta": True}, manca_ig={"pronta": True}, instagram=True)[3:] == ["Manca su TikTok", "Manca su Instagram", "Copia pronta"])
    ok("la nota dice le reti collegate", "Telegram, TikTok e Instagram:" in pagine.da_qui(True, True) and "Telegram e Instagram:" in pagine.da_qui(False, True) and "Instagram" not in pagine.da_qui(True))

    # TikTok tolto, Buffer non ha ancora confermato
    no_ = {"tiktok_no": ["v"]}
    x = k("programmato", no_, quando=4e9); ok(f"tolto dalla coda, non confermato {x}", x == "TikTok: lo sto togliendo dalla coda")
    x = k("invio", no_); ok(f"tolto con invio ignoto {x}", x == "TikTok: non si sa, lo sto togliendo")
    # richiesto di nuovo dopo annullato o errore: scheda, pagina del video e frase in cima dicono lo stesso
    di_nuovo = {"seguiti": {"v": {"anche": ["tiktok"], "dopo": True}}}
    import tiktok_pagina
    ok("annullato e richiesto di nuovo: parte da solo", k("annullato", di_nuovo) == "TikTok: parte da solo" and tiktok_pagina.frase(base | {"tiktok": tt("annullato")}, q | di_nuovo, {}) == ("altro", "TikTok parte da solo"))
    e_ = base | {"tiktok": tt("errore")}
    ok("errore e richiesto di nuovo: non riuscito, e niente «parte da solo»", k("errore", di_nuovo) == "TikTok: non riuscito" and tiktok_pagina.attesi(e_, q | di_nuovo) == []
       and tiktok_pagina.frase(e_, q | di_nuovo, {}) == ("altro", "su TikTok non è andata bene") and not tiktok_pagina.dopo_uscita(e_, q | di_nuovo))
    # Telegram mentre manda
    x = tg({"telegram": None}, {"lavori": [voce("telegram", "in_corso")]}); ok(f"Telegram mentre manda {x}", x == "Telegram: in invio")
    ok("Telegram ignoto con l'invio solo in fila: resta «non si sa»", tg({"telegram": None}, {"lavori": [voce("telegram", "coda")]}) == "Telegram: non si sa se è uscito")
    # programmazione cambiata in YouTube Studio, elenco del canale piu' nuovo degli stati
    g("2099-01-31T08:00:00Z")
    c_ = lambda **v_: {"ora": 10000, "video": {"AAAAAAAAAA1": v_}}
    x = st({"stato": "privato"}, canale=c_(stato="privato")); ok(f"programmazione tolta in Studio {x}", x[:2] == ["Privato", "YouTube: caricato"])
    (U / "stati_canale.json").unlink()
    x = st({"stato": "privato"}, canale=c_(stato="programmato", programmato="2099-01-31T08:00:00Z")); ok(f"programmato in Studio {x}", x[:2] == ["Programmato: 31/1 alle 09:00", "YouTube: programmato"])
    ok("elenco piu' vecchio di quello che si e' fatto da qui: non conta", st({"stato": "privato", "stato_ora": 20000}, canale=c_(stato="pubblico"))[0] == "Privato")
    ok("il titolo del gruppo segue l'etichetta", [pagine.gruppo(base | {"stato": s}, c_(stato=v_)) for s, v_ in (("pubblico", "non_in_elenco"), ("pubblico", "privato"), ("privato", "programmato"), ("pubblico", "pubblico"))]
       == ["non_in_elenco", "privato", "privato", "pubblico"] and pagine.gruppo(base | {"stato": "corso"}, c_(stato="privato")) == "corso")
    # cancellato in YouTube Studio
    vuoto = {"ora": 10000, "video": {}}
    x = st({"pubblico_da": 100}, canale=vuoto); ok(f"non piu' nell'elenco del canale {x}", x[:2] == ["Visibilità non letta", "YouTube: non è nell'elenco del canale"] and pagine.gruppo(base | {"pubblico_da": 100}, vuoto) == "controllare")
    ok("appena caricato, non ancora in elenco: resta pubblico", st({"pubblico_da": 9000}, canale=vuoto)[:2] == ["Pubblico", "YouTube: pubblicato"])

    # video del canale
    (U / "telegram_fatti.json").write_text('{"AAAAAAAAAA1": 5, "AAAAAAAAAA2": null}')
    (U / "telegram_tolti.jsonl").write_text('{"video": "AAAAAAAAAA3", "come": "tolto"}\nrotta\n[1]\n{}\n')
    v = lambda i="AAAAAAAAAA9", s="pubblico", **k_: testo(pagine.stato_canale({"id": i, "stato": s} | k_, {}, q, pagine.postati()))
    ok("canale, non fra i progetti: TikTok non compare", v() == ["Pubblico", "YouTube: pubblicato", "Telegram: non mandato da qui"])
    ok("canale: post, ignoto, tolto", (v("AAAAAAAAAA1")[2], v("AAAAAAAAAA2")[2], v("AAAAAAAAAA3")[2]) == ("Telegram: pubblicato", "Telegram: non si sa se è uscito", "Telegram: post tolto"))
    ok("canale: privato, non in elenco", v(s="privato")[:2] == ["Privato", "YouTube: caricato"] and v(s="non_in_elenco")[:2] == ["Non in elenco", "YouTube: pubblicato"])
    ok("canale: programmato", v(s="programmato", programmato="2099-01-31T08:00:00Z")[:2] == ["Programmato: 31/1 alle 09:00", "YouTube: programmato"])
    ok("canale: stato sconosciuto", v(s="altro")[0] == "Visibilità non letta")
    (U / "telegram_fatti.json").write_text("{rotto"); ok("registro di Telegram rotto: non si sa", v("AAAAAAAAAA1")[2] == "Telegram: non si sa se è uscito")
    e = {"AAAAAAAAAA9": base | {"id": "AAAAAAAAAA9", "tiktok": tt("pubblicato")}}
    ok("canale, fra i progetti: anche TikTok", testo(pagine.stato_canale({"id": "AAAAAAAAAA9", "stato": "pubblico"}, e, q, ({}, set())))[3] == "TikTok: pubblicato")
    cp.esito()


# chi c'e' in cima a Canale: id -> (progetto, formato); None = solo sul canale
CASI = {"-AAAAAAAAA2": None, "AAAAAAAAAA1": None, pc.vid(10): "uscito", pc.vid(11): "in_coda", pc.vid(12): "fallito", pc.vid(13): None, pc.vid(14): "ignoto", pc.vid(15): None}


def occhi():
    from playwright.sync_api import sync_playwright
    t, foto = Path("/dati"), Path("/foto") if Path("/foto").is_dir() else None
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180", "-frames:v", "1", "/tmp/m.jpg"], check=True)
    jpg = Path("/tmp/m.jpg").read_bytes()
    pc.mondo(t, jpg); accesso(t / "segreti_pannello/pannello.json")
    y = pc.yt(t)["video"]
    for n, i in enumerate(CASI):
        y[i]["snippet"]["publishedAt"] = f"2026-12-{30 - n:02d}T10:00:00Z"
    y["AAAAAAAAAA1"]["status"]["privacyStatus"] = "private"
    y[pc.vid(12)]["status"] |= {"privacyStatus": "private", "publishAt": "2099-01-31T08:00:00Z"}
    y[pc.vid(13)]["status"]["privacyStatus"] = "unlisted"
    pc.yt(t, video=y)
    os.environ.update(ambiente(t))
    subprocess.run([sys.executable, f"{t}/app/canale.py", "aggiorna"], check=True, capture_output=True, stdin=subprocess.DEVNULL)
    C = t / "uscite/canale"; (C / "copertine").mkdir(parents=True, exist_ok=True)
    e = json.loads((C / "elenco.json").read_text("utf-8"))
    for v in e["video"]:
        v["copertina"] = {"file": "x", "v": "1"}; (C / f"copertine/{v['id']}.jpg").write_bytes(jpg)
    (C / "elenco.json").write_text(json.dumps(e), "utf-8")
    U, adesso = t / "uscite", int(time.time())
    for i, n in CASI.items():
        if n:
            (t / f"progetti/{n}").mkdir(); (U / n).mkdir()
            (t / f"progetti/{n}/video.json").write_text(json.dumps({"formato": "short", "titolo": f"Short {n.replace('_', ' ')}", "descrizione": "x"}))
            (U / n / "video.mp4").write_bytes(b"x"); (U / n / "miniatura.jpg").write_bytes(jpg)
            (U / n / "scheda.json").write_text(json.dumps({"titolo": f"Short {n}", "descrizione": "x", "secondi": 30}))
            (U / n / "caricato.json").write_text(json.dumps({"id": i, "stato": "private" if n == "fallito" else "public", "fatti": ["miniatura", "sottotitoli"]}))
    (U / "stati_canale.json").write_text(json.dumps({"ora": adesso, "video": {}, "programmati": {pc.vid(12): "2099-01-31T08:00:00Z"}}))
    v = lambda s, **k: {"stato": s, "ora": adesso, "quando": None, "link": "", "testo": "", "canale": "prova", "storto": False} | k
    (U / "tiktok_fatti.json").write_text(json.dumps({"uscito": v("pubblicato"), "in_coda": v("programmato", quando="2099-01-31T08:00:00Z", post="p"), "fallito": v("errore", testo="Non è uscito."),
                                                     "ignoto": v("invio", asset="a", org="o", id_canale="c")}))
    (t / "progetti/coperto").mkdir(); (U / "coperto").mkdir()
    (t / "progetti/coperto/video.json").write_text(json.dumps({"formato": "short", "titolo": "Coperto", "descrizione": "x"}))
    (U / "coperto/video.mp4").write_bytes(b"x"); (U / "coperto/miniatura.jpg").write_bytes(jpg)
    (U / "coperto/caricato.json").write_text(json.dumps({"id": pc.vid(13), "stato": "public", "stato_ora": adesso - 7200, "fatti": ["miniatura", "sottotitoli"]}))
    (U / "telegram_fatti.json").write_text(json.dumps({"-AAAAAAAAA2": 7, pc.vid(11): None}))
    (U / "telegram_tolti.jsonl").write_text(json.dumps({"video": pc.vid(10), "messaggio": 3, "ora": adesso, "come": "tolto"}) + "\n")
    (t / "pronto").touch()
    import urllib.request
    for n in range(300):                                 # la pagina parte quando c'e' «pronto»
        try:
            urllib.request.urlopen("http://localhost:8000/", timeout=5); break
        except urllib.error.HTTPError:
            break
        except OSError:
            time.sleep(.2)
    qui, guai = "http://localhost:8000", []
    # id (o progetto) -> le etichette che si devono leggere sulla scheda
    canale = {"-AAAAAAAAA2": ["Pubblico", "YouTube: pubblicato", "Telegram: pubblicato"], "AAAAAAAAAA1": ["Privato", "YouTube: caricato", "Telegram: non ancora"],
              pc.vid(10): ["Pubblico", "YouTube: pubblicato", "Telegram: post tolto", "TikTok: pubblicato"],
              pc.vid(11): ["Pubblico", "YouTube: pubblicato", "Telegram: non si sa se è uscito", "TikTok: in coda, esce 31/1 alle 09:00"],
              pc.vid(12): ["Programmato: 31/1 alle 09:00", "YouTube: programmato", "Telegram: non ancora", "TikTok: non riuscito"],
              pc.vid(13): ["Non in elenco", "YouTube: pubblicato", "Telegram: non ancora"], pc.vid(14): ["Pubblico", "YouTube: pubblicato", "Telegram: non ancora", "TikTok: esito ignoto"],
              pc.vid(15): ["Pubblico", "YouTube: pubblicato", "Telegram: non mandato da qui"]}
    progetti = {"nuovo": ["Non ancora caricato", "YouTube: non ancora", "Telegram: non ancora"], "privato": canale["AAAAAAAAAA1"], "pubblico": canale["-AAAAAAAAA2"],
                "coperto": canale[pc.vid(13)][:2] + ["Telegram: non ancora"], "uscito": canale[pc.vid(10)], "fallito": canale[pc.vid(12)], "rotto": ["Visibilità non letta", "YouTube: non si sa", "Telegram: non ancora"]}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate([(360, 780), (1200, 850)]):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
            pg = cx.new_page()
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda x: guai.append(str(x)))
            pg.goto(qui); pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", cp.PAROLA); pg.fill("[name=codice]", cp.codice(giro)); pg.click("button:text('Entra')")
            pg.wait_for_selector("button.esci")
            for nome, via, attese, link in (("canale", "/", canale, "/canale/"), ("progetti", "/progetti", progetti, "/v/"), ("playlist", "/playlist/PLuno", {pc.vid(9): None}, "/canale/")):
                r = pg.goto(qui + via); pg.wait_for_load_state("load")
                testate = r.headers
                ok(f"{w} {nome}: 5 header, CSP col nonce", all(x in testate for x in ("strict-transport-security", "content-security-policy", "x-content-type-options", "referrer-policy", "permissions-policy")) and "nonce-" in testate["content-security-policy"])
                for i, a in attese.items():
                    x = pg.locator(f".video a[href='{link}{i}'] .etichette > .stato").all_inner_texts()
                    ok(f"{w} {nome} {i}: {x}", x == a if a else len(x) >= 3)
                nota = pg.locator("p.nota", has_text="si sa solo di quello che è passato da questo programma").count()
                ok(f"{w} {nome}: la nota su Telegram e TikTok", nota == 1)
                if nome == "progetti":
                    s = pg.locator("section", has=pg.locator("h2", has_text="Non in elenco su YouTube"))
                    ok(f"{w} non in elenco: sotto il suo titolo e senza timbro", s.locator(f".video a[href='/v/coperto']").count() == 1 and s.locator(".timbro").count() == 0)
                    ok(f"{w} non in elenco: non sta fra i pubblici", pg.locator("section", has=pg.locator("h2", has_text="Pubblici")).locator("a[href='/v/coperto']").count() == 0)
                html = pg.content()
                ok(f"{w} {nome}: niente stili in linea ne' on*=", not re.search(r"<[^>]*\s(style|on\w+)=", html))
                largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                fuori_ = pg.evaluate("[...document.querySelectorAll('.etichette .stato')].filter(s=>{const a=s.getBoundingClientRect(),b=s.closest('li').getBoundingClientRect();return a.right>b.right+1||a.left<b.left-1}).map(s=>s.textContent)")
                ok(f"{w} {nome}: ogni etichetta dentro la sua scheda {fuori_}", not fuori_)
                segni = pg.evaluate("Object.fromEntries([...document.querySelectorAll('.etichette .stato')].map(s=>{const p=getComputedStyle(s,'::before');return [s.className,[p.backgroundImage,p.backgroundColor,p.boxShadow,p.borderRadius,p.transform,p.width].join('|')]}))")
                ok(f"{w} {nome}: le etichette hanno il loro segno, largo 9px", segni and all(x.endswith("9px") for x in segni.values()))
                if foto:
                    pg.evaluate("(async()=>{document.querySelectorAll('img[loading]').forEach(i=>i.loading='eager');await Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))})()")
                    pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)
            cx.close()
        br.close()
    ok(f"console pulita {guai[:3]}", not guai)
    cp.esito()


def servi():
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    os.execvpe(sys.executable, [sys.executable, "/pannello/web.py"], os.environ | ambiente(t))


def fuori():
    qui = Path(__file__).resolve().parent
    tmp, sigla = Path(tempfile.mkdtemp(prefix="etichette")), f"etichette_{os.getpid()}"
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=512m,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
              "-e", "SICUREZZA_LOG=/tmp/sicurezza.log", "-e", "AVVISI_ERRORI=false", "-v", f"{qui.parent / 'pannello'}:/pannello:ro", "-v", f"{qui}:/tests:ro", "-v", f"{qui.parent / 'app'}:/app:ro"]

    def parte(nome, immagine, *altro):
        return subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, IO, nome],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    tot, servo = [0, 0], None
    try:
        tmp.chmod(0o777)
        pezzi = {"pagina": parte("pagina", cp.PAGINA, "--network", "none")}
        servo = parte("servi", cp.PAGINA, "--network", "none", "-v", f"{tmp}:/dati")
        for _ in range(100):
            if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_servi"], capture_output=True, text=True).stdout.strip() == "true":
                break
            time.sleep(.2)
        foto = ["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []
        pezzi["occhi"] = parte("occhi", cp.STUDIO, "--network", f"container:{sigla}_servi", "-v", f"{tmp}:/dati", *foto)
        for nome, p in pezzi.items():
            try:
                o = p.communicate(timeout=600)[0]
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "rm", "-f", f"{sigla}_{nome}"], capture_output=True); o = p.communicate()[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{nome}: {u[0] if u else 'NON FINITO'}", flush=True)
            if p.returncode or not u:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-4000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
    finally:
        for x in ("pagina", "occhi", "servi"):
            subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True)
        if servo:
            o = servo.communicate()[0]
            if tot[0] != tot[1]:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-1500:])
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{tot[0]}/{tot[1]} verdi")
    sys.exit(tot[0] != tot[1])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"pagina": pagina, "servi": servi, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
