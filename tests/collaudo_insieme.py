"""Chi puo' girare insieme a chi, con tutto acceso, dal PC:  python tests/collaudo_insieme.py  (circa quattro minuti; stesse variabili di collaudo_pannello.py).
Un container senza rete: operaio, montatore e corsia dei testi veri, app/ vera (youtube, tg, canale, ai), e YouTube, Telegram e servizi AI finti.
Mentre gira ogni lavoro lungo arriva chi toglie un video: deve passare subito, e il lavoro lungo deve finire bene lo stesso."""
import json, os, re, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import buffer_finto, collaudo_collegamenti as K, collaudo_pagina_canale as C, collaudo_pannello as P, prove_tiktok
from collaudo_pannello import ok
QUI = Path(__file__).resolve().parent
TUO, SUO, ALTRO = "-AAAAAAAAA2", "AAAAAAAAAA1", "AAAAAAAAAA4"      # progetto «pubblico», progetto «privato», progetto «serie»


def insieme():
    t = Path(tempfile.mkdtemp()); C.mondo(t); A, u, D = t / "app", t / "uscite", t / "finti"
    # youtube.py: veri «privato», «pubblica», «stati»; caricamento e «completa» finti e lenti. tg.py vero. canale.py e ai.py veri coi servizi finti
    D.mkdir(); [(D / f"{x}.py").write_text(P.FINTI, "utf-8") for x in ("studio", "youtube")]
    (A / "studio.py").write_text(P.FINTI, "utf-8"); (A / "statistiche.py").write_text(""); (A / "consigli.py").write_text(""); (A / "tg.py").write_text(P.VERI, "utf-8")
    segna = f"open({str(t / 'chi.log')!r}, 'a').write(json.dumps([time.time(), CHE, sys.argv[1:]]) + '\\n')\n"
    (A / "youtube.py").write_text("import atexit, json, sys, time, runpy\nCHE = 'parte'\n" + segna + "@atexit.register\ndef _():\n    CHE = 'fine'\n    " + segna
                                  + f"if sys.argv[1] in ('carica', 'completa'): runpy.run_path({str(D / 'youtube.py')!r}, run_name='__main__'); sys.exit()\n__file__ = {str(A / 'youtube.py')!r}\n" + P.VERI, "utf-8")
    [(A / n).write_text(x) for n, x in K.FINTA_APP.items()]
    (A / "canale.json").write_text('{"id": "MIO"}'); (A / "tg.env").write_text("TELEGRAM_TOKEN=123456789:" + "finto" * 7 + "\n"); (t / "segreti_collegamenti").mkdir(); (t / "conti").mkdir()
    chieste = []

    class Tg(BaseHTTPRequestHandler):
        def log_message(h, *a): pass

        def do_POST(h):
            chieste.append((h.path.rsplit("/", 1)[1], json.loads(h.rfile.read(int(h.headers["Content-Length"])))["message_id"])); b = b'{"ok": true, "result": true}'
            h.send_response(200); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)
    s = ThreadingHTTPServer(("127.0.0.1", 0), Tg); threading.Thread(target=s.serve_forever, daemon=True).start(); (A / "tg_base").write_text(f"http://127.0.0.1:{s.server_port}")
    K.servizi(); os.environ.update(K.amb(t) | {"TG_CANALE": "@canale_finto"}); sys.path.insert(0, "/pannello")
    import comune, canale_comune as cc
    coda, esiti, n = t / "coda/richieste", t / "coda/esiti", [0]

    def metti(d, x):
        n[0] += 1; i = f"{time.time_ns():019d}-{n[0]:016x}"
        (d / f"{i}.part").write_text(json.dumps(x), "utf-8"); (d / f"{i}.part").rename(d / f"{i}.json")
        return i
    chiedi = lambda a, o="", **k: metti(coda, {"azione": a, "oggetto": o, "quando": time.time(), "guardato": False} | k)

    def aspetta(f, secondi=30):
        fine = time.time() + secondi
        while time.time() < fine:
            try:
                if x := f(): return x
            except (OSError, ValueError, StopIteration): pass
            time.sleep(.05)

    def voce(i, finito=True, secondi=40, f="registro.json"):
        return aspetta(lambda: next(v for v in json.loads((esiti / f).read_text())["voci"] if v["id"] == i and (not finito or v["stato"] != "in_corso")), secondi) or {"stato": "MAI", "testo": "", "inizio": 0, "fine": 0, "righe": []}

    def fuori():                                         # tutti pubblici e su Telegram
        pieno = {"privacyStatus": "public", "embeddable": True, "license": "youtube", "uploadStatus": "processed"}; chieste.clear()
        (A / "canale_vero.json").write_text(json.dumps({x: pieno for x in (TUO, ALTRO)} | {SUO: pieno | {"privacyStatus": "private"}}))
        (u / "pubblico/caricato.json").write_text(json.dumps({"id": TUO, "stato": "public", "fatti": ["miniatura", "sottotitoli"]})); (u / "serie/caricato.json").write_text(json.dumps({"id": ALTRO, "stato": "public", "fatti": ["miniatura", "sottotitoli"]}))
        (u / "stati_canale.json").write_text(json.dumps({"ora": time.time() - 900, "video": {TUO: "public", ALTRO: "public"}})); (u / "telegram_fatti.json").write_text(json.dumps({"benvenuto": 2, TUO: 11, ALTRO: 12}))
    vero = lambda i=TUO: json.loads((A / "canale_vero.json").read_text())[i]["privacyStatus"]
    post = lambda: set(json.loads((u / "telegram_fatti.json").read_text())) - {"benvenuto"}
    modo = lambda x="": (u / "modo").write_text(x)
    titolo = lambda i: C.yt(t)["video"][i]["snippet"]["title"]
    giri = lambda: [json.loads(x) for x in (t / "chi.log").read_text().splitlines()] if (t / "chi.log").exists() else []
    fuori(); modo()
    log = open(t / "op.log", "ab"); mo = subprocess.Popen([sys.executable, "/pannello/montatore.py"], stdout=log, stderr=log, env=os.environ | {"ERRORI_LOG": f"{t}/coda/montaggio/errori.log"})
    op = subprocess.Popen([sys.executable, "-c", C.OPERAIO], stdout=log, stderr=log, env=os.environ | {"ERRORI_LOG": f"{t}/coda/esiti/errori.log"})
    voce(chiedi("canale_aggiorna", "canale/tutto")); imp = lambda i: cc.canale()["video"][i]["impronta"]; ok("elenco letto, corsia dei testi pronta", cc.canale() and aspetta(lambda: json.loads((esiti / "collegamenti.json").read_text())["conti"]))

    def prova(i, **m):
        return metti(coda / "anteprime", {"azione": "modifica", "video": i, "quando": time.time(), "modifica": {"impronta": imp(i)} | m})

    # i lavori lunghi: come si fanno partire, come si sa che girano, com'e' un buon finale
    def carico():
        (u / "pronto/caricato.json").unlink(missing_ok=True); [(u / f"oltre_{p}").unlink(missing_ok=True) for p in (10, 55, 90)]; modo(); i = chiedi("carica", "pronto"); aspetta(lambda: voce(i, False)["avanzamento"]); return i

    def leggo():
        C.yt(t, modo="lento4"); return chiedi("canale_aggiorna", "canale/tutto")

    def scrivo():
        return metti(coda / "ai", {"azione": "scrivi", "quando": time.time(), "dati": {"id": "ollama", "compito": "copione", "dati": {"argomento": "LENTO", "formato": "short", "secondi": 40}}})

    def monto():
        modo("lento"); return chiedi("monta", "nuovo")

    def completo():
        modo("lento"); return chiedi("completa", "privato")
    reg = "registro.json"
    LUNGHI = {"montaggio nel montatore": (monto, reg, "fatto"), "caricamento": (carico, reg, "avvisi"), "completa": (completo, reg, "fatto"), "lettura del canale": (leggo, reg, "avvisi"), "scrittura AI": (scrivo, "ai.json", "fatto")}
    CHI = {"via": (["private"], {ALTRO}, ["deleteMessage"]), "privato": (["private"], {TUO, ALTRO}, []), "togli": (["public"], {ALTRO}, ["deleteMessage"])}
    for nome, (parti, f, bene) in LUNGHI.items():
        for chi, (y, g, tg) in CHI.items():
            fuori(); l = parti(); voce(l, False, f=f); time.sleep(.5); a = time.time(); v = voce(chiedi(chi, "pubblico")); a = time.time() - a
            meta, w = voce(l, False, f=f)["stato"], voce(l, f=f); C.yt(t, modo="")
            ok(f"{chi} durante {nome}: {a:.1f} s, {v['stato']} {v['testo']} | quello: {meta}, poi {w['stato']} {w['testo']}", v["stato"] == "fatto" and meta == "in_corso" and w["stato"] == bene and a < 8 and [vero()] == y and post() == g and [x for x, _ in chieste] == tg)
    ok("il caricamento e' arrivato in fondo ogni volta", json.loads((u / "pronto/caricato.json").read_text())["id"] == "BBBBBBBBBB1" and not (u / "pronto/caricamento_in_corso").exists())

    # tutto insieme: testo AI, montaggio, anteprima. Chi toglie passa; l'anteprima fa in tempo o si rifa'
    fuori(); w = scrivo(); voce(w, False, f="ai.json"); m = monto(); voce(m, False); C.yt(t, modo="lento4"); q = prova(C.vid(20), titolo="Venti"); time.sleep(1.5); a = time.time(); v = voce(chiedi("via", "pubblico")); a = time.time() - a; C.yt(t, modo="")
    ok(f"via con testo, montaggio e anteprima insieme: {a:.1f} s {v['testo']}", v["stato"] == "fatto" and a < 8 and vero() == "private" and post() == {ALTRO})
    ok("e finiscono tutti e tre", voce(m)["stato"] == "fatto" and voce(w, f="ai.json")["stato"] == "fatto" and (r := aspetta(lambda: cc.anteprima(C.vid(20), q))) and r["risposta"]["ok"])
    for chi in CHI:                                      # anteprima da sola: si interrompe, poi arriva
        fuori(); C.yt(t, modo="lento9"); q = prova(C.vid(21), titolo="Ventuno"); time.sleep(2); a = time.time(); v = voce(chiedi(chi, "pubblico")); a = time.time() - a; presto = cc.anteprima(C.vid(21), q) is None; C.yt(t, modo="")
        ok(f"{chi} durante un'anteprima: {a:.1f} s, e quella si rifa'", v["stato"] == "fatto" and a < 7 and presto and (r := aspetta(lambda: cc.anteprima(C.vid(21), q))) and r["risposta"]["ok"])

    # modifica dei testi: col montatore al lavoro aspetta il suo turno, con l'AI no
    q = prova(C.vid(30), titolo="Trenta"); aspetta(lambda: cc.anteprima(C.vid(30), q)); m = monto(); voce(m, False); j = chiedi("canale_modifica", f"{C.vid(30)}/{q}"); time.sleep(1.5); prima = titolo(C.vid(30)); w, m = voce(j), voce(m)
    ok(f"modifica testi col montatore al lavoro: aspetta, poi passa {w['stato']}", prima == "Prova 30" and titolo(C.vid(30)) == "Trenta" and w["stato"] == m["stato"] == "fatto" and w["inizio"] >= m["fine"])
    q = prova(C.vid(31), titolo="Trentuno"); aspetta(lambda: cc.anteprima(C.vid(31), q)); s_ = scrivo(); voce(s_, False, f="ai.json"); w = voce(chiedi("canale_modifica", f"{C.vid(31)}/{q}")); a = voce(s_, False, f="ai.json")["stato"]
    ok(f"modifica testi durante un testo AI: non aspetta {w['stato']} {a}", w["stato"] == "fatto" and a == "in_corso" and titolo(C.vid(31)) == "Trentuno" and voce(s_, f="ai.json")["stato"] == "fatto")
    # modifica gia' partita: chi toglie aspetta lei e basta. In fila, col montatore al lavoro: chi toglie passa, e la modifica resta buona
    fuori(); q = prova(C.vid(32), titolo="Trentadue"); aspetta(lambda: cc.anteprima(C.vid(32), q)); C.yt(t, modo="lento2"); w = chiedi("canale_modifica", f"{C.vid(32)}/{q}"); voce(w, False); v, w = voce(chiedi("via", "pubblico")), voce(w); C.yt(t, modo="")
    ok(f"via durante una modifica gia' partita: una dopo l'altra {w['stato']} {v['stato']}", w["stato"] == v["stato"] == "fatto" and v["inizio"] >= w["fine"] and vero() == "private" and titolo(C.vid(32)) == "Trentadue")
    fuori(); q = prova(C.vid(33), titolo="Trentatre"); aspetta(lambda: cc.anteprima(C.vid(33), q)); m = monto(); voce(m, False); w = chiedi("canale_modifica", f"{C.vid(33)}/{q}"); v = voce(chiedi("via", "pubblico")); w, m = voce(w), voce(m)
    ok(f"montaggio, modifica in fila, via: via per primo {v['stato']} {m['stato']} {w['stato']}", v["fine"] < m["fine"] <= w["inizio"] and v["stato"] == m["stato"] == w["stato"] == "fatto" and titolo(C.vid(33)) == "Trentatre")

    # annulla: ferma solo quello che e' in fila per quel video, qualunque cosa giri
    for nome in ("montaggio nel montatore", "caricamento", "lettura del canale"):
        fuori(); (u / "telegram_fatti.json").write_text('{"benvenuto": 2}'); parti, f, bene = LUNGHI[nome]; l = parti(); voce(l, False); a, b = chiedi("telegram", "pubblico"), chiedi("completa", "privato")
        c = voce(chiedi("annulla", "pubblico")); meta = voce(l, False)["stato"]; a, w = voce(a), voce(l); C.yt(t, modo=""); modo(); b = voce(b)
        ok(f"annulla durante {nome}: {c['testo']} | {a['testo']} | l'altra {b['stato']}", c["stato"] == "fatto" and meta == "in_corso" and a["stato"] == "rifiutata" and "Annullata" in a["testo"] and w["stato"] == bene and b["stato"] == "fatto" and not chieste)
    s_ = scrivo(); voce(s_, False, f="ai.json"); v = voce(chiedi("annulla", "pubblico")); ok(f"annulla durante un testo AI: niente in fila, e il testo va avanti | {v['testo']}", v["stato"] == "rifiutata" and voce(s_, f="ai.json")["stato"] == "fatto")
    m = monto(); voce(m, False); v = voce(chiedi("annulla", "nuovo")); ok(f"annulla su un montaggio gia' partito: lo dice, e quello finisce | {v['testo']}", v["stato"] == "rifiutata" and "già partita" in v["testo"] and voce(m)["stato"] == "fatto"); modo()

    # programma l'uscita, dalla richiesta a YouTube
    def uscita(data, ogg="privato", **k):
        return metti(coda, {"azione": "programma", "oggetto": ogg, "quando": time.time(), "guardato": False, "data": data} | k)
    st_ = lambda: json.loads((A / "canale_vero.json").read_text())[SUO]
    prima_p = (u / "privato/caricato.json").read_text(); fuori(); modo()
    import hashlib as h_
    (u / "privato/caricato.json").write_text(json.dumps({"id": SUO, "stato": "private", "fatti": ["miniatura", "sottotitoli"], "impronta": h_.sha256((u / "privato/video.mp4").read_bytes() + (u / "privato/scheda.json").read_bytes()).hexdigest()}))
    v = voce(uscita("2099-01-01T10:00:00Z")); ok(f"programma: {v['stato']} {v['testo']}", v["stato"] == "fatto" and st_()["publishAt"] == "2099-01-01T10:00:00Z" and vero(SUO) == "private" and comune.programmati().get(SUO) == "2099-01-01T10:00:00Z")
    ok("programmato: non si elimina", "data di uscita" in (comune.blocco("elimina", comune.elementi()["privato"]) or ""))
    v = voce(uscita("")); ok(f"annulla la programmazione: {v['stato']} {v['testo']}", v["stato"] == "fatto" and "publishAt" not in st_() and vero(SUO) == "private" and SUO not in comune.programmati())
    r_ = [voce(uscita(x)) for x in ("domani", "2099-01-01", 5)]; r_.append(voce(uscita("", azione="pubblica"))); ok(f"richieste storte: {[x['testo'] for x in r_]}", all(x["stato"] == "rifiutata" for x in r_) and "publishAt" not in st_() and vero(SUO) == "private")
    v = voce(uscita("2099-01-01T10:00:00Z", "pubblico")); ok(f"su un video pubblico: no | {v['testo']}", v["stato"] == "rifiutata" and vero() == "public")
    (A / "modo").write_text("quota"); v = voce(uscita("2099-01-01T10:00:00Z")); (A / "modo").write_text(""); ok(f"punti finiti: detto {v['stato']} {v['testo']}", v["stato"] == "errore" and "publishAt" not in st_())
    (u / "privato/caricato.json").write_text(prima_p)

    # sostituisci, dalla richiesta a YouTube: progetto «privato» al posto di «pubblico»
    def cambio(modo_="cancella", vecchio=TUO, **k):
        (u / "privato/caricato.json").write_text(json.dumps({"id": SUO, "stato": "private", "fatti": ["miniatura", "sottotitoli"], "impronta": IMP}))
        return metti(coda, {"azione": "sostituisci", "oggetto": "privato", "quando": time.time(), "guardato": False, "vecchio": vecchio, "modo": modo_} | k)
    import hashlib
    IMP = hashlib.sha256((u / "privato/video.mp4").read_bytes() + (u / "privato/scheda.json").read_bytes()).hexdigest(); prima_ = (u / "privato/caricato.json").read_text(); canale_ = lambda: json.loads((A / "canale_vero.json").read_text())
    fuori(); modo(); v = voce(cambio()); ok(f"sostituisci e cancella: {v['stato']} {v['testo']} {v['righe'][-1:]}", v["stato"] == "fatto" and TUO not in canale_() and vero(SUO) == "public" and comune.elementi()["pubblico"]["stato"] == "sparito")
    fuori(); v = voce(cambio("privato")); ok(f"sostituisci e metti privato: {v['stato']} {v['testo']}", v["stato"] == "fatto" and vero() == "private" and vero(SUO) == "public")
    fuori(); (A / "modo").write_text("non_cancella"); v = voce(cambio()); (A / "modo").write_text(""); ok(f"YouTube non lo cancella: a meta', detto {v['testo']}", v["stato"] == "meta" and "c'è ancora" in v["testo"] and vero() == "public" and vero(SUO) == "public")
    fuori(); voce(cambio("privato")); (A / "modo").write_text("quota"); d_ = json.loads((u / "privato/caricato.json").read_text())["sostituisce"]
    (u / "privato/caricato.json").write_text(json.dumps({"id": SUO, "stato": "private", "fatti": ["miniatura", "sottotitoli"], "impronta": IMP, "sostituisce": d_})); c_ = canale_(); c_[SUO]["privacyStatus"] = "private"; c_[TUO]["privacyStatus"] = "public"; (A / "canale_vero.json").write_text(json.dumps(c_))
    v = voce(metti(coda, {"azione": "sostituisci", "oggetto": "privato", "quando": time.time(), "guardato": False, "vecchio": TUO, "modo": "cancella"})); (A / "modo").write_text("")
    ok(f"il segno di una volta prima non vale per questa: {v['stato']} {v['testo']}", v["stato"] == "errore" and "Sostituito" not in v["testo"] and vero() == "public")
    fuori(); (A / "modo").write_text("quota"); v = voce(cambio()); (A / "modo").write_text(""); ok(f"punti finiti: il vecchio resta | {v['stato']} {v['testo']}", v["stato"] == "errore" and "non è stato toccato" in v["testo"] and vero() == "public" and vero(SUO) == "private")
    fuori(); r_ = [voce(cambio(**k)) for k in ({"vecchio": SUO}, {"vecchio": "corto"}, {"modo_": "tutto"}, {"azione": "pubblica"}, {"vecchio": "ZZZZZZZZZZ9"})]; ok(f"richieste storte: rifiutate {[x['testo'] for x in r_]}", all(x["stato"] == "rifiutata" for x in r_) and vero() == "public" and vero(SUO) == "private")
    fuori(); f_ = esiti / "cancellati.json"; f_.write_text(json.dumps({"video": {f"AAAAAAAAA{n_}Z": time.time() for n_ in range(3)}})); v = voce(cambio()); w = voce(cambio("privato")); ok(f"tre cancellati oggi: il quarto no, privato si' | {v['testo']}", v["stato"] == "rifiutata" and "al massimo 3" in v["testo"] and w["stato"] == "fatto" and vero() == "private")
    fuori(); f_.unlink(missing_ok=True); (A / "modo").write_text("quota"); v = voce(cambio()); (A / "modo").write_text(""); ok(f"no sicuro: non conta fra le tre {v['stato']}", v["stato"] == "errore" and json.loads(f_.read_text())["video"] == {})
    fuori(); f_.write_text("{rotto"); v = voce(cambio()); f_.unlink(); ok("tetto illeggibile: non si cancella", v["stato"] == "rifiutata" and vero() == "public")
    (u / "privato/caricato.json").write_text(prima_)

    # TikTok: l'invio e' un lavoro lungo come gli altri. Non ferma chi toglie, non si mischia, e annullarlo passa davanti a tutti
    fuori(); modo(); b = buffer_finto.Buffer(); film = prove_tiktok.filmato("/tmp/c.mp4"); [buffer_finto.nucleo(A, b.base, x) for x in ("tiktok.py", "tiktok_copia.py")]
    corti = [f"corto{k}" for k in range(1, 7)]; [prove_tiktok.corto(t, x, 30 + k, film) for k, x in enumerate(corti)]
    for x in corti:
        f = u / x / "caricato.json"; f.write_text(json.dumps(json.loads(f.read_text()) | {"stato": "public"}))
    fatti = lambda x: json.loads((u / "tiktok_fatti.json").read_text()).get(x, {}) if (u / "tiktok_fatti.json").exists() else {}
    r = voce(chiedi("tiktok", "corto1", canale="can_1")); ok(f"TikTok non collegato: no, e niente va fuori | {r['testo']}", r["stato"] in ("rifiutata", "errore") and not b.arrivi)
    r = voce(metti(coda / "ai", {"azione": "aggiungi", "quando": time.time(), "dati": {"servizio": "buffer", "nome": "TikTok", "tipo": "gratuita", "busta": __import__("busta").sigilla(json.loads((esiti / "collegamenti.json").read_text())["pubblica"], buffer_finto.CHIAVE, "buffer")}}), f="ai.json")
    ok(f"collegato | {r['testo']}", r["stato"] == "fatto" and aspetta(lambda: json.loads((esiti / "collegamenti.json").read_text())["tiktok"]["canali"]))
    b.nasce["status"] = "scheduled"; domani = prove_tiktok.ORA(2 * 86400)
    s_ = scrivo(); voce(s_, False, f="ai.json"); w = voce(chiedi("tiktok", "corto1", canale="can_1")); a = voce(s_, False, f="ai.json")["stato"]
    ok(f"TikTok durante un testo AI: non aspetta {w['stato']} {w['testo']} {a}", w["stato"] == "fatto" and a == "in_corso" and voce(s_, f="ai.json")["stato"] == "fatto")
    m = monto(); voce(m, False); w = chiedi("tiktok", "corto2", canale="can_1"); w, m = voce(w, secondi=90), voce(m); modo()
    ok(f"TikTok col montatore al lavoro: aspetta, poi passa {m['stato']} {w['stato']} {w['testo']}", m["stato"] == w["stato"] == "fatto" and w["inizio"] >= m["fine"])
    for chi, (y, g, tg) in CHI.items():                  # Buffer lento a prendere il file: chi toglie un altro video non aspetta
        fuori(); x = {"via": "corto3", "privato": "corto4", "togli": "corto5"}[chi]; b.prima_dei_byte = lambda: time.sleep(6); l = chiedi("tiktok", x, canale="can_1"); aspetta(lambda: fatti(x).get("stato") == "carico")
        a = time.time(); v = voce(chiedi(chi, "pubblico")); a = time.time() - a; meta, w = voce(l, False)["stato"], voce(l)
        ok(f"{chi} durante un invio a TikTok: {a:.1f} s, {v['stato']} | quello: {meta}, poi {w['stato']} {w['testo']}", v["stato"] == "fatto" and meta == "in_corso" and w["stato"] == "fatto" and a < 8 and [vero()] == y and post() == g and [x_ for x_, _ in chieste] == tg)
    for nome, (parti, f, bene) in LUNGHI.items():        # in coda da Buffer: si toglie subito, qualunque cosa giri
        fuori(); f_ = u / "tiktok_fatti.json"; p = b.createPost({"input": {"assets": [{"video": {"id": next(iter(b.asset))}}], "channelId": "can_1", "mode": "customScheduled", "dueAt": domani}})["r"]["post"]
        d = json.loads(f_.read_text()); d["corto6"] = d["corto1"] | {"stato": "programmato", "post": p["id"], "quando": domani}; f_.write_text(json.dumps(d))
        l = parti(); voce(l, False, f=f); time.sleep(.5); a = time.time(); v = voce(chiedi("tiktok_annulla", "corto6")); a = time.time() - a; meta, w = voce(l, False, f=f)["stato"], voce(l, f=f); C.yt(t, modo=""); modo()
        ok(f"tiktok_annulla durante {nome}: {a:.1f} s, {v['stato']} {v['testo']} | quello: {meta}, poi {w['stato']}", v["stato"] == "fatto" and meta == "in_corso" and w["stato"] == bene and a < 8 and p not in b.post and fatti("corto6")["stato"] == "annullato")
    ok(f"a Buffer: un post per video, e solo richieste giuste {b.creati}", b.creati == 5 and not [x for x in b.arrivi if x[0] == "sbagliata"])
    fuori()

    # il montatore muore a meta' mentre si toglie: il video si toglie, il montaggio si puo' rifare
    fuori(); m = monto(); voce(m, False); time.sleep(1); mo.kill(); mo.wait(); v = voce(chiedi("via", "pubblico")); ok(f"montatore morto a meta': via passa {v['testo']}", v["stato"] == "fatto" and vero() == "private")
    mo = subprocess.Popen([sys.executable, "/pannello/montatore.py"], stdout=log, stderr=log, env=os.environ | {"ERRORI_LOG": f"{t}/coda/montaggio/errori.log"}); v = voce(m, secondi=90); modo(); w = voce(chiedi("monta", "nuovo")); ok(f"quel montaggio finisce in errore, e si rifa' | {v['testo']}", v["stato"] == "errore" and w["stato"] == "fatto")
    # due comandi che toglierebbero o cambierebbero lo stesso video non girano mai insieme
    aperti, troppi = {}, []
    for _, che, a in giri():
        if a[:1] and a[0] in ("privato", "pubblica"):
            aperti[a[0]] = aperti.get(a[0], 0) + (1 if che == "parte" else -1); sum(aperti.values()) > 1 and troppi.append(a)
    ok(f"mai due comandi brevi di YouTube insieme {troppi[:3]}", not troppi and any(a[:1] == ["privato"] for *_, a in giri()))
    ok("operaio e montatore ancora vivi, nessun errore nel registro", op.poll() is None and mo.poll() is None and not (righe := [r for r in (t / "op.log").read_text("utf-8", "replace").splitlines() if re.search("Traceback|errore dell'operaio|errore nelle anteprime|errore della corsia", r)]) or print(righe[:5]))
    op.kill(); mo.kill(); P.esito()


def dal_pc():
    casa, sigla = QUI.parent, f"insieme_prova_{os.getpid()}"
    p = subprocess.run(["docker", "run", "--rm", "--name", sigla, "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000",
                        "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp", *(["-e", "TEMPI=1"] if os.environ.get("TEMPI") else []), "-v", f"{casa / 'pannello'}:/pannello:ro", "-v", f"{QUI}:/tests:ro", "-v", f"{casa / 'app'}:/app:ro",
                        "--entrypoint", "python", P.STUDIO, "/tests/collaudo_insieme.py", "insieme"], env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    sys.exit(p.returncode)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"insieme": insieme}.get(sys.argv[1] if len(sys.argv) > 1 else "", dal_pc)()
