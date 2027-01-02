"""«Segnala un problema», dal PC:  python tests/collaudo_segnala.py  (un minuto; immagini: PANNELLO_IMG e STUDIO come collaudo_pannello.py).
Due parti in container senza rete: «dentro» (raccoglitore vero, pagina vera e corsia dell'operaio nello stesso processo) e «occhi» (le pagine salvate, a 360 e 1280 con Chromium)."""
import contextlib, html, http.client, io, json, logging, os, re, socket, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode
QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI))
from collaudo_pannello import PAGINA, PAROLA, STUDIO, accesso, ambiente, codice, dati, esito, ok

HEADER = ("strict-transport-security", "content-security-policy", "x-content-type-options", "referrer-policy", "permissions-policy")
# finti, spezzati perche' chi cerca segreti nel repo non li scambi per veri
BOT, CHIAVE, LUNGO = "123456789:" + "Finto_Gettone-" * 3, "sk-" + "finta0123456789abcdef", "Zz9" * 14
SPORCO = ("Il faro non si monta SEGNOBUONO\nscrivi a nome.cognome@posta.example da 203.0.113.7 e 2001:db8::17\n"
          "file C:\\Users\\tizia bianchi\\Video\\faro.mp4\nin /home/tizia/progetti/faro/video.json e uscite/faro/video.mp4\n"
          f"bot {BOT} chiave {CHIAVE} password: cavallo99 {LUNGO}\nhttps://utente:parolina@sito.example/a?token=abcdef123\n"
          "\\\\nas\\film\\segreto.mkv file:///home/tizia/x rete 192.168.1.20 a\u202eb\u200bc\x07 fine <script>x</script>")
PEZZI = ("nome.cognome", "posta.example", "203.0.113.7", "2001:db8", "Users", "tizia", "uscite/faro", "Finto_Gettone", "finta0123", "cavallo99", LUNGO, "utente:", "parolina", "abcdef123", "segreto.mkv",
         "192.168.1.20", "\u202e", "\u200b", "\x07")


def servi(classe, cosa):
    s = classe(("127.0.0.1", 0), cosa)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, s.server_address[1]


def chiama(porta, metodo, via, corpo=None, **h):
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=40)
    c.request(metodo, via, corpo, {k.replace("_", "-"): v for k, v in h.items()})
    r = c.getresponse()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read().decode("utf-8", "replace")


def grezzo(porta, byte, aspetta=8):
    s = socket.create_connection(("127.0.0.1", porta), timeout=aspetta)
    s.sendall(byte)
    r = b""
    try:
        while p := s.recv(4096):
            r += p
    except OSError:
        pass
    return r


def raccoglitore(t):
    import server as S
    S.CARTELLA = t / "raccolte"; S.CARTELLA.mkdir()
    detto = []

    class Tg(BaseHTTPRequestHandler):
        def do_POST(self):
            detto.append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
            self.send_response(200); self.end_headers()

        def log_message(self, *_):
            pass
    _, tg = servi(ThreadingHTTPServer, Tg)
    S.TOKEN, S.CHAT, S.TELEGRAM = BOT, "12345", f"http://127.0.0.1:{tg}"
    schermo = io.StringIO()
    with contextlib.redirect_stdout(schermo), contextlib.redirect_stderr(schermo):
        _, p = servi(S.Servente, S.Chi)
        manda = lambda testo, **h: chiama(p, "POST", "/segnala", testo.encode() if isinstance(testo, str) else testo, **h)
        risposte = {}
        risposte["salute"] = chiama(p, "GET", "/salute")
        risposte["buona"] = manda("Studio Video - SEGRETOTESTO\u202e\u200b\x00\x1b[31m\nriga", cf_connecting_ip="198.51.100.9", x_forwarded_for="198.51.100.9")
        f = next(S.CARTELLA.glob("*.txt"))
        numero = json.loads(risposte["buona"][2])["numero"]
        ok("raccoglitore: file col numero, senza controlli ne' bidi", f.name.endswith(f"_{numero}.txt") and f.read_text("utf-8") == "Studio Video - SEGRETOTESTO[31m\nriga\n")
        risposte["inizio"] = manda("Altro programma")
        risposte["utf8"] = manda(b"Studio Video \xff")
        risposte["grande"] = manda("Studio Video " + "a" * 40000)
        risposte["via"] = chiama(p, "GET", "/")
        risposte["metodo"] = chiama(p, "GET", "/segnala")
        risposte["put"] = chiama(p, "PUT", "/salute")
        risposte["inventato"] = chiama(p, "BREW", "/segnala")
        risposte["testa"] = chiama(p, "HEAD", "/niente")
        attesi = {"salute": 200, "buona": 200, "inizio": 400, "utf8": 400, "grande": 413, "via": 404, "metodo": 405, "put": 405, "inventato": 405, "testa": 404}
        ok(f"raccoglitore: codici {[r[0] for r in risposte.values()]}", {k: r[0] for k, r in risposte.items()} == attesi)
        ok("raccoglitore: 5 header e Server senza versione su ogni risposta", all(all(h in r[1] for h in HEADER) and r[1]["server"] == "segnalazioni" for r in risposte.values()))
        storte = [grezzo(p, x).lower() for x in (b"boh\r\n\r\n", b"GET /" + b"a" * 70000 + b" HTTP/1.1\r\n\r\n", b"GET /salute HTTP/9.9\r\n\r\n", b"GET /salute HTTP/1.1\r\n" + b"x: y\r\n" * 150 + b"\r\n")]
        ok("raccoglitore: anche le richieste malformate hanno i header e niente ripetuto", all(all(h.encode() + b":" in r for h in HEADER) and b"python" not in r and b"boh" not in r and b"aaaa" not in r for r in storte))
        ok("raccoglitore: la salute non si vede dalla strada pubblica", chiama(p, "GET", "/salute", cf_ray="x")[0] == 404)
        grossi = grezzo(p, b"GET /salute HTTP/1.1\r\n" + (b"x: " + b"a" * 9000 + b"\r\n") * 2 + b"\r\n")
        ok("raccoglitore: header oltre 16 KB in tutto, 431", grossi.split(b" ")[1:2] == [b"431"])
        nuda = grezzo(p, b"GET /salute\r\n\r\n").lower()
        ok("raccoglitore: anche senza versione HTTP ci sono i header", all(h.encode() + b":" in nuda for h in HEADER))
        S.colpi.clear()
        c = [manda("Studio Video x")[0] for _ in range(12)]
        ok(f"raccoglitore: dieci al minuto, poi 429 {c}", c == [200] * 10 + [429] * 2)
        S.colpi.clear(); S.AL_GIORNO = 11
        ok("raccoglitore: tetto del giorno, 503 e salute che lo dice", manda("Studio Video x")[0] == 503 and chiama(p, "GET", "/salute")[0] == 503)
        S.AL_GIORNO, S.BYTE = 100, 10
        ok("raccoglitore: tetto dei byte", manda("Studio Video x")[0] == 503)
        S.BYTE = 10 ** 7
        os.utime(f, (time.time() - 181 * 86400,) * 2)
        S.pota()
        ok("raccoglitore: dopo 180 giorni via", not f.exists())
        fine = time.time() + 5
        while len(detto) < 10 and time.time() < fine:
            time.sleep(.05)
        time.sleep(.5)
        ok(f"raccoglitore: avviso col solo numero, al piu' 10 l'ora ({len(detto)})", len(detto) == 10 and all(re.fullmatch(r"Studio Video: nuova segnalazione [A-Z0-9]{6}", d["text"]) for _, d in detto))
        S.colpi.clear(); S.Chi.timeout, S.SECONDI_IN_TUTTO = 10, 2
        prima = time.time()
        grezzo(p, b"POST /segnala HTTP/1.1\r\nContent-Length: 100\r\n\r\nStu")
        ok(f"raccoglitore: chi non finisce viene chiuso ({time.time() - prima:.1f} s)", time.time() - prima < 5)
        S.SECONDI_IN_TUTTO = 20
        aperte = [socket.create_connection(("127.0.0.1", p)) for _ in range(S.INSIEME)]
        time.sleep(.5)
        ok("raccoglitore: oltre le connessioni insieme si chiude", grezzo(p, b"GET /salute HTTP/1.1\r\n\r\n", 3) == b"")
        [s.close() for s in aperte]; time.sleep(.5)
    scritto = schermo.getvalue()
    ok("raccoglitore: nel registro niente testo, IP ne' token", "SEGRETOTESTO" not in scritto and "198.51" not in scritto and "127.0.0.1" not in scritto and BOT not in scritto)
    S.colpi.clear()
    return S, p


def dentro():
    t = Path(tempfile.mkdtemp())
    dati(t)
    os.environ.update(ambiente(t))
    os.environ.pop("SEGNALAZIONI_URL", None)
    accesso(t / "segreti_pannello/pannello.json", totp=None, senza_codice=True)
    sys.path[:0] = ["/pannello", "/segnalazioni"]
    registro = io.StringIO()
    logging.basicConfig(stream=registro, level=logging.DEBUG)
    S, porta_r = raccoglitore(t)
    import segnala

    # ---- indirizzo ----
    def url(u):
        os.environ["SEGNALAZIONI_URL"] = u
        return segnala.indirizzo()
    no = ["", "http://x.example/segnala", "https://u:p@x.example/s", "https://u@x.example/s", "https:///s", "https://x.example/s?k=1", "https://x.example/s#a", "https://x.example/s?", "https://x.example:abc/s",
          "ftp://x.example", "https://x.exa mple/s", "https://x.example\\@y.example/s", "javascript:alert(1)", "https://[::1/s"]
    ok("indirizzo: si' solo https pulito", url("https://raccolta.invalid/segnala") and all(url(u) is None for u in no) or print([u for u in no if url(u)]))
    os.environ.pop("SEGNALAZIONI_URL")

    # ---- pulizia ----
    p = segnala.pulisci(SPORCO)
    ok("pulizia: i finti segreti non restano", all(x not in p for x in PEZZI) or print([x for x in PEZZI if x in p], p))
    ok("pulizia: il resto resta, e rifarla non cambia", "Il faro non si monta SEGNOBUONO" in p and "<script>x</script>" in p and segnala.pulisci(p) == p or print(repr(p), repr(segnala.pulisci(p))))
    innocuo = "Alle 12:34:56 il video 3/10 si ferma su Windows 11 (26300.1).\nVedi https://sito.example/pagina/due"
    ok("pulizia: un testo normale non si tocca", segnala.pulisci(innocuo) == innocuo or print(repr(segnala.pulisci(innocuo))))
    for nome, x in (("punti", "a." * 5000), ("chiocciole", "a@" * 5000), ("barre", "/a" * 5000), ("due punti", "a:" * 5000), ("disco", "C:\\" * 3000), ("lungo", "a" * 10_000_000), ("gruppi esadecimali", "a:a:a:" + "a" * 60 + "g"), ("ora e codice", "12:34:56 " + "deadbeef" * 40 + "_")):
        prima = time.time()
        r = segnala.pulisci(x)
        ok(f"pulizia ostile «{nome}»: {time.time() - prima:.2f} s", time.time() - prima < 5 and len(r) <= 3 * segnala.MASSIMO)

    ip = [x for x in ("fe80::1ff:fe23:4567:890a", "2001:db8:85a3:0:0:8a2e:370:7334", "2001:db8:85a3::8a2e:370:7334", "a:b:c::d") if segnala.pulisci(f"ip {x} fine") not in ("ip <ip> fine", "ip [tolto] fine")]      # «[tolto]»: preso prima dal filtro dei segreti
    ok(f"pulizia: IPv6 tolti {ip}", not ip)
    scappati = [x for x in ("perciò@posta.example", "a.b@città.example", "tizio%40posta.example", "errore:/home/tizio/x/y", "`/home/tizio/x/y`", ",/home/tizio/x/y", ">/home/tizio/x/y",
                            "{/home/tizio/x/y}", "%USERPROFILE%\\Desktop\\tizio", "$HOME/tizio/x", "\\Users\\tizio\\Video", "password è tizio99", "api key: tizio-1234", "https://x.example/a?key=tizio123")
                if "tizio" in (y := segnala.pulisci(x)) or "perci" in y or "a.b" in y or segnala.pulisci(y) != y]
    ok(f"pulizia: forme che scappavano {scappati}", not scappati)
    lungo = segnala.pulisci("a@b.example " * 300 + "c@d.co " * 300)
    ok(f"pulizia: allungata dalle sostituzioni resta nel tetto ({len(lungo)}) e non cambia piu'", len(lungo) <= segnala.MASSIMO and segnala.pulisci(lungo) == lungo)

    # ---- pagina e operaio veri ----
    import uvicorn
    import web, corsia, segnala_pagina, comune
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); porta_p = sock.getsockname()[1]
    u = uvicorn.Server(uvicorn.Config(web.app, log_config=None, access_log=False, server_header=False, proxy_headers=False, ws="none"))
    threading.Thread(target=u.run, args=([sock],), daemon=True).start()
    while not u.started:
        time.sleep(.05)
    O = "http://localhost:8000"
    st, h, _ = chiama(porta_p, "POST", "/accesso", urlencode({"utente": "admin", "password": PAROLA}), Origin=O, Host="localhost:8000", content_type="application/x-www-form-urlencoded")
    cookie = "; ".join(x.split(";")[0] for x in h.get("set-cookie", "").split(", ") if "=" in x.split(";")[0])
    vedi = lambda via: chiama(porta_p, "GET", via, Cookie=cookie, Host="localhost:8000")
    gettone = re.search(r'name="gettone" value="([^"]+)"', vedi("/aiuto")[2])[1]

    def posta(via, campi, origine=O, g=None):
        h = {"Cookie": cookie, "Host": "localhost:8000", "content_type": "application/x-www-form-urlencoded"} | ({"Origin": origine} if origine else {})
        return chiama(porta_p, "POST", via, urlencode({"gettone": gettone if g is None else g} | campi), **h)
    ok("dentro", st == 303 and vedi("/aiuto")[0] == 200)
    ok("senza variabile: 404 su tutte le rotte", [vedi("/segnala")[0], posta("/segnala", {"testo": "x"})[0], posta("/segnala/invia", {"testo": "x"})[0]] == [404, 404, 404])
    ok("senza variabile: nessuna voce", all("/segnala" not in vedi(v)[2] and "Segnala un problema" not in vedi(v)[2].split("SEGNALAZIONI_")[0] for v in ("/aiuto", "/progetti")))
    os.environ["SEGNALAZIONI_URL"] = "http://raccolta.invalid/segnala"
    ok("variabile in http: come non ci fosse", vedi("/segnala")[0] == 404)
    os.environ["SEGNALAZIONI_URL"] = "https://raccolta.invalid/segnala"
    casa, aiuto = vedi("/progetti")[2], vedi("/aiuto")[2]
    ok("con la variabile: piè di pagina e voce in Aiuto", '<a href="/segnala?da=/progetti">Segnala un problema</a>' in casa and 'id="segnala"' in aiuto)
    ok("della pagina di un progetto passa solo la sezione", '/segnala?da=/v"' in vedi("/v/pronto")[2])
    st, h, form = vedi("/segnala?da=/progetti")
    ok("modulo: CSP di sempre, niente on*=, header", st == 200 and "script-src 'nonce-" in h["content-security-policy"] and not re.search(r"<[^>]+\son\w+=", form) and all(x in h for x in HEADER) and 'name="da" value="/progetti"' in form)
    ok("provenienza storta: vuota", all('name="da" value=""' in vedi("/segnala?" + urlencode({"da": x}))[2] for x in ("https://evil.example", "//evil.example", '/"><b>')))
    fuori_ = chiama(porta_p, "GET", "/segnala", Host="localhost:8000")[2]
    ok("senza sessione: la porta di sempre", fuori_ == chiama(porta_p, "GET", "/nientedeltutto", Host="localhost:8000")[2] and "Segnala" not in fuori_)
    for via in ("/segnala", "/segnala/invia"):
        ok(f"{via}: gettone sbagliato 403", posta(via, {"testo": "x"}, g="falso")[0] == 403)
        ok(f"{via}: Origin estraneo o assente 403", posta(via, {"testo": "x"}, "https://evil.example")[0] == 403 and posta(via, {"testo": "x"}, None)[0] == 403)
    ok("testo enorme: 413", posta("/segnala", {"testo": "a" * 200_000})[0] == 413)
    st, _, x = posta("/segnala", {"testo": "🙂" * 4000})
    ok("4000 emoji passano", st == 200 and "Anteprima" in x)

    def anteprima(testo, da="/progetti"):
        x = posta("/segnala", {"testo": testo, "da": da})[2]
        pre = re.search(r'<pre class="anteprima">(.*?)</pre>', x, re.S)
        campi = dict((k, html.unescape(v)) for k, v in re.findall(r'name="(testo|da|data)" value="([^"]*)"', x.split('action="/segnala/invia"')[1].split("</form>")[0]))
        return x, html.unescape(pre[1]), campi
    pagina_ant, visto, campi = anteprima(SPORCO.replace("\n", "\r\n"))
    ok("anteprima: ripulita e intestata", visto.startswith("Studio Video - segnalazione\nData: ") and "\nPagina: /progetti\n" in visto and all(x not in pagina_ant for x in PEZZI if x != "tizia") and "<script>x" not in pagina_ant)

    # l'operaio: la corsia vera, senza il resto
    fine, fermo = threading.Event(), threading.Event()
    comune.ESITI.mkdir(exist_ok=True)
    c = corsia.Corsia(fine, lambda nome: False)

    def operaio():
        while not fine.is_set():
            comune.scrivi_json(comune.ESITI / "battito.json", {"ora": time.time()})
            fermo.is_set() or c.prendi(lambda a: True)
            time.sleep(.1)
    ok("operaio spento: lo dice e il testo resta", (lambda x: "operaio è spento" in x and "SEGNOBUONO" in x.split("<textarea")[1])(posta("/segnala/invia", campi)[2]))
    threading.Thread(target=operaio, daemon=True).start()
    time.sleep(.3)
    vera = segnala.indirizzo
    verso = lambda porta: setattr(segnala, "indirizzo", lambda: f"http://127.0.0.1:{porta}/segnala")      # il raccoglitore di prova non ha https
    verso(porta_r)
    prima = set(S.CARTELLA.glob("*.txt"))
    x = posta("/segnala/invia", campi | {"testo": campi["testo"].replace("\n", "\r\n")})[2]
    nuovi = set(S.CARTELLA.glob("*.txt")) - prima
    arrivato = nuovi and next(iter(nuovi)).read_text("utf-8")
    ok("invio: mandata, col numero", "<h1>Mandata</h1>" in x and len(nuovi) == 1 and next(iter(nuovi)).stem[-6:] in x or print(x[-600:]))
    ok("invio: arriva esattamente l'anteprima", arrivato == visto + "\n" or print(repr(arrivato), repr(visto)))
    ok("invio: nessun segreto finto arriva", arrivato and all(x not in arrivato for x in PEZZI))
    n = len(list(S.CARTELLA.glob("*.txt")))
    x = posta("/segnala/invia", campi | {"testo": "cambiato: " + CHIAVE})[2]
    ok("testo diverso da quello visto: torna l'anteprima, non parte", "<h1>Anteprima</h1>" in x and CHIAVE not in x and len(list(S.CARTELLA.glob("*.txt"))) == n)
    ok("data cambiata: idem", "<h1>Anteprima</h1>" in posta("/segnala/invia", campi | {"data": "2020-01-01\nX: y"})[2] and len(list(S.CARTELLA.glob("*.txt"))) == n)
    x = posta("/segnala", campi | {"cambia": "1"})[2]
    ok("«Modifica» riporta il testo nel modulo", "SEGNOBUONO" in x.split("<textarea")[1])

    def non_parte(frase):
        segnala_pagina.frequenza = web.Finestra(5, 3600)
        x = posta("/segnala/invia", campi)[2]
        return frase in x and "SEGNOBUONO" in x.split("<textarea")[-1] and "<textarea" in x or print(frase, re.findall(r'role="alert">.{0,300}', x, re.S))
    finti = {"arrivi": 0, "modo": 302}

    class Finto(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            finti["arrivi"] += 1
            m = finti["modo"]
            if m == "lento":
                time.sleep(3)
            self.send_response(200 if m in ("lento", "enorme", "strano") else m)
            if m == 302:
                self.send_header("Location", f"http://127.0.0.1:{porta_r}/segnala")
            self.end_headers()
            with contextlib.suppress(OSError):
                self.wfile.write(b'{"numero": "' + b"A" * 100_000 + b'"}' if m == "enorme" else b'{"numero": "<b>"}')

        do_GET = do_POST

        def log_message(self, *_):
            pass
    _, porta_f = servi(ThreadingHTTPServer, Finto)
    verso(porta_f)
    ok("rimando: non seguito", non_parte("(302)") and len(list(S.CARTELLA.glob("*.txt"))) == n and finti["arrivi"] == 1)
    finti["modo"] = 429
    ok("429: troppe", non_parte("troppe segnalazioni"))
    finti["modo"] = 500
    ok("500", non_parte("(500)"))
    finti["modo"] = "enorme"
    ok("risposta enorme: rifiutata", non_parte("modo strano"))
    finti["modo"] = "strano"
    ok("numero storto: rifiutato", non_parte("modo strano"))
    finti["modo"] = "lento"
    ok("risposta lenta: tempo breve", "in tempo" in segnala.invia(f"http://127.0.0.1:{porta_f}/s", "x", 1)["errore"])
    verso(1)
    ok("raccoglitore giu'", non_parte("non si raggiunge"))
    verso(porta_r); S.colpi.clear()
    fermo.set(); time.sleep(.3); segnala_pagina.ATTESA = 1
    ok("operaio impegnato: ritirata dalla fila", non_parte("operaio è impegnato") and not list(comune.RICHIESTE_AI.glob("*.json")))
    fermo.clear(); time.sleep(.5); segnala_pagina.ATTESA = 30
    ok("e non parte dopo", len(list(S.CARTELLA.glob("*.txt"))) == n)
    segnala_pagina.frequenza = web.Finestra(5, 3600)
    r = [posta("/segnala/invia", campi)[2] for _ in range(6)]
    ok("cinque invii l'ora, poi no", all("<h1>Mandata</h1>" in x for x in r[:5]) and "Riprova fra un" in r[5])
    segnala.indirizzo = vera
    os.environ.pop("SEGNALAZIONI_URL")
    ok("operaio senza indirizzo: non parte", segnala.dal_modulo(segnala.componi("x", "2027-01-01", ""))["ok"] is False)
    os.environ["SEGNALAZIONI_URL"] = "https://raccolta.invalid/segnala"
    ok("operaio: solo messaggi nella forma giusta", segnala.dal_modulo("ciao")["ok"] is False and segnala.dal_modulo(None)["ok"] is False and segnala.dal_modulo(segnala.componi("x" * 30000, "a", ""))["ok"] is False)
    disco = "".join(f.read_text("utf-8", "replace") for f in (t / "coda").rglob("*") if f.is_file())
    ok("il testo non resta in code, esiti ne' registri", "SEGNOBUONO" not in disco and "SEGNOBUONO" not in registro.getvalue() and '"segnala"' in disco)
    if Path("/fuori").is_dir():
        for nome, x in (("progetti", vedi("/progetti")[2]), ("aiuto", vedi("/aiuto")[2]), ("modulo", vedi("/segnala")[2]), ("anteprima", anteprima(SPORCO)[0])):
            (Path("/fuori") / f"{nome}.html").write_text(x, "utf-8")
    fine.set()
    esito()


def occhi():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for w in (360, 1280):
            pg = br.new_page(viewport={"width": w, "height": 740})

            def serve(r):
                nome = r.request.url.split("/", 3)[3]
                f = Path("/pannello/statici") / nome[2:] if nome.startswith("s/") else Path("/fuori") / nome
                r.fulfill(body=f.read_bytes(), content_type={"css": "text/css", "html": "text/html", "png": "image/png", "svg": "image/svg+xml", "woff2": "font/woff2", "js": "text/javascript"}[f.suffix[1:]]) if f.is_file() else r.abort()
            pg.route("**/*", serve)
            for nome in ("progetti", "aiuto", "modulo", "anteprima"):
                pg.goto(f"http://prova.test/{nome}.html")
                largo = pg.evaluate("document.documentElement.scrollWidth")
                ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                if nome in ("progetti", "aiuto"):
                    alto = pg.evaluate("document.querySelector('footer.sotto a').offsetHeight")
                    ok(f"{w} {nome}: voce in fondo da dito ({alto})", alto >= 44)
                else:
                    corti = pg.evaluate("[...document.querySelectorAll('main button')].filter(b=>b.offsetHeight<44).length")
                    ok(f"{w} {nome}: bottoni da dito", corti == 0)
                if w == 360:
                    pg.screenshot(path=f"/fuori/360_{nome}.png", full_page=True)
    esito()


def fuori():
    casa = QUI.parent
    tmp = Path(os.environ.get("FOTO") or Path(tempfile.gettempdir()) / f"segnala_{os.urandom(4).hex()}").resolve()
    tmp.mkdir(parents=True, exist_ok=True); tmp.chmod(0o777)
    male = 0
    for nome, immagine in (("dentro", PAGINA), ("occhi", STUDIO)):
        male |= subprocess.run(["docker", "run", "--rm", "--name", f"segnala_prova_{os.getpid()}_{nome}", "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
                                "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTHONUNBUFFERED=1",
                                "-v", f"{casa / 'pannello'}:/pannello:ro", "-v", f"{casa / 'tests'}:/tests:ro", "-v", f"{casa / 'segnalazioni'}:/segnalazioni:ro", "-v", f"{tmp}:/fuori",
                                "--entrypoint", "python", immagine, "/tests/collaudo_segnala.py", nome], env=os.environ | {"MSYS_NO_PATHCONV": "1"}).returncode
    print("pagine e foto in", tmp)
    sys.exit(male != 0)


if __name__ == "__main__":
    {"dentro": dentro, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
