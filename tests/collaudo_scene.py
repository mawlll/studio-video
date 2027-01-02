"""Scene tolte e aggiunte, dal PC:  python tests/collaudo_scene.py  (un minuto circa; stesse variabili di collaudo_pannello.py: PANNELLO_IMG, STUDIO, FOTO).
Un contenitore senza rete: le regole (pagina e bozza.py), poi pagina e operaio veri usati con un browser vero a 360 e 1200 px."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
QUI = Path(__file__).resolve().parent


def fuori():
    """Le regole dove sta la pagina; poi la pagina in un contenitore e, sulla stessa rete interna, operaio e browser in un altro (come collaudo_pannello.py)."""
    casa = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve()
    sigla = f"scene_prova_{os.getpid()}"
    tmp = Path(tempfile.gettempdir()) / f"{sigla}_{os.urandom(4).hex()}"
    tmp.mkdir(); tmp.chmod(0o777)
    foto = ["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []
    studio, pagina = os.environ.get("STUDIO", "youtube-studio:latest"), os.environ.get("PANNELLO_IMG") or os.environ.get("PAGINA") or "youtube-pannello:latest"
    chiuso = ["--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp", "-e", "AVVISI_ERRORI=false",
              "-e", "SICUREZZA_LOG=/tmp/s.log", "-v", f"{casa}:/pannello:ro", "-v", f"{QUI.parent / 'app'}:/app:ro", "-v", f"{QUI}:/tests:ro"]
    parte = lambda nome, immagine, *altro: ["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, "/tests/collaudo_scene.py", nome]
    amb, male = os.environ | {"MSYS_NO_PATHCONV": "1"}, 0
    try:
        male |= subprocess.run(parte("regole", pagina, "--network", "none"), env=amb, timeout=300).returncode
        subprocess.run([*parte("servi", pagina, "--network", "none", "-d", "-v", f"{tmp}:/dati")], env=amb, check=True, capture_output=True)
        male |= subprocess.run(parte("browser", studio, "--network", f"container:{sigla}_servi", "-v", f"{tmp}:/dati", *foto), env=amb, timeout=600).returncode
        r = subprocess.run(["docker", "logs", f"{sigla}_servi"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if "Traceback" in r.stdout + r.stderr:
            male = 1; print("ROSSO la pagina ha un errore nei registri", (r.stdout + r.stderr)[-2000:])
    finally:
        [subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True) for x in ("regole", "servi", "browser")]
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(male)


INVITO = "Se il video ti è piaciuto, iscriviti al canale e metti mi piace."
FRASI = ["La moka si pulisce con sola acqua.", "La guarnizione va controllata ogni mese.", "Il filtro si asciuga all'aria.", INVITO]


def scene(frasi=FRASI, cerca=True):
    return [{"tipo": "titolo", "titolo": "Iscriviti e metti mi piace" if x == INVITO else f"Titolo {i}", "sotto": "", "voce": x} | ({"cerca": f"moka {i}"} if cerca else {}) for i, x in enumerate(frasi, 1)]


def copione(frasi=FRASI, **k):
    return {"formato": "short", "lingua": "it", "titolo": "Come pulire la moka", "descrizione": "Breve.", "tag": ["moka"], "scene": scene(frasi, **k)}


def foto(k, **x):
    return {"tipo": "foto", "fonte": "commons", "id": str(k), "titolo": f"Foto {k}", "autore": "Ada", "pagina": f"https://commons.wikimedia.org/?curid={k}", "licenza": "CC0", "licenza_url": "", "credito": False,
            "file": f"s{k}_commons_{k:08x}.jpg"} | x


def con_immagini(casa, video, sfondi, **speciali):
    """Il progetto con una foto scelta per ogni scena."""
    (casa / "immagini").mkdir(parents=True)
    (casa / "video.json").write_text(json.dumps(video, ensure_ascii=False), "utf-8")
    scelte = {}
    for i, s in enumerate(video["scene"], 1):
        v = foto(i) | speciali.get(f"s{i}", {})
        scelte[str(i)] = v | {"chiave": sfondi.chiave(video, s)} | ({"detta": sfondi.detta(s)} if v["fonte"] == "mio" else {})
        (casa / "immagini" / v["file"]).write_bytes(b"\xff\xd8\xff" + bytes([i]) * 40)
    (casa / "immagini/fonti.json").write_text(json.dumps({"versione": 1, "scritto": "x", "scene": scelte, "scartate": ["commons:9"]}), "utf-8")


def modulo(f, **k):
    """I campi che la pagina manderebbe per il foglio `f`."""
    v = f["video"]
    m = {"titolo": v["titolo"], "descrizione": v["descrizione"], "formato": v["formato"], "lingua": v["lingua"], "tag": ", ".join(v["tag"]), "nome": f["nome"], "base": f["base"] or "",
         "impronta": f["impronta"], "invito_qui": "si"} | ({"invito": "si"} if f["invito"] else {})
    for i, (s, o) in enumerate(zip(v["scene"], f["orig"]), 1):
        m |= {f"s{i}_tipo": s["tipo"], f"s{i}_orig": "nuova" if o is None else str(o)} | {f"s{i}_{x}": "\n".join(y) if isinstance(y, list) else y for x, y in s.items() if x != "tipo"}
    return m | k


def regole():
    import ai, bozza, progetto, sfondi, scrivi
    from collaudo_pannello import ok
    P = progetto.PROGETTI
    # l'invito che scrive il programma, in ogni lingua e forma, lo riconosce anche la pagina
    persi = [x for l, (lunga, breve, scritta, _) in ai.INVITI.items() for x in [*lunga, *breve, *scritta] if not scrivi.invita({"voce": x})]
    ok(f"pagina e app d'accordo su cos'e' un invito {persi[:4]}", not persi)
    f = {"base": None, "video": copione(), "nome": "x", "file": False, "invito": True, "orig": [0] * 4, "impronta": ""}
    voci = lambda g: [s["voce"] for s in g["video"]["scene"]]
    g, detto = scrivi.cambia_scene(f, "togli:2"); ok("tolta la seconda: restano le altre, invito acceso", voci(g) == [FRASI[0], FRASI[2], FRASI[3]] and g["invito"] and g["orig"] == [0, 0, 0] and len(f["video"]["scene"]) == 4)
    g, detto = scrivi.cambia_scene(f, "togli:4"); ok("tolto l'invito: casella spenta e detto", g["invito"] is False and "non lo rimetto" in detto)
    g, detto = scrivi.cambia_scene(f, "agg:0:elenco"); ok("aggiunta in testa, vuota", g["video"]["scene"][0] == {"tipo": "elenco", "titolo": "", "punti": [], "voce": "", "cerca": "", "cerca_it": ""} and g["orig"][0] is None and "dopo l'invito" not in detto)
    g, detto = scrivi.cambia_scene(f, "agg:4:titolo"); ok("aggiunta dopo l'invito: lo si dice", g["orig"][4] is None and "dopo l'invito" in detto)
    g2, _ = scrivi.cambia_scene(g, "agg:5:titolo"); g3, detto = scrivi.cambia_scene(g2, "togli:4"); ok("invito con due scene nuove dietro, tolto: spento", g3["invito"] is False)
    g, _ = scrivi.cambia_scene(f | {"invito": None}, "togli:4"); ok("senza casella: resta senza", g["invito"] is None)
    uno = f | {"video": copione(FRASI[:1]), "orig": [0]}
    ok("l'ultima rimasta non si toglie", scrivi.cambia_scene(uno, "togli:1")[0] is None)
    pieno = f | {"video": copione(["a."] * 14), "orig": [0] * 14}
    ok("short: non oltre 14", scrivi.cambia_scene(pieno, "agg:0:titolo")[0] is None and scrivi.cambia_scene(pieno | {"video": pieno["video"] | {"formato": "lungo"}}, "agg:0:titolo")[0])
    ok("richieste storte: no", all(scrivi.cambia_scene(f, x)[0] is None for x in ("togli:0", "togli:9", "agg:9:titolo", "agg:0:codice", "togli:", "agg:-1:titolo")))
    ok("orig storto: modulo rifiutato", scrivi.dal_modulo(modulo(f, s1_orig="../x")) is None)
    ok("il modulo torna come prima", scrivi.dal_modulo(modulo(f))["orig"] == [0] * 4)

    # le immagini seguono la loro scena, sul posto. Senza «cerca»: le parole ricavate cambiano col numero di scene
    for nome, cerca in (("con", True), ("senza", False)):
        v = copione(cerca=cerca); con_immagini(P / nome, v, sfondi, s3={"fonte": "mio", "file": "s3_mio_00000003.jpg"})
        da, segno = [None, 1, 3, 4], bozza.impronta(v["scene"])
        nuova = {"tipo": "titolo", "titolo": "In più", "sotto": "", "voce": "Una cosa in più.", "cerca": "", "cerca_it": ""}
        t = copione(cerca=cerca); t["scene"] = [nuova, t["scene"][0], t["scene"][2], t["scene"][3]]
        r = bozza.salva(nome, t, nome, True, True, da, segno)
        d = json.loads((P / nome / "video.json").read_text("utf-8")); s = sfondi.leggi(P / nome)
        ok(f"{nome}: scene {[x['voce'][:8] for x in d['scene']]}", [x["voce"] for x in d["scene"]] == ["Una cosa in più.", FRASI[0], FRASI[2], INVITO])
        ok(f"{nome}: ogni foto con la sua scena, la nuova senza {({k: x['id'] for k, x in s.items()})}", {k: x["id"] for k, x in s.items()} == {2: "1", 3: "3", 4: "4"})
        ok(f"{nome}: le foto valgono ancora", all(sfondi.vale(d, d["scene"][i - 1], x) for i, x in s.items()))
        ok(f"{nome}: scartate tenute", json.loads((P / nome / "immagini/fonti.json").read_text("utf-8"))["scartate"] == ["commons:9"])
        try:
            bozza.salva(nome, t, nome, True, True, da, segno); ok("stesso foglio mandato due volte: no", False)
        except bozza.Fermo as e:
            ok("stesso foglio mandato due volte: no", "cambiato nel frattempo" in str(e))
    v = copione(); con_immagini(P / "via_mia", v, sfondi, s2={"fonte": "mio", "file": "s2_mio_00000002.jpg"})
    r = bozza.salva("via_mia", v | {"scene": [v["scene"][0], *v["scene"][2:]]}, "via_mia", True, True, [1, 3, 4], bozza.impronta(v["scene"]))
    s = sfondi.leggi(P / "via_mia")
    ok(f"tolta la scena con la foto mia: non passa a un'altra, si dice, il file resta {r['avvisi']}", {k: x["fonte"] for k, x in s.items()} == {1: "commons", 2: "commons", 3: "commons"} and any("resta sul PC" in x for x in r["avvisi"]) and (P / "via_mia/immagini/s2_mio_00000002.jpg").exists())
    # copia con un altro nome: stesse regole
    v = copione(); con_immagini(P / "orig", v, sfondi)
    bozza.salva("copia", v | {"scene": v["scene"][1:]}, "orig", False, True, [2, 3, 4], bozza.impronta(v["scene"]))
    s = sfondi.leggi(P / "copia"); ok(f"copia: rinumerate {({k: x['id'] for k, x in s.items()})}", {k: x["id"] for k, x in s.items()} == {1: "2", 2: "3", 3: "4"} and {k: x["id"] for k, x in sfondi.leggi(P / "orig").items()} == {1: "1", 2: "2", 3: "3", 4: "4"})
    # ripetute
    v = copione(); old = {1: foto(1), 2: foto(1, ripetuta=1), 4: foto(1, ripetuta=1)}
    for i, x in old.items():
        x["chiave"] = sfondi.chiave(v, v["scene"][i - 1])
    a = bozza._spostate(old, v, v | {"scene": v["scene"][1:]}, [2, 3, 4])[0]
    ok(f"ripetuta senza l'originale: resta, non e' piu' ripetuta; le mie copie tornano vuote {a.keys()}", sorted(a) == [1, 3] and not a[1].get("ripetuta") and not a[3].get("ripetuta"))

    # invito finale: tolto non torna; scene dopo l'invito; mai due
    inviti = lambda d: [i for i, s in enumerate(d["scene"], 1) if any(ai.invita(s))]
    leggi = lambda n: json.loads((P / n / "video.json").read_text("utf-8"))
    t = copione(FRASI[:3]); bozza.salva("tolto", t, None, False, False, [0, 0, 0], "")
    ok("tolto con la X: non rimesso", inviti(leggi("tolto")) == [] and leggi("tolto")["invito"] is False and len(leggi("tolto")["scene"]) == 3)
    nuove = lambda *f: [{"tipo": "titolo", "titolo": "Extra", "sotto": "", "voce": x} for x in f]
    for quante in (1, 2, 3):
        t = copione(); t["scene"] += nuove(*[f"Aggiunta {k}." for k in range(quante)])
        r = bozza.salva(f"dopo{quante}", t, None, False, True, [0] * 4 + [None] * quante, "")
        d = leggi(f"dopo{quante}")
        ok(f"{quante} scene dopo l'invito: lui torna in fondo, uno solo {inviti(d)} {r['avvisi']}", inviti(d) == [4 + quante] and len(d["scene"]) == 4 + quante and any("spostato in fondo" in x for x in r["avvisi"]))
    t = copione(); t["scene"] += nuove("Aggiunta a.", "Aggiunta b.")
    bozza.salva("spento", t, None, False, False, [0] * 4 + [None] * 2, ""); ok("invito spento: l'ordine resta quello scelto", inviti(leggi("spento")) == [4] and leggi("spento")["scene"][-1]["voce"] == "Aggiunta b.")
    v = copione(); con_immagini(P / "sposta", v, sfondi)
    t = copione(); t["scene"] += nuove("Aggiunta a.", "Aggiunta b.")
    bozza.salva("sposta", t, "sposta", True, True, [1, 2, 3, 4, None, None], bozza.impronta(v["scene"]))
    d, s = leggi("sposta"), sfondi.leggi(P / "sposta")
    ok(f"progetto gia' fatto: l'invito va in fondo con la sua foto {({k: x['id'] for k, x in s.items()})}", inviti(d) == [6] and {k: x["id"] for k, x in s.items()} == {1: "1", 2: "2", 3: "3", 6: "4"})
    for male, perche in (([1, 1, 3, 4], "doppio"), ([4, 3, 2, 1], "ordine"), ([1, 2, 3, 9], "fuori"), ([1, 2, 3], "corto"), ([1, 2, 3, "4"], "tipo")):
        v = copione(); con_immagini(P / perche, v, sfondi)
        try:
            bozza.salva(perche, v, perche, True, True, male, bozza.impronta(v["scene"])); ok(f"da storto ({perche}): no", False)
        except bozza.Fermo:
            ok(f"da storto ({perche}): no", True)
    for manca in ({"titolo": ""}, {"voce": ""}):
        t = copione(); t["scene"].insert(0, nuove("Ciao.")[0] | manca)
        try:
            bozza.salva("vuota", t, None, False, True, [None, 0, 0, 0, 0], ""); ok(f"nuova incompleta {manca}: no", False)
        except bozza.Fermo as e:
            ok(f"nuova incompleta {manca}: no", "nuova" in str(e) and not (P / "vuota").exists())


def browser(casa):
    """Pagina e operaio veri; un risultato dell'AI gia' pronto e un progetto con le immagini."""
    import sfondi
    from playwright.sync_api import sync_playwright
    from collaudo_pannello import PAROLA, accesso, codice, ok
    t = casa.t
    accesso(t / "segreti_pannello/pannello.json")
    video = copione()
    ids = {360: "1000000000000000360-" + "a" * 16, 1200: "1000000000000001200-" + "a" * 16}
    (t / "coda/esiti/ai").mkdir(exist_ok=True)
    voce = lambda i: {"id": i, "azione": "scrivi", "chi": "a" * 8, "nome": "Finto", "stato": "fatto", "testo": "", "nota": "", "compito": "copione", "inizio": time.time(), "fine": time.time()}
    (t / "coda/esiti/ai.json").write_text(json.dumps({"voci": [voce(i) for i in ids.values()]}))
    for i in ids.values():
        (t / f"coda/esiti/ai/{i}.json").write_text(json.dumps({"dati": {"compito": "copione", "id": "a" * 8, "dati": {"argomento": "moka", "formato": "short", "secondi": 40, "lingua": "it"}}, "foglio": None,
                                                              "risposta": {"ok": True, "risultato": {"video": video, "invito": True}, "modello": "finto", "nome": "Finto", "secondi": 1, "token_entrata": 1, "token_uscita": 1}}))
    for w in ids:
        con_immagini(t / f"progetti/fatto_{w}", video, sfondi)
    casa.accendi()
    (t / "pronto").touch()
    foto_in = Path("/foto") if Path("/foto").is_dir() else None
    base = "http://localhost:8000"
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            for giro, (w, h) in enumerate(((360, 740), (1200, 800))):
                cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
                pg = cx.new_page()
                guai = []
                pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e)))
                pg.set_default_timeout(20000)
                for _ in range(80):
                    try:
                        pg.goto(base + "/"); break
                    except Exception:
                        time.sleep(.25)
                pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.fill("[name=codice]", codice(giro)); pg.click("button"); pg.wait_for_selector("header"); guai.clear()
                tocca = (lambda s: pg.tap(s)) if w < 500 else (lambda s: pg.click(s))
                quante = lambda: pg.locator("fieldset.scena").count()
                voci = lambda: [pg.input_value(f"textarea[name=s{i}_voce]") for i in range(1, quante() + 1)]

                def carica(selettore):
                    with pg.expect_navigation():
                        tocca(selettore)
                    pg.wait_for_load_state("load")

                def misure(nome):
                    largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                    corti = pg.evaluate("[...document.querySelectorAll('.togli summary,.aggiungi summary,.togli button,.aggiungi button')].filter(b=>b.checkVisibility()&&(b.offsetHeight<44||b.offsetWidth<44)).map(b=>b.outerHTML.slice(0,80))")
                    ok(f"{w} {nome}: tutto da dito {corti[:2]}", not corti)
                    foto_in and pg.screenshot(path=foto_in / f"{w}_{nome}.png", full_page=True)

                r = pg.goto(base + f"/ai/{ids[w]}"); testata = r.headers
                ok(f"{w} i cinque header", all(testata.get(x) for x in ("strict-transport-security", "content-security-policy", "x-content-type-options", "referrer-policy", "permissions-policy")))
                ok(f"{w} una X per scena e un «Aggiungi» fra tutte", quante() == 4 and pg.locator(".togli").count() == 4 and pg.locator(".aggiungi").count() == 5)
                misure("1_copione")
                pg.fill("[name=s1_voce]", "Corretta da me.")
                tocca(".togli summary >> nth=1"); ok(f"{w} la X chiede prima di togliere", quante() == 4 and "Togliere la scena 2" in pg.inner_text("#scena-2") and pg.locator("#scena-2 button").is_visible()); misure("2_conferma")
                tocca(".togli summary >> nth=1"); ok(f"{w} richiusa: non si toglie", quante() == 4 and not pg.locator("#scena-2 button").is_visible())
                tocca(".togli summary >> nth=1"); carica("#scena-2 button")
                ok(f"{w} tolta, la correzione resta {voci()}", voci() == ["Corretta da me.", FRASI[2], INVITO] and pg.is_checked("[name=invito]"))
                ok(f"{w} la pagina torna li' (posto {pg.evaluate('scrollY')})", pg.evaluate("scrollY") > 0 and pg.url.endswith("#posto-1"))
                tocca(".togli summary >> nth=2"); ok(f"{w} sull'invito: la conferma lo dice", "non lo rimetto" in pg.inner_text("#scena-3")); carica("#scena-3 button")
                ok(f"{w} tolto l'invito: casella spenta", quante() == 2 and not pg.is_checked("[name=invito]") and "non lo rimetto" in pg.inner_text(".fatto_scena"))
                tocca("#posto-0 summary"); misure("3_aggiungi"); carica("#posto-0 button[value='agg:0:elenco']")
                tocca("#posto-3 summary"); carica("#posto-3 button[value='agg:3:titolo']")
                ok(f"{w} due nuove vuote, in testa e in fondo {voci()}", voci() == ["", "Corretta da me.", FRASI[2], ""] and pg.input_value("[name=s1_punti]") == "" and pg.input_value("[name=s4_titolo]") == "")
                pg.fill("[name=s1_titolo]", "Prima di tutto"); pg.fill("[name=s1_punti]", "acqua\nniente sapone"); pg.fill("[name=s1_voce]", "Due cose da sapere.")
                nome = f"bozza_{w}"; pg.fill("[name=nome]", nome); misure("4_nuove")
                carica("button[value=salva_solo]:not([hidden])")
                ok(f"{w} salvare con una scena vuota: no, e dice quale", "La scena 4 è nuova" in pg.inner_text(".allarme") and not (t / f"progetti/{nome}").exists() and quante() == 4 and pg.input_value("[name=s1_titolo]") == "Prima di tutto")
                # si esce senza salvare: la bozza del browser rimette anche le scene tolte e aggiunte
                pg.fill("[name=s4_titolo]", "Per finire"); pg.fill("[name=s4_voce]", "Buon caffè."); pg.wait_for_timeout(600)
                pg.once("dialog", lambda d: d.accept())
                pg.goto(base + f"/ai/{ids[w]}"); pg.wait_for_load_state("load")
                ok(f"{w} tornati al copione di prima: intero, e la bozza si offre", quante() == 4 and voci() == FRASI and "Avevi tolto o aggiunto" in pg.inner_text(".bozza")); misure("5_bozza")
                carica("button:text('Rimetti le scene come le avevi')")
                ok(f"{w} rimesse {voci()}", voci() == ["Due cose da sapere.", "Corretta da me.", FRASI[2], "Buon caffè."] and not pg.is_checked("[name=invito]") and pg.input_value("[name=s1_punti]") == "acqua\nniente sapone")
                pg.fill("[name=nome]", nome); carica("button[value=salva_solo]:not([hidden])"); pg.wait_for_selector("h1:text('Salvato')")
                d = json.loads((t / f"progetti/{nome}/video.json").read_text("utf-8"))
                ok(f"{w} salvato come si vedeva, senza invito", [s["voce"] for s in d["scene"]] == ["Due cose da sapere.", "Corretta da me.", FRASI[2], "Buon caffè."] and d["scene"][0]["punti"] == ["acqua", "niente sapone"] and d["invito"] is False and "cerca" not in d["scene"][0])

                # un progetto gia' preparato, da rifare: le foto restano attaccate
                n = f"fatto_{w}"; pg.goto(base + f"/scrivi/progetto/{n}"); pg.wait_for_load_state("load")
                tocca(".togli summary >> nth=0"); carica("#scena-1 button")
                tocca("#posto-3 summary"); carica("#posto-3 button[value='agg:3:titolo']")
                ok(f"{w} dopo l'invito: lo si dice subito", "dopo l'invito" in pg.inner_text(".fatto_scena"))
                pg.fill("[name=s4_titolo]", "Ancora una"); pg.fill("[name=s4_voce]", "Un consiglio in più.")
                pg.check("[name=sopra]") if pg.locator("[name=sopra]").count() else None
                carica("button[value=salva_solo]:not([hidden])")
                if not pg.locator("h1:text('Salvato')").count() and pg.locator("[name=sopra]").count():
                    pg.check("[name=sopra]"); carica(".allarme button[value=salva_solo]")
                pg.wait_for_selector("h1:text('Salvato')"); misure("6_salvato")
                d = json.loads((t / f"progetti/{n}/video.json").read_text("utf-8")); s = sfondi.leggi(t / f"progetti/{n}")
                ok(f"{w} invito di nuovo in fondo {[x['voce'][:9] for x in d['scene']]}", [x["voce"] for x in d["scene"]] == [FRASI[1], FRASI[2], "Un consiglio in più.", INVITO])
                ok(f"{w} foto al posto giusto {({k: x['id'] for k, x in s.items()})}", {k: x["id"] for k, x in s.items()} == {1: "2", 2: "3", 4: "4"})
                ok(f"{w} nessun errore nella pagina (CSP compresa) {guai[:3]}", not [x for x in guai if "409" not in x])
                cx.close()
            br.close()
    finally:
        casa.uccidi(); casa.m and casa.m.kill()
    registri = (t / "operaio.log").read_text("utf-8", errors="replace")
    ok(f"nessun errore nei registri {registri[registri.find('Traceback'):][:1500] if 'Traceback' in registri else ''}", "Traceback" not in registri)


def dentro(quale):
    sys.path.insert(0, str(QUI))
    import collaudo_pannello as P
    if quale == "servi":                                  # la pagina vera, sulla copia che prepara «browser»
        t = Path("/dati")
        while not (t / "pronto").exists():
            time.sleep(.1)
        os.execve(sys.executable, [sys.executable, "/pannello/web.py"], os.environ | P.ambiente(t))
    if quale == "regole":
        t = Path(tempfile.mkdtemp())
        os.environ.update(P.ambiente(t))
        [(t / x).mkdir(parents=True) for x in ("progetti", "uscite", "coda/esiti")]
        sys.path[:0] = ["/pannello", "/app"]
        regole()
    else:
        sys.path[:0] = ["/pannello", "/app"]
        import collaudo_da_solo as D

        class Qui(D.Casa):                                # la stessa copia finta, nella cartella che vede anche la pagina
            def __init__(self):
                vera, tempfile.mkdtemp = tempfile.mkdtemp, lambda *a, **k: "/dati"
                try:
                    super().__init__()
                finally:
                    tempfile.mkdtemp = vera
        browser(Qui())
    P.esito()


if __name__ == "__main__":
    try:
        dentro(sys.argv[1]) if sys.argv[1:] else fuori()
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc(); sys.stdout.flush(); os._exit(1)
