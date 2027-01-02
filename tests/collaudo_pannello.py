"""Dashboard, dal PC:  python tests/collaudo_pannello.py  (circa sei minuti; servono le immagini youtube-pannello e youtube-studio).
Lancia insieme undici parti in container senza segreti e (salvo «vicini», che accende il compose vero su una copia finta) senza rete; YouTube, Telegram e comandi sono finti.
FOTO=<cartella> salva le immagini delle pagine; PANNELLO=<cartella> e COMPOSE=<file> provano un'altra copia; PARTI="rete operaio" solo quelle;
PANNELLO_IMG=<immagine> (o PAGINA) e STUDIO=<immagine> al posto di youtube-pannello:latest e youtube-studio:latest."""
import base64, hashlib, hmac, http.client, json, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
QUI = Path(__file__).resolve().parent
PAGINA, STUDIO = os.environ.get("PANNELLO_IMG") or os.environ.get("PAGINA", "youtube-pannello:latest"), os.environ.get("STUDIO", "youtube-studio:latest")
ko, n, prima_ = 0, 0, time.time()
PAROLA, TOTP = "parola lunga di prova 7", base64.b32encode(b"segreto-finto-di-prova").decode().rstrip("=")
TOTP += "=" * (-len(TOTP) % 8)


def ok(cosa, v):
    global ko, n, prima_
    n += 1
    if os.environ.get("TEMPI") and time.time() - prima_ > 2.5:
        print(f"{time.time() - prima_:.1f}s  {cosa[:70]}", flush=True)
    prima_ = time.time()
    if not v:
        ko += 1
        print("ROSSO", cosa, flush=True)


def esito():
    print(f"{n - ko}/{n} verdi", flush=True)
    sys.stdout.flush()
    os._exit(ko != 0)


def codice(salto=0):
    h = hmac.new(base64.b32decode(TOTP), (int(time.time() // 30) + salto).to_bytes(8, "big"), "sha1").digest()
    q = h[-1] & 15
    return f"{(int.from_bytes(h[q:q + 4], 'big') & 0x7fffffff) % 10 ** 6:06d}"


def accesso(f, **k):
    sale = b"s" * 16
    d = {"utente": "admin", "sale": sale.hex(), "impronta": hashlib.scrypt(PAROLA.encode(), salt=sale, n=2 ** 14, r=8, p=1, maxmem=2 ** 27, dklen=32).hex(),
         "n": 2 ** 14, "r": 8, "p": 1, "sessioni": "ab" * 32, "totp": TOTP} | k
    f.write_text(json.dumps({a: b for a, b in d.items() if b is not None}))


def dati(t, filmato=None, foto=None):
    """Cartelle finte: un video per ogni stato, un collegamento che porta fuori."""
    for x in ("progetti", "uscite", "coda/richieste", "coda/esiti", "coda/sicurezza", "coda/montaggio", "coda/avvisi/pannello", "coda/avvisi/operaio", "coda/avvisi/montatore", "segreti", "segreti_pannello"):
        (t / x).mkdir(parents=True, exist_ok=True)
    filmato, foto = filmato or bytes(range(256)) * 40, foto or b"\xff\xd8finta"

    def fai(nome, titolo, montato=True, muto=False, **caricato):
        (t / "progetti" / nome).mkdir()
        (t / "progetti" / nome / "video.json").write_text(json.dumps({"formato": "lungo", "titolo": titolo, "descrizione": "Prima riga.\nSeconda.\n#prova"}))
        u = t / "uscite" / nome
        u.mkdir()
        if montato:
            (u / "video.mp4").write_bytes(filmato); (u / "miniatura.jpg").write_bytes(foto)
            (u / "scheda.json").write_text(json.dumps({"titolo": titolo, "descrizione": "Prima riga.\nSeconda.\n#prova", "muto": muto, "secondi": 2}))
        if caricato:
            (u / "caricato.json").write_text(json.dumps({"fatti": ["miniatura", "sottotitoli"]} | caricato))
    fai("nuovo", "Da montare ancora", montato=False)
    fai("pronto", "Come si costruisce un faro <b>grande</b>")
    fai("muto", "Prova senza voce", muto=True)
    fai("privato", "Un video privato", id="AAAAAAAAAA1", stato="private")
    fai("pubblico", "Un video pubblico", id="-AAAAAAAAA2", stato="public")
    fai("serie", "Primo video", id="AAAAAAAAAA4", stato="public")
    fai("rotto", "File rovinato", id="AAAAAAAAAA3", stato="private")
    (t / "uscite/rotto/caricato.json").write_text("{")
    fai("collegato", "Collegamento che porta fuori", montato=False)
    (t / "segreti/fuori.mp4").write_text("SEGRETISSIMO")
    try:
        (t / "uscite/collegato/video.mp4").symlink_to(t / "segreti/fuori.mp4")
        (t / "segreti/video.mp4").write_text("SEGRETISSIMO")
        (t / "progetti/portato").mkdir(); (t / "progetti/portato/video.json").write_text("{}"); (t / "uscite/portato").symlink_to(t / "segreti")
    except OSError:
        pass                                             # cartella di Windows: questa prova la fa la parte «rete»
    (t / "uscite/telegram_fatti.json").write_text('{"benvenuto": 2}')


# l'operaio vero, ma come se un programma di Windows tenesse aperti i file elencati in $BLOCCA (nome=quante volte, -1 = sempre)
TENUTI = r'''
import os, pathlib, runpy, sys
B, vero, volte = pathlib.Path(os.environ["BLOCCA"]), pathlib.Path.replace, {}
def replace(p, q):
    chi = dict(x.split("=") for x in B.read_text().split()) if B.exists() else {}
    n = pathlib.Path(q).name
    if n in chi:
        volte[n] = volte.get(n, 0) + 1
        if int(chi[n]) < 0 or volte[n] <= int(chi[n]): raise PermissionError(13, "tenuto aperto")
    else: volte.pop(n, None)
    return vero(p, q)
pathlib.Path.replace = replace
sys.argv = ["/pannello/operaio.py"]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
FINTI = r'''
import json, os, sys, time
from pathlib import Path
U = Path(os.environ["USCITE"]); io = Path(__file__).stem; a = sys.argv[1:]
with open(U / "fatte.log", "a") as f: f.write(json.dumps([io, a, sorted(os.environ)]) + "\n")
modo = (U / "modo").read_text() if (U / "modo").exists() else ""
if modo not in ("permesso",) and (io in ("statistiche", "consigli") or a == ["stati"]): sys.exit()          # le letture da sole non disturbano le altre prove
time.sleep({"lento": 7 if a[:1] == ["completa"] else 4, "corto": 1.5, "eterno": 60}.get(modo, 0))
if modo == "rifiuto": sys.exit("ERRORE: HttpError 403 quotaExceeded")
if modo == "permesso" and io == "statistiche": sys.exit("ERRORE: statistiche: manca il permesso delle statistiche: rifare «collega»")
if modo == "rete": sys.exit("ERRORE: TimeoutError  ")
if modo == "token":
    k = "123456789:" + "A" * 35
    print("x " + k + " \u202e ya29.abc", flush=True)
    for p in (4096 - 30, 4096 - 14, 4096 - 5): print("lunga " + "p " * ((p - 6) // 2) + k + " coda" * 900, flush=True)
    print("Z" * 9000, flush=True); print("dopo le lunghe", flush=True)
if io == "studio":
    o = U / a[1]; o.mkdir(exist_ok=True)
    (o / "video.mp4").write_bytes((U / "pronto/video.mp4").read_bytes()); (o / "scheda.json").write_text(json.dumps({"titolo": a[1], "descrizione": "", "muto": False}))
elif io == "youtube" and a != ["stati"]:
    o = U / a[1]; c = o / "caricato.json"
    if a[0] == "privato": assert a[2:] == ["--si"]; c.write_text(json.dumps(json.loads(c.read_text()) | {"stato": "private", "stato_ora": time.time()}))
    if a[0] == "carica":
        (o / "caricamento_in_corso").touch()
        for p in ("10%", "55%", "90%"):
            print(p, flush=True); limite = time.time() + 150
            if not (U / "a_comando").exists(): time.sleep({"svelto": 0, "corto": .3}.get(modo, 3.5))
            while (U / "a_comando").exists() and not (U / f"oltre_{p[:-1]}").exists() and time.time() < limite: time.sleep(.1)
        if modo == "caduta": sys.exit("ERRORE: OSError  ")
        c.write_text(json.dumps({"id": "BBBBBBBBBB1", "stato": "private", "fatti": ["sottotitoli"]})); (o / "caricamento_in_corso").unlink()
        print("ATTENZIONE: miniatura: non a posto (403): verificare il canale su youtube.com/verify, poi «completa»")
    if a[0] == "pubblica": assert a[2:] == ["--si"]; c.write_text(json.dumps(json.loads(c.read_text()) | {"stato": "public", "stato_ora": time.time()}))
elif io == "tg":
    f = U / "telegram_fatti.json"; d = json.loads(f.read_text())
    if a[0] == "togli":
        if (U / "tg_no").exists(): sys.exit("Telegram rifiuta deleteMessage: 400 Bad Request: message can't be deleted")
        del d[a[1]]; f.write_text(json.dumps(d)); sys.exit()
    if modo == "appeso": d[a[1]] = None; f.write_text(json.dumps(d)); sys.exit("Telegram non risponde a sendPhoto: TimeoutError (prima di riprovare guardare il canale)")
    if modo == "vietato": sys.exit("Telegram rifiuta sendPhoto: 403 Forbidden")
    d[a[1]] = 77; f.write_text(json.dumps(d))
'''


# i comandi VERI di /app, con YouTube finto (stato in un file) e Telegram finto su questo stesso container
VERI = r'''
import json, os, pathlib, sys, time
io, U = pathlib.Path(__file__), pathlib.Path(os.environ["USCITE"])
D = io.parent; modo = (D / "modo").read_text() if (D / "modo").exists() else ""
with open(D / "fatte.log", "a") as f: f.write(json.dumps([io.stem, sys.argv[1:], time.time()]) + "\n")
sys.path[0] = "/app"
os.environ.update(TG_BASE=(D / "tg_base").read_text(), TG_FILE=str(D / "tg.env"), TG_FATTI=str(U / "telegram_fatti.json"), SEGRETI=str(D))
import progetto; progetto.USCITE = U; progetto.PROGETTI = pathlib.Path(os.environ.get("PROGETTI", "/progetti"))
import youtube, httplib2, punti
from googleapiclient.discovery import build
class Rete:
    def request(s, uri, method="GET", body=None, headers=None, **k):
        r = lambda st, d: (httplib2.Response({"status": str(st), "content-type": "application/json"}), json.dumps(d).encode())
        f = D / "canale_vero.json"; v = json.loads(f.read_text())
        if modo == "giu": raise ConnectionResetError
        if modo == "appeso": time.sleep(300)
        if "/channels" in uri: return r(200, {"items": [{"id": "MIO", "snippet": {"title": "t"}}]})
        if method == "PUT":
            if modo == "quota": return r(403, {"error": {"code": 403, "message": "exceeded your quota", "errors": [{"reason": "quotaExceeded"}]}})
            b = json.loads(body); v[b["id"]] = {k: x for k, x in v.get(b["id"], {}).items() if k == "uploadStatus"} | b["status"]; f.write_text(json.dumps(v))
            if modo == "persa": (D / "modo").write_text("giu"); globals().update(modo="giu"); raise ConnectionResetError
            return r(200, {"status": b["status"]})
        if method == "DELETE":
            if modo == "non_cancella": return r(403, {"error": {"code": 403, "message": "no", "errors": [{"reason": "forbidden"}]}})
            import urllib.parse as u
            v.pop(u.parse_qs(u.urlparse(uri).query)["id"][0], None); f.write_text(json.dumps(v)); return httplib2.Response({"status": "204"}), b""
        if modo == "ritardo": v = {k: x | {"privacyStatus": "public"} for k, x in v.items()}
        import urllib.parse as u
        ids = u.parse_qs(u.urlparse(uri).query)["id"][0].split(",")
        return r(200, {"items": [{"id": i, "snippet": {"channelId": "ALTRO" if modo == "altrui" else "MIO"}, "status": v[i]} for i in ids if i in v]})
class Y:
    def __getattr__(s, n): return getattr(build("youtube", "v3", http=Rete(), cache_discovery=False, requestBuilder=punti.richiesta()), n)
youtube.dormi = lambda n: None
if io.stem == "tg":
    import runpy; sys.argv[0] = "/app/tg.py"; runpy.run_path("/app/tg.py", run_name="__main__")
else:
    s = open("/app/youtube.py", encoding="utf-8").read(); assert s.count("def servizio(") == 1
    exec(compile(s.replace("def servizio(", "def _servizio("), "/app/youtube.py", "exec"), {"__name__": "__main__", "servizio": lambda *a: Y()})
'''


def finti(t):
    (t / "app").mkdir()
    for x in ("studio", "youtube", "tg", "statistiche", "consigli"):
        (t / "app" / f"{x}.py").write_text(FINTI, "utf-8")


def ambiente(t):
    (Path(t) / "segreti").mkdir(exist_ok=True)
    (Path(t) / "segreti/permesso.json").write_text("{}")         # canale collegato (finto): senza, l'operaio non legge niente da solo
    return {"PROGETTI": f"{t}/progetti", "SEGRETI": f"{t}/segreti", "USCITE": f"{t}/uscite", "CODA": f"{t}/coda", "APP": f"{t}/app", "PANNELLO_FILE": f"{t}/segreti_pannello/pannello.json",
            "SICUREZZA_LOG": f"{t}/coda/sicurezza/pannello.log", "ERRORI_LOG": f"{t}/coda/sicurezza/errori.log", "AVVISI_ERRORI": "false", "ORIGINE": "http://localhost:8000", "ASCOLTA": "127.0.0.1", "HOME": "/tmp"}


def frasi(comune, pagine):
    """La frase in cima nomina ogni posto dove il video sta, in ogni combinazione; un'azione non riuscita dice perche', senza indirizzi ne' chiavi."""
    import itertools
    collegato = {"collegamenti": [{"servizio": "buffer", "id": "b", "creata": 1}]}
    q = {"lavori": [], "catene": {}, "vivo": True, "seguiti": {}, "voci": [], "leggibile": True, "montaggio": True}
    no = {"telegram": None, "tiktok": None, "instagram": "no", "ferma": "x", "pubblica": None, "completa": None}
    rotte = []
    for tg, tt, s in itertools.product((True, False, None), (None, "pubblicato", "programmato", "in_corso", "invio", "errore", "annullato", "rotto"), ("pubblico", "privato")):
        e = {"chiave": "v", "nome": "v", "tipo": "progetto", "id": "AAAAAAAAAAA", "stato": s, "vero": s, "telegram": tg, "verticale": True, "problema": "", "mancano": [], "ripubblica": True, "da_guardare": 0, "vuote": [], "titolo": "V", "descrizione": "", "video": True, "copertina": False, "uscito": True, "scene_foto": [], "scelte": False, "parla": True, "scritti": False, "lingua": "it", "da_confermare": [], "con_foto": 0, "vecchie": 0, "da_cercare": [], "senza_voce": 0, "letture": 0,
             "tiktok": tt and {"stato": tt, "quando": 4000000000 if tt == "programmato" else None, "link": "", "testo": "", "canale": "", "storto": False, "ora": 0}}
        qui_ = s == "pubblico"
        for ai in (collegato, {"collegamenti": []}):
            frase, sotto, *_ = pagine.adesso(e, q, no | {"telegram": "no" if tg is None else None, "tiktok": None if ai is collegato and tt in (None, "annullato") and qui_ else "no"}, {}, "g", None, None, "", ai)
            tutto, qui = frase + " " + sotto, s == "pubblico"
            parole = {"pubblicato": "e su TikTok" if qui_ else "è su TikTok", "programmato": "coda", "in_corso": "mandando su TikTok", "invio": "uscito su TikTok", "errore": "su TikTok non è andata", "rotto": "andata su TikTok"}.get(tt)
            bene = (parole.casefold() in (frase if qui else sotto).casefold() or not qui and tt == "pubblicato" and "lì resta pubblico" in sotto) if parole else "TikTok" not in tutto or ai is collegato
            if qui:
                finito = frase.startswith("Finito")
                bene &= finito == (tg is True and (tt == "pubblicato" or tt in (None, "annullato") and ai is not collegato))
                bene &= ("TikTok" in frase.split(". Manc")[-1] and ". Manc" in frase) == (tt in (None, "annullato") and ai is collegato)
                bene &= (". Manc" in frase and "Telegram" in frase.split(". Manc")[-1]) == (tg is False)
                bene &= ("il post è su Telegram" in frase.replace("se il post è su Telegram", "")) == (tg is True)
            if not bene:
                rotte.append((tg, tt, s, ai is collegato, frase, sotto[:200]))
    ok(f"la frase in cima dice dove sta il video, in ogni combinazione {rotte[:3]}", not rotte)
    # Buffer col solo Instagram: TikTok tace (il registro qui e' vuoto); negli altri casi parla come prima
    import collegamenti, instagram_pagina, tiktok_pagina
    letto = lambda canali, guasto=None: {"chiave": "b", "ora": 1, "canali": canali, "guasto": guasto}
    uno = [{"id": "ig_1", "nome": "Prova IG", "scelto": False, "intoppo": None}]
    solo = collegato | {"ora": 1, "guasto": "", "tiktok": letto([]), "instagram": letto(uno)}
    d = collegamenti.di_buffer(solo)
    ok(f"solo Instagram: TikTok tace {d}", tiktok_pagina.chiave_di(solo) is None and instagram_pagina.chiave_di(solo) == "b" and "TikTok" not in d and "Prova IG" in d and "Instagram con Buffer" in instagram_pagina.piano(solo))
    ok("lettura fallita, non ancora letto o nessun canale: TikTok parla come prima", all(tiktok_pagina.chiave_di(solo | x) == "b" for x in ({"tiktok": letto([], "no")}, {"tiktok": None}, {"instagram": letto([])})))
    vero, tiktok_pagina.tiktok_fatti = tiktok_pagina.tiktok_fatti, lambda rete: {"v": {}}
    ok("con un invio passato TikTok resta", tiktok_pagina.chiave_di(solo) == "b")
    tiktok_pagina.tiktok_fatti = vero
    e = {"tiktok": {"stato": "programmato", "quando": 4000000000}}
    for a, data in (("pubblica", None), ("programma", "2099-01-01T10:00:00Z")):
        si, no_, mai = (tiktok_pagina.resta(a, e, data, d) for d in ({"tiktok": None}, {"tiktok": "Il montaggio è spento."}, {}))
        ok(f"{a} con TikTok gia' in coda: la conferma dice che la toglie", "Se togli la spunta" in si and all("lo tolgo dalla coda" in x and "allarme" in x and "spunta" not in x for x in (no_, mai)))
    segreto, indirizzo = "123456789:" + "Ab" * 20, "https://api.telegram.org/bot"
    for azione, riga, atteso in (
            ("telegram", "Telegram rifiuta sendPhoto: 400 Bad Request: failed to get HTTP URL content", "scaricare la copertina"),
            ("telegram", "Telegram rifiuta sendPhoto: 400 Bad Request: not enough rights to send photos to the chat", "non ha il permesso"),
            ("telegram", "Telegram rifiuta sendPhoto: 429 Too Many Requests: retry after 30", "troppe"),
            ("telegram", "Telegram rifiuta sendPhoto: 401 Unauthorized", "Collegamenti"),
            ("telegram", f"Telegram rifiuta sendPhoto: 400 Bad Request: strano {indirizzo}{segreto}/x", "Scrive: «strano [indirizzo]»"),
            ("pubblica", "ERRORE: HttpError 400 uploadLimitExceeded", "troppi video"),
            ("completa", "ERRORE: HttpError 503 backendError", "guasto momentaneo"),
            ("pubblica", "ERRORE: ConnectionError", "raggiungere YouTube"),
            ("telegram", "ERRORE: TimeoutError", "raggiungere Telegram"),
            ("pubblica", "ERRORE: video non trovato sul canale: guardare in YouTube Studio", "Video non trovato sul canale"),
            ("pubblica", "ERRORE: KeyError", ""), ("pubblica", f"boh {segreto}", "")):
        r = comune.perche(azione, ["prima", riga])
        ok(f"motivo di «{riga[:60]}»: {r!r}", (atteso in r if atteso else r == "") and segreto not in r and "http" not in r)
    v = {"azione": "telegram", "stato": "errore", "testo": "Non riuscito.", "righe": ["Telegram rifiuta sendPhoto: 400 Bad Request: failed to get HTTP URL content"], "oggetto": "v", "titolo": "V", "fine": 1, "inizio": 1}
    x = pagine.lavoro(v, False)
    ok("una voce muta di prima mostra il motivo", "copertina" in x and "<p>Non riuscito.</p>" not in x)
    ok("senza righe utili: si dice cosa fare", comune.testo_esito(v | {"righe": []}) == comune.SENZA_MOTIVO and comune.testo_esito(v | {"testo": "Punti di oggi finiti."}) == "Punti di oggi finiti.")


# ------------------------------------------------------------------ parte «rete»: la pagina vista da chi attacca
def rete():
    t = Path(tempfile.mkdtemp())
    dati(t); accesso(t / "segreti_pannello/pannello.json")
    os.environ.update(ambiente(t))
    sys.path.insert(0, "/pannello")
    import uvicorn, avvisi, comune, pagine, sicurezza as sic, web
    import contextlib, io, logging
    frasi(comune, pagine)
    schermo = io.StringIO()
    with contextlib.redirect_stdout(schermo), contextlib.redirect_stderr(schermo):       # quello che finirebbe in «docker logs»
        avvisi.prepara("pannello"); sic.apri_registro()
    srv = uvicorn.Server(uvicorn.Config(web.app, host="127.0.0.1", port=8000, server_header=False, date_header=False, access_log=False, log_config=None, log_level="warning", proxy_headers=False, ws="none", http=web.protocollo()))
    threading.Thread(target=srv.run, daemon=True).start()
    while not srv.started:
        time.sleep(.05)
    giro, dispositivo, messi = [0], [], []

    def ip():
        giro[0] += 1
        return f"198.51.100.{giro[0] % 240 + 1}"

    def chiedi(via="/", metodo="GET", modulo=None, ip_=None, biscotto=None, origine="http://localhost:8000", segui=True, casa=False, **h):
        c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20)
        t_ = ({"host": "localhost:8000"} if casa else {"cf-connecting-ip": ip_ or ip()}) | {k.replace("_", "-"): v for k, v in h.items()}
        b = None
        if biscotto:
            t_["Cookie"] = biscotto
        if metodo == "POST":
            from urllib.parse import urlencode
            b = modulo if isinstance(modulo, bytes) else urlencode(modulo or {}).encode()
            t_.setdefault("Content-Type", "application/x-www-form-urlencoded")
            if origine:
                t_["Origin"] = origine
        c.request(metodo, via, b, t_)
        r = c.getresponse()
        x = r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
        nuovi = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
        if metodo == "POST":
            messi[:] = nuovi
        dispositivo[:] = [v for v in nuovi if v.startswith("__Host-dispositivo=")] or dispositivo
        c.close()
        if segui and metodo == "POST" and via == "/azione" and x[0] == 303 and x[1]["location"].startswith("/conferma/"):      # la domanda sta a un indirizzo suo
            return chiedi(x[1]["location"], biscotto=biscotto)
        return x

    def libera():
        web._vista["ora"] = -99
        for f in (web.anonimi, web.dentro, web.file_, web.tentativi, web.colpi, web.falliti, web.lento):
            f.d.clear()
        web.bloccati.clear(); web.accesso.ultimo = 0
        time.sleep(0 if time.time() % 30 < 29 else 1.1)      # non a cavallo di due codici

    def entra(**k):
        return chiedi("/accesso", "POST", {"utente": "admin", "password": PAROLA, "codice": codice()} | k.pop("modulo", {}), **k)

    def dentro():
        libera()
        r = entra(); b = r[1].get("set-cookie", "").split(";")[0]
        if not b:
            ok(f"si entra per la prova dopo {r[0]}", False); esito()
        g = re.search(rb'name="gettone" value="(\w+)"', chiedi("/", biscotto=b)[2])[1].decode()
        return b, g

    # cancello unico
    s0, h0, b0 = chiedi("/")
    base = (s0, b0, h0["content-security-policy"])
    for via, m in [("/v/pronto", "GET"), ("/f/pronto/video", "GET"), ("/s/stile.css", "GET"), ("/stato.json", "GET"), ("/.env", "GET"), ("/docs", "GET"), ("/openapi.json", "GET"), ("/favicon.ico", "GET"),
                   ("/azione", "POST"), ("/conferma", "POST"), ("/conferma/" + "a" * 32, "GET"), ("/esci", "POST"), ("/", "PUT"), ("/", "DELETE"), ("/accesso", "GET"), ("/" + "9" * 5000, "GET"), ("/%00%ff%2e%2e/x", "GET"), ("//a//", "GET"), ("/v/pronto/", "OPTIONS")]:
        s, h, b = chiedi(via, m)
        ok(f"fuori {m} {via[:20]}: stessa pagina", (s, b, h["content-security-policy"]) == base)
    ok("robots", b"Disallow: /" in chiedi("/robots.txt")[2])
    ok("fuori non si vede nessun titolo", b"faro" not in b0 and b"privato" not in b0)

    def testate(h):
        return (all(h.get(k) == v for k, v in {"x-content-type-options": "nosniff", "referrer-policy": "same-origin", "cache-control": "no-store", "cross-origin-opener-policy": "same-origin",
                                               "cross-origin-resource-policy": "same-origin"}.items()) and "max-age=31536000" in h.get("strict-transport-security", "") and "camera=()" in h.get("permissions-policy", "")
                and "default-src 'none'" in h.get("content-security-policy", "") and "unsafe-inline" not in h["content-security-policy"] and "server" not in h)
    ok("header sulla porta", testate(h0))

    # accesso: rifiuti identici, stesso lavoro
    rif = [entra(modulo=m) for m in ({"utente": "altro"}, {"password": "sbagliata"}, {"codice": "000000" if codice() != "000000" else "000001"}, {"utente": "", "password": "", "codice": ""},
                                     {"password": PAROLA + "x" * 300}, {"utente": "\u202e\n", "codice": "\u0661\u0662\u0663\u0664\u0665\u0666"})]
    ok("rifiuti identici", len({(s, b, json.dumps(h, sort_keys=True)) for s, h, b in rif}) == 1 and rif[0][0] == 401)
    libera()

    def tempo(m):
        v = []
        for _ in range(5):
            web.tentativi.d.clear(); a = time.perf_counter(); entra(modulo=m); v.append(time.perf_counter() - a)
        return sorted(v)[2]
    a, b, c = tempo({"utente": "altro"}), tempo({"password": "x"}), tempo({"codice": "1"})
    ok(f"tempo uguale {a:.3f} {b:.3f} {c:.3f}", max(a, b, c) < 1.6 * min(a, b, c) + .01)
    f = t / "segreti_pannello/pannello.json"
    buono = f.read_text()
    for nome, x in {"assente": None, "vuoto": "", "rotto": buono[:-9], "lista": "[]", "senza codice": {"totp": None}, "codice vuoto": {"totp": ""}, "codice corto": {"totp": "AAAAAAAA"}, "n enorme": {"n": 2 ** 40},
                    "p testo": {"p": "1"}, "sessioni corte": {"sessioni": ""}, "profondo": "[" * 4000}.items():
        libera()
        f.unlink(missing_ok=True)
        accesso(f, **x) if isinstance(x, dict) else f.write_text(x) if x is not None else None
        s, h, _ = entra()
        ok(f"accesso {nome}: negato", s == 401 and "set-cookie" not in h)
    accesso(f); libera()
    s, h, _ = entra()
    k = h.get("set-cookie", "")
    ok("si entra", s == 303 and k.startswith("__Host-pannello=") and all(x in k for x in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/", "Max-Age=43200")) and "omain" not in k)
    s, h, _ = entra()
    ok("codice gia' usato: negato", s == 401)
    ok("anche dopo un riavvio", sic.Accesso().ultimo >= int(time.time() // 30) - 1)
    libera()
    ok("senza Origin: no", entra(origine=None)[0] == 403)
    ok("Origin estraneo: no", entra(origine="http://localhost:8000.evil.test")[0] == 403)
    ok("Origin null: no", entra(origine="null")[0] == 403)
    conti = []
    vero = sic.hashlib.scrypt
    sic.hashlib.scrypt = lambda *a, **k: conti.append(1) or vero(*a, **k)
    ok("corpo grande: 413", chiedi("/accesso", "POST", b"utente=" + b"a" * 5000)[0] == 413)

    def ricevi(q):
        try:
            return q.recv(200)
        except TimeoutError:
            return b""
    q = socket.create_connection(("127.0.0.1", 8000), 5)
    q.sendall(b"POST /accesso HTTP/1.1\r\nHost: x\r\ncf-connecting-ip: 198.51.100.250\r\nOrigin: http://localhost:8000\r\nContent-Type: application/x-www-form-urlencoded\r\nTransfer-Encoding: chunked\r\n\r\n"
              + b"800\r\n" + b"a" * 2048 + b"\r\n10\r\n" + b"a" * 16 + b"\r\n")
    ok("corpo a pezzi oltre il tetto: 413 senza aspettare la fine", b" 413 " in ricevi(q))
    q.close()
    ok("rifiutato prima di calcolare", not conti)
    # tanti insieme: mai piu' di due calcoli
    vivi, massimo = [0], [0]

    def conta(*a, **k):
        vivi[0] += 1; massimo[0] = max(massimo[0], vivi[0]); time.sleep(.05)
        try:
            return vero(*a, **k)
        finally:
            vivi[0] -= 1
    sic.hashlib.scrypt = conta
    codici = []
    fili = [threading.Thread(target=lambda: codici.append(entra(modulo={"password": "x"})[0])) for _ in range(14)]
    [x.start() for x in fili]; [x.join() for x in fili]
    ok(f"calcoli insieme {massimo[0]}, respinti {codici.count(429)}", massimo[0] <= 2 and codici.count(429) >= 1 and set(codici) <= {401, 429})
    libera()
    codici = []                                          # stesso codice da piu' parti insieme: entra uno
    fili = [threading.Thread(target=lambda: codici.append(entra()[0])) for _ in range(5)]
    [x.start() for x in fili]; [x.join() for x in fili]
    ok(f"codice in gara: uno solo {codici}", codici.count(303) == 1)
    sic.hashlib.scrypt = vero

    # sessione
    b, g = dentro()
    s, h, corpo = chiedi("/progetti", biscotto=b)
    ok("dentro si vede l'elenco", s == 200 and "Un video privato" in corpo.decode() and testate(h) and "'nonce-" in h["content-security-policy"])
    ok("nonce diverso ogni volta", h["content-security-policy"] != chiedi("/", biscotto=b)[1]["content-security-policy"])
    ok("titoli innocui", b"<b>grande" not in corpo and b"&lt;b&gt;grande" in corpo)
    for nome, x in {"firma toccata": b[:-1] + ("0" if b[-1] != "0" else "1"), "senza firma": b.rsplit(".", 1)[0], "scadenza allungata": re.sub(r"\.(\d+)\.", lambda m: f".{int(m[1]) + 9}.", b),
                    "doppio": b + "; __Host-pannello=x"}.items():
        ok(f"cookie {nome}: fuori", chiedi("/", biscotto=x)[2] == b0)
    vero_t = sic.time.time
    sic.time.time = lambda: vero_t() + 12 * 3600 + 5
    ok("dopo 12 ore: fuori", chiedi("/", biscotto=b)[2] == b0)
    sic.time.time = vero_t
    for via, atteso in [("/nulla", 404), ("/v/nulla", 404), ("/v/..%2f..%2fsegreti", 404), ("/f/pronto/scheda.json", 404), ("/f/pronto/problema", 404), ("/f/collegato/video", 404), ("/f/portato/video", 404), ("/f/nuovo/video", 404), ("/s/..%2fweb.py", 404),
                        ("/s/web.py", 404), ("/azione", 405), ("/v/" + "9" * 5000, 404), ("/docs", 404), ("/v/pronto", 200), ("/v/serie", 200), ("/v/serie.1_video", 404), ("/f/serie.1_video/video", 404), ("/v/rotto", 200)]:
        s, h, x = chiedi(via, biscotto=b)
        ok(f"dentro {via[:26]}: {s}", s == atteso and testate(h) and b"SEGRETISSIMO" not in x and (s == 200 or b"<main>" in x))
    tutto = bytes(range(256)) * 40
    for r, s_, corpo_, cr in [(None, 200, tutto, None), ("bytes=0-1", 206, tutto[:2], "bytes 0-1/10240"), ("bytes=10000-", 206, tutto[10000:], "bytes 10000-10239/10240"), ("bytes=-5", 206, tutto[-5:], "bytes 10235-10239/10240"),
                              ("bytes=0-99999999", 206, tutto, "bytes 0-10239/10240"), ("bytes=10240-", 416, b"", "bytes */10240"), ("bytes=5-2", 416, b"", "bytes */10240"), ("bytes=" + "9" * 5000 + "-", 200, tutto, None),
                              ("bytes=0-1,3-4", 200, tutto, None), ("bytes=-", 200, tutto, None)]:
        s, h, x = chiedi("/f/pronto/video", biscotto=b, **({"Range": r} if r else {}))
        ok(f"range {str(r)[:20]}", (s, x, h.get("content-range")) == (s_, corpo_, cr) and testate(h))
    ok("HEAD del video", chiedi("/f/pronto/video", "HEAD", biscotto=b)[1]["content-length"] == "10240")

    # comandi: origine, gettone, conferma, una volta sola
    coda = t / "coda/richieste"
    quante = lambda: len(list(coda.glob("*.json")))
    m = {"azione": "monta", "oggetto": "nuovo", "gettone": g}
    ok("operaio spento: niente", chiedi("/azione", "POST", m, biscotto=b)[0] == 409 and quante() == 0)
    fermo, montatore, ferma_, slegato = [False], [False], [False], [False]

    def batti():
        while not fermo[0]:
            comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time(), "montaggio": montatore[0]} | ({"ferma": True} if ferma_[0] else {}) | {"collegato": not slegato[0]}); time.sleep(.5)
    threading.Thread(target=batti, daemon=True).start(); time.sleep(.2)
    ok("montatore spento: non si monta", b"montaggio" in (x := chiedi("/azione", "POST", m, biscotto=b))[2] and x[0] == 409 and quante() == 0)
    montatore[0] = True; time.sleep(.8)
    ok("senza gettone: no", chiedi("/azione", "POST", m | {"gettone": ""}, biscotto=b)[0] == 403)
    ok("gettone di un altro: no", chiedi("/azione", "POST", m | {"gettone": "0" * 64}, biscotto=b)[0] == 403)
    ok("da un altro sito: no", chiedi("/azione", "POST", m, biscotto=b, origine="https://evil.test")[0] == 403)
    ok("senza origine: no", chiedi("/azione", "POST", m, biscotto=b, origine=None)[0] == 403)
    ok("corpo enorme: no", chiedi("/azione", "POST", b"a=" + b"x" * 9000, biscotto=b)[0] == 413)
    ok("azione inventata: no", chiedi("/azione", "POST", m | {"azione": "cancella"}, biscotto=b)[0] == 404)
    ok("oggetto inventato: no", chiedi("/azione", "POST", m | {"oggetto": "../nuovo"}, biscotto=b)[0] == 404)
    for a_, o_ in [("carica", "nuovo"), ("carica", "muto"), ("carica", "privato"), ("pubblica", "pubblico"), ("pubblica", "pronto"), ("telegram", "privato"), ("monta", "privato"), ("monta", "rotto"), ("telegram", "rotto"),
                   ("carica", "serie"), ("pubblica", "serie"), ("monta", "serie")]:
        ok(f"{a_} {o_}: non si puo'", chiedi("/azione", "POST", m | {"azione": a_, "oggetto": o_}, biscotto=b)[0] == 409)
    ok("niente in fila finora", quante() == 0)
    codici = []
    fili = [threading.Thread(target=lambda: codici.append(chiedi("/azione", "POST", m, biscotto=b)[0])) for _ in range(6)]
    [x.start() for x in fili]; [x.join() for x in fili]
    ok(f"sei clic insieme, una richiesta {sorted(codici)}", quante() == 1 and codici.count(303) == 1)
    s, _, x = chiedi("/azione", "POST", m | {"azione": "pubblica", "oggetto": "privato"}, biscotto=b)
    x = x.decode()
    ok("pubblica: prima la conferma, col titolo", s == 200 and "Un video privato" in x and quante() == 1)
    z = re.search(r'name="conferma" value="([^"]+)"', x)[1]
    b2, g2 = dentro()
    ok("conferma da un'altra sessione: no", chiedi("/conferma", "POST", {"gettone": g2, "conferma": z}, biscotto=b2)[0] == 409 and quante() == 1)
    z = re.search(r'name="conferma" value="([^"]+)"', chiedi("/azione", "POST", m | {"azione": "pubblica", "oggetto": "privato"}, biscotto=b)[2].decode())[1]
    ok("secondo clic: parte", chiedi("/conferma", "POST", {"gettone": g, "conferma": z}, biscotto=b)[0] == 303 and quante() == 2)
    [x.unlink() for x in coda.glob("*.json") if "pubblica" in x.read_text()]
    ok("stessa conferma: no", chiedi("/conferma", "POST", {"gettone": g, "conferma": z}, biscotto=b)[0] == 409 and quante() == 1)
    # la domanda ha un indirizzo suo: si ricarica, vale solo per chi l'ha chiesta, e usata non si riapre
    r = chiedi("/azione", "POST", m | {"azione": "pubblica", "oggetto": "privato"}, biscotto=b, segui=False); dove_ = r[1].get("location", "/nulla"); x = [chiedi(dove_, biscotto=b) for _ in range(2)]
    ok("conferma: un indirizzo che si ricarica, senza consumarla", r[0] == 303 and re.fullmatch(r"/conferma/[\w-]{32}", dove_) and all(y[0] == 200 and b"Un video privato" in y[2] and b"data-una" in y[2] for y in x) and quante() == 1)
    y = chiedi(dove_, biscotto=b2); ok("conferma: da un'altra sessione non si vede", y[0] == 409 and b"Un video privato" not in y[2])
    z = dove_.rsplit("/", 1)[1]; s = chiedi("/conferma", "POST", {"gettone": g, "conferma": z}, biscotto=b)[0]; y = chiedi(dove_, biscotto=b)
    ok("conferma usata: la pagina lo dice, e niente riparte", s == 303 and y[0] == 409 and "già stata usata" in y[2].decode() and quante() == 2); [x.unlink() for x in coda.glob("*.json") if "pubblica" in x.read_text()]
    z = re.search(r'name="conferma" value="([^"]+)"', chiedi("/azione", "POST", m | {"azione": "pubblica", "oggetto": "privato"}, biscotto=b)[2].decode())[1]
    y = chiedi("/conferma", "POST", {"gettone": g, "conferma": z, "su_tiktok": "si"}, biscotto=b)
    ok("rete spuntata che non si puo' piu': rifiuto detto, niente parte", y[0] == 409 and "Su TikTok adesso non si pu" in y[2].decode() and quante() == 1)
    y = chiedi("/azione", "POST", m | {"azione": "pubblica", "oggetto": "pubblico"}, biscotto=b)[2].decode(); ok("rifiuto: si torna a quel video", '<a href="/v/pubblico">Torna al video</a>' in y)
    x = [re.search(r"<title>(.*?)</title>", chiedi(k_, biscotto=b)[2].decode())[1] for k_ in ("/", "/progetti", "/v/privato", "/v/pronto")]; ok(f"ogni pagina ha il suo titolo {x[1:]}", len(set(x)) == 4 and "Un video privato" in x[2] and "<b>" not in x[3])
    # sostituire un video vecchio
    el_ = t / "uscite/canale/elenco.json"; el_.parent.mkdir(exist_ok=True); suoi_ = b, g; b, g = dentro(); so = m | {"gettone": g} | {"azione": "sostituisci", "oggetto": "privato", "vecchio": "-AAAAAAAAA2", "modo": "privato"}; prima_n = quante()
    x = chiedi("/v/privato", biscotto=b)[2].decode(); ok("elenco del canale mai letto: solo i progetti, detto, e il resto non si forza", '<option value="-AAAAAAAAA2">Un video pubblico (pubblico)' in x and "non c'è ancora, o non si legge" in x and chiedi("/azione", "POST", so | {"vecchio": "ZZZZZZZZZZZ"}, biscotto=b)[0] == 404)
    vv_ = lambda i, n_: {"id": i, "titolo": n_, "descrizione": "", "impronta": "x", "tag": [], "playlist": [], "stato": "pubblico", "visite": 833, "data": "2026-12-01T10:00:00Z"}
    el_.write_text(json.dumps({"ora": "2026-12-29T10:00:00+00:00", "canale": {"titolo": "C"}, "video": [vv_("-AAAAAAAAA2", "Vecchio <i>uno\u202e"), vv_("AAAAAAAAAA1", "Se stesso")], "playlist": []}))
    x = chiedi("/v/privato", biscotto=b)[2].decode(); ok("si sceglie fra i video del canale, non se stesso", 'value="sostituisci"' in x and '<option value="-AAAAAAAAA2">Vecchio &lt;i&gt;uno (pubblico, 833 visite)' in x and '<option value="AAAAAAAAAA1"' not in x)
    ok("chi non e' su YouTube non sostituisce", 'value="sostituisci"' not in chiedi("/v/pronto", biscotto=b)[2].decode() and chiedi("/azione", "POST", so | {"oggetto": "pronto"}, biscotto=b)[0] == 409)
    ok("gia' caricato: si rifa' da Scrivi", "/scrivi/progetto/privato" in x and "Rifare questo video" in x and "Rifare questo video" not in chiedi("/v/pronto", biscotto=b)[2].decode())
    ok("un video gia' pubblico, che non e' una versione nuova, non lo offre", 'value="sostituisci"' not in chiedi("/v/pubblico", biscotto=b)[2].decode())
    ic_ = lambda s_: web.da_offrire(web.comune.elementi()["pubblico"], web.comune.elementi(), [{"azione": "sostituisci", "oggetto": "pubblico", "stato": s_}])
    ok("nuovo uscito ma esito ignoto: si puo' ancora finire", ic_("incerto") and not ic_("fatto"))
    st_ = t / "uscite/stati_canale.json"; el0_ = el_.read_text(); el_.write_text(json.dumps({"ora": "2026-12-29T10:00:00+00:00", "canale": {"titolo": "C"}, "playlist": [], "video": [vv_("PPPPPPPPPP1", "P") | {"stato": "programmato", "programmato": "2099-01-01T10:00:00Z"}, vv_("PPPPPPPPPP2", "Q") | {"stato": "programmato", "programmato": "2099-01-01T10:00:00Z"}]}))
    st_.write_text(json.dumps({"ora": time.time(), "video": {"PPPPPPPPPP1": "private", "PPPPPPPPPP2": "private"}, "programmati": {"PPPPPPPPPP1": "2098-01-01T10:00:00Z"}})); y = web.canale_comune.canale()["video"]; ok("programmato solo se la data c'e' ancora su YouTube, non per l'elenco vecchio", [y[f"PPPPPPPPPP{n_}"]["stato"] for n_ in (1, 2)] == ["programmato", "privato"] and y["PPPPPPPPPP1"]["programmato"].startswith("2098")); st_.unlink(); el_.write_text(el0_)
    ok("dice di quando e' l'elenco, e come rifarlo", "Elenco del canale letto 29/12" in x or "Elenco del canale letto" in x and "Aggiorna il canale" in x)
    st_ = t / "uscite/stati_canale.json"; st_.write_text(json.dumps({"ora": 0, "video": {}, "spariti": {"-AAAAAAAAA2": time.time()}})); y = chiedi("/", biscotto=b)[2].decode(); ok("cancellato dopo la lettura: il canale non lo mostra piu'", "Se stesso" in y and "Vecchio" not in y); st_.unlink()
    cp_ = t / "uscite/privato/caricato.json"; cp0_ = cp_.read_text(); cp_.write_text(json.dumps(json.loads(cp0_) | {"sostituisce": {"id": "YYYYYYYYYY1", "modo": "cancella", "giro": "g", "fatto": False}})); time.sleep(10.5)
    ok("a meta' e gia' fuori dall'elenco: si puo' finire lo stesso", 'value="YYYYYYYYYY1"' in chiedi("/v/privato", biscotto=b)[2].decode() and chiedi("/azione", "POST", so | {"vecchio": "YYYYYYYYYY1"}, biscotto=b, segui=False)[0] == 303); cp_.write_text(cp0_)
    vj_ = t / "progetti/privato/video.json"; vj0_ = vj_.read_text(); vj_.write_text(json.dumps(json.loads(vj0_) | {"stile": "x"})); time.sleep(10.5); y = chiedi("/v/privato", biscotto=b)[2].decode(); ok("con file suoi: non promette «Scrivi»", "copiando la cartella" in y and "Correggilo in" not in y); vj_.write_text(vj0_)
    r_ = lambda *vv: web.pagine.rimasto(web.comune.elementi()["pubblico"], {"voci": [{"oggetto": "pubblico", "azione": a_, "stato": s_, "testo": ""} for a_, s_ in vv]}, {"privato": None, "togli": None}, "g")
    ok("«ancora pubblico»: una sostituzione riuscita lo chiude, una rifiutata no", not r_(("privato", "incerto"), ("sostituisci", "fatto")) and "ancora pubblico" in r_(("privato", "incerto"), ("sostituisci", "rifiutata")))
    ok("video o modo inventati: no", [chiedi("/azione", "POST", so | k_, biscotto=b)[0] for k_ in ({"vecchio": "ZZZZZZZZZZZ"}, {"vecchio": "AAAAAAAAAA1"}, {"modo": "tutto"}, {"vecchio": ""})] == [404, 404, 404, 409] and quante() == prima_n)
    dom_ = lambda **k_: chiedi("/azione", "POST", so | k_, biscotto=b)[2].decode(); num_ = lambda x: re.search(r'name="conferma" value="([^"]+)"', x)[1]
    x = dom_(); ok("conferma: dice quale vecchio, cosa succede e cosa si perde", all(k_ in x for k_ in ("Vecchio &lt;i&gt;uno", "diventa privato", "Costa circa 110 punti", "833 visite", "non passano al nuovo")) and "persempre" not in x and quante() == prima_n)
    y = dom_(modo="cancella"); ok("per sempre: detto chiaro, con la casella", "si cancella per sempre" in y and "name='persempre'" in y and "non si recuperano" in y)
    ok("senza casella non parte", chiedi("/conferma", "POST", {"gettone": g, "conferma": num_(y)}, biscotto=b)[0] == 409 and quante() == prima_n)
    for k_, altro_ in (("privato", {}), ("cancella", {"persempre": "si"})):
        s = chiedi("/conferma", "POST", {"gettone": g, "conferma": num_(dom_(modo=k_)), **altro_}, biscotto=b)[0]; r = [json.loads(x.read_text()) for x in coda.glob("*.json") if "sostituisci" in x.read_text()]
        ok(f"{k_}: una richiesta, con il vecchio e il modo", s == 303 and len(r) == 1 and (r[0]["vecchio"], r[0]["modo"], r[0]["oggetto"]) == ("-AAAAAAAAA2", k_, "privato")); [x.unlink() for x in coda.glob("*.json") if "sostituisci" in x.read_text()]
    el_.unlink(); el_.parent.rmdir(); b, g = suoi_
    ferma_[0] = True; time.sleep(.8); x = chiedi("/progetti", biscotto=b)[2].decode(); ferma_[0] = False; ok("fila ferma: detto in pagina, col rimedio", "La fila è ferma" in x and "restart montatore operaio" in x)
    fatti_ = t / "uscite/telegram_fatti.json"
    pagina_ = lambda k="pubblico": (web._vista.update(ora=-99), chiedi(f"/v/{k}", biscotto=b)[2].decode())[1]
    ha = lambda x: [a_ for a_ in ("via", "privato", "togli") if f'name="azione" value="{a_}"' in x]
    ok("solo pubblico: solo «Metti privato»", ha(x := pagina_()) == ["privato"] and "studio.youtube.com/video/-AAAAAAAAA2/edit" in x)
    ok("privato e senza post: niente da togliere", ha(x := pagina_("privato")) == [] and "Togliere il video" not in x)
    fatti_.write_text(json.dumps({"benvenuto": 2, "AAAAAAAAAA1": 5})); ok("solo su Telegram: solo «Togli da Telegram»", ha(pagina_("privato")) == ["togli"])
    fatti_.write_text(json.dumps({"benvenuto": 2, "-AAAAAAAAA2": 5})); ok("fuori da tutte e due: tre pulsanti", ha(pagina_()) == ["via", "privato", "togli"])
    for a_, dice in (("via", ("Costa circa 52 punti", "l'altra si fa lo stesso", "48 ore", "Lo vedi solo tu")), ("privato", ("Costa circa 52 punti", "collegamento che non si apre", "Togli prima il post")), ("togli", ("Il video su YouTube resta", "Non costa punti", "48 ore"))):
        x = chiedi("/azione", "POST", m | {"azione": a_, "oggetto": "pubblico"}, biscotto=b)[2].decode()
        ok(f"{a_}: prima la conferma, col titolo e le conseguenze", "Un video pubblico" in x and all(d in x for d in dice) and quante() == 1)
        z = re.search(r'name="conferma" value="([^"]+)"', x)[1]
        ok(f"{a_}: senza gettone o da un altro sito no", chiedi("/conferma", "POST", {"conferma": z}, biscotto=b)[0] == 403 and chiedi("/conferma", "POST", {"gettone": g, "conferma": z}, biscotto=b, origine="https://evil.test")[0] == 403 and quante() == 1)
        codici = []
        fili = [threading.Thread(target=lambda: codici.append(chiedi("/conferma", "POST", {"gettone": g, "conferma": z}, biscotto=b)[0])) for _ in range(5)]
        [y.start() for y in fili]; [y.join() for y in fili]
        ok(f"{a_}: cinque clic, una richiesta {sorted(codici)}", codici.count(303) == 1 and quante() == 2)
        ok(f"{a_}: gia' chiesto, un'altra non parte", all(chiedi("/azione", "POST", m | {"azione": k, "oggetto": "pubblico"}, biscotto=b)[0] == 409 for k in ("via", "privato", "togli", "telegram")))
        [y.unlink() for y in coda.glob("*.json") if '"pubblico"' in y.read_text()]
    fatti_.write_text("{rotto"); ok("telegram_fatti rovinato: non si toglie il post", ha(pagina_()) == ["privato"] and chiedi("/azione", "POST", m | {"azione": "togli", "oggetto": "pubblico"}, biscotto=b)[0] == 409)
    # dodici richieste in fila: le altre aspettano, chi toglie passa
    fatti_.write_text(json.dumps({"benvenuto": 2, "-AAAAAAAAA2": 5})); piene = [coda / f"{j:019d}-{'c' * 16}.json" for j in range(1, 13)]
    [y.write_text(json.dumps({"azione": "monta", "oggetto": "nuovo", "quando": time.time(), "guardato": False})) for y in piene]
    c = [chiedi("/conferma", "POST", {"gettone": g, "conferma": re.search(r'name="conferma" value="([^"]+)"', chiedi("/azione", "POST", m | {"azione": a_, "oggetto": o_}, biscotto=b)[2].decode())[1]}, biscotto=b)[0] for a_, o_ in (("pubblica", "privato"), ("via", "pubblico"))]
    ok(f"fila piena: chi toglie passa {c}", c == [409, 303]); [y.unlink() for y in coda.glob("*.json") if y in piene or '"pubblico"' in y.read_text()]
    # riuscito a meta': cosa manca, e il pulsante solo per quello
    fatti_.write_text('{"benvenuto": 2}'); reg0 = t / "coda/esiti/registro.json"
    v0 = {"id": "2" * 19 + "-" + "a" * 16, "azione": "via", "oggetto": "pubblico", "titolo": "x", "stato": "meta", "avanzamento": None, "testo": "YouTube: no. Telegram: Post tolto.", "righe": [], "inizio": time.time(), "fine": time.time(), "punti": 52, "caricamenti": 0, "giorno": "x"}
    reg0.write_text(json.dumps({"voci": [v0]})); x = pagina_()
    ok("a meta': resta YouTube, con Studio e il suo pulsante", "risulta ancora pubblico su YouTube" in x and "risulta ancora sul canale Telegram" not in x and x.count('value="privato"') == 2 and "Riuscito a metà" in x)
    reg0.write_text(json.dumps({"voci": [v0, v0 | {"id": "3" * 19 + "-" + "a" * 16, "azione": "pubblica", "stato": "fatto"}]})); ok("ripubblicato dopo: niente avviso", "risulta ancora pubblico" not in pagina_())
    reg0.unlink()
    # «Pubblica» in fila su un video privato e senza post: si ferma con un clic, anche a operaio spento
    coda_ = coda / f"{time.time_ns():019d}-{'d' * 16}.json"; prima_n = quante()
    coda_.write_text(json.dumps({"azione": "pubblica", "oggetto": "privato", "quando": time.time(), "guardato": True})); an = m | {"azione": "annulla", "oggetto": "privato"}
    ok("«Pubblica» in fila: c'e' «Annulla», nel video e nell'elenco", all('name="azione" value="annulla"' in x for x in (pagina_("privato"), chiedi("/progetti", biscotto=b)[2].decode())))
    x = chiedi("/azione", "POST", m | {"azione": "privato", "oggetto": "privato"}, biscotto=b); ok("gia' privato, ma dice come fermare la fila", x[0] == 409 and "«Annulla»" in x[2].decode())
    ok("annulla: senza gettone no", chiedi("/azione", "POST", {k: v_ for k, v_ in an.items() if k != "gettone"}, biscotto=b)[0] == 403 and quante() == prima_n + 1)
    vivo_ = t / "coda/esiti/battito.json"; bat = vivo_.read_text() if vivo_.exists() else None; vivo_.write_text('{"ora": 0}')
    ok("annulla: un clic, una richiesta, anche a operaio spento", chiedi("/azione", "POST", an, biscotto=b)[0] == 303 and quante() == prima_n + 2 and chiedi("/azione", "POST", an, biscotto=b)[0] == 409)
    ok("gia' chiesto: niente altro «Annulla»", 'value="annulla"' not in pagina_("privato"))
    vivo_.write_text(bat) if bat else vivo_.unlink()
    [y.unlink() for y in coda.glob("*.json") if '"oggetto": "privato"' in y.read_text()]
    ok("niente in fila: niente da annullare", 'value="annulla"' not in pagina_("privato") and chiedi("/azione", "POST", an, biscotto=b)[0] == 409)
    # una richiesta passa dalla fila al registro proprio mentre la pagina guarda: si vede sempre, e una volta sola
    x_ = f"{time.time_ns():019d}-{'9' * 16}"; (coda / f"{x_}.json").write_text(json.dumps({"azione": "completa", "oggetto": "privato", "quando": time.time(), "guardato": True}))
    ok("in fila: in «Adesso» il titolo del video, non il nome interno", "Un video privato" in (y := re.search(r'<section class="adesso.*?</section>', chiedi("/progetti", biscotto=b)[2].decode(), re.S)[0]) and ">privato<" not in y)
    veri_, presa_ = (web.in_coda, web.registro), {"id": x_, "azione": "completa", "oggetto": "privato", "titolo": "Un video privato", "stato": "in_corso", "avanzamento": None, "testo": "", "righe": [], "inizio": time.time(), "fine": None, "punti": 0, "caricamenti": 0, "giorno": "x"}
    def passa_(f):
        def g_():
            r = f()
            if (coda / f"{x_}.json").exists():
                (t / "coda/esiti/registro.json").write_text(json.dumps({"voci": [presa_]})); (coda / f"{x_}.json").unlink()
            return r
        return g_
    for quale in ("in_coda", "registro"):
        (coda / f"{x_}.json").write_text(json.dumps({"azione": "completa", "oggetto": "privato", "quando": time.time(), "guardato": True})); (t / "coda/esiti/registro.json").write_text('{"voci": []}')
        setattr(web, quale, passa_(getattr(web, quale))); n_ = [v_["id"] for v_ in web.quadro()["lavori"]].count(x_); web.in_coda, web.registro = veri_
        ok(f"corsa fra fila e registro, dopo «{quale}»: vista {n_} volta", n_ == 1)
    (coda / f"{x_[:-1]}8.json").write_text(json.dumps({"azione": "completa", "oggetto": "privato", "quando": time.time(), "guardato": True})); (t / "coda/esiti/registro.json").write_text(json.dumps({"voci": [presa_]}))
    y = re.search(r'<section class="adesso.*?</section>', chiedi("/progetti", biscotto=b)[2].decode(), re.S)[0]; (coda / f"{x_[:-1]}8.json").unlink()
    ok("«Adesso»: prima quello in corso, poi la fila", 0 < y.find("In corso") < y.find("In fila"))
    (t / "coda/esiti/registro.json").unlink()
    cp_ = t / "uscite/pubblico/caricato.json"; c0_ = cp_.read_text(); cp_.write_text(json.dumps(json.loads(c0_) | {"sparito": time.time()})); x = pagina_()
    ok("non piu' su YouTube: stato suo, niente allarme ne' pulsanti", "Non più su YouTube" in x and "risulta ancora" not in x and "Apri su YouTube" not in x and 'name="azione"' not in x and "Non più su YouTube" in chiedi("/progetti", biscotto=b)[2].decode()); cp_.write_text(c0_)
    ok("telegram: chiede conferma", b"iscritti al canale" in chiedi("/azione", "POST", m | {"azione": "telegram", "oggetto": "serie"}, biscotto=b)[2] and quante() == 1)
    [x.unlink() for x in coda.glob("*.json")]
    reg = t / "coda/esiti/registro.json"
    v = {"id": "1" * 19 + "-" + "a" * 16, "azione": "pubblica", "oggetto": "privato", "titolo": "<i>x", "stato": "incerto", "avanzamento": None, "testo": "Guardare.", "righe": ["<script>"], "inizio": time.time(), "fine": time.time(),
         "punti": 52, "caricamenti": 0, "giorno": web.datetime.now(web.ZoneInfo("America/Los_Angeles")).date().isoformat()}
    reg.write_text(json.dumps({"voci": [v, v | {"giorno": "2020-01-01", "stato": "fatto", "azione": "monta"}]}))
    x = chiedi("/azione", "POST", m | {"azione": "pubblica", "oggetto": "privato"}, biscotto=b)[2].decode()
    z = re.search(r'name="conferma" value="([^"]+)"', x)[1]
    ok("dopo un esito incerto chiede di aver guardato", "guardato" in x and chiedi("/conferma", "POST", {"gettone": g, "conferma": z}, biscotto=b)[0] == 409 and quante() == 0)
    x = chiedi("/progetti", biscotto=b)[2]
    ok("punti: nessun uso, non zero", b"Nessun uso registrato oggi" in x and b"<i>x" not in x and b"<script>" not in x)
    reg_p, ora_ = t / "uscite/punti.jsonl", int(time.time())
    reg_p.write_text("".join(json.dumps(r) + "\n" for r in ({"ts": ora_ - 200000, "m": "videos.update", "c": 50, "da": "pc"}, {"ts": ora_, "m": "captions.insert", "c": 400, "da": "pc"},
        {"ts": ora_, "m": "videos.insert", "c": 0, "da": "pagina"}, {"ts": ora_, "m": "videos.update", "c": 50, "da": "pagina"}, {"ts": ora_, "c": -9}, {"ts": "x", "c": 1}, [1])) + "{rotta\n")
    firma = json.loads(chiedi("/stato.json", biscotto=b)[2])["firma"]
    x = chiedi("/progetti", biscotto=b)[2].decode()
    ok("punti: solo oggi, da qui e dal PC", "<b>450</b> di 10.000" in x and "50 da qui, 400 dal PC" in x and "<b>1</b> di 100<" in x and "Si conta" not in x)
    righe_p = reg_p.read_text(); reg_p.write_text(righe_p.split("\n", 1)[1])
    ok("registro nato oggi: lo dice", "Si conta da oggi alle" in chiedi("/progetti", biscotto=b)[2].decode()); reg_p.write_text(righe_p)
    ok("punti: quando ripartono", re.search(r"Punti e caricamenti ripartono alle 0[89]:00, fra <b data-fine=\"\d+\">\d+ (h \d+ )?min", x))
    with open(reg_p, "a") as giu: giu.write(json.dumps({"ts": ora_, "m": "videos.update", "c": 0, "da": "pc", "finiti": 1}) + "\n")
    ok("punti finiti: barra piena", "<b>Finiti</b> alle" in (x := chiedi("/progetti", biscotto=b)[2].decode()) and 'max="10000" value="10000"' in x)
    altro_ = web.comune.elementi()["privato"]
    st = t / "uscite/stati_canale.json"
    for testo, atteso in ((json.dumps({"ora": time.time(), "video": {altro_["id"]: "public"}}), "pubblico"), (json.dumps({"ora": time.time(), "video": {altro_["id"]: "private"}}), "privato")):
        st.write_text(testo)
        ok(f"stato vero da YouTube: {atteso}", web.comune.elementi()[altro_["chiave"]]["stato"] == atteso and "letto da YouTube oggi alle" in chiedi("/progetti", biscotto=b)[2].decode())
    ok("la pagina si accorge dei dati nuovi", json.loads(chiedi("/stato.json", biscotto=b)[2])["firma"] != firma)
    pr = next(e for e in web.comune.elementi().values() if e["stato"] == "privato")
    st.write_text(json.dumps({"ora": time.time(), "video": {pr["id"]: "public"}}))
    ok("pubblico da Studio: niente seconda pubblicazione", web.comune.blocco("pubblica", web.comune.elementi()[pr["chiave"]]))
    st.write_text("{rotto"); ok("stati rotti: valgono i file", web.comune.elementi()[pr["chiave"]]["stato"] == "privato" and chiedi("/progetti", biscotto=b)[0] == 200)
    st.unlink(); reg_p.unlink()
    # programmare l'uscita: campo data, domanda, richiesta in fila; con la data gia' su YouTube, cambia e annulla
    libera(); [x.unlink() for x in coda.glob("*.json")]; k_ = pr["chiave"]; q_ = {"oggetto": k_, "gettone": g, "azione": "programma"}
    leggi_ = lambda: (web._vista.update(ora=-99), chiedi(f"/v/{k_}", biscotto=b)[2].decode())[1]
    x = leggi_(); ok("privato: si puo' programmare", 'type="datetime-local"' in x and 'value="programma"' in x and 'value="pubblica"' in x and "Annulla la programmazione" not in x)
    for v_, no_ in (("", "Scegli il giorno"), ("ieri", "Scegli il giorno"), ("2001-01-01T10:00", "almeno un quarto d"), ("2999-01-01T10:00", "al massimo un anno")):
        y = chiedi("/azione", "POST", q_ | {"esce": v_}, biscotto=b); ok(f"data «{v_}»: rifiutata", y[0] == 409 and no_ in y[2].decode() and not quante())
    domani_ = (pagine.datetime.now(pagine.ROMA) + pagine.timedelta(days=3)).replace(hour=9, minute=30)
    y = chiedi("/azione", "POST", q_ | {"esce": f"{domani_:%Y-%m-%dT%H:%M}"}, biscotto=b)[2].decode(); ok("prima chiede conferma, con l'ora italiana", "Programmare l" in y and "alle 09:30" in y and not quante())
    s = chiedi("/conferma", "POST", {"gettone": g, "conferma": re.search(r'name="conferma" value="([^"]+)"', y)[1]}, biscotto=b)[0]; r_ = [json.loads(f_.read_text()) for f_ in coda.glob("*.json")]
    atteso_ = domani_.astimezone(pagine.ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:00Z")
    ok(f"confermata: in fila in ora di Greenwich {r_[0].get('data') if r_ else None}", s == 303 and len(r_) == 1 and r_[0]["azione"] == "programma" and r_[0]["data"] == atteso_)
    [x.unlink() for x in coda.glob("*.json")]; libera()
    st.write_text(json.dumps({"ora": time.time(), "video": {pr["id"]: "private"}, "programmati": {pr["id"]: atteso_}})); x = leggi_()
    ok("programmato: dice quando, e si cambia o si annulla " + " | ".join(re.findall(r'class="frase">([^<]*)', x) + [w_ for w_ in ("Uscita programmata", "alle 09:30", "Cambia giorno e ora", "Annulla la programmazione", "Pubblica subito") if w_ not in x]), "Uscita programmata" in x and "alle 09:30" in x and "Cambia giorno e ora" in x and "Annulla la programmazione" in x and "Pubblica subito" in x)
    y = chiedi("/azione", "POST", q_, biscotto=b)[2].decode(); ok("annullare chiede conferma", "Annullare la programmazione?" in y and not quante())
    s = chiedi("/conferma", "POST", {"gettone": g, "conferma": re.search(r'name="conferma" value="([^"]+)"', y)[1]}, biscotto=b)[0]; r_ = [json.loads(f_.read_text()) for f_ in coda.glob("*.json")]
    ok("annullata: in fila senza data", s == 303 and r_[0]["azione"] == "programma" and r_[0]["data"] == "")
    [x.unlink() for x in coda.glob("*.json")]; st.unlink(); libera()
    # dopo il rifiuto YouTube ha risposto di nuovo: non sono piu' «finiti». Una richiesta senza risposta non vale
    righe_ = lambda *r: reg_p.write_text("".join(json.dumps({"m": "videos.update", "da": "pc"} | y) + "\n" for y in r))
    righe_({"ts": ora_ - 200, "c": 0, "finiti": 1}, {"ts": ora_ - 100, "c": 50}); x = chiedi("/progetti", biscotto=b)[2].decode(); ok("punti: risposta dopo il rifiuto, si puo' riprovare", "<b>Finiti</b>" not in x and "ha risposto di nuovo" in x)
    righe_({"ts": ora_ - 200, "c": 0, "finiti": 1}, {"ts": ora_ - 100, "c": 50, "rete": 1}); ok("punti: una caduta di rete non e' una risposta", "<b>Finiti</b>" in chiedi("/progetti", biscotto=b)[2].decode())
    reg_p.unlink()
    # code messe al posto dei file che scrive il montatore: la pagina non si ferma ad aspettarle
    def coda_al_posto(f_, via):
        prima = f_.read_bytes() if f_.exists() else None; f_.unlink(missing_ok=True); os.mkfifo(f_); r = []
        x = threading.Thread(target=lambda: r.append(chiedi(via, biscotto=b)[0]), daemon=True); x.start(); x.join(4)
        try: os.close(os.open(f_, os.O_WRONLY | os.O_NONBLOCK))        # se qualcuno e' appeso, lo si libera
        except OSError: pass
        f_.unlink(); prima is None or f_.write_bytes(prima); return r[0] if r else "appesa"
    for f_, via, atteso in ((reg_p, "/progetti", 200), (t / "uscite/pronto/video.mp4", "/f/pronto/video", 404), (t / "uscite/pronto/scheda.json", "/v/pronto", 200), (t / "uscite/telegram_fatti.json", "/v/pubblico", 200)):
        c = coda_al_posto(f_, via); ok(f"coda al posto di {f_.name}: la pagina risponde {c}", c == atteso)
    libera()
    # quanto costa ogni azione: sotto i limiti, coi numeri che usa l'operaio
    def costi_(tutti=44, car=0, fin=None, voci=({"azione": "canale_aggiorna", "stato": "fatto", "punti": 26},)):
        h_ = pagine.costi({"punti": {"tutti": tutti, "pagina": tutti, "caricamenti": car, "finiti": fin, "ultima": time.time(), "dalle": None}, "voci": list(voci)})
        return {n_: (b_, c_) for a_, b_, c_ in re.findall(r'<tr><th scope="row">(.*?)</th><td>(.*?)</td><td>(.*?)</td></tr>', h_) for n_ in a_.split(", ")}
    r = costi_(); ok("costi: gli stessi dell'operaio", all(r[x[0]][0] == str(x[1]) for k, x in (comune.AZIONI | comune.LETTURE).items() if not k.startswith(("tiktok", "instagram"))) and not any("TikTok" in k or "Instagram" in k for k in r))
    ok("costi: quante volte ancora oggi", (r["Pubblica"], r["Carica privato"], r["Monta il video"], r["Aggiorna il canale"]) == (("52", "191"), ("452", "22"), ("0", "sempre"), ("26", str(9956 // 26))) and costi_(car=99)["Carica privato"][1] == "1")
    ok("costi: punti finiti o superati, zero volte", all((r := costi_(**k_))["Pubblica"][1] == "0" and r["Monta il video"][1] == "sempre" for k_ in ({"tutti": 12000}, {"fin": time.time()})) and "Aggiorna il canale" not in costi_(voci=()))
    x = chiedi("/progetti", biscotto=b)[2].decode(); ok("costi: in pagina, sotto i limiti", x.index("Caricamenti</dt>") < x.index("Quanto costa ogni azione") < x.index("Punti e caricamenti ripartono"))
    # l'ultima azione andata male si legge in cima, non solo in fondo
    reg.write_text(json.dumps({"voci": [v | {"stato": "errore", "testo": "Telegram dice di no.", "azione": "completa", "righe": []}]})); x = chiedi("/v/privato", biscotto=b)[2].decode()
    ok("azione non riuscita: motivo in cima, col rimando", 'class="allarme" role="status"' in x and 0 < x.find("Telegram dice di no.") < x.find("<h2>Azioni su questo video") and 'href="#azioni"' in x)
    reg.write_text(json.dumps({"voci": [v | {"stato": "errore", "testo": "Vecchio.", "azione": "completa", "righe": [], "fine": time.time() - 90000}]})); ok("di ieri l'altro: solo in fondo", 'class="allarme" role="status"' not in chiedi("/v/privato", biscotto=b)[2].decode()); reg.unlink()
    # file nella forma di altri programmi: non sono video di qui, e la chiave col punto non esiste
    (t / "uscite/serie/1_video.stato.json").write_text('{"id": "AAAAAAAAAA9"}'); ok("<video>.stato.json: ignorato", "AAAAAAAAAA9" not in str(web.comune.elementi()) and chiedi("/v/serie.1_video", biscotto=b)[0] == 404); (t / "uscite/serie/1_video.stato.json").unlink()
    # canale mai collegato: lo si dice con i passi, senza allarme, e ogni azione su YouTube e' ferma
    slegato[0] = True; time.sleep(.8); frase = "Il canale non è collegato: <a href=\'/aiuto#youtube\'>ecco i passi</a>"
    for via in ("/", "/progetti", "/numeri"):
        x = chiedi(via, biscotto=b)[2].decode().replace('"/aiuto#youtube"', "'/aiuto#youtube'"); ok(f"non collegato {via}: frase coi passi, niente rosso", frase in x and 'class="allarme"' not in x and "class='allarme'" not in x and 'action="/aggiorna"' not in x)
    s, _, x = chiedi("/azione", "POST", m | {"azione": "carica", "oggetto": "pronto"}, biscotto=b); ok("non collegato: non si carica, e dice perche'", s == 409 and "non è collegato" in x.decode() and "/aiuto#youtube" in x.decode() and quante() == 0)
    ok("non collegato: niente letture a mano", chiedi("/lettura", "POST", {"cosa": "stati", "gettone": g}, biscotto=b)[0] == 409 and chiedi("/aggiorna", "POST", {"gettone": g}, biscotto=b)[0] == 409 and quante() == 0)
    x = chiedi("/aiuto", biscotto=b)[2].decode(); ok("Aiuto: i passi ci sono, e mai un compose up a mano", 'id="youtube"' in x and "client.json" in x and "up -d" not in x)
    slegato[0] = False; time.sleep(.8); ok("collegato: la frase sparisce", all("non è collegato" not in chiedi(via, biscotto=b)[2].decode() for via in ("/", "/progetti", "/numeri"))); libera()
    # letture chieste a mano: lista chiusa, una per volta, non piu' di una al minuto
    l_ = {"cosa": "stati", "gettone": g}
    ok("lettura: solo quelle in elenco", chiedi("/lettura", "POST", l_ | {"cosa": "pubblica"}, biscotto=b)[0] == 404 and chiedi("/lettura", "POST", l_ | {"cosa": ""}, biscotto=b)[0] == 404 and quante() == 0)
    ok("lettura: gettone e origine", chiedi("/lettura", "POST", l_ | {"gettone": "x"}, biscotto=b)[0] == 403 and chiedi("/lettura", "POST", l_, biscotto=b, origine="https://evil.test")[0] == 403 and chiedi("/lettura", biscotto=b)[0] == 405 and quante() == 0)
    s, h, _ = chiedi("/lettura", "POST", l_, biscotto=b)
    ok("lettura: in fila, forma chiusa", (s, h["location"]) == (303, "/progetti") and quante() == 1 and {k: v for k, v in json.loads(next(coda.glob("*.json")).read_text()).items() if k != "quando"} == {"azione": "stati", "oggetto": "", "guardato": False})
    ok("lettura: una per volta", chiedi("/lettura", "POST", l_, biscotto=b)[0] == 409 and quante() == 1 and "name=\"cosa\"" not in chiedi("/progetti", biscotto=b)[2].decode())
    [x.unlink() for x in coda.glob("*.json")]
    reg.write_text(json.dumps({"voci": [v | {"azione": "stati", "oggetto": "", "titolo": "", "stato": "fatto"}]}))
    ok("lettura: appena fatta, si aspetta", b"meno di un minuto" in (x := chiedi("/lettura", "POST", l_, biscotto=b))[2] and x[0] == 409 and b"Aggiorna stati" in chiedi("/progetti", biscotto=b)[2])
    reg.write_text(json.dumps({"voci": [v | {"azione": "stati", "oggetto": "", "titolo": "", "stato": "fatto", "fine": time.time() - 61}]}))
    ok("lettura: dopo un minuto si puo'", chiedi("/lettura", "POST", l_, biscotto=b)[0] == 303); [x.unlink() for x in coda.glob("*.json")]
    reg.write_text("{rotto")
    ok("registro rotto: niente azioni", chiedi("/azione", "POST", m, biscotto=b)[0] == 409 and quante() == 0)
    reg.unlink()

    # errore interno: pagina propria; in «docker logs» e nel file solo tipo e punto del codice
    vero_e, errori = pagine.elenco, Path(os.environ["ERRORI_LOG"])
    pagine.elenco = lambda *a: (_ for _ in ()).throw(RuntimeError("password=SEGRETA"))
    s, h, x = chiedi("/progetti", biscotto=b)
    pagine.elenco = vero_e
    for _ in range(40):                                  # la riga esce dopo la risposta
        if "RuntimeError" in schermo.getvalue() and errori.stat().st_size:
            break
        time.sleep(.05)
    for cosa, grezzo in {"lunghezza a parole": b"GET / HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n", "riga a caso": b"GARBAGE\r\n\r\n", "header rotto": b"GET / HTTP/1.1\r\nHost x\r\n\r\n"}.items():
        with socket.create_connection(("127.0.0.1", 8000), 5) as c:
            c.sendall(grezzo); v = b""
            while y := c.recv(65536):
                v += y
        su, _, giu_ = v.partition(b"\r\n\r\n"); righe_ = su.decode().split("\r\n")
        ok(f"400 malformata, {cosa}: header nostri, pagina muta", righe_[0].startswith("HTTP/1.1 400 ") and testate({k.lower(): z for k, _, z in (y.partition(": ") for y in righe_[1:])}) and giu_ == chiedi("/")[2])
    ok("500 proprio con gli header", s == 500 and testate(h) and b"Ricarica la pagina" in x and b"SEGRETA" not in x)
    ok("nel log solo tipo e punto", re.search(r"^errore: RuntimeError in web\.casa:\d+$", schermo.getvalue(), re.M) and "SEGRETA" not in schermo.getvalue())
    ok("anche su file, con l'ora", re.search(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ ERROR errore: RuntimeError in web\.casa:\d+$", errori.read_text(), re.M) and "SEGRETA" not in errori.read_text())

    # un filtro solo: attacchi, uvicorn, eccezioni non prese
    gettone = "123456789:" + "Ab3dE" * 7
    CHIARI = {"Telegram": (gettone, "Ab3dEAb3d"), "Telegram tagliato": (gettone[:24], "Ab3dEAb3d"), "coda di un gettone": (gettone[12:], "Ab3dEAb3d"), "OpenAI": ("sk-proj-Zz9yXx8w", "Zz9y"), "Claude": ("sk-ant-api03-Zz9y", "Zz9y"),
              "Grok": ("xai-Zz9yXx8w", "Zz9y"), "Gemini nuovo": ("AQ.Zz9yXx8w", "Zz9y"), "Gemini": ("AIzaZz9yXx8w", "Zz9y"), "Google": ("ya29.Zz9y", "Zz9y"), "Google lungo": ("1//0Zz9yXx8w", "Zz9y"), "utente e password": ("http://capo:Zz9y/w@nas.casa/x", "Zz9y"),
              "IP di casa": ("192.168.0.10:80", "168.0.10"), "IP di rete privata": ("100.64.0.10", "64.0.10"), "WiFi": ("WiFi 'casaZz9y'", "Zz9y"), "SSID": ("ssid=casaZz9y mia", "Zz9y"), "campo": ("password=Zz9yXx", "Zz9y"), "Bearer": ("Bearer Zz9y", "Zz9y"),
              "Basic": ("Authorization: Basic Zq7Kp2aaaa1111", "Zq7K"), "Basic da solo": ("basic Zq7Kp2aaaa1111", "Zq7K"), "WiFi senza virgolette": ("wifi casa_Zq7Kp2", "Zq7K"), "WiFi coi due punti": ("wifi: casa_Zq7Kp2", "Zq7K"), "WiFi con l'uguale": ("Wi-Fi=casa_Zq7Kp2", "Zq7K"), "SSID senza uguale": ("SSID casa_Zq7Kp2", "Zq7K"),
              "gettone spezzato da un segno invisibile": ("sk-\u200bAbcZq7Kp2", "Zq7K"), "parola spezzata": ("pass\u2060word=Zq7Kp2", "Zq7K")}
    for nome, (x, resta) in CHIARI.items():
        ok(f"filtro {nome}", resta not in comune.pulisci("prima " + x + " dopo") and comune.pulisci("prima " + x + " dopo").startswith("prima "))
        ok(f"filtro {nome} a cavallo del taglio", all(resta not in comune.pulisci("p " * (n // 2) + x, 200) for n in range(180, 200, 2)))
    for x in ("ERRORE: HttpError 403 quotaExceeded", "manca TELEGRAM_TOKEN in segreti/telegram.env", "verificare il canale su youtube.com/verify, poi «completa»", "https://www.youtube.com/@canale", "fatto: uscite/un_nome_di_progetto_molto_lungo_ma_buono/video.mp4  1920x1080",
              "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0", "8.8.8.8"):
        ok(f"filtro: resta {x[:30]}", comune.pulisci(x) == x)
    a = time.perf_counter()
    for x in ("1" * 16000, "a:" * 8000 + "@", ":" * 16000, "aA1-" * 4000, "ssid " * 3000, "10." * 5000):
        comune.pulisci(x)
    ok(f"filtro: testi fatti apposta non lo bloccano {time.perf_counter() - a:.2f}", time.perf_counter() - a < 1)
    sic._conti.clear(); libera()
    chiedi("/bot" + gettone + "/getMe", ip_="192.0.2.77", User_Agent="spia " + gettone + " http://capo:Zz9y@192.168.0.10/")
    logging.getLogger("uvicorn.error").error("rotto %s", gettone)
    logging.getLogger("altro").warning("a capo\n2026-01-01 SICUREZZA {} sk-proj-Zz9yXx8w")
    f_ = threading.Thread(target=lambda: 1 / int("0")); f_.start(); f_.join()
    righe = Path(os.environ["SICUREZZA_LOG"]).read_text("utf-8"); tutto_ = righe + schermo.getvalue() + errori.read_text("utf-8")
    ok("attacco col gettone nell'indirizzo: evento scritto, gettone no", '"ip": "192.0.2.77"' in righe and "/bot[tolto]/getMe" in righe and not any(x in tutto_ for x in ("Ab3dEAb3d", "Zz9y", "192.168.0.10")))
    ok("uvicorn passa dal filtro", "errore: rotto [tolto]" in errori.read_text("utf-8") and "errore: rotto [tolto]" in schermo.getvalue())
    ok("eccezione non presa: solo il tipo", "errore non previsto: ZeroDivisionError in " in errori.read_text("utf-8") and "Traceback" not in tutto_ and "division by" not in tutto_)
    ok("una riga resta una riga", not re.search(r"^2026-01-01 SICUREZZA", tutto_, re.M))

    # uscita e cambio del file
    ok("esci", chiedi("/esci", "POST", {"gettone": g}, biscotto=b)[0] == 303 and chiedi("/", biscotto=b)[2] == b0)
    b, g = dentro()
    accesso(f, sessioni="cd" * 32)
    ok("accesso cambiato: sessioni vecchie nulle", chiedi("/", biscotto=b)[2] == b0)
    b, g = dentro()
    accesso(f, totp=None)
    ok("codice tolto: sessioni vecchie nulle", chiedi("/", biscotto=b)[2] == b0)
    accesso(f)

    # freni
    libera(); i = "203.0.113.7"
    c = [chiedi("/", ip_=i, X_Forwarded_For=f"203.0.113.{j}")[0] for j in range(32)]
    ok("30 al minuto senza sessione, X-Forwarded-For non conta", c == [200] * 30 + [429] * 2)
    libera()
    c = [chiedi("/", ip_=f"2001:db8:1:1::{j}")[0] for j in range(32)]
    ok("IPv6: conta il blocco /64", c[-1] == 429)
    libera(); vera = web.tentativi.q; web.tentativi.q = 99
    c = [entra(ip_=i, modulo={"password": "x"})[0] for _ in range(11)]
    ok("dieci errori: blocco", c == [401] * 10 + [429])
    ok("bloccato anche con i dati giusti", entra(ip_=i)[0] == 429 and web.bloccati[i] - time.monotonic() > 1700)
    ok("gli altri entrano", entra()[0] == 303)
    libera(); web.tentativi.q = vera
    ok("tetto agli accessi", [entra(ip_=i, origine=None)[0] for _ in range(11)][-1] == 429)
    libera()
    for _ in range(40):
        web.falliti.segna("tutti")
    c = [entra(modulo={"password": "x"})[0] for _ in range(8)]
    ok(f"freno mondiale {c}", c == [401] * 6 + [429] * 2)
    def pieno():
        libera()
        for _ in range(40):
            web.falliti.segna("tutti")
        for _ in range(6):
            web.lento.segna("tutti")
    pieno(); ok("freno mondiale pieno: chi non e' mai entrato aspetta", entra()[0] == 429)
    d = (dispositivo or ["x=x; "])[0]; noto = d.split(";")[0]
    ok("dispositivo gia' entrato: entra lo stesso", entra(biscotto=noto)[0] == 303)
    ok("cookie del dispositivo chiuso", all(x in d for x in ("__Host-", "Secure", "HttpOnly", "SameSite=Strict", "Path=/", "Max-Age=15552000")))
    ok("il dispositivo da solo non fa entrare", chiedi("/", biscotto=noto)[2] == b0 and entra(biscotto=noto, modulo={"password": "x"})[0] == 401)
    pieno(); ok("cookie del dispositivo inventato: niente corsia", entra(biscotto=noto[:-1] + ("0" if noto[-1] != "0" else "1"))[0] == 429)
    pieno(); c = [entra(biscotto=noto, modulo={"password": "x"})[0] for _ in range(11)]
    ok(f"dieci errori dal dispositivo: corsia chiusa {c}", c == [401] * 10 + [429])
    libera(); web.accesso.in_attesa = 6
    ok("fila dei calcoli piena: un posto resta al dispositivo", entra()[0] == 429 and entra(biscotto=noto)[0] == 303)
    web.accesso.in_attesa = 0
    pieno(); accesso(f, sessioni="ef" * 32); ok("accesso cambiato: dispositivi vecchi nulli", entra(biscotto=noto)[0] == 429)
    accesso(f); libera()
    c = [entra(ip_=f"2001:db8:7:{j}::1", modulo={"password": "x"})[0] for j in range(31)]
    ok("IPv6: trenta errori da un /48, /64 sempre diverso: blocco", c == [401] * 30 + [429])
    ok("IPv6: gli altri /48 no", entra(ip_="2001:db8:8::1")[0] == 303)
    libera()
    for j in range(9):
        entra(ip_=f"2001:db8:9:{j}::1", modulo={"password": "x"})
    ok("IPv6: pochi errori, i vicini entrano", entra(ip_="2001:db8:9:ff::1")[0] == 303)

    # cento moduli lasciati a meta': chi e' dentro non se ne accorge, chi e' noto entra
    b, g = dentro(); noto = (dispositivo or ["x=x"])[0].split(";")[0]

    def lento(ip_):
        q = socket.create_connection(("127.0.0.1", 8000), 10)
        q.sendall(f"POST /accesso HTTP/1.1\r\nHost: x\r\ncf-connecting-ip: {ip_}\r\nOrigin: http://localhost:8000\r\nContent-Type: application/x-www-form-urlencoded\r\nContent-Length: 100\r\n\r\n".encode())
        return q
    a = time.monotonic(); prese = [lento(f"192.0.2.{j}") for j in range(101)]; time.sleep(.5)
    ok("moduli lenti: chi e' dentro lavora", [chiedi("/stato.json", biscotto=b)[0] for _ in range(3)] == [200] * 3)
    libera(); ok("moduli lenti: il dispositivo noto entra", entra(biscotto=noto)[0] == 303)
    ok("moduli lenti: attesa corta", b" 413 " in ricevi(prese[0]) and time.monotonic() - a < 6)
    [q.close() for q in prese]; libera(); conti = []
    sic.hashlib.scrypt = lambda *a, **k: conti.append(1) or vero(*a, **k)
    prese = [lento(f"192.0.2.{j}") for j in range(200, 206)]; time.sleep(.3); [q.close() for q in prese]; time.sleep(.7)
    ok(f"modulo staccato a meta': nessun calcolo {len(conti)}", not conti)
    sic.hashlib.scrypt = vero; libera()
    prese = [lento("192.0.2.200") for _ in range(3)]; prese[2].settimeout(1.5)
    ok("moduli lenti: due per IP", b" 503 " in ricevi(prese[2]))
    [q.close() for q in prese]
    b, g = dentro()
    ok("due schede: gia' dentro, si va all'elenco", (lambda r: r[0] == 303 and r[1].get("location") == "/" and "set-cookie" not in r[1])(entra(biscotto=b)))
    ok("due schede: da un altro sito no", entra(biscotto=b, origine="https://evil.test")[0] == 403)

    # in http da questo computer: Safari rifiuta i cookie Secure, li' hanno un altro nome. Fuori non valgono
    PUB = ("__Host-dispositivo", "__Host-pannello"); CASA_ = ("casa-dispositivo", "casa-pannello")
    com = lambda: tuple(x.split("=")[0] for x in messi)
    chiusi = lambda sicuri: all(("; Secure" in x) == sicuri and all(y in x for y in ("; HttpOnly", "; SameSite=Strict", "; Path=/;")) and "omain" not in x for x in messi)
    libera(); s = entra(casa=True)[0]; ok(f"in casa: cookie senza Secure, gli altri limiti uguali {com()}", s == 303 and com() == CASA_ and chiusi(False))
    nd, nb = (x.split(";")[0] for x in messi); vb = nb.split("=", 1)[1]
    ok("in casa: si e' dentro", chiedi("/stato.json", casa=True, biscotto=nb)[0] == 200)
    ok("in casa: chi e' fuori vede la stessa pagina", chiedi("/", casa=True)[2] == b0 and chiedi("/v/pronto", casa=True, biscotto=nb + "x")[2] == b0)
    ok("in casa: doppio cookie, fuori", chiedi("/", casa=True, biscotto=nb + "; casa-pannello=x")[2] == b0)
    libera(); entra(); ps = messi[1].split(";")[0]; due = nb + "; " + ps
    ok("in casa: vale anche il cookie Secure", chiedi("/stato.json", casa=True, biscotto=ps)[0] == 200)
    ok("dal tunnel il nome di casa non vale", chiedi("/", biscotto=nb)[2] == b0 and chiedi("/", biscotto=nb, host="localhost:8000")[2] == b0 and chiedi("/stato.json", biscotto=ps)[0] == 200)
    ok("cambiargli nome non serve", chiedi("/", biscotto="__Host-pannello=" + vb)[2] == b0 and chiedi("/", casa=True, biscotto="__Host-pannello=" + vb)[2] == b0 and chiedi("/", casa=True, biscotto=ps.replace("__Host-", "casa-"))[2] == b0
       and not web.accesso.dispositivo(nd.split("=", 1)[1]) and web.accesso.dispositivo(nd.split("=", 1)[1], True))
    for o in ("http://localhost:9999", "null", None):      # un altro servizio sullo stesso computer: il cookie arriva, la richiesta no. E resta scritto
        sic._conti.clear(); v = f.parent.parent / "coda/sicurezza/pannello.log"; q = v.read_text("utf-8").count("origine_negata")
        ok(f"in casa: Origin {o} con la sessione, rifiutato e segnato", chiedi("/azione", "POST", {}, casa=True, biscotto=nb, origine=o)[0] == 403 and v.read_text("utf-8").count("origine_negata") == q + 1)
    g2 = re.search(rb'name="gettone" value="(\w+)"', chiedi("/", casa=True, biscotto=due)[2])[1].decode()
    ok("in casa: con due sessioni «Esci» le chiude tutte e due", chiedi("/esci", "POST", {"gettone": g2}, casa=True, biscotto=due)[0] == 303 and all(chiedi("/", casa=True, biscotto=x)[2] == b0 for x in (due, nb, ps)))
    libera(); entra(casa=True); nd, nb = (x.split(";")[0] for x in messi)
    for nome, x in {"tunnel": {"cf-ray": "1"}, "x-forwarded-proto": {"x-forwarded-proto": "https"}, "x-forwarded-for": {"x-forwarded-for": "127.0.0.1"}, "forwarded": {"forwarded": "proto=https"}, "nome estraneo": {"host": "evil.test:8000"},
                    "altra porta": {"host": "localhost:8001"}, "nome allungato": {"host": "localhost:8000.evil.test"}, "nome non ammesso": {"host": "127.0.0.1:8000"}}.items():
        libera(); v = chiedi("/", casa=True, biscotto=nb, **x)[2] == b0; s = entra(casa=True, **x)[0]
        ok(f"{nome}: non e' casa {com()}", v and s == 303 and com() == PUB and chiusi(True))
    libera(); ok("in casa: Origin estraneo no", entra(casa=True, origine="https://evil.test")[0] == 403 and not messi)
    for _ in range(40):
        web.falliti.segna("tutti")
    for _ in range(6):
        web.lento.segna("tutti")
    ok("in casa: il dispositivo e' riconosciuto", entra(casa=True)[0] == 429 and entra(casa=True, biscotto=nd)[0] == 303)
    libera(); web.accesso.ultimo = 0
    g_ = lambda k: re.search(rb'name="gettone" value="(\w+)"', chiedi("/", casa=True, biscotto=k)[2])[1].decode()
    s = chiedi("/account/togli", "POST", {"gettone": g_(nb), "password": PAROLA, "codice": codice(), "sicuro": "si"}, casa=True, biscotto=nb)[0]
    ok(f"in casa: tolto il codice, cookie nuovi di casa {s} {com()}", s == 303 and com() == CASA_ and chiusi(False) and chiedi("/", casa=True, biscotto=nb)[2] == b0)
    accesso(f); libera(); entra(casa=True); nb = messi[1].split(";")[0]
    nuova = "parola nuova di prova 8"; s = chiedi("/account/password", "POST", {"gettone": g_(nb), "password": PAROLA, "codice": codice(1), "nuova": nuova, "ancora": nuova}, casa=True, biscotto=nb)[0]
    ok(f"in casa: password cambiata, cookie nuovi di casa {s} {com()}", s == 303 and com() == CASA_ and chiusi(False) and chiedi("/", casa=True, biscotto=nb)[2] == b0)
    nb = messi[1].split(";")[0]; ok("in casa: dentro coi cookie nuovi", chiedi("/stato.json", casa=True, biscotto=nb)[0] == 200)
    s = chiedi("/esci", "POST", {"gettone": g_(nb)}, casa=True, biscotto=nb)[0]
    ok(f"in casa: uscita {messi}", s == 303 and messi == ["casa-pannello=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict"] and chiedi("/", casa=True, biscotto=nb)[2] == b0)
    accesso(f); b, g = dentro(); s = chiedi("/esci", "POST", {"gettone": g}, biscotto=b)[0]
    ok("dal tunnel: uscita come prima", s == 303 and messi == ["__Host-pannello=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict"])
    b, g = dentro()
    web.dentro.d.clear()
    c = [chiedi("/stato.json", biscotto=b)[0] for _ in range(125)]
    ok("120 al minuto con sessione", c.count(200) == 120 and c[-1] == 429)
    s, h, x = chiedi("/s/stile.css", biscotto=b)
    ok("i file hanno il loro tetto", s == 200 and testate(h))

    # registro degli attacchi
    sic._conti.clear(); libera()
    for _ in range(9):
        chiedi("/wp-login.php%0a2026%20SICUREZZA%e2%80%ae", ip_=i, User_Agent="x\ty")
    righe = Path(os.environ["SICUREZZA_LOG"]).read_text("utf-8")
    ok("registro: cinque righe per tipo", sum("wp-login" in r for r in righe.splitlines()) == 5)
    ok("registro: ogni riga e' un evento", all(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z SICUREZZA \{.*\}", r) and json.loads(r.split("SICUREZZA ", 1)[1])["tipo"] for r in righe.splitlines()))
    ok("registro: niente caratteri strani ne' segreti", not re.search("[\t\u202e]", righe) and PAROLA not in righe and codice() not in righe and TOTP not in righe and b.split("=")[1][:20] not in righe)
    ok("registro: tipi", {"login_fallito", "blocco", "bloccato", "troppe", "origine_negata", "gettone_sbagliato", "troppo_grande", "sonda", "accessi_chiusi", "accesso_riuscito"} <= {json.loads(r.split("SICUREZZA ", 1)[1])["tipo"] for r in righe.splitlines()})
    esito()


# ------------------------------------------------------------------ parte «operaio»: comandi finti, niente due volte
def operaio():
    t = Path(tempfile.mkdtemp())
    dati(t); finti(t)
    os.environ.update(ambiente(t) | {"SEGRETO_FINTO": "x"})
    sys.path[:0] = ["/pannello", "/strumenti", "/app"]
    coda, esiti, u = t / "coda/richieste", t / "coda/esiti", t / "uscite"
    os.environ["BLOCCA"] = str(t / "blocca")
    acceso = lambda: subprocess.Popen([sys.executable, "-c", TENUTI], stdout=open(t / "operaio.log", "ab"), stderr=subprocess.STDOUT, env=os.environ | {"ERRORI_LOG": f"{t}/coda/esiti/errori.log"})
    montatore = lambda: subprocess.Popen([sys.executable, "/pannello/montatore.py"], stdout=open(t / "montatore.log", "ab"), stderr=subprocess.STDOUT, env=os.environ | {"ERRORI_LOG": f"{t}/coda/montaggio/errori.log"})
    vivi = lambda: [r for x in Path("/proc").iterdir() if x.name.isdigit() and f"{t}/app/".encode() in (r := _riga(x)) and b"/ai.py" not in r]
    tutte = lambda: [json.loads(r) for r in (u / "fatte.log").read_text().splitlines()] if (u / "fatte.log").exists() else []
    fatte = lambda: [x for x in tutte() if x[0] not in ("statistiche", "consigli") and x[1] != ["stati"]]          # le letture che partono da sole non sono azioni
    conto = [0]

    def chiedi(azione, oggetto, grezzo=None, **k):
        conto[0] += 1
        i = f"{time.time_ns():019d}-{conto[0]:016x}"
        x = grezzo if grezzo is not None else json.dumps({"azione": azione, "oggetto": oggetto, "quando": time.time(), "guardato": False} | k)
        (coda / f"{i}.part").write_text(x); (coda / f"{i}.part").rename(coda / f"{i}.json")
        return i

    def voce(i, attesa=15, finito=True):
        fine = time.time() + attesa
        while time.time() < fine:
            try:
                v = next((v for v in json.loads((esiti / "registro.json").read_text())["voci"] if v["id"] == i), None)
            except (OSError, ValueError):
                v = None
            if v and (not finito or v["stato"] != "in_corso"):
                return v
            time.sleep(.05)
        return {"stato": "MAI", "testo": "", "righe": [], "avanzamento": None}
    modo = lambda x="": (u / "modo").write_text(x)
    def normale():
        permesso = t / "segreti/permesso.json"; permesso.unlink(); p = acceso(); time.sleep(6); y = json.loads((esiti / "battito.json").read_text())
        ok(f"canale mai collegato: nessuna lettura da sola, e il battito lo dice {tutte()}", not tutte() and y["collegato"] is False and not json.loads((esiti / "registro.json").read_text() if (esiti / "registro.json").exists() else '{"voci": []}')["voci"])
        permesso.write_text("{}"); mo = montatore()

        # richieste non buone: nessun comando parte
        cattive = [chiedi("cancella", "pronto"), chiedi("monta", "../nuovo"), chiedi("monta", "nuovo; id"), chiedi("monta", "--help"), chiedi("carica", "nulla"), chiedi("telegram", "AAAAAAAAAA1"), chiedi("", "", "{rotto"), chiedi("", "", "[]"),
                   chiedi("monta", ["nuovo"]), chiedi("monta", "nuovo", altro=1), chiedi("monta", "nuovo", quando=time.time() - 3600), chiedi("monta", "nuovo", quando=time.time() + 3600), chiedi("monta", "nuovo", quando=float("nan")),
                   chiedi("stati", "pronto"), chiedi("statistiche", "", altro=1), chiedi("stati", ["x"]), chiedi("stati", "", quando=time.time() - 3600),
                   chiedi("", "", "x" * 5000), chiedi("carica", "muto"), chiedi("carica", "privato"), chiedi("pubblica", "pronto"), chiedi("telegram", "privato"), chiedi("monta", "rotto"), chiedi("pubblica", "serie"), chiedi("privato", "serie.1_video"), chiedi("telegram", "serie.1_video")]
        (coda / f"{time.time_ns():019d}-{'f' * 16}.json").symlink_to(u / "pronto/scheda.json")
        ok("richieste non buone rifiutate", all(voce(i)["stato"] == "rifiutata" for i in cattive) and not fatte())
        ok("la fila si svuota", not [x for x in coda.glob("*.json") if not x.is_symlink()])

        modo("svelto")
        i = chiedi("monta", "nuovo"); v = voce(i)
        ok("monta", v["stato"] == "fatto" and fatte()[-1][:2] == ["studio", ["monta", "nuovo"]])
        prima = len(fatte()); (coda / f"{i}.json").write_text(json.dumps({"azione": "monta", "oggetto": "nuovo", "quando": time.time(), "guardato": False}))
        voce(chiedi("cancella", "x"))
        ok("stessa richiesta rimessa in fila: non riparte", len(fatte()) == prima and not (coda / f"{i}.json").exists())
        ok("stati riletti da fermo, senza altro ambiente", any(x[1] == ["stati"] for x in tutte()) and all("SEGRETO_FINTO" not in x[2] for x in tutte()))
        ok("i punti si sa che vengono da qui", "PUNTI_DA" in fatte()[-1][2])
        ok("al comando non arriva altro ambiente", "SEGRETO_FINTO" not in fatte()[-1][2] and "PANNELLO_FILE" not in fatte()[-1][2])
        for _ in range(200):                             # partono da sole quando la fila e' vuota: sotto carico ci mettono un po'
            if {x[0] for x in tutte() if x[0] in ("statistiche", "consigli") or x[1] == ["stati"]} == {"youtube", "statistiche", "consigli"}:
                break
            time.sleep(.05)
        time.sleep(.5)
        ok("stati, numeri e consigli letti da soli, da fermo, senza altro ambiente", {x[0] for x in tutte() if x[0] in ("statistiche", "consigli") or x[1] == ["stati"]} == {"youtube", "statistiche", "consigli"} and all("SEGRETO_FINTO" not in x[2] for x in tutte()))
        ok("i punti si sa che vengono da qui", "PUNTI_DA" in fatte()[-1][2])
        prima = len(tutte()); v = voce(chiedi("stati", "")); w = voce(chiedi("stati", ""))
        ok(f"stati a mano: letti, e non due volte di fila {w['testo']}", (v["stato"], v["testo"]) == ("fatto", "Letti da YouTube.") and w["stato"] == "rifiutata" and "meno di un minuto" in w["testo"] and tutte()[prima][:2] == ["youtube", ["stati"]])
        modo("permesso"); v = voce(chiedi("statistiche", "")); modo("svelto")
        ok("numeri a mano senza permesso: detto chiaro", v["stato"] == "errore" and "permesso delle statistiche" in v["testo"])
        n = [x["azione"] for x in json.loads((esiti / "registro.json").read_text())["voci"]]
        ok(f"nel registro solo quelle chieste a mano {n.count('stati')} {n.count('statistiche')}", (n.count("stati"), n.count("statistiche")) == (3, 1))
        i = [chiedi("carica", "pronto"), chiedi("carica", "pronto")]; v = [voce(x) for x in i]
        ok("due carica in fila: uno solo", [x["stato"] for x in v] == ["avvisi", "rifiutata"] and sum(x[1][0] == "carica" for x in fatte()) == 1 and "youtube.com/verify" in v[0]["testo"])
        ok("punti e caricamenti contati", (v[0]["punti"], v[0]["caricamenti"], v[1]["punti"]) == (452, 1, 0))
        ok("telegram prima di pubblicare: no", voce(chiedi("telegram", "pronto"))["stato"] == "rifiutata")
        ok("togliere cio' che non e' fuori: no", all(voce(chiedi(*x))["stato"] == "rifiutata" for x in (("privato", "pronto"), ("togli", "pronto"), ("via", "pronto"), ("togli", "pubblico"), ("privato", "nuovo"), ("privato", "rotto"))))
        ok("pubblica", voce(chiedi("pubblica", "pronto"))["stato"] == "fatto" and fatte()[-1][1] == ["pubblica", "pronto", "--si"])
        ok("pubblica di nuovo: no", voce(chiedi("pubblica", "pronto"))["stato"] == "rifiutata")
        ok("telegram", voce(chiedi("telegram", "pronto"))["stato"] == "fatto" and fatte()[-1][:2] == ["tg", ["pubblica", "BBBBBBBBBB1", "--si"]])
        ok("telegram di nuovo: no", voce(chiedi("telegram", "pronto"))["stato"] == "rifiutata")
        ok("completa", voce(chiedi("completa", "privato"))["stato"] == "fatto")
        modo("rifiuto"); v = voce(chiedi("pubblica", "privato"))
        ok("rifiuto certo: errore spiegato", v["stato"] == "errore" and "Punti di oggi finiti" in v["testo"])
        modo("rete"); v = voce(chiedi("pubblica", "privato"))
        ok("risposta persa: incerto", v["stato"] == "incerto" and "guardare YouTube" in v["testo"])
        modo("svelto")
        ok("dopo un incerto serve aver guardato", voce(chiedi("pubblica", "privato"))["stato"] == "rifiutata" and voce(chiedi("pubblica", "privato", guardato=True))["stato"] == "fatto")
        modo("vietato"); ok("Telegram rifiuta: errore", voce(chiedi("telegram", "serie"))["stato"] == "errore")
        modo("appeso"); ok("Telegram non risponde: incerto", voce(chiedi("telegram", "serie"))["stato"] == "incerto")
        modo(); ok("post dall'esito ignoto: si sblocca solo dal PC", voce(chiedi("telegram", "serie", guardato=True))["stato"] == "rifiutata")
        modo("token"); v = voce(chiedi("completa", "privato"))
        ok("gettoni tolti dalle righe, anche lunghe oltre 4096", len(v["righe"]) == 6 and "dopo le lunghe" in v["righe"] and not any(x in str(v["righe"]) for x in ("AAAA", "ya29.abc", "\u202e", "ZZZZ", "coda")))
        registri = (esiti / "errori.log").read_text("utf-8") + (t / "operaio.log").read_text("utf-8")
        ok("esito incerto: errore grave nel registro", "pubblica: esito incerto" in (esiti / "errori.log").read_text("utf-8") and "telegram: esito incerto" in registri and "AAAA" not in registri)

        # un secondo operaio non parte; ucciso a meta' = incerto, mai ripetuto
        q = acceso(); q.wait(10)
        ok("secondo operaio: no", q.returncode == 1)
        (u / "nuovo2").mkdir(); shutil.copy(u / "nuovo/video.mp4", u / "nuovo2"); shutil.copy(u / "nuovo/scheda.json", u / "nuovo2"); shutil.copytree(t / "progetti/nuovo", t / "progetti/nuovo2")
        modo(); prima = len(fatte())
        i = chiedi("carica", "nuovo"); j = chiedi("carica", "nuovo2")
        voce(i, finito=False); fine = time.time() + 8
        while (a := voce(i, finito=False)["avanzamento"]) is None and time.time() < fine:
            time.sleep(.1)
        ok(f"avanzamento {a}", a in (10, 55, 90))
        subprocess.run(["pkill", "-9", "-f", f"{t}/app/youtube.py"]) if shutil.which("pkill") else [os.kill(int(x.name), 9) for x in Path("/proc").iterdir() if x.name.isdigit() and f"{t}/app/youtube.py".encode() in _riga(x)]
        p.kill(); p.wait()
        (coda / f"{i}.json").write_text(json.dumps({"azione": "carica", "oggetto": "nuovo", "quando": time.time(), "guardato": True}))      # la stessa richiesta torna indietro
        modo("svelto"); p = acceso()
        ok("ucciso a meta': incerto", voce(i)["stato"] == "incerto" and "guardare YouTube" in voce(i)["testo"])
        ok("la richiesta dopo, mai partita, parte", voce(j)["stato"] == "avvisi")
        time.sleep(2.5)
        ok("quella a meta' non riparte", [x[1] for x in fatte()[prima:]] == [["carica", "nuovo"], ["carica", "nuovo2"]] and not (coda / f"{i}.json").exists())
        ok("nemmeno chiesta di nuovo, finche' resta il segno", voce(chiedi("carica", "nuovo", guardato=True))["stato"] == "rifiutata")
        # spegnimento gentile: finisce quello che sta facendo
        modo("lento"); i = chiedi("completa", "privato"); voce(i, finito=False); p.send_signal(signal.SIGTERM); p.wait(15)
        ok("spento con calma: finisce", voce(i)["stato"] == "fatto")
        (esiti / "registro.json").write_text("{rotto"); q = acceso(); q.wait(10)
        ok("registro rotto: non parte", q.returncode == 1)

        # anteprima del post uguale a quella vera
        import comune, tg
        for ti, de in [("Titolo", "Uno.\n\n#no\nDue.\nTre #uno #due"), ("\U0001F3B5" * 90, "\U0001F3B5" * 900 + "\n#a" * 90), ("", "")]:
            ok("anteprima Telegram uguale al post", comune.post_telegram(ti, de) == tg.messaggio({"id": "x", "snippet": {"title": ti, "description": de, "thumbnails": {"d": {"width": 1, "url": ""}}}})["caption"])
        for de in ("Nulla.", "Playlist: https://www.youtube.com/playlist?list=PLabc_-1 fine", "https://evil.test/playlist?list=PLx"):
            ok("bottoni dell'anteprima uguali a quelli veri", comune.bottoni_telegram("AAAAAAAAAA1", de) == [(x[0]["text"], x[0]["url"]) for x in tg.bottoni({"id": "AAAAAAAAAA1", "snippet": {"description": de}})["inline_keyboard"]])

        # strumenti di accesso
        import builtins, contextlib, io, getpass
        import password_pannello as pw, codice_pannello as cp, sicurezza as sic
        f = pw.FILE

        def dialogo(fn, *risposte):
            r = iter(risposte); veri = builtins.input, getpass.getpass
            builtins.input = getpass.getpass = lambda *a: (lambda x: x() if callable(x) else x)(next(r))
            b = io.StringIO()
            try:
                with contextlib.redirect_stdout(b):
                    fn()
            except (SystemExit, StopIteration):
                pass
            finally:
                builtins.input, getpass.getpass = veri
            return b.getvalue()
        f.mkdir(); ok("una cartella al posto del file: negato", sic.leggi_accesso() is None)
        dialogo(pw.main, "", PAROLA, PAROLA); ok("cartella vuota tolta da sola", f.is_file()); f.unlink()
        dialogo(cp.main, "1"); ok("codice prima della password: no", not f.exists())
        dialogo(pw.main, "", PAROLA, PAROLA)
        ok("password senza codice: si entra, ed e' scritto apposta", json.loads(f.read_text()).get("senza_codice") is True and sic.leggi_accesso() is not None)
        a = json.loads(f.read_text())
        ok("codice sbagliato cinque volte: niente salvato", "Fatto" not in dialogo(cp.main, *["12"] * 5) and json.loads(f.read_text()) == a)
        segreti, vero = [], cp.codice
        cp.codice = lambda s, c: segreti.append(s) or vero(s, c)
        adesso = lambda: vero(segreti[-1], int(time.time() // 30)) if segreti else "0"
        dialogo(cp.main, "0", adesso); d = json.loads(f.read_text())
        ok("codice salvato, il resto intatto", d.get("totp") == segreti[-1] and {k: v for k, v in d.items() if k != "totp"} == {k: v for k, v in a.items() if k != "senza_codice"} and sic.leggi_accesso() is not None)
        ok("niente file a meta', leggibile solo dal proprietario", not list(f.parent.glob("*.part")) and f.stat().st_mode & 0o777 == 0o600)
        dialogo(cp.main, "no"); ok("rifarlo solo con SI", json.loads(f.read_text()) == d)
        dialogo(pw.main, "capo", PAROLA + "!", PAROLA + "!"); e = json.loads(f.read_text())
        ok("cambio password: il codice resta", e.get("totp") == d["totp"] and e["utente"] == "capo" and e["sessioni"] != d["sessioni"])
        dialogo(cp.togli, "no"); ok("codice tolto solo con SI", json.loads(f.read_text()) == e)
        dialogo(cp.togli, "si"); x = json.loads(f.read_text())
        ok("codice tolto dal PC: basta la password, sessioni chiuse", "totp" not in x and x["senza_codice"] is True and x["sessioni"] != e["sessioni"] and x["impronta"] == e["impronta"] and sic.leggi_accesso() is not None)
        f.write_text(json.dumps(e))
        # accesso di prima, insieme ai segreti del canale: si sposta da solo
        vecchio, buono = pw.VECCHIO, f.read_text(); sposta = lambda: subprocess.run([sys.executable, "/strumenti/password_pannello.py", "sposta"], capture_output=True, text=True)
        ok("il posto di prima", vecchio == t / "segreti/pannello.json")
        f.unlink(); vecchio.write_text(buono); r = sposta()
        ok("accesso spostato uguale, senza rifare niente", r.returncode == 0 and json.loads(f.read_text()) == json.loads(buono) and not vecchio.exists() and sic.leggi_accesso() is not None and f.stat().st_mode & 0o777 == 0o600)
        r = sposta(); ok("rifarlo non cambia niente", r.returncode == 0 and not r.stdout and json.loads(f.read_text()) == json.loads(buono))
        vecchio.write_text(json.dumps(json.loads(buono) | {"utente": "intruso"})); r = sposta()
        ok("un accesso messo dopo in segreti/ non vale", r.returncode == 0 and "ATTENZIONE" in r.stdout and json.loads(f.read_text())["utente"] == "capo" and vecchio.exists())
        vecchio.write_text(buono); sposta(); ok("interrotto fra copia e cancellazione: finisce dopo", not vecchio.exists() and f.exists())
        f.unlink(); vecchio.write_text("{rotto"); r = sposta(); ok("vecchio rotto: non si tocca e non entra nessuno", vecchio.exists() and not f.exists() and "Va scelta" in r.stdout and sic.leggi_accesso() is None)
        vecchio.unlink(); vecchio.symlink_to(u / "pronto/scheda.json"); sposta(); ok("un collegamento non si segue", not f.exists()); vecchio.unlink()
        vecchio.write_text(buono); dialogo(cp.main, "no"); ok("anche gli strumenti lo spostano", f.exists() and not vecchio.exists())
        ok("numeri uguali a quelli di riferimento", sic.codice(base64.b32encode(b"12345678901234567890").decode(), 1) == "287082")       # RFC 6238
        p.poll() is None and p.kill(); mo.kill()

    def divisi():
        # operaio e montatore: due contenitori, una azione sola per volta
        import comando, montatore as mm
        def nuovo(n):
            shutil.copytree(t / "progetti/pronto", t / "progetti" / n); (u / n).mkdir()
            [shutil.copy(u / "pronto" / x, u / n) for x in ("video.mp4", "scheda.json")]
            return n
        ammazza = lambda: [os.kill(int(x.name), 9) for x in Path("/proc").iterdir() if x.name.isdigit() and f"{t}/app/".encode() in _riga(x)]
        guarda, insieme = [True], [0]

        def spia():
            while guarda[0]:
                insieme[0] = max(insieme[0], len(vivi())); time.sleep(.05)
        threading.Thread(target=spia, daemon=True).start()
        batt, lavoro = t / "coda/montaggio/battito.json", t / "coda/montaggio/lavoro.json"
        os.environ["ATTESA_MONTATORE"] = "3"; modo("corto"); p = acceso()
        v = voce(chiedi("monta", "nuovo"), 30)
        ok("montatore spento: rifiutata e detta", v["stato"] == "rifiutata" and "montaggio è spento" in v["testo"] and not fatte())
        mo = montatore(); fine = time.time() + 8
        while not batt.exists() and time.time() < fine:
            time.sleep(.1)
        i, j, k = chiedi("monta", "nuovo"), chiedi("carica", nuovo("d1")), chiedi("monta", nuovo("d2"))
        v = [voce(x, 40) for x in (i, j, k)]
        ok(f"monta, carica, monta: in fila {[x['stato'] for x in v]} {insieme[0]}", [x["stato"] for x in v] == ["fatto", "avvisi", "fatto"] and insieme[0] == 1 and v[0]["fine"] <= v[1]["inizio"] and v[1]["fine"] <= v[2]["inizio"])
        ok("finito: l'ordine non c'e' piu'", not lavoro.exists())
        ok("al montaggio non arriva altro ambiente", not {"SEGRETO_FINTO", "PANNELLO_FILE", "AVVISI", "CODA"} & set(fatte()[0][2]))

        modo("lento"); i = chiedi("monta", "nuovo"); voce(i, finito=False); time.sleep(2)       # montatore ucciso a meta'
        mo.kill(); mo.wait(); ammazza()
        batt.write_text(json.dumps({"ora": time.time() - 50})); v = voce(i)      # come dopo quaranta secondi di silenzio
        ok(f"montatore morto a meta': errore, si puo' rifare {v['stato']}", v["stato"] == "errore" and "rimontare" in v["testo"])
        mo = montatore(); prima = len(fatte()); time.sleep(3)
        ok("riacceso: non riparte da solo", len(fatte()) == prima)

        modo("eterno"); i = chiedi("monta", "nuovo"); voce(i, finito=False); time.sleep(2)       # caduto e riacceso subito, con l'ordine ancora li'
        prima = len(fatte()); mo.kill(); mo.wait(); ammazza(); mo = montatore(); v = voce(i, 10); time.sleep(1.5)
        ok(f"montatore riacceso subito: interrotto, non rifatto {v['stato']}", v["stato"] == "errore" and len(fatte()) == prima and not vivi())
        i = chiedi("monta", "nuovo"); voce(i, finito=False)      # operaio ucciso a meta': il montaggio si ferma e quello dopo non gli va sopra
        fine = time.time() + 8
        while not vivi() and time.time() < fine:
            time.sleep(.05)
        p.kill(); p.wait(); p = acceso(); fine = time.time() + 6
        while vivi() and time.time() < fine:
            time.sleep(.1)
        ok("operaio riacceso: il montaggio di prima si ferma", not vivi()); modo("corto"); j = chiedi("completa", "privato")
        ok("operaio morto a meta': monta segnato interrotto", voce(i)["stato"] == "errore")
        ok(f"e niente due insieme {insieme[0]}", voce(j)["stato"] == "fatto" and insieme[0] == 1)

        # il lucchetto regge anche se un comando resta vivo da solo
        uno = open(t / "coda/montaggio/una_sola", "a"); __import__("fcntl").flock(uno, 2)
        modo("svelto"); prima = len(fatte()); i, j = chiedi("completa", "privato"), chiedi("monta", "nuovo"); time.sleep(5)
        ok("lucchetto preso: tutto aspetta, l'operaio e' vivo", len(fatte()) == prima and (coda / f"{i}.json").exists() and time.time() - json.loads((esiti / "battito.json").read_text())["ora"] < 5)
        uno.close(); ok("e poi parte", voce(i)["stato"] == "fatto" and voce(j)["stato"] == "fatto")

        # il montatore non e' fidato
        prima = len(fatte())
        (u / "d1x").mkdir(); shutil.copytree(t / "progetti/pronto", t / "progetti/d1x"); [shutil.copy(u / "pronto" / x, u / "d1x") for x in ("video.mp4", "scheda.json")]
        (t / "segreti/permesso.json").write_text("SEGRETISSIMO"); (u / "d1x/sottotitoli.srt").symlink_to(t / "segreti/permesso.json")
        v = voce(chiedi("carica", "d1x")); ok("un collegamento verso i segreti: non si carica", v["stato"] == "rifiutata" and "collegamento" in v["testo"] and len(fatte()) == prima)
        mo.kill(); mo.wait(); basta = [False]
        def falso():
            while not basta[0]:
                try:
                    o = json.loads(lavoro.read_text())
                    (t / "e.part").write_text(json.dumps({"id": o["id"], "finito": True, "codice": "0", "righe": ["123456789:" + "A" * 35, 7, "\u202ex\n" * 9]})); (t / "e.part").replace(t / "coda/montaggio/esito.json")
                except (OSError, ValueError):
                    pass
                (t / "b2.part").write_text(json.dumps({"ora": time.time()})); (t / "b2.part").replace(batt); time.sleep(.1)
        threading.Thread(target=falso, daemon=True).start(); time.sleep(.3)
        v = voce(chiedi("monta", "nuovo")); ok(f"esito falsificato: errore, righe ripulite {v['stato']}", v["stato"] == "errore" and "AAAA" not in str(v["righe"]) and "\u202e" not in str(v["righe"]))
        basta[0] = True; time.sleep(.3)
        for x in ('{"id": "1", "nome": "nuovo"}', json.dumps({"id": i, "nome": "../x"}), json.dumps({"id": i, "nome": "--help"}), "{rotto", "[]"):
            lavoro.write_text(x); ok(f"ordine non buono {x[:30]}", not mm.ordine())
        lavoro.unlink()
        ok("quanti processori: letto dal contenitore", (lambda q: q == "max" or len(os.sched_getaffinity(mo2.pid)) == -(-int(q) // 100000))(Path("/sys/fs/cgroup/cpu.max").read_text().split()[0]) if (mo2 := montatore(), time.sleep(2))[0] else False)
        mo2.kill(); guarda[0] = False
        ok("niente errori non previsti", not re.search("non previsto|Traceback", (t / "montatore.log").read_text() + (t / "operaio.log").read_text()))
        p.kill()

    def tenuti():
        # file tenuti aperti da Windows: l'azione finisce, una per volta, e niente resta «in corso» per sempre
        def nuovo(n):
            shutil.copytree(t / "progetti/pronto", t / "progetti" / n); (u / n).mkdir()
            [shutil.copy(u / "pronto" / x, u / n) for x in ("video.mp4", "scheda.json")]
            return n

        def tieni(x=""):
            (t / "b.part").write_text(x); (t / "b.part").replace(t / "blocca")

        def vivo(p):
            if p.poll() is None:
                return p
            return acceso()                                  # caduto: si riaccende, come fa Docker
        modo(); p, mo = acceso(), montatore()
        tieni("battito.json=-1"); i = chiedi("carica", nuovo("t1")); v = voce(i)
        ok(f"battito tenuto aperto: il caricamento finisce {v['stato']}", v["stato"] == "avvisi" and p.poll() is None and (u / "t1/caricato.json").exists())
        tieni(); p = vivo(p)
        i = chiedi("carica", nuovo("t2")); voce(i, finito=False); tieni("registro.json=-1"); j = chiedi("monta", nuovo("t3")); insieme = 0
        fine = time.time() + 8.5                             # oltre la fine del comando, che dura circa sei secondi
        while time.time() < fine:
            insieme = max(insieme, len(vivi())); time.sleep(.1)
        ok("registro bloccato: la richiesta dopo aspetta", (coda / f"{j}.json").exists() or p.poll() is not None)
        tieni(); p = vivo(p); v = voce(i); w = voce(j)
        ok(f"registro tenuto aperto: esito vero, una per volta {v['stato']} {w['stato']} {insieme}", (v["stato"], w["stato"], insieme) == ("avvisi", "fatto", 1) and v["inizio"] < v["fine"] <= w["inizio"])
        modo("svelto"); prima = len(fatte())
        tieni("registro.json=-1"); i = chiedi("completa", "privato"); time.sleep(6.5)
        ok("primo segno non scritto: niente e' partito", len(fatte()) == prima)
        tieni(); v = voce(i)
        ok(f"e dopo riparte da sola, una volta {v['stato']}", v["stato"] == "fatto" and len(fatte()) == prima + 1 and not any(x["stato"] == "in_corso" for x in json.loads((esiti / "registro.json").read_text())["voci"]))
        p = vivo(p); p.kill(); p.wait()
        i = f"{time.time_ns():019d}-{'e' * 16}"; (esiti / "presi" / i).touch(); (coda / f"{i}.json").write_text(json.dumps({"azione": "completa", "oggetto": "privato", "quando": time.time(), "guardato": False}))
        prima = len(fatte()); p = acceso(); v = voce(i, 6)
        ok(f"spento fra segno e registro: si vede, e non parte {v['stato']}", v["stato"] == "rifiutata" and "ripetila" in v["testo"] and len(fatte()) == prima and not (coda / f"{i}.json").exists())
        v = voce(chiedi("", "", '{"azione": "completa", "oggetto": "privato", "guardato": false, "quando": 1' + "0" * 400 + "}"), 6)
        ok("data enorme: rifiutata senza cadere", v["stato"] == "rifiutata" and p.poll() is None)
        p.kill(); p.wait(); mo.kill()

    def togliere():
        """I comandi veri sotto l'operaio vero: cosa si dice, e che le due parti non si fermino a vicenda."""
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import comune
        A, risposta, chieste = t / "vera", [(200, "")], []
        A.mkdir(); (A / "canale.json").write_text('{"id": "MIO"}'); (A / "tg.env").write_text("TELEGRAM_TOKEN=123456789:" + "finto" * 7 + "\n")
        [(A / f"{x}.py").write_text(VERI, "utf-8") for x in ("youtube", "tg")]
        (A / "studio.py").write_text((t / "app/studio.py").read_text("utf-8"), "utf-8")

        class H(BaseHTTPRequestHandler):
            def log_message(h, *a): pass

            def do_POST(h):
                chieste.append((h.path.rsplit("/", 1)[1], json.loads(h.rfile.read(int(h.headers["Content-Length"]))), time.time())); st, d = risposta[0]
                if not st: return h.connection.close()
                b = json.dumps({"ok": st == 200, "description": d, "result": True}).encode()
                h.send_response(st); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), H); srv.handle_error = lambda *a: None
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        (A / "tg_base").write_text(f"http://127.0.0.1:{srv.server_port}"); os.environ |= {"APP": str(A), "TG_CANALE": "@canale_finto"}
        P, Q = "-AAAAAAAAA2", "AAAAAAAAAA4"                 # progetti «pubblico» e «serie»

        impronta_ = lambda n: hashlib.sha256((u / n / "video.mp4").read_bytes() + (u / n / "scheda.json").read_bytes()).hexdigest()

        def fuori_(come="", tg=(200, ""), fatti=None):       # tutti e due pubblici e su Telegram
            (A / "modo").write_text(come); risposta[0] = tg; chieste.clear()
            pieno = {"privacyStatus": "public", "embeddable": True, "license": "youtube", "uploadStatus": "processed"}
            (A / "canale_vero.json").write_text(json.dumps({P: pieno, Q: pieno, "AAAAAAAAAA1": pieno | {"privacyStatus": "private"}}))
            (u / "pubblico/caricato.json").write_text(json.dumps({"id": P, "stato": "public", "fatti": ["miniatura", "sottotitoli"]}))
            (u / "serie/caricato.json").write_text(json.dumps({"id": Q, "stato": "public", "impronta": impronta_("serie"), "fatti": ["miniatura", "sottotitoli"]}))
            (u / "stati_canale.json").write_text(json.dumps({"ora": time.time() - 900, "video": {P: "public", Q: "public"}}))
            (u / "telegram_fatti.json").write_text(json.dumps(fatti or {"benvenuto": 2, P: 11, Q: 12}))
        vero = lambda i: json.loads((A / "canale_vero.json").read_text())[i]["privacyStatus"]
        tgf = lambda: json.loads((u / "telegram_fatti.json").read_text())
        e_ = lambda k: comune.elementi()[k]
        fuori_(); p, mo = acceso(), montatore()

        v = voce(chiedi("via", "pubblico")); e = e_("pubblico")
        ok(f"via: tolto da tutte e due {v['testo']}", v["stato"] == "fatto" and vero(P) == "private" and tgf() == {"benvenuto": 2, Q: 12} and [(m, x["message_id"]) for m, x, _ in chieste] == [("deleteMessage", 11)])
        giro = [json.loads(x) for x in (A / "fatte.log").read_text().splitlines()]; giro = [x[0] for x in giro if x[1] != ["stati"]]
        ok("prima YouTube, poi Telegram", giro == ["youtube", "tg"])
        ok("la pagina e' giusta subito", (e["stato"], e["telegram"]) == ("privato", False) and comune.blocco("telegram", e) == "Prima va reso pubblico." and comune.blocco("pubblica", e) is None)
        def lettura(x, di, i=P): (u / "stati_canale.json").write_text(json.dumps({"ora": time.time() + x, "video": {i: di}}))
        lettura(-900, "public"); a = e_("pubblico")["stato"]; lettura(3, "public"); b = e_("pubblico")["stato"]
        c0 = json.loads((u / "pubblico/caricato.json").read_text()); (u / "pubblico/caricato.json").write_text(json.dumps(c0 | {"stato_ora": time.time() - 600})); lettura(0, "public"); c = e_("pubblico")["stato"]
        ok(f"lettura vecchia o troppo vicina: resta privato; una nuova vale {a, b, c}", (a, b, c) == ("privato", "privato", "pubblico"))
        (u / "pubblico/caricato.json").write_text(json.dumps(c0)); lettura(-900, "private")
        ok("e «Manda su Telegram» torna dopo la pubblicazione", comune.blocco("telegram", e | {"stato": "pubblico"}) is None)

        v = voce(chiedi("privato", "serie")); e = e_("serie")
        ok(f"privato, il post resta {v['testo']}", v["stato"] == "fatto" and vero(Q) == "private" and (e["stato"], e["telegram"]) == ("privato", True) and not comune.blocco("togli", e))
        lettura(-900, "public", Q); ok("una lettura vecchia non lo riapre", e_("serie")["stato"] == "privato")
        v = voce(chiedi("pubblica", "serie")); e = e_("serie")
        ok(f"ripubblicato {v['testo']}", v["stato"] == "fatto" and vero(Q) == "public" and e["stato"] == "pubblico" and comune.blocco("pubblica", e))
        v = voce(chiedi("togli", "serie")); ok(f"solo il post {v['testo']}", v["stato"] == "fatto" and vero(Q) == "public" and tgf() == {"benvenuto": 2} and not comune.blocco("telegram", e_("serie")))

        def prova(nome, stato, pezzi, y, g, **k):
            fuori_(**k); v = voce(chiedi("via", "pubblico"), 25)
            ok(f"{nome}: {v['stato']} | {v['testo']}", v["stato"] == stato and all(x in v["testo"] for x in pezzi) and (vero(P) == "private", P not in tgf()) == (y, g) and [m for m, *_ in chieste] == ["deleteMessage"])
            return v
        prova("punti finiti: il post si toglie", "meta", ["Punti di oggi finiti", "ancora pubblico", "YouTube Studio", "Telegram: Post tolto."], False, True, come="quota")
        prova("YouTube giu': il post si toglie", "meta", ["YouTube non risponde", "ancora pubblico", "Post tolto."], False, True, come="giu")
        prova("risposta di YouTube persa: mai «tolto» da YouTube", "meta", ["Non si sa se è diventato privato", "Post tolto."], True, True, come="persa")
        ok("e in pagina resta pubblico, da rifare", not comune.blocco("privato", e_("pubblico")))
        (A / "modo").write_text(""); v = voce(chiedi("privato", "pubblico")); ok(f"rifatto: era gia' privato {v['testo']}", v["stato"] == "fatto" and e_("pubblico")["stato"] == "privato")
        prova("post vecchio: il video si toglie", "meta", ["YouTube: Privato.", "48 ore", "a mano"], True, False, tg=(400, "Bad Request: message can't be deleted"))
        risposta[0] = (400, "Bad Request: message to delete not found"); v = voce(chiedi("togli", "pubblico")); ok(f"tolto a mano, poi premuto {v['testo']}", v["stato"] == "fatto" and P not in tgf())
        prova("Telegram senza permesso", "meta", ["YouTube: Privato.", "Il bot non è più nel canale"], True, False, tg=(403, "Forbidden: bot is not a member of the channel chat"))
        prova("Telegram cade: dubbio", "meta", ["YouTube: Privato.", "non si sa se il post"], True, False, tg=(0, ""))
        prova("tutte e due no", "errore", ["Punti di oggi finiti", "48 ore"], False, False, come="quota", tg=(400, "Bad Request: message can't be deleted"))
        prova("una no, una dubbia", "incerto", ["Punti di oggi finiti", "non si sa se il post"], False, False, come="quota", tg=(502, "Bad Gateway"))
        fuori_(fatti={"benvenuto": 2, P: None, Q: 12}); v = voce(chiedi("via", "pubblico"))
        ok(f"post dall'esito ignoto: YouTube si', e lo dice {v['testo']}", v["stato"] == "meta" and vero(P) == "private" and not chieste and "Non si sa se c'è un post" in v["testo"])
        fuori_(fatti={"benvenuto": 2, P: 2}); v = voce(chiedi("togli", "pubblico")); ok(f"mai il benvenuto {v['testo']}", v["stato"] == "errore" and not chieste and tgf() == {"benvenuto": 2, P: 2})
        (u / "telegram_fatti.json").write_text("{rotto"); v = voce(chiedi("togli", "pubblico")); ok("telegram_fatti rovinato: fermo", v["stato"] == "rifiutata" and not chieste and (u / "telegram_fatti.json").read_text() == "{rotto")
        fuori_(); (u / "punti.jsonl").unlink(missing_ok=True); voce(chiedi("via", "pubblico"))
        pt = [(x["c"], x["da"]) for x in map(json.loads, (u / "punti.jsonl").read_text().splitlines())]      # prima puo' esserci la rilettura degli stati, che parte da sola: 1 punto
        ok(f"punti segnati dalla pagina {pt}", [(1, "pagina"), (50, "pagina"), (1, "pagina")] in (pt[:3], pt[1:4]))

        # durante un caricamento lungo di un altro video: accanto, senza aspettare e senza disturbarlo
        (A / "youtube.py").write_text(f"import sys, runpy\nif sys.argv[1] in ('carica', 'completa'): runpy.run_path({str(t / 'app/youtube.py')!r}, run_name='__main__'); sys.exit()\n__file__ = {str(A / 'youtube.py')!r}\n" + VERI, "utf-8")
        fuori_(); modo(); i = chiedi("carica", "pronto"); voce(i, finito=False); m1 = chiedi("monta", "nuovo"); j = chiedi("via", "pubblico"); v = voce(j); in_corso = voce(i, finito=False)["stato"]; w, m = voce(i), voce(m1)
        ok(f"via durante un caricamento: {v['fine'] - v['inizio']:.1f} s, e quello finisce", v["stato"] == "fatto" and in_corso == "in_corso" and w["stato"] == "avvisi" and v["fine"] < w["fine"] <= m["inizio"] and m["stato"] == "fatto")
        fuori_(); (u / "modo").write_text("lento"); i = chiedi("completa", "pubblico"); voce(i, finito=False); v = voce(chiedi("via", "pubblico")); a = voce(i, finito=False)["stato"]
        ok("via durante «completa» dello stesso video", v["stato"] == "fatto" and a == "in_corso" and voce(i)["stato"] == "fatto" and e_("pubblico")["stato"] == "privato"); modo()

        # in fila: passa davanti, e annulla la pubblicazione chiesta prima
        p.kill(); p.wait(); fuori_()
        (u / "pubblico/caricato.json").write_text(json.dumps({"id": P, "stato": "private", "fatti": []})); (u / "stati_canale.json").unlink()
        a, b, c = chiedi("monta", "nuovo"), chiedi("pubblica", "pubblico"), chiedi("via", "pubblico"); p = acceso(); a, b, c = voce(a), voce(b), voce(c)
        ok("via passa davanti alla fila", c["stato"] == "fatto" and c["fine"] <= a["inizio"] and a["stato"] == "fatto")
        ok(f"la pubblicazione chiesta prima non parte piu' {b['testo']}", b["stato"] == "rifiutata" and "Annullata" in b["testo"] and vero(P) == "private")
        # privato e senza post, il caso normale: «Annulla» ferma quello che e' in fila, anche durante un montaggio
        def in_fila(stato="private", **k):
            fuori_(**k); (u / "pubblico/caricato.json").write_text(json.dumps({"id": P, "stato": stato, "impronta": impronta_("pubblico"), "fatti": ["miniatura", "sottotitoli"]}))
            (u / "stati_canale.json").unlink(missing_ok=True); c = json.loads((A / "canale_vero.json").read_text()); c[P]["privacyStatus"] = stato; (A / "canale_vero.json").write_text(json.dumps(c))
        partite = lambda: sum(x[1][0] == "pubblica" for x in map(json.loads, (A / "fatte.log").read_text().splitlines()))
        solo_b = {"benvenuto": 2}
        for chi in ("annulla", "privato"):
            in_fila(fatti=solo_b); modo("lento"); n0 = partite(); a = chiedi("monta", "nuovo"); voce(a, finito=False)
            b, c = chiedi("pubblica", "pubblico"), chiedi(chi, "pubblico"); c, b, dopo = voce(c), voce(b), voce(a, finito=False)["stato"]; a = voce(a); time.sleep(3)
            ok(f"{chi} durante un montaggio: «Pubblica» in fila non parte | {c['testo']} | {b['testo']}", c["stato"] == ("fatto" if chi == "annulla" else "rifiutata") and b["stato"] == "rifiutata" and "Annullata" in b["testo"]
               and (dopo, a["stato"]) == ("in_corso", "fatto") and vero(P) == "private" and partite() == n0)
        modo(); v = voce(chiedi("annulla", "pubblico")); ok(f"niente in fila: lo dice {v['testo']}", v["stato"] == "rifiutata" and "Non c'era più niente" in v["testo"])
        p.kill(); p.wait(); in_fila("public", fatti=solo_b); a, b, c = chiedi("telegram", "pubblico"), chiedi("annulla", "pubblico"), chiedi("telegram", "serie"); p = acceso(); a, b, c = voce(a), voce(b), voce(c)
        ok("post in fila fermato a operaio spento, quello di un altro video no", (a["stato"], b["stato"]) == ("rifiutata", "fatto") and c["stato"] != "rifiutata" and P not in tgf())

        # la pagina non resta «Pubblico» quando non lo e' piu'
        import pagine
        allarme = lambda: pagine.rimasto(e_("pubblico"), {"voci": json.loads((esiti / "registro.json").read_text())["voci"]}, {"privato": None, "togli": None}, "g")
        def privato_a_mano():
            c = json.loads((A / "canale_vero.json").read_text()); c[P]["privacyStatus"] = "private"; (A / "canale_vero.json").write_text(json.dumps(c))
        for come in ("quota", "ritardo"):
            fuori_(come); v = voce(chiedi("privato", "pubblico"), 25); privato_a_mano(); a = allarme(); lettura(3, "private"); fresco = e_("pubblico")["stato"]
            os.utime(u / "pubblico/caricato.json", (time.time() - 600,) * 2); lettura(3, "private"); e = e_("pubblico")
            ok(f"{come}: file appena scritto {fresco}, poi la lettura nuova vale {e['stato']} | {v['testo']}", v["stato"] in ("errore", "incerto") and "prossima lettura" in v["testo"] and "ancora pubblico" in a and fresco == "pubblico" and e["stato"] == "privato" and not allarme())
        (u / "pubblico/caricato.json").write_text(json.dumps({"id": P, "stato": "public", "stato_ora": time.time(), "fatti": []})); os.utime(u / "pubblico/caricato.json", (time.time() - 600,) * 2); lettura(3, "private")
        ok("appena pubblicato: una lettura troppo vicina non riapre «Pubblica»", e_("pubblico")["stato"] == "pubblico")

        # cancellato su YouTube, o di un altro canale
        fuori_(); c = json.loads((A / "canale_vero.json").read_text()); del c[P]; (A / "canale_vero.json").write_text(json.dumps(c)); v = voce(chiedi("via", "pubblico"), 30); e = e_("pubblico")
        ok(f"cancellato su YouTube {e['stato']} | {v['testo']}", v["stato"] == "fatto" and "non c'è più" in v["testo"] and "mettilo privato" not in v["testo"] and (e["stato"], e["telegram"]) == ("sparito", False) and not allarme()
           and all(comune.blocco(a, e) for a in ("telegram", "pubblica", "privato", "via", "completa")))
        lettura(-900, "public"); a = e_("pubblico")["stato"]; c = json.loads((u / "pubblico/caricato.json").read_text()); (u / "pubblico/caricato.json").write_text(json.dumps(c | {"sparito": time.time() - 600})); lettura(3, "public")
        ok("lettura vecchia non lo riporta, se ricompare davvero si'", (a, e_("pubblico")["stato"]) == ("sparito", "pubblico"))
        fuori_("altrui"); v = voce(chiedi("via", "pubblico")); a = allarme()
        ok(f"di un altro canale: niente consigli sbagliati | {v['testo']}", v["stato"] == "meta" and "non si tocca" in v["testo"] and "mettilo privato" not in v["testo"] and vero(P) == "public" and "non è del canale" in a and "<button" not in a and "Studio" not in a)

        # privato e programmato in Studio: «Metti privato» lo dice, e la data di uscita resta
        p.kill(); p.wait(); fuori_(); c = json.loads((A / "canale_vero.json").read_text()); c[Q] |= {"privacyStatus": "private", "publishAt": "2027-01-02T00:00:00Z"}; (A / "canale_vero.json").write_text(json.dumps(c)); (u / "stati_canale.json").unlink()
        i = chiedi("privato", "serie"); p = acceso(); v = voce(i)
        ok(f"programmato: resta com'e' | {v['testo']}", v["stato"] == "avvisi" and "data di uscita" in v["testo"] and json.loads((A / "canale_vero.json").read_text())[Q].get("publishAt") and vero(Q) == "private")
        fuori_("ritardo"); a = voce(chiedi("privato", "serie"), 25); (A / "modo").write_text(""); v = voce(chiedi("privato", "serie")); e = e_("serie")
        ok(f"tolto da qui con risposta in ritardo: si puo' ripubblicare | {v['testo']}", a["stato"] == "incerto" and v["stato"] in ("fatto", "rifiutata") and e["stato"] == "privato" and comune.blocco("pubblica", e) is None)

        # ucciso a meta': incerto, e si rifa'
        fuori_("appeso"); time.sleep(6); a = time.time(); i = chiedi("via", "pubblico"); voce(i, finito=False)      # nel frattempo la rilettura degli stati e' appesa a YouTube
        ok(f"non aspetta la rilettura degli stati appesa: {time.time() - a:.1f} s", time.time() - a < 5)
        time.sleep(1); p.kill(); p.wait()
        [os.kill(int(x.name), 9) for x in Path("/proc").iterdir() if x.name.isdigit() and f"{A}/youtube.py".encode() in _riga(x)]
        (A / "modo").write_text(""); p = acceso(); v = voce(i); ok(f"ucciso a meta': incerto {v['testo']}", v["stato"] == "incerto" and not chieste)
        v = voce(chiedi("via", "pubblico")); ok("e si rifa' senza altre domande", v["stato"] == "fatto" and vero(P) == "private" and P not in tgf())

        # una lettura chiesta a mano lascia il posto, poi si rifa'. Mai due comandi di YouTube insieme: il permesso si rinnoverebbe due volte
        conta = lambda: sum(f"{A}/youtube.py".encode() in _riga(x) for x in Path("/proc").iterdir() if x.name.isdigit())
        fuori_(); time.sleep(7); (A / "modo").write_text("appeso"); i = chiedi("stati", ""); voce(i, finito=False); time.sleep(1); (A / "modo").write_text("")
        insieme, basta = [0], threading.Event()
        def guarda():
            while not basta.wait(.03): insieme[0] = max(insieme[0], conta())
        g = threading.Thread(target=guarda); g.start(); a = time.time(); v = voce(chiedi("via", "pubblico"), 60); w = voce(i, 60); basta.set(); g.join(); con = v["fine"] - a
        fuori_(); a = time.time(); senza = (voce(chiedi("via", "pubblico"), 60)["fine"] or a + 99) - a      # la stessa cosa, sullo stesso PC, senza la lettura appesa
        ok(f"lettura a mano appesa: via passa in {con:.1f} s contro {senza:.1f}, poi la lettura si rifa' ({w['stato']}), mai due insieme ({insieme[0]})", v["stato"] == "fatto" and con - senza < 4 and w["stato"] == "fatto" and w["fine"] > v["fine"] and insieme[0] == 1)

        # i lucchetti: chi monta non ferma chi toglie, chi pubblica si'
        import fcntl
        def preso(n):
            f = open(t / ("coda/esiti" if n == "fuori" else "coda/montaggio") / n, "a")      # «fuori» sta dove il montatore non arriva
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return False
            except OSError: return True
            finally: f.close()
        fuori_(); f = open(t / "coda/montaggio/una_sola", "a"); fcntl.flock(f, fcntl.LOCK_EX); a = chiedi("monta", "nuovo"); v = voce(chiedi("via", "pubblico")); w = voce(a, 1)
        ok("un comando di prima ancora vivo: la fila aspetta, chi toglie passa", v["stato"] == "fatto" and w["stato"] == "MAI"); f.close(); ok("e poi la fila riparte", voce(a)["stato"] == "fatto")
        # quello che il montatore puo' tenere o cambiare: nessuna di queste cose ferma chi toglie un video
        fuori_(); f = open(t / "coda/montaggio/fuori", "a"); fcntl.flock(f, fcntl.LOCK_EX); v = voce(chiedi("via", "pubblico"), 40); f.close(); ok(f"lucchetto «fuori» preso dal montatore: chi toglie passa {v['stato']}", v["stato"] == "fatto" and vero(P) == "private")
        for nome in ("stati.blocco", "punti.jsonl"):
            fuori_(); f = open(u / nome, "a"); fcntl.flock(f, fcntl.LOCK_EX); v = voce(chiedi("via", "pubblico"), 75); f.close(); ok(f"{nome} tenuto dal montatore: chi toglie passa {v['stato']} {v['testo']}", v["stato"] in ("fatto", "avvisi") and vero(P) == "private" and P not in tgf())
            fuori_(); (u / nome).unlink(missing_ok=True); os.mkfifo(u / nome); v = voce(chiedi("via", "pubblico"), 75); (u / nome).unlink(); ok(f"una coda al posto di {nome}: chi toglie passa {v['stato']} {v['testo']}", v["stato"] in ("fatto", "avvisi") and vero(P) == "private" and P not in tgf())
        in_fila(fatti={"benvenuto": 2, Q: 12}); time.sleep(8); (A / "modo").write_text("appeso"); a = chiedi("pubblica", "pubblico"); voce(a, finito=False); j = chiedi("via", "serie"); w = voce(j, 3)
        ok(f"pubblicazione gia' partita: chi toglie aspetta che finisca {voce(a, 1, False)}", w["stato"] == "MAI" and preso("fuori") and preso("una_sola"))
        (A / "modo").write_text(""); p.kill(); p.wait(); ok("l'operaio muore, il comando no: i lucchetti restano presi", preso("fuori")); p = acceso(); w = voce(j, 3)
        [os.kill(int(x.name), 9) for x in Path("/proc").iterdir() if x.name.isdigit() and f"{A}/youtube.py".encode() in _riga(x)]; v = voce(j)
        ok(f"morto anche il comando, si toglie {w['stato']} {v['testo']}", w["stato"] == "MAI" and v["stato"] == "fatto" and voce(a)["stato"] == "incerto")
        # montatore spento: l'operaio lo aspetta un po', chi toglie no
        p.kill(); p.wait(); mo.kill(); mo.wait(); (t / "coda/montaggio/battito.json").unlink(); os.environ["ATTESA_MONTATORE"] = "9"; fuori_(); p = acceso(); time.sleep(5)
        a = chiedi("monta", "nuovo"); time.sleep(1); v = voce(chiedi("via", "pubblico")); w = voce(a, 1); a = voce(a)
        ok(f"si aspetta il montatore: via passa lo stesso | {a['testo']}", v["stato"] == "fatto" and w["stato"] == "MAI" and a["stato"] == "rifiutata" and "spento" in a["testo"])
        p.kill(); p.wait()
        # fila ferma da troppo: si dice in pagina e nel registro, una volta; e quando riparte si toglie
        os.environ["ATTESA_LUCCHETTO"] = "3"; f = open(t / "coda/montaggio/una_sola", "a"); fcntl.flock(f, fcntl.LOCK_EX); fuori_(); p = acceso(); time.sleep(6); ferma = lambda: json.loads((esiti / "battito.json").read_text()).get("ferma")
        a = ferma(); i = chiedi("completa", "serie"); fine = time.time() + 25
        while not (b := ferma()) and time.time() < fine: time.sleep(.5)
        time.sleep(5); detto = (esiti / "errori.log").read_text("utf-8").count("fila ferma"); f.close(); voce(i, 40); fine = time.time() + 25
        while (c := ferma()) and time.time() < fine: time.sleep(.5)
        ok(f"fila ferma: detto, una volta, e poi tolto {a, b, c, detto}", not a and b is True and not c and detto == 1); p.kill(); p.wait()
    {"operaio": normale, "tenuti": tenuti, "divisi": divisi, "togliere": togliere}[sys.argv[1]]()
    esito()


# ------------------------------------------------------------------ parte «avvisi»: Telegram finto dentro lo stesso processo
def avvisi():
    import contextlib, io, logging
    from http.server import BaseHTTPRequestHandler, HTTPServer
    t = Path(tempfile.mkdtemp()); tutte = t / "avvisi"; d = tutte / "pannello"; [(tutte / x).mkdir(parents=True) for x in ("pannello", "operaio", "montatore")]      # una cartella per servizio
    sys.path.insert(0, "/pannello")
    import avvisi as av
    arrivati, modo, FINTO = [], [200], "987654321:" + "Qw7eR" * 7

    class T(BaseHTTPRequestHandler):
        def do_POST(self):
            x = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if modo[0] == 200:
                arrivati.append((self.path, x))
            self.send_response(modo[0]); self.end_headers(); self.wfile.write(b'{"ok": true}' if modo[0] == 200 else b'{"ok": false}')

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), T); threading.Thread(target=s.serve_forever, daemon=True).start()
    schermo, base = io.StringIO(), f"http://127.0.0.1:{s.server_port}"
    log = av.log

    def prepara(**amb):
        for k in ("AVVISI_ERRORI", "CODA", "USCITE", "SICUREZZA_LOG", "ERRORI_LOG"):
            os.environ.pop(k, None)
        os.environ.update({"AVVISI": str(d)} | amb)
        with contextlib.redirect_stdout(schermo):
            av.prepara("operaio")
    biglietti = lambda: sorted(d.glob("*.json"))
    vuota = lambda: [x.unlink() for x in d.iterdir()]
    # muto nelle copie
    for k in ({"AVVISI_ERRORI": "false"}, {"SICUREZZA_LOG": "/tmp/x.log"}, {"CODA": "/tmp/c"}, {"ERRORI_LOG": "/tmp/e/e.log"}):
        prepara(**k); log.error("prova"); ok(f"copia di prova {list(k)[0]}: nessun biglietto", not biglietti())
    prepara()

    def rompi(e, testo="non riuscito"):
        try:
            raise e
        except Exception:
            log.error(testo, exc_info=True)
    rompi(ValueError("password=SEGRETA " + FINTO), "token " + FINTO)
    b = biglietti(); x = b[0].read_text() if b else ""
    ok(f"biglietto: solo punto e tipo {x}", len(b) == 1 and set(json.loads(x)) == {"dove", "tipo"} and json.loads(x)["tipo"] == "ValueError" and "SEGRETA" not in x and "Qw7e" not in x)
    ok("nel registro nemmeno", "SEGRETA" not in schermo.getvalue() and "Qw7e" not in schermo.getvalue() and "ValueError" in schermo.getvalue())
    rompi(ValueError()); ok("subito dopo, lo stesso: un biglietto", len(biglietti()) == 1)
    log.warning("solo un avvertimento"); ok("un avvertimento non avvisa", len(biglietti()) == 1)
    vuota()
    # rete: solo dal venticinquesimo
    for _ in range(24):
        rompi(TimeoutError())
    ok("24 errori di rete: silenzio", not biglietti())
    rompi(ConnectionResetError()); ok("il venticinquesimo avvisa", len(biglietti()) == 1)
    vuota()
    # la posta
    metti = lambda tipo="KeyError", dove="web.casa:1", servizio="pannello": (tutte / servizio / f"{time.time_ns()}_x.json").write_text(json.dumps({"dove": dove, "tipo": tipo}))
    nuova = lambda: av.Posta(tutte, av.telegram(FINTO, 12345, base))
    pulisci_ = lambda: ([x.unlink() for x in tutte.rglob("*.json")], (tutte / "mandati").unlink(missing_ok=True), arrivati.clear())
    p, ora = nuova(), time.time()
    metti(); p.giro(ora)
    ok("un messaggio, alla persona giusta", len(arrivati) == 1 and arrivati[0][1]["chat_id"] == 12345 and arrivati[0][0] == f"/bot{FINTO}/sendMessage" and "parse_mode" not in arrivati[0][1] and "KeyError" in arrivati[0][1]["text"] and not biglietti())
    metti(); p.giro(ora + 5 * 3600); ok("stessa firma entro 6 ore: niente", len(arrivati) == 1 and not biglietti())
    p = nuova(); metti(); p.giro(ora + 60); ok("nemmeno dopo un riavvio", len(arrivati) == 1)
    metti(); p.giro(ora + 6 * 3600 + 1); ok("dopo 6 ore si'", len(arrivati) == 2)
    # dieci l'ora in tutto, divisi: chi ne scrive tanti consuma solo i suoi
    pulisci_(); p = nuova()
    for k in range(14):
        metti(f"Tipo{'abcdefghijklmn'[k]}", servizio="montatore")
    p.giro(ora); ok(f"un servizio che ne scrive 14: ne passano due ({len(arrivati)})", len(arrivati) == 2 and not list(tutte.rglob("*.json")))
    metti(av.ACCESSO, "sicurezza.cambiato:3"); p.giro(ora); ok("l'avviso «accesso cambiato» passa lo stesso, detto dalla dashboard", len(arrivati) == 3 and "pannello" in arrivati[-1][1]["text"] and av.ACCESSO in arrivati[-1][1]["text"])
    [metti(f"Tipo{x}", servizio=s_) for s_ in ("pannello", "operaio", "montatore") for x in "opqrstuv"]; p.giro(ora)
    ok(f"al massimo dieci in un'ora ({len(arrivati)})", len(arrivati) == 10 and not list(tutte.rglob("*.json")))
    p = nuova(); metti("Altro"); metti("AltroAncora", servizio="operaio"); p.giro(ora + 30); ok("dieci anche dopo un riavvio", len(arrivati) == 10)
    metti("Ancora"); p.giro(ora + 3700); ok("l'ora dopo riprende", len(arrivati) == 11)
    pulisci_(); p = nuova(); [metti(x) for x in ("Uno", "Due", "Tre", "Quattro")]; metti(av.ACCESSO, "sicurezza.cambiato:3"); p.giro(ora)
    ok("quattro errori veri della pagina non tolgono il posto ad «accesso cambiato»", len(arrivati) == 4 and av.ACCESSO in arrivati[-1][1]["text"])
    # chi scrive un biglietto non e' fidato
    pulisci_(); p = nuova()
    for tipo_, dove_ in (("x\n\u202ehttp://male.test/@tutti <b>" + FINTO, "web.casa:1"), ("Chiama 333 1234567 subito", "web.casa:1"), ("Err3331234567", "web.casa:1"), ("Errore", "chiama.il 333:1"), ("Errore", "web.casa:123456789"), ("Errore", "www.male.test:80"), ("\u0665rrore", "web.casa:1")):
        metti(tipo_, dove_)
    (d / "1_a.json").write_text("{rotto"); (d / "1_b.json").write_text("[1]"); (d / "1_c.json").write_text('{"dove": 1}'); (d / "1_d.json").symlink_to("/etc/passwd"); os.mkfifo(d / "1_e.json"); (d / "1_f.json").write_text(json.dumps({"dove": "web.casa:1", "tipo": "Finto", "servizio": "operaio"})); (d / "1_g.json").write_text("[" * 1900)
    p.giro(ora); x = arrivati[0][1]["text"] if arrivati else ""
    ok(f"biglietti falsificati: solo quello con la forma giusta, col nome della cartella da cui viene {len(arrivati)} {x!r}", len(arrivati) == 1 and not biglietti() and "pannello" in x and "operaio" not in x and "Finto" in x)
    # una cartella al posto di un biglietto, piena, o illeggibile: gli altri passano
    pulisci_(); p = nuova(); (d / "0_a.json").mkdir(); (d / "0_a.json/dentro").write_text("x"); (d / "0_b").mkdir(); metti("Dopo"); p.giro(ora)
    ok("cartelle fra i biglietti: tolte, e il biglietto vero parte", len(arrivati) == 1 and "Dopo" in arrivati[0][1]["text"] and not list(d.iterdir()))
    shutil.rmtree(tutte / "pannello"); metti("Vivo", servizio="operaio"); g = p.giro(ora + 1)
    ok(f"una cartella che non si legge non ferma le altre, e il giro lo dice ({g})", len(arrivati) == 2 and "Vivo" in arrivati[-1][1]["text"] and g is False)
    d.mkdir(); ok("rimessa: il giro torna buono", p.giro(ora + 2) is True)
    pulisci_(); p = nuova(); metti("Primo"); p.giro(ora)
    modo[0] = 403; metti("Nuovo"); p.giro(ora); a = len(biglietti()); prima = schermo.getvalue().count("avviso non mandato"); [p.giro(ora + k) for k in range(1, 9)]
    ok("Telegram dice no: il biglietto resta e si insiste piano", a == 1 and len(biglietti()) == 1 and schermo.getvalue().count("avviso non mandato") == prima == 1)
    modo[0] = 200; p.giro(ora + 11); ok("poi parte", len(arrivati) == 2 and not biglietti())
    s.shutdown(); s.server_close(); metti("Altro2"); p.giro(ora + 100)
    ok("rete giu': il gettone non finisce nel registro", len(biglietti()) == 1 and "Qw7e" not in schermo.getvalue() and "avviso non mandato" in schermo.getvalue())
    # chi legge i registri cerca questi inizi: qualunque errore del codice deve uscire cosi'
    import ast
    f_ = Path("/tmp/errori_prova.log"); prepara(ERRORI_LOG=str(f_)); mano = [h for h in __import__("logging").getLogger().handlers if hasattr(h, "baseFilename")][0]
    vuole, tutti_ = re.compile(r"^\S+ (?:ERROR|CRITICAL) (?:errore(?: dell'operaio)?: |coda non leggibile: |esito non ancora scritto: )"), []
    for x in sorted(Path("/pannello").glob("*.py")):
        for n_ in ast.walk(ast.parse(x.read_text("utf-8"))):
            if isinstance(n_, ast.Call) and isinstance(n_.func, ast.Attribute) and n_.func.attr in ("error", "critical", "exception") and getattr(n_.func.value, "id", "") == "log":
                q = n_.args[0]; tutti_.append((x.name, "".join(v.value if isinstance(v, ast.Constant) else "x" for v in q.values) if isinstance(q, ast.JoinedStr) else str(getattr(q, "value", "x"))))
    fuori_forma = [(n_, m) for n_, m in tutti_ if not vuole.match(mano.format(logging.LogRecord("pannello", logging.ERROR, n_, 1, m, None, (ValueError, ValueError("x"), None))))]
    ok(f"ogni errore del codice ha l'inizio previsto: {len(tutti_)} punti, fuori {fuori_forma[:3]}", len(tutti_) >= 10 and not fuori_forma)
    os.environ.pop("ERRORI_LOG")
    # la cartella vera, come la mostra Docker su Windows, Mac e Linux
    for scritta, vera, si in (("C:\\video\\youtube", "/video/youtube", 1), ("c:/Video/youtube/", "/run/desktop/mnt/host/c/video/youtube", 1), ("/Users/io/yt", "/host_mnt/Users/io/yt", 1), ("/home/io/yt", "/home/io/yt", 1),
                              ("C:\\video\\youtube", "/video/youtube_copia", 0), ("C:\\video\\youtube", "/temp/video/youtube", 0), ("C:\\video\\youtube", "", 0), ("/", "/", 0), ("youtube", "/video/youtube", 0), (".*", "/video/youtube", 0)):
        ok(f"AVVISI_CASA {scritta} in {vera}: {'suona' if si else 'muta'}", av.di_casa(scritta, vera) is bool(si))
    # il contenitore: muto finche' manca l'id
    for nome, amb, atteso in [("senza id", {"AVVISI_TOKEN": FINTO}, "manca AVVISI_ID"), ("canale", {"AVVISI_TOKEN": FINTO, "AVVISI_ID": "-1001234567890"}, "non e' una persona"), ("senza gettone", {"AVVISI_ID": "12345"}, "AVVISI_TOKEN"),
                              ("copia", {"AVVISI_ID": "12345", "AVVISI_TOKEN": FINTO, "AVVISI_ERRORI": "false"}, "copia di prova"),
                              ("senza casa", {"AVVISI_ID": "12345", "AVVISI_TOKEN": FINTO}, "manca AVVISI_CASA"), ("copiata col suo .env", {"AVVISI_ID": "12345", "AVVISI_TOKEN": FINTO, "AVVISI_CASA": "C:/video/youtube"}, "un'altra cartella")]:
        metti(); q = subprocess.Popen([sys.executable, "/pannello/avvisi.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={k: v for k, v in os.environ.items() if not k.startswith("AVVISI")} | {"AVVISI": str(tutte)} | amb)
        fine = time.time() + 6
        while biglietti() and time.time() < fine:
            time.sleep(.1)
        vivo = q.poll() is None; q.kill(); o = q.communicate()[0]
        ok(f"contenitore {nome}: muto, vivo, cartella vuota", vivo and "avvisi muti" in o and atteso in o and "Qw7e" not in o and not biglietti())
    esito()


def _riga(x):
    try:
        return (x / "cmdline").read_bytes()
    except OSError:
        return b""


# ------------------------------------------------------------------ parti «servi» e «browser»: Chromium vero
def servi():
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    amb = os.environ | ambiente(t) | json.loads(os.environ.get("ALTRO", "{}"))
    for x in ("operaio", "montatore"):
        subprocess.Popen([sys.executable, f"/pannello/{x}.py"], env=amb | {"ERRORI_LOG": f"{t}/coda/{x}.log"})
    os.execvpe(sys.executable, [sys.executable, "/pannello/web.py"], amb)


def parla(pg):
    """Se un'attesa va a vuoto, si vede che cosa c'era in pagina."""
    vera = pg.wait_for_selector

    def aspetta_(s, **k):
        try:
            return vera(s, **k)
        except Exception:
            print("ATTESA A VUOTO", s, pg.url, repr(pg.inner_text("body")[:600]), flush=True); raise
    pg.wait_for_selector = aspetta_


def vai(pg, voce):
    """Una voce del menu: sul telefono prima si apre."""
    if pg.locator(".menu summary").is_visible():
        pg.click(".menu summary")
    pg.click(f"header nav:visible a:text-is('{voce}')")


def browser():
    from playwright.sync_api import sync_playwright
    t = Path("/dati")
    ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", *a], check=True)
    ff("testsrc2=s=640x360:d=2", "-pix_fmt", "yuv420p", "/tmp/v.mp4"); ff("testsrc=s=1280x720", "-frames:v", "1", "/tmp/m.jpg")
    dati(t, Path("/tmp/v.mp4").read_bytes(), Path("/tmp/m.jpg").read_bytes()); finti(t); accesso(t / "segreti_pannello/pannello.json"); (t / "pronto").touch()
    foto = Path("/foto") if Path("/foto").is_dir() else None
    guai, bianco = [], "http://localhost:8000"
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate([(360, 740), (1280, 800)]):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
            pg = cx.new_page()
            parla(pg)
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: guai.append(str(e)))
            pg.on("requestfailed", lambda r: None if "/video" in r.url or r.is_navigation_request() or r.url.endswith("stato.json") else guai.append(f"fallita {r.url} {r.failure}"))

            def vedi(nome):
                pg.wait_for_load_state("load")                       # prima lo stile, poi le misure
                largo = pg.evaluate("document.documentElement.scrollWidth")
                ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                if w < 500:
                    corti = pg.evaluate("[...document.querySelectorAll('button,input:not([type=hidden],[type=checkbox])')].filter(b=>(b.type=='radio'?b.closest('label')||b:b).offsetHeight<44).length")
                    ok(f"{w} {nome}: bottoni da dito", corti == 0)
                if foto:
                    pg.evaluate("(async()=>{document.querySelectorAll('img[loading]').forEach(i=>i.loading='eager');await Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))})()")
                foto and pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)
            for k in range(60):
                try:
                    pg.goto(bianco + "/v/pronto"); break
                except Exception:
                    time.sleep(.25)
            guai.clear()
            vedi("accesso")
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.fill("[name=codice]", codice(giro))
            pg.click("button"); pg.wait_for_selector("header"); vai(pg, "Progetti sul PC"); pg.wait_for_selector("h1:text('Progetti sul PC')"); pg.wait_for_selector(".punti")
            ok(f"{w} caratteri locali", pg.evaluate("document.fonts.ready.then(()=>document.fonts.check('900 20px Titoli')&&document.fonts.check('17px Testo'))"))
            vedi("elenco")
            pg.click("text=Come si costruisce un faro" if not giro else "text=Un video privato")
            v = pg.evaluate("(async()=>{const v=document.querySelector('video');v.muted=true;await v.play();await new Promise(r=>setTimeout(r,400));v.currentTime=1.5;await new Promise(r=>v.onseeked=r);v.pause();return [v.videoWidth,v.currentTime]})()")
            ok(f"{w} il video parte e si salta avanti {v}", v[0] == 640 and v[1] >= 1.4)
            vedi("video")
            if not giro:
                U = t / "uscite"; (U / "a_comando").touch()          # il finto caricamento va avanti solo quando lo dice la prova
                pg.click(".mano summary"); pg.click("button:text('Carica privato')")

                def barra(x):
                    """Aspetta quel valore e segna la pagina; torna il segno che c'era: vuoto se si e' ricaricata."""
                    pg.wait_for_function("x => document.querySelector('.ora .tratti progress:last-child')?.value === x", arg=x, timeout=60000)
                    return pg.evaluate("x => [window.primo, window.primo = x][0]", x)
                a = [barra(10)]; (U / "oltre_10").touch(); a.append(barra(55)); (U / "oltre_55").touch(); a.append(barra(90))
                ok(f"la barra avanza senza ricaricare {a}", 10 in a or 55 in a)         # una ricarica per una lettura nuova e' lecita, due no
                ok("mentre lavora non dice «da controllare»", "Sto caricando" in pg.inner_text(".frase") and not pg.locator(".segni").count())
                vedi("in_corso")
                pg.goto(bianco + "/v/privato"); pg.click("button:text-is('Pubblica')"); pg.click("button:text('Sì, pubblica')"); pg.wait_for_selector(".adesso button:text-is('Annulla')"); vedi("in_fila")
                pg.click(".adesso button:text-is('Annulla')"); pg.wait_for_selector("text=era in fila: fermata", timeout=45000); vedi("annullato")
                ok("annullata coi clic mentre si carica altro", json.loads((U / "privato/caricato.json").read_text())["stato"] == "private" and pg.locator("button:text-is('Annulla')").count() == 0 and pg.locator("button:text-is('Pubblica')").count() == 1)
                pg.goto(bianco + "/v/pronto"); (U / "a_comando").unlink()
                pg.wait_for_selector(".stato.privato", timeout=45000)
                ok("finito da solo, con l'avviso", "youtube.com/verify" in pg.inner_text("main") and "«Invia a YouTube», in «A che punto è»" in pg.inner_text(".ora"))
                pg.click(".passi button:text('Pubblica su YouTube')")
                ok("conferma col titolo", "faro" in pg.inner_text(".conferma b")); vedi("conferma")
                ok("primo clic: ancora privato", json.loads((t / "uscite/pronto/caricato.json").read_text())["stato"] == "private")
                pg.click("text=No, torna indietro"); pg.wait_for_selector(".passi"); pg.click("button:text('Pubblica')"); pg.reload(); ok("conferma ricaricata: c'e' ancora", "faro" in pg.inner_text(".conferma b")); qui_ = pg.url; pg.click("button:text('pubblica')"); pg.wait_for_url(lambda x: x != qui_); pg.wait_for_selector(".passi")
                pg.go_back(); pg.wait_for_load_state("load"); ok(f"«Indietro» dopo la conferma: non sulla conferma gia' usata {pg.url}", "/conferma" not in pg.url and "Non si può" not in pg.inner_text("main")); pg.goto(bianco + "/v/pronto"); pg.wait_for_selector(".stato.pubblico", timeout=45000)
                pg.click("button:text('Manda su Telegram')"); pg.click("button:text('manda')"); pg.wait_for_selector(".stato.tg", timeout=45000)
                vedi("finito")
                ok("togliere sta in fondo", pg.evaluate("document.querySelector('.togliere').getBoundingClientRect().top > document.querySelector('.passi').getBoundingClientRect().bottom + 200"))
                pg.click("button:text-is('Metti privato')"); vedi("conferma_privato"); ok("dice che il post resta", "collegamento che non si apre" in pg.inner_text(".conferma")); pg.click("text=No, torna indietro")
                (t / "uscite/tg_no").touch(); pg.click("button:text-is('Togli da tutte e due')"); vedi("conferma_via"); ok("conferma: il menu dice dove si e'", pg.inner_text(".menu summary b") == "Progetti sul PC"); pg.click("button:text('Sì, togli')")
                pg.wait_for_selector(".segni .stato.privato", timeout=45000); vedi("a_meta")
                ok("a meta': detto, e resta il pulsante che serve", "48 ore" in pg.inner_text(".lavori") and pg.locator(".allarme button").all_inner_texts() == ["Togli da Telegram"] and pg.locator("button:text-is('Metti privato')").count() == 0)
                (t / "uscite/tg_no").unlink(); pg.click(".allarme button"); pg.click("button:text('Sì, togli')"); pg.wait_for_selector("main:not(:has(.stato.tg)):not(:has(.adesso)) .segni", timeout=45000); vedi("tolto")
                ok("tolto da tutte e due: si puo' ripubblicare", pg.locator("#togli").count() == 0 and pg.locator("button:text-is('Pubblica su YouTube')").count() == 1)
                el_ = t / "uscite/canale/elenco.json"; el_.parent.mkdir(exist_ok=True)
                el_.write_text(json.dumps({"ora": "2026-12-29T10:00:00+00:00", "canale": {"titolo": "C"}, "playlist": [], "video": [{"id": "ZAAAAAAAAA9", "titolo": "Il faro, prima versione", "descrizione": "", "impronta": "x", "tag": [], "playlist": [], "stato": "pubblico", "visite": 833, "data": "2026-12-01T10:00:00Z"}]}))
                pg.reload(); pg.select_option("#sostituisci select", "ZAAAAAAAAA9"); pg.check("#sostituisci input[value=cancella]"); pg.locator("#sostituisci").scroll_into_view_if_needed(); vedi("sostituisci"); pg.click("#sostituisci button"); vedi("conferma_sostituisci")
                pg.click("button:text('Sì, sostituisci')"); ok("cancellare per sempre: senza casella il browser non manda", "/conferma/" in pg.url and pg.locator("input[name=persempre]:invalid").count() == 1 and "Il faro, prima versione" in pg.inner_text(".conferma"))
                pg.click("text=No, torna indietro"); el_.unlink(); el_.parent.rmdir()
                biscotti = {c["name"]: c for c in cx.cookies()}
                ok("cookie chiuso", biscotti["__Host-pannello"]["httpOnly"] and biscotti["__Host-pannello"]["secure"] and biscotti["__Host-pannello"]["sameSite"] == "Strict" and pg.evaluate("document.cookie") == "")
            else:
                pg.goto(bianco + "/progetti"); vedi("elenco_dopo")
                ok("riquadro altrui: no", pg.evaluate("(async()=>{const s=document.createElement('script');s.textContent='window.rotto=1';document.body.append(s);return window.rotto===undefined})()"))
                guai[:] = [g for g in guai if "inline script" not in g and "script-src" not in g]       # la prova qui sopra
            pg.click("button:text('Esci')"); pg.wait_for_selector("[name=codice]")
            ok(f"{w} uscito", pg.goto(bianco + "/v/pronto").status == 200 and pg.locator("header").count() == 0)
            cx.close()
        br.close()
    ok(f"console pulita {guai[:4]}", not guai)
    esito()


# ------------------------------------------------------------------ dal PC
def curiosa(cartella, basta):
    """Come un backup o un antivirus di Windows: apre i file di continuo mentre l'operaio lavora."""
    while not basta.is_set():
        for x in ("battito.json", "registro.json"):
            try:
                with open(cartella / x, "rb"):
                    time.sleep(.3)
            except OSError:
                pass
        time.sleep(.2)


def vicini(tmp, sigla):
    """Il compose vero, su copia finta: accesso spostato da solo, un montaggio vero, chi vede cosa, reti e tetti."""
    d = tmp / "vicini"
    d.mkdir(); dati(d); accesso(d / "segreti_pannello/pannello.json")
    prima = (d / "segreti_pannello/pannello.json").read_text(); (d / "segreti_pannello/pannello.json").rename(d / "segreti/pannello.json")
    shutil.copytree(os.environ.get("PANNELLO", QUI.parent / "pannello"), d / "pannello"); shutil.copytree(QUI.parent / "strumenti", d / "strumenti")
    (d / "progetti/vero").mkdir(); (d / "progetti/vero/video.json").write_text(json.dumps({"formato": "lungo", "titolo": "Vero", "scene": [{"tipo": "titolo", "titolo": "Vero", "secondi": 1}]}))
    with socket.socket() as q:
        for porta in range(18792, 18800):
            try:
                q.bind(("127.0.0.1", porta)); break
            except OSError:
                pass
    x = Path(os.environ.get("COMPOSE", QUI.parent / "compose.pannello.yml")).read_text("utf-8")
    x = x.replace("youtube-pannello:latest", PAGINA).replace("youtube-studio:latest", STUDIO)
    (d / "compose.yml").write_text(x, "utf-8")
    (d / ".env").write_text(f"STUDIO_PORTA={porta}\nSTUDIO_RETE=fd13:4156:2ad5:2::/64\n" "AVVISI_ERRORI=false\nOLLAMA_URL=http://127.0.0.1:9\nAVVISI_ID=12345\nAVVISI_TOKEN=987654321:" + "Qw7eR" * 7 + "\nAVVISI_CASA=C:\\\\altrove\\\\youtube\nORIGINE=https://studio.example.com/, *,http://non valido\n")      # Ollama a un indirizzo che non risponde: mai un modello vero
    dc = ["docker", "compose", "-p", f"{sigla}_vicini", "-f", str(d / "compose.yml")]
    pulito = {k: v for k, v in os.environ.items() if not k.startswith("STUDIO") and k != "COMPOSE_PROJECT_NAME"}          # quello che c'e' nel terminale vincerebbe su .env
    corri = lambda *a: subprocess.run([*map(str, a)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    try:
        r = subprocess.run([*dc, "up", "-d", "--no-build"], env=pulito, capture_output=True, text=True, encoding="utf-8", errors="replace")
        nomi = {x: f"{sigla}_vicini-{x}-1" for x in ("pannello", "operaio", "montatore", "avvisi")}
        nome = nomi["pannello"]
        ip = [x for x in corri("docker", "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{.GlobalIPv6Address}}{{end}}", nome).split() if re.fullmatch(r"[\da-f.:]+", x)]      # tutti gli indirizzi che ha
        s = 0
        for _ in range(60):
            try:
                c = http.client.HTTPConnection("127.0.0.1", porta, timeout=3); c.request("GET", "/robots.txt"); s = c.getresponse().status; break
            except (OSError, http.client.HTTPException):
                time.sleep(.25)
        ok(f"compose: la pagina risponde dal PC {s} {r.stderr[-300:] if r.returncode else ''}", s == 200)
        nuovo = d / "segreti_pannello/pannello.json"
        ok("compose: accesso di prima spostato da solo, uguale", nuovo.is_file() and json.loads(nuovo.read_text()) == json.loads(prima) and not (d / "segreti/pannello.json").exists())
        ok("compose: la pagina lo legge", corri("docker", "exec", nome, "python", "-c", "import sicurezza; print(bool(sicurezza.leggi_accesso()))") == "True")
        v = corri("docker", "exec", nome, "python", "-c", "import web; print(*web.ORIGINI)")
        ok(f"compose: comandi solo da questo PC e da ORIGINE, voci storte scartate ({v})", v == f"http://127.0.0.1:{porta} http://[::1]:{porta} https://studio.example.com")
        i = f"{time.time_ns():019d}-{'c' * 16}"; (d / "x.part").write_text(json.dumps({"azione": "monta", "oggetto": "vero", "quando": time.time(), "guardato": False})); (d / "x.part").replace(d / f"coda/richieste/{i}.json")
        prova = f"import socket\nfor x in {ip}:\n try: socket.create_connection((x, 8000), 3); print('ENTRATO')\n except OSError: print('chiuso')"
        v = corri("docker", "run", "--rm", "--name", f"{sigla}_vicino", "--network", "bridge", "--entrypoint", "python", PAGINA, "-c", prova)
        ok(f"compose: un container della rete di base non la raggiunge ({v})", bool(ip) and v == "\n".join(["chiuso"] * len(ip)))
        dentro = {k: json.loads(corri("docker", "inspect", v) or "[{}]")[0] for k, v in nomi.items()}
        monti = {k: {m["Destination"] for m in v.get("Mounts", [])} for k, v in dentro.items()}; casa = {k: v.get("HostConfig", {}) for k, v in dentro.items()}
        fonti = {k: {m["Source"].replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] for m in v.get("Mounts", [])} for k, v in dentro.items()}
        ok("compose: segreti del canale solo all'operaio, accesso solo alla pagina", [k for k in nomi if "segreti" in fonti[k]] == ["operaio"] and [k for k in nomi if "segreti_pannello" in fonti[k]] == ["pannello"])
        ok("compose: chiavi dei collegamenti solo all'operaio", [k for k in nomi if "segreti_collegamenti" in fonti[k]] == ["operaio"])
        for _ in range(60):
            try:
                q = json.loads((d / "coda/esiti/collegamenti.json").read_text("utf-8"))
                if q["conti"]:
                    break
            except (OSError, ValueError, KeyError):
                q = {}
            time.sleep(.5)
        ok(f"compose: archivio pronto, elenco e conti letti, senza guasti {q.get('guasto')}", bool(q.get("pubblica")) and any(v["id"] == "ollama" for v in q["collegamenti"]) and not q["guasto"] and (d / "segreti_collegamenti/operaio.chiave").is_file())
        v = corri("docker", "exec", nomi["operaio"], "python", "-c", "import os, socket; print(bool(socket.gethostbyname('host.docker.internal')))")
        ok(f"compose: l'operaio trova i modelli sul PC {v}", v == "True")
        v = corri("docker", "exec", nomi["operaio"], "python", "-c", """
import os
def prova(f):
    try:
        open(f, 'w').close(); os.unlink(f); return 1
    except OSError:
        return 0
print(prova('/conti/x'))""")
        ok(f"compose: l'operaio scrive nei conti ({v})", v == "1")
        ok("compose: registri delle spese solo all'operaio", [k for k in nomi if "conti" in fonti[k]] == ["operaio"])
        ok("compose: montatore senza rete, senza segreti, senza le richieste", casa["montatore"].get("NetworkMode") == "none" and monti["montatore"] == {"/pannello", "/progetti", "/uscite", "/musica", "/coda/musica", "/coda/materiale", "/coda/montaggio", "/coda/avvisi"} and [k for k in nomi if "/coda/materiale" in monti[k]] == [k for k in nomi if k in ("pannello", "montatore")])
        ok("compose: la libreria della musica la scrive solo il montatore, l'operaio non la vede", {k: [m["RW"] for m in dentro[k]["Mounts"] if m["Destination"] == "/musica"] for k in ("pannello", "operaio", "montatore", "avvisi")} == {"pannello": [False], "operaio": [], "montatore": [True], "avvisi": []} and [k for k in nomi if "/coda/musica" in monti[k]] == [k for k in nomi if k in ("pannello", "montatore")])
        v = corri("docker", "exec", nomi["montatore"], "python", "-c", "import os; p = sorted(int(x) for x in os.listdir('/proc') if x.isdigit() and b'montatore.py' in open(f'/proc/{x}/cmdline', 'rb').read())[1]; "
                  "print(sorted(os.listdir('/sys/class/net')), os.path.exists('/segreti'), len(os.sched_getaffinity(p)) == min(8, os.cpu_count()), sorted(k for k in os.environ if 'TOKEN' in k or 'KEY' in k and k != 'GPG_KEY' or 'AVVISI_ID' in k))")
        ok(f"compose: visto da dentro {v}", v == "['lo'] False True []")
        ok("compose: avvisi vede solo i biglietti", monti["avvisi"] == {"/coda/avvisi"})
        ok("compose: ogni servizio scrive avvisi solo nella sua cartella", all({m["Source"].replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] for m in dentro[k]["Mounts"] if m["Destination"] == "/coda/avvisi"} == {k} for k in ("pannello", "operaio", "montatore")) and "avvisi" in fonti["avvisi"])
        ok("compose: porte solo la pagina, solo su questo PC", [k for k in nomi if casa[k].get("PortBindings")] == ["pannello"] and casa["pannello"]["PortBindings"]["8000/tcp"][0]["HostIp"] == "127.0.0.1")
        ok("compose: tutti chiusi e con un tetto", all(h.get("ReadonlyRootfs") and h.get("CapDrop") == ["ALL"] and h.get("Memory") and h.get("PidsLimit") and (h.get("NanoCpus") or h.get("CpuQuota")) and h.get("SecurityOpt") == ["no-new-privileges:true"] for h in casa.values()))
        for _ in range(80):
            try:
                v = next(v for v in json.loads((d / "coda/esiti/registro.json").read_text("utf-8"))["voci"] if v["id"] == i)
                if v["stato"] != "in_corso":
                    break
            except (OSError, ValueError, StopIteration):
                v = {}
            time.sleep(.5)
        ok(f"compose: montaggio vero nel montatore {v.get('stato')} {v.get('righe')}", v.get("stato") == "fatto" and (d / "uscite/vero/video.mp4").stat().st_size > 5000)
        ok("compose: avvisi muti", "avvisi muti" in corri("docker", "logs", nomi["avvisi"]))
        # la cartella vera la dice il montaggio: stesse impostazioni, senza rete, prima nel posto giusto e poi in una copia
        posta = d / "posta/coda/avvisi"; posta.mkdir(parents=True)
        for che, casa_, atteso in (("vero", d / "posta", "avvisi accesi"), ("copiato", d, "un'altra cartella")):
            corri("docker", "run", "-d", "--name", f"{sigla}_vicini_{che}", "--network", "none", "--read-only", "--tmpfs", "/tmp:mode=1777", "-e", "AVVISI=/coda/avvisi", "-e", "AVVISI_ID=12345", "-e", "AVVISI_TOKEN=987654321:" + "Qw7eR" * 7,
                  "-e", f"AVVISI_CASA={casa_}", "-v", f"{posta}:/coda/avvisi", "--entrypoint", "python", PAGINA, "/pannello/avvisi.py")
            for _ in range(40):
                v = corri("docker", "logs", f"{sigla}_vicini_{che}")
                if "avvisi " in v:
                    break
                time.sleep(.25)
            corri("docker", "rm", "-f", f"{sigla}_vicini_{che}")
            ok(f"avvisi, servizio {che}: {v[-160:]}", atteso in v)
        for _ in range(75):
            v = {k: corri("docker", "inspect", "-f", "{{.State.Health.Status}}", x) for k, x in nomi.items()}
            if "starting" not in v.values():
                break
            time.sleep(1)
        ok(f"compose: i quattro controlli di salute passano {v}", set(v.values()) == {"healthy"})
        storti = [f"{k}: {r}" for k, x in nomi.items() for r in corri("docker", "logs", x).splitlines() if re.search("(?i)errore|traceback", r)]
        ok(f"compose: nessun errore nei registri {storti[:4]}"[:900], not storti)
    finally:
        subprocess.run([*dc, "down", "-t", "1"], env=pulito, capture_output=True)


def intera(parte, *a):
    """Una parte che gira in un filo: se muore a meta' e' un rosso, non un silenzio."""
    try:
        parte(*a)
    except BaseException as e:
        ok(f"la parte «{parte.__name__}» arriva in fondo: {type(e).__name__}: {e}"[:400], False)


def fuori():
    casa = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve()
    sigla = f"pannello_prova_{os.getpid()}"
    tmp = Path(tempfile.gettempdir()) / f"{sigla}_{os.urandom(4).hex()}"      # non mkdtemp: su Windows da' una cartella coi permessi di uno solo, e i file scritti dai contenitori non si rileggono
    tmp.mkdir(); tmp.chmod(0o777)
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
              "-v", f"{casa}:/pannello:ro", "-v", f"{QUI}:/tests:ro"]
    amb = os.environ | {"MSYS_NO_PATHCONV": "1"}

    def parte(nome, immagine, *altro):
        return subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, "/tests/collaudo_pannello.py", nome],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=amb)
    pezzi, studio = {}, STUDIO
    parti = os.environ.get("PARTI", "rete avvisi operaio divisi tenuti togliere tiktok tiktok_no instagram browser browser_tiktok browser_instagram vicini").split()
    basta, fianco = threading.Event(), []
    try:
        for x in {"rete", "avvisi"} & set(parti):
            pezzi[x] = parte(x, PAGINA, "--network", "none")
        for x in {"operaio", "divisi", "tenuti", "togliere", "tiktok", "tiktok_no", "instagram"} & set(parti):
            pezzi[x] = parte(x, studio, "--network", "none", "-v", f"{QUI.parent / 'app'}:/app:ro", "-v", f"{QUI.parent / 'strumenti'}:/strumenti:ro")
        for suo in {"browser", "browser_tiktok", "browser_instagram"} & set(parti):      # la pagina in un contenitore, il browser in un altro sulla stessa rete interna
            servo, cartella = "servi" + suo[7:], tmp if suo == "browser" else tmp.with_name(tmp.name + suo[7:])
            cartella.mkdir(exist_ok=True); cartella.chmod(0o777)
            parte(servo, PAGINA, "--network", "none", "-v", f"{cartella}:/dati")
            for _ in range(100):
                if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_{servo}"], capture_output=True, text=True).stdout.strip() == "true":
                    break
                time.sleep(.2)
            pezzi[suo] = parte(suo, studio, "--network", f"container:{sigla}_{servo}", "-v", f"{cartella}:/dati", "-v", f"{QUI.parent / 'app'}:/app:ro", *(["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []))
        if "browser" in parti:
            fianco.append(threading.Thread(target=intera, args=(curiosa, tmp / "coda/esiti", basta)))
        if "vicini" in parti:
            fianco.append(threading.Thread(target=intera, args=(vicini, tmp, sigla)))
        [x.start() for x in fianco]
        tot = [0, 0]
        for nome, p in pezzi.items():
            o = p.communicate(timeout=900)[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{nome}: {u[0] if u else 'NON FINITO'}")
            if p.returncode or not u:
                print("\n".join(r[:900] for r in o.splitlines() if r.startswith(("ROSSO", "ATTESA"))))
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-3000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
    finally:
        basta.set(); [x.join() for x in fianco]
        for x in ("rete", "avvisi", "operaio", "divisi", "tenuti", "togliere", "tiktok", "tiktok_no", "browser", "servi", "browser_tiktok", "servi_tiktok", "instagram", "browser_instagram", "servi_instagram"):
            subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True); shutil.rmtree(tmp.with_name(tmp.name + "_tiktok"), ignore_errors=True); shutil.rmtree(tmp.with_name(tmp.name + "_instagram"), ignore_errors=True)
    try:                                                 # il disegno da inquadrare: si rilegge come farebbe il telefono
        import cv2, numpy as np
        sys.path.insert(0, str(QUI.parent / "strumenti"))
        sys.stdout.reconfigure(encoding="utf-8")
        import codice_pannello as cp
        x = cp.indirizzo(base64.b32encode(os.urandom(20)).decode())
        r = [re.sub(r"\x1b\[[\d;]*m", "", y) for y in cp.disegno(x).splitlines()]
        m = np.array([[0 if c in su else 255 for c in y] for y in r for su in ("▀█", "▄█")], np.uint8)
        ok("il disegno si inquadra", cv2.QRCodeDetector().detectAndDecode(cv2.resize(m, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST))[0] == x)
    except ImportError:
        print("disegno non provato: qui manca cv2")
    print(f"{tot[0] + n - ko}/{tot[1] + n} verdi")
    sys.exit(tot[0] + n - ko != tot[1] + n)


def di_tiktok(quale, rete="tiktok"):
    def parte():
        sys.path.insert(0, str(QUI))
        getattr(__import__(f"prove_{rete}"), quale)(sys.modules["__main__"])
    return parte


if __name__ == "__main__":
    parte_ = {"rete": rete, "tiktok": di_tiktok("operaio"), "tiktok_no": di_tiktok("negati"), "servi_tiktok": di_tiktok("servi"), "browser_tiktok": di_tiktok("browser"), "instagram": di_tiktok("operaio", "instagram"), "servi_instagram": di_tiktok("servi", "instagram"), "browser_instagram": di_tiktok("browser", "instagram"), "avvisi": avvisi, "operaio": operaio, "divisi": operaio, "tenuti": operaio, "togliere": operaio, "servi": servi, "browser": browser}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)
    try:
        parte_()
    except Exception:                                    # la pagina mette un suo excepthook, che scrive nel registro finto: qui l'errore si deve vedere
        import traceback
        traceback.print_exc(); sys.exit(1)
