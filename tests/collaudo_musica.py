"""La libreria della musica, dal PC:  python tests/collaudo_musica.py  (un minuto circa; stesse variabili di collaudo_pannello.py).
Tre parti senza rete: «brani» (musicista.py con ffmpeg vero e file ostili, poi il montaggio), «pagina» (caricamento e cancelli), «occhi» (browser a 360 e 1200 punti)."""
import http.client, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_collegamenti as C
from collaudo_pannello import PAROLA, ambiente, dati, esito, ok, parla

FF = ["ffmpeg", "-v", "error", "-y"]


def ff(*a):
    subprocess.run([*FF, *map(str, a)], check=True)


def parlante(m, guai):
    """Gli errori del filo della musica si vedono qui, non in un registro finto."""
    import traceback
    m.SERVE = 1 << 20; m.log.error = lambda *a, **k: (guai.append(str(a)), traceback.print_exc())      # il disco finto delle prove e' piccolo


def prepara(t):
    for x in ("musica", "coda/musica"):
        (t / x).mkdir(parents=True, exist_ok=True)
    os.environ["MUSICA"] = f"{t}/musica"


def scena(t, nome, **d):
    p = t / "progetti" / nome; p.mkdir(exist_ok=True)
    (p / "video.json").write_text(json.dumps({"formato": "short", "titolo": "Il faro", "descrizione": "D", "tag": [], "scene": [{"tipo": "titolo", "titolo": "A", "secondi": 6}]} | d))
    return p


VOCE_ESEMPIO = "0123456789abcdef0123"


def leggio(p, secondi=9):
    """Una «voce» come quelle di app/voce.py (24 kHz, un canale, 16 bit): sillabe di tono, con una pausa a 5 secondi."""
    p.parent.mkdir(exist_ok=True); ff("-f", "lavfi", "-i", f"aevalsrc='0.4*sin(2*PI*300*t)*abs(sin(2*PI*2*t))*(1-between(t,5,5.4))':s=24000:d={secondi}", "-ac", "1", "-c:a", "pcm_s16le", p)


def serie_montatore(t, chiedi, sorgente):
    """Il brano predefinito, lato montatore: lo scrive solo lui, e solo se brano e volume sono buoni."""
    import comune; F = t / "musica/predefinito.json"
    e = chiedi({"cosa": "aggiungi", "titolo": "Di serie"}, sorgente); n = next(iter(comune.brani())); ok("predefinito: all'inizio nessuno", e["ok"] and comune.predefinito() is None and not F.exists())
    for y in (float("nan"), float("inf"), 0.04, 0.81, "0.3", True, None, [0.3], 10 ** 400):
        e = chiedi({"cosa": "predefinito", "brano": n, "volume": y}); ok(f"predefinito, volume {str(y)[:9]!r}: rifiutato", not e["ok"] and not F.exists())
    for y in ("a" * 16, "../../progetti", 7, None, n + "\n"):
        e = chiedi({"cosa": "predefinito", "brano": y, "volume": 0.3}); ok(f"predefinito, brano {y!r}: rifiutato", not e["ok"] and not F.exists())
    e = chiedi({"cosa": "predefinito", "brano": n, "volume": 0.3}); ok(f"predefinito: scritto ({e['testo']})", e["ok"] and comune.predefinito() == {"brano": n, "volume": 0.3, "titolo": "Di serie"})
    chiedi({"cosa": "nome", "brano": n, "titolo": "Altro nome"}); ok("cambia nome: lo segue", comune.predefinito()["titolo"] == "Altro nome")
    buono = F.read_text(); d = json.loads(buono)
    for x in ("{", "[]", "null", "", "[" * 3000, "x" * 5000, *(json.dumps(d | c) for c in ({"brano": "../../x"}, {"brano": 7}, {"brano": None}, {"volume": "0.3"}, {"volume": float("nan")}, {"volume": 1.5}, {"volume": True}, {"titolo": 3}))):
        F.write_text(x); ok(f"file rovinato: nessun predefinito {x[:40]!r}", comune.predefinito() is None)
    F.unlink(); F.symlink_to(t / "musica" / f"{n}.json"); ok("un collegamento al suo posto: nessuno", comune.predefinito() is None); F.unlink(); F.mkdir(); ok("una cartella al suo posto: nessuno", comune.predefinito() is None); F.rmdir()
    F.write_text(buono); e = chiedi({"cosa": "elimina", "brano": n}); p = comune.predefinito(); ok(f"eliminato: detto, e nessun predefinito ({e['testo']})", e["ok"] and "Era il predefinito" in e["testo"] and p["brano"] == "" and p["titolo"] == "Altro nome")
    chiedi({"cosa": "aggiungi", "titolo": "Di nuovo"}, sorgente); ok("lo stesso file ricaricato non torna predefinito da solo", n in comune.brani() and comune.predefinito()["brano"] == "")
    chiedi({"cosa": "predefinito", "brano": n, "volume": 0.05}); (t / f"musica/{n}.m4a").unlink(); ok("file sparito a mano: nessun predefinito", comune.predefinito()["brano"] == "")
    e = chiedi({"cosa": "togli_predefinito"}); ok("tolto", e["ok"] and comune.predefinito() is None and not F.exists()); ok("tolto due volte: niente di rotto", chiedi({"cosa": "togli_predefinito"})["ok"]); (t / f"musica/{n}.json").unlink()


COPIONE_ID = "1700000000000000000-00000000000000aa"


def copione(t, titolo="Il gatto"):
    """Un copione appena scritto dall'AI, come lo lascia l'operaio: da qui nasce ogni video nuovo."""
    import comune
    v = {"formato": "short", "lingua": "it", "titolo": titolo, "descrizione": "D", "tag": ["a"], "scene": [{"tipo": "titolo", "titolo": "Gatto", "voce": "Ciao."}]}
    comune.scrivi_json(t / "coda/esiti/ai.json", {"voci": [{"id": COPIONE_ID, "azione": "scrivi", "chi": "ollama", "nome": "Mia", "stato": "fatto", "testo": "", "nota": "", "compito": "copione", "inizio": time.time(), "fine": time.time()}]})
    (t / "coda/esiti/ai").mkdir(exist_ok=True)
    comune.scrivi_json(t / f"coda/esiti/ai/{COPIONE_ID}.json", {"dati": {"id": "ollama", "compito": "copione", "dati": {"argomento": "x", "formato": "short"}}, "foglio": None,
                                                                "risposta": {"ok": True, "modello": "m", "nome": "Mia", "secondi": 1, "token_entrata": 1, "token_uscita": 1, "avvisi": [], "risultato": {"video": v}}})


def serie_pagina(t, s, b, g, k):
    """Il brano predefinito visto dalla dashboard: si chiede in fila, e i video nuovi partono con quello."""
    import comune; A, M, R, F = t / "coda/musica", t / "musica", t / "coda/richieste", t / "musica/predefinito.json"
    fa = lambda **m: (s.libera(), s.chiedi("/musica/azione", {"gettone": g} | m, b=b))[1]
    vedi = lambda via="/musica": (s.libera(), s.chiedi(via, b=b))[1]
    fila = lambda: [json.loads(x.read_text()) for x in sorted(A.glob("*.json"))]
    def via():
        [x.unlink() for x in A.iterdir()]
    si = {"cosa": "predefinito", "musica": f"libreria:{k}", "volume_musica": "0.4"}
    p = vedi()[2]; ok("predefinito: nessuno, detto; si sceglie fra i brani caricati", "Adesso: nessuno." in p and f'<option value="libreria:{k}">Onde &lt;b&gt; (1:05)' in p and "Usa per tutti i prossimi video" in p and "Togli il predefinito" not in p and 'name="volume_musica"' in p and "Ascolta voce e musica" in p)
    s.libera(); r = s.chiedi("/musica/azione", si, b=b); ok(f"senza gettone: no ({r[0]})", r[0] == 403 and not fila()); s.libera(); r = s.chiedi("/musica/azione", {"gettone": g} | si); ok("senza sessione: la porta di tutti", r[0] != 303 and not fila())
    s.libera(); r = s.chiedi("/musica/azione", {"gettone": g} | si, b=b, Origin="https://altro.example"); ok(f"altra origine: no ({r[0]})", r[0] == 403 and not fila())
    for c in ({"musica": ""}, {"musica": k}, {"musica": "libreria:../../x"}, {"musica": "/etc/passwd"}, {"musica": f"libreria:{k}\n"}, {"musica": "libreria:" + "a" * 16}, *({"volume_musica": y} for y in ("nan", "0.04", "0.81", "2", "", "1e-1", "0,3", "0.255"))):
        r = fa(**si | c); ok(f"predefinito storto {c}: fermato", r[0] == 409 and not fila())
    ok("senza volume: fermato", fa(cosa="predefinito", musica=f"libreria:{k}")[0] == 409 and not fila())
    r = fa(**si); ok("chiesto al montatore, la pagina non scrive", r[0] == 303 and fila() == [{"cosa": "predefinito", "brano": k, "volume": 0.4}] and not F.exists()); p = vedi()[2]; ok("mentre aspetta: detto, e si aggiorna", "Sto salvando la scelta." in p and "data-attesa" in p and "una richiesta" not in p); ok("e il modulo tiene quello appena scelto", f'<option value="libreria:{k}" selected>' in p and re.search(r'<input type="range"[^>]* value="([^"]*)">', p)[1] == "0.4"); via()
    import musica_pagina; x = musica_pagina.IN_FILA; musica_pagina.IN_FILA = 0; ok("fila piena: detto", fa(**si)[0] == 409 and not fila()); musica_pagina.IN_FILA = x
    r = fa(cosa="togli_predefinito"); ok("togli: in fila", r[0] == 303 and fila() == [{"cosa": "togli_predefinito"}]); via()

    copione(t); nuovo = lambda: vedi(f"/ai/{COPIONE_ID}")
    def stato(r):
        x = r[2]; return r[0], (re.search(r'<select name="musica">.*?<option value="([^"]*)" selected', x) or [0, None])[1], re.search(r'<input type="range"[^>]* value="([^"]*)">', x)[1], "Il brano predefinito" in x
    ok(f"video nuovo senza predefinito: nessuna {stato(nuovo())}", stato(nuovo()) == (200, "", "0.25", False))
    scena(t, "vecchio_", titolo="Vecchio"); scena(t, "proprio_", musica="a.wav"); prima = (t / "progetti/vecchio_/video.json").read_bytes()
    comune.scrivi_json(F, {"brano": k, "volume": 0.4, "titolo": "Onde"}); p = vedi()[2]
    ok("si vede qual e' adesso, col volume", "Adesso: <b>«Onde &lt;b&gt;»</b>, volume Forte, 40." in p and "Togli il predefinito" in p and f'<option value="libreria:{k}" selected>' in p and "È il predefinito" in p)
    ok(f"video nuovo: brano e volume gia' scelti, e detto {stato(nuovo())}", stato(nuovo()) == (200, f"libreria:{k}", "0.4", True))
    ok("un progetto di prima non cambia", stato(vedi("/scrivi/progetto/vecchio_"))[1:] == ("", "0.25", False) and (t / "progetti/vecchio_/video.json").read_bytes() == prima); p = vedi("/scrivi/progetto/proprio_"); ok("audio suo: niente tendina ne' predefinito", p[0] == 200 and 'name="musica"' not in p[2] and "predefinito" not in p[2])
    comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time() + 30, "montaggio": True})
    m = {"gettone": g, "da": COPIONE_ID, "base": "", "nome": "il_gatto", "formato": "short", "lingua": "it", "titolo": "Il gatto", "s1_tipo": "titolo", "s1_titolo": "Gatto", "s1_voce": "Ciao."}
    manda = lambda **c: (s.libera(), s.chiedi("/scrivi/foglio", m | c, b=b))[1]
    def chiesto():
        q = [json.loads(x.read_text()) for x in R.rglob("*.json")]; [x.unlink() for x in R.rglob("*.json")]; return q[0] if len(q) == 1 else q
    for cosa in ("salva", "salva_solo"):
        r, d = manda(cosa=cosa, musica=f"libreria:{k}", volume_musica="0.4"), chiesto(); ok(f"{cosa}: parte col predefinito", r[0] == 303 and d["dati"]["parti"] is (cosa == "salva") and (d["dati"]["video"]["musica"], d["dati"]["video"]["volume_musica"]) == (f"libreria:{k}", .4))
        r, d = manda(cosa=cosa, musica="", volume_musica="0.4"), chiesto(); ok(f"{cosa}, «Nessuna»: resta nessuna", r[0] == 303 and d["dati"]["video"]["musica"] == "" and "volume_musica" not in d["dati"]["video"])
    r = manda(cosa="salva", musica="", nome="NO"); ok(f"foglio tornato indietro: «Nessuna» resta {stato(r)}", stato(r)[:2] == (409, "")); r = manda(cosa="salva", musica=f"libreria:{k}", volume_musica="0.1", nome="NO"); ok("e il volume cambiato resta", stato(r)[:3] == (409, f"libreria:{k}", "0.1"))
    import scrivi
    for mus in ("", f"libreria:{k}"):                    # l'AI riscrive o traduce il foglio: la scelta gia' fatta resta
        f = {"base": None, "video": {"formato": "short", "lingua": "it", "titolo": "A", "descrizione": "", "tag": [], "scene": [{"tipo": "titolo", "titolo": "B", "voce": ""}], "musica": mus}, "nome": "x", "file": False}
        ok(f"riscritto o tradotto: la scelta resta {mus!r}", scrivi.applica(f, "titolo_descrizione_tag", {"titolo": "T", "descrizione": "", "tag": []}, {})["video"]["musica"] == mus and scrivi.applica(f, "traduzione", {"testi": ["A2", "B2"]}, {"a": "en"})["video"]["musica"] == mus)
    for x in ("{", "[]", '{"brano": "../x"}', json.dumps({"brano": k, "volume": 9, "titolo": "x"}), "\x00" * 9000):
        F.write_text(x); p = vedi(); ok(f"file rovinato: pagine intere, nessun predefinito {x[:30]!r}", p[0] == 200 and "Adesso: nessuno." in p[2] and stato(nuovo()) == (200, "", "0.25", False))
    comune.scrivi_json(F, {"brano": "c" * 16, "volume": 0.4, "titolo": "Via <i>"}); p = vedi()[2]; ok("brano eliminato: detto in Musica", "Il predefinito era «Via &lt;i&gt;», ma non c'è più" in p and "Togli il predefinito" in p); r = nuovo(); ok("e nel foglio, che parte senza", stato(r) == (200, "", "0.25", True) and "«Via &lt;i&gt;», non c'è più" in r[2])
    F.unlink(); via(); (t / "coda/esiti/ai.json").unlink(); shutil.rmtree(t / "coda/esiti/ai"); [shutil.rmtree(t / "progetti" / x) for x in ("vecchio_", "proprio_")]


def serie_occhi(pg, w, vedi, t, qui, voce_):
    """Il brano predefinito in un browser vero, con montatore e operaio veri: si sceglie, si ascolta, arriva nel video nuovo, si toglie."""
    ora, scegli = pg.locator("#predefinito .ora"), pg.locator("#predefinito [name=musica]"); P = t / "progetti"
    pg.goto(qui + "/musica"); ok(f"{w} predefinito, senza brani: detto, niente da scegliere", "nessuno" in ora.inner_text() and scegli.is_hidden()); leggio(voce_)
    pg.reload(); pg.set_input_files(".carica input", ["/tmp/Notte_di_mare.mp3", "/tmp/Alba.wav"]); pg.click(".carica button"); pg.wait_for_selector("#brani:not([data-attesa]) li:nth-child(2)")
    ok(f"{w} i brani nuovi entrano nella tendina senza ricaricare", scegli.is_visible() and sorted(x.split(" (")[0] for x in scegli.locator("option").all_text_contents()) == ["Alba", "Notte di mare", "Scegli un brano"])
    ok(f"{w} niente scelto: cursore nascosto", pg.locator("#predefinito .sottofondo").is_hidden())
    pg.select_option("#predefinito [name=musica]", label=next(x for x in scegli.locator("option").all_text_contents() if x.startswith("Alba"))); pg.fill("#predefinito [name=volume_musica]", "0.4")
    tasto = pg.locator("#predefinito [data-ascolto] button"); tasto.click()
    for _ in range(100):
        if pg.evaluate("ascolto !== null"): break
        time.sleep(.1)
    detto = pg.locator("#predefinito [data-ascolto] [role=status]").text_content(); ok(f"{w} si ascolta anche da qui: {detto}", pg.evaluate("ascolto !== null") and "come esempio" in detto and "Questo video" not in detto); vedi("8_predefinito_scelta")
    pg.click("#predefinito button[value=predefinito]"); pg.wait_for_selector("#predefinito .ora:has-text('Alba')"); ok(f"{w} si vede qual e' adesso: {ora.inner_text()!r}", "volume Forte, 40" in ora.inner_text()); pg.wait_for_selector("#brani:not([data-attesa])"); ok(f"{w} e resta scelto nella tendina", scegli.input_value() != "" and pg.input_value("#predefinito [name=volume_musica]") == "0.4"); vedi("9_predefinito")
    def nuovo():
        pg.goto(qui + f"/ai/{COPIONE_ID}"); return pg.eval_on_selector("[name=musica]", "s=>s.selectedOptions[0].textContent"), pg.input_value("[name=volume_musica]"), pg.input_value("[name=nome]")
    def salva(cosa, n):
        pg.click(f"button[value={cosa}]:visible")
        for _ in range(200):
            if (P / n / "video.json").exists(): return json.loads((P / n / "video.json").read_text())
            time.sleep(.1)
        return {}
    x = nuovo(); ok(f"{w} video nuovo: gia' scelti {x}", x[0].startswith("Alba") and x[1] == "0.4" and pg.locator("text=Il brano predefinito è «Alba»").is_visible()); vedi("10_foglio_nuovo"); pg.wait_for_selector("button[value=salva]:not([hidden]):not([disabled])")
    d = salva("salva", x[2]); ok(f"{w} «Salva e fai tutto»: nel progetto {d.get('musica')} {d.get('volume_musica')}", str(d.get("musica")).startswith("libreria:") and d.get("volume_musica") == .4); pg.wait_for_selector("h1:has-text('Salvato')")
    y = nuovo(); pg.select_option("[name=musica]", ""); d = salva("salva_solo", y[2]); ok(f"{w} «Nessuna» per quel video: resta nessuna", y[2] != x[2] and y[0].startswith("Alba") and d.get("titolo") == "Il gatto" and "musica" not in d and "volume_musica" not in d); pg.wait_for_selector("h1:has-text('Salvato')")
    pg.goto(qui + f"/scrivi/progetto/{y[2]}"); ok(f"{w} riaperto: ancora nessuna", pg.input_value("[name=musica]") == "")
    [shutil.rmtree(P / n, ignore_errors=True) for n in (x[2], y[2])]
    def elimina(nome):
        q = pg.locator(f"#brani li:has(h3:text-is('{nome}'))"); q.locator("summary").click(); q.locator("button.via").click(); pg.wait_for_selector(f"#brani:not([data-attesa]):not(:has(h3:text-is('{nome}')))")
    pg.goto(qui + "/musica"); elimina("Alba"); pg.wait_for_selector("#predefinito .ora .allarme"); ok(f"{w} eliminato: detto, senza ricaricare", "non c'è più" in ora.inner_text() and scegli.input_value() == "" and scegli.locator("option").count() == 2); vedi("11_eliminato")
    x = nuovo(); ok(f"{w} video nuovo: parte senza, e lo dice", x[0] == "Nessuna" and pg.locator(".salva .allarme").is_visible())
    pg.goto(qui + "/musica"); pg.click("#predefinito button[value=togli_predefinito]"); pg.wait_for_selector("#predefinito .ora:has-text('nessuno')"); ok(f"{w} tolto", not (t / "musica/predefinito.json").exists())
    pg.wait_for_selector("#brani:not([data-attesa])"); pg.goto(qui + "/musica"); elimina("Notte di mare"); shutil.rmtree(voce_.parent)


def serie_bozza(pg, w, vedi, t, qui):
    """La bozza del foglio non rimette mai il predefinito al posto di una scelta; e «Adesso» si aggiorna anche con un riquadro aperto."""
    import comune; ora, P, Q = pg.locator("#predefinito .ora"), t / "progetti", t / "coda/esiti/collegamenti.json"; prima = Q.read_bytes()
    def predefinito(nome, vol, dopo=None):
        pg.goto(qui + "/musica"); s = pg.locator("#predefinito [name=musica]"); s.select_option(label=next(x for x in s.locator("option").all_text_contents() if x.startswith(nome)))
        pg.fill("#predefinito [name=volume_musica]", vol); pg.click("#predefinito button[value=predefinito]"); pg.wait_for_load_state(); dopo() if dopo else pg.wait_for_selector(f"#predefinito .ora:has-text('{nome}')")
    def elimina(nome):
        pg.goto(qui + "/musica"); q = pg.locator(f"#brani li:has(h3:text-is('{nome}'))"); q.locator("summary").click(); q.locator("button.via").click(); pg.wait_for_selector(f"#brani:not([data-attesa]):not(:has(h3:text-is('{nome}')))")
    def foglio():
        pg.goto(qui + f"/ai/{COPIONE_ID}"); return pg.eval_on_selector("[name=musica]", "s=>s.selectedOptions[0]?.textContent")
    def salva(nome):
        pg.fill("[name=nome]", nome); pg.click("button[value=salva_solo]:visible"); f = P / nome / "video.json"
        for _ in range(200):
            if f.exists(): break
            time.sleep(.1)
        d = json.loads(f.read_text()) if f.exists() else {}; pg.wait_for_selector("h1:has-text('Salvato')"); shutil.rmtree(P / nome, ignore_errors=True); return d
    pg.goto(qui + "/musica"); pg.set_input_files(".carica input", ["/tmp/Notte_di_mare.mp3", "/tmp/Alba.wav"]); pg.click(".carica button"); pg.wait_for_selector("#brani:not([data-attesa]) li:nth-child(2)")
    # un riquadro aperto ferma l'elenco dei brani, non la riga «Adesso»
    def aperto():
        pg.evaluate("document.querySelector('#brani details').open = true"); pg.evaluate("document.querySelector('#brani li [name=titolo]').value = 'Sto scrivendo'")
        for _ in range(100):
            if "Alba" in ora.inner_text(): break
            time.sleep(.1)
        ok(f"{w} riquadro aperto: «Adesso» si aggiorna lo stesso {ora.inner_text()[:40]!r}", "Alba" in ora.inner_text() and (t / "musica/predefinito.json").exists())
        ok(f"{w} e quello che si scrive nel riquadro resta", pg.evaluate("[document.querySelector('#brani details').open, document.querySelector('#brani li [name=titolo]').value]") == [True, "Sto scrivendo"])
        visti = []; conta = lambda r: visti.append(r.url); pg.on("request", conta); time.sleep(4.5); pg.remove_listener("request", conta); ok(f"{w} saputo com'e' finita, non chiede piu' {len(visti)}", not visti)
        pg.evaluate("document.querySelector('#brani details').open = false"); pg.wait_for_selector("#brani:not([data-attesa])"); ok(f"{w} chiuso il riquadro: l'elenco si aggiorna", "È il predefinito" in pg.locator("#brani").text_content())
    predefinito("Alba", "0.4", aperto)
    # «Nessuna» scelta, poi la chiave AI del foglio sparisce
    x = foglio(); chi = pg.locator("#foglio [name=chi] option").evaluate_all("o=>o.filter(x=>x.value&&!x.selected).map(x=>x.value)")[0]; pg.select_option("#foglio [name=chi]", chi); pg.select_option("[name=musica]", ""); pg.fill("[name=titolo]", "Senza musica"); time.sleep(.6)
    d = json.loads(prima); d["collegamenti"] = [y for y in d["collegamenti"] if y["id"] != chi.split()[0]]; comune.scrivi_json(Q, d)
    y = foglio(); c = pg.input_value("#foglio [name=chi]"); ok(f"{w} bozza con «Nessuna» e una chiave sparita: resta nessuna ({x} poi {y}, {chi} poi {c})", x.startswith("Alba") and y == "Nessuna" and c and c != chi and pg.input_value("[name=titolo]") == "Senza musica" and "avevi scelto" not in pg.inner_text(".bozza"))
    d = salva(f"bozza_nessuna_{w}"); ok(f"{w} e si salva senza musica", d.get("titolo") == "Senza musica" and "musica" not in d and "volume_musica" not in d); Q.write_bytes(prima)
    # il brano della bozza viene eliminato: ne' lui ne' il predefinito, e si dice
    foglio(); pg.fill("[name=titolo]", "Brano sparito"); time.sleep(.6); predefinito("Notte di mare", "0.2"); y = foglio(); ok(f"{w} predefinito cambiato: la bozza tiene il suo ({y})", y.startswith("Alba") and pg.input_value("[name=volume_musica]") == "0.4" and "avevi scelto" not in pg.inner_text(".bozza"))
    elimina("Alba"); y = foglio(); detto = pg.inner_text(".bozza"); ok(f"{w} brano della bozza eliminato: nessuna, e detto ({y})", y == "Nessuna" and "Il brano che avevi scelto non c'è più" in detto and pg.input_value("[name=titolo]") == "Brano sparito"); vedi("12_bozza_brano_sparito")
    d = salva(f"bozza_sparito_{w}"); ok(f"{w} e si salva senza il predefinito", d.get("titolo") == "Brano sparito" and "musica" not in d)
    y = foglio(); ok(f"{w} senza bozza il predefinito torna ({y})", y.startswith("Notte di mare") and pg.locator(".bozza").count() == 0)
    pg.goto(qui + "/musica"); pg.click("#predefinito button[value=togli_predefinito]"); pg.wait_for_selector("#predefinito .ora:has-text('nessuno')"); pg.wait_for_selector("#brani:not([data-attesa])"); elimina("Notte di mare")


def brani():
    t = Path(tempfile.mkdtemp()); dati(t); prepara(t); os.environ.update(ambiente(t)); sys.path[:0] = ["/pannello", "/app"]
    import comune, musicista; guasti = []; parlante(musicista, guasti)
    A, M, n = t / "coda/musica", t / "musica", [0]

    def chiedi(d, da=None):
        n[0] += 1; i = f"{time.time_ns()}-{n[0]:016x}"
        if da is not None:
            da(A / f"{i}.audio") if callable(da) else shutil.copy(da, A / f"{i}.audio")
        (A / f"{i}.json").write_text(d if isinstance(d, str) else json.dumps(d)); musicista.giro()
        e = json.loads((M / "esiti.json").read_text())["voci"][-1]
        ok(f"  risposta sua, cartella vuota: {e['testo'][:50]}", e["id"] == i and not list(A.iterdir()) and not list(M.glob(".*")))
        return e
    piu = lambda titolo="Onde", **k: {"cosa": "aggiungi", "titolo": titolo} | k
    f = t / "f"; f.mkdir()
    ff("-f", "lavfi", "-i", "color=red:s=64x64:d=1", "-frames:v", "1", f / "c.png"); ff("-f", "lavfi", "-i", "sine=3000:d=4", "-i", f / "c.png", "-map", "0", "-map", "1", "-metadata", "title=SEGRETO", "-metadata", "comment=SEGRETO", "-disposition:v", "attached_pic", f / "a.mp3")
    e = chiedi(piu("On\nde\u202e <b>"), f / "a.mp3"); b = comune.brani(); k = next(iter(b), "")
    ok(f"mp3 con copertina: dentro {b}", e["ok"] and len(b) == 1 and 3.9 < b[k]["secondi"] < 4.2 and "\u202e" not in b[k]["titolo"] and "\n" not in b[k]["titolo"])
    j = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", M / f"{k}.m4a"], capture_output=True, text=True).stdout; s = json.loads(j)["streams"]
    ok("rifatto: solo AAC, 48 kHz, stereo, senza copertina ne' etichette", [(x["codec_name"], x["sample_rate"], x["channels"]) for x in s] == [("aac", "48000", 2)] and "SEGRETO" not in j)
    e = chiedi(piu(), f / "a.mp3"); ok("due volte lo stesso: detto, non doppio", not e["ok"] and "già" in e["testo"] and len(comune.brani()) == 1)
    for i, (est, cod) in enumerate((("wav", "pcm_s16le"), ("m4a", "aac"), ("flac", "flac"), ("ogg", "libvorbis"), ("opus", "libopus"), ("aac", "aac"), ("aiff", "pcm_s16be"), ("webm", "libopus"))):
        ff("-f", "lavfi", "-i", f"sine={300 + i * 50}:d=3", "-ar", "48000", "-c:a", cod, f / f"x.{est}"); e = chiedi(piu(est), f / f"x.{est}"); ok(f"{est}: entra", e["ok"])
    ff("-f", "lavfi", "-i", "anullsrc", "-t", "3", f / "zitto.wav"); chiedi(piu("silenzio"), f / "zitto.wav")
    ff("-f", "lavfi", "-i", "sine=990:d=3", "-f", "lavfi", "-i", "testsrc=d=3", f / "v.mp4"); e = chiedi(piu("video"), f / "v.mp4"); ok("un video: ne resta l'audio", e["ok"])
    quanti = len(comune.brani())
    # ostili: ffmpeg non deve aprire altro che il file ricevuto
    (t / "segreto.wav").write_bytes((f / "x.wav").read_bytes())
    (f / "hls").write_text(f"#EXTM3U\n#EXT-X-TARGETDURATION:3\n#EXTINF:3,\nfile://{t}/segreto.wav\n#EXT-X-ENDLIST\n"); (f / "concat").write_text(f"ffconcat version 1.0\nfile '{t}/segreto.wav'\n")
    (f / "testo").write_text("ciao " * 500); (f / "vuoto").write_bytes(b""); (f / "rotto").write_bytes((f / "a.mp3").read_bytes()[:60]); ff("-f", "lavfi", "-i", "testsrc=d=2", f / "muto.mp4"); ff("-f", "lavfi", "-i", "sine=500:d=0.3", f / "corto.wav")
    ff("-f", "lavfi", "-i", "sine=2000:d=4", f / "quattro.wav")
    for x in ("hls", "concat", "testo", "vuoto", "rotto", "muto.mp4", "corto.wav"):
        e = chiedi(piu(x), f / x); ok(f"{x}: rifiutato", not e["ok"])
    e = chiedi(piu(), lambda p: p.symlink_to(t / "segreto.wav")); ok("collegamento al posto del file: rifiutato", not e["ok"])
    e = chiedi(piu(), lambda p: os.mkfifo(p)); ok("coda al posto del file: rifiutata, senza fermarsi", not e["ok"])
    for x in ("{", "[]", '"x"', "null", "[" * 3000, {"cosa": "rm"}, piu(altro=1), {"cosa": "elimina", "brano": "../../progetti"}, {"cosa": "elimina", "brano": 7}, {"cosa": "nome", "brano": k, "titolo": " "}, {"cosa": "nome", "brano": k, "titolo": ["a"]}, {"cosa": "aggiungi"}):
        e = chiedi(x); ok(f"richiesta storta: rifiutata {str(x)[:40]}", not e["ok"])
    ok("nessun brano in piu' ne' in meno", len(comune.brani()) == quanti)
    serie_montatore(t, chiedi, f / "quattro.wav")
    e = chiedi({"cosa": "nome", "brano": k, "titolo": "Mare"}); ok("nome cambiato", e["ok"] and comune.brani()[k]["titolo"] == "Mare" and comune.brani()[k]["secondi"] == b[k]["secondi"])
    scena(t, "usa", musica=f"libreria:{k}"); e = chiedi({"cosa": "elimina", "brano": k}); ok(f"usato: non si elimina ({e['testo']})", not e["ok"] and "Il faro" in e["testo"] and k in comune.brani())
    # il montaggio vero
    import progetto, studio
    ff("-f", "lavfi", "-i", "sine=300:d=6", t / "progetti/usa/v.wav")
    def monta(vol=0.4, **d):
        scena(t, "usa", musica=f"libreria:{k}", volume_musica=vol, **d); studio.monta("usa"); return t / "uscite/usa/video.mp4"
    def livello(v, da, hz):
        r = subprocess.run(["ffmpeg", "-ss", str(da), "-t", "1", "-i", str(v), "-af", f"bandpass=f={hz}:w=80,bandpass=f={hz}:w=80,volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(r.split("mean_volume: ")[1].split()[0])
    due = [{"tipo": "titolo", "titolo": "A", "voce": "Ciao a tutti.", "audio": "v.wav"}, {"tipo": "titolo", "titolo": "B", "secondi": 6}]
    v = monta(scene=due); lungo = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v], capture_output=True, text=True).stdout)
    sotto, sola, voce_, coda = livello(v, 3, 3000), livello(v, 8, 3000), livello(v, 3, 300), livello(v, lungo - .9, 3000)
    ok(f"sotto la voce si abbassa: {sotto} contro {sola}", sola - sotto > 5); ok(f"la voce resta davanti: {voce_} contro {sotto}", voce_ - sotto > 10); ok(f"si sente e ricomincia (brano da 4 s, a 8 s c'e')", sola > -45); ok(f"alla fine esce piano: {coda}", sola - coda > 6)
    r = {}
    for vol in (.05, .25, .8):
        v = monta(vol, scene=due); r[vol] = livello(v, 3, 3000), livello(v, 8, 3000), livello(v, 3, 300)
    ok(f"il volume si sente sotto la voce, quanto dice il numero (14 e 10 dB): {r}", abs(r[.25][0] - r[.05][0] - 14) < 1.5 and abs(r[.8][0] - r[.25][0] - 10.1) < 1.5)
    ok("e anche nelle pause", r[.25][1] - r[.05][1] > 5 and r[.8][1] - r[.25][1] > 3); ok(f"al massimo la voce resta davanti: {r[.8][2] - r[.8][0]:.1f} dB", r[.8][2] - r[.8][0] > 6)
    # l'ascolto di prova abbassa la musica come il montaggio: stessi numeri, campione per campione
    from playwright.sync_api import sync_playwright
    import array, base64
    leggio(t / "f/voce.wav", 6); filtro = re.search(r"\[m0\]\[k\](sidechaincompress=[^\[]+)", Path("/app/studio.py").read_text("utf-8"))[1]
    vero = array.array("f", subprocess.run([*FF, "-f", "lavfi", "-i", "aevalsrc=0.5:s=24000:d=6", "-i", str(t / "f/voce.wav"), "-filter_complex", f"[0:a][1:a]{filtro}[a]", "-map", "[a]", "-f", "f32le", "-ac", "1", "-"], check=True, capture_output=True).stdout)
    with sync_playwright() as pw:
        pg = pw.chromium.launch().new_page(); pg.add_script_tag(content=Path("/pannello/statici/musica.js").read_text("utf-8"))
        suo = pg.evaluate("s=>{const v=frase(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);return [...discesa(v)].filter((_,i)=>i%240===0)}", base64.b64encode((t / "f/voce.wav").read_bytes()).decode())
        import math
        da = max(abs(20 * math.log10(max(1e-6, a) / max(1e-6, b * 2))) for a, b in list(zip(suo, vero[::240]))[200:480]); giu = 20 * math.log10(min(suo)); ok(f"ascolto come il montaggio: scarto massimo {da:.2f} dB, scende di {-giu:.1f}", len(suo) == 600 and da < .3 and giu < -8)
        ok("wav rovinati: niente voce, niente errori", pg.evaluate("[[],[82,73,70,70],Array(200).fill(0),[...'RIFF0000WAVEdata9999'].map(c=>c.charCodeAt(0)).concat(Array(90000).fill(1))].every(x=>frase(new Uint8Array(x).buffer)===null)"))
    v = monta(); ok("senza voce: si sente", livello(v, 3, 3000) > -40)
    (t / "uscite/usa/caricato.json").write_text("{}"); e = chiedi({"cosa": "elimina", "brano": k}); ok("video gia' su YouTube: ora si elimina", e["ok"] and k not in comune.brani() and not (M / f"{k}.m4a").exists())
    try:
        (t / "uscite/usa/caricato.json").unlink(); progetto.leggi("usa"); studio.monta("usa"); ok("brano sparito: detto", False)
    except progetto.Errore as e:
        ok(f"brano sparito: detto prima di montare ({e})", "libreria" in str(e))
    # bozza: solo riferimenti di libreria, e la musica propria non si tocca
    import bozza
    x = {"formato": "short", "titolo": "Il faro", "descrizione": "D", "tag": [], "lingua": "it", "scene": [{"tipo": "titolo", "titolo": "A", "voce": "Ciao."}]}
    def salva(nome, base=None, **d):
        try:
            bozza.salva(nome, x | d, base, True); return json.loads((t / f"progetti/{nome}/video.json").read_text())
        except (bozza.Fermo, progetto.Errore) as e:
            return str(e)
    K = "libreria:" + "a" * 16
    d = salva("nuovo", musica=K, volume_musica=0.25); ok(f"salvata nel progetto {d if isinstance(d, str) else ''}", isinstance(d, dict) and d["musica"] == K and d["volume_musica"] == 0.25)
    d = salva("nuovo", "nuovo", musica=""); ok("«Nessuna» la toglie", isinstance(d, dict) and "musica" not in d and "volume_musica" not in d)
    for y in ("/etc/passwd", "libreria:../../x", "a.mp3", 7, K + "\n"):
        d = salva("nuovo", "nuovo", musica=y); ok(f"musica {y!r}: rifiutata", isinstance(d, str))
    for y in (float("nan"), float("inf"), -0.1, 2.01, "0.3", True, [0.3], 10 ** 400):
        d = salva("nuovo", "nuovo", musica=K, volume_musica=y); ok(f"volume {str(y)[:9]!r}: rifiutato", isinstance(d, str) and "olume" in d)
        (t / "progetti/nuovo/video.json").write_text(json.dumps(x | {"volume_musica": y}))
        try: progetto.leggi("nuovo"); ok("e anche dal montaggio", False)
        except progetto.Errore as e: ok("e anche dal montaggio", "volume_musica" in str(e))
        (t / "progetti/nuovo/video.json").write_text(json.dumps(x))
    d = salva("nuovo", "nuovo", musica=K, volume_musica=0.333); ok("un volume fuori dai passi resta", isinstance(d, dict) and d["volume_musica"] == 0.333)
    scena(t, "suo", musica="mia.wav"); (t / "progetti/suo/mia.wav").write_bytes(b"x"); d = salva("suo", "suo", musica=""); ok(f"musica propria del progetto: non si toglie da qui ({d})", isinstance(d, str) and "mia.wav" in (t / "progetti/suo/video.json").read_text())
    # resti di un caricamento interrotto
    v, r = A / f"{1:019d}-{1:016x}.part", A / f"{2:019d}-{2:016x}.part"; v.write_bytes(b"x"); r.write_bytes(b"x"); os.utime(v, (1, 1)); musicista.giro(); ok("resti vecchi via, quelli freschi no", not v.exists() and r.exists())
    vero = os.scandir
    def sparisce(d):
        x = list(vero(d)); r.unlink(missing_ok=True); return x
    musicista.os = type("O", (), {"__getattr__": lambda s, k: sparisce if k == "scandir" else getattr(os, k)})()
    try: musicista.giro(); via = True
    except FileNotFoundError: via = False
    finally: musicista.os = os; r.write_bytes(b"x")
    ok("un arrivo che cambia nome proprio adesso non e' un errore", via); ok(f"nessun guasto {guasti[:2]}", not guasti)
    esito()


def pagina():
    t = C.casa(); prepara(t); s = C.Sito(t); import comune, musica_pagina; musica_pagina.LIBERO = 1 << 20
    A, M, k = t / "coda/musica", t / "musica", "0123456789abcdef"
    (M / f"{k}.m4a").write_bytes(bytes(range(256)) * 8); comune.scrivi_json(M / f"{k}.json", {"titolo": "Onde <b>", "secondi": 65, "aggiunto": 1})
    fuori_ = s.chiedi("/")
    for via in ("/musica", f"/m/{k}"):
        ok(f"fuori: {via} e' la porta di tutti", s.chiedi(via)[2] == fuori_[2])
    b, g, _ = s.entra(); vuota = lambda: not list(A.iterdir())

    def carica(corpo=b"x" * 5000, taglia=False, **h):
        s.libera(); c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20)
        t_ = {"cf-connecting-ip": "198.51.100.9", "Cookie": b, "Origin": "http://localhost:8000", "x-gettone": g, "x-titolo": "Notte%20di%20mare", "content-type": "application/octet-stream"} | h
        c.request("POST", "/musica/carica", corpo, {x: y for x, y in t_.items() if y is not None}); r = c.getresponse(); z = r.status, dict(r.getheaders()), r.read().decode(); c.close(); return z
    ok("senza sessione: porta, niente sul disco", '"ok"' not in carica(Cookie=None)[2] and vuota())
    ok("gettone sbagliato", carica(**{"x-gettone": "no"})[0] == 403 and vuota()); ok("altra origine", carica(Origin="https://altro.example")[0] == 403 and vuota()); ok("senza origine", carica(Origin=None)[0] == 403 and vuota())
    ok("tipo sbagliato", carica(**{"content-type": "application/x-www-form-urlencoded"})[0] == 413 and vuota()); ok("vuoto", carica(b"")[0] == 413 and vuota())
    ok("a pezzi senza lunghezza: no", carica(iter([b"x" * 10]))[0] == 413 and vuota())
    x = musica_pagina.MUSICA_PESO; musica_pagina.MUSICA_PESO = 4000; ok("troppo grande", carica()[0] == 413 and vuota()); musica_pagina.MUSICA_PESO = x
    r = carica(); n = sorted(x.name for x in A.iterdir()); ok(f"arrivato: {r[0]} {n}", r[0] == 200 and json.loads(r[2])["ok"] and len(n) == 2 and (A / n[0]).read_bytes() == b"x" * 5000 and json.loads((A / n[1]).read_text()) == {"cosa": "aggiungi", "titolo": "Notte di mare"})
    ok("header su ogni risposta", all(x in {k.lower() for k in r[1]} for x in ("strict-transport-security", "content-security-policy", "x-content-type-options", "referrer-policy", "permissions-policy")))
    p = s.chiedi("/musica", b=b)[2]; ok("pagina: in preparazione, si aggiorna", "Sto preparando «Notte di mare»" in p and "data-attesa" in p and "Onde &lt;b&gt;" in p and "1:05" in p and 'src="/s/musica.js"' in p); ok("lo script solo qui", "musica.js" not in s.chiedi("/aiuto", b=b)[2])
    import socket                                        # chi stacca a meta' non lascia niente
    c = socket.create_connection(("127.0.0.1", 8000)); c.sendall(f"POST /musica/carica HTTP/1.1\r\nHost: localhost:8000\r\nCookie: {b}\r\nOrigin: http://localhost:8000\r\nx-gettone: {g}\r\ncf-connecting-ip: 198.51.100.9\r\ncontent-type: application/octet-stream\r\ncontent-length: 90000\r\n\r\n".encode() + b"x" * 1000)
    time.sleep(.5); ok("arriva: un file a meta'", len(list(A.glob("*.part"))) == 1); c.close(); time.sleep(.7); ok("staccato: pulito", not list(A.glob("*.part")) and not musica_pagina.in_carico)
    musica_pagina.in_carico += ["a", "b"]; ok("due insieme al massimo", carica()[0] == 429); musica_pagina.in_carico.clear()
    x = musica_pagina.IN_FILA; musica_pagina.IN_FILA = 1; ok("fila piena", carica()[0] == 429); musica_pagina.IN_FILA = x
    x = musica_pagina.LIBERO; musica_pagina.LIBERO = 1 << 60; ok("disco pieno: detto", carica()[0] == 409); musica_pagina.LIBERO = x
    [x.unlink() for x in A.iterdir()]
    r = s.chiedi(f"/m/{k}", b=b); ok("si ascolta", r[0] == 200 and r[1]["content-type"] == "audio/mp4" and r[1]["content-length"] == "2048")
    c = http.client.HTTPConnection("127.0.0.1", 8000); c.request("GET", f"/m/{k}", headers={"Cookie": b, "Range": "bytes=10-19", "cf-connecting-ip": "198.51.100.9"}); r = c.getresponse(); ok("a pezzi", r.status == 206 and r.read() == bytes(range(10, 20)))
    for via in ("/m/x", "/m/" + "a" * 16, "/m/..%2f..%2fsegreti", "/m/esiti.json"):
        ok(f"{via}: 404", s.chiedi(via, b=b)[0] == 404)
    s.libera(); fa = lambda **m: (s.libera(), s.chiedi("/musica/azione", {"gettone": g} | m, b=b))[1]
    ok("azione inventata", fa(cosa="rm", brano=k)[0] == 404); ok("brano che non c'e'", fa(cosa="elimina", brano="a" * 16)[0] == 409); ok("titolo vuoto", fa(cosa="nome", brano=k, titolo=" ")[0] == 409); ok("niente in fila", vuota())
    ok("elimina: in fila", fa(cosa="elimina", brano=k)[0] == 303 and json.loads(next(A.iterdir()).read_text())["cosa"] == "elimina"); [x.unlink() for x in A.iterdir()]
    comune.scrivi_json(M / "esiti.json", {"voci": [{"id": "x", "ok": False, "testo": "Non <i>va", "ora": time.time()}, {"ora": "x"}, 7, {"id": "y", "ok": True, "testo": "Vecchio", "ora": 5}]}); p = s.chiedi("/musica", b=b)[2]; ok("esiti: detti, i vecchi no", "Non &lt;i&gt;va" in p and "Vecchio" not in p)
    (M / "esiti.json").write_text("{"); ok("esiti rotti: la pagina resta", s.chiedi("/musica", b=b)[0] == 200)
    serie_pagina(t, s, b, g, k)
    # nel foglio di «Scrivi»
    def foglio(n):
        s.libera(); return s.chiedi(f"/scrivi/progetto/{n}", b=b)[2]
    for n, d in {"faro": {}, "conmus": {"musica": f"libreria:{k}", "volume_musica": 0.4}, "suo": {"musica": "a.wav"}, "perso": {"musica": "libreria:" + "b" * 16}}.items():
        scena(t, n, **d)
    cursore = lambda x: (re.search(r'<input type="range"[^>]* value="([^"]*)">', x)[1], re.search(r"<output[^>]*>([^<]*)<", x)[1])
    x = foglio("faro"); ok(f"tendina: nessuna, volume normale {cursore(x)}", 'name="musica"' in x and '<option value="" selected>Nessuna' in x and "Onde &lt;b&gt; (1:05)" in x and cursore(x) == ("0.25", "Normale, 25"))
    x = foglio("conmus"); ok("tendina: quella scelta", f'<option value="libreria:{k}" selected>' in x and cursore(x) == ("0.4", "Forte, 40") and 'name="file" value="si"' not in x)
    for vol, detto in ((.15, ("0.15", "Bassa, 15")), (.8, ("0.8", "Molto forte, 80")), (.333, ("0.33", "Normale, 33")), (0, ("0.05", "Muta, 0")), (.03, ("0.05", "Appena sotto, 3")), (1.5, ("0.8", "Molto forte, 150")), (None, ("0.12", "Bassa, 12")), (float("nan"), ("0.12", "Bassa, 12")), (10 ** 400, ("0.12", "Bassa, 12")), ("0.4", ("0.12", "Bassa, 12"))):
        scena(t, "vecchio", musica=f"libreria:{k}", **({} if vol is None else {"volume_musica": vol})); x = cursore(foglio("vecchio")); ok(f"scritto a mano {str(vol)[:9]!r}: {x}", x == detto)
        y = re.search(r'<input type="checkbox" name="volume_tieni" value="si" data-volume="([^"]*)" checked>', foglio("vecchio")); ok(f"  casella per tenerlo solo se il cursore non ci arriva: {y and y[1]}", (y and float(y[1])) == (vol if vol in (0, .03, 1.5) else None))
    # la voce per l'ascolto di prova: di chi e', e solo quei file
    di_chi = lambda n: re.search(r'data-voce="(\w*)" data-voci="([^"]*)"', foglio(n)).groups()
    ok("nessuna voce", di_chi("faro") == ("", "")); P = t / "progetti"; V = VOCE_ESEMPIO; (P / "suo/voce").mkdir(); (P / f"suo/voce/{V}.wav").write_bytes(b"RIFF" * 100)
    ok("quella di un altro", di_chi("faro") == ("altra", f"suo/{V}")); scena(t, "faro", scene=[{"tipo": "titolo", "titolo": "A", "voce": "Ciao."}]); (P / "faro/voce").mkdir(); (P / f"faro/voce/{'b' * 20}.wav").write_bytes(b"x")
    ok("la sua, di prima", di_chi("faro") == ("vecchia", f"faro/{'b' * 20}")); giusta = comune._impronta_voce({}, "Ciao."); (P / f"faro/voce/{giusta}.wav").write_bytes(b"x"); ok("la sua", di_chi("faro") == ("sua", f"faro/{giusta}"))
    ok("stesso nome che da' il montaggio", comune.letture("faro", {"scene": [{"voce": "Ciao."}]}) == (1, []))
    r = s.chiedi(f"/voce/suo/{V}", b=b); ok("la voce si ascolta", r[0] == 200 and r[1]["content-type"] == "audio/wav" and r[1]["content-length"] == "400"); ok("fuori: la porta di tutti", s.chiedi(f"/voce/suo/{V}")[2] == s.chiedi("/")[2])
    (P / f"suo/voce/{'c' * 20}.wav").symlink_to(P / "suo/video.json"); (P / "perso/voce").symlink_to(P / "suo/voce"); (P / "link").symlink_to(P / "suo")
    for via in (f"suo/{'c' * 20}", f"perso/{V}", f"link/{V}", f"suo/{'d' * 20}", f"suo/{V}.wav", "suo/video.json", f"..%2fprogetti%2fsuo/{V}", f"../{V}", f"non_c_e/{V}", f"SUO/{V}", "suo/..%2fvideo"):
        ok(f"/voce/{via}: 404", s.chiedi(f"/voce/{via}", b=b)[0] == 404)
    (P / "conmus/voce").symlink_to(P / "suo/voce"); ok("un collegamento non si propone", di_chi("conmus")[0] == "altra")
    ok("musica propria: niente tendina", 'name="musica"' not in foglio("suo")); ok("sparita: detto", "non c'è più" in foglio("perso") or "non c&#x27;è più" in foglio("perso"))
    m = {"gettone": g, "base": "faro", "nome": "faro", "sopra": "faro", "formato": "short", "lingua": "it", "titolo": "Il faro", "s1_tipo": "titolo", "s1_titolo": "A", "cosa": "salva_solo", "volume_musica": "0.4"}
    R = t / "coda/richieste"; manda = lambda **k_: (s.libera(), s.chiedi("/scrivi/foglio", m | k_, b=b))[1]
    comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time() + 30, "montaggio": True})
    r = manda(musica="libreria:" + "b" * 16); ok("salva con brano sparito: fermato", r[0] == 409 and "scegline un" in r[2]); ok("salva con percorso: fermato", manda(musica="/etc/passwd")[0] == 409)
    for y in ("nan", "inf", "-0.3", "1e-1", "0x1", "0.04", "0.81", "0.255", "2", "0,3", " 0.3", "0.3\n", "٠.٣", "", "0.3 0.4"):
        ok(f"volume {y!r}: fermato", manda(musica=f"libreria:{k}", volume_musica=y)[0] == 409 and not list(R.rglob("*.json")))
    si = {"volume_tieni": "si"}; mandato = manda; manda = lambda **k_: (s.web.collegamenti._appena.clear(), mandato(**k_))[1]      # tolte qui a mano: per la pagina sarebbero ancora in viaggio
    for vol, y, casella, atteso in ((.333, "0.33", {}, .333), (.333, "0.34", {}, .34), (1.5, "0.8", si, 1.5), (1.5, "0.8", {}, .8), (1.5, "0.79", {}, .79), (1.5, "0.79", si, .79), (0, "0.05", si, 0.0), (0, "0.05", {}, .05), (None, "0.12", {}, .12), (None, "0.8", si, .8), (.4, "0.8", si, .8)):
        scena(t, "faro", musica=f"libreria:{k}", **({} if vol is None else {"volume_musica": vol})); r = manda(musica=f"libreria:{k}", volume_musica=y, **casella); q = [json.loads(x.read_text()) for x in R.rglob("*.json")]
        ok(f"prima {vol}, cursore a {y}, casella {bool(casella)}: {atteso}", r[0] == 303 and len(q) == 1 and re.findall(r'"volume_musica": ([^,}]*)', json.dumps(q)) == [str(atteso)]); [x.unlink() for x in R.rglob("*.json")]
    for resto in ({}, {"musica": ""}):                   # un volume rimasto nel file senza musica non conta
        for casella in ({}, si):
            scena(t, "faro", volume_musica=1.5, **resto); r = manda(musica=f"libreria:{k}", volume_musica="0.8", **casella); q = json.dumps([json.loads(x.read_text()) for x in R.rglob("*.json")]); ok(f"senza musica {resto}, volume rimasto 1.5, casella {bool(casella)}: 0.8", r[0] == 303 and '"volume_musica": 0.8' in q); [x.unlink() for x in R.rglob("*.json")]
    scena(t, "faro", musica=f"libreria:{k}", volume_musica=1.5); r = manda(musica=f"libreria:{k}", volume_musica="0.8", nome="NO"); ok("foglio rimandato indietro: 0.8 scelto resta 0.8", r[0] == 409 and cursore(r[2]) == ("0.8", "Molto forte, 80") and "volume_tieni" not in r[2])
    r = manda(musica=f"libreria:{k}", volume_musica="0.8", nome="NO", **si); ok("foglio rimandato indietro: 1.5 tenuto resta 1.5", r[0] == 409 and cursore(r[2]) == ("0.8", "Molto forte, 150") and "volume_tieni" in r[2])
    r = manda(musica=f"libreria:{k}"); q = [json.loads(x.read_text()) for x in R.rglob("*.json")]; ok(f"salva: in fila con la musica {r[0]} {re.findall(r'allarme.{0,300}', r[2], re.S)[:1]}", r[0] == 303 and len(q) == 1 and f"libreria:{k}" in json.dumps(q) and '"volume_musica": 0.4' in json.dumps(q))
    shutil.rmtree(M); ok("senza cartella: detto, non rotto", "Manca la cartella" in s.chiedi("/musica", b=b)[2])
    ok("nessun errore nei registri", "Traceback" not in s.schermo.getvalue()); esito()


def servi():
    """La pagina e l'operaio. Il montatore no: qui non c'e' ffmpeg, i brani li prepara la parte «occhi»."""
    os.environ["MUSICA"] = "/dati/musica"; vera = subprocess.Popen
    C.subprocess = type("S", (), {"Popen": staticmethod(lambda a, **k: None if a[-1].endswith("montatore.py") else vera(a, **k)), "run": staticmethod(subprocess.run)})
    C.servi()


PARLATA = [{"tipo": "titolo", "titolo": "A", "voce": "Ciao a tutti."}]


def ascolta(pg, w, vedi, sua, altra):
    """«Ascolta voce e musica» in un browser vero: cosa esce davvero dai nodi, non solo cosa dice la pagina. Il foglio ha gia' una musica scelta, volume 0.4."""
    d = lambda: pg.locator("[data-ascolto] [role=status]").text_content()
    def su():                                            # ricarica: la bozza rimette le scelte
        time.sleep(.5); pg.once("dialog", lambda x: x.accept()); pg.reload(); ok(f"{w} la bozza rimette musica e volume", pg.input_value("[name=volume_musica]") == "0.4" and pg.input_value("[name=musica]") != "" and pg.locator(".sottofondo output").text_content() == "Forte, 40")
    tasto, mia = pg.locator("[data-ascolto] button"), pg.input_value("[name=musica]")
    def acceso():                                        # non wait_for_function: la regola della pagina vieta eval
        for _ in range(100):
            if pg.evaluate("ascolto !== null"): return
            time.sleep(.1)
        raise TimeoutError(f"l'ascolto non parte: {d()}")
    def parte():
        tasto.click(); acceso(); ok(f"{w} suona, e il bottone ferma", tasto.text_content() == "Ferma")
    forza = """async ([dove, quanto]) => { const n = ascolto.ctx.createAnalyser(); n.fftSize = 32768; ascolto[dove].connect(n); await new Promise(r => setTimeout(r, quanto)); const f = new Float32Array(32768); n.getFloatTimeDomainData(f);
        ascolto[dove].disconnect(n); return Math.sqrt(f.reduce((a, x) => a + x * x, 0) / f.length); }"""
    shutil.rmtree(sua.parent, ignore_errors=True); leggio(altra); su()
    ok(f"{w} niente parte da solo", pg.evaluate("ascolto === null && document.querySelector('.sottofondo audio').paused"))
    pg.select_option("[name=musica]", ""); ok(f"{w} senza musica: cursore e ascolto nascosti", pg.locator(".sottofondo").is_hidden()); pg.select_option("[name=musica]", mia); ok(f"{w} con la musica tornano", tasto.is_visible())
    pg.focus("[name=volume_musica]"); pg.keyboard.press("ArrowRight"); ok(f"{w} tastiera: un passo", pg.input_value("[name=volume_musica]") == "0.41" and pg.locator(".sottofondo output").text_content() == "Forte, 41" and pg.get_attribute("[name=volume_musica]", "aria-valuetext") == "Forte, 41")
    q = pg.locator("[name=volume_musica]").bounding_box(); pg.locator("[name=volume_musica]").scroll_into_view_if_needed(); q = pg.locator("[name=volume_musica]").bounding_box(); (pg.touchscreen.tap if w < 500 else pg.mouse.click)(q["x"] + q["width"] * .95, q["y"] + q["height"] / 2)
    ok(f"{w} col dito, o col mouse, vicino al fondo: {pg.input_value('[name=volume_musica]')}", float(pg.input_value("[name=volume_musica]")) > .7); ok(f"{w} cursore alto da dito", q["height"] >= 44)
    pg.fill("[name=volume_musica]", "0.4"); parte(); ok(f"{w} voce d'esempio, detto: {d()}", "esempio" in d() and "altro video" in d())
    forte = pg.evaluate(forza, ["acceso", 900]); pg.fill("[name=volume_musica]", "0.05"); piano = pg.evaluate(forza, ["livello", 1500]); ok(f"{w} muovendo il cursore la musica cambia subito: {forte:.4f} poi {piano:.4f}", forte > .001 and 0 < piano < forte / 2)
    pg.fill("[name=volume_musica]", "0.8"); con = pg.evaluate(forza, ["acceso", 1000]); vista = d(); pg.uncheck("[data-ascolto] input"); senza = pg.evaluate(forza, ["acceso", 1200]); voce_ = max(pg.evaluate(forza, ["uscita", 1500]) for _ in range(4)); ok(f"{w} senza musica resta la voce: {con:.4f}, {senza:.6f}, {voce_:.4f}", con > .003 and senza < .0001 and voce_ > .03)
    pg.check("[data-ascolto] input"); con = pg.evaluate(forza, ["acceso", 1000]); ok(f"{w} con musica torna", con > .003)
    giu = pg.evaluate("""async () => { const n = ascolto.ctx.createAnalyser(); n.fftSize = 2048; ascolto.giu.connect(n); const f = new Float32Array(2048), r = []; for (let i = 0; i < 110; i++) { await new Promise(x => setTimeout(x, 100)); n.getFloatTimeDomainData(f); r.push(Math.sqrt(f.reduce((a, x) => a + x * x, 0) / 2048)); } return [Math.min(...r), Math.max(...r)]; }""")
    ok(f"{w} nella pausa torna su, sotto la voce scende (brano da 5 s che ricomincia): {giu}", giu[0] > 0 and giu[1] > 2 * giu[0])
    vedi("5_ascolto")
    if w < 500:
        pg.set_viewport_size({"width": 412, "height": 900}); largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"412: dentro lo schermo ({largo})", largo <= 412)
    if Path("/foto").is_dir():
        pg.locator("section.salva").screenshot(path=f"/foto/{412 if w < 500 else w}_6_cursore.png")
    pg.set_viewport_size({"width": w, "height": 800})
    tasto.click(); ok(f"{w} fermato", pg.evaluate("ascolto === null && document.querySelector('.sottofondo audio').paused") and d() == "")
    parte(); pg.evaluate("dispatchEvent(new PageTransitionEvent('pagehide'))"); ok(f"{w} uscendo si ferma", pg.evaluate("ascolto === null && document.querySelector('.sottofondo audio').paused"))
    parte(); pg.select_option("[name=musica]", ""); ok(f"{w} tolta la musica: silenzio", pg.evaluate("ascolto === null")); pg.select_option("[name=musica]", mia); pg.fill("[name=volume_musica]", "0.4")
    tasto.click(); tasto.click(); tasto.click(); acceso(); ok(f"{w} tocchi veloci: uno solo", tasto.text_content() == "Ferma"); tasto.click()
    leggio(sua, 3); su(); parte(); ok(f"{w} la voce sua: {d()}", d() == "Senti la voce di questo video."); tasto.click()
    shutil.rmtree(sua.parent); shutil.rmtree(altra.parent); su(); parte(); ok(f"{w} senza voci: {d()}", "solo la musica" in d()); ok(f"{w} la musica si sente", pg.evaluate(forza, ["uscita", 900]) > .003); tasto.click()
    su(); pg.evaluate("""() => { window.dette = []; const v = { lang: "it-IT", localService: true, name: "Prova" }, s = speechSynthesis; s.getVoices = () => [{ lang: "it-IT", localService: false, name: "Rete" }, v];
        window.SpeechSynthesisUtterance = class { constructor(t) { this.text = t; } }; s.speak = u => { dette.push(u.voice.name); u.onstart(); setTimeout(() => u.onend(), 5000); }; }""")
    def fino(x):                                         # aspetta che diventi vero, non un tempo fisso: il PC puo' essere carico
        for _ in range(150):
            if pg.evaluate(x): return True
            time.sleep(.1)
    parte(); pg.wait_for_timeout(300); sotto_ = pg.evaluate("ascolto.giu.gain.value"); fino("ascolto.giu.gain.value > .9"); sopra = pg.evaluate("ascolto.giu.gain.value"); ok(f"{w} voce dell'apparecchio, mai quella in rete: {pg.evaluate('dette')} {sotto_:.2f} {sopra:.2f} {d()}", pg.evaluate("dette") == ["Prova"] and "telefono o computer" in d() and sotto_ < .4 and sopra > .9)
    ok(f"{w} dopo la pausa riprende", fino("dette.length === 2")); tasto.click(); quante = len(pg.evaluate("dette")); pg.wait_for_timeout(9000); ok(f"{w} fermata: non riprende", len(pg.evaluate("dette")) == quante)
    su()


def rifiniture(pg, w, t, sua, altra, guai, foto):
    """Volumi che il cursore non raggiunge, «Butta» mentre suona, voci che non arrivano."""
    d, tasto, vol = lambda: pg.locator("[data-ascolto] [role=status]").text_content(), pg.locator("[data-ascolto] button"), pg.locator("[name=volume_musica]")
    scritto, tieni, qui = pg.locator(".sottofondo output"), pg.locator("[name=volume_tieni]"), "http://localhost:8000/scrivi/progetto/faro"
    uno, due = sorted(x.stem for x in (t / "musica").glob("*.m4a"))[:2]
    def apri():
        def si(x): x.accept()
        time.sleep(.5); pg.on("dialog", si); pg.goto(qui); pg.remove_listener("dialog", si)
    def vero(x, volte=150):
        for _ in range(volte):
            if pg.evaluate(x): return True
            time.sleep(.1)
        return False
    def parte():
        tasto.click(); ok(f"{w} parte: {d()}", vero("ascolto !== null", 400))
    def butta(): pg.click("button:text-is('Butta e torna al testo di prima')")
    pulita = lambda: (pg.locator("button:text-is('Butta e torna al testo di prima')").count() and butta())
    zitto = "ascolto === null && document.querySelector('.sottofondo audio').paused"
    # volumi fuori dal cursore
    leggio(sua, 3); scena(t, "faro", scene=PARLATA, musica=f"libreria:{uno}", volume_musica=1.5); apri(); pulita()
    ok(f"{w} volume 150: detto quello vero {scritto.text_content()}", scritto.text_content() == "Molto forte, 150" and vol.input_value() == "0.8" and tieni.is_checked() and vol.get_attribute("aria-valuetext") == "Molto forte, 150")
    if foto: pg.locator("section.salva").screenshot(path=foto / f"{w}_8_fuori.png")
    largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{w} casella: dentro lo schermo ({largo}), da dito", largo <= w and tieni.locator("xpath=..").bounding_box()["height"] >= 44)
    parte(); ok(f"{w} e si ascolta quello", vero("Math.abs(ascolto.livello.gain.value - 1.5) < .01")); vol.focus(); pg.keyboard.press("ArrowLeft")
    ok(f"{w} mosso il cursore: vale il cursore", scritto.text_content() == "Molto forte, 79" and not tieni.is_checked() and vero("Math.abs(ascolto.livello.gain.value - .79) < .01"))
    tieni.check(); ok(f"{w} rimessa la casella: torna 150", scritto.text_content() == "Molto forte, 150" and vol.input_value() == "0.8" and vero("Math.abs(ascolto.livello.gain.value - 1.5) < .01")); tasto.click()
    vol.scroll_into_view_if_needed(); q = vol.bounding_box(); (pg.touchscreen.tap if w < 500 else pg.mouse.click)(q["x"] + q["width"] - 5, q["y"] + q["height"] / 2)
    ok(f"{w} toccato il fondo del cursore, dov'era gia': {scritto.text_content()} {tieni.is_checked()} {q}", scritto.text_content() == "Molto forte, 80" and not tieni.is_checked() and vol.input_value() == "0.8")
    apri(); ok(f"{w} la bozza lo ricorda", scritto.text_content() == "Molto forte, 80" and not tieni.is_checked()); butta(); ok(f"{w} buttata: torna 150", scritto.text_content() == "Molto forte, 150" and tieni.is_checked())
    tieni.uncheck(); c = pg.locator("input[type=checkbox][name=sopra]"); c.count() and c.first.check(); pg.click("button[value=salva_solo]:visible"); v = None
    for _ in range(150):
        v = salvato(t).get("volume_musica")
        if v == .8: break
        time.sleep(.1)
    ok(f"{w} salvato l'estremo del cursore: {v}", v == .8)
    scena(t, "faro", scene=PARLATA, musica=f"libreria:{uno}", volume_musica=0); apri(); pulita(); ok(f"{w} volume zero: {scritto.text_content()}", scritto.text_content() == "Muta, 0"); parte(); ok(f"{w} zero: musica muta", vero("ascolto.livello.gain.value < .0001")); tasto.click()
    # «Butta» mentre suona
    scena(t, "faro", scene=PARLATA); apri(); pulita(); pg.select_option("[name=musica]", f"libreria:{due}"); apri(); parte(); butta(); ok(f"{w} buttata la musica: silenzio", pg.input_value("[name=musica]") == "" and vero(zitto, 20) and tasto.text_content() != "Ferma")
    scena(t, "faro", scene=PARLATA, musica=f"libreria:{uno}", volume_musica=.4); apri(); pulita(); pg.select_option("[name=musica]", f"libreria:{due}"); apri(); parte(); butta()
    ok(f"{w} buttata, c'era un'altra musica: suona quella", pg.input_value("[name=musica]") == f"libreria:{uno}" and vero(f"ascolto !== null && document.querySelector('.sottofondo audio').src.endsWith('{uno}')", 50) and tasto.text_content() == "Ferma"); tasto.click()
    # voci che non arrivano
    shutil.rmtree(sua.parent, ignore_errors=True); [leggio(altra.with_name(f"{x}" * 20 + ".wav")) for x in "abcd"]; apri(); prima = len(guai); chieste = []; pg.on("request", lambda r: chieste.append(r.url) if "/voce/" in r.url else None)
    pg.route("**/voce/**", lambda r: r.abort()); parte(); ok(f"{w} voci non arrivate: detto il vero: {d()}", "Non riesco a caricare la voce" in d() and "nessuna voce" not in d()); tasto.click(); pg.unroute("**/voce/**")
    chieste.clear(); parte(); ok(f"{w} rete tornata: riprova da sola ({len(chieste)} richieste): {d()}", chieste and "altro video" in d()); tasto.click(); chieste.clear(); parte(); ok(f"{w} arrivate: non si riscaricano", not chieste and "altro video" in d()); tasto.click()
    apri(); pg.route("**/voce/**", lambda r: None); via = time.time(); parte(); via = time.time() - via; ok(f"{w} voci che non rispondono: {via:.1f} secondi in tutto, {d()}", 7 < via < 12 and "Non riesco a caricare la voce" in d()); tasto.click(); pg.unroute("**/voce/**")
    apri(); pg.evaluate("""() => { const vero = fetch; window.fetch = async (u, o) => { if (!u.startsWith("/voce/")) return vero(u, o); const b = new Uint8Array(await (await vero(u)).arrayBuffer());
        return new Response(new ReadableStream({ start(c) { c.enqueue(b.slice(0, 44 + 48000 * 3)); o.signal.addEventListener("abort", () => c.error(new Error("tempo"))); } })); }; }""")
    parte(); ok(f"{w} rete lenta: si usa il pezzo arrivato: {d()}", "altro video" in d()); tasto.click()
    x = pg.evaluate("""async via => { const b = await (await fetch(location.origin + via)).arrayBuffer(), t = frase(b.slice(0, 44 + 48000 * 3 - 200)); return [t.length, Math.max(...t.slice(-3).map(Math.abs)), Math.max(...t.slice(0, 40000).map(Math.abs)), frase(b.slice(0, 44 + 48000))]; }""", f"/voce/altro/{'a' * 20}")
    ok(f"{w} pezzo tagliato: finisce piano, troppo corto no {x[:3]} {x[3] is None}", 71000 < x[0] < 72000 and x[1] < .01 and x[2] > .1 and x[3] is None)
    del guai[prima:]; shutil.rmtree(altra.parent); apri()


def salvato(t):
    """Il progetto sul disco. Su Docker per Windows, nell'attimo in cui l'operaio lo sostituisce, qui il file puo' sembrare sparito."""
    try: return json.loads((t / "progetti/faro/video.json").read_text())
    except FileNotFoundError: return {"scene": [{}]}


def occhi():
    from playwright.sync_api import sync_playwright
    t = Path("/dati"); C.casa(t, totp=None, senza_codice=True); prepara(t); scena(t, "faro", scene=PARLATA); scena(t, "altro")
    os.environ.update(ambiente(t)); sys.path[:0] = ["/pannello", "/app"]; import musicista; copione(t); (t / "pronto").touch()
    import comune; SUA = t / f"progetti/faro/voce/{comune._impronta_voce({}, 'Ciao a tutti.')}.wav"; ALTRA = t / f"progetti/altro/voce/{VOCE_ESEMPIO}.wav"
    guasti = []; parlante(musicista, guasti); fine = threading.Event(); musicista.avvia(fine)
    ff("-f", "lavfi", "-i", "sine=440:d=5", "/tmp/Notte_di_mare.mp3"); ff("-f", "lavfi", "-i", "sine=550:d=5", "/tmp/Alba.wav"); ff("-f", "lavfi", "-i", "sine=660:d=5", "/tmp/Vento.wav"); Path("/tmp/finto.mp3").write_text("ciao " * 900)
    foto, guai, qui = Path("/foto") if Path("/foto").is_dir() else None, [], "http://localhost:8000"
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate([(360, 740), (1200, 800)]):
            pg = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"}).new_page(); pg.set_default_timeout(20000); parla(pg)
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e)))

            def vedi(nome):
                largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{w} {nome}: dentro lo schermo ({largo})", largo <= w)
                corti = pg.evaluate("[...document.querySelectorAll('main button,main summary,main audio')].filter(b=>b.offsetParent&&b.offsetHeight<40).map(b=>b.outerHTML.slice(0,80))"); ok(f"{w} {nome}: cose da dito {corti[:2]}", w > 500 or not corti)
                foto and pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)
            for _ in range(80):
                try:
                    pg.goto(qui + "/"); break
                except Exception:
                    time.sleep(.25)
            guai.clear(); pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.click("button"); pg.wait_for_selector("header")
            pg.goto(qui + "/musica"); vedi("1_vuota"); ok(f"{w} senza file il bottone e' spento", pg.locator(".carica button").is_disabled())
            pg.set_input_files(".carica input", ["/tmp/Notte_di_mare.mp3", "/tmp/finto.mp3", "/tmp/Alba.wav"]); pg.click(".carica button")
            pg.wait_for_selector("#brani:not([data-attesa]) li:nth-child(2)"); pg.wait_for_selector("#brani .allarme:has-text('«finto»')"); ok(f"{w} caricati e pronti senza ricaricare", sorted(pg.locator("#brani h3").all_text_contents()) == ["Alba", "Notte di mare"]); vedi("2_brani")
            pg.wait_for_selector(".carica button:disabled"); ok(f"{w} barra via, campo libero", pg.locator(".carica progress").is_hidden() and pg.locator(".carica input").is_enabled())
            suona = pg.evaluate("(async()=>{const a=document.querySelector('#brani audio');a.muted=true;await a.play();await new Promise(r=>setTimeout(r,700));const x=[a.currentTime>0,Math.round(a.duration)];a.pause();return x})()"); ok(f"{w} si ascolta {suona}", suona == [True, 5])
            pg.locator("#brani summary").first.click(); vedi("3_cambia"); pg.locator("#brani li").first.locator("[name=titolo]").fill("Nuovo nome"); pg.locator("#brani li").first.locator("button:text-is('Salva il titolo')").click(); pg.wait_for_selector("#brani h3:text-is('Nuovo nome')"); ok(f"{w} nome cambiato", True)
            pg.goto(qui + "/scrivi/progetto/faro"); pg.set_input_files(".carica input", "/tmp/Vento.wav"); pg.click(".carica button")
            detto_ = lambda: (pg.eval_on_selector("[name=musica]", "s=>s.selectedOptions[0].textContent"), pg.locator(".carica [role=status]").text_content())
            for _ in range(120):
                s_ = detto_()
                if s_[0].startswith("Vento") and "scelto" in s_[1]: break
                time.sleep(.25)
            ok(f"{w} caricato dal foglio: scelto senza ricaricare, e detto {detto_()}", pg.url.endswith("/scrivi/progetto/faro") and s_[0].startswith("Vento") and "«Vento» è scelto" in s_[1] and pg.locator("button[name=cosa][value=salva]:not([hidden])").is_enabled())
            y_ = pg.evaluate("[document.querySelector('[name=musica]').getBoundingClientRect().top, document.querySelector('button[name=cosa][value=salva]:not([hidden])').getBoundingClientRect().top]"); ok(f"{w} la musica sta sopra il bottone di partenza {y_}", y_[0] < y_[1])
            pg.select_option("[name=musica]", label=next(x for x in pg.locator("[name=musica] option").all_text_contents() if "Nuovo nome" in x)); pg.fill("[name=volume_musica]", "0.4"); vedi("4_foglio")
            ascolta(pg, w, vedi, SUA, ALTRA)
            pg.fill("[name=s1_titolo]", f"Scena {w}"); c = pg.locator("input[type=checkbox][name=sopra]"); c.count() and c.first.check()
            pg.click("button[value=salva_solo]:visible"); d = {}
            for _ in range(150):
                d = salvato(t)
                if d["scene"][0].get("titolo") == f"Scena {w}": break
                time.sleep(.1)
            ok(f"{w} scelta arrivata nel progetto: {d.get('musica')} {d.get('volume_musica')}", str(d.get("musica")).startswith("libreria:") and d.get("volume_musica") == .4)
            pg.goto(qui + "/scrivi/progetto/faro"); ok(f"{w} riaperto: volume come prima", pg.input_value("[name=volume_musica]") == "0.4" and pg.locator(".sottofondo output").text_content() == "Forte, 40")
            if w < 500:                                  # senza JavaScript: niente ascolto, ma il cursore si muove e si salva
                nudo = br.new_context(java_script_enabled=False, viewport={"width": 412, "height": 900}, storage_state=pg.context.storage_state(), extra_http_headers={"cf-connecting-ip": "192.0.2.1"}).new_page(); nudo.goto(qui + "/scrivi/progetto/faro")
                ok("senza JavaScript: cursore si', ascolto no", nudo.locator("[name=volume_musica]").is_visible() and nudo.locator("[data-ascolto]").is_hidden() and "Adesso: Forte, 40." in nudo.locator(".sottofondo").inner_text())
                nudo.locator(".sottofondo").screenshot(path=foto / "412_7_senza_js.png") if foto else None
                nudo.focus("[name=volume_musica]"); nudo.keyboard.press("ArrowLeft"); c = nudo.locator("input[type=checkbox][name=sopra]"); c.count() and c.first.check(); nudo.click("button[value=salva_solo]:visible")
                for _ in range(150):
                    d = salvato(t)
                    if d.get("volume_musica") == .39: break
                    time.sleep(.1)
                ok(f"senza JavaScript: salvato {d.get('volume_musica')}", d.get("volume_musica") == .39); nudo.context.close()
            pg.goto(qui + "/musica"); q = pg.locator("#brani li:has(h3:text-is('Nuovo nome'))"); q.locator("summary").click(); q.locator("button.via").click(); pg.wait_for_selector("#brani .allarme:has-text('Lo usa')"); ok(f"{w} usato: resta", pg.locator("h3:text-is('Nuovo nome')").count() == 1)
            rifiniture(pg, w, t, SUA, ALTRA, guai, foto); scena(t, "faro", scene=PARLATA)
            for _ in range(3):
                pg.goto(qui + "/musica"); quanti = pg.locator("#brani li").count(); pg.locator("#brani summary").first.click(); pg.locator("#brani li button.via").first.click(); pg.wait_for_selector(f"#brani:not([data-attesa]):not(:has(li:nth-child({quanti})))")
            ok(f"{w} eliminati", not list((t / "musica").glob("*.m4a")))
            serie_occhi(pg, w, vedi, t, qui, ALTRA)
            if not giro: serie_bozza(pg, w, vedi, t, qui)      # non dipende dalla larghezza
        ok(f"nessun errore {guai[:3]} {guasti[:2]}", not guai and not guasti)
    fine.set(); esito()


def fuori():
    os.environ.setdefault("PARTI", "brani pagina occhi"); C.fuori(__file__)


if __name__ == "__main__":
    try:
        {"brani": brani, "pagina": pagina, "occhi": occhi, "servi": servi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
    except Exception:
        import traceback
        traceback.print_exc(); sys.exit(1)
