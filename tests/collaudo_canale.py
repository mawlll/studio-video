"""Collaudo di app/canale.py: la libreria vera di Google contro un YouTube finto in processo (127.0.0.1), senza rete.
docker run --rm --network none -v ./app:/app:ro -v ./tests:/tests:ro --entrypoint python youtube-studio:latest /tests/collaudo_canale.py"""
import contextlib, copy, http.client, io, json, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
T = Path(tempfile.mkdtemp())
(T / "s").mkdir(); (T / "u").mkdir()
os.environ["SEGRETI"] = str(T / "s")
os.environ.pop("FUSO", None)
sys.path.insert(0, "/app")
import canale, progetto, youtube
progetto.USCITE = T / "u"
CAN, C = "UCfinto", T / "u/canale"
(T / "s/canale.json").write_text(json.dumps({"id": CAN, "titolo": "Finto"}))
SPIA = "SEGRETO-DI-GOOGLE"
esiti, attese = [], []
canale.dormi = attese.append


def ok(cosa, v, visto=""):
    esiti.append(bool(v))
    if not v:
        print("ROSSO", cosa, "|", str(visto)[-700:], flush=True)


def jpg(colore):
    return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={colore}:s=320x180", "-frames:v", "1", "-f", "mjpeg", "-"], capture_output=True).stdout


ROSSA, BLU = jpg("red"), jpg("blue")


def vid(n):
    return f"vid{n:08d}"


def video(n, **s):
    return {"id": vid(n), "etag": "e", "snippet": {"title": f"Video {n}", "description": f"Testo {n}", "tags": ["uno", "due parole"], "categoryId": "22", "channelId": CAN,
            "channelTitle": "Finto", "publishedAt": "2026-03-01T10:00:00Z", "liveBroadcastContent": "none", "defaultLanguage": "it", "defaultAudioLanguage": "en",
            "localized": {"title": "x"}, "thumbnails": {"medium": {"url": f"https://i.ytimg.com/vi/{vid(n)}/mqdefault.jpg"}}} | s,
            "status": {"privacyStatus": "public", "uploadStatus": "processed"}, "statistics": {"viewCount": str(n), "likeCount": "2"},
            "contentDetails": {"duration": "PT1H2M3S"}, "localizations": {"it": {"title": f"Video {n}", "description": f"Testo {n}"}}}


class G:                                   # lo stato del finto
    pass


def nuovo():
    G.video = {vid(n): video(n) for n in range(70)}
    G.video[vid(1)]["status"]["privacyStatus"] = "private"
    G.video[vid(2)]["status"]["privacyStatus"] = "unlisted"
    G.video[vid(3)]["status"] |= {"privacyStatus": "private", "publishAt": "2027-01-10T10:00:00Z"}
    G.video[vid(4)]["localizations"] |= {"en": {"title": "Video 4 en", "description": "Text 4"}, "fr": {"title": "Titre", "description": "Texte"}}
    G.liste = {f"PL{k}": [vid(k), vid(k + 1)] for k in range(22)}
    G.liste["PL0"] = [vid(n) for n in range(60)] + ["altrui00000"]
    G.titolare, G.regola, G.chiamate, G.corpi, G.vecchie = CAN, None, [], [], 0
    G.mini, G.immagini, G.taglia = None, [], {}   # taglia: {cosa o playlist: (voci date, totalResults o None)}


def errore(st, sigla):
    return st, {"error": {"code": st, "message": SPIA, "errors": [{"reason": sigla, "message": SPIA, "domain": "youtube"}]}}


def LISTA(k):
    return {"id": k, "snippet": {"title": f"Lista {k}", "description": "d"}, "status": {"privacyStatus": "public"}, "contentDetails": {"itemCount": len(G.liste[k])}}


class Finto(BaseHTTPRequestHandler):
    protocol_version, disable_nagle_algorithm = "HTTP/1.1", True      # senza, 40 ms persi a risposta

    def log_message(self, *a):
        pass

    def _dai(self, st, d):
        b = json.dumps(d).encode()
        self.send_response(st); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers()
        self.wfile.write(b)

    def _cade(self, brusco=False):
        if brusco:
            self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        self.close_connection = True
        self.connection.shutdown(socket.SHUT_RDWR) if not brusco else self.connection.close()

    def do_GET(self):
        u = urlsplit(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; cosa = u.path.rsplit("/", 1)[-1]
        G.chiamate.append(("GET", cosa, q))
        r = G.regola and G.regola("GET", cosa, q)
        if r == "cade":
            return self._cade()
        if r:
            return self._dai(*r)
        if cosa == "channels":
            return self._dai(200, {"items": [{"id": G.titolare, "snippet": {"title": "Finto"}, "contentDetails": {"relatedPlaylists": {"uploads": "UU"}},
                                              "statistics": {"videoCount": str(sum(v["status"]["privacyStatus"] == "public" for v in G.video.values()))}}]})
        if cosa == "videos":
            fonte = G.prima if G.vecchie > 0 else G.video
            G.vecchie -= 1
            if len(q["id"].split(",")) > 50:
                return self._dai(*errore(400, "tooMany"))
            return self._dai(200, {"items": [{k: v for k, v in fonte[i].items() if k in ("id", "etag", *q["part"].split(","))} for i in q["id"].split(",") if i in fonte]})
        if cosa == "playlists":
            if "id" in q:
                return self._dai(200, {"items": [LISTA(k) for k in q["id"].split(",") if k in G.liste and not G.taglia.get("nemmeno per id")]})
            tutto = [LISTA(k) for k in G.liste]
        else:
            tutto = [{"contentDetails": {"videoId": i}, "snippet": {"title": "Di altri" if i not in G.video else "x"} | ({} if i.startswith("cancellato") else {"videoOwnerChannelId": CAN if i in G.video else "UCaltro"})} for i in (list(G.video) if q["playlistId"] == "UU" else G.liste[q["playlistId"]])]
        quante, totale = G.taglia.get(q.get("playlistId", cosa), (len(tutto), len(tutto)))
        tutto = tutto[:quante]
        da, n = int(q.get("pageToken", 0)), int(q["maxResults"])
        self._dai(200, {"items": tutto[da:da + n]} | ({} if totale is None else {"pageInfo": {"totalResults": totale, "resultsPerPage": n}}) | ({"nextPageToken": str(da + n)} if da + n < len(tutto) else {}))

    def do_PUT(self):
        q = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        G.chiamate.append(("PUT", "videos", q)); G.corpi.append((q["part"], b))
        G.copie_al_put = [json.loads(f.read_text("utf-8")) for f in (C / "storia" / b["id"]).glob("*.json")]
        r = G.regola and G.regola("PUT", "videos", q)
        if isinstance(r, tuple) and r[0] < 500 or r in ("cade", "cade brusco"):
            return self._cade(r == "cade brusco") if isinstance(r, str) else self._dai(*r)
        if b["snippet"].get("defaultAudioLanguage") == "zxx":     # YouTube rifiuta zxx dai programmi
            return self._dai(*errore(400, "invalidVideoMetadata"))
        # come YouTube: lo snippet mancante si azzera, la lingua dell'audio diventa en-US, i tag tornano in ordine alfabetico
        G.prima = copy.deepcopy(G.video)
        v, s = G.video[b["id"]], b["snippet"]
        v["snippet"] |= {"title": s["title"], "description": s.get("description", ""), "tags": sorted(s.get("tags", [])), "categoryId": s["categoryId"], "defaultAudioLanguage": s.get("defaultAudioLanguage", "en-US")}
        if s.get("defaultLanguage"):
            v["snippet"]["defaultLanguage"] = s["defaultLanguage"]
        if "localizations" in q["part"] and b["localizations"]:
            v["localizations"] = b["localizations"]
        v["localizations"] = v.get("localizations", {}) | {v["snippet"].get("defaultLanguage", "it"): {"title": s["title"], "description": s.get("description", "")}}
        if r in ("passa e cade", "passa e brusco"):
            return self._cade(r.endswith("brusco"))
        if r == "tardi":
            G.vecchie = 1
        elif r == "vecchio":
            G.vecchie = 9
        if isinstance(r, tuple):
            return self._dai(*r)
        self._dai(200, {"id": b["id"], "snippet": v["snippet"]})


class Immagini(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        G.immagini.append((self.headers["Host"], self.path, self.headers.get("If-None-Match")))
        st, h, b = G.mini(self) if G.mini else (304, {}, b"") if self.headers.get("If-None-Match") == '"r"' else (200, {"ETag": '"r"'}, ROSSA)
        self.send_response(st)
        for k, x in h.items():
            self.send_header(k, x)
        self.end_headers()
        with contextlib.suppress(OSError):
            self.wfile.write(b)


api, img = ThreadingHTTPServer(("127.0.0.1", 0), Finto), ThreadingHTTPServer(("127.0.0.1", 0), Immagini)
for x in (api, img):
    x.daemon_threads = True
    threading.Thread(target=x.serve_forever, daemon=True).start()


class Https(urllib.request.HTTPSHandler):
    """https verso qualunque nome = il finto locale: il resto (rimandi, tetti, intestazioni) e' quello vero."""
    def https_open(self, r):
        class K(http.client.HTTPConnection):
            def connect(k):
                k.sock = socket.create_connection(img.server_address, k.timeout)
        return self.do_open(K, r)


canale.RETE = urllib.request.build_opener(canale._Fermo, urllib.request.ProxyHandler({}), Https())


def servizio():
    import httplib2
    from google.oauth2.credentials import Credentials
    from google_auth_httplib2 import AuthorizedHttp
    from googleapiclient.discovery import build
    return build("youtube", "v3", http=AuthorizedHttp(Credentials("gettone-finto"), http=httplib2.Http(timeout=5)), cache_discovery=False,
                 client_options={"api_endpoint": f"http://127.0.0.1:{api.server_address[1]}/"})


youtube.servizio = servizio


def fai(*a, **d):
    """(uscita, risposta): come da riga di comando, e ogni volta una riga sola senza parole di Google."""
    G.chiamate, G.corpi, G.immagini = [], [], []
    fuori, err = io.StringIO(), io.StringIO()
    sys.stdin = io.TextIOWrapper(io.BytesIO(d["grezzo"] if "grezzo" in d else json.dumps(d).encode()))
    with contextlib.redirect_stdout(fuori), contextlib.redirect_stderr(err):
        st = canale.main(list(a))
    t = fuori.getvalue()
    r = json.loads(t)
    if t.count("\n") != 1 or not t.isascii() or SPIA in t + err.getvalue() or err.getvalue() or st != (0 if r["ok"] else 1) or "punti" not in r:
        ok(f"forma della risposta {a}", False, t + err.getvalue())
    return st, r


def male(cosa, tipo, r, scritture=0, parte=""):
    ok(cosa, r[0] == 1 and r[1]["tipo"] == tipo and parte in r[1]["errore"] and put() == scritture, (r, put()))


def put():
    return sum(m == "PUT" for m, *_ in G.chiamate)


def elenco():
    return json.loads((C / "elenco.json").read_text("utf-8"))


def imp(n):
    return next(v["impronta"] for v in elenco()["video"] if v["id"] == vid(n))


# ---- aggiorna ----
nuovo()
st, r = fai("aggiorna")
e = elenco(); V = {v["id"]: v for v in e["video"]}
ok("aggiorna: tutti", st == 0 and len(V) == 70 and len(e["playlist"]) == 22 and r["conteggi"] == {"video": 70, "playlist": 22, "pubblico": 67, "privato": 1, "non_in_elenco": 1, "programmato": 1}, r)
ok("aggiorna: 30 punti = chiamate vere", r["punti"] == e["punti"] == len(G.chiamate) == 30, (r["punti"], len(G.chiamate)))
ok("scheda", (v := V[vid(4)])["titolo"] == "Video 4" and v["secondi"] == 3723 and v["visite"] == 4 and v["commenti"] is None and v["traduzioni"]["en"]["titolo"] == "Video 4 en" and "it" not in v["traduzioni"], v)
ok("playlist: lunga, ordine, altrui", (p := next(p for p in e["playlist"] if p["id"] == "PL0"))["video"] == G.liste["PL0"] and p["altrui"] == {"altrui00000": "Di altri"} and V[vid(5)]["playlist"] == ["PL0", "PL4", "PL5"], p)
ok("copertine scaricate", r["copertine_nuove"] == 70 and (C / f"copertine/{vid(7)}.jpg").read_bytes() == ROSSA and V[vid(7)]["copertina"]["file"] == f"copertine/{vid(7)}.jpg", r)
st, r = fai("aggiorna")
ok("copertine: seconda volta 304, nessuna riscritta", r["copertine_nuove"] == 0 and not r["avvisi"] and len(G.immagini) == 70 and all(x[2] == '"r"' for x in G.immagini), r)
G.mini = lambda h: (200, {"ETag": '"n"'}, BLU if vid(7) in h.path else ROSSA)
r = fai("aggiorna")[1]
ok("copertine: riscritta solo quella cambiata", r["copertine_nuove"] == 1 and (C / f"copertine/{vid(7)}.jpg").read_bytes() == BLU, r)

prima = (C / "elenco.json").read_bytes()
conta = [0]


def dal(k, che):
    conta[0] = 0

    def f(m, cosa, q):
        conta[0] += 1
        return che if conta[0] >= k else None
    return f


for k in (1, 2, 3, 4, 5, 7, 20, 30):
    G.regola = dal(k, errore(403, "quotaExceeded")); a = fai("aggiorna")
    ok(f"quota finita alla chiamata {k}: elenco di prima intatto", a[1]["tipo"] == "quota" and re.search(r"alle \d\d:00 del", a[1]["errore"]) and 0 < a[1]["attesa"] <= 90000 and (C / "elenco.json").read_bytes() == prima, a)
G.regola = dal(9, "cade"); male("rete caduta a meta'", "rete", fai("aggiorna"))
G.regola = lambda m, c, q: (200, {"items": []}) if c == "videos" else None; male("schede vuote: niente elenco monco", "rete", fai("aggiorna"), parte="tengo")
G.regola = lambda m, c, q: (200, {"items": []}) if c == "playlistItems" and q["playlistId"] == "UU" else None; male("caricamenti vuoti ma canale con video", "rete", fai("aggiorna"), parte="tengo")
G.regola = lambda m, c, q: (200, {"items": [], "nextPageToken": "x"}) if c == "playlists" else None; male("stessa pagina all'infinito", "rete", fai("aggiorna"), parte="stessa pagina")
G.regola = None; G.titolare = "UCaltro"; male("canale diverso", "collegamento", fai("aggiorna")); G.titolare = CAN
ok("elenco intatto dopo tutti i guasti", (C / "elenco.json").read_bytes() == prima and not list(C.glob("*.part")))

# copertine cattive
def mini(h):
    n = int(h.path.split("/")[2][3:])
    return {10: (302, {"Location": "https://cattivo.test/x.jpg"}, b""), 11: (200, {}, b"<html>no</html>"), 12: (200, {}, b"\xff\xd8\xff" + b"A" * 5000), 13: (200, {}, ROSSA + b"\0" * (3 << 20)),
            14: (200, {"Content-Length": str(len(BLU) + 50)}, BLU), 15: (404, {}, b""), 16: (200, {}, BLU[:len(BLU) // 2])}.get(n, (200, {"ETag": '"n"'}, BLU if n == 7 else ROSSA))
G.mini = mini
urls = {20: "http://i.ytimg.com/vi/a.jpg", 21: "https://i.ytimg.com.cattivo.test/a.jpg", 22: "https://i.ytimg.com@cattivo.test/a.jpg", 23: "https://127.0.0.1/a.jpg", 24: "https://i.ytimg.com:8443/a.jpg", 25: "file:///etc/passwd"}
for n, u in urls.items():
    G.video[vid(n)]["snippet"]["thumbnails"]["medium"]["url"] = u
(C / f"copertine/{vid(15)}.jpg").unlink()
r = fai("aggiorna")[1]; e = elenco(); V = {v["id"]: v for v in e["video"]}
ok("copertine cattive: 13 scartate, resta la vecchia", r["ok"] and r["copertine_nuove"] == 0 and "13 copertine" in str(r["avvisi"]) and all((C / f"copertine/{vid(n)}.jpg").read_bytes() == ROSSA for n in (10, 11, 12, 13, 14, 16, *urls)), r)
ok("copertina mai avuta: null", V[vid(15)]["copertina"] is None and V[vid(16)]["copertina"], V[vid(15)])
ok("mai un host estraneo", {h for h, *_ in G.immagini} == {"i.ytimg.com"}, {h for h, *_ in G.immagini})
del G.video[vid(69)]
fai("aggiorna"); ok("video tolto: via anche la copertina", not (C / f"copertine/{vid(69)}.jpg").exists() and elenco()["conteggi"]["video"] == 69)

# ---- anteprima ----
nuovo(); G.mini = None; fai("aggiorna")
st, r = fai("anteprima", vid(4), titolo="Nuovo", tag=["due parole", "tre"], impronta=imp(4))
d = {x["campo"]: x for x in r["differenze"]}
ok("anteprima: differenze, costo, nessuna scrittura", st == 0 and set(d) == {"titolo", "tag"} and d["titolo"]["prima"] == "Video 4" and d["tag"]["aggiunti"] == ["tre"] and d["tag"]["tolti"] == ["uno"] and
   r["costo"] == 52 and r["punti"] == 1 and not r["scritto"] and put() == 0 and not (C / "storia").exists(), r)
ok("anteprima: avviso traduzioni vecchie", any("en, fr" in a and "Titolo" in a for a in r["avvisi"]), r["avvisi"])
r = fai("modifica", vid(4), titolo="Nuovo", impronta=imp(4))[1]
ok("modifica senza --si non scrive", r["ok"] and not r["scritto"] and put() == 0, r)

# ---- modifica ----
altri = copy.deepcopy(G.video)
st, r = fai("modifica", vid(4), "--si", titolo="Nuovo", impronta=imp(4))
s = G.video[vid(4)]["snippet"]
ok("modifica: riuscita, verificata, 52 punti", st == 0 and r["scritto"] and r["verificata"] and not r["recuperata"] and r["punti"] == 52 and put() == 1 and s["title"] == "Nuovo", r)
ok("resto intatto", {k: v for k, v in s.items() if k != "title"} == {k: v for k, v in altri[vid(4)]["snippet"].items() if k != "title"} | {"tags": ["due parole", "uno"]} and
   G.video[vid(4)]["localizations"]["en"] == altri[vid(4)]["localizations"]["en"] and G.video[vid(4)]["status"] == altri[vid(4)]["status"], s)
ok("mandati solo campi scrivibili", G.corpi[0][0] == "snippet" and set(G.corpi[0][1]["snippet"]) == set(canale.SCRIVIBILI), G.corpi)
ok("copia sul disco PRIMA della chiamata", len(G.copie_al_put) == 1 and G.copie_al_put[0]["prima"]["snippet"]["title"] == "Video 4" and G.copie_al_put[0]["esito"] == "incerta", G.copie_al_put)
ok("altri video mai toccati", all(G.video[i] == altri[i] for i in altri if i != vid(4)))
v = next(v for v in elenco()["video"] if v["id"] == vid(4))
ok("elenco ritoccato", v["titolo"] == "Nuovo" and v["impronta"] == r["impronta"] and v["visite"] == 4 and v["playlist"], v)
r = fai("modifica", vid(4), "--si", titolo=" Nuovo ", tag=["uno", "due parole"], descrizione="Testo 4\r\n", impronta=imp(4))[1]
ok("nessuna modifica = nessuna scrittura", r["ok"] and not r["scritto"] and r["costo"] == 0 and r["punti"] == 1 and put() == 0 and len(fai("storia", vid(4))[1]["copie"]) == 1, r)
r = fai("modifica", vid(4), "--si", descrizione="Riga 1\nRiga 2", tag=[], impronta=imp(4))[1]
ok("descrizione con a capo e tag svuotati", r["verificata"] and G.video[vid(4)]["snippet"]["description"] == "Riga 1\nRiga 2" and G.video[vid(4)]["snippet"]["tags"] == [], r)
r = fai("modifica", vid(4), "--si", traduzioni={"en": {"titolo": "New"}}, impronta=imp(4))[1]
ok("traduzione: cambiata una, le altre restano", r["verificata"] and r["punti"] == 52 and G.video[vid(4)]["localizations"]["en"] == {"title": "New", "description": "Text 4"} and
   G.video[vid(4)]["localizations"]["fr"] == {"title": "Titre", "description": "Texte"} and set(G.corpi[0][1]["localizations"]) == {"en", "fr"} and G.video[vid(4)]["snippet"]["title"] == "Nuovo", (r, G.corpi))
del G.video[vid(6)]["snippet"]["defaultAudioLanguage"]
r = fai("modifica", vid(6), "--si", titolo="Sei", impronta=imp(6))[1]
ok("lingua audio mancante: avviso prima e dopo", r["verificata"] and any("lingua_audio" in a for a in r["avvisi"]) and any("en-US" in a and "senza chiederlo" in a for a in r["avvisi"]), r)
del G.video[vid(8)]["snippet"]["defaultAudioLanguage"]
r = fai("modifica", vid(8), "--si", titolo="Otto", lingua_audio="it", impronta=imp(8))[1]
ok("lingua audio messa insieme", r["verificata"] and not r["avvisi"] and G.video[vid(8)]["snippet"]["defaultAudioLanguage"] == "it", r)

# ---- confronto con quello che si vedeva ----
vista = imp(9); G.video[vid(9)]["snippet"]["title"] = "Cambiato in Studio"
a = fai("modifica", vid(9), "--si", descrizione="X", impronta=vista); male("cambiato nel frattempo", "cambiato", a)
ok("cambiato: dice come e' adesso", a[1]["adesso"]["titolo"] == "Cambiato in Studio" and not (C / "storia" / vid(9)).exists(), a)
G.video[vid(9)]["snippet"] |= {"title": "Video 9", "categoryId": "24", "tags": ["due parole", "uno"]}
r = fai("modifica", vid(9), "--si", titolo="Nove", impronta=vista)[1]
ok("categoria cambiata da altri: tenuta quella fresca", r["ok"] and G.video[vid(9)]["snippet"]["categoryId"] == "24", r)
male("--si senza impronta", "dati", fai("modifica", vid(9), "--si", titolo="Z")); ok("... e zero punti", not G.chiamate)

# ---- limiti ----
I = imp(10)
for cosa, tipo, d in (("titolo 101", "limiti", {"titolo": "x" * 101}), ("titolo vuoto", "limiti", {"titolo": "  "}), ("titolo <", "limiti", {"titolo": "a<b"}), ("titolo a capo", "limiti", {"titolo": "a\nb"}),
                      ("descrizione 5001", "limiti", {"descrizione": "x" * 5001}), ("descrizione >", "limiti", {"descrizione": "a>b"}), ("descrizione nulla", "limiti", {"descrizione": "a\0b"}),
                      ("surrogato", "limiti", {"titolo": "a\ud800"}), ("tag 501", "limiti", {"tag": ["a" * 99] * 1 + [f"{c}" * 99 for c in "bcde"] + ["zz"]}), ("tag 101", "limiti", {"tag": ["a" * 101]}),
                      ("tag di una lettera", "limiti", {"tag": ["a"]}), ("tag con virgola", "limiti", {"tag": ["a,b"]}), ("tag <", "limiti", {"tag": ["<b>"]}), ("tag non elenco", "dati", {"tag": "ciao"}),
                      ("titolo numero", "dati", {"titolo": 3}), ("lingua mai avuta", "dati", {"traduzioni": {"de": {"titolo": "x"}}}), ("traduzione strana", "dati", {"traduzioni": {"en": "x"}}),
                      ("zxx", "limiti", {"lingua_audio": "zxx"}), ("campo ignoto", "dati", {"categoria": "1"}), ("niente", "dati", {})):
    male(cosa, tipo, fai("modifica", vid(10), "--si", impronta=I, **d))
ok("conto dei tag", canale.conto_tag(["ab", "c d"]) == 8 and canale.conto_tag([]) == 0)
giusti = [c * 99 for c in "abcd"] + ["e f" + "g" * 95]      # 4*99 + 98+2 + 4 = 500
ok("proprio al limite passa", canale.conto_tag(giusti) == 500 and fai("modifica", vid(10), "--si", impronta=I, titolo="x" * 100, descrizione="e" * 5000, tag=giusti)[1].get("verificata"))
r = fai("anteprima", vid(11), descrizione="è" * 3000, tag=["uno", "nuovo", "nuovo"])[1]
ok("avvisi: byte e doppioni", r["ok"] and any("6000 byte" in a for a in r["avvisi"]) and any("doppio" in a for a in r["avvisi"]), r)
G.video[vid(12)]["snippet"]["tags"] = ["x", "uno"]
ok("tag vecchi strani ma uguali: non fermano il titolo", fai("anteprima", vid(12), titolo="T", tag=["uno", "x"])[1]["ok"])

# ---- di chi e' ----
G.video[vid(13)]["snippet"]["channelId"] = "UCaltro"; male("video di un altro canale", "non_trovato", fai("modifica", vid(13), "--si", titolo="Z", impronta=imp(13)), parte="canale collegato")
male("video che non c'e'", "non_trovato", fai("modifica", "nonesiste00", "--si", titolo="Z", impronta=I))

# ---- risposta persa ----
def solo_put(che):
    return lambda m, c, q: che if m == "PUT" else None


for n, che in ((20, "passa e cade"), (21, "passa e brusco"), (22, errore(503, "backendError"))):
    G.regola = solo_put(che); r = fai("modifica", vid(n), "--si", titolo="Persa", impronta=imp(n))[1]
    ok(f"risposta persa ma passata ({che if isinstance(che, str) else 503}): riletto, un solo invio", r["ok"] and r["scritto"] and r["verificata"] and r["recuperata"] and put() == 1 and G.video[vid(n)]["snippet"]["title"] == "Persa", (r, put()))
for n, che in ((23, "cade"), (24, "cade brusco")):
    G.regola = solo_put(che); attese.clear(); a = fai("modifica", vid(n), "--si", titolo="Persa", impronta=imp(n))
    male(f"mai arrivata ({che}): lo dice, un solo invio", "non_passata", a, 1); ok("... tre riletture e copia segnata", attese == [2, 5] and fai("storia", vid(n))[1]["copie"][0]["esito"] == "non passata", attese)
rotto = [False]
def poi_buio(m, c, q):
    rotto[0] |= m == "PUT"
    return "passa e cade" if m == "PUT" else "cade" if rotto[0] else None
G.regola = poi_buio; a = fai("modifica", vid(25), "--si", titolo="Buio", impronta=imp(25))
male("persa e rilettura impossibile: incerta", "incerta", a, 1); G.regola = None; ok("... copia incerta", fai("storia", vid(25))[1]["copie"][0]["esito"] == "incerta")
G.regola = solo_put("tardi"); attese.clear(); r = fai("modifica", vid(26), "--si", titolo="Tardi", impronta=imp(26))[1]
ok("YouTube lento a mostrare: rilegge", r["verificata"] and attese == [2] and r["punti"] == 53, r)
G.regola = solo_put("vecchio"); r = fai("modifica", vid(27), "--si", titolo="Tardi", impronta=imp(27))[1]; G.vecchie = 0
ok("sempre vecchio: scritto ma non verificato", r["scritto"] and r["verificata"] is False and "diverso: titolo" in str(r["avvisi"]), r)
def poi_quota(m, c, q):
    rotto[0] |= m == "PUT"
    return errore(403, "quotaExceeded") if rotto[0] and m == "GET" else None
rotto[0] = False; G.regola = poi_quota; r = fai("modifica", vid(28), "--si", titolo="Q", impronta=imp(28))[1]
ok("passata, quota finita sulla rilettura", r["ok"] and r["scritto"] and not r["verificata"] and "Si azzerano alle" in str(r["avvisi"]), r)

# ---- rifiuti ----
for sigla, st, tipo in (("quotaExceeded", 403, "quota"), ("rateLimitExceeded", 403, "rete"), ("invalidTitle", 400, "rifiuto"), ("forbidden", 403, "rifiuto"), ("authError", 403, "collegamento"), ("strano <b> " + SPIA, 400, "rifiuto")):
    G.regola = solo_put(errore(st, sigla)); a = fai("modifica", vid(29), "--si", titolo="No", impronta=imp(29)); male(f"rifiuto {sigla[:20]}", tipo, a, 1)
G.regola = None
ok("rifiutate: segnate e video intatto", {c["esito"] for c in fai("storia", vid(29))[1]["copie"]} == {"rifiutata"} and G.video[vid(29)]["snippet"]["title"] == "Video 29")

# ---- copia che non si scrive ----
(C / "storia" / vid(30)).write_text("un file al posto della cartella")
male("copia impossibile: non si chiama YouTube", "disco", fai("modifica", vid(30), "--si", titolo="Z", impronta=imp(30)))
vero = youtube.scrivi
def pieno(*a): raise OSError(28, "pieno")
youtube.scrivi = pieno; male("disco pieno: non si chiama YouTube", "disco", fai("modifica", vid(31), "--si", titolo="Z", impronta=imp(31))); male("disco pieno in aggiorna", "disco", fai("aggiorna")); youtube.scrivi = vero

# ---- ripristina ----
nuovo(); fai("aggiorna"); shutil.rmtree(C / "storia")
fai("modifica", vid(4), "--si", titolo="A", descrizione="B", tag=["zz"], traduzioni={"en": {"titolo": "E"}}, impronta=imp(4))
q = fai("storia", vid(4))[1]["copie"]
ok("storia", len(q) == 1 and q[0]["esito"] == "fatta" and q[0]["titolo"] == "Video 4" and not G.chiamate, q)
r = fai("ripristina", vid(4), q[0]["ora"])[1]
ok("ripristina: anteprima", r["ok"] and not r["scritto"] and len(r["differenze"]) == 4 and put() == 0, r)
male("ripristina --si senza impronta", "dati", fai("ripristina", vid(4), q[0]["ora"], "--si"))
r = fai("ripristina", vid(4), q[0]["ora"], "--si", impronta=imp(4))[1]; s = G.video[vid(4)]
ok("ripristina: tutto come prima, con la sua copia", r["verificata"] and s["snippet"]["title"] == "Video 4" and s["snippet"]["description"] == "Testo 4" and sorted(s["snippet"]["tags"]) == ["due parole", "uno"] and
   s["localizations"]["en"]["title"] == "Video 4 en" and len(fai("storia", vid(4))[1]["copie"]) == 2, (r, s))
male("copia inesistente", "non_trovato", fai("ripristina", vid(4), "20200101-000000-000000"))
(C / f"storia/{vid(4)}/20200101-000000-000001.json").write_text("{rotto"); male("copia rovinata", "non_trovato", fai("ripristina", vid(4), "20200101-000000-000001"))

# ---- lingua dell'audio zxx: da programma non si puo' mettere ----
nuovo(); fai("aggiorna"); shutil.rmtree(C / "storia")
def audio(n, x): G.video[vid(n)]["snippet"]["defaultAudioLanguage"] = x
audio(4, "zxx")
for a in (("anteprima", vid(4)), ("modifica", vid(4), "--si")):
    male(f"zxx: {a[0]} del titolo ferma subito, zero scritture", "limiti", fai(*a, titolo="N", impronta=imp(4)), parte="YouTube Studio")
ok("... un punto solo, nessuna copia", fai("modifica", vid(4), "--si", titolo="N", impronta=imp(4))[1]["punti"] == 1 and not (C / "storia" / vid(4)).exists())
r = fai("anteprima", vid(4), titolo="Video 4", lingua_audio="zxx")[1]
ok("zxx: modulo intero uguale a prima = niente da fare", r["ok"] and r["costo"] == 0 and not r["differenze"], r)
male("zxx uguale ma titolo nuovo", "limiti", fai("anteprima", vid(4), titolo="N", lingua_audio="zxx"), parte="altra lingua")
r = fai("modifica", vid(4), "--si", titolo="N", lingua_audio="it", impronta=imp(4))[1]
ok("zxx: con un'altra lingua passa", r.get("verificata") and G.video[vid(4)]["snippet"]["defaultAudioLanguage"] == "it", r)
male("ZXX maiuscolo: uguale", "limiti", fai("anteprima", vid(4), lingua_audio="ZXX"), parte="Studio"); male("zxx nuova: solo da Studio", "limiti", fai("anteprima", vid(4), lingua_audio="zxx"), parte="Studio")
o = fai("storia", vid(4))[1]["copie"][0]["ora"]
r = fai("ripristina", vid(4), o, "--si", impronta=imp(4))[1]
ok("copia con zxx: testi rimessi, lingua di ora con avviso", r.get("verificata") and G.video[vid(4)]["snippet"]["title"] == "Video 4" and G.video[vid(4)]["snippet"]["defaultAudioLanguage"] == "it" and "zxx" in str(r["avvisi"]), r)
G.video[vid(4)]["snippet"] |= {"defaultAudioLanguage": "zxx", "title": "Z"}
a = fai("ripristina", vid(4), o); male("ripristina su video ora zxx: lo dice, zero scritture", "limiti", a, parte="YouTube Studio"); ok("... senza proporre una lingua che qui non si puo' dare", "altra lingua" not in a[1]["errore"], a)
r = fai("anteprima", vid(5), lingua_audio="en", titolo="N")[1]; ok("lingua audio uguale: non e' una differenza", [x["campo"] for x in r["differenze"]] == ["titolo"], r)
G.video[vid(6)]["snippet"].pop("defaultAudioLanguage"); r = fai("anteprima", vid(6), lingua_audio=None, titolo="N")[1]; ok("lingua audio null come adesso", r["ok"], r)
male("lingua audio null quando c'e'", "dati", fai("anteprima", vid(5), lingua_audio=None))
r = fai("modifica", vid(6), "--si", titolo="N", impronta=imp(6))[1]; r = fai("ripristina", vid(6), r["copia"], "--si", impronta=imp(6))[1]
ok("ripristina: dice che la lingua audio messa da YouTube resta", r.get("verificata") and any("en-US" in a and "copia" in a for a in r["avvisi"]), r)

# ---- segni che non si vedono ----
for cosa, t in (("200B", chr(0x200B)), ("2060 FEFF", chr(0x2060) + chr(0xFEFF)), ("3164", chr(0x3164)), ("spazio e accento", chr(0xA0) + chr(0x301))):
    male(f"titolo invisibile {cosa}", "limiti", fai("modifica", vid(5), "--si", titolo=t, impronta=imp(5)), parte="vuoto"); male(f"tag invisibile {cosa}", "limiti", fai("anteprima", vid(5), tag=["uno", t]))
male("titolo invisibile in una traduzione", "limiti", fai("anteprima", vid(4), lingua_audio="it", traduzioni={"en": {"titolo": chr(0x200B)}}))
for cosa, d in (("202E", {"titolo": f"a {chr(0x202E)} b"}), ("2066", {"descrizione": f"a{chr(0x2066)}b"}), ("200B", {"tag": [f"a{chr(0x200B)}b"]}), ("200D fuori da emoji", {"titolo": f"a{chr(0x200D)}b"})):
    r = fai("anteprima", vid(5), **d)[1]; ok(f"avviso segno invisibile {cosa}", r["ok"] and f"U+{cosa[:4]}" in str(r["avvisi"]), r)
emoji = [chr(0x1F469) + chr(0x200D) + chr(0x1F467), chr(0x1F469) + chr(0x1F3FD) + chr(0x200D) + chr(0x2695) + chr(0xFE0F), chr(0x2764) + chr(0xFE0F) + chr(0x200D) + chr(0x1F525), chr(0x1F642) + chr(0x200D) + chr(0x2194) + chr(0xFE0F)]
ok("emoji composte: nessun avviso, anche da sole", all((r := fai("anteprima", vid(5), titolo=x)[1])["ok"] and not r["avvisi"] for x in emoji), r)

# ---- testi vecchi fuori regola ----
G.video[vid(7)]["snippet"] |= {"description": "a <b> c", "tags": ["x", "uno"]}
r = fai("modifica", vid(7), "--si", titolo="N", descrizione="a <b> c", tag=["x", "uno"], impronta=(fai("anteprima", vid(7), titolo="N")[1]["impronta"]))[1]
ok("vecchio con < uguale a prima: non ferma il titolo, ma avvisa", r.get("verificata") and G.video[vid(7)]["snippet"]["description"] == "a <b> c" and any("< o >" in a for a in r["avvisi"]), r)
fai("aggiorna")
r = fai("modifica", vid(7), "--si", titolo="M", descrizione="pulita", tag=["due"], impronta=imp(7))[1]; o = r.get("copia", "20200101-000000-000000")
G.video[vid(7)]["snippet"]["title"] = "Altro"
r = fai("ripristina", vid(7), o)[1]; d = {x["campo"]: x["dopo"] for x in r.get("differenze", [])}
ok("copia fuori regola: rimesso il buono, detto il resto", r["ok"] and d == {"titolo": "N", "tag": ["uno"]} and "«x»" in str(r["avvisi"]) and "Descrizione" in str(r["avvisi"]), r)

# ---- rilettura vuota dopo la scrittura ----
def vuota(b):
    visto = []
    def f(m, c, q):
        visto.append(m)
        return (200, b) if "PUT" in visto and (m == "GET" or b == "") else None
    return f
for b in ("", [], {"items": "x"}, {"items": [3]}, {"items": [{"id": vid(8)}]}):
    I8 = fai("anteprima", vid(8), titolo="q")[1]["impronta"]; G.regola = vuota(b); a = fai("modifica", vid(8), "--si", titolo=f"V{b}"[:40], impronta=I8); G.regola = None
    r = a[1]
    ok(f"rilettura {b!r}: mai «interno», copia detta", r.get("copia") and (r.get("tipo") == "incerta" or r.get("scritto") and r["verificata"] is False), a)
G.regola = lambda m, c, q: (200, []); male("lettura vuota prima di scrivere", "rete", fai("anteprima", vid(8), titolo="q")); male("lettura vuota in aggiorna", "rete", fai("aggiorna")); G.regola = None

# ---- copie monche ----
f = C / f"storia/{vid(9)}/20200101-000000-000001.json"; f.parent.mkdir(parents=True)
sano = {"title": "x", "description": "y", "tags": ["uno"]}
for cosa, p_ in (("solo titolo", {"snippet": {"title": "x"}}), ("tag testo", {"snippet": sano | {"tags": "uno"}}), ("tag numeri", {"snippet": sano | {"tags": [1]}}), ("descrizione nulla", {"snippet": sano | {"description": None}}),
                 ("traduzioni elenco", {"snippet": sano, "localizations": []}), ("traduzione monca", {"snippet": sano, "localizations": {"en": {}}}), ("lingua numero", {"snippet": sano | {"defaultAudioLanguage": 3}})):
    f.write_text(json.dumps({"id": vid(9), "ora": f.stem, "esito": "fatta", "cambi": [], "prima": p_})); male(f"copia monca: {cosa}", "non_trovato", fai("ripristina", vid(9), f.stem))
f.write_text(json.dumps({"id": vid(9), "prima": {"snippet": sano}})); ok("copia intera senza traduzioni: buona", fai("ripristina", vid(9), f.stem)[1]["ok"])

# ---- elenco monco ----
nuovo(); G.liste["PL3"] = [vid(3), "cancellato0", "altrui00000"]
for n in range(10, 40): G.video[vid(n)]["status"]["privacyStatus"] = "private"
r = fai("aggiorna")[1]; prima = (C / "elenco.json").read_bytes(); p = next(p for p in elenco()["playlist"] if p["id"] == "PL3")
ok("playlist: cancellati divisi dagli altrui", r["ok"] and p["altrui"] == {"altrui00000": "Di altri"} and p.get("non_disponibili") == {"cancellato0": "Di altri"} and p["video"] == G.liste["PL3"], p)
for cosa, t in (("nessuna playlist, totale 22", {"playlists": (0, 22)}), ("nessuna playlist, totale zero, ma per id ci sono", {"playlists": (0, 0)}), ("nessuna playlist, senza totale", {"playlists": (0, None), "nemmeno per id": 1}),
                ("nessuna playlist, tutto concorde", {"playlists": (0, 0), "nemmeno per id": 1}), ("playlist 10 su 22", {"playlists": (10, 22)}), ("contenuto vuoto", {"PL0": (0, 61)}), ("contenuto vuoto e totale zero", {"PL0": (0, 0)}),
                ("contenuto a meta'", {"PL0": (30, 61)}), ("caricamenti 50 su 70, 30 privati", {"UU": (50, 70)}), ("caricamenti 50 e totale 50, ma gli altri esistono", {"UU": (50, 50)}), ("caricamenti 50 senza totale", {"UU": (50, None)})):
    G.taglia = t; male(f"monco: {cosa}", "rete", fai("aggiorna"), parte="tengo l'elenco di prima"); ok("... elenco e copertine intatti", (C / "elenco.json").read_bytes() == prima and len(list((C / "copertine").glob("*.jpg"))) == 70)
G.taglia = {"UU": (64, 70)}; r = fai("aggiorna")[1]
ok("caricamenti 64 su 70: gli altri 6 chiesti per id, tenuti e detti", r["ok"] and r["conteggi"]["video"] == 70 and all(vid(n) in str(r["avvisi"]) for n in range(64, 70)) and len(list((C / "copertine").glob("*.jpg"))) == 70, r)
G.taglia = {"playlists": (20, 22)}; r = fai("aggiorna")[1]
ok("playlist 20 su 22: tenuta e detta", r["ok"] and r["conteggi"]["playlist"] == 22 and "PL20" in str(r["avvisi"]), r)
G.taglia = {"PL0": (59, 61)}; r = fai("aggiorna")[1]
ok("contenuto 59 su 61: avviso con id", r["ok"] and "59 video su 61" in str(r["avvisi"]) and "altrui00000" in str(r["avvisi"]), r)
G.taglia = {}
for n in range(40, 60): del G.video[vid(n)]
for k in range(1, 6): del G.liste[f"PL{k}"]
G.liste["PL0"] = G.liste["PL0"][:5]; r = fai("aggiorna")[1]
ok("cancellati davvero in tanti: non si blocca, dice quali", r["ok"] and r["conteggi"]["video"] == 50 and r["conteggi"]["playlist"] == 17 and vid(59) in str(r["avvisi"]) and "PL5" in str(r["avvisi"]) and not (C / f"copertine/{vid(59)}.jpg").exists(), r)
r = fai("aggiorna")[1]; ok("... e la volta dopo tace", r["ok"] and not r["avvisi"], r)
G.liste["PL9"] = [vid(n) for n in range(10)]; G.taglia = {"PL9": (4, 10)}; prima = elenco(); prima["playlist"] = [p for p in prima["playlist"] if p["id"] != "PL9"]; (C / "elenco.json").write_text(json.dumps(prima))
ok("playlist che nasconde sempre voci: avvisa, non blocca per sempre", all((r := fai("aggiorna")[1])["ok"] and "4 video su 10" in str(r["avvisi"]) for _ in range(2)), r)
G.taglia = {}; G.video = {vid(n): video(n) for n in range(2)}; G.liste = {}; (C / "elenco.json").unlink(); fai("aggiorna"); prima = (C / "elenco.json").read_bytes()
G.regola = lambda m, c, q: (200, {"items": []}) if c == "videos" else None; male("due video, schede vuote: errore", "rete", fai("aggiorna"), parte="tengo"); ok("... intatto", (C / "elenco.json").read_bytes() == prima); G.regola = None
def altro_canale():
    e = elenco(); e["canale"]["id"] = "UCvecchio"; e["video"] = [v | {"id": f"altro{n:06d}"} for n, v in enumerate(e["video"] * 5)]; (C / "elenco.json").write_text(json.dumps(e))
altro_canale(); r = fai("aggiorna")[1]; ok("elenco di un altro canale: non si confronta", r["ok"] and not r["avvisi"] and r["conteggi"]["video"] == 2, r)
for t in ("{rotto", "[]", '{"canale": 3}', json.dumps({"canale": {"id": CAN}, "video": [1], "playlist": None})):
    (C / "elenco.json").write_text(t); ok("elenco di prima rovinato: si rifa'", (r := fai("aggiorna")[1])["ok"], r)

# ---- copertina enorme in pochi byte ----
k = ROSSA.index(b"\xff\xc0"); enorme = ROSSA[:k + 5] + struct.pack(">HH", 12000, 12000) + ROSSA[k + 9:]
corse, vero = [], subprocess.run
subprocess.run = lambda *a, **q: corse.append(a) or vero(*a, **q)
ok("12000x12000: scartata senza aprirla", canale._jpeg(enorme) is False and not corse, corse)
ok("quella buona si apre una volta", canale._jpeg(ROSSA) is True and len(corse) == 1)
ok("misure mancanti o tagliate: scartata senza aprirla", not any(map(canale._jpeg, (ROSSA[:k + 6], ROSSA[:2] + b"\xff" * 500, ROSSA[:2] + b"\xff\xe0\0\0" * 9))) and len(corse) == 1)
subprocess.run = vero
nuovo(); fai("aggiorna")

# ---- in uscite/ scrive anche il montatore: un collegamento non porta a leggere, scrivere o cancellare fuori ----
F = T / "fuori"; F.mkdir(); (F / "suo.jpg").write_bytes(b"SUO"); (F / "permesso.json").write_text('{"refresh_token": "SEGRETISSIMO"}')
com_era = lambda: sorted((x.name, x.read_bytes()) for x in F.iterdir()); intatto = com_era()
def finto_al_posto(p, a, prova):
    via = p.with_name(p.name + ".vero"); p.rename(via) if os.path.lexists(p) else None; p.symlink_to(a)
    try:
        prova()
    finally:
        p.unlink(missing_ok=True) if p.is_symlink() else shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
        via.rename(p) if via.exists() else None
def tutto_no(che):
    def prova():
        n = put(); male(f"{che}: aggiorna si ferma", "disco", fai("aggiorna")); male(f"{che}: modifica si ferma prima di YouTube", "disco", fai("modifica", vid(4), "--si", titolo="Z", impronta=I4)); ok(f"{che}: niente scritto, fuori intatto", put() == n and com_era() == intatto)
    return prova
I4 = imp(4); finto_al_posto(C, F, tutto_no("canale/ e' un collegamento")); finto_al_posto(C / ".blocco", F / "permesso.json", tutto_no("il blocco e' un collegamento"))
def copertine(): male("copertine/ e' un collegamento: si ferma", "disco", fai("aggiorna")); ok("... nessuna immagine cancellata fuori", com_era() == intatto)
finto_al_posto(C / "copertine", F, copertine)
(C / "storia").mkdir(exist_ok=True)
for p in (C / "storia", C / "storia" / vid(4)):
    def prova_(p=p): n = put(); male(f"{p.name}: collegamento, modifica ferma", "disco", fai("modifica", vid(4), "--si", titolo="Z", impronta=I4)); ok("... niente su YouTube, niente fuori, nessuna copia letta", put() == n and com_era() == intatto and fai("storia", vid(4))[1]["copie"] == [])
    finto_al_posto(p, F, prova_)
def elenco_(): r = fai("aggiorna"); ok("elenco.json e' un collegamento: si rifa' vero, fuori intatto", r[1]["ok"] and not (C / "elenco.json").is_symlink() and "SEGRETISSIMO" not in (C / "elenco.json").read_text() and com_era() == intatto, r)
finto_al_posto(C / "elenco.json", F / "permesso.json", elenco_)
G.mini = lambda h: (200, {"ETag": '"n"'}, BLU); (C / f"copertine/{vid(5)}.part").symlink_to(F / "suo.jpg"); r = fai("aggiorna")[1]; G.mini = None
ok("file provvisorio della copertina gia' preso da un collegamento: fuori intatto, copertina giusta", r["ok"] and com_era() == intatto and (C / f"copertine/{vid(5)}.jpg").read_bytes() == BLU, r)
import punti as punti_
punti_.FILE = T / "u/punti_prova.jsonl"; punti_.FILE.symlink_to(F / "permesso.json"); punti_.segna("youtube.videos.list"); ok("registro dei punti che e' un collegamento: niente aggiunto fuori", com_era() == intatto)
nuovo(); shutil.rmtree(C); fai("aggiorna")

# ---- comandi e contemporanei ----
for a in ((), ("boh",), ("modifica",), ("modifica", "../../etc/x"), ("modifica", vid(4) + "\n"), ("ripristina", vid(4), "../x"), ("aggiorna", "--si"), ("anteprima", vid(4), "--si"), ("storia", vid(4), "x")):
    male(f"comando {a}", "dati", fai(*a))
for g in (b"", b"[]", b"{", b"[" * 100_000, b'{"titolo":"' + b"x" * 400_000 + b'"}', b"\xff"):
    male("ingresso rotto", "dati", fai("anteprima", vid(4), grezzo=g))
with canale._blocco():
    male("due insieme: modifica", "occupato", fai("modifica", vid(4), "--si", titolo="Z", impronta=imp(4))); male("due insieme: aggiorna", "occupato", fai("aggiorna"))
    ok("anteprima non aspetta", fai("anteprima", vid(4), titolo="Z")[1]["ok"])
(T / "s/canale.json").unlink(); male("non collegato", "collegamento", fai("anteprima", vid(4), titolo="Z"))
p = subprocess.run([sys.executable, "/app/canale.py", "aggiorna"], capture_output=True, text=True, env=os.environ | {"SEGRETI": "/nessuno"})
ok("da riga di comando vera", p.returncode == 1 and json.loads(p.stdout)["ok"] is False and p.stdout.count("\n") == 1 and not p.stderr, p.stdout + p.stderr)
print(f"{sum(esiti)}/{len(esiti)} verdi")
sys.exit(not all(esiti))
