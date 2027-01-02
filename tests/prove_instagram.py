"""Instagram nella dashboard: tre parti di collaudo_pannello.py. Come prove_tiktok.py, con lo stesso Buffer finto e un canale Instagram in piu'.
Il resto (code, rifiuti, ripartenze) e' lo stesso codice: qui si guarda che le due reti vadano insieme senza toccarsi."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from buffer_finto import ALTRO, CANALE, CANALE_IG, CHIAVE, Buffer, nucleo
from prove_tiktok import ORA, casa, corto, filmato, servi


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
    return None


def avvio(P, t, nomi, canali):
    b = Buffer(canali=canali); film = filmato("/tmp/c.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/c.mp4", "-frames:v", "1", "/tmp/m.jpg"], check=True)
    P.dati(t, film, Path("/tmp/m.jpg").read_bytes()); P.accesso(t / "segreti_pannello/pannello.json")
    amb = casa(P, t, b); nucleo(t / "app", b.base, "instagram.py")
    (t / "segreti/telegram.env").write_text("TELEGRAM_TOKEN=123456789:" + "finto" * 7 + "\n")
    for k, x in enumerate(nomi, 1):
        corto(t, x, k, film)
        (t / "uscite" / x / "miniatura.jpg").write_bytes(Path("/tmp/m.jpg").read_bytes())
    return b, film, amb


def operaio(P):
    ok, t = P.ok, Path(tempfile.mkdtemp())
    nomi = ["uno", "due", "tre", "quattro", "cinque"]
    b, film, amb = avvio(P, t, nomi, (CANALE, CANALE_IG, ALTRO))
    os.environ |= amb; sys.path[:0] = ["/pannello", "/app"]
    import chiavi, comune
    chiavi.aggiungi("buffer", "Buffer", "gratuita", chiavi.sigilla(chiavi.pubblica(), CHIAVE, "buffer"))
    u, esiti, coda, conto = t / "uscite", t / "coda/esiti", t / "coda/richieste", [0]

    def lancia(x):
        return subprocess.Popen([sys.executable, f"/pannello/{x}.py"], stdout=open(t / f"{x}.log", "ab"), stderr=subprocess.STDOUT, env=os.environ | amb | {"ERRORI_LOG": f"{t}/coda/{x}_err.log"}, start_new_session=True)

    def chiedi(azione, oggetto, **k):
        conto[0] += 1
        reti = {azione, *(k.get("anche") or ())}
        if "tiktok" in reti:
            k.setdefault("canale", "can_1")
        if "instagram" in reti:
            k.setdefault("canale_ig", "ig_1")
        k = {x: y for x, y in k.items() if y is not None}
        i = f"{time.time_ns():019d}-{conto[0]:016x}"
        (coda / f"{i}.part").write_text(json.dumps({"azione": azione, "oggetto": oggetto, "quando": time.time(), "guardato": False} | k)); (coda / f"{i}.part").rename(coda / f"{i}.json")
        return i
    voci = lambda: leggi(esiti / "registro.json").get("voci", [])
    seguiti = lambda: leggi(esiti / "seguiti.json").get("seguiti", {}) if (esiti / "seguiti.json").exists() else {}
    finita = lambda f: fino(lambda: next((v for v in voci() if f(v) and v["stato"] != "in_corso"), None)) or {"stato": "MAI", "testo": "", "id": ""}

    def fai(azione, oggetto, **k):
        i = chiedi(azione, oggetto, **k)
        return finita(lambda v: v["id"] == i)
    ultima = lambda azione, oggetto, dopo="": finita(lambda v: v["azione"] == azione and v["oggetto"] == oggetto and v["id"] > dopo)
    fatti = lambda n, rete="instagram": leggi(u / f"{rete}_fatti.json").get(n, {}) if (u / f"{rete}_fatti.json").exists() else {}
    e = lambda n: comune.elementi()[n]
    creati = lambda: [v["i"] for n, v in b.arrivi if n == "createPost"]
    fermo = lambda: fino(lambda: not seguiti() and not list(coda.glob("*.json")) and all(v["stato"] != "in_corso" for v in voci()))
    p, m = lancia("operaio"), lancia("montatore")
    try:
        q = fino(lambda: leggi(esiti / "collegamenti.json").get("instagram"))
        ok(f"i canali Instagram per la pagina, senza chiave {q}", q and q["canali"] == [{"id": "ig_1", "nome": "Prova IG", "scelto": False, "intoppo": None}] and CHIAVE not in (esiti / "collegamenti.json").read_text())
        fino(lambda: (t / "coda/montaggio/battito.json").exists())
        a = comune.anteprima_tiktok(e("uno"), "instagram")
        r = [fai("instagram", "uno"), fai("pubblica", "uno", anche=["instagram"], canale_ig=None), fai("instagram_sblocca", "uno", come="presente")]
        ok(f"da privato, o senza il canale visto: rifiutate {[v['testo'] for v in r]}", all(v["stato"] == "rifiutata" for v in r) and not creati())

        i = fai("pubblica", "uno", anche=["tiktok", "instagram", "telegram"]); x = [ultima(k, "uno", i["id"]) for k in ("telegram", "tiktok", "instagram")]
        ok(f"un «Pubblica» per quattro posti {[(v['stato'], v['testo']) for v in (i, *x)]}", all(v["stato"] == "fatto" for v in (i, *x)))
        c = {v["channelId"]: v for v in creati()}
        ok(f"uno per rete, coi suoi metadati {c}", len(creati()) == 2 and c["ig_1"]["metadata"] == {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}} and c["can_1"]["metadata"] == {"tiktok": {"isAiGenerated": True}})
        ok("a Instagram il testo dell'anteprima, e i byte del video", c["ig_1"]["text"] == a["testo"] and b.file["f1"][0] == film)
        ok("due registri separati", fermo() and fatti("uno")["stato"] == fatti("uno", "tiktok")["stato"] == "in_corso" and e("uno")["instagram"]["stato"] == "in_corso")
        ok("mai due volte", fai("instagram", "uno", guardato=True)["stato"] == "rifiutata" and len(creati()) == 2)
        ig = next(y for y in b.post if y["channelId"] == "ig_1"); ig.update(status="sent", externalLink="https://www.instagram.com/reel/Abc/")
        f = u / "instagram_fatti.json"; d = leggi(f); d["uno"]["dopo"] = 0; f.write_text(json.dumps(d))
        ok("com'e' finita lo guarda da solo", fino(lambda: e("uno")["instagram"]["stato"] == "pubblicato") and e("uno")["instagram"]["link"].endswith("/reel/Abc/") and e("uno")["tiktok"]["stato"] == "in_corso")

        # il canale della conferma non e' piu' quello
        f = u / "cinque/caricato.json"; f.write_text(json.dumps(leggi(f) | {"stato": "public"}))
        x = fai("instagram", "cinque", canale_ig="can_1"); ok(f"canale cambiato: niente parte {x['testo']}", x["stato"] in ("rifiutata", "errore") and "non è più quello" in x["testo"] and not fatti("cinque"))
        f.write_text(json.dumps(leggi(f) | {"stato": "private"}))

        # la copia pulita non si rifa'
        fai("pubblica", "due", anche=["tiktok"]); ultima("tiktok", "due"); prima = (u / "due/tiktok_copia.json").stat().st_mtime_ns
        x = fai("instagram", "due")
        ok(f"per Instagram la copia di TikTok, non rifatta {x['testo']}", x["stato"] == "fatto" and (u / "due/tiktok_copia.json").stat().st_mtime_ns == prima and len(creati()) == 4)

        # programmato, poi tolta la data: via da tutte e due le code
        b.nasce["status"] = "scheduled"; data = ORA(7200)
        i = fai("programma", "tre", data=data, anche=["tiktok", "instagram"]); x = [ultima(k, "tre", i["id"]) for k in ("tiktok", "instagram")]
        ok(f"programmato su tutte e due {[v['testo'] for v in x]}", all(v["stato"] == "fatto" for v in (i, *x)) and [y["dueAt"] for y in creati()[-2:]] == [data, data])
        ok("in coda: non si elimina", "Instagram" in (comune.blocco("elimina", e("tre") | {"tiktok": None}) or ""))
        i = fai("programma", "tre", data=""); x = [ultima(k, "tre", i["id"]) for k in ("tiktok_annulla", "instagram_annulla")]
        ok(f"tolta la data: via da tutte e due {[v['testo'] for v in x]}", all(v["stato"] == "fatto" for v in x) and fatti("tre")["stato"] == fatti("tre", "tiktok")["stato"] == "annullato" and not [y for y in b.post if y["dueAt"]])
        b.nasce["status"] = "sending"

        # esito ignoto
        b.modo["createPost"] = {"data": {"createPost": {"__typename": "UnexpectedError", "message": "boh"}}}
        i = fai("pubblica", "quattro", anche=["instagram"]); x = ultima("instagram", "quattro", i["id"]); b.modo.clear(); n = len(creati())
        ok(f"esito ignoto: solo Instagram {x['testo']}", i["stato"] == "fatto" and x["stato"] == "incerto" and "Instagram" in x["testo"] and not fatti("quattro", "tiktok"))
        y = fai("instagram", "quattro", guardato=True); ok("mai rimandato", y["stato"] == "rifiutata" and len(creati()) == n)
        y = fai("instagram_sblocca", "quattro", come="presente"); ok(f"«c'e'»: segnato {y['testo']}", y["stato"] == "fatto" and e("quattro")["instagram"]["stato"] == "pubblicato")

        # senza canale Instagram non parte niente li', e TikTok non se ne accorge
        b.canali = [CANALE, ALTRO]
        i = fai("pubblica", "cinque", anche=["tiktok", "instagram"]); x, y = ultima("tiktok", "cinque", i["id"]), ultima("instagram", "cinque", i["id"])
        ok(f"canale sparito: TikTok si', Instagram detto {y['testo']}", x["stato"] == "fatto" and y["stato"] in ("errore", "rifiutata") and "Instagram" in y["testo"] and not fatti("cinque"))
    finally:
        for x in (p, m):
            x.kill()
    ok(f"a Buffer solo richieste giuste {[x for x in b.arrivi if x[0] == 'sbagliata'][:3]}", not [x for x in b.arrivi if x[0] == "sbagliata"])
    P.esito()


def browser(P):
    from playwright.sync_api import sync_playwright
    ok, t, B = P.ok, Path("/dati"), "http://localhost:8000"
    b, film, amb = avvio(P, t, [f"{x}{w}" for x in ("prima", "dopo", "ora") for w in (360, 1280)], (CANALE, CANALE_IG, ALTRO))
    u, esiti = t / "uscite", t / "coda/esiti"
    subprocess.run([sys.executable, "-c", f"import sys; sys.path[:0] = ['/pannello', '/app']; import chiavi; chiavi.aggiungi('buffer', 'Buffer', 'gratuita', chiavi.sigilla(chiavi.pubblica(), {CHIAVE!r}, 'buffer'))"], env=os.environ | amb, check=True)
    acceso = [subprocess.Popen([sys.executable, f"/pannello/{x}.py"], env=os.environ | amb | {"ERRORI_LOG": f"{t}/coda/{x}_err.log"}) for x in ("operaio", "montatore")]
    (t / "pronto").touch()
    foto, guai, usati = Path("/foto") if Path("/foto").is_dir() else None, [], [0]

    def cifre():
        while time.time() // 30 + 1 <= usati[0]:
            time.sleep(.5)
        ora = int(time.time() // 30); usati[0] = max(ora, usati[0] + 1); return P.codice(usati[0] - ora)
    fatti = lambda n, rete="instagram": leggi(u / f"{rete}_fatti.json").get(n, {}) if (u / f"{rete}_fatti.json").exists() else {}
    fino(lambda: leggi(esiti / "collegamenti.json").get("instagram") and (t / "coda/montaggio/battito.json").exists())
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate([(360, 740), (1280, 800)]):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
            pg = cx.new_page(); P.parla(pg)
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e)))
            va, corpo = lambda x: pg.goto(B + x), lambda: pg.inner_text("main")

            def vedi(nome):
                pg.wait_for_load_state("load"); largo = pg.evaluate("document.documentElement.scrollWidth")
                ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                if w < 500:
                    corti = pg.evaluate("[...document.querySelectorAll('button,summary,input:not([type=hidden],[type=checkbox])')].filter(b=>b.offsetHeight&&(b.type=='radio'?b.closest('label')||b:b).offsetHeight<44).map(b=>b.outerHTML.slice(0,80))")
                    ok(f"{w} {nome}: bottoni da dito {corti[:3]}", not corti)
                if foto:
                    pg.screenshot(path=foto / f"ig_{w}_{nome}.png", full_page=True)
            for _ in range(60):
                try:
                    va("/"); break
                except Exception:
                    time.sleep(.25)
            guai.clear()
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", P.PAROLA); pg.fill("[name=codice]", cifre()); pg.click("button"); pg.wait_for_selector("header")
            va("/collegamenti"); x = corpo(); vedi("collegamenti"); ok(f"{w} si vede dove si va, su tutte e due", "Gli Short vanno su Prova" in x and "Instagram:" in x and "Prova IG" in x)
            # un «Pubblica» con le tre spunte
            n = f"prima{w}"; va(f"/v/{n}"); pg.click("button:text-is('Pubblica')"); pg.wait_for_selector(".dove")
            x = pg.inner_text(".dove"); vedi("conferma"); ok(f"{w} tre spunte accese {x[:120]!r}", pg.locator(".dove input:checked").count() == 3 and "Prova IG" in x)
            b.nasce["status"] = "sending"
            pg.click("button:text-is('Sì, pubblica')"); pg.wait_for_load_state("load")
            ok(f"{w} parte su tutte e due", fino(lambda: fatti(n).get("stato") == "in_corso" and fatti(n, "tiktok").get("stato") == "in_corso", 90))
            try:
                pg.wait_for_selector("#instagram:has-text('Buffer lo sta mandando')", timeout=60000)
            except Exception:
                sys.exit(f"ROSSO manda: {pg.url} | {corpo()[:1500]!r} | {fatti(n)}")
            vedi("manda")
            f = u / "instagram_fatti.json"; d = leggi(f); d[n]["dopo"] = 0; f.write_text(json.dumps(d))
            next(y for y in b.post if y["id"] == fatti(n)["post"]).update(status="sent", externalLink=f"https://www.instagram.com/reel/R{w}/")
            va(f"/v/{n}"); pg.wait_for_selector("#instagram a:text-is('Apri su Instagram')", timeout=90000); vedi("uscito")
            ok(f"{w} uscito: col collegamento, e il segno", pg.get_attribute("#instagram a", "href") == f"https://www.instagram.com/reel/R{w}/" and "Su Instagram" in pg.inner_text(".segni"))
            # programmato con le spunte, poi annullato
            n = f"dopo{w}"; b.nasce["status"] = "scheduled"; va(f"/v/{n}"); pg.click("#programma summary")
            pg.fill("#programma [name=esce]", time.strftime("%Y-%m-%dT%H:%M", time.localtime(time.time() + (3 + giro) * 86400))); pg.click("#programma button"); pg.wait_for_selector(".dove")
            vedi("conferma_data"); ok(f"{w} all'ora scelta: tre spunte", pg.locator(".dove input:checked").count() == 3 and "anche a PC spento" in pg.inner_text(".dove"))
            pg.click("button:text-is('Sì, programma')"); pg.wait_for_load_state("load")
            ok(f"{w} in coda su tutte e due", fino(lambda: fatti(n).get("stato") == "programmato" and fatti(n, "tiktok").get("stato") == "programmato", 90))
            pg.wait_for_selector("#instagram button:text-is('Annulla Instagram')", timeout=60000); vedi("in_coda")
            pg.click("#instagram button:text-is('Annulla Instagram')"); pg.wait_for_selector("#instagram:has-text('Tolto dalla coda')", timeout=60000); vedi("annullato")
            ok(f"{w} annullato solo Instagram", fatti(n)["stato"] == "annullato" and fatti(n, "tiktok")["stato"] == "programmato")
            # da solo, da un video pubblico: passo, elenco, conferma
            n = f"ora{w}"; b.nasce["status"] = "sending"; f = u / n / "caricato.json"; f.write_text(json.dumps(leggi(f) | {"stato": "public"}))
            passo = pg.locator(".passi li:has(h3:text-is('Invia a Instagram'))")
            fino(lambda: (va(f"/v/{n}") and corpo()) and passo.locator("button").count(), 30); vedi("passi")
            ok(f"{w} passo «Invia a Instagram» da fare {passo.inner_text()!r}", "Da fare" in passo.inner_text() and passo.locator("button").count() == 1)
            va("/progetti"); x = corpo(); vedi("progetti"); ok(f"{w} elenco di chi manca e segni", "Da mandare su Instagram" in x and "Manca su Instagram" in x and "Instagram: pubblicato" in x)
            va(f"/v/{n}"); k = len(b.arrivi); passo.locator("button").click(); vedi("conferma_subito")
            ok(f"{w} chiede conferma, e non manda", "Mandare questo Short su Instagram?" in corpo() and not fatti(n) and not [y for y in b.arrivi[k:] if y[0] == "createPost"])
            pg.click("button:text-is('Sì, manda')"); ok(f"{w} mandato", fino(lambda: fatti(n).get("stato") == "in_corso", 90) and not fatti(n, "tiktok"))
            cx.close()
        br.close()
    for x in acceso:
        x.kill()
    ok(f"console pulita {guai[:4]}", not guai)
    ok(f"a Buffer solo richieste giuste {[x for x in b.arrivi if x[0] == 'sbagliata'][:3]}", not [x for x in b.arrivi if x[0] == "sbagliata"])
    P.esito()
