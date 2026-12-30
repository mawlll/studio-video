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
    for x in ("hls", "concat", "testo", "vuoto", "rotto", "muto.mp4", "corto.wav"):
        e = chiedi(piu(x), f / x); ok(f"{x}: rifiutato", not e["ok"])
    e = chiedi(piu(), lambda p: p.symlink_to(t / "segreto.wav")); ok("collegamento al posto del file: rifiutato", not e["ok"])
    e = chiedi(piu(), lambda p: os.mkfifo(p)); ok("coda al posto del file: rifiutata, senza fermarsi", not e["ok"])
    for x in ("{", "[]", '"x"', "null", "[" * 3000, {"cosa": "rm"}, piu(altro=1), {"cosa": "elimina", "brano": "../../progetti"}, {"cosa": "elimina", "brano": 7}, {"cosa": "nome", "brano": k, "titolo": " "}, {"cosa": "nome", "brano": k, "titolo": ["a"]}, {"cosa": "aggiungi"}):
        e = chiedi(x); ok(f"richiesta storta: rifiutata {str(x)[:40]}", not e["ok"])
    ok("nessun brano in piu' ne' in meno", len(comune.brani()) == quanti)
    e = chiedi({"cosa": "nome", "brano": k, "titolo": "Mare"}); ok("nome cambiato", e["ok"] and comune.brani()[k]["titolo"] == "Mare" and comune.brani()[k]["secondi"] == b[k]["secondi"])
    scena(t, "usa", musica=f"libreria:{k}"); e = chiedi({"cosa": "elimina", "brano": k}); ok(f"usato: non si elimina ({e['testo']})", not e["ok"] and "Il faro" in e["testo"] and k in comune.brani())
    # il montaggio vero
    import progetto, studio
    ff("-f", "lavfi", "-i", "sine=300:d=6", t / "progetti/usa/v.wav")
    def monta(**d):
        scena(t, "usa", musica=f"libreria:{k}", volume_musica=0.4, **d); studio.monta("usa"); return t / "uscite/usa/video.mp4"
    def livello(v, da, hz):
        r = subprocess.run(["ffmpeg", "-ss", str(da), "-t", "1", "-i", str(v), "-af", f"bandpass=f={hz}:w=80,bandpass=f={hz}:w=80,volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(r.split("mean_volume: ")[1].split()[0])
    due = [{"tipo": "titolo", "titolo": "A", "voce": "Ciao a tutti.", "audio": "v.wav"}, {"tipo": "titolo", "titolo": "B", "secondi": 6}]
    v = monta(scene=due); lungo = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v], capture_output=True, text=True).stdout)
    sotto, sola, voce_, coda = livello(v, 3, 3000), livello(v, 8, 3000), livello(v, 3, 300), livello(v, lungo - .9, 3000)
    ok(f"sotto la voce si abbassa: {sotto} contro {sola}", sola - sotto > 5); ok(f"la voce resta davanti: {voce_} contro {sotto}", voce_ - sotto > 10); ok(f"si sente e ricomincia (brano da 4 s, a 8 s c'e')", sola > -45); ok(f"alla fine esce piano: {coda}", sola - coda > 6)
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
    # nel foglio di «Scrivi»
    def foglio(n):
        s.libera(); return s.chiedi(f"/scrivi/progetto/{n}", b=b)[2]
    for n, d in {"faro": {}, "conmus": {"musica": f"libreria:{k}", "volume_musica": 0.4}, "suo": {"musica": "a.wav"}, "perso": {"musica": "libreria:" + "b" * 16}}.items():
        scena(t, n, **d)
    x = foglio("faro"); ok("tendina: nessuna, volume medio", 'name="musica"' in x and '<option value="" selected>Nessuna' in x and "Onde &lt;b&gt; (1:05)" in x and '<option value="0.25" selected>' in x)
    x = foglio("conmus"); ok("tendina: quella scelta", f'<option value="libreria:{k}" selected>' in x and '<option value="0.4" selected>' in x and 'name="file" value="si"' not in x)
    ok("musica propria: niente tendina", 'name="musica"' not in foglio("suo")); ok("sparita: detto", "non c'è più" in foglio("perso") or "non c&#x27;è più" in foglio("perso"))
    m = {"gettone": g, "base": "faro", "nome": "faro", "sopra": "faro", "formato": "short", "lingua": "it", "titolo": "Il faro", "s1_tipo": "titolo", "s1_titolo": "A", "cosa": "salva_solo", "volume_musica": "0.4"}
    R = t / "coda/richieste"; manda = lambda **k_: (s.libera(), s.chiedi("/scrivi/foglio", m | k_, b=b))[1]
    comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time() + 30, "montaggio": True})
    r = manda(musica="libreria:" + "b" * 16); ok("salva con brano sparito: fermato", r[0] == 409 and "scegline un" in r[2]); ok("salva con percorso: fermato", manda(musica="/etc/passwd")[0] == 409)
    r = manda(musica=f"libreria:{k}"); q = [json.loads(x.read_text()) for x in R.rglob("*.json")]; ok(f"salva: in fila con la musica {r[0]} {re.findall(r'allarme.{0,300}', r[2], re.S)[:1]}", r[0] == 303 and len(q) == 1 and f"libreria:{k}" in json.dumps(q) and '"volume_musica": 0.4' in json.dumps(q))
    shutil.rmtree(M); ok("senza cartella: detto, non rotto", "Manca la cartella" in s.chiedi("/musica", b=b)[2])
    ok("nessun errore nei registri", "Traceback" not in s.schermo.getvalue()); esito()


def servi():
    """La pagina e l'operaio. Il montatore no: qui non c'e' ffmpeg, i brani li prepara la parte «occhi»."""
    os.environ["MUSICA"] = "/dati/musica"; vera = subprocess.Popen
    C.subprocess = type("S", (), {"Popen": staticmethod(lambda a, **k: None if a[-1].endswith("montatore.py") else vera(a, **k)), "run": staticmethod(subprocess.run)})
    C.servi()


def occhi():
    from playwright.sync_api import sync_playwright
    t = Path("/dati"); C.casa(t, totp=None, senza_codice=True); prepara(t); scena(t, "faro"); (t / "pronto").touch()
    os.environ.update(ambiente(t)); sys.path[:0] = ["/pannello", "/app"]; import musicista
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
            pg.select_option("[name=musica]", label=next(x for x in pg.locator("[name=musica] option").all_text_contents() if "Nuovo nome" in x)); pg.select_option("[name=volume_musica]", "0.4"); vedi("4_foglio")
            pg.fill("[name=s1_titolo]", f"Scena {w}"); c = pg.locator("input[type=checkbox][name=sopra]"); c.count() and c.first.check()
            pg.click("button[value=salva_solo]:visible"); d = {}
            for _ in range(150):
                d = json.loads((t / "progetti/faro/video.json").read_text())
                if d["scene"][0].get("titolo") == f"Scena {w}": break
                time.sleep(.1)
            ok(f"{w} scelta arrivata nel progetto: {d.get('musica')} {d.get('volume_musica')}", str(d.get("musica")).startswith("libreria:") and d.get("volume_musica") == .4)
            pg.goto(qui + "/musica"); q = pg.locator("#brani li:has(h3:text-is('Nuovo nome'))"); q.locator("summary").click(); q.locator("button.via").click(); pg.wait_for_selector("#brani .allarme:has-text('Lo usa')"); ok(f"{w} usato: resta", pg.locator("h3:text-is('Nuovo nome')").count() == 1)
            scena(t, "faro")
            for _ in range(3):
                pg.goto(qui + "/musica"); quanti = pg.locator("#brani li").count(); pg.locator("#brani summary").first.click(); pg.locator("#brani li button.via").first.click(); pg.wait_for_selector(f"#brani:not([data-attesa]):not(:has(li:nth-child({quanti})))")
            ok(f"{w} eliminati", not list((t / "musica").glob("*.m4a")))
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
