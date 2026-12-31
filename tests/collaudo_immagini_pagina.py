"""Le immagini nella pagina di un video, dal PC:  python tests/collaudo_immagini_pagina.py  (un minuto circa; stesse variabili di collaudo_pannello.py).
Due parti senza rete: «pagina» (richieste, miniature, operaio con un immagini.py finto) e «occhi» (browser a 360 e 1200 punti)."""
import json, os, re, shutil, struct, subprocess, sys, tempfile, time, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_collegamenti as C
from collaudo_pannello import PAGINA, PAROLA, STUDIO, esito, ok, parla

QUI = Path(__file__).resolve().parent
FINTA = r'''
import json, os, sys, time
from pathlib import Path
a = sys.argv[1:]; casa = Path(os.environ["PROGETTI"]) / a[0]; d = casa / "immagini"; d.mkdir(exist_ok=True)
modo = (casa / "modo").read_text() if (casa / "modo").exists() else ""
with open(casa / "fatte.log", "a") as f: f.write(json.dumps([a, {k: v for k, v in os.environ.items() if k.isupper()}]) + "\n")
f = d / "fonti.json"; x = json.loads(f.read_text()) if f.exists() else {"scene": {}}
quali = [a[2]] if a[1:] else ["1", "2", "3"]
for n, i in enumerate(quali, 1):
    print(f"{int(100 * (n - .6) / len(quali))}%", flush=True)
    while (casa / "fermo").exists(): time.sleep(.05)
    if modo == "giu": print("ATTENZIONE: scena 1: le fonti non rispondono, resta l'immagine di prima"); break
    if modo == "rotto": sys.exit("ERRORE: qualcosa")
    m = f"m{i}_{int(time.time() * 1000) % 2 ** 32:08x}.png"; (d / m).write_bytes((casa / f"mini{(int(i) + len(a)) % 3}.png").read_bytes())
    x["scene"][i] = {"tipo": "grafica", "perche": "le immagini trovate avevano marchi o volti, o non c'entravano"} if i == "3" else {"tipo": "clip" if i == "2" else "foto", "fonte": "commons", "id": "9", "titolo": f"Faro {i} <b>", "autore": "Ada <i>Prova</i>",
        "licenza": "CC BY 4.0", "pagina": "https://commons.wikimedia.org/?curid=9", "mini": m, "metro": 2, "controllata": i == "1" or len(a) > 1, **({} if i == "1" else {"perche_no": "quota"})}
    f.write_text(json.dumps(x)); print(f"{100 * n // len(quali)}%", flush=True)
'''


def png(w, h, rgb):
    """Un faro finto: cielo, mare e una torre."""
    riga = lambda y: b"\0" + b"".join(bytes((250, 240, 220) if abs(x - w // 2) < w // 12 + y // 30 and h // 4 < y < h * 4 // 5 else rgb if y < h * 3 // 5 else (30, 70, 110)) for x in range(w))
    pezzo = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + pezzo(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + pezzo(b"IDAT", zlib.compress(b"".join(map(riga, range(h))))) + pezzo(b"IEND", b"")


def casa(t=None, **k):
    t = C.casa(t, **k)
    (t / "app/immagini.py").write_text(FINTA)
    scene = [{"tipo": "titolo", "titolo": "Il faro della costa", "voce": "Ecco un faro.", "audio": "a.wav"}, {"tipo": "elenco", "titolo": "Come lavora il guardiano", "punti": ["a", "b"], "voce": "Lavora.", "audio": "a.wav"}, {"tipo": "titolo", "titolo": "La luce di notte", "voce": "Fa luce.", "audio": "a.wav"}]
    for nome, altro in {"faro": {}, "stile": {"stile": "body{}"}, "online": {}}.items():
        p = t / "progetti" / nome; p.mkdir(); (p / "video.json").write_text(json.dumps({"formato": "short", "titolo": "Il faro", "descrizione": "D", "tag": ["mare"], "scene": scene + [{"tipo": "codice", "titolo": "x", "codice": "ls"}]} | altro))
        [(p / f"mini{i}.png").write_bytes(png(*x)) for i, x in enumerate([(300, 450, (120, 180, 220)), (450, 300, (230, 150, 110)), (300, 450, (60, 60, 100))])]
    (t / "uscite/online").mkdir(); (t / "uscite/online/video.mp4").write_bytes(b"x" * 99); (t / "uscite/online/scheda.json").write_text('{"titolo": "x", "descrizione": "", "muto": false}')
    (t / "uscite/online/caricato.json").write_text(json.dumps({"id": "AAAAAAAAAA7", "stato": "private", "fatti": []}))
    return t


def pagina():
    t = casa()
    a = os.environ | C.amb(t) | {"GEMINI_API_KEY_PAGAMENTO": "AIzaPagata", "OPENAI_API_KEY": "nonpassare"}
    os.environ.update({k: v for k, v in C.amb(t).items() if k not in ("SEGRETI", "GEMINI_API_KEY", "TG_FILE")})
    s = C.Sito(t); import comune
    P, coda = t / "progetti/faro", t / "coda/richieste"; D = P / "immagini"
    fuori_ = s.chiedi("/")
    ok("fuori: la miniatura e' la pagina di tutti", s.chiedi("/f/faro/scena-1")[2] == fuori_[2])
    b, g, _ = s.entra()
    nuova = lambda: (s.libera(), s.web._vista.update(ora=-1e9))      # la pagina tiene l'elenco per un attimo: qui si guarda sempre com'e' adesso
    dammi = lambda via="/v/faro": (nuova(), s.chiedi(via, b=b))[1]
    chiedi = lambda **m: (nuova(), s.chiedi("/azione", {"gettone": g, "azione": "immagini", "oggetto": "faro"} | m, b=b))[1]
    in_coda = lambda: [json.loads(x.read_text()) for x in sorted(coda.glob("*.json"))]
    comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time(), "montaggio": True})
    x = dammi(); ok("progetto nuovo: tre schede, un bottone per cercarle", x[0] == 200 and x[2].count('class="riquadro"') == 3 and x[2].count("Cerca le immagini</button>") == 1 and "Cambia</button>" not in x[2])
    ok("stile suo: niente immagini", 'id="immagini"' not in dammi("/v/stile")[2]); O = t / "progetti/online/immagini"; x = dammi("/v/online")[2]; ok("gia' su YouTube, mai cercate: niente sezione, e si dice", 'id="immagini"' not in x and "Caricato senza cercarle." in x and 'value="immagini"' not in x)
    O.mkdir(); (O / "m1_aaaaaaaa.png").write_bytes(png(30, 40, (1, 2, 3))); (O / "fonti.json").write_text(json.dumps({"scene": {str(i): {"tipo": "foto", "fonte": "commons", "titolo": "x", "licenza": "CC0", "mini": "m1_aaaaaaaa.png", "controllata": False} for i in (1, 2, 3)}})); x = dammi("/v/online")[2]
    ok("gia' su YouTube: si vede, non si cambia", "già su YouTube" in x and 'src="/f/online/scena-1"' in x and dammi("/f/online/scena-1")[0] == 200 and 'value="immagini"' not in x and "marchi e volti" in x and chiedi(oggetto="online")[0] == 409 and not in_coda())
    for m in ({"scena": "4"}, {"scena": "0"}, {"scena": "01"}, {"scena": "9" * 30}, {"scena": "1;id"}, {"scena": ""}, {"scena": "1", "azione": "monta"}):
        ok(f"scena storta {m}: 404 e niente in fila", chiedi(**m)[0] == 404 and not in_coda())
    ok("senza gettone: no", (s.libera(), s.chiedi("/azione", {"azione": "immagini", "oggetto": "faro"}, b=b))[1][0] in (400, 403) and not in_coda())
    r = chiedi(scena="2"); ok(f"in fila con la scena, e si torna li' {r[0]} {r[1].get('location')}", r[0] == 303 and r[1]["location"] == "/v/faro#immagini" and [(v["azione"], v.get("scena")) for v in in_coda()] == [("immagini", 2)])
    [x.unlink() for x in coda.glob("*.json")]; ok("tutte: senza scena", chiedi()[0] == 303 and "scena" not in in_coda()[0]); [x.unlink() for x in coda.glob("*.json")]
    # l'operaio vero col comando finto
    op = subprocess.Popen([sys.executable, "/pannello/operaio.py"], env=a | {"ERRORI_LOG": f"{t}/coda/esiti/errori.log"}, stdout=open(t / "op.log", "w"), stderr=subprocess.STDOUT); conto = [0]
    mo = subprocess.Popen([sys.executable, "/pannello/montatore.py"], env=a | {"ERRORI_LOG": f"{t}/coda/montaggio/errori.log"}, stdout=open(t / "mo.log", "w"), stderr=subprocess.STDOUT)
    def metti(**k):
        conto[0] += 1; i = f"{time.time_ns():019d}-{conto[0]:016x}"
        (coda / f"{i}.part").write_text(json.dumps({"azione": "immagini", "oggetto": "faro", "quando": time.time(), "guardato": False} | k)); (coda / f"{i}.part").rename(coda / f"{i}.json"); return i
    def voce(i, finito=True):
        for _ in range(300):
            try:
                v = next((v for v in json.loads((t / "coda/esiti/registro.json").read_text())["voci"] if v["id"] == i), None)
            except (OSError, ValueError):
                v = None
            if v and (v["stato"] != "in_corso" if finito else v.get("avanzamento") is not None):
                return v
            time.sleep(.05)
        return {"stato": "MAI", "testo": "", "righe": []}
    fatte = lambda: [json.loads(r) for r in (P / "fatte.log").read_text().splitlines()] if (P / "fatte.log").exists() else []
    storte = [metti(scena=x) for x in (0, 1000, -1, "1", True, 1.0, None, [1], "--rifai", 4)] + [metti(scena=1, azione="monta"), metti(altro=1), metti(oggetto="stile"), metti(oggetto="online")]
    ok(f"operaio: richieste storte rifiutate {[voce(i)['stato'] for i in storte]}", all(voce(i)["stato"] == "rifiutata" for i in storte) and not fatte())
    v = voce(metti()); ok(f"tutte: {v['stato']} «{v['testo']}»", v["stato"] == "fatto" and "2 su 3" in v["testo"] and "Non controllate dall'AI: 1." in v["testo"] and fatte()[-1][0] == ["faro"])
    e = fatte()[-1][1]; ok(f"al comando solo l'ambiente che serve {sorted(set(e) - {'PATH', 'HOME', 'LANG'})}", {"COLLEGAMENTI", "CONTI", "GEMINI_API_KEY", "GEMINI_API_KEY_PAGAMENTO", "PROGETTI"} <= set(e) and not {"OPENAI_API_KEY", "TG_FILE", "PANNELLO_FILE", "SEGRETI"} & set(e))
    x = dammi()[2]; ok("schede: fonte, licenza, autore senza HTML, controllo detto", "Licenza: CC BY 4.0" in x and "Wikimedia Commons</a>" in x and "Ada &lt;i&gt;Prova" in x and "Controllata dall'AI." in x and "Non controllata dall'AI: le richieste gratuite di oggi sono finite" in x and "Nessuna immagine: le immagini trovate" in x)
    ok("due Cambia, e in cima la scena vuota", x.count("Cambia</button>") == 2 and x.count("Riempi automaticamente</button>") == 1 and "Attenzione, scena vuota" in x and x.index("Attenzione, scena vuota") < x.index('class="guarda') and x.count("Metti la tua<") == 2 and "Cerca le immagini</button>" not in x and "vanno rimontat" not in x)
    y = re.search(r'src="(/f/faro/scena-1[^"]*)"', x)[1]; r = dammi(y); ok(f"miniatura dal nostro indirizzo, tipo giusto {r[1].get('content-type')}", r[0] == 200 and r[1]["content-type"] == "image/png" and C.testate(r[1]) and r[1]["cache-control"] == "no-store")
    ok("CSP: nessun sito in piu'", "https:" not in dammi()[1]["content-security-policy"] and not re.search(r'<img[^>]+src="https?:', x))
    ok("scena senza immagine o che non c'e': 404", (z := {n: dammi(f"/f/faro/scena-{n}")[0] for n in (3, 4, 0, "01", "1000", "1/../2", "x")}) and set(z.values()) == {404} or print(z))
    # quello che c'e' scritto in fonti.json non e' fidato
    f = D / "fonti.json"; buono = f.read_text(); mini = json.loads(buono)["scene"]["1"]["mini"]
    (D / "m1_aaaaaaaa.png").symlink_to(t / "segreti_pannello/pannello.json"); (D / "m1_bbbbbbbb.png").write_text("<script>alert(1)</script>"); (D / "m1_cccccccc.png").write_bytes((D / mini).read_bytes() + b"0" * (1 << 20)); (D / "m1_dddddddd.jpg").write_bytes((D / mini).read_bytes()); (D / "m1_eeeeeeee.svg").write_text("<svg/>")
    for m in ("m1_aaaaaaaa.png", "m1_bbbbbbbb.png", "m1_cccccccc.png", "m1_eeeeeeee.svg", "../video.json", "../../../segreti_pannello/pannello.json", "/etc/passwd", "m1_99999999.png", 7, None, ["x"]):
        d = json.loads(buono); d["scene"]["1"]["mini"] = m; f.write_text(json.dumps(d)); r = dammi("/f/faro/scena-1"); ok(f"miniatura storta {m}: 404", r[0] == 404 and dammi()[0] == 200)
    d["scene"]["1"]["mini"] = "m1_dddddddd.jpg"; f.write_text(json.dumps(d)); ok("il tipo lo dicono i byte, non il nome", dammi("/f/faro/scena-1")[1]["content-type"] == "image/png")
    d["scene"]["1"] |= {"pagina": "javascript:alert(1)", "fonte": "<b>x", "licenza": ["x"], "autore": 5, "titolo": "\u202egpj", "perche_no": "<script>", "controllata": False}; f.write_text(json.dumps(d)); x = dammi(); ok("voce storta: la pagina regge e non porta fuori", x[0] == 200 and "javascript:" not in x[2] and "<b>x" not in x[2] and "\u202e" not in x[2] and "Fonte sconosciuta" in x[2])
    for y in ("{", "[]", '{"scene": []}', '{"scene": {"1": 3}}', '{"scene": {"-1": {}}}'):
        f.write_text(y); ok(f"fonti.json rovinato {y}: la pagina regge", dammi()[0] == 200)
    f.write_text(buono)
    # montato, poi cambiato
    u = t / "uscite/faro"; u.mkdir(); (u / "video.mp4").write_bytes(b"x" * 99); (u / "scheda.json").write_text('{"titolo": "Il faro", "descrizione": "D", "muto": false}'); os.utime(f, (time.time() - 60,) * 2)
    ok("montato dopo le immagini: nessun avviso", "sono cambiate dopo il montaggio" not in dammi()[2])
    os.utime(u / "video.mp4", (time.time() - 30,) * 2); (P / "fermo").touch(); i = metti(scena=1); v = voce(i, False); x = dammi()[2]
    ok(f"mentre cerca: quella scena lo dice, le altre no; barra {v.get('avanzamento')}", v.get("scena") == 1 and "immagine per la scena 1" in x and x.count("Sto cercando, può") == 1 and v["avanzamento"] not in (None, 100))
    (P / "fermo").unlink(); v = voce(i); ok(f"cambiata solo lei: {v['testo']}", v["stato"] == "fatto" and fatte()[-1][0] == ["faro", "--cambia", "1"]); x = dammi()[2]
    ok("il video va rimontato, detto nei due posti", "il video va rimontato" in x and "va rimontato." in x and x.count("sono cambiate dopo il montaggio") == 2 or print(re.findall(".{60}montaggio.{40}", x)))
    (P / "modo").write_text("giu"); v = voce(metti(scena=1)); ok(f"siti giu': {v['testo']}", v["stato"] == "avvisi" and "resta quella di prima" in v["testo"])
    (P / "modo").write_text("rotto"); v = voce(metti(scena=1)); ok(f"comando fallito: {v['stato']}", v["stato"] == "errore"); (P / "modo").unlink()
    os.utime(D / ".blocco", None) if (D / ".blocco").exists() else (D / ".blocco").touch(); os.utime(P / "video.json", (time.time() + 60,) * 2); ok("testo cambiato: si propone di aggiornare", "Aggiorna quelle delle scene cambiate" in dammi()[2]); os.utime(D / ".blocco", (time.time() + 90,) * 2); ok("aggiornate: non lo propone piu'", "Aggiorna quelle" not in (x := dammi()[2]) or print(x[x.find("Aggiorna quelle") - 300:][:400]))
    [(x.terminate(), x.wait()) for x in (op, mo)]
    # l'interruttore del controllo
    es = t / "coda/esiti/collegamenti.json"; q = json.loads(es.read_text()) if es.exists() else {"ora": time.time(), "collegamenti": [], "guasto": None, "modelli": {}, "conti": {"chiavi": []}}
    gem = lambda tipo: [{"id": "a" * 8, "servizio": "gemini", "nome": "G", "tipo": tipo, "ultime3": "222", "tetto_giorno": .5, "tetto_mese": 5, "origine": "pagina", "predefinita": True, "modificabile": True}]
    for fonti, kk, atteso in (({"commons": True, "controllo": True}, gem("gratuita"), ">Acceso<"), ({"commons": True}, gem("pagamento"), "Acceso, ma manca una chiave Gemini gratuita"), ({"commons": True, "controllo": False}, gem("gratuita"), ">Spento<")):
        comune.scrivi_json(es, q | {"ora": time.time(), "fonti": fonti, "collegamenti": kk}); x = dammi("/collegamenti")[2]; z = x[x.find('id="controllo"'):][:1600]; ok(f"Collegamenti: {atteso}", atteso in z and "vanno a Google" in z and ("Accendi il controllo" if fonti.get("controllo") is False else "Spegni il controllo") in z)
    [x.unlink() for x in coda.rglob("*.json")]; s.libera(); r = s.chiedi("/collegamenti/fonte", {"gettone": g, "fonte": "controllo", "accesa": "no"}, b=b); ok(f"interruttore: in fila {r[0]}", r[0] == 303 and '"controllo"' in "".join(x.read_text() for x in coda.rglob("*.json")))
    ok("nessun errore nei registri", "Traceback" not in s.schermo.getvalue() + (t / "op.log").read_text())
    esito()


def servi():
    C.casa = lambda *a, **k: None; C.servi()


def occhi():
    from playwright.sync_api import sync_playwright
    t = Path("/dati"); casa(t, totp=None, senza_codice=True); (t / "pronto").touch(); P = t / "progetti/faro"
    foto, guai, qui = Path("/foto") if Path("/foto").is_dir() else None, [], "http://localhost:8000"
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate([(360, 740), (1200, 800)]):
            pg = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"}).new_page(); pg.set_default_timeout(20000); parla(pg)
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e))); pg.on("request", lambda r: None if r.url.startswith(qui) else guai.append("fuori: " + r.url))

            def aspetta(js, arg=None):                   # non wait_for_function: vuole eval, e la CSP non lo da'
                for _ in range(300):
                    try:
                        if pg.evaluate(js, arg):
                            return
                    except Exception:                    # la pagina si sta ricaricando
                        pass
                    time.sleep(.1)
                raise TimeoutError(js)

            def vedi(nome):
                pg.wait_for_load_state("load")
                pg.evaluate("document.querySelectorAll('img').forEach(i=>i.loading='eager')"); aspetta("[...document.images].every(i=>i.complete)")
                largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                corti = pg.evaluate("[...document.querySelectorAll('main button,main .bottone')].filter(b=>b.offsetParent&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,80))"); ok(f"{w} {nome}: bottoni da dito {corti[:2]}", w > 500 or not corti)
                foto and pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)
            for _ in range(80):
                try:
                    pg.goto(qui + "/"); break
                except Exception:
                    time.sleep(.25)
            guai.clear()
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.click("button"); pg.wait_for_selector("header")
            shutil.rmtree(P / "immagini", ignore_errors=True)
            pg.goto(qui + "/v/faro"); vedi("1_da_cercare")
            pg.click("button:text-is('Cerca le immagini')"); pg.wait_for_selector("#immagini img", timeout=30000)
            pg.wait_for_selector("button:text-is('Cambia')", timeout=30000); ok(f"{w} si aggiorna da sola a lavoro finito", pg.locator("#immagini img").count() == 2); vedi("2_scelte")
            nate = pg.evaluate("[...document.querySelectorAll('#immagini img')].map(i=>i.naturalWidth)"); ok(f"{w} miniature che si vedono {nate}", len(nate) == 2 and all(nate))
            (P / "fermo").touch(); pg.locator("button:text-is('Cambia')").first.click(); pg.wait_for_selector("text=Sto cercando"); pg.wait_for_selector("text=immagine per la scena 1"); vedi("3_cambia_in_corso")
            (P / "fermo").unlink(); aspetta("document.querySelectorAll('#immagini form').length==2")
            u = t / "uscite/faro"; u.mkdir(exist_ok=True); (u / "video.mp4").write_bytes(b"x" * 99); (u / "scheda.json").write_text('{"titolo": "Il faro", "descrizione": "D", "muto": false}'); os.utime(u / "video.mp4", (time.time() - 90,) * 2)
            guai_ = guai[:]; 
            for _ in range(20):                          # elenco tenuto per un attimo, e disco di Windows in ritardo
                pg.goto(qui + "/v/faro")
                if pg.locator("#immagini .allarme").count():
                    break
                time.sleep(.5)
            ok(f"{w} montato e poi cambiato: va rimontato", pg.locator("#immagini .allarme").count() == 1); vedi("4_da_rimontare"); guai[:] = guai_      # il filmato finto non si apre: rumore atteso
            shutil.rmtree(u)
            pg.goto(qui + "/collegamenti"); pg.wait_for_selector("#controllo"); vedi("5_collegamenti")
            for fa, dopo in (("Spegni", "Accendi"), ("Accendi", "Spegni")):
                pg.goto(qui + "/collegamenti"); pg.click(f"button:text('{fa} il controllo')"); pg.wait_for_selector("h1:text('Salvato')"); pg.click("text=Torna alle immagini")
                for _ in range(40):
                    if pg.locator(f"button:text('{dopo} il controllo')").count():
                        break
                    time.sleep(.5); pg.reload()
                ok(f"{w} controllo: {fa.lower()}", pg.locator(f"button:text('{dopo} il controllo')").count() == 1)
        ok(f"nessun errore in pagina, niente fuori casa {guai[:3]}", not guai)
    esito()


def fuori():
    os.environ.setdefault("PARTI", "pagina occhi"); C.fuori(__file__)


if __name__ == "__main__":
    try:
        {"pagina": pagina, "occhi": occhi, "servi": servi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
    except Exception:
        import traceback
        traceback.print_exc(); sys.exit(1)
