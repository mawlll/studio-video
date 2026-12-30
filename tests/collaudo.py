"""Dentro il container, senza rete, su cartelle usa-e-getta. YouTube e Gemini finti: niente parte davvero."""
import contextlib, io, json, os, shutil, subprocess, sys
from pathlib import Path
sys.path[:0] = ["/app", str(Path(__file__).parent)]
import progetto, studio, youtube, voce
from attrezzi import PARTE, T, chiudi, colore, ff, info, lancia, ok, rifiuta, scrivi

if not PARTE:
    M = Path(__file__).with_name("montaggio.py")
    chiudi(lancia(*[(__file__, p) for p in ("progetto", "riprese", "capitoli", "lungo", "voci", "youtube", "logo")],
                  *[(M, p) for p in ("scritte", "riprese", "copertina", "stile", "fondo", "quando", "doppiaggio")]))

if PARTE == "progetto":          # controlli e primo short
    rifiuta("nome con percorso", lambda: progetto.leggi("../x"), "nome")
    scrivi("x", titolo="a" * 101); rifiuta("titolo lungo", lambda: progetto.leggi("x"), "titolo")
    scrivi("x", scene=[{"tipo": "boh"}]); rifiuta("tipo ignoto", lambda: progetto.leggi("x"), "tipo")
    scrivi("x", scene=[{"tipo": "clip", "file": "../../../etc/passwd"}]); rifiuta("file fuori", lambda: progetto.leggi("x"), "fuori")
    b = scrivi("x", scene=[{"tipo": "clip", "file": "r.mp4", "copri": [[0, 0, 2, 1]]}])
    # ripresa finta da telefono: tutta rossa, 3 s; suono di 5 s
    ff("-f", "lavfi", "-i", "color=red:s=1080x2400:r=60:d=3", "-pix_fmt", "yuv420p", b / "r.mp4")
    rifiuta("copri fuori misura", lambda: progetto.leggi("x"), "copri")
    for k in ("per_bambini", "sottotitoli_video", "movimento", "logo"):
        scrivi("vf", **{k: "no"}); rifiuta(f"{k} a parole", lambda: progetto.leggi("vf"), f"{k}: true oppure false"); scrivi("vf", **{k: False}); ok(f"{k} false", bool(progetto.leggi("vf")))

    # short: clip con voce registrata piu' lunga della ripresa, zona coperta
    ff("-f", "lavfi", "-i", "sine=440:d=5", b / "v.wav")
    scrivi("x", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 1},
                       {"tipo": "clip", "file": "r.mp4", "scritta": "Prova", "audio": "v.wav", "voce": "Uno due tre. Quattro.",
                        "copri": [[0, 0, 1, 0.2]]}])
    studio.monta("x")
    f = T / "u/x/video.mp4"
    s, d = info(f)
    ok("short 1080x1920", (s["video"]["width"], s["video"]["height"]) == (1080, 1920))
    ok("30 fps yuv420p bt709", (s["video"]["r_frame_rate"], s["video"]["pix_fmt"], s["video"].get("color_space")) == ("30/1", "yuv420p", "bt709"))
    ok("audio 48k stereo", (s["audio"]["sample_rate"], s["audio"]["channels"]) == ("48000", 2))
    ok(f"durata 1+5.5 = {d}", abs(d - 6.5) < 0.1)
    ok("audio lungo quanto il video", abs(float(s["audio"]["duration"]) - float(s["video"]["duration"])) < 0.05)
    r = colore(f, 2, 514, 1000); ok(f"ripresa visibile {r}", r[0] > 200 and r[1] < 60)
    r = colore(f, 6, 514, 1000); ok(f"ultimo fotogramma tenuto {r}", r[0] > 200)
    r = colore(f, 2, 514, 420); ok(f"zona coperta nera {r}", max(r) < 30)
    srt = (T / "u/x/sottotitoli.srt").read_text()
    ok("sottotitoli dalla seconda scena", srt.startswith("1\n00:00:01,000 -->") and "Quattro." in srt)
    v = subprocess.run(["ffmpeg", "-i", str(f), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    ok("si sente", float(v.split("max_volume: ")[1].split()[0]) > -12)
    s, _ = info(T / "u/x/miniatura.jpg"); ok("miniatura short verticale", s["video"]["height"] == 1920)
    ok("niente avanzi", {p.name for p in (T / "u/x").iterdir()} == {"video.mp4", "miniatura.jpg", "sottotitoli.srt", "scheda.json"})

if PARTE == "riprese":          # riprese: tagli, buchi, telefono girato, valori sbagliati
    b = scrivi("r")
    ff("-f", "lavfi", "-i", "color=0x00ff00:s=320x640:r=30:d=3", "-f", "lavfi", "-i", "color=red:s=320x640:r=30:d=3", "-filter_complex", "[0][1]concat", "-pix_fmt", "yuv420p", b / "vr.mp4")
    scrivi("r", scene=[{"tipo": "clip", "file": "vr.mp4", "a": 2, "secondi": 5}]); studio.monta("r")
    q = colore(T / "u/r/video.mp4", 4.5, 514, 900); ok(f"dopo «a» niente ripresa tagliata {q}", q[1] > 200 and q[0] < 60)
    # fotogrammi con buco: verde a 0 s, rosso da 8 s
    ff("-f", "lavfi", "-i", "color=0x00ff00:s=320x640:r=30:d=0.1", "-f", "lavfi", "-i", "color=red:s=320x640:r=30:d=2", "-filter_complex", "[1]setpts=PTS+8/TB[k];[0][k]interleave", "-fps_mode", "vfr", "-pix_fmt", "yuv420p", b / "buco.mp4")
    scrivi("r", scene=[{"tipo": "clip", "file": "buco.mp4", "da": 5}]); studio.monta("r")
    q, w = colore(T / "u/r/video.mp4", 1.5, 514, 900), colore(T / "u/r/video.mp4", 4, 514, 900)
    ok(f"schermo fermo: tempi giusti {q} {w}", q[1] > 200 and w[0] > 200)
    for h, m in ((640, "g1.ts"), (320, "g2.ts")):
        ff("-f", "lavfi", "-i", f"testsrc=s={960 - h}x{h}:r=30:d=1", "-pix_fmt", "yuv420p", "-c:v", "libx264", b / m)
    (b / "girato.ts").write_bytes((b / "g1.ts").read_bytes() + (b / "g2.ts").read_bytes())
    scrivi("r", scene=[{"tipo": "clip", "file": "girato.ts"}]); rifiuta("telefono girato", lambda: progetto.leggi("r"), "girato")
    for k, v in {"velocita": 0, "a": "0:05", "da": 20, "copry": [], "copri": [0, 0, 1, 1], "voce": None, "secondi": "5s"}.items():
        scrivi("r", scene=[{"tipo": "clip", "file": "vr.mp4", k: v}]); rifiuta(f"{k}={v!r}", lambda: progetto.leggi("r"), "scena 1")
    scrivi("r", scene=[{"tipo": "codice", "titolo": "Titolo", "codice": "riga\n" * 30, "voce": "Scrivi {nome} e <b>invio</b>.", "secondi": 1}])
    with contextlib.redirect_stdout(io.StringIO()) as o:
        studio.monta("r", muto=True)
    ok("titolo fuori schermo segnalato", "esce dallo schermo" in o.getvalue())
    # computer lento: la prima foto di ogni tipo non arriva in tempo. Si riprova e i fotogrammi restano gli stessi
    from playwright.sync_api import Page, TimeoutError as Tardi
    vera, chieste = Page.screenshot, []
    def tarda(quante):
        def foto(s, **k):
            chieste.append(k.get("timeout", 30000))
            if len(chieste) in quante: raise Tardi("Page.screenshot: Timeout exceeded.")
            return vera(s, **k)
        return foto
    impronta = lambda: [subprocess.run(["ffmpeg", "-v", "error", "-i", str(T / "u/r" / x), "-f", "framemd5", "-"], capture_output=True, check=True).stdout for x in ("video.mp4", "miniatura.jpg")]
    scrivi("r", scene=[{"tipo": "clip", "file": "vr.mp4", "a": 0.5}, {"tipo": "elenco", "titolo": "A", "punti": ["uno", "due"], "secondi": 1}]); studio.monta("r"); prima = impronta()
    try:
        Page.screenshot = tarda(()); studio.monta("r"); tutte = len(chieste); chieste.clear()
        Page.screenshot = tarda((1, 3, 10, tutte + 3)); studio.monta("r")
        ok(f"foto in ritardo: riprovate, stessi fotogrammi {len(chieste)} {tutte}", len(chieste) == tutte + 4 and impronta() == prima)
        ok("foto: due minuti di tempo", set(chieste) == {120000})
        chieste.clear(); Page.screenshot = tarda((1, 2))
        try: studio.monta("r"); ok("foto mai arrivata: ci si ferma", False)
        except Tardi: ok("foto mai arrivata: ci si ferma, il video di prima resta", len(chieste) == 2 and impronta() == prima)
    finally: Page.screenshot = vera
    # sottotitoli degli Short: due righe sopra il nome del canale di YouTube (1443 su 1920), sotto testi e riprese
    studio.scrivi_ass(T / "s.ass", [(0, 1, "Prima riga lunga abbastanza da andare a capo Qgpj")], "short")
    studio.ff("-f", "lavfi", "-i", "color=black:s=1080x1920:d=1", "-vf", f"ass={T}/s.ass", "-frames:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", T / "s.raw")
    crudo = (T / "s.raw").read_bytes(); piene = [k for k in range(1920) if max(crudo[k * 1080:(k + 1) * 1080]) > 60]; su, giu = piene[0], piene[-1]; x, y, w, h = studio.RIQ_SUB["short"]
    ok(f"sottotitoli short: da {su} a {giu}, riprese fino a {y + h}", y + h < su and giu - su > 120 and giu < 1380)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        pg = pw.chromium.launch().new_page(viewport={"width": 1080, "height": 1920}); pg.goto("file:///app/scena.html")
        def sta(punti, **k):
            e = pg.evaluate("d=>prepara(d)", {"tipo": "punti", "formato": "short", "sub": True, "vivo": True, "titolo": "Un titolo che prende due righe intere", "punti": punti} | k)
            return e, pg.evaluate("[document.body.classList.contains('fitto'),Math.max(...[...document.querySelectorAll('li')].map(x=>x.getBoundingClientRect().bottom))]")
        lungo = "Un punto scritto su due righe piene, come capita"
        a, b, c = sta([lungo] * 2), sta([lungo] * 6), sta([lungo] * 12)
        ok(f"testi sopra i sottotitoli: normali, stretti, poi avviso {a} {b} {c}", a[0] and not a[1][0] and a[1][1] < su and b[0] and b[1][0] and b[1][1] < su and not c[0])
        ok("senza sottotitoli non si stringe", not sta([lungo] * 6, sub=False)[1][0])
    studio.scrivi_ass(T / "s.ass", [(0, 1, r"a {b} c:\Nuovo")], "short"); q = (T / "s.ass").read_text()
    ok("graffe protette", r"\{b\}" in q and r"\N" not in q.split("Text\n")[1])


    class Pagina:
        def evaluate(s, *a): raise RuntimeError("caduta")


    try:
        studio.scena_animata(Pagina(), 30, T / "k.mp4", 1); ok("caduta del browser", False)
    except RuntimeError:
        ok("caduta del browser: errore, non blocco", True)

if PARTE == "capitoli":          # errore a montaggio finito
    scrivi("x", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 0.5}]); studio.monta("x")
    prima = {p.name: p.read_bytes() for p in (T / "u/x").iterdir()}
    scrivi("x", titolo="Nuovo", descrizione="x" * 5000, scene=[{"tipo": "titolo", "titolo": "A", "secondi": 10, "capitolo": f"C{i}"} for i in range(3)])
    rifiuta("descrizione lunga coi capitoli", lambda: studio.monta("x"), "5000")
    ok("uscite di prima intatte", prima == {p.name: p.read_bytes() for p in (T / "u/x").iterdir()})

if PARTE == "lungo":          # capitoli, musica, immagine
    b = scrivi("y")
    ff("-f", "lavfi", "-i", "sine=220:d=2", b / "m.wav"); ff("-f", "lavfi", "-i", "color=blue:s=800x600", "-frames:v", 1, b / "i.png")
    sc = [{"tipo": "titolo", "titolo": "A", "secondi": 10, "capitolo": "Uno"},
          {"tipo": "immagine", "file": "i.png", "secondi": 10, "capitolo": "Due"},
          {"tipo": "elenco", "titolo": "B", "punti": ["x", "y"], "secondi": 10, "capitolo": "Tre"}]
    scrivi("y", formato="lungo", musica="m.wav", scene=sc)
    studio.monta("y")
    s, d = info(T / "u/y/video.mp4")
    ok("lungo 1920x1080, 30 s", (s["video"]["width"], s["video"]["height"]) == (1920, 1080) and abs(d - 30) < 0.1)
    r = colore(T / "u/y/video.mp4", 15, 960, 480); ok(f"immagine visibile {r}", r[2] > 200)
    ok("capitoli", json.loads((T / "u/y/scheda.json").read_text())["descrizione"].endswith("0:00 Uno\n0:10 Due\n0:20 Tre"))
    s, _ = info(T / "u/y/miniatura.jpg"); ok("miniatura lungo 1280x720", (s["video"]["width"], s["video"]["height"]) == (1280, 720))

if PARTE == "voci":          # Gemini finto
    # voce mancante = errore, non video muto
    scrivi("z", scene=[{"tipo": "titolo", "titolo": "A", "voce": "Ciao."}])
    rifiuta("senza voce", lambda: studio.monta("z"), "voce mancante")

    # Gemini finto sul loopback: a = quota del giorno, b = limite al minuto la prima volta, poi audio
    import base64, http.server, threading, time
    viste, corpi, prolisso, forma = [], [], [False], [None]


    def wav(d, hz=24000):  # come quello vero: intestazione + audio + firma C2PA
        import struct
        c = b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, hz, hz * 2, 2, 16) + b"data" + struct.pack("<I", len(d)) + d + b"C2PA" + struct.pack("<I", 7708) + b"\xff\x7f" * 3854
        return b"RIFF" + struct.pack("<I", len(c)) + c


    class G(http.server.BaseHTTPRequestHandler):
        def log_message(s, *a): pass
        def do_POST(s):
            k = s.headers["x-goog-api-key"]; viste.append(k)
            corpi.append(json.loads(s.rfile.read(int(s.headers["Content-Length"])))["contents"][0]["parts"][0]["text"])
            if k in ("no", "401", "402"):
                s.send_response(int(k) if k.isdigit() else 403); s.end_headers(); s.wfile.write(b"{}"); return
            if k.startswith("giu"):
                s.send_response(503); s.end_headers(); return
            if k.startswith("taglia"):
                s.send_response(200); s.send_header("Content-Length", "999"); s.end_headers(); s.wfile.write(b'{"x'); s.close_connection = True; return
            if k == "finta-p":
                s.send_response(429); s.end_headers(); s.wfile.write(b'{"quotaId": "PerDay-FreeTier", "quotaValue": "10"} retry in 9h1m2s'); return
            if k == "giorno":
                s.send_response(429); s.end_headers(); s.wfile.write(b"PerDay retry in 5s"); return
            if k == "pieno-p":
                s.send_response(429); s.end_headers(); s.wfile.write(b"{}"); return
            if k == "minuto":
                s.send_response(429); s.end_headers(); s.wfile.write(b"PerMinute retry in 7.2s"); return
            if k == "a" or (k == "b" and viste.count("b") == 1):
                c, r = 429, {"m": "PerDay retry in 9h1m2.5s" if k == "a" else "free_tier retry in 7.5s"}
            else:
                sec = 60 if prolisso[0] else 2
                prolisso[0] = False
                c, r = 200, {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(wav(b"\x00\x10" * 24000 * sec)).decode()}}]}}]}
            if k.startswith("vuota"):
                r = {"candidates": [{"finishReason": "STOP"}]}
            if forma[0] and c == 200:
                r = forma[0]
            s.send_response(c); s.end_headers(); s.wfile.write(json.dumps(r).encode())


    sv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), G)
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    voce.URL = f"http://127.0.0.1:{sv.server_port}/{{m}}"
    sonni = []; voce.dormi = sonni.append
    altrove = []

    class Altrove(http.server.BaseHTTPRequestHandler):
        def do_GET(s): altrove.append(dict(s.headers)); s.send_response(200); s.end_headers()
        do_POST = do_GET
        def log_message(s, *a): pass

    class Rimanda(Altrove):
        def do_POST(s): s.send_response(302); s.send_header("Location", f"http://127.0.0.1:{sa.server_port}/"); s.end_headers()
    sa, sr = (http.server.ThreadingHTTPServer(("127.0.0.1", 0), x) for x in (Altrove, Rimanda))
    [threading.Thread(target=x.serve_forever, daemon=True).start() for x in (sa, sr)]
    voce.URL, vero = f"http://127.0.0.1:{sr.server_port}/{{m}}", voce.URL
    rifiuta("rimando a un altro indirizzo", lambda: voce.una("Ciao.", "Kore", ["b"]), "altro indirizzo"); ok("la chiave non lo segue", altrove == [])
    voce.URL = vero
    voce.genera("z", ["a", "b"])
    ok(f"chiave finita scartata, limite al minuto atteso {viste} {sonni}", viste == ["a", "b", "b"] and sonni == [8.5])
    p = voce.pcm(next((T / "p/z/voce").glob("*.wav")))
    ok(f"solo audio, niente intestazione ne' firma {len(p)}", len(p) == 2 * 48000 * 2 and max(voce.array.array("h", p)) < 4300)
    q = voce.array.array("h", voce.sfuma(p)); ok("bordi sfumati", q[0] == q[-1] == 0 and q[5000] == voce.array.array("h", p)[5000])
    rifiuta("frequenza cambiata", lambda: voce.solo_audio(wav(b"\0\0" * 9, 16000)), "formato")
    ok("PCM nudo accettato", voce.solo_audio(b"\1\0\2\0") == b"\1\0\2\0")
    ok("solo il testo, nessuna istruzione", corpi[-1] == "Ciao.")
    voce.genera("z", [])
    ok("gia' letta: nessuna richiesta", len(viste) == 3)
    studio.monta("z")
    s, d = info(T / "u/z/video.mp4"); ok(f"durata dalla voce {d}", abs(d - 2.5) < 0.1)
    import credito
    from datetime import datetime


    def parte(sec): return {"inlineData": {"data": base64.b64encode(wav(b"\x00\x10" * int(24000 * sec))).decode()}}


    def mostrato(chiavi, paga=None):
        vere = set(credito.PAGA)
        if paga: credito.PAGA.clear(); credito.PAGA.update(paga)
        with contextlib.redirect_stdout(io.StringIO()) as o: credito.mostra(chiavi)
        credito.PAGA.clear(); credito.PAGA.update(vere)
        return o.getvalue()


    def righe(): return len([1 for x in (T / "u/gemini_uso.jsonl").read_text().splitlines() if '"out"' in x])


    c = credito.stato(["a", "b"])
    ok(f"contatore {c}", c["usate"] == [10, 1] and c["restano"] == 9 and abs(c["minuti"] * 60 - 2) < 0.1)
    ok("prezzo 2026 e 2027", credito.dollari({"ts": 1796083200, "in": 0, "out": 10**6}) == 9 and credito.dollari({"ts": 1800000000, "in": 0, "out": 10**6}) == 18)
    domani = datetime.fromtimestamp(datetime.now().timestamp() + 86400, credito.ROMA)
    ok("domani si riparte", credito.stato(["a", "b"], domani)["restano"] == 20)
    ok("chiave mai nel file", '"k": "a"' not in (T / "u/gemini_uso.jsonl").read_text())
    p0 = righe(); forma[0] = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "x"}]}}]}
    rifiuta("senza audio: due richieste, non otto", lambda: voce.una("Ciao.", "Kore", ["b", "c"]), "senza audio")
    ok("e tutte e due contate", righe() == p0 + 2)
    forma[0] = {"candidates": [{"finishReason": "STOP", "content": {"parts": [parte(1), parte(2)]}}]}
    ok("parti unite", len(voce.una("Ciao.", "Kore", ["b"])) == 3 * 48000)
    forma[0] = {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [parte(1)]}}]}
    rifiuta("audio troncato", lambda: voce.una("Ciao.", "Kore", ["b"]), "troncato")
    forma[0] = {"candidates": [{"content": {"parts": [parte(0.05)]}}]}
    rifiuta("audio quasi vuoto", lambda: voce.una("Ciao.", "Kore", ["b"]), "senza audio")
    forma[0] = None
    ok("indirizzo: tempo in piu'", voce.massimo("Apri http://127.0.0.1:28765/callback") > 12)
    rifiuta("chiave rifiutata", lambda: voce.una("Ciao.", "Kore", ["no"]), "rifiutate")
    c = credito.stato(["no", "nuova"], domani); ok(f"chiave rifiutata fuori dal conto, anche domani {c['usate']}", c["rifiutate"] == [1] and c["restano"] == 10)
    credito.PAGA.add("paga"); credito.TETTO = 0.5; viste.clear()
    voce.una("Ciao.", "Kore", ["a", "paga"]); r = credito._righe()
    ok(f"prima gratis, poi a pagamento {viste}", viste == ["a", "paga"] and 0 < credito.speso(r) < 0.001)
    credito.segna("paga", {"promptTokenCount": 1, "candidatesTokenCount": 60000}); viste.clear()
    rifiuta("tetto di spesa", lambda: voce.una("Ciao.", "Kore", ["paga"]), "finite"); ok("e nessuna richiesta pagata", viste == [])
    # soldi: tetto di spesa e chiavi a pagamento
    FU = T / "u/gemini_uso.jsonl"


    def costo(dentro, fuori): return credito.dollari({"ts": time.time(), "in": dentro, "out": fuori})     # il prezzo cambia col 2027


    def nuovo_conto(tetto):
        FU.unlink(missing_ok=True); credito.TETTO = tetto; viste.clear(); sonni.clear()


    credito.PAGA.update({"taglia-p", "giu-p"})
    nuovo_conto(0.5); voce.una("Ciao.", "Kore", ["minuto", "paga"])
    ok(f"limite al minuto: prima si aspetta {viste} {sonni}", viste == ["minuto"] * 4 + ["paga"] and sonni == [8.2] * 3)
    nuovo_conto(0.5); voce.una("Ciao.", "Kore", ["minuto", "c", "paga"]); ok("altra gratuita buona: niente pagamento", viste == ["minuto", "c"] and credito.speso(credito._righe()) == 0)
    nuovo_conto(0.5); q = ["a", "paga"]; voce.una("Ciao.", "Kore", q); voce.una("Ciao.", "Kore", q)
    ok("gratuita finita: si riprova a ogni frase", viste == ["a", "paga"] * 2)
    r = credito._righe(); ok("riga vera al posto della stima", len([x for x in r if x.get("pag")]) == 2 and not any("pre" in x for x in r) and abs(credito.speso(r) - 2 * costo(0, 50)) < 1e-6)
    nuovo_conto(0.0015)
    for _ in range(4):
        rifiuta("risposta persa", lambda: voce.una("Ciao.", "Kore", ["taglia-p"]))
    ok(f"risposte perse contate, il tetto ferma {viste}", 1 <= len(viste) <= 2 and 0 < credito.speso(credito._righe()) <= 0.0015)
    nuovo_conto(0.5); rifiuta("503", lambda: voce.una("Ciao.", "Kore", ["giu-p"]), "non risponde"); ok("503: quattro prove, niente addebito", len(viste) == 4 and credito.speso(credito._righe()) == 0)
    nuovo_conto(0.5); u = voce.URL; voce.URL = "http://127.0.0.1:1/{m}"
    rifiuta("rete assente: errore pulito", lambda: voce.una("Ciao.", "Kore", ["paga"]), "non risponde"); ok("e niente addebito", credito.speso(credito._righe()) == 0); voce.URL = u
    nuovo_conto(0.5); credito.PAGA.add("finta-p")
    with contextlib.redirect_stdout(io.StringIO()) as o: rifiuta("chiave a pagamento senza fatturazione", lambda: voce.una("Ciao.", "Kore", ["finta-p"]), "finite")
    print(o.getvalue()); ok("detto chiaro, limite annotato", "non ha la fatturazione" in o.getvalue() and credito._righe()[-1]["limite"] == "PerDay-FreeTier 10 32462s" and credito.speso(credito._righe()) == 0)
    nuovo_conto(0.0001); rifiuta("una sola richiesta oltre il tetto", lambda: voce.una("Ciao.", "Kore", ["paga"])); ok("non parte", viste == [])
    FU.unlink(missing_ok=True); FU.mkdir(); credito.TETTO = 0.5; viste.clear()
    rifiuta("contatore non scrivibile", lambda: voce.una("Ciao.", "Kore", ["paga"])); ok("contatore non scrivibile: non si paga", viste == []); FU.rmdir()
    nuovo_conto(0.5); forma[0] = {"usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 1000}, "candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(wav(b"\0\0" * 9, 48000)).decode()}}]}}]}
    rifiuta("formato cambiato", lambda: voce.una("Ciao.", "Kore", ["paga"]), "formato"); ok("ma contato", abs(credito.speso(credito._righe()) - costo(3, 1000)) < 1e-6)
    nuovo_conto(0.5); forma[0] = {"usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 55500}, "candidates": [{"content": {"parts": [parte(14)]}}]}
    ok("audio lungo pagato: tenuto se il secondo non si puo' fare", len(voce.leggi_voce("Ciao.", "Kore", ["paga"])) == 14 * 48000 and viste == ["paga"])
    forma[0] = None
    # prima TUTTE le gratuite: due risposte vuote non aprono il pagamento
    nuovo_conto(0.5); voce.una("Ciao.", "Kore", ["vuota1", "vuota2", "c", "paga"])
    ok(f"due gratuite vuote: si prova la terza {viste}", viste == ["vuota1", "vuota2", "c"] and credito.speso(credito._righe()) == 0)
    nuovo_conto(0.5); voce.una("Ciao.", "Kore", ["vuota1", "vuota2", "b", "paga"])
    ok(f"due vuote e una al limite: si aspetta quella {viste} {sonni}", viste == ["vuota1", "vuota2", "b", "b"] and sonni == [8.5])
    nuovo_conto(0.5); voce.una("Ciao.", "Kore", ["vuota1", "b", "paga"]); ok(f"vuota due volte: tocca all'altra {viste}", viste == ["vuota1", "b"] * 2)
    credito.PAGA.update({"vuota-p", "vuota-q", "vuota-r"}); nuovo_conto(0.5)
    rifiuta("a pagamento vuote", lambda: voce.una("Ciao.", "Kore", ["vuota1", "vuota-p", "vuota-q", "vuota-r"]), "senza audio"); ok(f"al massimo due pagate {viste}", viste == ["vuota1"] * 2 + ["vuota-p", "vuota-q"])
    # rifiuti di Google
    for k in ("401", "402", "giorno"):
        nuovo_conto(0.5); rifiuta(f"chiave {k}", lambda: voce.una("Ciao.", "Kore", [k]), "finite"); ok(f"{k}: una richiesta sola {viste} {sonni}", viste == [k] and sonni == [])
    credito.PAGA.update({"402", "pieno-p"}); nuovo_conto(0.5)
    rifiuta("pagamento rifiutato", lambda: voce.una("Ciao.", "Kore", ["402"])); q = mostrato(["b", "402"]); ok("chiave a pagamento senza saldo: detto", "a pagamento col credito esaurito" in q and "rifiutata" not in q and "402" not in mostrato(["b"], {"paga"}))
    rifiuta("429 senza attesa sulla pagata: detto cosa guardare", lambda: voce.una("Ciao.", "Kore", ["pieno-p"]), "Fatturazione")
    # il tetto e' di oggi, non di sempre
    nuovo_conto(0.5); credito._aggiungi({"ts": int(time.time()) - 172800, "k": "x", "pag": 1, "in": 0, "out": 60000}); voce.una("Ciao.", "Kore", ["paga"])
    ok("spesa dell'altro ieri fuori dal tetto", viste == ["paga"]); credito.segna("paga", {"candidatesTokenCount": 10000}); q = mostrato(["paga"])
    ok("mostra: speso oggi", f"{costo(0, 10050):.3f} oggi (tetto 0.50" in q and f"{costo(0, 10050):.3f} dollari in tutto" not in q)
    # .env: tetto e ordine delle chiavi
    credito.PAGA.clear(); E = {"GEMINI_API_KEY": "a,p,b", "GEMINI_API_KEY_PAGAMENTO": "p"}
    for x, y in {None: 0, "": 0, "0": 0, "0.50": 0.5, "99": 20, "-1": 0, "nan": 0}.items():
        credito.TETTO = 7; q = voce.da_ambiente(E | ({} if x is None else {"GEMINI_TETTO_GIORNO": x})); ok(f"tetto {x!r} = {credito.TETTO}", credito.TETTO == y)
    ok(f"prima le gratuite, chiave doppia solo a pagamento {q}", q == ["a", "b", "p"] and credito.PAGA == {"p"})
    credito.PAGA.clear(); rifiuta("tetto a parole", lambda: voce.da_ambiente(E | {"GEMINI_TETTO_GIORNO": "mezzo"}), "serve un numero")
    credito.PAGA.add("paga")
    import threading as th
    nuovo_conto(0.0016); esiti = []
    def corsa():
        try: voce.una("Ciao.", "Kore", ["paga"]); esiti.append(1)
        except progetto.Errore: esiti.append(0)
    tt = [th.Thread(target=corsa) for _ in range(6)]; [x.start() for x in tt]; [x.join() for x in tt]
    ok(f"sei progetti insieme: tetto comune {esiti}", 1 <= sum(esiti) < 6 and credito.speso(credito._righe()) <= 0.0016)
    nuovo_conto(0.5); credito.segna("a", esaurita=True); credito.segna("b", secondi=2)
    credito.PAGA.clear()
    rifiuta("chiave rovinata, non mostrata", lambda: voce.chiavi_da("ab,c\u20acd"), "non validi")
    ok("chiavi doppie o a capo", voce.chiavi_da("a, b\na") == ["a", "b"])
    (T / "u/gemini_uso.jsonl").open("a").write('{"ts": 17'); credito.segna("b", secondi=1)
    ok("riga rovinata saltata", credito.stato(["b"])["richieste"] == righe())
    import fcntl
    bl = open(T / "p/z/voce/.blocco", "w"); fcntl.flock(bl, fcntl.LOCK_EX)
    scrivi("z", scene=[{"tipo": "titolo", "titolo": "A", "voce": "Altro."}])
    rifiuta("due letture insieme", lambda: voce.genera("z", ["b"]), "in corso"); bl.close()
    rifiuta("tutte finite", lambda: voce.una("x", "Kore", ["a"]), "finite per oggi")
    # doppiaggio: video blu di 8 s con tono basso, due frasi finte da 2 s a 1 s e 5 s
    b = scrivi("dop", sopra="o.mp4", scene=[{"tipo": "battuta", "da": 1, "voce": "Prima."}, {"tipo": "battuta", "da": 5, "voce": "Seconda."}])
    ff("-f", "lavfi", "-i", "color=blue:s=360x640:r=30:d=8", "-f", "lavfi", "-i", "sine=200:d=8", "-pix_fmt", "yuv420p", b / "o.mp4")
    voce.genera("dop", ["b"]); studio.monta("dop")
    s, d = info(T / "u/dop/video.mp4"); ok(f"doppiaggio: stessa durata e misura {d}", abs(d - 8) < 0.1 and s["video"]["width"] == 360)
    srt = (T / "u/dop/sottotitoli.srt").read_text(); ok("doppiaggio: tempi", "00:00:01,000 --> 00:00:03,000" in srt and "00:00:05,000" in srt)
    def tono(t):  # quanto resta del tono originale
        r = subprocess.run(["ffmpeg", "-ss", str(t), "-t", "0.5", "-i", str(T / "u/dop/video.mp4"), "-af", "bandpass=f=200:w=40,volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(r.split("mean_volume: ")[1].split()[0])
    ok(f"doppiaggio: originale basso sotto la voce {tono(2)} {tono(4.4)}", tono(2) < tono(4.4) - 6)
    scrivi("dop", sopra="o.mp4", scene=[{"tipo": "battuta", "da": 1, "voce": "Prima."}, {"tipo": "battuta", "da": 2, "voce": "Seconda."}])
    rifiuta("frase che non ci sta", lambda: studio.monta("dop"), "troppo lunghe")
    prolisso[0] = True
    a = voce.leggi_voce("uno due tre quattro cinque sei sette otto nove dieci undici dodici", "Kore", ["b"])
    ok("audio troppo lungo: rifatto", len(a) == 96000 and corpi[-2:] == [corpi[-1]] * 2)
    scrivi("w", voce="../x", scene=[{"tipo": "titolo", "titolo": "A", "voce": "Ciao."}])
    rifiuta("nome voce strano", lambda: voce.genera("w", ["b"]), "voce")

if PARTE == "youtube":          # YouTube finto
    b = scrivi("x", scene=[{"tipo": "titolo", "titolo": "A", "audio": "v.wav", "voce": "Uno."}]); ff("-f", "lavfi", "-i", "sine=440:d=2", b / "v.wav")
    scrivi("y", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 0.5}]); scrivi("z", scene=[{"tipo": "titolo", "titolo": "A", "voce": "Ciao."}]); studio.monta("x"); studio.monta("y")
    class Finto:
        def __init__(s, canale="C", rotto=()): s.chiamate, s.canale, s.rotto, s.ultimo, s.guai, s.esito, s.su = [], canale, list(rotto), "", {}, "public", "processed"
        def __getattr__(s, nome):
            def f(*a, **k):
                s.chiamate.append((nome, k)); s.ultimo = nome if nome not in ("list",) else s.ultimo + "." + nome
                return s
            return f
        def next_chunk(s):
            if s.rotto and s.rotto[0] != "miniatura":
                raise s.rotto.pop(0)
            return None, {"id": "abc"}
        def execute(s):
            if s.ultimo == "channels.list":
                return {"items": [{"id": s.canale, "snippet": {"title": "Canale"}}]}
            if s.ultimo in s.guai:
                raise s.guai.pop(s.ultimo)
            if s.ultimo == "update":
                return {"status": {"privacyStatus": s.esito}}
            if s.ultimo == "captions.list":
                return {"items": [{"id": "T", "snippet": {"language": "it", "name": "", "trackKind": "standard"}}]}
            if s.ultimo == "set" and s.rotto:
                raise s.rotto.pop() and ConnectionResetError()
            return {"items": [{"processingDetails": {"processingStatus": "succeeded"}, "status": {"privacyStatus": "private", "license": "youtube", "embeddable": True, "uploadStatus": s.su, "rejectionReason": "duplicate"}}]}


    youtube.SEGRETI = T / "s"; youtube.SEGRETI.mkdir(); youtube.dormi = lambda n: None
    rifiuta("senza canale salvato", lambda: youtube.carica("x", Finto()), "canale diverso")
    youtube.scrivi(T / "s/canale.json", json.dumps({"id": "C"}))
    ok("file segreti 600", oct((T / "s/canale.json").stat().st_mode)[-3:] == "600")
    rifiuta("canale sbagliato", lambda: youtube.carica("x", Finto("ALTRO")), "canale diverso")
    import httplib2
    yt = Finto(rotto=[httplib2.ServerNotFoundError(), ConnectionResetError(), "miniatura"])
    youtube.carica("x", yt)
    stato = json.loads((T / "u/x/caricato.json").read_text())
    ok(f"rete caduta: ripreso, sottotitoli messi, miniatura no {stato['fatti']}", stato["fatti"] == ["sottotitoli"] and len([1 for c, _ in yt.chiamate if c == "insert"]) == 2)
    youtube.completa("x", Finto())
    ok("completa mette la miniatura", json.loads((T / "u/x/caricato.json").read_text())["fatti"] == ["sottotitoli", "miniatura"])
    k = next(k for c, k in yt.chiamate if c == "insert")
    ok("carica privato", k["body"]["status"]["privacyStatus"] == "private" and k["notifySubscribers"] is False)
    rifiuta("mai due volte", lambda: youtube.carica("x", yt), "gia'")
    yt = Finto()
    rifiuta("pubblica senza --si", lambda: youtube.pubblica("x", False, yt), "--si")
    ok("e niente e' partito", not yt.chiamate)
    from googleapiclient.errors import HttpError
    def guaio(st, reason): return HttpError(httplib2.Response({"status": st, "content-type": "application/json"}), json.dumps({"error": {"code": st, "message": "SEGRETO", "errors": [{"reason": reason, "message": "SEGRETO"}]}}).encode())
    def detto(f):
        with contextlib.redirect_stdout(io.StringIO()) as o: f()
        return o.getvalue()
    import google.oauth2.credentials as gc, hashlib, runpy
    veri, gc.Credentials.from_authorized_user_file = (gc.Credentials.from_authorized_user_file, sys.argv), lambda *a: (_ for _ in ()).throw(guaio(403, "quotaExceeded"))
    (T / "sg").mkdir(); (T / "sg/permesso.json").write_text("{}"); os.environ["SEGRETI"], sys.argv = str(T / "sg"), ["youtube", "canale"]
    try: runpy.run_path("/app/youtube.py", run_name="__main__"); u = ""
    except SystemExit as e: u = str(e)
    gc.Credentials.from_authorized_user_file, sys.argv = veri; del os.environ["SEGRETI"]
    ok(f"errore di Google: sigla si', testo no ({u})", u == "ERRORE: HttpError 403 quotaExceeded")
    (T / "u/imp").mkdir(); (T / "u/imp/video.mp4").write_bytes(b"ab" * (1 << 20) + b"c"); (T / "u/imp/scheda.json").write_text("{}")
    ok("impronta a pezzi uguale a quella intera", youtube.impronta(T / "u/imp") == hashlib.sha256(b"ab" * (1 << 20) + b"c{}").hexdigest() and youtube.hash_di(T / "u/imp/manca") == hashlib.sha256(b"").hexdigest())
    f2 = Finto(); f2.su = "rejected"; rifiuta("video rifiutato da YouTube", lambda: youtube.pubblica("x", True, f2), "rejected duplicate"); ok("nessun update", "update" not in [c for c, _ in f2.chiamate])
    f2 = Finto(); f2.esito = "private"; rifiuta("rimasto privato", lambda: youtube.pubblica("x", True, f2), "non risulta pubblico"); ok("stato non cambiato", json.loads((T / "u/x/caricato.json").read_text())["stato"] == "private")
    rifiuta("pubblica su un altro canale", lambda: youtube.pubblica("x", True, Finto("ALTRO")), "canale diverso")
    mini = (T / "u/x/miniatura.jpg").read_bytes(); (T / "u/x/miniatura.jpg").write_bytes(mini + b"x")
    rifiuta("miniatura cambiata dopo", lambda: youtube.pubblica("x", True, Finto()), "miniatura")
    f2 = Finto(); f2.guai = {"set": guaio(403, "forbidden")}; q = detto(lambda: youtube.completa("x", f2)); ok(f"motivo vero, mai il messaggio: {q.strip()}", "forbidden" in q and "verify" in q and "SEGRETO" not in q)
    f2 = Finto(); youtube.completa("x", f2); ok("completa rimette solo la miniatura", [c for c, _ in f2.chiamate if c in ("set", "insert")] == ["set"])
    (T / "u/x/miniatura.jpg").write_bytes(mini); youtube.completa("x", Finto())
    c0 = json.loads((T / "u/x/caricato.json").read_text()); c0["fatti"].remove("sottotitoli"); (T / "u/x/caricato.json").write_text(json.dumps(c0))
    f2 = Finto(); f2.guai = {"insert": guaio(409, "captionExists")}; youtube.completa("x", f2)
    ok("sottotitoli gia' li': sostituiti", next(k for c, k in f2.chiamate if c == "update")["body"]["id"] == "T" and "sottotitoli" in json.loads((T / "u/x/caricato.json").read_text())["fatti"])
    youtube.pubblica("x", True, yt)
    k = next(k for c, k in yt.chiamate if c == "update")
    ok("stato pubblico segnato", json.loads((T / "u/x/caricato.json").read_text())["stato"] == "public")
    q = json.loads((T / "p/x/video.json").read_text()); (T / "p/x/video.json").write_text(json.dumps(q | {"titolo": "Altro"}))
    studio.monta("x")
    rifiuta("rimontato dopo il caricamento", lambda: youtube.pubblica("x", True, Finto()), "rimontato")
    f2 = Finto(rotto=[guaio(400, "invalidTags")])
    try: youtube.carica("y", f2); ok("4xx", False)
    except HttpError: ok("rifiuto certo: segno tolto, si puo' rifare", not (T / "u/y/caricamento_in_corso").exists() and not (T / "u/y/caricato.json").exists())
    class Lento(Finto):     # un altro comando finisce mentre questo parla con Google
        def execute(s): (T / "u/y/caricato.json").write_text('{"id": "PRIMO"}'); return super().execute()
    f2 = Lento(); rifiuta("due comandi insieme", lambda: youtube.carica("y", f2), "gia' caricato"); ok("nessun doppione", "insert" not in [c for c, _ in f2.chiamate] and not (T / "u/y/caricamento_in_corso").exists()); (T / "u/y/caricato.json").unlink()
    (T / "u/y/caricamento_in_corso").touch()
    rifiuta("non si rimonta durante il caricamento", lambda: studio.monta("y"), "in corso")
    rifiuta("caricamento a meta': non si rifa'", lambda: youtube.carica("y", Finto()), "a meta'")
    ok("pubblica tiene il resto", k["body"]["status"] == {"privacyStatus": "public", "license": "youtube", "embeddable": True})
    studio.monta("z", muto=True)
    rifiuta("prova muta non si carica", lambda: youtube.carica("z", yt), "muto")
    rifiuta("non collegato", lambda: (setattr(youtube, "SEGRETI", T), youtube.servizio()), "collega")

    # sostituisci: il vecchio si tocca per ultimo, e solo se il nuovo e' uscito
    class Due(Finto):
        def __init__(s, **k):
            super().__init__(); s.v = {"abc": {"privacyStatus": "private", "uploadStatus": "processed"}, "VECCHIO0001": {"privacyStatus": "public", "uploadStatus": "processed", "license": "youtube"}}
            s.di, s.fermo, s.sordo, s.no, s.perso, s.vuoti = "C", False, False, None, False, 0; s.__dict__.update(k)
        def execute(s):
            nome, k = s.chiamate[-1]
            if s.ultimo.startswith("channels"): return {"items": [{"id": s.canale, "snippet": {"title": "Canale"}}]}
            if nome == "update":
                i, q = k["body"]["id"], k["body"]["status"]
                if s.no == i: raise guaio(403, "forbidden")
                if not (s.fermo and i == "abc"): s.v[i] = {"uploadStatus": s.v[i]["uploadStatus"]} | q
                return {"status": q}
            if nome == "delete":
                if s.no == k["id"]: raise guaio(403, "forbidden")
                if s.perso: s.perso = False; s.vuoti = 1; raise ConnectionResetError()
                if not s.sordo: s.v.pop(k["id"], None)
                return ""
            if s.vuoti and k["id"] == "VECCHIO0001" and any(c == "delete" for c, _ in s.chiamate): s.vuoti -= 1; return {"items": []}
            return {"items": [{"id": k["id"], "snippet": {"channelId": s.di if k["id"] != "abc" else "C"}, "status": dict(s.v[k["id"]])}] if k["id"] in s.v else []}
        fatte = property(lambda s: [(c, k.get("id") or k["body"]["id"]) for c, k in s.chiamate if c in ("update", "delete")])
    def pronto_(): (T / "u/x/caricato.json").write_text(json.dumps({k: q for k, q in json.loads((T / "u/x/caricato.json").read_text()).items() if k not in ("sostituisce", "uscito")} | {"stato": "private", "messi": {}, "impronta": youtube.impronta(T / "u/x")}))
    segno_ = lambda: json.loads((T / "u/x/caricato.json").read_text()).get("sostituisce")
    youtube.SEGRETI = T / "s"; W = "VECCHIO0001"; cambio = lambda f, modo="cancella", si=True, v=W: detto(lambda: youtube.sostituisci("x", v, modo, si, f))
    import tinte
    c_ = [tinte.di({"titolo": x_}) for x_ in ("Cioccolata calda", "Curare il prato", "Impastare il cemento", "Rendere pratico un armadio")]
    ok(f"barretta: il colore segue l'argomento {c_}", c_ == ["#a8642c", "#4caf50", "#a3a39c", tinte.GIALLO] and tinte.di({"titolo": "caffè", "colore": "#123456"}) == "#123456")
    ok("barretta: conta anche il testo delle scene, il titolo pesa di piu'", tinte.di({"titolo": "x", "scene": [{"voce": "Pianta nel prato."}]}) == "#4caf50" and tinte.di({"titolo": "Caffè", "scene": [{"voce": "Prato, erba, foglie, giardino."}]}) == "#a8642c")
    class Uscita:                                        # solo «status», come lo tiene YouTube: quello che non si rimanda si azzera
        def __init__(s, **st): s.st, s.messi = {"privacyStatus": "private", "uploadStatus": "processed", "license": "youtube"} | st, []
        def videos(s): return s
        def channels(s): return s
        def list(s, **k): s.fa = lambda: {"items": [{"id": "C", "snippet": {"title": "c"}}]} if k.get("mine") else {"items": [{"id": "abc", "status": dict(s.st)}]}; return s
        def update(s, body, **k):
            def f():
                s.messi.append(body["status"]); s.st = {"uploadStatus": "processed"} | body["status"]; return {"status": dict(s.st)}
            s.fa = f; return s
        def execute(s): return s.fa()
    g_ = youtube.USCITE / "stati_canale.json"; prima_g = g_.read_text() if g_.exists() else None
    D1, D2 = "2099-01-01T10:00:00Z", "2099-02-02T11:30:00Z"
    dati_ = lambda: json.loads(g_.read_text()).get("programmati")
    pg = lambda f, d, si=True: detto(lambda: youtube.programma("x", d, si, f))
    pronto_(); u_ = Uscita(); rifiuta("programma senza --si", lambda: pg(u_, D1, False), "--si"); rifiuta("data storta", lambda: pg(u_, "domani"), "non valida")
    rifiuta("data passata", lambda: pg(u_, "2001-01-01T00:00:00Z"), "passata"); ok("fin qui niente e' partito", not u_.messi)
    pg(u_, D1); ok(f"programmata: resta privato, con la data {u_.st}", u_.st["privacyStatus"] == "private" and u_.st["publishAt"] == D1 and u_.st["license"] == "youtube" and dati_()["abc"] == D1)
    pg(u_, D2); ok("data cambiata", u_.st["publishAt"] == D2 and dati_()["abc"] == D2)
    pg(u_, ""); ok(f"data tolta: privato senza data {u_.st}", u_.st["privacyStatus"] == "private" and "publishAt" not in u_.st and "abc" not in dati_())
    n_ = len(u_.messi); pg(u_, ""); ok("toglierla due volte: nessuna modifica", len(u_.messi) == n_)
    u_ = Uscita(privacyStatus="public"); rifiuta("video pubblico: non si tocca", lambda: pg(u_, D1), "non è privato"); ok("nessuna modifica", not u_.messi)
    c_ = T / "u/x/caricato.json"; c_.write_text(json.dumps(json.loads(c_.read_text()) | {"uscito": True})); rifiuta("gia' stato pubblico: no", lambda: pg(Uscita(), D1), "mai usciti")
    pronto_(); g_.write_text(prima_g) if prima_g else g_.unlink()
    pronto_(); f2 = Due(); rifiuta("sostituisci senza --si", lambda: cambio(f2, si=False), "--si"); ok("e niente e' partito", not f2.chiamate)
    rifiuta("se stesso: no", lambda: cambio(Due(), v="abc"), "non valida"); rifiuta("modo inventato: no", lambda: cambio(Due(), modo="tutto"), "non valida")
    f2 = Due(); cambio(f2); ok(f"cancella: prima esce il nuovo, poi sparisce il vecchio {f2.fatte}", f2.fatte == [("update", "abc"), ("delete", W)] and W not in f2.v and f2.v["abc"]["privacyStatus"] == "public" and segno_() == {"id": W, "modo": "cancella", "giro": "", "fatto": True, "sparito": True})
    f2 = Due(v={"abc": {"privacyStatus": "public", "uploadStatus": "processed"}}); cambio(f2); ok("rifarlo a cose fatte: nessuna modifica", not f2.fatte and segno_()["fatto"])
    pronto_(); (T / "u/vecchio").mkdir(); (T / "u/vecchio/caricato.json").write_text(json.dumps({"id": W, "stato": "public", "fatti": []})); f2 = Due(); cambio(f2, "privato"); q = json.loads((T / "u/vecchio/caricato.json").read_text())
    ok("privato: niente si cancella, e il file del vecchio lo sa", f2.fatte == [("update", "abc"), ("update", W)] and f2.v[W]["privacyStatus"] == "private" and q["stato"] == "private" and segno_()["fatto"])
    pronto_(); cambio(Due()); ok("cancellato: il progetto vecchio risulta sparito", json.loads((T / "u/vecchio/caricato.json").read_text())["sparito"] > 0)
    for nome, f2, dice in (("di un altro canale", Due(di="ALTRO"), "non e' di questo canale"), ("nuovo ancora in elaborazione", Due(), "elaborando"), ("vecchio che non c'e'", Due(), "non c'e' piu'"), ("nuovo che non c'e'", Due(), "video nuovo non e' sul canale"),
                           ("canale collegato diverso", Due(canale="ALTRO"), "canale diverso")):
        pronto_()
        if "elaborazione" in nome: f2.v["abc"]["uploadStatus"] = "uploaded"
        if "vecchio che" in nome: del f2.v[W]
        if "nuovo che" in nome: del f2.v["abc"]
        rifiuta(f"sostituisci, {nome}", lambda: cambio(f2), dice); ok("e nessuno dei due e' cambiato", not f2.fatte and segno_() is None)
    pronto_(); f2 = Due(fermo=True); rifiuta("YouTube dice pubblico ma non lo e'", lambda: cambio(f2), "vecchio non e' stato toccato"); ok("il vecchio e' ancora li'", f2.fatte == [("update", "abc")] and f2.v[W]["privacyStatus"] == "public" and segno_()["fatto"] is False)
    pronto_(); f2 = Due(no="abc")
    try: cambio(f2); ok("nuovo rifiutato", False)
    except HttpError: ok("nuovo rifiutato: il vecchio non si tocca", f2.fatte == [("update", "abc")] and W in f2.v and segno_() is None)
    pronto_(); f2 = Due(no=W)
    try: cambio(f2); ok("cancellazione rifiutata", False)
    except HttpError: ok("cancellazione rifiutata: resta il segno a meta'", W in f2.v and segno_()["fatto"] is False)
    f2.no = None; f2.chiamate.clear(); cambio(f2); ok("e rifarlo finisce solo quello che mancava", f2.fatte == [("delete", W)] and segno_()["fatto"])
    pronto_(); f2 = Due(sordo=True); rifiuta("dice cancellato ma c'e' ancora", lambda: cambio(f2), "non si sa"); ok("non lo da' per fatto", segno_()["fatto"] is False)
    pronto_(); f2 = Due(perso=True); rifiuta("risposta persa e una lettura vuota: non basta", lambda: cambio(f2), "non si sa"); ok("il vecchio c'e' ancora davvero", W in f2.v and segno_()["fatto"] is False)
    # com'e' finita davvero, e l'elenco del canale che non lo mostra piu'
    g = T / "u/stati_canale.json"; g.write_text(json.dumps({"ora": 5, "video": {W: "public", "ALTRO": "public"}})); pronto_(); youtube.sostituisci("x", W, "cancella", True, Due(), "G1"); q = json.loads(g.read_text())
    ok("cancellato: fra gli spariti, e il segno dice di quale richiesta", W not in q["video"] and "ALTRO" in q["video"] and q["spariti"][W] > 0 and segno_()["giro"] == "G1")
    f2 = Due(); del f2.v[W]; cambio(f2, "privato"); ok("sparito, rifatto con «privato»: il segno dice sparito", segno_()["sparito"] is True and segno_()["modo"] == "privato")
    class Svanisce(Due):                                 # c'e' alla prima lettura, poi qualcuno lo cancella da Studio
        def execute(s):
            r = super().execute()
            if s.chiamate[-1][0] == "update": s.v.pop(W, None)
            return r
    pronto_(); cambio(Svanisce(), "privato"); ok("svanito in mezzo: sparito, non privato", segno_()["sparito"] is True)
    pronto_(); cambio(Due(), "privato"); ok("privato vero: non sparito", segno_()["sparito"] is False)
    shutil.rmtree(T / "u/vecchio"); g.write_text(json.dumps({"ora": 5, "video": {}})); pronto_(); f2 = Due(); cambio(f2, "privato")
    class Tanti(Due):
        def execute(s): return {"items": [{"id": i, "status": s.v[i]} for i in s.chiamate[-1][1]["id"].split(",") if i in s.v]}
    f3 = Tanti(v=f2.v); detto(lambda: youtube.stati(f3)); q = json.loads(g.read_text()); ok(f"vecchio senza file sul PC: la rilettura lo segue {q['video']}", q["video"][W] == "private")
    class Vuota(Tanti):
        def execute(s): return {"items": []}
    detto(lambda: youtube.stati(Vuota())); ok("una risposta vuota non lo fa dimenticare", json.loads(g.read_text())["video"].get(W) == "private")
    class Intanto(Tanti):                                # un altro comando scrive mentre si legge
        def execute(s): r = super().execute(); youtube.segna(None, W, "private"); return r
    g.write_text(json.dumps({"ora": 5, "video": {W: "public"}})); detto(lambda: youtube.stati(Intanto(v={W: {"privacyStatus": "public"}}))); ok("scritto mentre si leggeva: vince", json.loads(g.read_text())["video"][W] == "private")
    g.unlink(); youtube.segna(None, W, "private"); ok("nessun elenco degli stati: si crea, e la pagina non ci crede ancora", json.loads(g.read_text()) == {"ora": 0, "video": {W: "private"}})
    g.write_text(json.dumps({"ora": 5, "video": {}, "spariti": {W: youtube.time.time() - 3600, "abc": youtube.time.time()}})); (T / "u/vivo").mkdir(); (T / "u/vivo/caricato.json").write_text(json.dumps({"id": W})); detto(lambda: youtube.stati(Tanti(v={W: {"privacyStatus": "public"}, "abc": {"privacyStatus": "public"}}))); z = json.loads(g.read_text())
    ok(f"creduto sparito ma riletto vivo: torna; appena sparito: resta {z}", z["video"] == {W: "public"} and set(z["spariti"]) == {"abc"}); shutil.rmtree(T / "u/vivo")
    detto(lambda: youtube.stati(Tanti(v={W: {"privacyStatus": "private", "publishAt": "2099-01-01T10:00:00Z"}}))); a_ = json.loads(g.read_text()).get("programmati"); youtube.segna(None, W, "public"); b_ = json.loads(g.read_text()).get("programmati")
    detto(lambda: youtube.stati(Tanti(v={W: {"privacyStatus": "private"}}))); ok(f"programmato, poi pubblico, poi privato: la data non resta {a_} {b_}", a_ == {W: "2099-01-01T10:00:00Z"} and b_ == {} and "programmati" not in json.loads(g.read_text()))
    q["spariti"] = {"MORTO": youtube.time.time(), "ANTICO": 5}; g.write_text(json.dumps(q)); detto(lambda: youtube.stati(Tanti(v=f2.v))); ok("la rilettura non perde gli spariti, e dopo un mese li lascia", set(json.loads(g.read_text())["spariti"]) == {"MORTO"})


    class R:  # risorsa finta a due pagine
        def __init__(s, pag): s.pag = pag
        def list(s, **k): return R2(s.pag, 0)
        def list_next(s, r, x): return R2(s.pag, r.i + 1) if r.i + 1 < len(s.pag) else None
    class R2:
        def __init__(s, pag, i): s.pag, s.i = pag, i
        def execute(s): return {"items": s.pag[s.i]}
    class Canale:
        def channels(s): return R([[{"contentDetails": {"relatedPlaylists": {"uploads": "U"}}}]])
        def playlistItems(s): return R([[{"contentDetails": {"videoId": "a"}}], [{"contentDetails": {"videoId": "b"}}]])
        def playlists(s): return R([[{"id": "P", "snippet": {"title": "L"}, "status": {"privacyStatus": "public"}}]])
        def videos(s): return R([[{"id": v, "snippet": {"title": v, "publishedAt": "2026-01-01T00:00:00Z"}, "status": {"privacyStatus": "public"},
                                   "statistics": {}, "contentDetails": {}} for v in "ab"]])


    class Vuoto(Canale):
        def playlistItems(s): raise guaio(404, "playlistNotFound")
        def playlists(s): return R([[]])
    youtube.elenco(Vuoto()); ok("canale senza video", json.loads((T / "u/canale.json").read_text())["video"] == [])
    class Quota(Vuoto):
        def playlistItems(s): raise guaio(403, "quotaExceeded")
    try: youtube.elenco(Quota()); ok("quota: errore vero", False)
    except HttpError: ok("quota: errore vero", True)
    youtube.elenco(Canale())
    j = json.loads((T / "u/canale.json").read_text())
    ok("elenco su piu' pagine", len(j["video"]) == 2 and j["playlist"][0]["video"] == ["a", "b"])

if PARTE == "logo":             # logo del canale negli Short: tutto fucsia, su fondo blu o scuro
    L = T / "p/canale/logo_short.png"; L.parent.mkdir(parents=True, exist_ok=True)
    fucsia = lambda q: q[0] > 170 and q[2] > 170 and q[1] < 70
    b = scrivi("x", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 1, "audio": "v.wav", "voce": "Uno."}]); ff("-f", "lavfi", "-i", "sine=440:d=1", b / "v.wav")
    f = T / "u/x/video.mp4"
    studio.monta("x"); q = colore(f, 0.5, 997, 892); ok(f"senza il file: niente logo {q}", max(q) < 60)
    ff("-f", "lavfi", "-i", "color=0xff00ff:s=600x600", "-frames:v", 1, L)
    studio.monta("x"); dentro, fuori = colore(f, 0.5, 997, 892), [colore(f, 0.5, x, y) for x, y in ((945, 892), (1050, 892), (997, 840), (997, 944))]
    ok(f"logo al suo posto {dentro}", fucsia(dentro)); ok(f"e solo li' {fuori}", all(max(q) < 60 for q in fuori)); ok("logo fino in fondo", fucsia(colore(f, 1.3, 997, 892)))
    b = scrivi("x", musica="v.wav", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 1}]); studio.monta("x"); ok("con la musica", fucsia(colore(f, 0.5, 997, 892)))
    scrivi("x", logo=False, scene=[{"tipo": "titolo", "titolo": "A", "secondi": 1}]); studio.monta("x"); ok("logo false: niente", max(colore(f, 0.5, 997, 892)) < 60)
    scrivi("x", formato="lungo", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 1}]); studio.monta("x"); ok("lungo: niente", max(colore(f, 0.5, 997, 892)) < 60)
    b = scrivi("s", sopra="o.mp4", scene=[{"tipo": "battuta", "da": 0, "voce": "Uno.", "audio": "v.wav"}]); ff("-f", "lavfi", "-i", "sine=440:d=1", b / "v.wav")
    ff("-f", "lavfi", "-i", "color=blue:s=720x1280:r=30:d=3", "-pix_fmt", "yuv420p", b / "o.mp4"); studio.monta("s"); f = T / "u/s/video.mp4"
    q, w = colore(f, 2.5, 664, 594), colore(f, 2.5, 625, 594); ok(f"sopra un video gia' fatto {q} {w}", fucsia(q) and w[2] > 200 and w[0] < 60)
    s, d = info(f); ok(f"stessa misura e durata {d}", (s["video"]["width"], s["video"]["height"]) == (720, 1280) and abs(d - 3) < 0.1)
    ff("-f", "lavfi", "-i", "color=red:s=600x300", "-frames:v", 1, L); rifiuta("logo non quadrato", lambda: studio.monta("s"), "quadrato")

chiudi()
