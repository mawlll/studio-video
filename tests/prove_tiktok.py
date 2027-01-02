"""TikTok nella dashboard: tre parti di collaudo_pannello.py. Operaio, montatore, app/tiktok.py e app/tiktok_copia.py sono quelli veri; finti solo Buffer (buffer_finto.py), YouTube e Telegram."""
import ast, json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, types
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from buffer_finto import ALTRO, CANALE, CHIAVE, Buffer, limiti, nucleo

ORA = lambda t=0: time.strftime("%Y-%m-%dT%H:%M:00Z", time.gmtime(time.time() + t))
PROGRAMMA = r'''
if io == "youtube" and a[0] in ("programma", "pubblica", "privato"):
    g = U / "stati_canale.json"; d = json.loads(g.read_text()) if g.exists() else {"ora": 1, "video": {}}
    v = json.loads(c.read_text())["id"]; p = {k: x for k, x in d.get("programmati", {}).items() if k != v}
    data = a[2][7:] if a[0] == "programma" else ""
    g.write_text(json.dumps(d | {"programmati": p | ({v: data} if data else {})}))
    if a[0] == "programma": print("PROGRAMMATO: " + data if data else "PROGRAMMAZIONE TOLTA")
if io == "youtube" and a[0] == "sostituisci":
    c.write_text(json.dumps(json.loads(c.read_text()) | {"stato": "public", "stato_ora": time.time(), "sostituisce": {"id": a[2][10:], "modo": a[4], "giro": a[6][7:], "fatto": True}}))
'''


def corto(t, nome, i, filmato, **video):
    """Uno Short gia' caricato e privato."""
    p, u = t / "progetti" / nome, t / "uscite" / nome
    p.mkdir(parents=True); u.mkdir(parents=True)
    testi = {"titolo": f"Il faro di {nome}", "descrizione": "Come si fa la luce.\nIscriviti al canale!\n#faro"}
    (p / "video.json").write_text(json.dumps(testi | {"formato": "short", "immagini": False, "tag": ["faro"], "scene": [{"tipo": "titolo", "titolo": "Uno", "voce": "Una frase."}]} | video))
    (u / "video.mp4").write_bytes(filmato)
    (u / "scheda.json").write_text(json.dumps(testi | {"titolo": video.get("titolo", testi["titolo"]), "tag": ["faro"], "lingua": "it", "muto": False, "secondi": 5}))
    (u / "caricato.json").write_text(json.dumps({"fatti": ["miniatura", "sottotitoli"], "id": f"TTTTTTTTT{i:02d}", "stato": "private"}))


def filmato(f, misura="1080x1920"):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={misura}:r=30:d=5", "-f", "lavfi", "-i", "sine=440:d=5", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", f], check=True)
    return Path(f).read_bytes()


def casa(P, t, b):
    P.finti(t)
    f = t / "app/youtube.py"; f.write_text(f.read_text() + PROGRAMMA)
    for n in ("tiktok.py", "tiktok_copia.py", "ai.py"):
        nucleo(t / "app", b.base, n)
    (t / "segreti_collegamenti").mkdir(exist_ok=True); (t / "conti").mkdir(exist_ok=True)
    return P.ambiente(t) | {"COLLEGAMENTI": f"{t}/segreti_collegamenti", "SEGRETI": f"{t}/segreti", "CONTI": f"{t}/conti", "TG_FILE": f"{t}/segreti/telegram.env", "TG_CANALE": "@prova_canale"}


class Basta(Exception):
    pass


def negati(P):
    """Chi toglie, cambia idea o trova Buffer e YouTube contrari: niente esce contro la sua parola, e niente sparisce in silenzio."""
    operaio(P, no_e_ripensamenti)


def operaio(P, casi=None):
    ok, t = P.ok, Path(tempfile.mkdtemp())
    P.dati(t)
    b = Buffer(); film = filmato("/tmp/c.mp4")
    amb = casa(P, t, b); os.environ |= amb
    sys.path[:0] = ["/pannello", "/app"]
    nomi = ["uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici"]
    for k, x in enumerate(nomi, 1):
        corto(t, x, k, film)
    corto(t, "largo", 20, filmato("/tmp/l.mp4", "640x360"), formato="lungo")
    corto(t, "lunghissimo", 21, film); f = t / "uscite/lunghissimo/scheda.json"; f.write_text(json.dumps(json.loads(f.read_text()) | {"secondi": 200}))
    import chiavi, comune, tiktok_testo
    chiavi.aggiungi("buffer", "Buffer", "gratuita", chiavi.sigilla(chiavi.pubblica(), CHIAVE, "buffer"))
    u, esiti, coda = t / "uscite", t / "coda/esiti", t / "coda/richieste"
    lancia = lambda x: subprocess.Popen([sys.executable, f"/pannello/{x}.py"], stdout=open(t / f"{x}.log", "ab"), stderr=subprocess.STDOUT, env=os.environ | amb | {"ERRORI_LOG": f"{t}/coda/{x}_err.log"}, start_new_session=True)
    conto = [0]

    def chiedi(azione, oggetto, **k):
        conto[0] += 1
        if azione == "tiktok" or "tiktok" in (k.get("anche") or ()):      # il canale visto nella conferma; `canale=None`: senza
            k.setdefault("canale", "can_1")
        k = {x: y for x, y in k.items() if x != "canale" or y}
        i = f"{time.time_ns():019d}-{conto[0]:016x}"
        (coda / f"{i}.part").write_text(json.dumps({"azione": azione, "oggetto": oggetto, "quando": time.time(), "guardato": False} | k)); (coda / f"{i}.part").rename(coda / f"{i}.json")
        return i

    def leggi(f):
        for _ in range(50):
            try:
                return json.loads(f.read_text("utf-8"))
            except (OSError, ValueError):
                time.sleep(.05)
        return {}
    voci = lambda: leggi(esiti / "registro.json").get("voci", [])
    seguiti = lambda: leggi(esiti / "seguiti.json").get("seguiti", {}) if (esiti / "seguiti.json").exists() else {}
    fatti = lambda n: leggi(u / "tiktok_fatti.json").get(n, {}) if (u / "tiktok_fatti.json").exists() else {}

    def fino(f, attesa=60):
        fine = time.time() + attesa
        while time.time() < fine:
            if x := f():
                return x
            time.sleep(.1)
        return None

    def ultima(azione, oggetto, dopo="", attesa=60):
        """La voce finita di quell'azione chiesta dopo `dopo`: anche quelle che mette in fila l'operaio da solo."""
        return fino(lambda: next((v for v in voci() if v["azione"] == azione and v["oggetto"] == oggetto and v["id"] > dopo and v["stato"] != "in_corso"), None), attesa) or {"stato": "MAI", "testo": "", "id": "", "righe": []}

    def fai(azione, oggetto, **k):
        i = chiedi(azione, oggetto, **k)
        return fino(lambda: next((v for v in voci() if v["id"] == i and v["stato"] != "in_corso"), None)) or {"stato": "MAI", "testo": "", "id": i, "righe": []}

    def cambia(n, **k):
        f = u / "tiktok_fatti.json"; d = leggi(f); d[n] |= k; f.write_text(json.dumps(d))
    fermo = lambda: fino(lambda: not seguiti() and not list(coda.glob("*.json")) and all(v["stato"] != "in_corso" for v in voci()))
    e = lambda n: comune.elementi()[n]
    creati = lambda: [v["i"] for n, v in b.arrivi if n == "createPost"]
    ok("le parole per TikTok: stesso file in app/ e nella pagina", Path("/pannello/tiktok_testo.py").read_bytes() == Path("/app/tiktok_testo.py").read_bytes())
    for a, z in (("c'e' gia'", "c'è già"), ("perche' e' cosi'", "perché è così"), ("un po' di piu'", "un po' di più"), ("E' a meta'", "È a metà"), ("l'ora e' passata", "l'ora è passata"), ("nemmeno se' stesso ne' altri", "nemmeno sé stesso né altri"), ("puo' «da'»", "può «dà»")):
        ok(f"accenti: {a} -> {comune.accenti(a)}", comune.accenti(a) == z)
    p, m = lancia("operaio"), lancia("montatore")
    try:
        q = fino(lambda: leggi(esiti / "collegamenti.json").get("tiktok"))
        ok(f"i canali letti da Buffer per la pagina, senza chiave {q}", q and q["canali"] == [{"id": "can_1", "nome": "Prova", "scelto": False, "intoppo": None}] and q["guasto"] is None)
        a = comune.anteprima_tiktok(e("uno")); fino(lambda: (t / "coda/montaggio/battito.json").exists())

        if casi:
            lancia_operaio = lambda: lancia("operaio")
            x = types.SimpleNamespace(**locals())
            try:
                casi(x)
            finally:
                p = x.p
            raise Basta
        # richieste storte
        n = len(b.arrivi)
        storte = [("tiktok", "uno", {}), ("tiktok", "uno", {"data": ORA(7200)}), ("tiktok", "uno", {"data": ""}), ("tiktok", "largo", {}), ("tiktok", "lunghissimo", {}), ("tiktok", "disco.1_brano", {}), ("tiktok_annulla", "uno", {}), ("tiktok_sblocca", "uno", {"come": "presente"}),
                  ("tiktok_sblocca", "uno", {}), ("tiktok_sblocca", "uno", {"come": "--si"}), ("pubblica", "uno", {"anche": "tiktok"}), ("pubblica", "uno", {"anche": ["youtube"]}), ("pubblica", "uno", {"anche": [["tiktok"]]}), ("carica", "uno", {"anche": ["tiktok"]}),
                  ("tiktok", "uno", {"sposta": False}), ("tiktok", "uno", {"anche": []}), ("pubblica", "uno", {"data": ORA(7200)})]
        r = [fai(x, o, **k) for x, o, k in storte]
        ok(f"richieste storte o non ancora possibili: rifiutate {[(s[:2], v['stato'], v['testo']) for s, v in zip(storte, r) if v['stato'] != 'rifiutata']}", all(v["stato"] == "rifiutata" for v in r) and len(b.arrivi) == n and e("uno")["stato"] == "privato")

        # un solo «Pubblica» per tre posti
        i = fai("pubblica", "uno", anche=["tiktok", "telegram"]); tg, tt = ultima("telegram", "uno", i["id"]), ultima("tiktok", "uno", i["id"])
        ok(f"pubblica: YouTube, poi Telegram e TikTok da soli {i['stato']} {tg['stato']} {tt['stato']} {tt['testo']} {tt['righe'][-2:]}", [x["stato"] for x in (i, tg, tt)] == ["fatto"] * 3 and i["id"] < tg["id"] < tt["id"])
        c = creati()
        ok(f"a TikTok una volta, subito, in automatico, col testo dell'anteprima {c}", len(c) == 1 and c[0]["mode"] == "shareNow" and c[0]["schedulingType"] == "automatic" and c[0]["text"] == a["testo"] and "scriviti" not in a["testo"] and "Seguimi" in a["testo"])
        ok("i byte sono quelli del video", b.file["f1"][0] == film)
        ok("finito: niente resta in attesa", fermo() and fatti("uno")["stato"] == "in_corso" and e("uno")["tiktok"]["stato"] == "in_corso")
        ok("gia' mandato: di nuovo no", fai("tiktok", "uno", guardato=True)["stato"] == "rifiutata" and len(creati()) == 1)
        b.post[0].update(status="sent", externalLink="https://www.tiktok.com/@prova/video/1"); cambia("uno", dopo=0)
        ok("com'e' finita lo guarda da solo, col collegamento", fino(lambda: e("uno")["tiktok"]["stato"] == "pubblicato") and e("uno")["tiktok"]["link"].endswith("/video/1"))
        ok("uscito: non si elimina", "TikTok" in comune.blocco("elimina", e("uno") | {"uscito": False}))

        # chi non spunta non manda; il comando di prima, senza spunte, fa quello di prima
        i, j = fai("pubblica", "due", anche=[]), fai("pubblica", "tre"); time.sleep(5)
        ok("senza spunte va solo su YouTube", i["stato"] == j["stato"] == "fatto" and len(creati()) == 1 and not [v for v in voci() if v["oggetto"] in ("due", "tre") and v["azione"] != "pubblica"])
        ok("poi si puo' mandare a mano, da pubblico", fai("tiktok", "due")["stato"] == "fatto" and len(creati()) == 2)

        # YouTube dice no: niente da nessuna parte
        (u / "modo").write_text("rifiuto"); i = fai("pubblica", "quattro", anche=["telegram", "tiktok"]); (u / "modo").write_text(""); time.sleep(5)
        ok(f"YouTube dice no: non parte altro {i['stato']}", i["stato"] == "errore" and not seguiti() and len(creati()) == 2 and not [v for v in voci() if v["oggetto"] == "quattro" and v["azione"] in ("telegram", "tiktok")])

        # TikTok guasto: gli altri due non se ne accorgono, e si rifa'
        b.modo["apre"] = 500; i = fai("pubblica", "quattro", anche=["telegram", "tiktok"]); tg, tt = ultima("telegram", "quattro", i["id"]), ultima("tiktok", "quattro", i["id"]); b.modo.clear()
        ok(f"TikTok guasto: YouTube e Telegram a posto {tt['testo']}", (i["stato"], tg["stato"], tt["stato"]) == ("fatto", "fatto", "errore") and "Buffer" in tt["testo"] and e("quattro")["stato"] == "pubblico" and e("quattro")["telegram"] and len(creati()) == 2)
        ok("e si rifa' a mano senza conferme strane", fai("tiktok", "quattro")["stato"] == "fatto" and len(creati()) == 3)

        # all'ora scelta
        b.nasce["status"] = "scheduled"; d1, d2 = ORA(7200), ORA(10800)
        i = fai("programma", "cinque", data=d1, anche=["telegram", "tiktok"]); tt = ultima("tiktok", "cinque", i["id"])
        ok(f"programma: TikTok in coda da Buffer per la stessa ora {tt['testo']}", (i["stato"], tt["stato"]) == ("fatto", "fatto") and creati()[-1]["dueAt"] == d1 and fatti("cinque")["stato"] == "programmato" and e("cinque")["stato"] == "privato")
        ok(f"Telegram aspetta che il video sia uscito {seguiti()}", seguiti().get("cinque", {}).get("anche") == ["telegram"] and not e("cinque")["telegram"])
        ok("in coda: non si elimina, si dice perche'", "TikTok" in comune.blocco("elimina", e("cinque")))
        i = fai("programma", "cinque", data=d2, anche=["telegram", "tiktok"]); tt = ultima("tiktok", "cinque", i["id"])
        ok(f"cambiata l'ora: una copia sola in coda, con quella nuova {tt['stato']} {tt['testo']} {tt['righe'][-2:]}", tt["stato"] == "fatto" and [x["dueAt"] for x in b.post if x["status"] == "scheduled"] == [d2] and fatti("cinque")["quando"] == d2)
        # riparte dopo uno spegnimento, col video gia' uscito
        p.send_signal(signal.SIGTERM); p.wait(20)
        f = esiti / "seguiti.json"; d = leggi(f); d["seguiti"]["cinque"]["data"] = ORA(-600); f.write_text(json.dumps(d))
        f = u / "cinque/caricato.json"; f.write_text(json.dumps(leggi(f) | {"stato": "public", "stato_ora": time.time()}))
        prima = voci()[-1]["id"]; p = lancia("operaio")
        ok("riacceso dopo l'uscita: il post su Telegram parte, e TikTok non si tocca", ultima("telegram", "cinque", prima)["stato"] == "fatto" and fermo() and fatti("cinque")["stato"] == "programmato")
        i = fai("programma", "sei", data=d1, anche=["tiktok"]); ultima("tiktok", "sei", i["id"]); i = fai("programma", "sei", data=""); x = ultima("tiktok_annulla", "sei", i["id"])
        ok(f"tolta la data: via anche dalla coda di TikTok {x['testo']}", x["stato"] == "fatto" and fatti("sei")["stato"] == "annullato" and not [y for y in b.post if y["dueAt"] == d1])
        i = fai("programma", "sei", data=d1, anche=["tiktok"]); ultima("tiktok", "sei", i["id"]); i = fai("privato", "cinque"); x = ultima("tiktok_annulla", "cinque", i["id"])
        ok(f"messo privato: via anche dalla coda di TikTok {i['stato']} {x['testo']}", x["stato"] == "fatto" and fatti("cinque")["stato"] == "annullato")
        x = fai("tiktok_annulla", "sei"); y = fai("tiktok_annulla", "sei"); ok(f"«Annulla TikTok», una volta sola {x['testo']}", x["stato"] == "fatto" and y["stato"] == "rifiutata" and not [z for z in b.post if z["status"] == "scheduled"])
        i = fai("tiktok", "sei", data=d1); j = fai("tiktok_annulla", "sei"); k = fai("tiktok", "sei", data=d2)
        ok(f"da programmato si rimanda, ma solo all'ora di YouTube {i['testo']} {k['testo']}", i["stato"] == "fatto" and j["stato"] == "fatto" and k["stato"] == "rifiutata")
        i = fai("tiktok", "sei", data=d1); i = fai("pubblica", "sei", anche=["tiktok"]); x = ultima("tiktok", "sei", i["id"])
        ok(f"«Pubblica subito»: dalla coda passa a subito {x['stato']}", x["stato"] == "fatto" and creati()[-1]["mode"] == "shareNow" and not [z for z in b.post if z["dueAt"]])
        b.nasce["status"] = "sending"

        # esito ignoto
        b.modo["createPost"] = {"data": {"createPost": {"__typename": "UnexpectedError", "message": "boh"}}}
        i = fai("pubblica", "sette", anche=["telegram", "tiktok"]); tt = ultima("tiktok", "sette", i["id"]); tg = ultima("telegram", "sette", i["id"]); b.modo.clear(); n = len(creati())
        ok(f"esito ignoto: detto, e solo per TikTok {tt['testo']}", (i["stato"], tg["stato"], tt["stato"]) == ("fatto", "fatto", "incerto") and "alla voce TikTok" in tt["testo"])
        x = fai("tiktok", "sette", guardato=True); ok(f"mai rimandato da solo ne' a mano {x['testo']}", x["stato"] == "rifiutata" and len(creati()) == n)
        ok("e non si elimina", "TikTok" in comune.blocco("elimina", e("sette")))
        x = fai("tiktok_sblocca", "sette", come="assente"); ok(f"«non c'e'» troppo presto: si aspetta {x['testo']}", x["stato"] == "errore" and "troppo presto" in x["testo"] and fatti("sette")["stato"] == "invio")
        cambia("sette", ora=int(time.time()) - 700, dopo=int(time.time()) + 9999); x = fai("tiktok_sblocca", "sette", come="assente"); y = fai("tiktok", "sette")
        ok(f"«non c'e'», cercato anche da Buffer: si puo' rimandare {x['testo']} {y['stato']}", x["stato"] == "fatto" and y["stato"] == "fatto" and len(creati()) == n + 1)
        b.modo["createPost"] = "perdi"; fai("pubblica", "otto"); fai("tiktok", "otto"); b.modo.clear(); x = fai("tiktok_sblocca", "otto", come="presente")
        ok(f"«c'e'»: segnato {x['testo']}", x["stato"] == "fatto" and e("otto")["tiktok"]["stato"] == "pubblicato")

        # non uscito: si rimanda solo dopo aver guardato
        fai("pubblica", "nove"); fai("tiktok", "nove"); b.post[-1].update(status="error", error={"message": "Video refused"}); cambia("nove", dopo=0)
        ok("non uscito: se ne accorge da solo", fino(lambda: fatti("nove")["stato"] == "errore") and "Video refused" in e("nove")["tiktok"]["testo"])
        ok("si rimanda solo dopo aver guardato", fai("tiktok", "nove")["stato"] == "rifiutata" and fai("tiktok", "nove", guardato=True)["stato"] == "fatto")
        ok("un video non uscito va fra gli avvisi", fino(lambda: "TikTok: un video mandato non" in (t / "coda/operaio_err.log").read_text("utf-8")))

        # mentre il file viaggia
        via, resta = threading.Event(), threading.Event()
        b.prima_dei_byte = lambda: (via.set(), resta.wait(40))[2:]
        fai("pubblica", "dieci"); n = len(creati()); i = chiedi("tiktok", "dieci"); ok("il file viaggia", via.wait(40))
        x = fai("togli", "sette"); ok(f"intanto chi toglie un post passa {x['stato']}", x["stato"] == "fatto" and not resta.is_set())
        x = fai("privato", "dieci"); y = fino(lambda: next((v for v in voci() if v["id"] == i and v["stato"] != "in_corso"), None)); resta.set()
        ok(f"messo privato mentre viaggia: fermato, su TikTok niente {y and y['testo']}", x["stato"] == "fatto" and y["stato"] == "errore" and "non è uscito niente" in y["testo"] and len(creati()) == n)
        ok("e dopo si riparte puliti", fai("pubblica", "dieci", anche=["tiktok"])["stato"] == "fatto" and fermo() and fatti("dieci")["stato"] == "in_corso" and len(creati()) == n + 1)

        # ucciso a meta'
        via.clear(); resta.clear(); b.prima_dei_byte = lambda: (via.set(), resta.wait(40))[2:]
        fai("pubblica", "undici"); n = len(creati()); i = chiedi("tiktok", "undici"); via.wait(40)
        for x in Path("/proc").iterdir():                # come se si spegnesse il PC: operaio e comando insieme
            if x.name.isdigit() and (b"/pannello/operaio.py" in P._riga(x) or b"/app/tiktok.py" in P._riga(x)):
                os.kill(int(x.name), signal.SIGKILL)
        p.wait(10); resta.set(); p = lancia("operaio")
        y = fino(lambda: next((v for v in voci() if v["id"] == i and v["stato"] != "in_corso"), None)); time.sleep(4)
        ok(f"spento mentre viaggia: detto, e non riparte da solo {y and y['testo']}", y["stato"] == "errore" and "Interrotto prima di partire" in y["testo"] and len(creati()) == n)
        vero, via2 = b.createPost, threading.Event()
        b.createPost = lambda v: (r := vero(v), via2.set(), time.sleep(4))[0]
        i = chiedi("tiktok", "undici"); via2.wait(40)
        for x in Path("/proc").iterdir():
            if x.name.isdigit() and (b"/pannello/operaio.py" in P._riga(x) or b"/app/tiktok.py" in P._riga(x)):
                os.kill(int(x.name), signal.SIGKILL)
        p.wait(10); b.createPost = vero; p = lancia("operaio")
        y = fino(lambda: next((v for v in voci() if v["id"] == i and v["stato"] != "in_corso"), None)); time.sleep(4)
        ok(f"spento a richiesta partita: incerto, mai due volte {y and y['stato']}", y["stato"] == "incerto" and len(creati()) == n + 1 and fai("tiktok", "undici", guardato=True)["stato"] == "rifiutata" and len(creati()) == n + 1)
        cambia("undici", dopo=0, ora=int(time.time()) - 700); ok("e poi lo ritrova da solo in Buffer", fino(lambda: fatti("undici")["stato"] == "in_corso"))

        # versioni diverse: online il video di prima, immagini cambiate dopo. Su TikTok va quello di adesso, solo se il proprietario l'ha detto
        corto(t, "diverso", 22, film, immagini=True, scene=[{"tipo": "titolo", "titolo": "Uno", "secondi": 3}])
        foto = t / "progetti/diverso/immagini"; foto.mkdir()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "mandelbrot=s=1200x1600", "-frames:v", "1", foto / "s1_mio_0a1b2c3d.jpg"], check=True)
        import sfondi

        def scegli(nome):                                # la scelta com'e' scritta da app/immagini.py: senza `chiave` sfondi.py la butta, e la prova non proverebbe niente
            base = t / "progetti" / nome; d = json.loads((base / "video.json").read_text())
            (base / "immagini/fonti.json").write_text(json.dumps({"scene": {"1": {"tipo": "foto", "fonte": "mio", "file": "s1_mio_0a1b2c3d.jpg", "chiave": sfondi.chiave(d, d["scene"][0]), "controllata": True}}}))
            assert list(sfondi.leggi(base)) == [1]
        cambiata = lambda: scegli("diverso")
        time.sleep(2.5); cambiata()
        ok(f"immagini cambiate dopo il caricamento: TikTok fermo, col motivo {comune.anteprima_tiktok(e('diverso'))['no']}", e("diverso")["da_rifare"] and not e("diverso")["diverse"] and "dopo il montaggio" in (comune.anteprima_tiktok(e("diverso"))["no"] or ""))
        x = fai("tieni", "diverso"); a = comune.anteprima_tiktok(e("diverso"))
        ok(f"«tengo versioni diverse»: avviso via, TikTok si puo' {x['stato']} {x['testo']} {a['no']}", x["stato"] == "fatto" and e("diverso")["diverse"] and not e("diverso")["da_rifare"] and a["no"] is None and a["nuova"])
        ok("due volte: niente da segnare", fai("tieni", "diverso")["stato"] == "rifiutata")
        prima_ = (u / "diverso/video.mp4").read_bytes(); i = fai("pubblica", "diverso", anche=["tiktok"]); x = ultima("tiktok", "diverso", i["id"], 120)
        d_ = leggi(u / "diverso/tiktok_copia.json")
        ok(f"la copia e' rimontata, il video di YouTube non si tocca {x['stato']} {x['testo']} {d_.get('file')}", x["stato"] == "fatto" and d_.get("file") == "tiktok.mp4" and (u / "diverso/video.mp4").read_bytes() == prima_ and comune.copia_tiktok_pronta(e("diverso")))
        time.sleep(2.5); cambiata()
        ok("cambiate ancora: l'avviso torna, la copia di prima non vale", e("diverso")["da_rifare"] and not e("diverso")["diverse"] and not comune.copia_tiktok_pronta(e("diverso")))

        # foto nuova che non si apre: la copia non parte con la scena vuota
        corto(t, "rotta", 23, film, immagini=True, scene=[{"tipo": "titolo", "titolo": "Uno", "secondi": 3}]); (t / "progetti/rotta/immagini").mkdir()
        (t / "progetti/rotta/immagini/s1_mio_0a1b2c3d.jpg").write_text("non una foto"); time.sleep(2.5); scegli("rotta")
        fai("tieni", "rotta"); n_ = len(creati()); i = fai("pubblica", "rotta", anche=["tiktok"]); x = ultima("tiktok", "rotta", i["id"], 120)
        ok(f"foto nuova illeggibile: su TikTok niente, e si dice quale {x['stato']} {x['testo']}", x["stato"] == "errore" and "cena 1" in x["testo"] and len(creati()) == n_ and not (u / "rotta/tiktok.mp4").exists())

        # montatore spento
        m.send_signal(signal.SIGTERM); m.wait(20); (t / "coda/montaggio/battito.json").unlink(missing_ok=True)
        i = fai("pubblica", "dodici", anche=["telegram", "tiktok"]); x = ultima("tiktok", "dodici", i["id"], 90)
        ok(f"montaggio spento: solo TikTok resta indietro {x['testo']}", i["stato"] == "fatto" and ultima("telegram", "dodici", i["id"])["stato"] == "fatto" and x["stato"] == "rifiutata" and "montaggio" in x["testo"])
    except Basta:
        pass
    finally:
        for x in (p, m):
            x.poll() is None and x.kill()
    tutto = "".join(f.read_text("utf-8", "replace") for f in [*t.glob("*.log"), *(t / "coda").rglob("*"), *u.rglob("*.json")] if f.is_file())
    ok("la chiave di Buffer non e' in nessun registro", CHIAVE not in tutto and "Zq7Zq7" not in tutto)
    ok(f"nessun guasto del programma {[r for r in tutto.splitlines() if 'Traceback' in r][:3]}", "Traceback" not in tutto)
    ok(f"a Buffer solo richieste giuste {[x for x in b.arrivi if x[0] == 'sbagliata'][:3]}", not [x for x in b.arrivi if x[0] == "sbagliata"])
    P.esito()


def no_e_ripensamenti(x):
    ok, b, t, u, esiti, coda, comune, fai, chiedi, ultima, fino, fatti, voci, seguiti, e, creati, cambia, leggi = (getattr(x, k) for k in "ok b t u esiti coda comune fai chiedi ultima fino fatti voci seguiti e creati cambia leggi".split())
    vivi = lambda quando=None: [p["id"] for p in b.post if p["status"] == "scheduled" and quando in (None, p["dueAt"])]
    modo = lambda m="": (u / "modo").write_text(m)
    finita = lambda i: fino(lambda: next((v for v in voci() if v["id"] == i and v["stato"] != "in_corso"), None)) or {"stato": "MAI", "testo": ""}
    via = lambda n, s="annullato": fino(lambda: fatti(n).get("stato") == s and n not in comune.tiktok_no(), 60)

    def pubblico(n):
        f = u / n / "caricato.json"; f.write_text(json.dumps(leggi(f) | {"stato": "public", "stato_ora": time.time()}))

    def lento(azione):
        """Mentre Buffer crea il post, e la risposta non e' ancora arrivata."""
        vero, dentro, resta = b.createPost, threading.Event(), threading.Event()
        b.createPost = lambda v: (r := vero(v), dentro.set(), resta.wait(25))[0]
        i = azione(); dentro.wait(40); return i, lambda: (resta.set(), setattr(b, "createPost", vero))
    b.nasce["status"] = "scheduled"; d1, d2 = ORA(7200), ORA(10800)

    # 1. il no del proprietario vale anche se l'invio e' gia' da Buffer
    fai("pubblica", "uno"); i, libera = lento(lambda: chiedi("tiktok", "uno", data=d1)); y = fai("privato", "uno"); libera(); v = finita(i)
    ok(f"privato mentre Buffer crea il post: tolto appena risulta in coda | {v['testo']}", y["stato"] == "fatto" and via("uno") and not vivi() and "Era già partito" in v["testo"] and e("uno")["stato"] == "privato")
    b.nasce["status"] = "sending"; fai("pubblica", "uno"); i, libera = lento(lambda: chiedi("tiktok", "uno")); fai("privato", "uno"); libera(); v = finita(i); b.nasce["status"] = "scheduled"
    ok(f"uguale, ma usciva subito: detto che su TikTok esce | {v['testo']}", v["stato"] == "avvisi" and "esce lo stesso" in v["testo"] and fino(lambda: not comune.tiktok_no()))
    b.modo["createPost"] = "perdi"; i = fai("programma", "due", data=d1, anche=["tiktok"]); v = ultima("tiktok", "due", i["id"]); b.modo.clear()
    import pagine, tiktok_pagina
    testi = [tiktok_pagina.resta(a, e("due")) for a in ("programma", "privato", "via", "pubblica")]
    ok(f"esito ignoto: la conferma di chi toglie lo dice {testi[0]}", v["stato"] == "incerto" and all("Non si sa se è in coda per TikTok" in q and "lo tolgo" in q for q in testi))
    i = fai("programma", "due", data=""); ok("esito ignoto, poi data tolta: il post ritrovato si toglie da solo", i["stato"] == "fatto" and via("due") and not vivi() and not comune.programmati().get(e("due")["id"]))
    b.modo["createPost"] = {"data": {"createPost": {"__typename": "UnexpectedError", "message": "boh"}}}; i = fai("programma", "due", data=d1, anche=["tiktok"]); ultima("tiktok", "due", i["id"]); b.modo.clear()
    i = fai("programma", "due", data=""); v = ultima("tiktok_annulla", "due", i["id"])
    ok(f"non ancora in Buffer: lo dice, e si tiene il no | {v['testo']}", "non si trova ancora" in v["testo"] and "Ci riprovo da solo" in v["testo"] and "due" in comune.tiktok_no() and fatti("due")["stato"] == "invio")
    cambia("due", ora=int(time.time()) - 700); f = esiti / "seguiti.json"; x.p.send_signal(signal.SIGTERM); x.p.wait(20); d = leggi(f); d["no"]["due"]["dopo"] = 0; f.write_text(json.dumps(d)); x.p = x.lancia_operaio()
    ok("dopo dieci minuti, cercato fino in fondo: non c'e', su TikTok non esce", via("due") and "In Buffer non c'era" in e("due")["tiktok"]["testo"])

    # 2. Buffer giu' mentre si toglie: si insiste, anche dopo uno spegnimento
    fai("pubblica", "tre"); fai("tiktok", "tre", data=d1); b.modo |= {"post": 500, "deletePost": 500}; i = fai("privato", "tre"); v = ultima("tiktok_annulla", "tre", i["id"])
    ok(f"Buffer giu': ancora in coda, e detto che ci si riprova | {v['testo']}", v["stato"] == "incerto" and "Ci riprovo da solo" in v["testo"] and len(vivi()) == 1 and "tre" in comune.tiktok_no())
    x.p.send_signal(signal.SIGKILL); x.p.wait(10); b.modo.clear(); x.p = x.lancia_operaio(); ok("spento e riacceso, Buffer torna: tolto da solo", via("tre") and not vivi())
    i = fai("programma", "quattro", data=d1, anche=["tiktok"]); ultima("tiktok", "quattro", i["id"]); b.modo["post"] = 500; i = fai("programma", "quattro", data=""); v = ultima("tiktok_annulla", "quattro", i["id"]); time.sleep(3); n = len([v for v in voci() if v["azione"] == "tiktok_annulla" and v["oggetto"] == "quattro"]); b.modo.clear()
    ok(f"data tolta con Buffer giu': si riprova, senza martellare ({n})", v["stato"] == "incerto" and n == 1 and via("quattro") and not vivi())
    b.modo["post"] = 500; fai("programma", "quattro", data=d1, anche=["tiktok"]); b.modo.clear(); ultima("tiktok", "quattro", i["id"]); time.sleep(4)
    ok("richiesto di nuovo: il no di prima non lo tocca", fatti("quattro")["stato"] == "programmato" and len(vivi(d1)) == 1 and not comune.tiktok_no())
    i = fai("sostituisci", "cinque", vecchio=e("quattro")["id"], modo="privato")
    ok(f"sostituito: anche il vecchio esce dalla coda di TikTok | {i['testo']}", i["stato"] == "fatto" and via("quattro") and not vivi() and "anche in coda per TikTok" in tiktok_pagina.resta("sostituisci", e("cinque") | {"tiktok_vecchio": "programmato"}))

    # 3. YouTube rifiuta il cambio: vale ancora quello di prima, post compreso
    i = fai("programma", "sei", data=d1, anche=["telegram", "tiktok"]); ultima("tiktok", "sei", i["id"]); fino(lambda: seguiti().get("sei", {}).get("anche") == ["telegram"]); modo("rifiuto"); i = fai("programma", "sei", data=d2, anche=["telegram", "tiktok"]); modo(); time.sleep(3)
    ok(f"cambio data rifiutato: il post della data di prima resta {seguiti()}", i["stato"] == "errore" and seguiti()["sei"]["anche"] == ["telegram"] and seguiti()["sei"]["data"] == d1 and len(vivi(d1)) == 1)
    modo("rifiuto"); i = fai("programma", "sei", data=""); modo(); time.sleep(3)
    ok(f"data tolta e rifiutata: uguale, e TikTok resta in coda {seguiti()}", i["stato"] == "errore" and seguiti()["sei"]["data"] == d1 and len(vivi(d1)) == 1 and not comune.tiktok_no())
    for riuscito in (False, True):
        modo("rete"); i = fai("programma", "sei", data=d2, anche=["telegram"]); modo(); time.sleep(3); meta = "prima" in seguiti().get("sei", {})
        f = u / "stati_canale.json"; d = leggi(f); f.write_text(json.dumps(d | {"ora": time.time(), "programmati": d["programmati"] | {e("sei")["id"]: d2 if riuscito else d1}}))
        ok(f"cambio data dall'esito ignoto, {'riuscito' if riuscito else 'non riuscito'}: lo decide la lettura degli stati {seguiti()}", i["stato"] == "incerto" and meta and fino(lambda: "prima" not in seguiti()["sei"] and seguiti()["sei"]["data"] == (d2 if riuscito else d1)))
    ok("e TikTok, che aveva l'ora vecchia, e' tolto", via("sei"))
    x.p.send_signal(signal.SIGTERM); x.p.wait(20); f = esiti / "seguiti.json"; d = leggi(f); d["seguiti"]["sei"]["data"] = ORA(-60); f.write_text(json.dumps(d)); pubblico("sei"); x.p = x.lancia_operaio()
    ok("uscito il video, Telegram parte", fino(lambda: e("sei")["telegram"]) and fino(lambda: not seguiti()))

    # 4. chiave scaduta: le parole arrivano intere
    parole = [n.value for n in ast.walk(ast.parse(Path("/app/tiktok.py").read_text("utf-8"))) if isinstance(n, ast.Constant) and isinstance(n.value, str) and " " in n.value]
    ok(f"nessuna frase di app/tiktok.py sembra un segreto {[p for p in parole if '[tolto]' in comune.oscura(p)][:3]}", len(parole) > 50 and not [p for p in parole if "[tolto]" in comune.oscura(p)])
    b.modo |= {"account": 401, "channels": 401}; fai("pubblica", "sette"); v = fai("tiktok", "sette")
    q = leggi(esiti / "collegamenti.json"); i = f"{time.time_ns():019d}-{'a' * 16}"; r = coda / "ai"; r.mkdir(exist_ok=True)
    (r / f"{i}.part").write_text(json.dumps({"azione": "prova", "chi": q["tiktok"]["chiave"], "dati": {}, "quando": time.time()})); (r / f"{i}.part").rename(r / f"{i}.json")
    w = fino(lambda: next((y for y in leggi(esiti / "ai.json").get("voci", []) if y["id"] == i and y["stato"] != "in_corso"), None)) or {"testo": ""}; b.modo.clear(); q = leggi(esiti / "collegamenti.json")
    for dove, y in (("invio", v["testo"]), ("Prova", w["testo"]), ("Collegamenti", q["tiktok"]["guasto"] or "")):
        ok(f"chiave scaduta, {dove}: si legge tutto | {y}", "scaduta" in y and "Regenerate" in y and "[tolto]" not in y and not re.search(r"[eu]'[ ,.)]", y))
    ok("e la pagina non offre TikTok", tiktok_pagina.senza(q) == tiktok_pagina.GUASTO)

    # 5. solo sul canale visto nella conferma
    (t / "segreti_collegamenti/tiktok_canale.json").unlink(missing_ok=True); prima, n = b.canali, len(creati()); b.canali = [CANALE | {"id": "can_9", "name": "sbagliato", "displayName": "Sbagliato"}]
    v = fai("tiktok", "sette"); w = [fai("tiktok", "sette", canale=y) for y in (None, "../x", "--si")] + [fai("pubblica", "otto", anche=["tiktok"], canale=None), fai("pubblica", "otto", anche=["telegram"], canale="can_1")]
    ok(f"in Buffer il canale e' un altro: non si manda, e non si ricorda | {v['testo']}", v["stato"] == "errore" and "non è più quello della conferma" in v["testo"] and "«Sbagliato»" in v["testo"] and len(creati()) == n and not (t / "segreti_collegamenti/tiktok_canale.json").exists())
    ok(f"senza canale, o scritto male: rifiutata {[y['stato'] for y in w]}", all(y["stato"] == "rifiutata" for y in w) and len(creati()) == n); b.canali = prima
    ok("tornato quello giusto: va", fai("tiktok", "sette", data=d1)["stato"] == "fatto" and creati()[-1]["channelId"] == "can_1")

    # 6. «Annulla» ferma quello che dice, e dice quello che ferma
    for quale in ("tiktok", None):
        nome = "otto" if quale else "nove"; dentro, resta = threading.Event(), threading.Event(); b.prima_dei_byte = lambda: (dentro.set(), resta.wait(40))[2:]
        fai("tiktok_annulla", "sette"); i = chiedi("pubblica", nome, anche=["telegram", "tiktok"]); time.sleep(.02); chiedi("tiktok", "sette", data=d1) if quale else None
        if quale:                                        # un altro invio davanti: i due aspettano in fila
            dentro.wait(40)
        else:
            resta.set(); finita(i); y = None
        fila = lambda: [leggi(f)["azione"] for f in coda.glob("*.json") if leggi(f).get("oggetto") == nome]
        if quale:
            ok(f"in fila insieme {fila()}", sorted(fila()) == ["telegram", "tiktok"]); y = fai("annulla", nome, quale="tiktok"); resta.set(); tg = ultima("telegram", nome, i)
            ok(f"annullato TikTok: Telegram parte lo stesso | {y['testo']}", y["stato"] == "fatto" and "TikTok" in y["testo"] and "Telegram" not in y["testo"] and tg["stato"] == "fatto" and e(nome)["telegram"] and not fatti(nome))
    x.p.send_signal(signal.SIGTERM); x.p.wait(20); fai_ = [chiedi("telegram", "sette"), chiedi("tiktok", "sette"), chiedi("annulla", "sette")]; x.p = x.lancia_operaio(); y = finita(fai_[2])
    ok(f"annullati tutti e due: detti tutti e due | {y['testo']}", y["stato"] == "fatto" and "TikTok" in y["testo"] and "Telegram" in y["testo"] and all(finita(k)["stato"] == "rifiutata" for k in fai_[:2]))
    ok("«Annulla» di una cosa che non si annulla: no", fai("annulla", "sette", quale="monta")["stato"] == "rifiutata" and fai("annulla", "sette", quale=["tiktok"])["stato"] == "rifiutata")

    # 7. cambio d'ora finito male: detto che adesso non e' piu' in coda
    i = fai("programma", "dieci", data=d1, anche=["tiktok"]); ultima("tiktok", "dieci", i["id"]); b.modo["apre"] = 500; i = fai("programma", "dieci", data=d2, anche=["tiktok"]); v = ultima("tiktok", "dieci", i["id"]); b.modo.clear()
    ok(f"ora nuova, file non preso | {v['testo']}", v["stato"] == "errore" and "l'ho già tolto: adesso su TikTok non esce" in v["testo"] and fatti("dieci")["stato"] == "annullato" and not vivi(d1)); ok("e da li' si rimanda", fai("tiktok", "dieci", data=d2)["stato"] == "fatto" and len(vivi(d2)) == 1)
    b.modo["post"] = 500; i = fai("programma", "dieci", data=d1, anche=["tiktok"]); v = ultima("tiktok", "dieci", i["id"]); b.modo.clear()
    ok(f"ora nuova, e quella di prima non si riesce a togliere: si insiste | {v['testo']}", "non è cambiata" in v["testo"] and "Ci riprovo da solo" in v["testo"] and via("dieci") and not vivi(d2))

    # 8. troppo vicino all'ora: parte da qui quando il video e' uscito
    d = ORA(200); n = len(creati()); i = fai("programma", "undici", data=d, anche=["telegram", "tiktok"]); v = ultima("tiktok", "undici", i["id"]); time.sleep(3)
    ok(f"manca troppo poco: detto, e resta in attesa | {v['testo']} {seguiti()}", v["stato"] == "avvisi" and "almeno 5 minuti" in v["testo"] and sorted(seguiti()["undici"]["anche"]) == ["telegram", "tiktok"] and len(creati()) == n and tiktok_pagina.dopo_uscita(e("undici"), {"seguiti": seguiti()}))
    x.p.send_signal(signal.SIGTERM); x.p.wait(20); f = esiti / "seguiti.json"; d = leggi(f); d["seguiti"]["undici"]["data"] = ORA(-60); f.write_text(json.dumps(d)); pubblico("undici"); b.nasce["status"] = "sending"; x.p = x.lancia_operaio()
    ok("uscito il video: TikTok e Telegram, una volta", fino(lambda: not seguiti(), 90) and fatti("undici")["stato"] == "in_corso" and e("undici")["telegram"] and len(creati()) == n + 1 and creati()[-1]["mode"] == "shareNow")
    i = fai("programma", "dodici", data=ORA(200), anche=["tiktok"]); ultima("tiktok", "dodici", i["id"]); fai("programma", "dodici", data=""); ok("tolta la data mentre aspetta: non parte piu'", fino(lambda: not seguiti()))


# ------------------------------------------------------------------ la pagina, con un browser vero. Buffer si collega dalla pagina, come farebbe il proprietario
def servi(P):
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    os.execvpe(sys.executable, [sys.executable, "/pannello/web.py"], os.environ | P.ambiente(t) | {"TG_CANALE": "@prova_canale"})


def browser(P):
    from playwright.sync_api import sync_playwright
    ok, t = P.ok, Path("/dati")
    due = {**CANALE, "id": "can_2", "name": "secondo", "displayName": "Secondo canale"}
    b = Buffer(canali=(CANALE, due, ALTRO)); film = filmato("/tmp/c.mp4"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/c.mp4", "-frames:v", "1", "/tmp/m.jpg"], check=True)
    P.dati(t, film, Path("/tmp/m.jpg").read_bytes()); P.accesso(t / "segreti_pannello/pannello.json"); amb = casa(P, t, b)
    (t / "segreti/telegram.env").write_text("TELEGRAM_TOKEN=123456789:" + "finto" * 7 + "\n")
    nomi = ["libero", "prima360", "prima412", "prima1280", "coda", "incerto", "errore", "uscito", "no360", "no412", "no1280", "davanti", "insieme"]
    for k, x in enumerate(nomi, 1):
        corto(t, x, k, film, **({"titolo": "Il faro con una luce sola"} if x.startswith("prima") else {})); shutil.copy("/tmp/m.jpg", t / "uscite" / x / "miniatura.jpg")
    largo = filmato("/tmp/l.mp4", "640x360")             # per i tre passi di invio: pubblico mai mandato, due col titolo uguale, uno orizzontale
    for k, (x, di) in enumerate((("manca", {}), ("gem_a", {"titolo": "Lo stesso titolo"}), ("gem_b", {"titolo": "Lo stesso titolo"}), ("orizzontale", {"formato": "lungo"})), 14):
        corto(t, x, k, largo if x == "orizzontale" else film, **di); shutil.copy("/tmp/m.jpg", t / "uscite" / x / "miniatura.jpg")
    u, esiti, B = t / "uscite", t / "coda/esiti", "http://localhost:8000"
    acceso = [subprocess.Popen([sys.executable, f"/pannello/{x}.py"], env=os.environ | amb | {"ERRORI_LOG": f"{t}/coda/{x}_err.log"}) for x in ("operaio", "montatore")]
    (t / "pronto").touch()
    foto, guai = Path("/foto") if Path("/foto").is_dir() else None, []

    def leggi(f):
        for _ in range(50):
            try:
                return json.loads(f.read_text("utf-8"))
            except (OSError, ValueError):
                time.sleep(.05)
        return {}

    def fino(f, attesa=60):
        fine = time.time() + attesa
        while time.time() < fine:
            if x := f():
                return x
            time.sleep(.1)
    usati = [0]

    def cifre():                                         # ogni codice del telefono vale una volta sola, e mai uno piu' vecchio
        while time.time() // 30 + 1 <= usati[0]:
            time.sleep(.5)
        ora = int(time.time() // 30); usati[0] = max(ora, usati[0] + 1); return P.codice(usati[0] - ora)
    fatti = lambda n: leggi(u / "tiktok_fatti.json").get(n, {}) if (u / "tiktok_fatti.json").exists() else {}
    creati = lambda: [v["i"] for n, v in b.arrivi if n == "createPost"]
    fino(lambda: leggi(esiti / "collegamenti.json").get("conti") and (t / "coda/montaggio/battito.json").exists())
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate([(360, 740), (412, 900), (1280, 800)]):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
            pg = cx.new_page(); P.parla(pg)
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e)))

            def vedi(nome):
                pg.wait_for_load_state("load"); largo = pg.evaluate("document.documentElement.scrollWidth")
                ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                if w < 500:
                    corti = pg.evaluate("[...document.querySelectorAll('button,summary,input:not([type=hidden],[type=checkbox])')].filter(b=>b.offsetHeight&&(b.type=='radio'?b.closest('label')||b:b).offsetHeight<44).map(b=>b.outerHTML.slice(0,90))")
                    ok(f"{w} {nome}: bottoni da dito {corti[:3]}", not corti)
                if foto:
                    pg.evaluate("(async()=>{document.querySelectorAll('img[loading]').forEach(i=>i.loading='eager');await Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))})()")
                    pg.screenshot(path=foto / f"tk_{w}_{nome}.png", full_page=True)
            va = lambda x: pg.goto(B + x)
            corpo = lambda: pg.inner_text("main")
            for k in range(60):
                try:
                    va("/"); break
                except Exception:
                    time.sleep(.25)
            guai.clear()
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", P.PAROLA); pg.fill("[name=codice]", cifre()); pg.click("button"); pg.wait_for_selector("header")
            if not giro:
                # senza Buffer: nessuna traccia
                visti = {}
                for x in ("/", "/progetti", "/v/libero", "/v/pronto", "/v/pubblico", "/v/disco.1_brano", "/numeri", "/collegamenti", "/scrivi", "/account", "/aiuto"):
                    va(x); visti[x] = pg.content()
                va("/v/libero"); pg.click("button:text-is('Pubblica')"); visti["conferma"] = pg.content()
                va("/v/libero"); pg.click("#programma summary"); pg.fill("#programma [name=esce]", time.strftime("%Y-%m-%dT%H:%M", time.localtime(time.time() + 3 * 86400))); pg.click("#programma button"); visti["conferma data"] = pg.content()
                tracce = [k for k, x in visti.items() if re.search("(?i)tiktok|buffer|Dove va", x)]
                ok(f"senza Buffer la dashboard e' quella di prima {tracce}", not tracce and "Il post su Telegram non parte da solo" in visti["conferma data"] and "Sì, pubblica" in visti["conferma"])
                g = re.search(r'name="gettone" value="(\w+)"', visti["/v/libero"])[1]
                x = pg.evaluate("async g => { const f = new URLSearchParams({gettone: g, oggetto: 'libero', azione: 'tiktok'}); const r = await fetch('/azione', {method: 'POST', body: f}); return [r.status, await r.text()] }", g)
                ok(f"senza Buffer: chiesto lo stesso, no {x[0]}", x[0] == 409 and not list((t / "coda/richieste").glob("*.json"))); guai.clear()
                # si collega
                va("/collegamenti/nuovo"); pg.click("a:has-text('TikTok, con Buffer')"); pg.wait_for_selector("h1:text-is('Collega TikTok')"); x = corpo(); vedi("istruzioni")
                ok("istruzioni: tutte dal PC, numero di telefono, un anno, Regenerate, notifiche spente", all(k in x for k in ("browser del computer", "Nessuna app sul telefono".lower()[7:], "numero di telefono", "fermati e decidi tu", "1 year", "Regenerate", "Enable Notifications by default", "3 minuti")))
                ok("i collegamenti dei passi", pg.locator(".istruzioni a").evaluate_all("a => a.map(x => [x.href, x.rel])") == [[y, "noreferrer noopener"] for y in (
                    "https://www.tiktok.com/signup/phone-or-email/email", "https://buffer.com/", "https://publish.buffer.com/settings/channels", "https://publish.buffer.com/settings/api")])
                pg.click("a:text-is('Ho la chiave')"); pg.fill("[name=chiave]", CHIAVE); vedi("incolla")
                if pg.locator("[name=password]").count():
                    pg.fill("[name=password]", P.PAROLA)
                pg.locator("[name=codice]").count() and pg.fill("[name=codice]", cifre())
                pg.click("button:text-is('Collega')"); pg.wait_for_selector("h1:text-is('Collegata')", timeout=30000); pg.click("button:text-is('Prova')"); pg.wait_for_selector("h1:text-is('Funziona')", timeout=30000)
                x = corpo(); vedi("prova"); ok(f"la prova dice i canali, chiede quale, e non pubblica {x[:200]}", "«Prova»" in x and "«Secondo canale»" in x and "Nessun video mandato" in x and pg.locator("[name=canale]").count() == 2 and not creati())
                va("/v/libero"); x = corpo(); ok("finche' non e' scelto: detto, e niente spunta", "Va scelto il canale TikTok" in x)
                pg.click("#tiktok a:text-is('Scegli il canale')"); pg.check("[value=can_2]"); vedi("canali"); pg.click("button:text-is('Usa questo')"); pg.wait_for_selector("h1:text-is('Canale scelto')", timeout=30000)
                va("/collegamenti"); ok("si vede dove si va", "Gli Short vanno su Secondo canale" in corpo()); vedi("collegamenti"); va("/collegamenti/tiktok"); vedi("scheda")
                ok("la chiave non si rivede", CHIAVE not in pg.content() and "Zq7Zq7" not in pg.content())
                va("/aiuto"); x = corpo(); vedi("aiuto"); ok("l'aiuto ne parla", "Mandare gli Short anche su TikTok" in x and "non parte da solo: si manda dopo" not in x)
                # gli stati, uno per video
                b.nasce["status"] = "scheduled"
            n = f"prima{w}"
            va(f"/v/{n}"); x = corpo(); vedi("privato"); ok("da privato: detto quando si sceglie", "te lo chiedo quando tocchi" in x and pg.locator("#tiktok button").count() == 0)
            pg.click("button:text-is('Pubblica')"); pg.wait_for_selector(".dove")
            ok(f"{w} una conferma per tre posti, spunte accese", pg.locator(".dove input:checked").count() == 2 and "Secondo canale" in pg.inner_text(".dove") and "@prova_canale" in pg.inner_text(".dove"))
            pg.click(".conferma summary"); x = pg.inner_text(".conferma"); vedi("conferma"); ok(f"{w} cosa parte: testo, etichetta, senza inviti", "generato con AI" in x and "Seguimi per il prossimo video" in x and "Iscriviti" not in pg.inner_text(".conferma .foglio"))
            pg.click("text=No, torna indietro"); pg.click("#programma summary"); pg.fill("#programma [name=esce]", time.strftime("%Y-%m-%dT%H:%M", time.localtime(time.time() + (3 + giro) * 86400))); pg.click("#programma button"); pg.wait_for_selector(".dove")
            x = pg.inner_text(".conferma"); vedi("conferma_data"); ok(f"{w} all'ora scelta: Telegram col PC acceso, TikTok anche spento", "serve il PC acceso" in x and "Alla stessa ora, anche a PC spento" in x and "non parte da solo" not in x)
            if w == 412:
                pg.uncheck("[name=su_tiktok]")
            pg.click("button:text-is('Sì, programma')"); pg.wait_for_load_state("load")
            if w == 412:
                ok("412 senza la spunta: solo YouTube", fino(lambda: re.search("Uscita programmata", pg.inner_text("main")), 60) and not fino(lambda: fatti(n), 6))
                va(f"/v/{n}"); ok("412 dopo si puo' ancora aggiungere", "Va in coda per la stessa ora di YouTube" in corpo()); pg.click("#tiktok button:text-is('Manda su TikTok')"); vedi("conferma_tiktok"); pg.click("button:text-is('Sì, metti in coda')")
            ok(f"{w} in coda da Buffer", fino(lambda: fatti(n).get("stato") == "programmato") and creati()[-1]["dueAt"] == fatti(n)["quando"] and creati()[-1]["channelId"] == "can_2")
            pg.wait_for_selector("#tiktok button:text-is('Annulla TikTok')", timeout=60000); x = corpo(); vedi("in_coda"); ok(f"{w} in coda: quando esce, e come si annulla", "In coda su Secondo canale. Esce" in x and "anche a PC spento" in x)
            pg.click("#tiktok button:text-is('Annulla TikTok')"); pg.wait_for_selector("#tiktok:has-text('Tolto dalla coda')", timeout=60000); vedi("annullato"); ok(f"{w} annullato", fatti(n)["stato"] == "annullato" and not [y for y in b.post if y["status"] == "scheduled"])
            if not giro:
                b.nasce["status"] = "sending"
                pg.click("button:text-is('Pubblica subito')"); pg.click("button:text-is('Sì, pubblica')"); pg.wait_for_load_state("load")
                ok("«Pubblica» coi clic: YouTube, Telegram e TikTok", fino(lambda: fatti(n).get("stato") == "in_corso", 90) and str(leggi(u / "telegram_fatti.json").get("TTTTTTTTT02")) == "77" and leggi(u / n / "caricato.json")["stato"] == "public")
                pg.wait_for_selector("#tiktok:has-text('Buffer lo sta mandando')", timeout=60000); vedi("manda")
                f = u / "tiktok_fatti.json"; d = leggi(f); d[n]["dopo"] = 0; f.write_text(json.dumps(d)); b.post[-1].update(status="sent", externalLink="https://www.tiktok.com/@secondo/video/77")
                va(f"/v/{n}"); pg.wait_for_selector("#tiktok a:text-is('Apri su TikTok')", timeout=90000); vedi("uscito")
                ok("uscito: col collegamento, si aggiorna da solo", pg.get_attribute("#tiktok a", "href") == "https://www.tiktok.com/@secondo/video/77" and "Su TikTok" in pg.inner_text(".segni"))
                pg.click("button:text-is('Metti privato')"); ok("mettere privato: detto che su TikTok resta", "Su TikTok resta" in corpo()); vedi("conferma_privato")
                # esito ignoto, coi clic
                for x in ("incerto", "errore"):
                    f = u / x / "caricato.json"; f.write_text(json.dumps(leggi(f) | {"stato": "public"}))
                b.modo["createPost"] = {"data": {"createPost": {"__typename": "UnexpectedError", "message": "boh"}}}
                fino(lambda: "È pubblico" in (va("/v/incerto") and corpo()), 30); pg.click("#tiktok button:text-is('Manda su TikTok')"); vedi("conferma_subito"); pg.click("button:text-is('Sì, manda')")
                fino(lambda: fatti("incerto").get("motivo"), 60); b.modo.clear(); pg.wait_for_selector("#tiktok button:text-is(\"No, non c'è\")", timeout=60000)
                b.nasce |= {"status": "error", "error": {"message": "Video refused"}}
                fino(lambda: "È pubblico" in (va("/v/errore") and corpo()), 30); pg.click("#tiktok button:text-is('Manda su TikTok')"); pg.click("button:text-is('Sì, manda')"); fino(lambda: fatti("errore").get("stato") == "errore", 60)
                b.nasce |= {"status": "scheduled", "error": None}
            va("/v/incerto"); pg.wait_for_selector("#tiktok button:text-is(\"No, non c'è\")", timeout=30000); x = corpo(); vedi("incerto"); ok(f"{w} incerto: spiegato, coi due bottoni", "Non si sa se" in x and pg.locator("#tiktok button").all_inner_texts() == ["Sì, su TikTok c'è", "No, non c'è"])
            va("/v/errore"); pg.wait_for_selector("#tiktok button:text-is('Riprova')", timeout=30000); x = corpo(); vedi("errore"); ok(f"{w} non uscito: detto il motivo", "Video refused" in x)
            pg.click("#tiktok button:text-is('Riprova')"); ok(f"{w} si rimanda solo dopo aver guardato", pg.locator("input[name=guardato]:invalid").count() == 1 and "TikTok" in pg.inner_text(".casella:has([name=guardato])"))
            va("/progetti"); vedi("progetti")
            # esce fra poco; poi si toglie la data con Buffer che non risponde
            n = f"no{w}"; va(f"/v/{n}"); pg.click("#programma summary"); pg.fill("#programma [name=esce]", datetime.fromtimestamp(time.time() + 1500, ZoneInfo("Europe/Rome")).strftime("%Y-%m-%dT%H:%M")); pg.click("#programma button"); pg.wait_for_selector(".dove")
            x = pg.inner_text(".dove"); vedi("conferma_vicina"); ok(f"{w} manca poco: promesso solo quello che si puo' mantenere", "Manca poco" in x and "serve il PC acceso" in x and "Alla stessa ora, anche" not in x)
            pg.click("button:text-is('Sì, programma')"); ok(f"{w} in coda", fino(lambda: fatti(n).get("stato") == "programmato", 90)); pg.wait_for_selector("#tiktok button:text-is('Annulla TikTok')", timeout=60000)
            b.modo["post"] = 500; pg.click("#programma summary"); pg.click("button:text-is('Annulla la programmazione')"); x = corpo(); vedi("conferma_senza_data"); ok(f"{w} detto che va via anche da TikTok", "lo tolgo pure da lì" in x and "ci riprovo da solo" in x)
            pg.click("button:text-is('Sì, annulla la data')"); pg.wait_for_selector("#tiktok:has-text('Lo sto togliendo dalla coda')", timeout=60000); x = pg.inner_text("#tiktok"); vedi("sto_togliendo"); ok(f"{w} Buffer giu': detto che ci si riprova, e quando uscirebbe", "ci riprovo da solo" in x and "Se non ci riesco, esce" in x)
            b.modo.clear(); ok(f"{w} Buffer torna: tolto", fino(lambda: fatti(n)["stato"] == "annullato", 90)); pg.wait_for_selector("#tiktok:has-text('Tolto dalla coda')", timeout=60000)
            if giro == 1:                                # due cose in fila: ognuna col suo «Annulla»
                for x in ("davanti", "insieme"):
                    f = u / x / "caricato.json"; f.write_text(json.dumps(leggi(f) | {"stato": "public"}))
                dentro, resta = threading.Event(), threading.Event(); b.prima_dei_byte = lambda: (dentro.set(), resta.wait(90))[2:]; b.nasce["status"] = "sending"
                metti = lambda k, a, o, **z: (t / f"coda/richieste/{time.time_ns():019d}-{k:016x}.json").write_text(json.dumps({"azione": a, "oggetto": o, "quando": time.time(), "guardato": False} | z))
                metti(1, "tiktok", "davanti", canale="can_2"); dentro.wait(60); metti(2, "telegram", "insieme"); metti(3, "tiktok", "insieme", canale="can_2")
                va("/v/insieme"); pg.wait_for_selector("#tiktok button:text-is('Annulla «Manda su TikTok»')", timeout=30000); vedi("due_in_fila"); ok("412 due in fila: si dice quale si annulla", pg.locator("button:text-is('Annulla «Manda su Telegram»')").count() == 1)
                pg.click("#tiktok button:text-is('Annulla «Manda su TikTok»')"); pg.wait_for_load_state("load"); ok("412 fermato solo TikTok", fino(lambda: any(v["azione"] == "annulla" and v["oggetto"] == "insieme" and v["stato"] == "fatto" and "Telegram" not in v["testo"] for v in leggi(esiti / "registro.json")["voci"]), 30)); resta.set()
                ok("412 e Telegram parte", fino(lambda: str(leggi(u / "telegram_fatti.json").get("TTTTTTTTT13")) == "77", 90) and not fatti("insieme")); b.nasce["status"] = "scheduled"
                # il canale cambia mentre si conferma
                va("/v/insieme"); pg.wait_for_selector("#tiktok button:text-is('Manda su TikTok')", timeout=60000); pg.click("#tiktok button:text-is('Manda su TikTok')"); ok("412 la conferma porta il canale che mostra", pg.get_attribute("[name=canale]", "value") == "can_2" and "Secondo canale" in corpo())
                k = len(creati()); pg.evaluate("document.querySelector('[name=canale]').value = 'can_1'"); pg.click("button:text-is('Sì, manda')"); pg.wait_for_selector("h1:text-is('Non si può fare adesso')", timeout=30000); ok("412 canale diverso da quello visto: fermato", "Il canale TikTok è cambiato" in corpo() and len(creati()) == k); guai.clear()
            if giro == 2:
                va("/v/incerto"); pg.click("#tiktok button:text-is(\"Sì, su TikTok c'è\")"); ok("segnato coi clic", fino(lambda: fatti("incerto").get("stato") == "pubblicato"))
                va("/v/pubblico"); ok("video orizzontale: niente riquadro", pg.locator("#tiktok").count() == 0)
                # i tre passi di invio, e l'elenco di quelli che mancano
                for x in ("manca", "gem_a", "gem_b", "orizzontale"):
                    f = u / x / "caricato.json"; f.write_text(json.dumps(leggi(f) | {"stato": "public"}))
                subprocess.run([sys.executable, "/app/tiktok_copia.py", "manca"], env=os.environ | amb | {"PYTHONPATH": "/app"}, check=True, capture_output=True, timeout=90)
                passo = lambda nome: pg.locator(f".passi li:has(h3:text-is('Invia a {nome}'))")
                bottoni = lambda nome: passo(nome).locator("button").all_inner_texts()
                b.nasce |= {"status": "sent", "error": None}
                fino(lambda: (va("/v/uscito") and corpo()) and bottoni("YouTube"), 30); vedi("passi_privato")
                ok(f"passi, privato: solo YouTube ha il bottone {[bottoni(x) for x in ('YouTube', 'Telegram', 'TikTok')]}", [bottoni(x) for x in ("YouTube", "Telegram", "TikTok")] == [["Pubblica su YouTube"], [], []])
                fino(lambda: (va("/v/manca") and corpo()) and bottoni("TikTok"), 30); vedi("passi_manca")
                ok(f"passi, pubblico: {passo('YouTube').inner_text()!r} {passo('Telegram').inner_text()!r}", "Fatto" in passo("YouTube").inner_text() and not bottoni("YouTube") and bottoni("Telegram") == ["Manda su Telegram"])
                ok(f"passi: TikTok da fare, copia pronta {passo('TikTok').inner_text()!r}", "Da fare" in passo("TikTok").inner_text() and "La copia per TikTok è già pronta" in passo("TikTok").inner_text() and bottoni("TikTok") == ["Manda su TikTok"])
                ok(f"tetti non letti: detto, coi tetti del piano {passo('TikTok').inner_text()!r}", "non ancora letto in 15 minuti (tetto 150)" in passo("TikTok").inner_text() and "in 30 giorni (tetto 1.000)" in passo("TikTok").inner_text() and "In coda da qui:" in passo("TikTok").inner_text())
                f_ = u / "buffer_limiti.json"; chi = leggi(esiti / "collegamenti.json")["tiktok"]["chiave"]; adesso_ = int(time.time())
                f_.write_text(json.dumps({"chiave": chi, "attesa": 0, "finestre": {k: {"r": r, "t": 600, "q": q, "ora": adesso_} for k, r, q in (("15m", 98, 150), ("24h", 598, 600), ("30d", 2969, 3000))}}))
                va("/v/manca"); ok(f"tetti letti: nella riga {passo('TikTok').inner_text()!r}", "98 di 150 in 15 minuti, 598 di 600 in 24 ore, 2.969 di 3.000 in 30 giorni" in passo("TikTok").inner_text())
                va("/progetti"); x = pg.locator(".punti").inner_text(); ok(f"tetti anche coi limiti di YouTube", "TikTok con Buffer" in pg.content() and "restano 98 di 150" in pg.content() and "Video in coda:" in pg.content())
                f_.write_text(json.dumps({"chiave": "di-unaltra", "attesa": 0, "finestre": {"15m": {"r": 1, "t": 600, "q": 150, "ora": adesso_}}})); va("/v/manca"); ok("numeri di un'altra chiave: non si mostrano", "non ancora letto in 15 minuti" in passo("TikTok").inner_text())
                f_.unlink(); b.testate = limiti(); va("/v/manca")
                ok("TikTok in vista anche in cima", pg.locator(".ora button:text-is('Manda su TikTok')").count() == 1 and pg.locator(".ora button:text-is('Manda su Telegram')").count() == 1)
                n_ = len(creati()); passo("TikTok").locator("button").click(); ok("il passo chiede conferma, e non manda", "Mandare questo Short su TikTok?" in corpo() and "con lo stesso titolo" not in corpo() and len(creati()) == n_)
                va("/progetti"); vedi("mancano"); x = pg.locator(".mancano li")
                riga = lambda k: pg.locator(f".mancano li:has(a[href='/v/{k}'])")
                ok(f"elenco: chi manca e chi ha la copia {x.all_inner_texts()}", "copia pronta" in riga("manca").inner_text() and riga("gem_a").count() == 1 and "copia pronta" not in riga("gem_a").inner_text() and not riga("orizzontale").count() and not riga("uscito").count())
                ok("elenco: il segno sulla scheda", "Manca su TikTok" in pg.locator(".video a[href='/v/manca']").inner_text() and "Copia pronta" in pg.locator(".video a[href='/v/manca']").inner_text() and "Manca su TikTok" not in pg.locator(".video a[href='/v/orizzontale']").inner_text())
                (u / "manca/video.mp4").touch(); va("/progetti"); ok("video rifatto dopo la copia: non e' piu' «pronta»", "copia pronta" not in riga("manca").inner_text())
                fino(lambda: (va("/v/orizzontale") and corpo()) and passo("TikTok").count(), 30); vedi("orizzontale")
                ok(f"orizzontale: detto semplice, senza bottone {passo('TikTok').inner_text()!r}", "solo video verticali" in passo("TikTok").inner_text() and not bottoni("TikTok"))
                va("/v/gem_a"); passo("TikTok").locator("button").click(); ok("gemello non ancora mandato: nessun avviso", "con lo stesso titolo" not in corpo()); pg.click("button:text-is('Sì, manda')"); ok("il primo va", fino(lambda: fatti("gem_a").get("stato") == "pubblicato", 60))
                ok("l'operaio salva i tetti detti da Buffer", fino(lambda: (u / "buffer_limiti.json").exists() and leggi(u / "buffer_limiti.json")["finestre"]["15m"]["r"] == 98, 30))
                va("/v/gem_b"); passo("TikTok").locator("button").click(); vedi("gemello"); ok("stesso titolo gia' mandato: avvisato prima di confermare", "un altro video con lo stesso titolo già mandato su TikTok" in corpo() and not fatti("gem_b"))
                # i numeri: l'operaio li legge da solo; il bottone li richiede
                nf = u / "tiktok_numeri.json"
                ok("l'operaio legge da solo i numeri dei video usciti", fino(lambda: nf.exists() and "provato" in leggi(nf), 60))
                b.modo["posts"] = {"data": None, "errors": [{"message": "x", "extensions": {"code": "INSUFFICIENT_SCOPE"}, "path": ["posts", "edges", 0, "node", "metrics"]}]}
                va("/numeri"); pg.click("button:text-is('Aggiorna i numeri di TikTok')")
                fino(lambda: leggi(nf).get("guasto") == "permesso", 60); va("/numeri"); vedi("numeri_permesso")
                ok("senza il permesso: detto cosa fare", "insightsRead" in pg.inner_text("#tiktok") and "Regenerate" in pg.inner_text("#tiktok"))
                b.modo.pop("posts"); p_ = next(p for p in b.post if p["id"] == fatti("gem_a")["post"])
                p_.update(metrics=[{"type": k, "value": float(v), "unit": "count"} for k, v in (("views", 1234), ("reactions", 56), ("comments", 0), ("totalTimeWatched", 7.5), ("averageTimeWatched", 3))], metricsUpdatedAt=p_["createdAt"])
                guai.clear()
                fino(lambda: (va("/numeri") and pg.locator("button:text-is('Aggiorna i numeri di TikTok')").count()), 30); pg.click("button:text-is('Aggiorna i numeri di TikTok')")
                ok("i numeri arrivano", fino(lambda: leggi(nf).get("video", {}).get(p_["id"], {}).get("m", {}).get("views") == 1234, 60))
                fino(lambda: (va("/numeri") and "meno di" in pg.inner_text("#tiktok")), 30); vedi("numeri")
                celle = pg.locator("#tiktok tr:has(th:has-text('Lo stesso titolo'))").first.inner_text()
                ok(f"tabella dei numeri {celle!r}", all(x in celle for x in ("1.234", "56", "7,5 min", "3 s", "?")))
                x = pg.inner_text("#tiktok"); ok("dice di chi sono, da dove vengono e cosa vuol dire zero", all(k in x for k in ("Solo i video mandati su TikTok da qui", "Buffer", "uno 0 può voler dire", "Letti da Buffer meno di 60 minuti fa")) and "Guasto" not in x and "insightsRead" not in x)
                ok("TikTok sta accanto a YouTube, prima dei consigli", pg.evaluate("[...document.querySelectorAll('main > section')].map(s => s.id || s.className).filter(x => ['visite', 'tiktok', 'consigli'].includes(x))") == ["visite", "tiktok", "consigli"])
                time.sleep(61)                               # il tetto di 120 pagine al minuto (provato in collaudo_pannello): qui il browser corre, si aspetta che il minuto passi
                pg.set_viewport_size({"width": 360, "height": 740})
                for x in ("/progetti", "/v/manca", "/v/gem_b", "/numeri"):
                    va(x); pg.wait_for_load_state("load")
                    ok(f"telefono {x}: niente fuori dallo schermo, bottoni da dito", pg.evaluate("document.documentElement.scrollWidth") <= 360 and not pg.evaluate("[...document.querySelectorAll('button,summary')].filter(b=>b.offsetHeight&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,90))"))
                    if foto:
                        pg.screenshot(path=foto / f"tk_360_passi_{x.split('/')[-1]}.png", full_page=True)
            cx.close()
        br.close()
    for x in acceso:
        x.kill()
    ok(f"console pulita {guai[:4]}", not guai)
    ok(f"a Buffer solo richieste giuste {[x for x in b.arrivi if x[0] == 'sbagliata'][:3]}", not [x for x in b.arrivi if x[0] == "sbagliata"])
    P.esito()
