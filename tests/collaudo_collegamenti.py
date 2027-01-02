"""Collegamenti, testi con l'AI e Account, dal PC:  python tests/collaudo_collegamenti.py  (circa un minuto; stesse immagini e stesse
variabili di collaudo_pannello.py: PAGINA, STUDIO, FOTO, PARTI). Cinque parti insieme, senza rete: i servizi sono tutti finti, in processo."""
import base64, http.client, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parent))
import buffer_finto, collaudo_pannello as P
from collaudo_pannello import PAGINA, PAROLA, STUDIO, TOTP, accesso, ambiente, codice, dati, esito, ok, parla

QUI = Path(__file__).resolve().parent
CH = {"gemini": "AIza" + "FintaGemini" * 3 + "g111", "openai": "sk-proj-" + "FintaOpenai" * 3 + "o222", "claude": "sk-ant-api03-" + "FintaClaude" * 3 + "c333",
      "grok": "xai-" + "FintaGrok" * 4 + "x444", "deepseek": "sk-" + "FintaDeep" * 4 + "d555", "telegram": "123456789:" + "FintoTelegram" * 3}
FILE_G, FILE_T = "AIza" + "DaFileGratis" * 3, "987654321:" + "DaFileTelegram" * 3
TRACCE = ("FintaGemini", "FintaOpenai", "FintaClaude", "FintaGrok", "FintaDeep", "FintoTelegram", "DaFileGratis", "DaFileTelegram")
PORTA = 8099
PIX = "12345678-" + "fa17c0de" * 3
TRACCE += ("fa17c0de", "bufferFinta", "Zq7Zq7")
SCENE = [{"detto": "parola " * 24, "forma": x, "scritta": f"Il cielo {i}", "testi": ["Uno", "Due"]} for i, x in enumerate(("titolo", "elenco", "titolo", "elenco"))]
FINE = {"detto": "Se ti è piaciuto metti mi piace e iscriviti al canale.", "forma": "titolo", "scritta": "Iscriviti al canale", "testi": ["Il cielo ti aspetta: lascia un mi piace"]}      # l'invito finale di serie
COPIONE = {"titolo": "Perche' il cielo e' blu", "descrizione": "La luce e l'aria.", "tag": ["cielo", "luce", "aria"], "scene": SCENE + [FINE]}
visti = []                                               # (servizio, metodo, strada, header, corpo) arrivati ai finti


class Finto(BaseHTTPRequestHandler):
    """Tutti i servizi. Una chiave che contiene «Rifiutata» prende 401; «lento» nell'argomento fa aspettare."""
    def log_message(self, *a):
        pass

    def fai(self, metodo):
        n = int(self.headers.get("Content-Length") or 0)
        c = json.loads(self.rfile.read(n)) if n else None
        s, _, strada = self.path[1:].partition("/")
        if s not in (*CH, "pixabay"):
            s, strada = "ollama", self.path[1:]
        visti.append((s, metodo, strada, dict(self.headers), c))
        tutto, codice_, m = json.dumps(c or {}, ensure_ascii=False), 200, "gemini-3.5-flash-lite"
        if "Rifiutata" in str(dict(self.headers)) + self.path:
            codice_, d = 401, {"error": {"message": "invalid key"}, "ok": False, "description": "Unauthorized"}
        elif metodo == "GET" or s == "telegram":
            d = {"pixabay": {"total": 1, "hits": [{"id": 1}]}, "gemini": {"models": [{"name": f"models/{m}", "supportedGenerationMethods": ["generateContent"]}]}, "ollama": {"models": [{"name": "qwen3.5:4b", "size": 3, "capabilities": ["completion"]}]},
                 "telegram": {"ok": True, "result": {"id": 1, "username": "finto_bot", "message_id": 55} if "/getMe" in strada or metodo == "POST" else {"title": "Canale di prova"} if "/getChat?" in strada else {"status": "administrator", "can_post_messages": True}}}.get(s) or {"data": [{"id": "gpt-6-luna"}, {"id": "gpt-ignoto"}], "is_available": True}
        else:
            if "LENTO" in tutto:
                time.sleep(7)
            if '"scene"' in tutto:
                x = COPIONE
            elif '"descrizione"' in tutto:
                x = {"titolo": "Titolo rifatto", "descrizione": "Descrizione rifatta.", "tag": ["uno", "due", "tre"]}
            else:
                x = {"testi": [{"n": i, "testo": f"Text {i}"} for i in range(1, 1 + max(map(int, re.findall(r'\\"n\\": ?(\d+)', tutto)), default=0))]}
            t = "rotto" if "ROTTO" in tutto else json.dumps(x)
            d = {"gemini": {"candidates": [{"content": {"parts": [{"text": t}]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 500}},
                 "ollama": {"message": {"content": t}, "done_reason": "stop", "prompt_eval_count": 1000, "eval_count": 500, "total_duration": 2_500_000_000}}.get(s) or {
                 "status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": t}]}], "usage": {"input_tokens": 1000, "output_tokens": 500}}
        b = json.dumps(d).encode()
        self.send_response(codice_); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self): self.fai("GET")
    def do_POST(self): self.fai("POST")


def servizi():
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORTA), Finto).serve_forever, daemon=True).start()


# app/ vera, ma con gli indirizzi dei servizi finti: l'operaio la lancia come la sua
FINTA_APP = {
    "ai.py": 'import sys; sys.path.insert(0, "/app"); import ai; ai.HOST = {s: "http://127.0.0.1:%d/" + s for s in ai.HOST}; sys.exit(ai.main(sys.argv[1:]))' % PORTA,
    "bozza.py": 'import sys; sys.path.insert(0, "/app"); import bozza; sys.exit(bozza.main())'}


def casa(t=None, **k):
    """Una copia completa in /tmp, con un operaio che parla solo coi finti."""
    t = t or Path(tempfile.mkdtemp())
    dati(t); accesso(t / "segreti_pannello/pannello.json", **k)
    (t / "segreti_collegamenti").mkdir(); (t / "app").mkdir(); (t / "conti").mkdir()
    for n, x in FINTA_APP.items():
        (t / "app" / n).write_text(x)
    (t / "segreti/telegram.env").write_text(f"TELEGRAM_TOKEN={FILE_T}\n")
    return t


def amb(t):
    return ambiente(t) | {"COLLEGAMENTI": f"{t}/segreti_collegamenti", "SEGRETI": f"{t}/segreti", "TG_FILE": f"{t}/segreti/telegram.env", "GEMINI_API_KEY": FILE_G, "OLLAMA_URL": f"http://127.0.0.1:{PORTA}", "CONTI": f"{t}/conti", "TG_CANALE": "@finto_canale"}


def chiaro(t):
    """Dove una chiave in chiaro non deve stare: tutto il disco, tranne telegram.env che e' suo."""
    r = []
    for f in t.rglob("*"):
        if f.is_file() and f.name != "telegram.env":
            for k in range(20):                          # sul disco di Windows un file appena riscritto per un attimo non c'e'
                try:
                    b = f.read_bytes().decode("utf-8", "replace"); break
                except FileNotFoundError:
                    b = ""; time.sleep(.05)
            r += [f"{f.relative_to(t)}: {x}" for x in TRACCE if x in b]
    return r


# ------------------------------------------------------------------ parte «motori»: voce, Telegram, tetto, salvataggio
def motori():
    t = casa(); os.environ.update(amb(t)); os.environ |= {"GEMINI_API_KEY_PAGAMENTO": "pagaDiEnv", "GEMINI_TETTO_GIORNO": "0.50"}
    sys.path.insert(0, "/app")
    import bozza, chiavi, conti_ai, credito, progetto, tg, voce
    import contextlib, io
    sys.path.insert(0, "/pannello")
    import busta
    # la copia che sta nella pagina e' la stessa
    a = Path("/app/chiavi.py").read_text("utf-8"); b = Path("/pannello/busta.py").read_text("utf-8")
    pezzo = lambda x, da, fino: re.search(rf"(?s){da}.*?{fino}", x)[0]
    ok("busta della pagina = blocco web di chiavi.py", pezzo(a, "# --- web: inizio", "# --- web: fine ---") == pezzo(b, "# --- web: inizio", "# --- web: fine ---"))
    ok("prefissi: stesse risposte", all(busta.riconosci(x) == chiavi.riconosci(x) for x in [*CH.values(), "boh", "AQ.abc", "sk-x", ""]) and "openai" in busta.riconosci(CH["openai"]) and "claude" in busta.riconosci(CH["claude"]))

    pub = chiavi.pubblica()
    metti = lambda s, k=None, **x: chiavi.aggiungi(s, x.pop("nome", f"Mia {s}"), x.pop("tipo", "gratuita"), busta.sigilla(pub, k or CH[s], s), **x)
    # senza pagina: tutto come prima
    ok("Telegram: senza archivio vale telegram.env", tg.token() == FILE_T)
    ok("voce: senza archivio vale .env", voce.da_ambiente(os.environ) == [FILE_G, "pagaDiEnv"])
    metti("gemini"); p1 = metti("gemini", "AIzaPagaUno" + "x" * 30, nome="Uno", tipo="pagamento", tetto_giorno=.1, tetto_mese=.15, voce=True)
    metti("gemini", "AIzaPagaDue" + "x" * 30, nome="Due", tipo="pagamento", voce=True)
    metti("gemini", "AIzaPagaTre" + "x" * 30, nome="Tre", tipo="pagamento")
    metti("telegram")
    k = voce.da_ambiente(os.environ)
    ok("voce: prima tutte le gratuite, poi a pagamento; una messa solo per i testi no", k == [FILE_G, CH["gemini"], "pagaDiEnv", "AIzaPagaUno" + "x" * 30, "AIzaPagaDue" + "x" * 30])
    ok("voce: tetti della pagina; senza nessun tetto vale quello di serie", credito.LIMITI == {"AIzaPagaUno" + "x" * 30: (.1, .15), "AIzaPagaDue" + "x" * 30: (.5, 5.0)} and credito.PAGA == set(k[2:]))
    ok("voce: la stessa chiave in .env e nella pagina conta una volta", voce.da_ambiente(os.environ | {"GEMINI_API_KEY": CH["gemini"]}).count(CH["gemini"]) == 1)
    ok("Telegram: vale il bot della pagina", tg.token() == CH["telegram"])
    r = subprocess.run([sys.executable, "/app/voce.py", "--credito"], capture_output=True, text=True)
    ok("voce --credito gira e non mostra chiavi", r.returncode == 0 and "A PAGAMENTO" in r.stdout and not any(x in r.stdout + r.stderr for x in (*TRACCE, "PagaUno", "pagaDiEnv")))
    # il tetto e' uno solo per voce e testi
    uno = "AIzaPagaUno" + "x" * 30
    v = chiavi.voce(p1[0]["id"])
    a = credito.prenota(uno, 100, 2500)                      # 0,045 dollari di voce (prezzo dal 2027, il doppio del 2026)
    ok("tetto: la voce parte", bool(a))
    m = "gemini-3.5-flash-lite"
    costo = conti_ai.dollari("gemini", m, 0, 1_000_000)
    n = int(.04 / costo * 1e6)
    q = conti_ai.prenota(v, m, "copione", 0, n)
    ok("tetto: anche i testi, finche' ci stanno", bool(q))
    ok("tetto: 0,045 di voce piu' 0,04 di testi: altra voce da 0,045 no", credito.prenota(uno, 100, 2500) is None)
    ok("tetto: 0,009 di voce si'", bool(credito.prenota(uno, 0, 500)))
    ok("tetto: una chiave non consuma quello di un'altra", bool(credito.prenota("AIzaPagaDue" + "x" * 30, 100, 5000)) and bool(credito.prenota("pagaDiEnv", 100, 5000)))
    vera = conti_ai._righe
    conti_ai._righe = lambda *a: (_ for _ in ()).throw(OSError())
    ok("tetto: registro dei testi illeggibile, la voce a pagamento non parte", credito.prenota("pagaDiEnv", 1, 1) is None)
    conti_ai._righe = vera
    # archivio rotto: si va avanti coi file
    f = t / "segreti_collegamenti/operaio.chiave"; buona = f.read_text(); f.write_text("rotta")
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        x = voce.da_ambiente(os.environ), tg.token()
    ok("archivio rotto: valgono .env e telegram.env, e lo si dice", x == ([FILE_G, "pagaDiEnv"], FILE_T) and b.getvalue().count("ATTENZIONE") >= 2 and not any(y in b.getvalue() for y in TRACCE))
    f.write_text(buona)
    r = subprocess.run([sys.executable, "/app/tg.py"], capture_output=True, text=True, env=os.environ | {"SEGRETI": "/nulla", "COLLEGAMENTI": "/nulla"})
    ok("tg.py senza niente: nessuna traccia di programma", "Traceback" not in r.stderr)

    # il salvataggio
    V = {"titolo": "Il cielo", "descrizione": "Riga.", "tag": ["a"], "lingua": "it", "formato": "short", "scene": [{"tipo": "titolo", "titolo": "Cielo", "sotto": "", "voce": "Ciao a tutti."}, {"tipo": "elenco", "titolo": "Due", "punti": ["Uno", "Due"], "voce": "Uno e due."}]}

    def salva(n, v=V, **k):
        r = subprocess.run([sys.executable, "/app/bozza.py"], input=json.dumps({"nome": n, "video": v} | k), capture_output=True, text=True)
        ok(f"bozza {n[:20]}: codice e JSON d'accordo", (d := json.loads(r.stdout))["ok"] is (r.returncode == 0) and not r.stderr)
        return d
    leggi = lambda n: json.loads((t / "progetti" / n / "video.json").read_text("utf-8"))
    ok("progetto nuovo", salva("cielo")["ok"] and leggi("cielo")["scene"][0]["voce"] == "Ciao a tutti." and progetto.leggi("cielo")[1]["titolo"] == "Il cielo")
    r = salva("cielo", V | {"titolo": "Altro"})
    ok("sopra uno esistente: no", r["tipo"] == "esiste" and leggi("cielo")["titolo"] == "Il cielo")
    r = salva("cielo", V | {"titolo": "Altro"}, base="cielo", sopra=True)
    vecchie = list((t / "progetti/cielo").glob("video.json.prima_*"))
    ok("sopra con conferma: resta la copia", r["ok"] and leggi("cielo")["titolo"] == "Altro" and len(vecchie) == 1 and json.loads(vecchie[0].read_text("utf-8"))["titolo"] == "Il cielo")
    from datetime import datetime; from zoneinfo import ZoneInfo
    a = datetime.strptime(vecchie[0].name.split("prima_")[1], "%Y%m%d_%H%M%S").replace(tzinfo=ZoneInfo("Europe/Rome")); ok(f"la copia ha l'ora di casa {vecchie[0].name}", abs(time.time() - a.timestamp()) < 120)
    ok("gia' su YouTube: mai", salva("privato", sopra=True)["tipo"] == "youtube")
    for n, v, k in (("../fuori", V, {}), ("A", V, {}), ("n1", V | {"musica": "/etc/passwd"}, {}), ("n2", V | {"scene": [{"tipo": "clip", "scritta": "x", "voce": ""}]}, {}), ("n3", V | {"scene": [V["scene"][0] | {"figura": "/etc/passwd"}]}, {}),
                    ("n4", V | {"titolo": "x" * 500}, {}), ("n5", V, {"base": "../segreti"}), ("n6", V, {"base": "nuovo"}), ("n7", None, {}), ("n8", V, {"altro": 1})):
        ok(f"bozza {n}: rifiutata", not salva(n, v, **k)["ok"] and not (t / "progetti" / n).exists())
    d = leggi("cielo") | {"musica": "m.mp3"}; d["scene"][1]["quando"] = ["Uno", "due"]
    (t / "progetti/suoi").mkdir(); (t / "progetti/suoi/video.json").write_text(json.dumps(d))
    ok("progetto con file suoi in un'altra cartella: no", salva("suoi_en", base="suoi")["tipo"] == "file")
    r = salva("suoi", V | {"scene": [V["scene"][0], V["scene"][1] | {"voce": "Prima tutto, poi niente."}]}, base="suoi", sopra=True)
    ok("musica tenuta, tempi vecchi tolti e detto", r["ok"] and leggi("suoi")["musica"] == "m.mp3" and "quando" not in leggi("suoi")["scene"][1] and any("a tempo" in x for x in r["avvisi"]))
    # la casella «Invito finale»
    dice = lambda cosa, v, visto="": ok(cosa if v else f"{cosa} | {visto}", v)
    voci_ = lambda n: [s.get("voce") for s in leggi(n)["scene"]]
    prime, FISSA = [s["voce"] for s in V["scene"]], "Se il video «Il cielo» ti è piaciuto, iscriviti al canale e metti mi piace."
    con = lambda *z, **k: V | {"scene": [V["scene"][0] | {"cerca": "blue sky", "cerca_it": "cielo"}, V["scene"][1], *z]} | k
    r = salva("inv", con(), invito=True); u = leggi("inv")["scene"][-1]
    dice("casella accesa e invito che manca: una scena in fondo, le altre uguali, e lo dice", voci_("inv") == [*prime, FISSA] and u == {"tipo": "titolo", "titolo": "Iscriviti e metti mi piace", "sotto": "Ti è piaciuto «Il cielo»?", "voce": FISSA, "cerca": "blue sky", "cerca_it": "cielo"} and "invito" not in leggi("inv") and any("scena 3" in y and FISSA in y for y in r["avvisi"]) and progetto.leggi("inv"), (r, u))
    r = salva("inv", leggi("inv"), base="inv", sopra=True, invito=True); dice("salvato di nuovo: mai doppio, e lo dice", voci_("inv") == [*prime, FISSA] and any("c'era già" in y for y in r["avvisi"]), r)
    r = salva("inv", leggi("inv"), base="inv", sopra=True, invito=False); dice("casella spenta: la scena dell'invito va via, si ricorda, e lo dice", voci_("inv") == prime and leggi("inv")["invito"] is False and any("ho tolto" in y for y in r["avvisi"]) and progetto.leggi("inv"), r)
    b_ = {k: y for k, y in leggi("inv").items() if k != "invito"}
    r = salva("inv", b_, base="inv", sopra=True, invito=False); dice("spenta e gia' senza: niente da dire", voci_("inv") == prime and not any("nvito" in y for y in r["avvisi"]), r)
    r = salva("inv", b_, base="inv", sopra=True); dice("senza la casella (pagina aperta da prima): non si tocca niente", voci_("inv") == prime and leggi("inv")["invito"] is False)
    r = salva("inv", b_, base="inv", sopra=True, invito=True); dice("riaccesa: torna", voci_("inv") == [*prime, FISSA] and "invito" not in leggi("inv"))
    r = salva("moka", {"formato": "short", "lingua": "it", "titolo": "Come pulire la moka", "tag": ["moka"], "scene": [{"tipo": "titolo", "titolo": "Il filtro della moka", "voce": "Sciacqua il filtro.", "cerca": "moka pot", "cerca_it": "moka"}, {"tipo": "titolo", "titolo": "Asciuga", "voce": "Asciuga bene.", "cerca": "kitchen towel", "cerca_it": "canovaccio"}]}, invito=True); u = leggi("moka")["scene"][-1]
    dice("invito del video che si salva: il suo titolo, e l'immagine della scena piu' attinente", "«Come pulire la moka»" in u["voce"] and "«Come pulire la moka»" in u["sotto"] and (u["cerca"], u["cerca_it"]) == ("moka pot", "moka") and any("Continua a correggere" in y for y in r["avvisi"]), u)
    r = salva("meta", con({"tipo": "titolo", "titolo": "Ciao", "voce": "Iscriviti al canale."}), invito=True); dice("scritto a mano a meta': resta il suo, e dice cosa manca", voci_("meta")[-1] == "Iscriviti al canale." and any("se vuoi anche il mi piace" in y for y in r["avvisi"]), r)
    mano = {"tipo": "titolo", "titolo": "Ciao", "voce": "Lasciate un bel like e iscrivetevi, ci vediamo domenica."}
    r = salva("mano", con(mano), invito=True); dice("invito scritto a mano: resta il suo", voci_("mano") == [*prime, mano["voce"]], r)
    r = salva("mano2", con(mano, V["scene"][0]), invito=True); dice("scritto a mano nella penultima: non se ne aggiunge uno accanto", len(voci_("mano2")) == 4, r)
    r = salva("misto", con(mano | {"voce": "Iscriviti al canale. " + "parola " * 40}), invito=False); dice("spenta, ma l'ultima scena dice anche altro: resta, e lo dice", len(voci_("misto")) == 3 and any("scena 3 si invita ancora" in y for y in r["avvisi"]), r)
    lava = {"tipo": "titolo", "titolo": "Lava la moka", "voce": "Ricorda di lavare bene la moka con acqua calda. Iscriviti al canale."}
    for n_, z in (("lava", lava), ("elenco", {"tipo": "elenco", "titolo": "Riassunto", "punti": ["Acqua fresca", "Fuoco basso", "Iscriviti"], "voce": "Acqua fresca, fuoco basso, e iscriviti al canale."})):
        r = salva(n_, con(z), invito=False); dice(f"spenta, {n_}: nessuna frase persa, e non dice di aver tolto", voci_(n_) == [*prime, z["voce"]] and not any("ho tolto" in y for y in r["avvisi"]) and any("scena 3 si invita ancora" in y for y in r["avvisi"]), r)
    for n_, z in enumerate(("Metti il pollice sul filo e tira.", "Premi il pollice sulla pasta per vedere se è pronta.", "Lascia il pollice fermo sul manico.")):
        r = salva(f"dito{n_}", con({"tipo": "titolo", "titolo": "Ecco", "voce": z}), invito=False); dice(f"spenta, non e' un invito: {z}", voci_(f"dito{n_}") == [*prime, z] and not r["avvisi"], r)
    r = salva("tolto", con({"tipo": "titolo", "titolo": "Iscriviti e metti mi piace", "voce": FISSA}), invito=False); dice("spenta, solo l'invito: va via, e il testo tolto si legge", voci_("tolto") == prime and any(FISSA in y for y in r["avvisi"]), r)
    for n_, z in enumerate(("Un like e un'iscrizione mi aiutano tantissimo!", "Ricordati l'iscrizione al canale e il like.", "Mi raccomando: like e iscrizione.", "Ci farebbe piacere un tuo mi piace e la tua iscrizione.", "L'iscrizione è gratuita e un mi piace aiuta il canale.")):
        r = salva(f"nomi{n_}", con({"tipo": "titolo", "titolo": "Ciao", "voce": z}), invito=True); dice(f"a mano, detto coi nomi, mai doppio: {z}", voci_(f"nomi{n_}") == [*prime, z] and "Chiede solo" not in r["avvisi"][0], r)
    salva("tit", con(), invito=True); v_ = leggi("tit") | {"titolo": "Il mare"}; r = salva("tit", v_, base="tit", sopra=True, invito=True); u = leggi("tit")["scene"][-1]
    dice("titolo cambiato dopo: l'invito del programma cita quello nuovo, a voce e a schermo, e lo dice", u["voce"] == FISSA.replace("Il cielo", "Il mare") and u["sotto"] == "Ti è piaciuto «Il mare»?" and any("l'ho aggiornato" in y and "Il mare" in y for y in r["avvisi"]), (r, u))
    r = salva("tit2", v_, invito=True); dice("lo stesso in un foglio nuovo, mai salvato prima", "«Il mare»" in voci_("tit2")[-1] and any("l'ho aggiornato" in y for y in r["avvisi"]), r)
    suo = {"tipo": "titolo", "titolo": "Ciao", "voce": "Ti è piaciuto «Il cielo»? Allora iscriviti e metti mi piace, dai."}
    r = salva("tit3", con(suo, titolo="Il mare"), invito=True); dice("testo scritto da una persona col titolo vecchio: resta, e avvisa", voci_("tit3")[-1] == suo["voce"] and any("nomina «Il cielo»" in y for y in r["avvisi"]), r)
    r = salva("sposta", con({"tipo": "titolo", "titolo": "Iscriviti", "voce": FISSA}, {"tipo": "titolo", "titolo": "Dopo", "voce": "Una scena in più scritta dopo."}), invito=True); dice("scena scritta dopo l'invito: l'invito torna in fondo, e lo dice", voci_("sposta") == [*prime, "Una scena in più scritta dopo.", FISSA] and any("spostato in fondo" in y for y in r["avvisi"]), r)
    r = salva("sposta", leggi("sposta") | {"scene": leggi("sposta")["scene"]}, base="sposta", sopra=True, invito=True); dice("risalvato: niente da spostare", not any("spostato" in y or "non è più in fondo" in y for y in r["avvisi"]), r)
    d = leggi("sposta"); d["scene"] = [*d["scene"][:2], d["scene"][3], d["scene"][2]]; (t / "progetti/sposta/video.json").write_text(json.dumps(d)); r = salva("sposta", d, base="sposta", sopra=True, invito=True); dice("progetto gia' salvato, con le immagini scelte per numero: non si sposta, si dice come fare", voci_("sposta")[2] == FISSA and any("scambia i testi delle scene 3 e 4" in y for y in r["avvisi"]), r)
    salva("inglese", con(lingua="en"), invito=True); dice("nella lingua del video", voci_("inglese")[-1] == "If you enjoyed the video “Il cielo”, subscribe to the channel and leave a like.")
    r = salva("ceco", con(lingua="cs"), invito=True); dice("lingua senza testo fisso: niente, e lo dice", voci_("ceco") == prime and any("In questa lingua" in y for y in r["avvisi"]), r)
    r = salva("senzavoce", V | {"scene": [y | {"voce": ""} for y in V["scene"]]}, invito=True); dice("scene mute: nessuna voce sopra, e lo dice", len(leggi("senzavoce")["scene"]) == 2 and any("non ha voce" in y for y in r["avvisi"]), r)
    lungo_ = lambda n: V | {"scene": [{"tipo": "titolo", "titolo": "A", "voce": "parola " * n}]}
    r = salva("tre", lungo_(425), invito=True); dice("Short quasi a tre minuti: invito corto", voci_("tre")[-1] == "Iscriviti e metti mi piace.", r)
    r = salva("tre2", lungo_(430), invito=True); dice("Short che con l'invito passa i tre minuti: non si salva, e dice cosa fare", not r["ok"] and "3 minuti" in r["errore"] and not (t / "progetti/tre2").exists() and salva("tre2", lungo_(430), invito=False)["ok"], r)
    d = {"formato": "short", "titolo": "P", "scene": [{"tipo": "titolo", "titolo": "A", "voce": "Testo.", "audio": "a.wav"}]}; (t / "progetti/podcast").mkdir(); (t / "progetti/podcast/video.json").write_text(json.dumps(d)); (t / "progetti/podcast/a.wav").write_bytes(b"x")
    r = salva("podcast", {"titolo": "P2", "formato": "short", "scene": [{"tipo": "titolo", "titolo": "A", "voce": "Testo."}]}, base="podcast", sopra=True, invito=True); dice("video con l'audio suo: niente scena in piu'", r["ok"] and len(voci_("podcast")) == 1 and not any("nvito" in y for y in r["avvisi"]), r)
    ok("nessuna chiave in chiaro su disco", not chiaro(t))
    esito()


# ------------------------------------------------------------------ parte «corsia»: operaio vero, ai.py vera, servizi finti
def corsia():
    t = casa(); os.environ.update(amb(t)); servizi()
    sys.path[:0] = ["/pannello", "/app"]
    import busta, chiavi, comune
    coda, esiti = t / "coda/richieste/ai", t / "coda/esiti"
    log = open(t / "operaio.log", "ab")
    acceso = lambda: subprocess.Popen([sys.executable, "/pannello/operaio.py"], stdout=log, stderr=subprocess.STDOUT, env=os.environ | {"ERRORI_LOG": f"{t}/coda/esiti/errori.log"})
    leggi = lambda f: json.loads(f.read_text("utf-8"))
    n = [0]

    def aspetta(f, tempo=20):
        fine = time.time() + tempo
        while time.time() < fine:
            try:
                if x := f():
                    return x
            except (OSError, ValueError, StopIteration, KeyError):
                pass
            time.sleep(.05)
        return None

    def chiedi(azione, dati_=None, grezzo=None, **k):
        n[0] += 1
        i = f"{time.time_ns():019d}-{n[0]:016x}"
        (coda / f"{i}.part").write_text(grezzo if grezzo is not None else json.dumps({"azione": azione, "quando": time.time(), "dati": dati_ or {}} | k)); (coda / f"{i}.part").rename(coda / f"{i}.json")
        return i
    voce = lambda i, finito=True, tempo=25: aspetta(lambda: next(v for v in leggi(esiti / "ai.json")["voci"] if v["id"] == i and (not finito or v["stato"] != "in_corso")), tempo) or {"stato": "MAI", "testo": "", "nuovo": None}
    quadro = lambda: leggi(esiti / "collegamenti.json")
    p = acceso()
    try:
        q = aspetta(lambda: quadro() if quadro()["conti"] else None)
        ok("quadro: pubblica, file e PC", bool(q) and q["pubblica"] and {(v["servizio"], v["origine"]) for v in q["collegamenti"]} >= {("gemini", "file"), ("telegram", "file")} and any(v["tipo"] == "locale" for v in q["collegamenti"]))
        pub = q["pubblica"]
        # richieste storte: rifiutate, niente parte
        prima = len(visti)
        storte = [chiedi("cancella"), chiedi("", grezzo="{rotto"), chiedi("", grezzo="[1]"), chiedi("prova", chi="../x"), chiedi("prova"), chiedi("scrivi", {"id": "ollama", "compito": "copione", "dati": {}, "chiave": "x"}), chiedi("prova", chi="ollama", altro=1),
                  chiedi("prova", chi="ollama", quando=time.time() - 9999), chiedi("salva", {"nome": "x", "percorso": "/etc"}), chiedi("", grezzo="x" * 500_000)]
        ok("richieste storte: errore, nessuna chiamata", all(voce(i)["stato"] == "errore" for i in storte) and len(visti) == prima)
        # collega
        i = chiedi("aggiungi", {"servizio": "openai", "nome": "Mia openai", "tipo": "pagamento", "busta": busta.sigilla(pub, CH["openai"], "openai"), "tetto_giorno": .5, "tetto_mese": 5.0})
        v = voce(i); ID = v.get("nuovo")
        ok(f"aggiungi {v['testo']}", v["stato"] == "fatto" and any(x["id"] == ID and x["ultime3"] == "222" for x in quadro()["collegamenti"]))
        ok("aggiungi: nessun file coi dati", not (esiti / f"ai/{i}.json").exists() and not (coda / f"{i}.json").exists())
        ok("busta non riportata in nessun esito", "busta" not in (esiti / "ai.json").read_text() + (esiti / "collegamenti.json").read_text())
        i = chiedi("aggiungi", {"servizio": "openai", "nome": "Guasta", "tipo": "pagamento", "busta": "AAAA"}); ok("busta rovinata: errore chiaro", voce(i)["stato"] == "errore" and voce(i)["testo"])
        tele = voce(chiedi("aggiungi", {"servizio": "telegram", "nome": "Bot", "tipo": "gratuita", "busta": busta.sigilla(pub, CH["telegram"], "telegram")}))["nuovo"]
        male = voce(chiedi("aggiungi", {"servizio": "claude", "nome": "Cattiva", "tipo": "pagamento", "busta": busta.sigilla(pub, CH["claude"] + "Rifiutata", "claude")}))["nuovo"]
        v = voce(chiedi("prova", chi=ID)); ok(f"prova buona {v['testo']}", v["stato"] == "fatto" and quadro()["modelli"].get(ID))
        ok("il servizio ha ricevuto la chiave giusta", any(x[0] == "openai" and x[3].get("Authorization") == f"Bearer {CH['openai']}" for x in visti))
        v = voce(chiedi("prova", chi=tele)); ok(f"prova bot {v['testo']}", v["stato"] == "fatto" and "finto_bot" in v["testo"] and "Canale di prova" in v["testo"] and quadro()["canale"] == "@finto_canale")
        v = voce(chiedi("prova", chi=male)); ok(f"prova cattiva {v['testo']}", v["stato"] == "errore" and v["testo"] and not any(x in v["testo"] for x in TRACCE))
        # TikTok, con Buffer: collegare, provare, scegliere il canale. Non si pubblica niente
        UNO, DUE = buffer_finto.CANALE, buffer_finto.CANALE | {"id": "can_2", "name": "secondo", "displayName": "Secondo <b>"}
        b = buffer_finto.Buffer(canali=(UNO, DUE, buffer_finto.ALTRO)); buffer_finto.nucleo(t / "app", b.base)
        f = t / "app/ai.py"; f.write_text(f"import os; os.environ.update(TIKTOK_BASE={b.base!r}, TIKTOK_CARICO={b.base + '/uploads'!r})\n" + f.read_text())
        tt, creati = lambda: quadro().get("tiktok"), lambda: [x for x in b.arrivi if x[0] in ("createPost", "apre", "deletePost")]
        ok("senza Buffer: il quadro non ne parla", tt() is None and "tiktok" not in quadro())
        v = voce(chiedi("canale_tiktok", {"canale": "can_1"})); ok(f"scegliere un canale senza Buffer: no | {v['testo']}", v["stato"] == "errore" and v["testo"])
        falsa = voce(chiedi("aggiungi", {"servizio": "buffer", "nome": "Sbagliata", "tipo": "gratuita", "busta": busta.sigilla(pub, "chiaveSbagliata" * 3, "buffer")}))["nuovo"]
        v = voce(chiedi("prova", chi=falsa)); ok(f"chiave di Buffer sbagliata: detto | {v['testo']}", v["stato"] == "errore" and "chiaveSbagliata" not in v["testo"] and "Buffer" in v["testo"] + str(tt()))
        ok(f"chiave rifiutata: si legge tutta, con gli accenti | {v['testo']}", "scaduta" in v["testo"] and "[tolto]" not in v["testo"] and "perché è" in v["testo"] and "c'è più" in v["testo"])
        voce(chiedi("scollega", chi=falsa)); ok("tolta la chiave, via anche il resto", tt() is None)
        v = voce(chiedi("aggiungi", {"servizio": "buffer", "nome": "TikTok", "tipo": "gratuita", "busta": busta.sigilla(pub, buffer_finto.CHIAVE, "buffer")})); B = v["nuovo"]
        ok(f"collegato: due canali TikTok, nessuno scelto {tt()}", v["stato"] == "fatto" and tt()["chiave"] == B and [(x["id"], x["scelto"]) for x in tt()["canali"]] == [("can_1", False), ("can_2", False)] and not tt()["guasto"])
        time.sleep(1.1); C = voce(chiedi("aggiungi", {"servizio": "buffer", "nome": "Altra", "tipo": "gratuita", "busta": busta.sigilla(pub, "altraChiave" * 4, "buffer")}))["nuovo"]
        ok(f"due chiavi: vale l'ultima, nel quadro come nell'invio {tt()}", tt()["chiave"] == C and tt()["guasto"] and not tt()["canali"]); voce(chiedi("scollega", chi=C)); ok("tolta l'ultima, torna quella di prima", tt()["chiave"] == B and len(tt()["canali"]) == 2)
        v = voce(chiedi("prova", chi=B)); ok(f"prova: i canali trovati | {v['testo']}", v["stato"] == "fatto" and "Prova" in v["testo"] and "Secondo" in v["testo"] and not creati())
        storte = [voce(chiedi("canale_tiktok", x)) for x in ({"canale": "yt_1"}, {"canale": "can_9"}, {"canale": "../x"}, {"canale": 5}, {}, {"canale": "can_1", "altro": 1})]
        ok(f"canale non suo, o richiesta storta: no {[x['testo'] for x in storte]}", all(x["stato"] == "errore" for x in storte) and not any(x["scelto"] for x in tt()["canali"]))
        v = voce(chiedi("canale_tiktok", {"canale": "can_2"})); ok(f"scelto | {v['testo']}", v["stato"] == "fatto" and [x["scelto"] for x in tt()["canali"]] == [False, True])
        b.canali = [UNO, buffer_finto.ALTRO]; v = voce(chiedi("prova", chi=B)); ok(f"il canale scelto non c'e' piu': non si passa da soli all'altro {tt()}", [(x["id"], x["scelto"], bool(x["intoppo"])) for x in tt()["canali"]] == [("can_1", False, False), ("can_2", True, True)] and v["stato"] == "errore")
        b.canali = [UNO | {"isDisconnected": True}]; voce(chiedi("canale_tiktok", {"canale": "can_1"})); voce(chiedi("prova", chi=B)); ok(f"canale scollegato da TikTok: detto {tt()['canali']}", tt()["canali"][0]["intoppo"])
        b.canali = [UNO, DUE]; voce(chiedi("prova", chi=B)); voce(chiedi("canale_tiktok", {"canale": "can_1"})); ok("e quando torna, torna", [(x["scelto"], x["intoppo"]) for x in tt()["canali"]][0] == (True, None))
        ok(f"a Buffer solo letture, e tutte giuste {creati()}", not creati() and not [x for x in b.arrivi if x[0] == "sbagliata"])
        ok("la chiave non e' in nessun esito", not any(x in y.read_text("utf-8") for x in TRACCE for y in esiti.glob("*.json")))
        # scrivi, coi conti
        D = {"argomento": "Il cielo", "formato": "short", "secondi": 40}
        i = chiedi("scrivi", {"id": ID, "compito": "copione", "dati": D}); v = voce(i); r = leggi(esiti / f"ai/{i}.json")
        c = next(x for x in quadro()["conti"]["chiavi"] if x["id"] == ID)
        ok(f"copione {v['testo']}", v["stato"] == "fatto" and r["risposta"]["risultato"]["video"]["titolo"] and c["oggi"]["richieste"] == 1 and c["oggi"]["token_uscita"] == 500 and c["oggi"]["spesa"] > 0 and c["oggi"]["resta"] < .5)
        # due corsie: mentre un testo aspetta, si collega e si prova
        i = chiedi("scrivi", {"id": "ollama", "compito": "copione", "dati": D | {"argomento": "LENTO"}}); voce(i, False)
        j = chiedi("prova", chi=tele); v = voce(j); w = voce(i, False); ok(f"mentre scrive, la prova passa {v['stato']} {v['testo']} {v['fine'] - v['inizio']:.1f} {w['stato']}", v["stato"] == "fatto" and w["stato"] == "in_corso")
        ok("poi il testo arriva, dal PC, gratis", voce(i)["stato"] == "fatto" and next(x for x in quadro()["conti"]["chiavi"] if x["id"] == "ollama")["oggi"]["spesa"] == 0)
        # tetto: niente passaggio da solo
        voce(chiedi("modifica", {"nome": "Mia openai", "tipo": "pagamento", "tetto_giorno": 0, "tetto_mese": 0}, chi=ID)); prima = len(visti)
        i = chiedi("scrivi", {"id": ID, "compito": "copione", "dati": D}); v = voce(i); r = leggi(esiti / f"ai/{i}.json")["risposta"]
        ok(f"tetto finito: fermo, nessuna altra chiave {v['testo'][:60]}", v["stato"] == "errore" and len(visti) == prima and r["alternative"])
        voce(chiedi("modifica", {"tipo": "pagamento", "tetto_giorno": 1, "tetto_mese": 1}, chi=ID))
        # salva
        V = {"titolo": "Il cielo", "descrizione": "", "tag": [], "lingua": "it", "formato": "short", "scene": [{"tipo": "titolo", "titolo": "Cielo", "sotto": "", "voce": "Ciao."}]}
        i = chiedi("salva", {"nome": "nato", "video": V, "base": None, "sopra": False}); ok("salva", voce(i)["stato"] == "fatto" and leggi(t / "progetti/nato/video.json")["titolo"] == "Il cielo")
        i = chiedi("salva", {"nome": "invitato", "video": V, "base": None, "sopra": False, "invito": True}); ok("salva con l'invito: arriva fino al file", voce(i)["stato"] == "fatto" and "iscriviti" in leggi(t / "progetti/invitato/video.json")["scene"][-1]["voce"])
        i = chiedi("salva", {"nome": "nato", "video": V, "base": None, "sopra": False}); ok("salva sopra: no", voce(i)["stato"] == "errore" and leggi(esiti / f"ai/{i}.json")["risposta"]["tipo"] == "esiste")
        # ucciso a meta': segnata interrotta, non riparte
        i = chiedi("scrivi", {"id": ID, "compito": "copione", "dati": D | {"argomento": "LENTO due"}}); voce(i, False); aspetta(lambda: any("LENTO due" in json.dumps(x[4]) for x in visti)); prima = len([x for x in visti if x[1] == "POST"])
        p.kill(); p.wait(); p = acceso(); v = voce(i); time.sleep(1.5)
        ok(f"ucciso a meta': interrotta, non rifatta {v['testo'][:40]}", v["stato"] == "errore" and "riavvio" in v["testo"] and len([x for x in visti if x[1] == "POST"]) == prima)
        aspetta(lambda: not any(b"/app/ai.py" in P._riga(x) for x in Path("/proc").iterdir() if x.name.isdigit()))      # la richiesta orfana, quando finisce, corregge la spesa prenotata
        voce(chiedi("prova", chi=tele))                  # rilegge i conti: dopo il riavvio l'elenco mostrato e' quello di prima
        totale_ = quadro()["conti"]["totale"]["mese"]["spesa"]
        ok("registri delle spese in conti/, non dove scrive il montatore", (t / "conti/ai_uso.jsonl").is_file() and not (t / "uscite/ai_uso.jsonl").exists())
        i = chiedi("scollega", chi=ID); ok("togli", voce(i)["stato"] == "fatto" and not any(x["id"] == ID for x in quadro()["collegamenti"]) and (c := quadro()["conti"])["scollegate"]["mese"]["spesa"] > 0 and c["totale"]["mese"]["spesa"] == totale_ > 0)
        ok("quella del file non si toglie", voce(chiedi("scollega", chi=next(x["id"] for x in quadro()["collegamenti"] if x["origine"] == "file" and x["servizio"] == "gemini")))["stato"] == "errore")
        # la cartella della fila sta dove scrive la pagina: se diventa un collegamento, l'operaio non legge e non cancella altrove
        altrove = t / "altrove"; altrove.mkdir(); esca = altrove / f"{'1' * 19}-{'e' * 16}.json"; esca.write_text(json.dumps({"azione": "prova", "quando": time.time(), "dati": {}, "chi": tele}))
        coda.rename(t / "coda_vera"); coda.symlink_to(altrove); time.sleep(3)
        ok("fila sostituita da un collegamento: fuori non si tocca niente", esca.exists() and "e" * 16 not in (esiti / "ai.json").read_text())
        aspetta(lambda: coda.is_dir() and not coda.is_symlink(), 15); ok("e la fila si rimette da sola", coda.is_dir() and not coda.is_symlink() and voce(chiedi("prova", chi=tele))["stato"] == "fatto")
        # registro pieno: si pota, i file dei testi con lui
        ok("solo i dati ammessi negli esiti", all(set(x) >= {"id", "azione", "stato"} for x in leggi(esiti / "ai.json")["voci"]) and all(re.fullmatch(r"[\d]+-[\da-f]+\.json", x.name) for x in (esiti / "ai").iterdir()))
        p.terminate(); p.wait(15)
        (esiti / "ai.json").write_text("{rotto"); p = acceso(); ok("registro dei testi rotto: riparte lo stesso", voce(chiedi("prova", chi=tele))["stato"] == "fatto")
        log.flush()
        ok(f"nessuna chiave in chiaro su disco, registri compresi {chiaro(t)}", not chiaro(t))
        ok("nessun errore nel registro", not re.search("Traceback|errore della corsia|errore nei testi", (t / "operaio.log").read_text("utf-8")))
    finally:
        p.kill()
    esito()


# ------------------------------------------------------------------ la pagina in processo, per «pagine» e «account»
class Sito:
    def __init__(self, t):
        sys.path[:0] = ["/pannello", "/app"]
        os.environ.update(ambiente(t))
        import contextlib, io, uvicorn, avvisi, sicurezza, web
        self.t, self.web, self.schermo, self.n = t, web, io.StringIO(), 0
        with contextlib.redirect_stdout(self.schermo), contextlib.redirect_stderr(self.schermo):
            avvisi.prepara("pannello"); sicurezza.apri_registro()
        s = uvicorn.Server(uvicorn.Config(web.app, host="127.0.0.1", port=8000, server_header=False, date_header=False, access_log=False, log_config=None, log_level="warning", proxy_headers=False, ws="none", http=web.protocollo()))
        threading.Thread(target=s.run, daemon=True).start()
        while not s.started:
            time.sleep(.05)

    def libera(self):
        w = self.web
        for f in (w.anonimi, w.dentro, w.file_, w.tentativi, w.colpi, w.falliti, w.lento):
            f.d.clear()
        w.bloccati.clear(); w.accesso.ultimo = 0
        time.sleep(0 if time.time() % 30 < 28 else 2.1)

    def chiedi(self, via="/", modulo=None, b=None, ip=None, **h):
        self.n += 1
        c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=25)
        t_ = {"cf-connecting-ip": ip or f"198.51.100.{self.n % 240 + 1}"} | ({"Cookie": b} if b else {})
        if modulo is not None:
            t_ |= {"Content-Type": "application/x-www-form-urlencoded", "Origin": "http://localhost:8000"} | h
            modulo = modulo if isinstance(modulo, bytes) else urlencode(modulo).encode()
        c.request("GET" if modulo is None else "POST", via, modulo, t_)
        r = c.getresponse()
        x = r.status, {k.lower(): v for k, v in r.getheaders()}, r.read().decode("utf-8", "replace"), [v.split(";")[0] for k, v in r.getheaders() if k.lower() == "set-cookie"]
        c.close()
        if via == "/azione" and x[0] == 303 and x[1]["location"].startswith("/conferma/"):      # la domanda sta a un indirizzo suo
            return self.chiedi(x[1]["location"], b=b)
        return x

    def entra(self, parola=PAROLA, cifre=None, **k):
        self.libera()
        r = self.chiedi("/accesso", {"utente": "admin", "password": parola, "codice": codice() if cifre is None else cifre}, **k)
        b = next((x for x in r[3] if x.startswith("__Host-pannello=")), None)
        if not b:
            return None, None, r
        self.libera()                                    # il prossimo codice dello stesso mezzo minuto torna buono: la prova del riuso e' a parte
        return b, re.search(r'name="gettone" value="(\w+)"', self.chiedi("/", b=b)[2])[1], r


def testate(h):
    c = h.get("content-security-policy", "")
    return (h.get("x-content-type-options"), h.get("referrer-policy")) == ("nosniff", "same-origin") and "max-age" in h.get("strict-transport-security", "") and "camera=()" in h.get("permissions-policy", "") and "default-src 'none'" in c and "unsafe-inline" not in c


# ------------------------------------------------------------------ parte «pagine»
def pagine():
    t = casa()
    os.environ.update({"COLLEGAMENTI": str(t / "segreti_collegamenti"), "SEGRETI": str(t / "segreti")})
    s = Sito(t)
    import chiavi, comune
    pub, coda, esiti = chiavi.pubblica(), t / "coda/richieste/ai", t / "coda/esiti"
    conto = lambda i, **k: {"id": i, "nome": f"<b>{i}", "tipo": "gratuita", "guasta": None, "ultimo_uso": time.time(), "ultimo_errore": {"ts": time.time(), "tipo": "quota"}, "esaurita": False, "azzeramento": "2026-01-02T09:00:00+01:00", "oggi": {"richieste": 3, "token_entrata": 1200, "token_uscita": 3400, "spesa": .0123, "errori": 1, "stimate": 0, "senza_prezzo": 0, "secondi": 60, "tetto": .5, "resta": .4877},
                               "mese": {"richieste": 30, "token_entrata": 12000, "token_uscita": 34000, "spesa": 1.5, "errori": 1, "stimate": 2, "senza_prezzo": 1, "secondi": 600, "tetto": 5, "resta": 3.5}} | k
    voce = lambda i, s_, tipo, **k: {"id": i, "servizio": s_, "nome": f"<b>{s_}", "tipo": tipo, "ultime3": "222", "tetto_giorno": .5, "tetto_mese": 5, "origine": "pagina", "predefinita": False, "modificabile": True} | k
    VV = [voce("a" * 8, "openai", "pagamento", predefinita=True), voce("b" * 8, "gemini", "gratuita"), voce("c" * 8, "telegram", "gratuita"), voce("ollama", "locale", "locale", ultime3="", origine="ambiente", modificabile=False)]
    IDC = comune.IDCHIAVE
    ok("id di prova come quelli veri", all(IDC.fullmatch(v["id"]) for v in VV))
    q = {"ora": time.time(), "pubblica": pub, "collegamenti": VV, "guasto": None, "modelli": {"a" * 8: [{"id": "gpt-6-luna", "entrata": 1, "uscita": 2, "consigliato": True}, {"id": "x<y", "entrata": None, "uscita": None, "consigliato": False}]},
         "conti": {"chiavi": [conto(v["id"]) for v in VV], "prezzi_letti": "gennaio 2026", "scollegate": {p: {"richieste": 1, "voce": 1, "spesa": .02} for p in ("oggi", "mese")}, "totale": {"oggi": {"richieste": 10, "voce": 1, "spesa": .0569}, "mese": {"richieste": 91, "voce": 1, "spesa": 4.52}}, "massimi": {"giorno": 5, "mese": 20}}, "canale": "@finto_canale"}
    comune.scrivi_json(esiti / "collegamenti.json", q)
    fuori = s.chiedi("/")
    for via in ("/collegamenti", "/collegamenti/nuovo", "/scrivi", "/account", "/ai/x", "/scrivi/progetto/nuovo"):
        r = s.chiedi(via); ok(f"fuori {via}: stessa pagina di tutti", (r[0], r[2]) == (fuori[0], fuori[2]))
    for via in ("/collegamenti/aggiungi", "/collegamenti/azione", "/scrivi/copione", "/scrivi/foglio", "/account/togli"):
        r = s.chiedi(via, {"a": "b"}); ok(f"fuori POST {via}: stessa pagina", r[2] == fuori[2] and not coda.exists())
    b, g, _ = s.entra()
    A, G = "a" * 8, "b" * 8
    def spunte():
        s.libera(); x = s.chiedi("/collegamenti/nuovo", b=b)[2]
        return {k: (m := re.search('<em class="(gia[^"]*)">([^<]*)', y)) and m.groups() for k, y in re.findall(r'href="/collegamenti/nuovo/(\w+)"(.*?)</a>', x, re.S)}
    v = spunte(); ok("spunta solo sui servizi collegati", {k for k, y in v.items() if y} == {"openai", "gemini", "telegram", "locale"})
    ok("spunta: quante chiavi", tuple(v["gemini"]) == ("gia", "Già collegato: 1 chiave gratuita") and tuple(v["openai"]) == ("gia", "Già collegato: 1 a pagamento") and tuple(v["telegram"]) == ("gia", "Già collegato"))
    s.libera(); x = s.chiedi("/collegamenti", b=b)[2]; ok("immagini: senza quadro delle fonti non si dice se sono accese", 'id="immagini"' in x and "Spegni" not in x and "Accendi" not in x)
    q["fonti"] = {"commons": True, "openverse": False}; comune.scrivi_json(esiti / "collegamenti.json", q); s.libera(); x = s.chiedi("/collegamenti", b=b)[2]
    ok("immagini: accesa e spenta, ognuna col suo bottone", "Spegni Wikimedia Commons" in x and "Accendi Openverse" in x and "autore va citato" in x)
    s.libera(); x = s.chiedi("/collegamenti/nuovo", b=b)[2]; ok("immagini: tre servizi con chiave, Pexels con la nota", all(f'/collegamenti/nuovo/{k}"' in x for k in ("pixabay", "coverr", "pexels")) and "Chiavi nuove sospese da Pexels: solo se ne hai già una" in x)
    for k in ("pixabay", "coverr", "pexels"):
        s.libera(); r = s.chiedi(f"/collegamenti/nuovo/{k}", b=b); s.libera(); r2 = s.chiedi(f"/collegamenti/nuovo/{k}/chiave", b=b)
        ok(f"immagini: guida e casella di {k}", r[0] == r2[0] == 200 and testate(r[1]) and "tetto_giorno" not in r2[2] and "predefinita" not in r2[2])
    for m in ({"fonte": "pixabay", "accesa": "no"}, {"fonte": "../x", "accesa": "no"}, {"fonte": "commons", "accesa": "forse"}):
        s.libera(); ok(f"immagini: interruttore, richiesta storta {m}", s.chiedi("/collegamenti/fonte", {"gettone": g, **m}, b=b)[0] == 404 and not list(coda.glob("*")))
    s.libera(); ok("immagini: interruttore senza gettone: no", s.chiedi("/collegamenti/fonte", {"fonte": "commons", "accesa": "no"}, b=b)[0] in (400, 403) and not list(coda.glob("*")))
    del q["fonti"]
    q["conti"]["chiavi"][0]["guasta"] = "chiave"; comune.scrivi_json(esiti / "collegamenti.json", q)
    ok("chiave rotta: niente spunta, lo dice", tuple(spunte()["openai"]) == ("gia rotta", "Collegato, ma non funziona")); q["conti"]["chiavi"][0]["guasta"] = None; comune.scrivi_json(esiti / "collegamenti.json", q)
    c0 = q["conti"]["chiavi"][0]
    q["collegamenti"].append(voce("d" * 8, "openai", "pagamento")); q["conti"]["chiavi"].append(conto("d" * 8))
    c1 = q["conti"]["chiavi"][-1]
    for g0, g1, atteso in (("credito", "credito", ("gia rotta", "Collegato, credito esaurito")), ("credito", "chiave", ("gia rotta", "Collegato, ma non funziona")),
                           ("credito", None, ("gia", "Già collegato: 2 a pagamento, 1 con credito esaurito")), ("chiave", None, ("gia", "Già collegato: 2 a pagamento, 1 non funziona"))):
        c0["guasta"], c1["guasta"] = g0, g1; comune.scrivi_json(esiti / "collegamenti.json", q)
        v = tuple(spunte()["openai"]); ok(f"credito esaurito, non rotta: {g0}, {g1}", v == atteso)
    c0["guasta"] = None; q["collegamenti"].pop(); q["conti"]["chiavi"].pop(); comune.scrivi_json(esiti / "collegamenti.json", q)
    for via in ("/collegamenti", "/collegamenti/nuovo", *(f"/collegamenti/nuovo/{x}" for x in (*CH, "locale")), *(f"/collegamenti/nuovo/{x}/chiave" for x in CH), *(f"/collegamenti/{v['id']}" for v in VV), "/scrivi", "/scrivi/progetto/pronto", "/account", "/aiuto", "/numeri"):
        s.libera(); r = s.chiedi(via, b=b)
        atteso = 409 if "pronto" in via else 200         # nella copia finta «pronto» non ha scene: si dice, non si rompe
        ok(f"{via}: {r[0]}, header, niente markup altrui", r[0] == atteso and testate(r[1]) and "<b>openai" not in r[2] and "x<y" not in r[2] and " style=" not in r[2] and not (brutte := re.findall(r"\b(?:puo|piu|gia|perche|cosi|e)(?:'|&#x27;)(?=[\s.,<])|\b1 (?:modelli|letture|testi|richieste)\b", re.sub(r"(?s)<div class=.foglio.>.*?</div>", "", r[2]))) and not re.search(r"\son\w+=", r[2]) and r[2].count("<h1") == 1)
        ok(f"{via}: indirizzi esterni solo da cliccare", not re.search(r'(src|action)="https?:', r[2]) and all("noreferrer" in x for x in re.findall(r'<a [^>]*href="https?:[^>]*>', r[2])))
    x = s.chiedi("/collegamenti", b=b)[2]
    ok("elenco: ultime tre, stima", all(y in x for y in ("<b>...222</b>", "Sono stime", "0,0123 $", "restano 0,4877 $", "Predefinita per i testi")))
    x = s.chiedi(f"/collegamenti/{A}", b=b)[2]
    ok("scheda: oggi, mese, resta, azzeramento, errori", all(y in x for y in ("Questo mese", "Quanto resta", "3,50 $", "ripartono", "Ultimo errore: richieste di oggi finite", "Token scritti", "3.400")))
    # tre gruppi, ogni voce in uno solo; Instagram non e' un servizio a parte: passa da Buffer
    TK, CF, adesso = "e" * 8, "f" * 8, time.time()
    prima = list(q["collegamenti"])
    q["collegamenti"] += [voce(TK, "buffer", "gratuita", creata=adesso), voce(CF, "cloudflare", "gratuita"), voce("1" * 8, "pixabay", "gratuita")]
    comune.scrivi_json(esiti / "collegamenti.json", q)
    def gruppi(via):
        s.libera(); x = s.chiedi(via, b=b)[2]
        pezzi = re.split(r'<section class="gruppo"', x)[1:]
        return x, {re.search(r"<h2[^>]*>([^<]*)</h2>", y)[1]: y for y in pezzi}
    x, gr = gruppi("/collegamenti")
    ok(f"collegamenti: tre gruppi col titolo {list(gr)}", list(gr) == ["Servizi AI", "Immagini e video", "Pubblicazione"])
    dove = {i: [n for n, y in gr.items() if f'href="/collegamenti/{i}"' in y] for i in (v["id"] for v in q["collegamenti"])}
    ok(f"ogni voce in un gruppo solo {dove}", all(len(v) == 1 for v in dove.values()) and dove[A] == dove["ollama"] == ["Servizi AI"] and dove[CF] == dove["1" * 8] == ["Immagini e video"] and dove[TK] == dove["c" * 8] == ["Pubblicazione"])
    ok("YouTube in Pubblicazione, spese in Servizi AI", "YouTube" in gr["Pubblicazione"] and "Totale del mese" in gr["Servizi AI"])
    x, gr = gruppi("/collegamenti/nuovo")
    qui = {k: n for n, y in gr.items() for k in re.findall(r'<li><a href="/collegamenti/nuovo/(\w+)">', y)}
    ok(f"scegli un servizio: gli stessi gruppi, niente voce Instagram {qui}", list(gr) == ["Servizi AI", "Immagini e video", "Pubblicazione"] and "instagram" not in qui and set(qui) >= {"gemini", "openai", "claude", "grok", "deepseek", "locale", "pixabay", "coverr", "pexels", "cloudflare", "telegram", "buffer"}
       and all(qui[k] == "Pubblicazione" for k in ("telegram", "buffer")) and all(qui[k] == "Immagini e video" for k in ("pixabay", "cloudflare")) and qui["gemini"] == qui["locale"] == "Servizi AI")
    # scadenza della chiave di Buffer: stimata, corretta, vicina, passata
    import scadenza
    from datetime import date, timedelta
    giorno = lambda n: (date.today() + timedelta(days=n)).isoformat()
    ok("stima: un anno dal giorno in cui e' stata incollata (29 febbraio compreso)", scadenza.di({"creata": 1798801200}, date(2027, 1, 1)) == (date(2028, 1, 1), 365, True) and scadenza.di({"creata": 1835434800}, date(2028, 3, 1))[0] == date(2029, 2, 28))
    ok("data scritta a mano: vince; senza niente: niente", scadenza.di({"creata": 1798801200, "scade": "2027-01-31"}, date(2027, 1, 1)) == (date(2027, 1, 31), 30, False) and scadenza.di({}) is None)
    for n, cosa in ((31, None), (30, "fra 30 giorni"), (1, "domani"), (0, "oggi"), (-1, "è scaduta")):
        q["collegamenti"][-3]["scade"] = giorno(n); comune.scrivi_json(esiti / "collegamenti.json", q)
        s.libera(); x = s.chiedi("/collegamenti", b=b)[2]; s.libera(); casa_ = s.chiedi("/", b=b)[2]
        if cosa is None:
            ok("fra 31 giorni: solo la data, nessun avviso", "La chiave scade il " in x and "Scade presto" not in x and "chiave di Buffer" not in casa_)
        else:
            ok(f"scadenza a {n} giorni: avviso in Collegamenti e in prima pagina", cosa in x and ("Scaduta" if n < 0 else "Scade presto") in x and "chiave di Buffer" in casa_ and cosa in casa_ and f"href='/collegamenti/{TK}'" in casa_)
    del q["collegamenti"][-3]["scade"]; comune.scrivi_json(esiti / "collegamenti.json", q)
    s.libera(); r = s.chiedi(f"/collegamenti/{TK}", b=b); oggi_ = date.today(); fra_un_anno = oggi_.replace(year=oggi_.year + 1, day=min(oggi_.day, 28) if oggi_.month == 2 else oggi_.day).isoformat()
    ok("scheda di Buffer: data proposta e modificabile", testate(r[1]) and f'name="scade" value="{fra_un_anno}"' in r[2] and "circa" in r[2])
    ok("le altre schede non chiedono scadenze", 'name="scade"' not in s.chiedi(f"/collegamenti/{A}", b=b)[2])
    for mandata, salvata in ((giorno(30), giorno(30)), (fra_un_anno, "")):
        s.libera(); [f.unlink() for f in coda.glob("*.json")] if coda.exists() else None
        comune.scrivi_json(esiti / "battito.json", {"ora": time.time(), "montaggio": True})
        r = s.chiedi("/collegamenti/azione", {"gettone": g, "chi": TK, "cosa": "modifica", "nome": "TikTok", "scade": mandata}, b=b)
        d = [json.loads(f.read_text()) for f in coda.glob("*.json")]
        ok(f"salvare la scheda manda la data all'operaio {salvata!r}", r[0] == 303 and len(d) == 1 and d[0]["dati"].get("scade") == salvata)
    [f.unlink() for f in coda.glob("*.json")]
    # Cloudflare: account e token in una busta sola
    s.libera(); r = s.chiedi("/collegamenti/nuovo/cloudflare/chiave", b=b); s.libera(); r0 = s.chiedi("/collegamenti/nuovo/cloudflare", b=b)
    ok("Cloudflare: guida, due caselle, niente tetti", r0[0] == r[0] == 200 and testate(r[1]) and 'name="conto"' in r[2] and 'name="chiave"' in r[2] and "tetto_giorno" not in r[2] and "Workers AI" in r0[2])
    CONTO, GETTONE = "0123456789abcdef" * 2, "finto_" + "Q" * 34
    for conto_, atteso in (("xyz", 409), (CONTO.upper(), 303)):
        comune.scrivi_json(esiti / "battito.json", {"ora": time.time(), "montaggio": True})
        s.libera(); r = s.chiedi("/collegamenti/aggiungi", {"gettone": g, "servizio": "cloudflare", "nome": "CF", "conto": conto_, "chiave": GETTONE, "codice": codice()}, b=b)
        d = [json.loads(f.read_text()) for f in coda.glob("*.json")]
        ok(f"Cloudflare, account {conto_[:6]}: {r[0]}", r[0] == atteso and GETTONE not in r[2] and (not d if atteso == 409 else len(d) == 1 and chiavi.apri(d[0]["dati"]["busta"], "cloudflare") == f"{CONTO}:{GETTONE}" and GETTONE not in json.dumps(d) and "conto" not in d[0]["dati"]))
    [f.unlink() for f in coda.glob("*.json")]
    q["collegamenti"] = prima; comune.scrivi_json(esiti / "collegamenti.json", q); s.libera()
    (esiti / "battito.json").unlink()            # da qui in poi l'operaio torna spento
    import collegamenti; collegamenti._appena.clear()      # le richieste di questo pezzo non restano «in fila» per quelli dopo
    for via, c in (("/collegamenti/zzzzzzzz", 404), ("/collegamenti/nuovo/altro", 404), ("/collegamenti/nuovo/altro/chiave", 404), ("/scrivi/progetto/nulla", 404), ("/scrivi/progetto/..%2fsegreti", 404), ("/ai/1", 404), ("/ai/" + "1" * 19 + "-" + "a" * 16, 404), ("/collegamenti/azione", 404), ("/account/togli", 405)):
        ok(f"{via[:30]}: {c}", s.chiedi(via, b=b)[0] == c)
    ok("comandi senza gettone: no", s.chiedi("/collegamenti/azione", {"chi": A, "cosa": "prova"}, b=b)[0] == 403 and s.chiedi("/account/fuori", {}, b=b)[0] == 403)
    # la chiave
    s.libera()
    M = {"gettone": g, "servizio": "openai", "nome": "Mia", "tetto_giorno": "0,50", "tetto_mese": "5"}
    metti = lambda **k: s.chiedi("/collegamenti/aggiungi", M | {"chiave": CH["openai"], "codice": codice()} | k, b=b)
    quante = lambda: [f for f in coda.glob("*.json")] if coda.exists() else []
    ok("operaio spento: niente in fila", metti()[0] == 409 and not quante())
    fermo = [False]

    def batti():
        while not fermo[0]:
            comune.scrivi_json(esiti / "battito.json", {"ora": time.time(), "montaggio": True}); time.sleep(.5)
    threading.Thread(target=batti, daemon=True).start(); time.sleep(.2)
    for cosa, k in {"codice sbagliato": {"codice": "000000" if codice() != "000000" else "000001"}, "senza codice": {"codice": ""}, "chiave a meta'": {"chiave": "sk"}, "chiave con spazi": {"chiave": CH["openai"][:20] + " " + CH["openai"][20:]}, "servizio sbagliato": {"chiave": CH["claude"]},
                    "tetto a parole": {"tetto_giorno": "tanto"}, "tetto enorme": {"tetto_mese": "1e9"}, "tetto vuoto": {"tetto_giorno": ""}, "tetto nan": {"tetto_giorno": "nan"}, "senza nome": {"nome": " "}}.items():
        s.libera(); r = metti(**k); time.sleep(0)
        ok(f"{cosa}: {r[0]}, niente in fila, chiave non riscritta", r[0] in (403, 409) and not quante() and not any(x in r[2] for x in TRACCE) and "allarme" in r[2])
        if cosa == "servizio sbagliato":
            ok("prefisso riconosciuto e detto", "Claude" in r[2] and 'name="sicuro"' in r[2])
    ok("servizio inventato: 404", metti(servizio="altro")[0] == 404)
    s.libera(); s.web.accesso.sessioni and None
    b, g, _ = s.entra(); M["gettone"] = g
    s.libera(); r = metti()
    f = quante(); d = json.loads(f[0].read_text()) if f else {}
    ok("collegata: in fila una busta che apre solo l'operaio", r[0] == 303 and len(f) == 1 and set(d["dati"]) == {"servizio", "nome", "tipo", "busta", "tetto_giorno", "tetto_mese"} and d["dati"]["tetto_giorno"] == .5 and chiavi.apri(d["dati"]["busta"], "openai") == CH["openai"])
    x = s.chiedi(r[1]["location"], b=b); ok("pagina d'attesa: si aggiorna, niente busta", x[0] == 200 and "data-ai" in x[2] and d["dati"]["busta"][:30] not in x[2])
    r = metti(); ok("stesso codice due volte: no", r[0] == 403 and len(quante()) == 1)
    s.libera(); r = metti(chiave=CH["deepseek"], servizio="deepseek", nome="D", predefinita="si"); ok("DeepSeek con sk-: passa", r[0] == 303)
    s.libera(); r = metti(chiave="AIza" + "k" * 30, sicuro="si"); ok("prefisso strano ma confermato: passa", r[0] == 303)
    for x in quante():
        x.unlink()
    # azioni
    fai = lambda cosa, chi=A, **k: s.chiedi("/collegamenti/azione", {"gettone": g, "chi": chi, "cosa": cosa} | k, b=b)
    ok("prova", fai("prova")[0] == 303 and json.loads(quante()[0].read_text())["azione"] == "prova"); [x.unlink() for x in quante()]
    r = fai("togli"); ok("togli: prima la conferma", r[0] == 200 and "Togliere questa chiave?" in r[2] and "<b>...222</b>" in r[2] and not quante())
    s.libera(); r = fai("togli_davvero", codice="123456" if codice() != "123456" else "1"); ok("togli con codice sbagliato: no", r[0] == 403 and not quante())
    s.libera(); r = fai("togli_davvero", codice=codice()); ok("togli davvero", r[0] == 303 and json.loads(quante()[0].read_text())["azione"] == "scollega"); [x.unlink() for x in quante()]
    ok("togli quella del PC: no", fai("togli_davvero", "ollama", codice=codice())[0] == 404 and fai("nulla")[0] == 404 and fai("prova", "../x")[0] == 404)
    r = fai("modifica", nome="Altra", tipo="gratuita", tetto_giorno="0,2", tetto_mese="2"); d = json.loads(quante()[0].read_text())["dati"]
    ok("un servizio senza livello gratuito resta a pagamento; abbassare e' libero", d == {"nome": "Altra", "tipo": "pagamento", "tetto_giorno": .2, "tetto_mese": 2.0}); [x.unlink() for x in quante()]
    # una sessione rubata non alza la spesa
    alto = dict(nome="Altra", tetto_giorno="1", tetto_mese="6")
    r = fai("modifica", **alto); ok("alzare un tetto: prima il codice, col confronto", r[0] == 200 and "da 0,50 $ a 1,00 $" in r[2] and "da 5,00 $ a 6,00 $" in r[2] and 'name="codice"' in r[2] and not quante())
    for cosa, k in {"senza codice": {}, "codice sbagliato": {"codice": "000000" if codice() != "000000" else "000001"}, "con la sola password": {"password": PAROLA}}.items():
        s.libera(); r = fai("modifica", **alto, sicuro="si", **k); ok(f"alzare un tetto {cosa}: no", r[0] == 403 and not quante())
        ok(f"{cosa}: parole giuste", "Codice non giusto." in r[2] and "password non giust" not in r[2])
    s.libera(); r = fai("modifica", **alto, sicuro="si", codice=codice()); d = json.loads(quante()[0].read_text())["dati"] if quante() else {}
    ok("col codice: parte, e il codice non viaggia", r[0] == 303 and d == {"nome": "Altra", "tipo": "pagamento", "tetto_giorno": 1.0, "tetto_mese": 6.0}); [x.unlink() for x in quante()]
    for cosa, k in {"giorno": {"tetto_giorno": "5,01"}, "mese": {"tetto_mese": "20,5"}, "vuoto": {"tetto_giorno": ""}}.items():
        s.libera(); r = fai("modifica", **alto | k, sicuro="si", codice=codice()); ok(f"oltre il massimo di .env, {cosa}: no", r[0] == 409 and "fra 0 e" in r[2] and not quante())
    s.libera(); r = fai("modifica", G, nome="G", tipo="pagamento", tetto_giorno="0,1", tetto_mese="1", voce="si"); ok("da gratuita a pagamento, con la voce: serve il codice", r[0] == 200 and "Tipo di chiave" in r[2] and "voce dei video" in r[2] and not quante())
    r = fai("modifica", G, nome="G", tipo="gratuita"); d = json.loads(quante()[0].read_text())["dati"]; ok("solo il nome: libero", d == {"nome": "G", "tipo": "gratuita", "voce": False}); [x.unlink() for x in quante()]
    comune.scrivi_json(esiti / "collegamenti.json", q | {"collegamenti": VV + [VV[0] | {"id": "d" * 8, "nome": "Mia"}]})
    ok("nome doppio, prima del codice: no", "scegli un altro nome" in fai("modifica", nome="mia", tetto_giorno=".1", tetto_mese="1")[2] and "scegli un altro nome" in metti(codice="")[2] and not quante())
    comune.scrivi_json(esiti / "collegamenti.json", q | {"collegamenti": VV + [VV[1] | {"id": "e" * 8, "nome": "Gemini, con chiave"}]})
    ok("nome proposto: il primo libero", 'value="Gemini, con chiave 2"' in s.chiedi("/collegamenti/nuovo/gemini/chiave", b=b)[2])
    # chiave rotta in vista; chiave tolta nei totali; canale di Telegram
    male_ = q | {"collegamenti": [VV[1] | {"predefinita": False, "nome": "Rotta"}, *VV[2:]], "conti": q["conti"] | {"chiavi": [conto(G, guasta="chiave"), conto("ollama")]}}
    comune.scrivi_json(esiti / "collegamenti.json", male_); s.libera()
    for via in ("/collegamenti", f"/collegamenti/{G}"):
        x = s.chiedi(via, b=b)[2]; ok(f"{via}: chiave rotta in vista", "Non funziona" in x and "chiave non riconosciuta" in x)
    x = s.chiedi("/scrivi", b=b)[2]; ok("Scrivi: la rotta e' segnata e non si propone; il tipo accanto al nome", "Rotta (non funziona)" in x and re.search(r'<optgroup label="Rotta: [^"]*gratuita', x) and f'value="{G}" selected' not in x and 'value="ollama" selected' in x)
    x = s.chiedi("/numeri", b=b)[2]; ok("Numeri: chiavi tolte, totale, rotta", all(y in x for y in ("Chiavi tolte", ">Totale<", "4,52 $", "non funziona", "...222")))
    male_["conti"]["chiavi"][0]["guasta"] = "credito"; comune.scrivi_json(esiti / "collegamenti.json", male_); s.libera()
    for via in ("/collegamenti", f"/collegamenti/{G}", "/scrivi", "/numeri"):
        x = s.chiedi(via, b=b)[2]; ok(f"{via}: credito esaurito, mai non funziona", "credito esaurito" in x.lower() and "non funziona" not in x.lower().replace("se la scelta non funziona te lo dico", ""))
    for tipo_, atteso in (("credito", "Credito esaurito"), ("chiave", "Non funziona")):
        comune.scrivi_json(esiti / "ai.json", {"voci": [{"id": "1" * 19 + "-" + "e" * 16, "azione": "prova", "chi": G, "nome": "Rotta", "stato": "errore", "testo": "Prova finta.", "nota": "", "compito": "", "tipo": tipo_, "inizio": 1, "fine": 2}]}); s.libera()
        r = s.chiedi("/ai/" + "1" * 19 + "-" + "e" * 16, b=b); ok(f"esito della prova, {tipo_}: {atteso}", r[0] == 200 and re.findall("<h1>(.*?)</h1>", r[2]) == [atteso])
    (esiti / "ai.json").unlink()
    male_["conti"]["chiavi"][0]["guasta"] = "chiave"; comune.scrivi_json(esiti / "collegamenti.json", male_); s.libera()
    x = s.chiedi("/collegamenti", b=b)[2]; ok("Collegamenti: totale del mese e chiavi tolte", all(y in x for y in ("Totale del mese: 4,52 $", "Chiavi tolte, questo mese: 1 testo, 1 lettura", "I post vanno su <b>@finto_canale</b>", "20,00 $")))
    x = s.chiedi("/", b=b)[2]; ok("fascia: tutte le chiavi, anche tolte; ora dell'AI a parte", "<b>10</b> richieste di testo, 1 lettura, circa 0,06 $" in x and "Punti e caricamenti ripartono" in x and "ogni chiave ha la sua ora" in x)
    fine4 = lambda **k: comune.scrivi_json(esiti / "collegamenti.json", q | k)
    x = s.chiedi("/v/pubblico", b=b)[2]; ok("video: il canale si vede prima di mandare", "nel canale @finto_canale." in x and 'value="telegram"' in x)
    r = s.chiedi("/azione", {"gettone": g, "azione": "telegram", "oggetto": "pubblico"}, b=b); ok("conferma: dice quale canale", "iscritti al canale @finto_canale" in r[2])
    z = re.search(r'name="conferma" value="([^"]+)"', r[2])[1]
    for cosa, k, atteso in (("canale non scelto", {"canale": None}, "/aiuto#telegram"), ("canale scritto male", {"canale": ""}, "/aiuto#telegram"), ("nessun bot", {"collegamenti": VV[:2]}, "/collegamenti/nuovo/telegram")):
        fine4(**k); s.libera(); x = s.chiedi("/v/pubblico", b=b)[2]
        ok(f"{cosa}: passo fermo, con dove andare", 'value="telegram"' not in x and atteso in x and s.chiedi("/azione", {"gettone": g, "azione": "telegram", "oggetto": "pubblico"}, b=b)[0] == 409)
        tf = t / "uscite/telegram_fatti.json"; tf0 = tf.read_text(); tf.write_text(json.dumps({"benvenuto": 2, "-AAAAAAAAA2": 5})); s.web._vista["ora"] = -99; x = s.chiedi("/v/pubblico", b=b)[2]
        ok(f"{cosa}: nemmeno il post si toglie, detto col rimedio; il video si'", 'name="azione" value="togli"' not in x and 'name="azione" value="via"' not in x and 'name="azione" value="privato"' in x and atteso in x[x.index('id="togli"'):]
           and all(s.chiedi("/azione", {"gettone": g, "azione": y, "oggetto": "pubblico"}, b=b)[0] == 409 for y in ("togli", "via"))); tf.write_text(tf0); s.web._vista["ora"] = -99
    ok("tolto mentre confermavi: non parte", s.chiedi("/conferma", {"gettone": g, "conferma": z}, b=b)[0] == 409 and not list((t / "coda/richieste").glob("*.json")))
    fine4(conti=q["conti"] | {"dimenticati": ["ai_uso.jsonl"]}); ok("registro delle spese rimasto nel posto di prima: detto", "Spese non contate: ai_uso.jsonl" in s.chiedi("/collegamenti", b=b)[2])
    fine4(collegamenti=[VV[2] | {"origine": "file", "modificabile": False}, *VV[:2]]); ok("bot in un file: si cambia li', non nel .env delle chiavi", "messo sul PC" in s.chiedi("/collegamenti", b=b)[2] and "Questo bot sta in un file sul PC" in s.chiedi(f"/collegamenti/{'c' * 8}", b=b)[2])
    fine4(); s.libera()
    # la voce si fa prima
    (t / "progetti/parlato").mkdir(); (t / "progetti/parlato/video.json").write_text(json.dumps({"formato": "short", "titolo": "Parlato", "scene": [{"tipo": "titolo", "titolo": "A", "voce": " Ciao. "}, {"tipo": "titolo", "titolo": "B", "voce": "Due."}, {"tipo": "titolo", "titolo": "C", "voce": "x", "audio": "a.wav"}]}))
    s.web._vista["ora"] = -99; x = s.chiedi("/v/parlato", b=b)[2]
    ok("manca la voce: si dice quante letture, niente terminale, montaggio fermo", "Mancano 2 letture" in x and "docker" not in x and 'value="tutto"' in x and 'value="monta"' not in x and s.chiedi("/azione", {"gettone": g, "azione": "monta", "oggetto": "parlato"}, b=b)[0] == 409)
    import voce as voce_
    for testo in ("Ciao.", "Due."):
        f_ = voce_.file_di(t / "progetti/parlato", {}, testo); f_.parent.mkdir(exist_ok=True); f_.touch()
    s.web._vista["ora"] = -99; s.libera(); x = s.chiedi("/v/parlato", b=b)[2]; ok("voce fatta: stesso nome di file di app/voce.py, si monta", "Mancano" not in x and 'value="voce"' not in x and 'value="monta"' in x)
    import shutil as sh; sh.rmtree(t / "progetti/parlato"); s.web._vista["ora"] = -99
    s.web.collegamenti._appena.clear()                   # tolte qui a mano: per la pagina sarebbero ancora in viaggio, e dieci insieme sono troppe
    x = s.chiedi("/aiuto", b=b)[2]; ok("Aiuto: togliere, testi, file, comando, canale, YouTube, voce", all(y in x for y in ('id="togliere"', 'id="testi"', "«Annulla»", "rilancia avvia", "TG_CANALE=@", "tg.py canali", "youtube collega", "Cosa fa da solo", 'id="env"', 'id="voce"', 'id="telegram"', 'id="youtube"')) and "up -d" not in x and s.chiedi("/aiuto")[2] == fuori[2])
    # scrivi
    s.libera()
    K = {"gettone": g, "argomento": "Il cielo", "formato": "short", "secondi": "40", "lingua": "it", "chi": f"{A} gpt-6-luna"}
    x = s.chiedi("/scrivi", b=b)[2]; ok("scelta di chiave e modello, il bot non scrive", f'value="{A} gpt-6-luna" selected' in x and 'value="' + "c" * 8 not in x)
    for cosa, k in {"senza chi": {"chi": ""}, "durata": {"secondi": "9999"}, "durata a parole": {"secondi": "\u0664"}, "vuoto": {"argomento": " "}, "formato": {"formato": "altro"}}.items():
        r = s.chiedi("/scrivi/copione", K | k, b=b); ok(f"copione {cosa}: no", r[0] == 409 and not quante())
    r = s.chiedi("/scrivi/copione", K, b=b); d = json.loads(quante()[0].read_text())
    ok("copione in fila", r[0] == 303 and d["dati"] == {"id": A, "modello": "gpt-6-luna", "compito": "copione", "dati": {"argomento": "Il cielo", "formato": "short", "lingua": "it", "codice": False, "secondi": 40}})
    ok("un'altra scrittura insieme: no", s.chiedi("/scrivi/copione", K, b=b)[0] == 409 and len(quante()) == 1)
    ai = json.loads(s.chiedi("/stato.json", b=b)[2])["ai"]
    ok("stato.json: solo id e stato", ai[quante()[0].stem] == "coda" and set(ai.values()) == {"coda"})          # anche quelle appena mandate, tolte qui a mano
    n = quante()[0]; testo_n = n.read_text(); n.unlink()          # presa dall'operaio, esito non ancora scritto
    ok("fra la fila e gli esiti la pagina c'e'", s.chiedi(f"/ai/{n.stem}", b=b)[0] == 200 and s.chiedi("/scrivi/copione", K, b=b)[0] == 409)
    ok("una mai mandata: 404", s.chiedi(f"/ai/{'1' * 19}-{'a' * 16}", b=b)[0] == 404); n.write_text(testo_n)
    # un no non butta via quello che si e' scritto
    r = s.chiedi("/scrivi/copione", K | {"argomento": "Tema lungo da non perdere"}, b=b); ok("altra scrittura in corso: il modulo resta pieno, col rimando", r[0] == 409 and "Tema lungo da non perdere" in r[2] and f"/ai/{quante()[0].stem}" in r[2])
    FF = {"gettone": g, "base": "", "file": "", "formato": "short", "lingua": "it", "titolo": "Titolo da non perdere", "descrizione": "D", "tag": "a", "nome": "cielo", "chi": A, "s1_tipo": "titolo", "s1_titolo": "C", "s1_sotto": "", "s1_voce": "Voce da non perdere."}
    r = s.chiedi("/scrivi/foglio", FF | {"cosa": "traduci", "verso": "en"}, b=b); ok("traduci mentre un'altra gira: il foglio resta", r[0] == 409 and "Titolo da non perdere" in r[2] and "Voce da non perdere." in r[2])
    vera_ = s.web.collegamenti.scrivi_json; s.web.collegamenti.scrivi_json = lambda *a, **k: (_ for _ in ()).throw(OSError(28, "pieno")); r = s.chiedi("/scrivi/foglio", FF | {"cosa": "salva"}, b=b); s.web.collegamenti.scrivi_json = vera_
    ok("disco pieno: detto, e il foglio resta", r[0] == 409 and "Non riesco a salvare" in r[2] and "Voce da non perdere." in r[2])
    # esito finito, col testo cattivo dentro
    i = quante()[0].stem; quante()[0].unlink()
    V = {"formato": "short", "lingua": "it", "titolo": "Un cielo</textarea><script>x", "descrizione": "D", "tag": ["a"], "scene": [{"tipo": "titolo", "titolo": "\"><img src=x>", "sotto": "", "voce": "Ciao."}, {"tipo": "elenco", "titolo": "E", "punti": ["Uno", "Due"], "voce": "Uno, due."}]}
    (esiti / "ai").mkdir(exist_ok=True)

    def fine(i, azione, dati_, risposta, foglio=None, stato="fatto"):
        comune.scrivi_json(esiti / "ai.json", {"voci": [{"id": i, "azione": azione, "chi": A, "nome": "Mia", "stato": stato, "testo": "", "compito": dati_.get("compito", ""), "inizio": time.time(), "fine": time.time()}]})
        comune.scrivi_json(esiti / f"ai/{i}.json", {"dati": dati_, "foglio": foglio, "risposta": risposta}); return s.chiedi(f"/ai/{i}", b=b)
    base = {"ok": True, "modello": "gpt-6-luna", "nome": "Mia", "secondi": 3.2, "token_entrata": 1000, "token_uscita": 500, "avvisi": ["Controlla <i>"]}
    r = fine(i, "scrivi", d["dati"], base | {"risultato": {"video": V}})
    ok("risultato: foglio, avviso di rileggere, testo innocuo", r[0] == 200 and "Rileggi tutto prima di usarlo" in r[2] and "<script>x" not in r[2] and "<img src=x" not in r[2] and "Controlla &lt;i&gt;" in r[2] and 'name="s2_punti"' in r[2])
    ok("menu: un risultato di Scrivi sta sotto Scrivi", re.search(r'<a href="/scrivi"[^>]*aria-current', r[2]) and not re.search(r'<a href="/collegamenti"[^>]*aria-current', r[2]))
    ok("copione nuovo: casella dell'invito accesa, prima dei bottoni", 0 < r[2].find('name="invito" value="si" checked') < r[2].find('value="salva">Salva e fai tutto'))
    r2 = fine(i, "scrivi", {"id": A, "compito": "copione", "dati": {}}, base | {"risultato": {"video": V, "secondi_stimati": 1, "invito": False}}); ok("chi l'ha vietato nelle note: casella spenta, e si legge in cima", 'name="invito" value="si">' in r2[2] and 0 < r2[2].find("Niente invito finale, come hai chiesto") < r2[2].find('id="foglio"'))
    ok("nome proposto: nuovo e pulito", 'name="nome" value="un_cielo_textarea_script_x"' in r[2])
    F = {"gettone": g, "base": "", "file": "", "formato": "short", "lingua": "it", "titolo": "Il cielo", "descrizione": "D", "tag": "a, b", "nome": "cielo", "chi": A, "s1_tipo": "titolo", "s1_titolo": "Cielo", "s1_sotto": "", "s1_voce": "Ciao.", "s2_tipo": "elenco", "s2_titolo": "E", "s2_punti": "Uno\r\nDue", "s2_voce": "Uno, due."}
    foglio = lambda **k: s.chiedi("/scrivi/foglio", F | k, b=b)
    r = foglio(cosa="salva"); d = json.loads(quante()[0].read_text())["dati"]
    ok("salva: progetto nuovo, e parte da solo", r[0] == 303 and d["parti"] is True and d["nome"] == "cielo" and d["sopra"] is False and d["video"]["scene"][1]["punti"] == ["Uno", "Due"] and d["video"]["tag"] == ["a", "b"]); [x.unlink() for x in quante()]
    r = foglio(cosa="salva_solo", titolo_video="no"); ok("titolo a schermo: la scelta arriva al salvataggio", json.loads(quante()[0].read_text())["dati"]["video"].get("titolo_video") is False); [x.unlink() for x in quante()]
    r = foglio(cosa="salva_solo", titolo_video="<b>"); ok("titolo a schermo: valore strano, come se non ci fosse", "titolo_video" not in json.loads(quante()[0].read_text())["dati"]["video"]); [x.unlink() for x in quante()]
    CAS = lambda x: (m := re.search(r'<input type="checkbox" name="invito" value="si"( checked)?>', x)) and bool(m[1])
    for k, atteso in (({}, None), ({"invito_qui": "si"}, False), ({"invito_qui": "si", "invito": "si"}, True)):
        r = foglio(cosa="salva_solo", **k); ok(f"invito finale: la casella arriva al salvataggio {atteso}", json.loads(quante()[0].read_text())["dati"]["invito"] is atteso); [x.unlink() for x in quante()]
    r = foglio(cosa="salva", nome="nuovo", invito_qui="si"); ok("casella spenta, pagina che torna indietro: resta spenta", r[0] == 409 and CAS(r[2]) is False)
    for d_, atteso in ((V, True), (V | {"invito": False}, False), (V | {"scene": [V["scene"][0] | {"audio": "a.wav"}]}, None)):
        (t / "progetti/mio").mkdir(exist_ok=True); (t / "progetti/mio/video.json").write_text(json.dumps(d_)); r = s.chiedi("/scrivi/progetto/mio", b=b); ok(f"progetto aperto: casella {atteso}", r[0] == 200 and CAS(r[2]) is atteso and ("Se in fondo manca" in r[2].replace("se in", "Se in")) is (atteso is not None))
    (t / "progetti/mio/video.json").unlink(); (t / "progetti/mio").rmdir()
    r = foglio(cosa="salva_solo"); ok("salva soltanto: non parte", r[0] == 303 and json.loads(quante()[0].read_text())["dati"]["parti"] is False); [x.unlink() for x in quante()]
    r = foglio(cosa="salva", nome="nuovo"); ok("salva su uno esistente: chiede, in cima e col bottone li'", r[0] == 409 and 0 < r[2].find('name="sopra" value="nuovo"') < r[2].find('id="foglio"') and r[2].count('name="sopra"') == 1 and not quante())
    (t / "progetti/mio").mkdir(); (t / "progetti/mio/video.json").write_text(json.dumps(V | {"titolo": "Mio"})); r = s.chiedi("/scrivi/progetto/mio", b=b); ok("si corregge un progetto non ancora su YouTube: resta il suo nome", r[0] == 200 and '<select name="titolo_video"><option value="si" selected>' in r[2] and 'name="nome" value="mio"' in r[2])
    import shutil as sh2; sh2.rmtree(t / "progetti/mio")
    r = foglio(cosa="salva", nome="nuovo", sopra="altro"); ok("la casella vale solo per quel nome", r[0] == 409 and not quante())
    r = foglio(cosa="salva", nome="nuovo", sopra="nuovo"); ok("con la casella: parte", r[0] == 303 and json.loads(quante()[0].read_text())["dati"]["sopra"] is True); [x.unlink() for x in quante()]
    ok("salva sopra un video su YouTube: mai", foglio(cosa="salva", nome="privato", sopra="privato")[0] == 409 and not quante())
    ok("nome cattivo: no", foglio(cosa="salva", nome="../x")[0] == 409 and foglio(cosa="salva", s1_tipo="altro")[0] == 409 and foglio(cosa="altro")[0] == 404 and not quante())
    r = foglio(cosa="traduci", verso="en"); d = json.loads(quante()[0].read_text())
    ok("traduci: tutti i testi in ordine", r[0] == 303 and d["dati"]["dati"] == {"testi": ["Il cielo", "D", "a", "b", "Cielo", "Ciao.", "E", "Uno", "Due", "Uno, due."], "a": "en", "da": "it"})
    i = quante()[0].stem; quante()[0].unlink()
    r = fine(i, "scrivi", d["dati"], base | {"risultato": {"testi": [f"T{k}" for k in range(10)]}}, d["foglio"])
    ok("tradotto: al suo posto, nome nuovo", all(y in r[2] for y in ('value="T0"', 'value="cielo_en"', 'value="T2, T3"')) and "\nT7\nT8</textarea>" in r[2])
    r = fine(i, "scrivi", d["dati"], base | {"risultato": {"testi": ["T0"]}}, d["foglio"]); ok("risposta monca: lo si dice", r[0] == 409 and testate(r[1]))
    r = fine(i, "scrivi", d["dati"], {"ok": False, "tipo": "quota", "errore": "Finita per oggi.", "alternative": [{"id": "x", "nome": "Altra<", "costa": True}]}, d["foglio"], "errore")
    ok("errore: alternative proposte, testo tenuto", "Altra&lt; (a pagamento)" in r[2] and "Ciao." in r[2] and not quante())
    r = fine(i, "scrivi", {"id": A, "compito": "copione", "dati": {"argomento": "Il mio tema", "formato": "short", "secondi": 40}}, {"ok": False, "tipo": "quota", "errore": "Finita per oggi.", "alternative": [{"nome": "Altra", "costa": False}]}, None, "errore")
    ok("copione fallito: modulo ancora pieno", all(y in r[2] for y in ("Il mio tema", "Finita per oggi.", "Altra (gratis)")))
    s.libera()
    ok("corpi: 60 kB no fuori dal foglio, si' nel foglio", s.chiedi("/collegamenti/azione", b"a=" + b"x" * 5000, b=b)[0] == 413 and foglio(cosa="salva", s1_voce="parola " * 9000)[0] == 303)
    ok("foglio enorme: no", s.chiedi("/scrivi/foglio", b"a=" + b"x" * 450_000, b=b)[0] == 413)
    [x.unlink() for x in quante()]
    # cinque sbagli con la pagina aperta: fuori
    for _ in range(5):
        s.libera(); r = fai("togli_davvero", codice="000000" if codice() != "000000" else "000001")
    ok("cinque codici sbagliati: sessione chiusa", "sei fuori" in r[2] and s.chiedi("/collegamenti", b=b)[2] == fuori[2])
    fermo[0] = True
    reg = s.schermo.getvalue()
    ok(f"nessuna chiave in coda, registri, disco {chiaro(t)}", not chiaro(t) and not any(x in reg for x in TRACCE))
    ok("la pagina non vede segreti del canale", "Traceback" not in reg and re.findall("errore:.*", reg) == [y for y in re.findall("errore:.*", reg) if y.startswith("errore: richiesta dei testi non scritta: OSError in ")][:1])      # quella sola e' il disco pieno provato qui sopra
    esito()


# ------------------------------------------------------------------ parte «conto»: la pagina Account
def conto():
    t = casa(totp=None, senza_codice=True); f = t / "segreti_pannello/pannello.json"
    s = Sito(t)
    import hashlib, hmac, sicurezza as sic
    from html import unescape
    leggi = lambda: json.loads(f.read_text())
    # la porta non dice se il codice e' attivo
    s.libera(); senza = s.chiedi("/"), s.chiedi("/accesso", {"utente": "admin", "password": "x", "codice": ""})
    tempo = lambda **m: sorted((s.web.tentativi.d.clear(), a := time.perf_counter(), s.chiedi("/accesso", {"utente": "admin", "password": "x", "codice": ""} | m), time.perf_counter() - a)[3] for _ in range(5))[2]
    tempi = [tempo(), tempo(codice="123456"), tempo(utente="altro")]
    buono = f.read_text(); accesso(f); s.libera()
    con = s.chiedi("/"), s.chiedi("/accesso", {"utente": "admin", "password": "x", "codice": ""})
    tempi += [tempo(), tempo(codice="123456"), tempo(password=PAROLA)]
    ok("porta e rifiuto identici con e senza codice", [(x[0], x[2]) for x in senza] == [(x[0], x[2]) for x in con] and "se l'hai attivato" in senza[0][2].replace("&#x27;", "'"))
    ok(f"stessi tempi {[round(x, 3) for x in tempi]}", max(tempi) < 1.6 * min(tempi) + .01)
    s.libera(); ok("password giusta senza il codice attivo: rifiuto uguale agli altri", (r := s.chiedi("/accesso", {"utente": "admin", "password": PAROLA, "codice": ""}))[0] == 401 and r[2] == con[1][2])
    f.write_text(buono)
    # si entra con la sola password
    b, g, r = s.entra(cifre=""); ok("senza codice si entra con la password", bool(b))
    b2, g2, _ = s.entra(cifre="999999"); ok("un codice scritto lo stesso non da' fastidio", bool(b2))
    post = lambda via, b_, g_, **m: s.chiedi(f"/account/{via}", {"gettone": g_} | m, b=b_)
    x = s.chiedi("/account", b=b)[2]; ok("Account: non attivo, bottone per attivarlo", "Attiva il codice" in x and "Togli il codice" not in x and "strumenti/codice_pannello.py togli" in x)
    ok("attiva senza password: no", post("prepara", b, g, password="")[0] == 403 and "otpauth" not in s.chiedi("/account", b=b)[2])
    ok("attiva alla cieca: no", post("attiva", b, g, codice="123456")[0] == 409)
    s.libera(); r = post("prepara", b, g, password=PAROLA); ok("attiva: la pagina ha un indirizzo suo", (r[0], r[1].get("location")) == (303, "/account/codice"))
    ok("il segreto lo vede solo chi l'ha chiesto", "otpauth" not in s.chiedi("/account/codice", b=b2)[2] and "otpauth" not in s.chiedi("/account/codice")[2])
    r = s.chiedi("/account/codice", b=b); m = re.search(r'class="chiave"[^>]*>([A-Z2-7 ]+)<', r[2]); seme = m[1].replace(" ", "") if m else ""
    ok("disegno e chiave, header, niente immagini da fuori", r[0] == 200 and len(seme) == 32 and "<svg" in r[2] and f'href="otpauth://' in r[2] and "data-copia" in r[2] and testate(r[1]) and "senza_codice" in leggi())
    x = s.chiedi("/account/codice", b=b); ok("ricaricata: il segreto non c'e' piu', il posto per il codice si'", x[0] == 200 and seme not in re.sub(r"\s", "", x[2]) and "otpauth" not in x[2] and "<svg" not in x[2] and 'name="codice"' in x[2])
    ok("non si rivede", seme not in s.chiedi("/account", b=b)[2] and post("attiva", b2, g2, codice="123456")[0] == 409)

    def cifre(salto=0, k=None):
        h = hmac.new(base64.b32decode(k or seme), (int(time.time() // 30) + salto).to_bytes(8, "big"), "sha1").digest(); q = h[-1] & 15
        return f"{(int.from_bytes(h[q:q + 4], 'big') & 0x7fffffff) % 10 ** 6:06d}"
    s.libera(); r = post("attiva", b, g, codice=cifre(5)); ok("codice sbagliato: non attivo, si riprova", r[0] == 403 and "senza_codice" in leggi() and "<svg" not in r[2] and seme not in re.sub(r"\s", "", r[2]) and 'name="codice"' in r[2])      # il segreto non si rivede nemmeno dopo un codice sbagliato
    s.libera(); r = post("attiva", b, g, codice=cifre()); d = leggi()
    ok("attivo solo dopo il codice giusto", r[0] == 303 and d.get("totp") == seme and "senza_codice" not in d and f.stat().st_mode & 0o77 == 0)
    nb = next(x for x in r[3] if x.startswith("__Host-pannello="))
    ok("le altre sessioni sono chiuse, chi ha fatto il cambio resta", "Codice di 6 cifre</h2>" not in s.chiedi("/account", b=b2)[2] and "Codice di 6 cifre</h2>" not in s.chiedi("/account", b=b)[2] and "Attivo" in s.chiedi("/account", b=nb)[2])
    ok("ora la password sola non basta", s.entra(cifre="")[0] is None and s.entra(cifre=cifre())[0])
    b, g, _ = s.entra(cifre=cifre())
    # sessione rubata
    prima = f.read_text()
    for cosa, via, m in (("togli senza niente", "togli", {"sicuro": "si"}), ("togli con la sola password", "togli", {"sicuro": "si", "password": PAROLA}), ("togli col solo codice", "togli", {"sicuro": "si", "codice": cifre()}),
                         ("password col solo codice", "password", {"nuova": "una nuova bella lunga 9", "ancora": "una nuova bella lunga 9", "codice": cifre()})):
        s.libera(); r = post(via, b, g, **m); ok(f"sessione rubata, {cosa}: no", r[0] == 403 and f.read_text() == prima)
    s.libera(); ok("togli senza casella: no", post("togli", b, g, password=PAROLA, codice=cifre())[0] == 409 and f.read_text() == prima)
    b, g, _ = s.entra(cifre=cifre())
    for _ in range(5):
        s.libera(); r = post("togli", b, g, sicuro="si", password="indovino")
    ok("cinque tentativi: sessione chiusa, il codice resta", "sei fuori" in r[2] and f.read_text() == prima and "Account</h1>" not in s.chiedi("/account", b=b)[2])
    # freni della porta anche qui
    b, g, _ = s.entra(cifre=cifre()); s.libera(); c = [post("password", b, g, nuova="una nuova bella lunga 9", ancora="una nuova bella lunga 9")[0] for _ in range(2)]
    c = [s.chiedi("/account/togli", {"gettone": g, "sicuro": "si"}, b=b, ip="203.0.113.9") for _ in range(3)]
    ok("sbagli contati nei freni", bool(s.web.colpi.d))
    # password
    b, g, _ = s.entra(cifre=cifre()); nuova = "una nuova bella lunga 9"
    for cosa, m in {"diverse": {"nuova": nuova, "ancora": nuova + "x"}, "corta": {"nuova": "corta", "ancora": "corta"}, "ripetitiva": {"nuova": "a" * 20, "ancora": "a" * 20}, "col nome": {"nuova": "admin admin admin 1", "ancora": "admin admin admin 1"}}.items():
        s.libera(); ok(f"password {cosa}: no", post("password", b, g, password=PAROLA, codice=cifre(), **m)[0] == 409 and f.read_text() == prima)
    s.libera(); r = post("password", b, g, password=PAROLA, codice=cifre(), nuova=nuova, ancora=nuova); d = leggi()
    ok("password cambiata, il codice resta", r[0] == 303 and d["totp"] == seme and d["sessioni"] != json.loads(prima)["sessioni"] and nuova not in f.read_text())
    ok("vale la nuova, non la vecchia", s.entra(cifre=cifre())[0] is None and s.entra(nuova, cifre())[0])
    b, g, _ = s.entra(nuova, cifre()); s.libera(); r = post("togli", b, g, sicuro="si", password=nuova, codice=cifre()); d = leggi()
    ok("codice tolto con password e codice", r[0] == 303 and "totp" not in d and d["senza_codice"] is True and s.entra(nuova, "")[0])
    # corsa: cambiato dal PC mentre la pagina e' aperta
    b, g, _ = s.entra(nuova, ""); s.libera(); post("prepara", b, g, password=nuova)
    d = leggi() | {"utente": "altro"}; f.write_text(json.dumps(d)); r = s.chiedi("/account/attiva", {"gettone": g, "codice": "123456"}, b=b)
    ok("accesso cambiato dal PC: la pagina non lo riscrive", leggi() == d and r[2] == senza[0][2])
    f.write_text(json.dumps(d | {"utente": "admin"})); b, g, _ = s.entra(nuova, ""); b2, _, _ = s.entra(nuova, "")
    r = post("fuori", b, g); ok("esci da tutti", r[0] == 303 and all(s.chiedi("/account", b=x)[2] == senza[0][2] for x in (b, b2)))
    # disco che non si scrive: niente cambia
    b, g, _ = s.entra(nuova, ""); s.libera(); prima, vera = f.read_text(), sic.scrivi_json
    sic.scrivi_json = lambda *a, **k: (_ for _ in ()).throw(OSError(28, "pieno")); r = post("password", b, g, password=nuova, nuova=PAROLA, ancora=PAROLA); sic.scrivi_json = vera
    ok("disco pieno: errore chiaro, niente cambiato", r[0] == 500 and f.read_text() == prima and testate(r[1]) and "niente è cambiato" in r[2])
    reg = (t / "coda/sicurezza/pannello.log").read_text("utf-8")
    ok("nel registro ogni cambio, mai parole o codici", all(f'"cosa": "{x}"' in reg for x in ("codice_attivato", "password_cambiata", "codice_tolto", "esci_da_tutti")) and "conferma_fallita" in reg and not any(x in reg + s.schermo.getvalue() for x in (PAROLA, nuova, seme)))
    ok("ogni cambio avvisa", s.schermo.getvalue().count("accesso cambiato:") == 3)
    esito()


# ------------------------------------------------------------------ parte «occhi»: Chromium, pagina e operaio veri
def servi():
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    servizi()
    a = os.environ | amb(t)
    for x in ("operaio", "montatore"):
        subprocess.Popen([sys.executable, f"/pannello/{x}.py"], env=a | {"ERRORI_LOG": f"{t}/coda/{x}.log"})
    subprocess.run([sys.executable, "/pannello/web.py"], env={k: v for k, v in a.items() if k not in ("COLLEGAMENTI", "SEGRETI", "GEMINI_API_KEY")})


def occhi():
    from playwright.sync_api import sync_playwright
    t = Path("/dati")
    casa(t, totp=None, senza_codice=True)
    (t / "progetti/faro").mkdir(); (t / "progetti/faro/video.json").write_text(json.dumps({"formato": "short", "titolo": "Il faro", "descrizione": "D", "tag": ["mare"], "scene": [{"tipo": "titolo", "titolo": "Faro", "voce": "Ecco un faro."}]}))
    (t / "pronto").touch()
    foto, guai, casa_ = Path("/foto") if Path("/foto").is_dir() else None, [], "http://localhost:8000"
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate([(360, 740), (1280, 800)]):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
            pg = cx.new_page(); pg.set_default_timeout(20000)
            parla(pg)
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") and "409 (Conflict)" not in m.text else None)      # 409 = «c'e' gia' un progetto», voluto
            pg.on("pageerror", lambda e: guai.append(str(e)))
            pg.on("request", lambda r: None if r.url.startswith(casa_) else guai.append("fuori: " + r.url))

            def vedi(nome):
                pg.wait_for_load_state("load")
                largo = pg.evaluate("document.documentElement.scrollWidth")
                ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                if w < 500:
                    corti = pg.evaluate("[...document.querySelectorAll('button,.bottone,select,textarea,header nav a,input:not([type=hidden],[type=checkbox],[type=radio])')].filter(b=>b.offsetParent&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,80))")
                    ok(f"{w} {nome}: tutto da dito {corti[:2]}", not corti)
                nudi = pg.evaluate("[...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(x=>!x.labels.length).length")
                ok(f"{w} {nome}: ogni campo ha la sua etichetta", nudi == 0)
                foto and pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)
            for _ in range(60):
                try:
                    pg.goto(casa_ + "/"); break
                except Exception:
                    time.sleep(.25)
            guai.clear()
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.click("button"); pg.wait_for_selector("header")
            ok(f"{w} menu", pg.locator("header nav:has(a)").first.locator("a").all_text_contents() == ["Canale", "Progetti sul PC", "Numeri", "Consigli", "Scrivi", "Descrizioni", "Musica", "Collegamenti", "Account", "Aiuto"] and pg.locator(".barra [aria-current]").text_content() == pg.locator(".menu nav [aria-current]").text_content() == "Canale")
            for _ in range(60):                          # il primo quadro dell'operaio
                pg.goto(casa_ + "/collegamenti")
                if pg.locator(".chiavi li").count():
                    break
                time.sleep(.5)
            vedi("collegamenti")
            ok(f"{w} tre riquadri col titolo", pg.locator(".gruppo h2").all_text_contents() == ["Servizi AI", "Immagini e video", "Pubblicazione"] and pg.evaluate("[...document.querySelectorAll('.gruppo')].every(x=>getComputedStyle(x).borderTopWidth==='6px')"))
            pg.click("text=Collega un servizio"); vedi("servizi")
            ok(f"{w} scegli un servizio: tre riquadri", pg.locator(".gruppo").count() == 3)
            pg.goto(casa_ + "/collegamenti/nuovo/cloudflare/chiave"); vedi("cloudflare"); pg.go_back(); pg.wait_for_load_state("load")
            pg.click(".scelte a:has-text('OpenAI')" if giro else ".scelte a:has-text('Gemini')"); vedi("guida")
            pg.click("text=Ho la chiave"); pg.wait_for_selector("[name=chiave]"); pg.wait_for_load_state("load")
            pg.fill("[name=chiave]", CH["claude"]); ok(f"{w} prefisso riconosciuto scrivendo", "Claude" in pg.inner_text("[data-forma]"))
            pg.fill("[name=chiave]", CH["openai" if giro else "gemini"]); ok(f"{w} forma giusta", "Ha la forma" in pg.inner_text("[data-forma]"))
            if giro:
                ok("tetti in vista per chi paga", pg.locator("[name=tetto_giorno]").is_visible())
            else:
                ok("gratuita: niente tetti; a pagamento: si'", not pg.locator("[name=tetto_giorno]").is_visible() and (pg.check("[name=tipo][value=pagamento]"), pg.locator("[name=tetto_giorno]").is_visible())[1])
                pg.check("[name=tipo][value=gratuita]")
            pg.fill("[name=nome]", f"Mia chiave {w}"); pg.fill("[name=password]", PAROLA); vedi("incolla")
            pg.click("button:text('Collega')"); pg.wait_for_selector("h1:text('Collegata')"); vedi("collegata")
            pg.click("button:text('Prova')"); pg.wait_for_selector("h1:text('Funziona')"); vedi("prova")
            pg.click("text=Vedi Mia chiave"); vedi("scheda")
            if giro:                                     # alzare un tetto: conferma, password, salvato davvero
                pg.fill("[name=tetto_giorno]", "0,80"); pg.click("button:text('Salva')"); pg.wait_for_selector("h1:text('Confermi il cambio?')"); vedi("alzare")
                pg.fill("[name=password]", PAROLA); pg.click("button:text('Sì, salva')"); pg.wait_for_selector("h1:text('Salvato')")
                pg.click("text=Torna a"); ok("tetto alzato con la password", pg.input_value("[name=tetto_giorno]") == "0,8")
            # immagini: spegni e riaccendi una fonte, poi una chiave di Pixabay fino alla prova
            for fa, dopo in (("Spegni", "Accendi"), ("Accendi", "Spegni")):
                pg.goto(casa_ + "/collegamenti"); pg.click(f"button:text('{fa} Openverse')"); pg.wait_for_selector("h1:text('Salvato')"); pg.click("text=Torna alle immagini")
                for _ in range(40):
                    if pg.locator(f"button:text('{dopo} Openverse')").count():
                        break
                    time.sleep(.5); pg.reload()
                ok(f"{w} Openverse: {fa.lower()}", pg.locator(f"button:text('{dopo} Openverse')").count() == 1)
                giro or vedi("immagini_" + fa.lower())
            if not giro:
                pg.goto(casa_ + "/collegamenti/nuovo/pixabay"); vedi("pixabay_guida"); pg.click("text=Ho la chiave"); pg.wait_for_selector("[name=chiave]"); pg.fill("[name=chiave]", PIX)
                pg.fill("[name=nome]", "Le mie foto"); pg.fill("[name=password]", PAROLA); vedi("pixabay_incolla"); pg.click("button:text('Collega')"); pg.wait_for_selector("h1:text('Collegata')")
                pg.click("button:text('Prova')"); pg.wait_for_selector("h1:text('Funziona')"); vedi("pixabay_prova"); pg.click("text=Vedi Le mie foto"); vedi("pixabay_scheda")
                ok("Pixabay: niente tetti ne' modelli nella scheda", not pg.locator("[name=tetto_giorno]").count() and not pg.locator("button:text('modelli')").count())
                pg.goto(casa_ + "/collegamenti"); vedi("collegamenti_pieni"); ok("Pixabay sta fra le immagini, senza chiave in vista", "Le mie foto" in pg.inner_text("#immagini") and PIX not in pg.content())
                pg.goto(casa_ + "/collegamenti/nuovo"); vedi("servizi_pieni"); ok("Pixabay: spunta «Già collegato»", "Già collegato" in pg.inner_text("a[href='/collegamenti/nuovo/pixabay']"))
                pg.goto(casa_ + "/scrivi"); ok("Pixabay non finisce fra chi scrive i testi", "Le mie foto" not in pg.inner_text("[name=chi]"))
            pg.goto(casa_ + "/aiuto"); vedi("aiuto"); pg.goto(casa_ + "/v/faro"); vedi("senza_voce"); ok(f"{w} manca la voce: si legge quante letture", "letture della voce" in pg.inner_text(".ora") or "lettura della voce" in pg.inner_text(".ora"))
            pg.goto(casa_ + "/numeri"); vedi("numeri_ai")
            # la bozza: esco, torno, e il testo c'e'
            pg.goto(casa_ + "/scrivi"); pg.fill("[name=argomento]", "Una bozza lunga"); pg.wait_for_timeout(600); pg.goto(casa_ + "/")
            ok(f"{w} canale: la bozza e' in vista", "Una bozza lunga" in pg.inner_text("[data-fogli]")); vedi("bozza_canale"); pg.goto(casa_ + "/scrivi")
            ok(f"{w} Scrivi: la bozza e' rimessa, e lo dice", pg.input_value("[name=argomento]") == "Una bozza lunga" and "Ho rimesso" in pg.inner_text(".bozza")); vedi("bozza")
            pg.click(".bozza button"); pg.goto(casa_ + "/"); ok(f"{w} buttata: non torna", not pg.inner_text("[data-fogli]").strip()); pg.goto(casa_ + "/scrivi"); ok(f"{w} e il modulo e' vuoto", pg.input_value("[name=argomento]") == "")
            pg.fill("[name=argomento]", "Perche' il cielo e' blu"); pg.select_option("[name=chi]", index=pg.evaluate(f"[...document.querySelector('[name=chi]').options].findIndex(o=>o.text.startsWith('Mia chiave {w}'))")); vedi("scrivi")
            pg.click("button:text('Scrivi il copione')"); pg.wait_for_selector("[data-foglio]"); ok(f"{w} avviso di rileggere", "Rileggi tutto" in pg.inner_text("main")); vedi("foglio")
            nome = f"cielo_{w}"; cas = pg.get_by_label("Invito finale: iscriviti e metti mi piace")
            ok(f"{w} invito finale: accesa di serie", cas.is_checked())
            pg.fill("[name=s5_voce]", "Ci vediamo domani."); pg.fill("[name=s5_titolo]", "A domani"); pg.fill("[name=s5_sotto]", "")
            cas.scroll_into_view_if_needed(); pg.set_viewport_size({"width": 390 if w < 500 else w, "height": h}); foto and pg.screenshot(path=foto / f"{w}_casella_invito.png"); pg.set_viewport_size({"width": w, "height": h})
            pg.evaluate("k=>{const b=JSON.parse(localStorage.getItem(k));delete b.testi.invito;localStorage.setItem(k,JSON.stringify(b))}", (pg.wait_for_timeout(500), "foglio:" + pg.get_attribute("#foglio", "data-bozza"))[1]); pg.reload()
            ok(f"{w} bozza di prima della casella: il testo torna, la casella resta accesa", pg.input_value("[name=s5_voce]") == "Ci vediamo domani." and cas.is_checked())
            cas.uncheck(); pg.wait_for_timeout(500); pg.reload(); ok(f"{w} casella spenta: la bozza lo ricorda", not cas.is_checked()); cas.check()
            pg.fill("[name=titolo]", f"Il cielo corretto {w}"); pg.fill("[name=nome]", "faro"); pg.click("button:text('Salva soltanto'):visible")
            pg.wait_for_selector("[name=sopra]"); ok(f"{w} sopra uno esistente: chiede, e tiene le correzioni", pg.input_value("[name=titolo]") == f"Il cielo corretto {w}" and json.loads((t / "progetti/faro/video.json").read_text())["titolo"] == "Il faro"); vedi("sostituire")
            pg.fill("[name=nome]", nome); pg.click("button:text('Salva soltanto'):visible"); pg.wait_for_selector("h1:text('Salvato')"); vedi("salvato")
            d = json.loads((t / f"progetti/{nome}/video.json").read_text("utf-8")); ok(f"{w} invito tolto a mano e casella accesa: torna in fondo, e la pagina lo dice", len(d["scene"]) == 6 and "iscriviti" in d["scene"][5]["voce"] and d["scene"][4]["voce"] == "Ci vediamo domani." and "Ho aggiunto l'invito finale, scena 6" in pg.inner_text("main"))
            ok(f"{w} salvato: nessuna bozza resta", pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('foglio:')).length") == 0)
            ok(f"{w} progetto su disco, corretto a mano", json.loads((t / f"progetti/{nome}/video.json").read_text("utf-8"))["titolo"] == f"Il cielo corretto {w}")
            pg.click("a:text('Apri il video')"); ok(f"{w} compare fra i video", f"Il cielo corretto {w}" in pg.inner_text("main"))
            def di_nuovo(n_, **campi):                     # una versione nuova dello stesso progetto, dal foglio
                pg.goto(casa_ + f"/scrivi/progetto/{nome}"); pg.fill("[name=nome]", n_); [pg.fill(f"[name={k}]", x) for k, x in campi.items()]
                spenta = "s6_voce" in campi and cas.uncheck() is None; pg.click("button:text('Salva soltanto'):visible"); pg.wait_for_selector("h1:text('Salvato')"); vedi("salvato_spenta" if spenta else "salvato_titolo")
                return json.loads((t / f"progetti/{n_}/video.json").read_text("utf-8"))["scene"], pg.inner_text("main")
            u, x = di_nuovo(f"titolo_{w}", titolo="Il mare di notte"); ok(f"{w} titolo cambiato: l'invito cita quello nuovo, e la pagina lo dice", "«Il mare di notte»" in u[5]["voce"] and "«Il mare di notte»" in u[5]["sotto"] and "l'ho aggiornato" in x)
            u, x = di_nuovo(f"lava_{w}", s6_titolo="Lava la moka", s6_sotto="", s6_voce="Ricorda di lavare bene la moka con acqua calda. Iscriviti al canale."); ok(f"{w} casella spenta, l'ultima scena dice anche altro: resta intera, e la pagina non dice di averla tolta", len(u) == 6 and "acqua calda" in u[5]["voce"] and "ho tolto" not in x and "nella scena 6 si invita ancora" in x)
            pg.goto(casa_ + f"/scrivi/progetto/{nome}"); pg.click("button:text('Traduci tutto')"); pg.wait_for_url("**/ai/**"); pg.wait_for_selector("[data-foglio]"); ok(f"{w} tradotto, con un nome nuovo {pg.input_value('[name=nome]')} {pg.input_value('[name=titolo]')} {pg.inner_text('.prima,.allarme')[:200]}", pg.input_value("[name=nome]") == nome + "_en" and pg.input_value("[name=titolo]").startswith("Text"))
            if giro:                                     # togli: due passi e la password
                pg.goto(casa_ + "/collegamenti"); pg.click("text=Mia chiave 1280"); pg.click("button:text('Togli questa chiave')"); vedi("togli")
                pg.fill("[name=password]", PAROLA); pg.click("button:text('Sì, togli')"); pg.wait_for_selector("h1:text('Chiave tolta')")
                pg.goto(casa_ + "/collegamenti"); ok("tolta dall'elenco", "Mia chiave 1280" not in pg.inner_text("main"))
            pg.goto(casa_ + "/account"); vedi("account"); pg.fill("form[action='/account/prepara'] [name=password]", PAROLA); pg.click("button:text('Attiva il codice')"); pg.wait_for_selector("svg.qr"); vedi("codice"); ok(f"{w} codice dal telefono: aprire l'app o copiare", pg.locator("a[href^='otpauth:']").is_visible() and pg.locator("[data-copia]").is_visible())
            try:
                import cv2, numpy as np
                im = cv2.imdecode(np.frombuffer(pg.locator("svg.qr").screenshot(), np.uint8), 0)
                letto = [cv2.QRCodeDetector().detectAndDecode(cv2.resize(im, None, fx=k, fy=k))[0] for k in (1, 1.5, 2, 3)]
                ok(f"{w} il disegno si inquadra", any(x.endswith(pg.inner_text(".chiave").replace(" ", "")) for x in letto if x))
            except ImportError:
                pass
            pg.click("text=Lascia stare")
            pg.goto(casa_ + "/scrivi"); pg.fill("[name=argomento]", "Da non lasciare in giro"); pg.wait_for_timeout(600)
            pg.click("button:text('Esci'):not(.piano)"); pg.wait_for_selector("[name=utente]"); ok(f"{w} «Esci» toglie le bozze dal browser", pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('foglio:')).length") == 0); cx.close()
        br.close()
    ok(f"console pulita, niente richieste esterne {guai[:4]}", not guai)
    ok(f"nessuna chiave in chiaro su disco {chiaro(t)}", not chiaro(t))
    esito()


# ------------------------------------------------------------------ dal PC
def fuori(io=__file__):
    pannello, app = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve(), QUI.parent / "app"
    tmp, sigla = Path(tempfile.mkdtemp(prefix="collegamenti_prova")), f"collegamenti_prova_{os.getpid()}"
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
              "-v", f"{pannello}:/pannello:ro", "-v", f"{QUI}:/tests:ro", "-v", f"{app}:/app:ro"]
    parti = os.environ.get("PARTI", "motori corsia pagine conto occhi").split()

    def parte(nome, immagine, *altro):
        return subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, f"/tests/{Path(io).name}", nome],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    pezzi, tot = {}, [0, 0]
    try:
        for x in parti:
            if x == "occhi":
                parte("servi", PAGINA, "--network", "none", "-v", f"{tmp}:/dati")
                for _ in range(100):
                    if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_servi"], capture_output=True, text=True).stdout.strip() == "true":
                        break
                    time.sleep(.2)
                pezzi[x] = parte(x, STUDIO, "--network", f"container:{sigla}_servi", "-v", f"{tmp}:/dati", *(["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []))
            else:
                pezzi[x] = parte(x, PAGINA if x in ("pagine", "pagina", "conto") else STUDIO, "--network", "none")
        for nome, p in pezzi.items():
            o = p.communicate(timeout=int(os.environ.get("TEMPO", 480)))[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{nome}: {u[0] if u else 'NON FINITO'}")
            if p.returncode or not u:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-6000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
    finally:
        for x in (*parti, "servi"):
            subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{tot[0]}/{tot[1]} verdi")
    sys.exit(tot[0] != tot[1])


if __name__ == "__main__":
    parte_ = {"motori": motori, "corsia": corsia, "pagine": pagine, "conto": conto, "servi": servi, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)
    try:
        parte_()
    except Exception:                                    # la pagina mette un suo excepthook, che scrive nel registro finto: qui l'errore si deve vedere
        import traceback
        traceback.print_exc(); sys.exit(1)
