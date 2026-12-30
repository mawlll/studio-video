"""Collaudo di app/tg.py e dei casi incerti di app/youtube.py: Telegram finto in processo, YouTube finto, senza rete.
docker compose run --rm --entrypoint python studio ../tests/collaudo_tg.py"""
import contextlib, io, json, os, re, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, "/app")
T = Path(tempfile.mkdtemp())
V, W, ALTRUI, PRIVATO, QUOTA, SCADUTO, EMOJI = "AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC", "DDDDDDDDDDD", "EEEEEEEEEEE", "FFFFFFFFFFF", "GGGGGGGGGGG"
TOKEN = "123456789:" + "finto" * 7
esiti = []


def ok(cosa, v, visto=""):
    esiti.append(bool(v))
    if not v:
        print("ROSSO", cosa, "|", str(visto)[-300:], flush=True)


# tg.py vero, lanciato come programma, con solo youtube.servizio sostituito
LANCIO = '''
import json, os, pathlib, runpy, sys
sys.path.insert(0, "/app")
import httplib2, youtube
from googleapiclient.errors import HttpError
class Y:
    def videos(s): return s
    def list(s, part, id): s.id = id; return s
    def execute(s):
        if s.id == "EEEEEEEEEEE":
            raise HttpError(httplib2.Response({"status": 403, "content-type": "application/json"}), json.dumps({"error": {"code": 403,
                "message": "SEGRETO", "errors": [{"reason": "quotaExceeded", "message": "SEGRETO"}]}}).encode(), uri="https://SEGRETO/")
        if s.id == "FFFFFFFFFFF": raise youtube.Errore("permesso scaduto")
        return {"items": [{"id": i, "status": {"privacyStatus": "private" if i[0] == "D" else "public"}, "snippet": {
            "channelId": "ALTRO" if i[0] == "C" else "MIO", "title": "Titolo", "thumbnails": {"a": {"width": 1, "url": "http://f/1"}, "b": {"width": 9, "url": "http://f/9"}},
            "description": ("\\U0001F3B5" * 900 if i[0] == "G" else "Riga uno") + "\\n\\nRiga due\\nRiga tre\\nhttps://www.youtube.com/playlist?list=PL_x-1\\n#uno #due"}} for i in s.id.split(",")]}
youtube.servizio = lambda *a: Y()
if os.environ.get("TETTO"):               # disco pieno finto: ogni file si ferma a TETTO byte
    import resource, signal
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN); resource.setrlimit(resource.RLIMIT_FSIZE, (int(os.environ["TETTO"]),) * 2)
sys.argv = ["tg.py", *sys.argv[1:]]
runpy.run_path("/app/tg.py", run_name="__main__")
'''


class Banco:
    """Un canale finto con la sua cartella. modo: ok | perdi | lento | <codice http> | strano"""
    def __init__(s, modo="ok", fatti=None, nome="fatti.json", token=TOKEN, canale="MIO"):
        s.modo, s.arrivi, s.cancella = modo, [], "ok"      # cancella: come risponde deleteMessage; (codice, descrizione) = rifiuto
        s.d = Path(tempfile.mkdtemp(dir=T)); s.f = s.d / nome
        (s.d / "tg.env").write_text(f"TELEGRAM_TOKEN={token}\n")
        if canale:
            (s.d / "canale.json").write_text(json.dumps({"id": canale}))
        if fatti is not None:
            s.f.write_text(fatti if isinstance(fatti, str) else json.dumps(fatti))

        class H(BaseHTTPRequestHandler):
            def log_message(h, *a): pass

            def do_POST(h):
                corpo = h.rfile.read(int(h.headers["Content-Length"])); m = h.path.rsplit("/", 1)[1]
                s.arrivi.append((m, json.loads(corpo) if "json" in h.headers["Content-Type"] else corpo)); n = len(s.invii)
                modo = s.modo if m == "sendPhoto" else "ok"
                if modo == "perdi":
                    return h.connection.close()
                if modo == "lento":
                    time.sleep(8)     # piu' dell'avvio di Python su un computer lento: 1,5 s non bastavano su un Mac di GitHub
                if m == "deleteMessage":
                    modo = s.cancella
                    if modo == "perdi":
                        return h.connection.close()
                    st, perche = modo if isinstance(modo, tuple) else (200, "")
                    b = b"<html>" if modo == "strano" else json.dumps({"ok": st == 200, "description": perche, "result": True}).encode()
                    h.send_response(st); h.send_header("Content-Length", str(len(b))); h.end_headers(); return h.wfile.write(b)
                st = modo if isinstance(modo, int) else 200
                b = b"<html>" if modo == "strano" else json.dumps({"ok": st == 200, "description": "motivo", "result": {"message_id": 100 + n, "pinned_message": {"message_id": 12}}}).encode()
                h.send_response(st); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)
        s.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        s.srv.handle_error = lambda *a: None   # chi chiama e' stato ucciso apposta
        threading.Thread(target=s.srv.serve_forever, daemon=True).start()

    def saluto(s, testo="Benvenuti nel canale finto"):
        (s.d / "telegram_benvenuto.txt").write_text(testo, "utf-8"); (s.d / "telegram_benvenuto.jpg").write_bytes(b"FOTO-FINTA")
        return s

    invii = property(lambda s: [x for m, x in s.arrivi if m == "sendPhoto"])
    stato = property(lambda s: json.loads(s.f.read_text()) if s.f.is_file() else {})

    amb = property(lambda s: os.environ | {"TG_BASE": f"http://127.0.0.1:{s.srv.server_port}", "TG_FILE": str(s.d / "tg.env"),
                                           "TG_FATTI": str(s.f), "SEGRETI": str(s.d), "TG_CANALE": "@finto_canale", "TG_BENVENUTO": str(s.d / "telegram_benvenuto.txt")})

    def __call__(s, *a, **amb):
        r = subprocess.run([sys.executable, "-c", LANCIO, *a], capture_output=True, text=True, timeout=50, env=s.amb | amb)
        t = r.stdout + r.stderr
        ok(f"{a}: niente traceback ne' token", "Traceback" not in t and TOKEN not in t, t)
        return r.returncode, t


def normale():
    b = Banco(fatti={"benvenuto": 12, W: 14})
    r = b("pubblica", V, "--si"); m = b.invii[0]
    ok("pubblica", r[0] == 0 and b.stato == {"benvenuto": 12, W: 14, V: 101}, (r, b.stato))
    ok("testo del post", m["caption"] == "Titolo\n\nRiga uno\nRiga due\n\n#uno #due" and m["photo"] == "http://f/9", m)
    ok("bottoni", [x[0]["url"] for x in m["reply_markup"]["inline_keyboard"]] == [f"https://youtu.be/{V}", "https://www.youtube.com/playlist?list=PL_x-1"], m)
    ok("canale: quello di .env", m["chat_id"] == "@finto_canale", m)
    for i in (V, W):
        r = b("pubblica", i, "--si"); ok("mai due volte", r[0] == 1 and "gia' pubblicato" in r[1] and len(b.invii) == 1, r)
    r = b("aggiorna", W, "--si"); ok("aggiorna il post giusto", r[0] == 0 and b.arrivi[-1][0] == "editMessageCaption" and b.arrivi[-1][1]["message_id"] == 14, r)
    r = b("benvenuto", "--si"); ok("benvenuto: fissa e non ripete", r[0] == 0 and "fissato True" in r[1] and len(b.invii) == 1, r)
    r = b("sblocca", W, "assente", "--si"); ok("sblocca non tocca un post registrato", r[0] == 1 and b.stato[W] == 14, r)
    for c in ("", "finto", "@", "12345"):
        n = len(b.arrivi); r = b("pubblica", EMOJI, "--si", TG_CANALE=c); ok(f"senza un canale buono ({c!r}) non parte niente", r[0] == 1 and "TG_CANALE" in r[1] and len(b.arrivi) == n and EMOJI not in b.stato, r)
    n = len(b.arrivi); ok("senza --si niente parte", b("pubblica", EMOJI)[0] == 1 and len(b.arrivi) == n)


def canale_e_misura():
    b = Banco()
    r = b("pubblica", EMOJI, "--si", TG_CANALE="-100999"); m = b.invii[0]; n = len(m["caption"].encode("utf-16-le")) // 2
    ok(f"didascalia nei 1024 UTF-16: {n}", 1000 < n <= 1024 and m["caption"].endswith("\n\n#uno #due") and "\ufffd" not in m["caption"])
    ok("TG_CANALE", m["chat_id"] == "-100999", m["chat_id"])


def ignoto(modo):
    b = Banco(modo)
    r = b("pubblica", V, "--si"); ok(f"{modo}: si ferma", r[0] == 1 and "guardare il canale" in r[1], r)
    b.modo = "ok"
    r = b("pubblica", V, "--si"); ok(f"{modo}: rilancio senza doppione", r[0] == 1 and len(b.invii) == 1 and "sblocca" in r[1], (r, len(b.invii)))
    n = len(b.arrivi); r = b("aggiorna", V, "--si"); ok(f"{modo}: aggiorna fermo", r[0] == 1 and len(b.arrivi) == n, r)
    if modo == "perdi":
        r = b("sblocca", V, "55", "--si"); ok("sblocca, post presente", r[0] == 0 and b.stato == {V: 55}, r)
    else:
        r = b("sblocca", V, "assente", "--si"); ok("sblocca, post assente", r[0] == 0 and b.stato == {}, r)
        r = b("pubblica", V, "--si"); ok("e poi si pubblica", r[0] == 0 and V in b.stato, r)


def benvenuto_ignoto():
    b = Banco(fatti={"benvenuto": None})
    r = b("benvenuto", "--si"); ok("benvenuto in sospeso: ne' post ne' fissaggio", r[0] == 1 and not b.arrivi and "sblocca" in r[1], (r, b.arrivi))
    b = Banco("perdi").saluto()
    b("benvenuto", "--si"); b.modo = "ok"; r = b("benvenuto", "--si")
    ok("benvenuto con risposta persa: nessun doppione", len(b.invii) == 1 and "sblocca" in r[1], (r, len(b.invii)))
    b = Banco(canale="UC" + "x" * 22).saluto(); r = b("benvenuto", "--si")
    ok("benvenuto: foto e testo", r[0] == 0 and b.stato == {"benvenuto": 101} and b"\r\n\r\nFOTO-FINTA\r\n" in b.invii[0] and "Benvenuti nel canale finto".encode() in b.invii[0], (r, b.invii))
    ok("benvenuto: bottone al canale collegato", f"https://www.youtube.com/channel/UC{'x' * 22}?sub_confirmation=1".encode() in b.invii[0], b.invii)
    b = Banco().saluto(); r = b("benvenuto", "--si"); ok("benvenuto senza id buono: senza bottone", r[0] == 0 and b"reply_markup" not in b.invii[0], (r, b.invii))
    for f in ("telegram_benvenuto.txt", "telegram_benvenuto.jpg"):      # il testo lo mette chi ha il canale: senza, muto e nessun segno appeso
        b = Banco().saluto(); (b.d / f).unlink(); r = b("benvenuto", "--si"); ok(f"manca {f}: niente", r[0] == 1 and f in r[1] and not b.arrivi and b.stato == {}, r)
    for x in (" \n", "a" * 1025):
        b = Banco().saluto(x); r = b("benvenuto", "--si"); ok(f"testo di {len(x)}: niente", r[0] == 1 and not b.arrivi and b.stato == {}, r)
    ok("nessun nome, canale o indirizzo nel programma", not re.search(r"-100\d{6,}|youtube\.com/@|t\.me/", Path("/app/tg.py").read_text("utf-8")))


def rifiuto():
    for modo in (400, 429):
        b = Banco(modo)
        r = b("pubblica", V, "--si"); ok(f"{modo}: detto", r[0] == 1 and f"{modo} motivo" in r[1] and b.stato == {}, r)
        b.modo = "ok"; r = b("pubblica", V, "--si"); ok(f"{modo}: si riprova", r[0] == 0 and b.stato == {V: 102}, r)
    b = Banco(token=""); r = b("pubblica", V, "--si"); ok("senza token nessun segno", r[0] == 1 and b.stato == {}, r)


def stato_rotto():
    for t in ("", '{"benvenuto": 12, "BBB', "[]"):
        b = Banco(fatti=t)
        for c in (("pubblica", V, "--si"), ("benvenuto", "--si"), ("aggiorna", V, "--si")):
            r = b(*c); ok(f"file rovinato {t!r} {c[0]}", r[0] == 1 and "rovinato" in r[1] and not b.arrivi and b.f.read_text() == t, r)
    b = Banco(nome="non_ce/fatti.json"); r = b("pubblica", V, "--si"); ok("stato non scrivibile: niente invio", r[0] == 1 and not b.invii, (r, len(b.invii)))
    b = Banco(fatti={"benvenuto": 12, W: 14}); prima = b.f.read_bytes()
    r = b("pubblica", V, "--si", TETTO="20"); ok("scrittura interrotta: fatti intatti, niente invio", r[0] == 1 and "OSError" in r[1] and not b.arrivi and b.f.read_bytes() == prima, (r, len(b.arrivi), b.f.read_bytes()))
    r = b("pubblica", V, "--si"); ok("tornato lo spazio si pubblica", r[0] == 0 and b.f.read_bytes() != prima and len(b.invii) == 1, r)


def insieme():
    for due in ((V, V), (V, W)):
        b = Banco("lento")
        with ThreadPoolExecutor(2) as e:
            rr = list(e.map(lambda i: b("pubblica", i, "--si"), due))
        ok(f"insieme {due}: ogni post uscito e' registrato, uno per video", len(b.invii) == len(b.stato) and sorted(r[0] for r in rr) == [0, 1]
           and any("altro comando" in r[1] or "gia'" in r[1] for r in rr), (rr, b.stato, len(b.invii)))
    b.modo = "ok"; r = [b("pubblica", i, "--si")[0] for i in (V, W)]; ok("dopo, l'altro passa", sorted(b.stato) == [V, W] and len(b.invii) == 2, (r, b.stato))
    b = Banco("lento")                      # ucciso a meta': il blocco cade, il segno resta
    p = subprocess.Popen([sys.executable, "-c", LANCIO, "pubblica", V, "--si"], env=b.amb, stdout=-3, stderr=-3)
    while not b.invii and p.poll() is None:
        time.sleep(.02)
    p.kill(); p.wait()
    r = b("pubblica", V, "--si"); ok("ucciso a meta': nessun doppione", len(b.invii) == 1 and r[0] == 1 and "sblocca" in r[1], (r, len(b.invii)))


def id_e_canale():
    b = Banco()
    for i, parte in ((f"{V},{W}", "id del video"), ("corto", "id del video"), (ALTRUI, "canale collegato"), (PRIVATO, "non e' pubblico"), (QUOTA, "quotaExceeded"), (SCADUTO, "ERRORE: permesso scaduto")):
        r = b("pubblica", i, "--si"); ok(f"rifiutato {i}", r[0] == 1 and parte in r[1] and "SEGRETO" not in r[1] and not b.arrivi and b.stato == {}, r)
    b = Banco(canale=None); r = b("pubblica", V, "--si"); ok("canale.json mancante", r[0] == 1 and not b.invii, r)


def togli():
    b = Banco(fatti={"benvenuto": 12, W: 14, V: 9})
    storia = lambda: [json.loads(x) for x in (b.d / "telegram_tolti.jsonl").read_text().splitlines()] if (b.d / "telegram_tolti.jsonl").exists() else []
    tolti = lambda: [x["message_id"] for m, x in b.arrivi if m == "deleteMessage"]
    r = b("togli", W); ok("togli senza --si: niente", r[0] == 1 and not b.arrivi, r)
    r = b("togli", W, "--si"); ok("togli il post giusto, dal canale giusto", r[0] == 0 and b.arrivi == [("deleteMessage", {"chat_id": "@finto_canale", "message_id": 14})] and b.stato == {"benvenuto": 12, V: 9}, (r, b.arrivi, b.stato))
    ok("storia: numero e ora", [(x["video"], x["messaggio"], x["come"]) for x in storia()] == [(W, 14, "tolto")] and abs(storia()[0]["ora"] - time.time()) < 60, storia())
    r = b("togli", W, "--si"); ok("due volte: nessuna seconda chiamata", r[0] == 1 and "non ha un post" in r[1] and tolti() == [14], r)
    r = b("pubblica", W, "--si"); ok("dopo si puo' rimandare", r[0] == 0 and b.stato[W] == 101, (r, b.stato))
    b.cancella = (400, "Bad Request: message to delete not found")
    r = b("togli", V, "--si"); ok("gia' tolto a mano: considerato tolto", r[0] == 0 and V not in b.stato and "non c'era gia' piu'" in r[1] and storia()[-1]["messaggio"] == 9, (r, b.stato))
    for no in ((400, "Bad Request: message can't be deleted"), (403, "Forbidden: bot is not a member of the channel chat"), (400, "Bad Request: chat not found"), (429, "Too Many Requests: retry after 5")):
        b = Banco(fatti={W: 14}); b.cancella = no
        r = b("togli", W, "--si"); ok(f"rifiuto {no[1]}: detto, e il numero resta", r[0] == 1 and no[1] in r[1] and b.stato == {W: 14} and not storia(), (r, b.stato))
    for no in ("perdi", "strano", (502, "Bad Gateway")):
        b = Banco(fatti={W: 14}); b.cancella = no
        r = b("togli", W, "--si"); ok(f"{no}: dubbio, mai detto tolto", r[0] == 1 and "non si sa" in r[1] and "guardare" not in r[1] and b.stato == {W: 14} and not storia(), (r, b.stato))
        b.cancella = (400, "Bad Request: message to delete not found"); r = b("togli", W, "--si"); ok(f"{no}: si riprova e finisce", r[0] == 0 and b.stato == {}, r)
    b = Banco(fatti={"benvenuto": 12, W: 12, V: None, ALTRUI: "4", EMOJI: True, QUOTA: 0})
    for i, parte in ((W, "rovinato"), ("benvenuto", "id del video"), (V, "esito ignoto"), (ALTRUI, "rovinato"), (EMOJI, "rovinato"), (QUOTA, "rovinato"), ("--si", "id del video")):
        r = b("togli", i, "--si"); ok(f"togli {i}: fermo", r[0] == 1 and parte in r[1] and not b.arrivi, r)
    for t in ("", '{"BBB', "[]"):
        b = Banco(fatti=t); r = b("togli", W, "--si"); ok(f"togli, file rovinato {t!r}: fermo", r[0] == 1 and "rovinato" in r[1] and not b.arrivi and b.f.read_text() == t, r)
    b = Banco(fatti={W: 14}); r = b("togli", W, "--si", TG_CANALE=""); ok("togli senza canale: detto, niente cambia", r[0] == 1 and "manca TG_CANALE" in r[1] and not b.arrivi and b.stato == {W: 14}, r)
    b = Banco(token="", fatti={W: 14}); r = b("togli", W, "--si"); ok("togli senza token: detto quello", r[0] == 1 and "TELEGRAM_TOKEN" in r[1] and b.stato == {W: 14}, r)
    b = Banco("lento", fatti={W: 14})                 # un invio in corso: chi toglie aspetta il suo turno
    p = subprocess.Popen([sys.executable, "-c", LANCIO, "pubblica", V, "--si"], env=b.amb, stdout=-3, stderr=-3)
    while not b.invii and p.poll() is None:
        time.sleep(.02)
    r = b("togli", W, "--si"); p.wait(); ok("insieme a un invio: fermo, e niente si perde", r[0] == 1 and "altro comando" in r[1] and b.stato == {W: 14, V: 101}, (r, b.stato))


def privato():
    """youtube.privato con risposte finte; copione = quello che YouTube fa alle richieste, in ordine."""
    import httplib2, youtube
    from googleapiclient.errors import HttpError
    P, S = T / "pr", T / "prs"
    P.mkdir(); S.mkdir(); (S / "canale.json").write_text('{"id": "MIO"}')
    no = lambda st, m: HttpError(httplib2.Response({"status": st, "content-type": "application/json"}), json.dumps({"error": {"code": st, "message": "quota" if "quota" in m else "x", "errors": [{"reason": m}]}}).encode())

    class Y:
        def __init__(s, *copione, stato="public", canale="MIO", **altro):
            s.copione, s.fatte, s.canale, s.st = list(copione), [], canale, {"privacyStatus": stato, "uploadStatus": "processed", "license": "creativeCommon", "embeddable": False, "publicStatsViewable": False,
                                                                                 "selfDeclaredMadeForKids": False, "madeForKids": False, "containsSyntheticMedia": True} | altro
        def videos(s): return s
        def channels(s): return s
        def list(s, part, id=None, mine=None): s.ora = ("list", part, id); return s
        def update(s, part, body): s.ora = ("update", part, body); return s
        def execute(s):
            s.fatte.append(s.ora); c = s.copione.pop(0) if s.copione else "si"
            if s.ora[0] == "update" and c in ("si", "persa_ma_fatta"):
                s.st = {"uploadStatus": "processed"} | s.ora[2]["status"]
            if isinstance(c, Exception): raise c
            if c in ("persa", "persa_ma_fatta"): raise ConnectionResetError
            if s.ora[1] == "snippet": return {"items": [{"id": "MIO", "snippet": {"title": "t"}}]}
            if s.ora[0] == "update": return {"status": s.st}
            return {"items": [] if c == "vuoto" else [{"id": "x", "snippet": {"channelId": s.canale}, "status": dict(s.st) if c != "vecchia" else s.st | {"privacyStatus": "public"}}]}
        modifiche = property(lambda s: [x[2] for x in s.fatte if x[0] == "update"])

    def prova(y, nome="v", si=True, f=None):
        o = io.StringIO()
        try:
            with contextlib.redirect_stdout(o):
                (f or youtube.privato)(nome, si, y)
        except Exception as e:
            return type(e).__name__, str(e)
        return "", o.getvalue()

    def fai(stato="public"):
        (P / "v").mkdir(exist_ok=True); (P / "serie").mkdir(exist_ok=True)
        (P / "v/caricato.json").write_text(json.dumps({"id": V, "stato": stato, "impronta": "i", "fatti": ["miniatura"], "messi": {"a": 1}}))
        [(P / "serie" / x).write_bytes(b"x") for x in ("video.mp4", "scheda.json")]
        (P / "serie/caricato.json").write_text(json.dumps({"id": W, "stato": "public", "impronta": youtube.impronta(P / "serie"), "fatti": [], "copertina": 1}))
        (P / "stati_canale.json").write_text(json.dumps({"ora": 5.5, "video": {V: "public", W: "public", ALTRUI: "public"}}))
    leggi = lambda x: json.loads((P / x).read_text())
    youtube.USCITE, youtube.SEGRETI = P, S; youtube.dormi = lambda n: None
    fai(); y = Y(); r = prova(y, si=False); ok("privato senza --si: niente", r[0] == "Errore" and not y.fatte, r)
    r = prova(y); c = leggi("v/caricato.json")
    ok("privato: fatto e riletto", r[0] == "" and "PRIVATO" in r[1] and [x[0] for x in y.fatte] == ["list", "update", "list"], (r, y.fatte))
    ok("privato: gli altri campi restano, e niente data di uscita", y.modifiche == [{"id": V, "status": {"license": "creativeCommon", "embeddable": False, "publicStatsViewable": False, "selfDeclaredMadeForKids": False,
                                                                                                           "containsSyntheticMedia": True, "privacyStatus": "private"}}], y.modifiche)
    ok("privato: file aggiornati, il resto intatto", c.pop("stato_ora") > time.time() - 60 and c == {"id": V, "stato": "private", "impronta": "i", "fatti": ["miniatura"], "messi": {"a": 1}, "uscito": True}
       and leggi("stati_canale.json") == {"ora": 5.5, "video": {V: "private", W: "public", ALTRUI: "public"}}, c)
    y = Y(stato="private"); r = prova(y); ok("gia' privato: nessuna modifica", r[0] == "" and not y.modifiche and len(y.fatte) == 1, (r, y.fatte))
    fai(); y = Y(stato="private", publishAt="2027-01-01T00:00:00Z"); r = prova(y); ok("gia' privato ma programmato: lo dice", r[0] == "" and "programmato" in r[1] and not y.modifiche and leggi("v/caricato.json")["stato"] == "private", r)
    fai(); y = Y("si", "persa_ma_fatta"); r = prova(y); ok("risposta persa ma fatto: riletto", r[0] == "" and "PRIVATO" in r[1] and leggi("v/caricato.json")["stato"] == "private", r)
    for nome, copione in {"persa e non fatta": ("si", "persa"), "persa, poi rete giu'": ("si", "persa", "persa", "persa", "persa"), "5xx": ("si", no(503, "backendError"))}.items():
        fai(); y = Y(*copione); r = prova(y); ok(f"{nome}: mai detto fatto", r[0] == "Errore" and "guardare" in r[1] and leggi("v/caricato.json")["stato"] == "public" and leggi("stati_canale.json")["video"][V] == "public", r)
    fai(); y = Y("si", "si", "vecchia"); r = prova(y); ok("rilettura in ritardo: si aspetta", r[0] == "" and "PRIVATO" in r[1] and len(y.fatte) == 4, (r, len(y.fatte)))
    fai(); y = Y("si", "si", "vecchia", "vecchia", "vecchia"); r = prova(y); ok("rilettura sempre pubblica: dubbio", r[0] == "Errore" and "ancora public" in r[1] and leggi("v/caricato.json")["stato"] == "public", r)
    fai(); y = Y("si", "si", "persa", "persa", "persa"); r = prova(y); ok("detto privato ma non riletto: avviso", r[0] == "" and "ATTENZIONE" in r[1], r)
    fai()
    for nome, y, parte in (("altro canale", Y(canale="ALTRO"), "non e' di questo canale"), ("rete giu'", Y("persa"), "non si raggiunge"), ("5xx in lettura", Y(no(500, "x")), "non si raggiunge")):
        r = prova(y); ok(f"{nome}: niente toccato", r[0] == "Errore" and parte in r[1] and not y.modifiche and leggi("v/caricato.json")["stato"] == "public", r)
    y = Y("vuoto", "vuoto"); r = prova(y); ok("due risposte vuote non bastano: riletto e messo privato", r[0] == "" and "PRIVATO" in r[1] and "sparito" not in leggi("v/caricato.json"), r)
    fai(); y = Y("vuoto", "vuoto", "vuoto"); r = prova(y); c = leggi("v/caricato.json"); ok("cancellato: segnato nel file, niente modifiche", r[0] == "" and "non trovato" in r[1] and not y.modifiche and c["stato"] == "public" and c["sparito"] > time.time() - 60, (r, c))
    fai(); r = prova(Y("vuoto", "vuoto", "vuoto", "persa")); ok("cancellato ma canale non controllato: non segnato", r[0] == "Errore" and "sparito" not in leggi("v/caricato.json"), r)
    fai()
    for y in (Y(no(403, "quotaExceeded")), Y("si", no(403, "quotaExceeded"))):
        r = prova(y); ok("punti finiti: errore vero", r[0] == "HttpError" and "403" in r[1] and leggi("v/caricato.json")["stato"] == "public", r)
    y = Y(); r = prova(y, "serie"); c = leggi("serie/caricato.json")
    ok("un altro progetto privato", r[0] == "" and y.modifiche[0]["id"] == W and c["stato"] == "private" and c["copertina"] == 1 and leggi("stati_canale.json")["video"][W] == "private", (r, c))
    y = Y("si", stato="private"); r = prova(y, "serie", f=youtube.pubblica); ok("ripubblicato, campi tenuti", r[0] == "" and y.modifiche[0]["status"]["privacyStatus"] == "public" and y.modifiche[0]["status"]["containsSyntheticMedia"] is True
                                                                              and leggi("serie/caricato.json")["stato"] == "public" and leggi("stati_canale.json")["video"][W] == "public", (r, y.fatte))
    for nome in ("../v", "serie.", ".1_b", "serie.1_b", "serie.1_b.x", "serie/1_b", "nulla", "serie.nulla", ""):
        y = Y(); r = prova(y, nome); ok(f"nome {nome!r}: no", r[0] == "Errore" and not y.fatte, r)
    fai(); (P / "stati_canale.json").write_text("{rotto"); r = prova(Y()); ok("lettura del canale rotta: il video si toglie lo stesso", r[0] == "" and leggi("v/caricato.json")["stato"] == "private" and (P / "stati_canale.json").read_text() == "{rotto", r)
    fai(); (S / "altro.json").write_text(json.dumps({"id": "SEGRETO"}))
    for x, nome in (("v/caricato.json", "v"), ("serie/caricato.json", "serie")):
        (P / x).unlink(); (P / x).symlink_to(S / "altro.json"); y = Y(); r = prova(y, nome); ok(f"{x} e' un collegamento: fermo", r[0] == "Errore" and "collegamento" in r[1] and not y.fatte, r)
        (P / x).unlink()
    fai(); (P / "stati.blocco").unlink(missing_ok=True); (P / "stati.blocco").symlink_to(S / "nuovo"); r = prova(Y()); ok("blocco che e' un collegamento: niente creato fuori, e il video si toglie lo stesso", r[0] == "" and "lucchetto" in r[1] and leggi("v/caricato.json")["stato"] == "private" and not (S / "nuovo").exists(), r); (P / "stati.blocco").unlink()
    b = Banco(); (b.d / "altrui.json").write_text('{"refresh_token": "SEGRETISSIMO"}'); b.f.unlink(missing_ok=True); b.f.symlink_to(b.d / "altrui.json")
    r = b("pubblica", V, "--si"); ok("telegram_fatti e' un collegamento: fermo, e il segreto non ci finisce dentro", r[0] == 1 and "rovinato" in r[1] and not b.arrivi and b.f.is_symlink() and "SEGRETISSIMO" not in r[1], r)
    b.f.unlink(); b.f.with_name("telegram.blocco").unlink(missing_ok=True); b.f.with_name("telegram.blocco").symlink_to(b.d / "nuovo"); r = subprocess.run([sys.executable, "-c", LANCIO, "pubblica", V, "--si"], capture_output=True, text=True, env=b.amb); ok("blocco di Telegram che e' un collegamento: niente creato fuori, niente mandato", r.returncode and not (b.d / "nuovo").exists() and not b.arrivi, r.stderr[-200:])
    # «completa» e «Metti privato» insieme: ognuno scrive solo il suo pezzo
    fai(); c = leggi("v/caricato.json"); youtube.segna(P / "v/caricato.json", V, "private"); youtube.aggiorna(P / "v/caricato.json", fatti=c["fatti"] + ["sottotitoli"], messi={})
    ok("completa non rimette pubblico", (leggi("v/caricato.json")["stato"], leggi("v/caricato.json")["fatti"]) == ("private", ["miniatura", "sottotitoli"]))
    fai()
    with ThreadPoolExecutor(8) as e:
        list(e.map(lambda k: subprocess.run([sys.executable, "-c",
            f"import sys; sys.path.insert(0, '/app'); import youtube, pathlib; youtube.USCITE = pathlib.Path({str(P)!r}); youtube.aggiorna(youtube.USCITE / 'v/caricato.json', k{k}={k})"]), range(16)))
    ok("sedici scritture insieme: nessuna persa", all(leggi("v/caricato.json").get(f"k{k}") == k for k in range(16)) and not list((P / "v").glob("*.part")), leggi("v/caricato.json"))


def youtube_incerto():
    import httplib2, youtube
    from googleapiclient.http import HttpRequest
    youtube.USCITE, youtube.SEGRETI, attese = T / "u", T / "s", []
    youtube.dormi = attese.append
    youtube.SEGRETI.mkdir(); (T / "s/canale.json").write_text('{"id": "MIO"}')

    class Rete:
        """Trasporto finto sotto la HttpRequest vera. copione: esito di ogni richiesta, None = risposta persa."""
        def __init__(s, *copione): s.copione, s.interi = list(copione), 0

        def request(s, uri, method="GET", body=None, headers=None, **k):
            if method == "PUT" and body:
                s.interi += 1
            st = s.copione.pop(0) if s.copione else 200
            if st is None:
                raise ConnectionResetError
            return httplib2.Response({"status": str(st), "location": "http://sessione/"}), b'{"id": "VIDEO"}'

    class Yt:
        def __init__(s, rete=None, voci=()): s.rete, s.voci, s.giri = rete, list(voci), 0
        def channels(s): return s._e({"items": [{"id": "MIO", "snippet": {"title": "t"}}]})
        def videos(s): return s
        def captions(s): return s._e({})
        def thumbnails(s): return s._e({})
        def insert(s, media_body, **k): return HttpRequest(s.rete, lambda r, c: json.loads(c), "http://x/", "POST", "{}", {}, resumable=media_body)
        def list(s, **k):
            s.giri += 1
            return s._e({"items": s.voci.pop(0) if s.voci else []})
        def _e(s, v):
            class E:
                def __getattr__(e, n): return lambda **k: e
                def execute(e): return v
            return E()

    def cartella(n):
        d = T / "u" / n; d.mkdir(parents=True)
        (d / "video.mp4").write_bytes(b"x" * 1000); (d / "miniatura.jpg").write_bytes(b"m"); (d / "sottotitoli.srt").write_text("")
        (d / "scheda.json").write_text(json.dumps({"muto": False, "titolo": "t", "descrizione": "", "tag": [], "categoria": "28", "lingua": "it", "per_bambini": False}))
        return d

    def prova(f):
        o = io.StringIO()
        try:
            with contextlib.redirect_stdout(o):
                f()
        except Exception as e:
            return type(e).__name__, str(e)
        return "", o.getvalue()
    pronto = [{"processingDetails": {"processingStatus": "succeeded"}}]
    for st in (404, 403, 429):
        for come, buco in (("rete", None), ("5xx", 503)):
            n = f"dubbio{st}{come}"; d = cartella(n); r = Rete(200, buco, st)
            e = prova(lambda: youtube.carica(n, Yt(r)))
            ok(f"{come} poi {st}: il segno resta", (d / "caricamento_in_corso").exists() and e[0] == "Errore" and "Studio" in e[1], e)
            r2 = Rete(); prova(lambda: youtube.carica(n, Yt(r2, [pronto]))); ok(f"{come} poi {st}: nessun secondo video", r.interi + r2.interi == 1, r2.interi)
    for n, copione in (("subito", (400,)), ("prima", (None, 403)), ("pezzo", (200, 403))):
        d = cartella(n); e = prova(lambda: youtube.carica(n, Yt(Rete(*copione))))
        ok(f"rifiuto certo ({n}): si puo' rifare", e[0] in ("HttpError", "ResumableUploadError") and not (d / "caricamento_in_corso").exists(), e)
    d = cartella("ripreso"); e = prova(lambda: youtube.carica("ripreso", Yt(Rete(200, None), [[], [], pronto])))
    ok("ripreso, e due vuoti iniziali non fermano", e[0] == "" and json.loads((d / "caricato.json").read_text())["fatti"] == ["sottotitoli", "miniatura"], e)
    (d / "miniatura.jpg").write_bytes(b"nuova"); attese.clear(); y = Yt(); e = prova(lambda: youtube.completa("ripreso", y))
    ok(f"video cancellato: detto subito ({y.giri} domande, {sum(attese)} s)", e[0] == "Errore" and "non trovato" in e[1] and y.giri <= 3 and sum(attese) <= 20, e)
    # il montatore, che legge riprese altrui, scrive in uscite/: un collegamento non deve portare fuori un segreto, nemmeno messo a meta'
    (T / "s/finto_segreto").write_bytes(b"SEGRETISSIMO")

    class Spia(Yt):
        """Si segna i byte che partirebbero."""
        def __init__(s, *a, **k): super().__init__(*a, **k); s.mandato = b""
        def insert(s, media_body, **k):
            s.mandato += media_body.getbytes(0, media_body.size()); s.prima and s.prima()
            return super().insert(media_body, **k)
        def thumbnails(s): return s
        captions = thumbnails
        def set(s, media_body, **k): s.mandato += media_body.getbytes(0, media_body.size()); return s._e({})
        prima = None
    for f in ("video.mp4", "scheda.json"):
        d = cartella(f"legato_{f[0]}"); (d / f).unlink(); (d / f).symlink_to(T / "s/finto_segreto"); y = Spia(Rete(200, 200)); e = prova(lambda: youtube.carica(d.name, y))
        ok(f"{f} e' un collegamento: non parte", e[0] == "Errore" and "collegamento" in e[1] and y.mandato == b"", e)
    d = cartella("scambiato"); y = Spia(Rete(200, 200), [pronto])
    def scambia():
        for f in ("video.mp4", "miniatura.jpg"):
            (d / f).unlink(); (d / f).symlink_to(T / "s/finto_segreto")
    y.prima = scambia; e = prova(lambda: youtube.carica("scambiato", y))
    ok("collegamenti messi durante l'invio: il segreto non parte", b"SEGRETISSIMO" not in y.mandato and b"x" * 1000 in y.mandato, (e, y.mandato[-60:]))
    d = cartella("altrove"); d.rename(T / "vera"); d.symlink_to(T / "vera"); y = Spia(Rete(200, 200)); e = prova(lambda: youtube.carica("altrove", y))
    ok("la cartella stessa e' un collegamento: non parte", e[0] == "Errore" and y.mandato == b"", e)
    y = Yt(voci=[[], [], [{"processingDetails": {"processingStatus": "processing"}}], [], [], pronto]); e = prova(lambda: youtube.completa("ripreso", y))
    ok("vuoti non di fila: si aspetta", e[0] == "" and "miniatura: a posto" in e[1], e)


PARTI = [normale, canale_e_misura, lambda: ignoto("perdi"), lambda: ignoto(502), lambda: ignoto("strano"), benvenuto_ignoto, rifiuto, stato_rotto, insieme, id_e_canale, togli]


def parte(f):
    try:
        f()
    except Exception as e:
        ok(f"parte interrotta: {type(e).__name__} {e} riga {e.__traceback__.tb_next.tb_lineno}", False)


with ThreadPoolExecutor(len(PARTI)) as e:
    list(e.map(parte, PARTI))
parte(youtube_incerto); parte(privato)          # cambiano le cartelle del modulo: una per volta
print(f"{sum(esiti)}/{len(esiti)} verdi")
sys.exit(sum(esiti) != len(esiti))
