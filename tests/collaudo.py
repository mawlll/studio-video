"""Dentro il container, senza rete, su cartelle usa-e-getta. YouTube e Gemini finti: niente parte davvero."""
import contextlib, io, json, os, subprocess, sys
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
    rifiuta("pagamento rifiutato", lambda: voce.una("Ciao.", "Kore", ["402"])); q = mostrato(["b", "402"]); ok("chiave a pagamento rifiutata: detto", "a pagamento rifiutata da Google (402)" in q and "402" not in mostrato(["b"], {"paga"}))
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
