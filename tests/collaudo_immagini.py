"""Collaudo di app/immagini.py e sfondi.py: siti finti in casa, nessuna rete. Con «montaggio» anche i video di prova.
docker compose run --rm --entrypoint python studio ../tests/collaudo_immagini.py"""
import contextlib, http.client, io, json, os, re, socket, struct, subprocess, sys, tempfile, threading, time, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
sys.path[:0] = ["/app", str(Path(__file__).parent)]
from attrezzi import T, chiudi, colore, ff, info, ok, rifiuta, scrivi
os.environ |= {"COLLEGAMENTI": str(T / "s"), "SEGRETI": str(T / "s"), "HOME": "/tmp"}
for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_PAGAMENTO", "TG_FILE", "OLLAMA_URL", "LOCALI", "WIKIMEDIA_CONTATTO"):
    os.environ.pop(k, None)
(T / "s").mkdir(); (T / "c").mkdir()
import ai, bozza, chiavi, immagini, progetto, sfondi, studio
progetto.CONTI, chiavi.SEGRETI = str(T / "c"), T / "s"
immagini.PAUSA, immagini.ATTESE, immagini.ASPETTA = 0, (0, 0), 1
visti, FINTO = [], {}                                    # (host, strada, parametri, testate); host -> cosa risponde


def png(w, h, tinta=0):
    r = b"".join(b"\0" + bytes((tinta, 90, 200)) * w for _ in range(h))
    p = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + p(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + p(b"IDAT", zlib.compress(r, 1)) + p(b"IEND", b"")


class Sito(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        h, u = self.headers["Host"].split(":")[0], urlsplit(self.path)
        visti.append((h, u.path, {k: v[0] for k, v in parse_qs(u.query).items()}, dict(self.headers)))
        r = FINTO.get(h, (404, {}, b""))
        r = r(u.path, visti[-1][2]) if callable(r) else r
        if r == "goccia":
            with contextlib.suppress(OSError):
                self.wfile.write(b"HTTP/1.1 200 OK\r\n")
                for i in range(100):
                    self.wfile.write(b"X-%d: a\r\n" % i); time.sleep(.1)
            return
        stato, testate, corpo = r if isinstance(r, tuple) else (200, {}, json.dumps(r).encode())
        self.send_response(stato)
        for k, v in ({"Content-Length": str(len(corpo) if isinstance(corpo, bytes) else 0)} | testate).items():
            v is not None and self.send_header(k, v)
        self.end_headers()
        with contextlib.suppress(OSError):
            if corpo == "infinito":
                while True:
                    self.wfile.write(b"\xff\xd8\xff" + b"x" * 65533)
            self.wfile.write(corpo)


sito = ThreadingHTTPServer(("127.0.0.1", 0), Sito); sito.daemon_threads = True
threading.Thread(target=sito.serve_forever, daemon=True).start()


class Finta(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.create_connection(("127.0.0.1", sito.server_port), self.timeout)


vera, immagini.collega = immagini.collega, lambda host: Finta(host, timeout=5)


def guasto(cosa, f, tipo, parte=""):
    try:
        f()
    except immagini.Guasto as g:
        ok(f"{cosa}: {g.tipo}, {g}", g.tipo == tipo and parte in str(g))
    else:
        ok(cosa + ": doveva fermarsi", False)


def zitto(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as o:
        f(*a, **k)
    return o.getvalue()


def pulito():
    visti.clear(); FINTO.clear(); immagini._piena.clear()
    for x in (T / "c").rglob("*"):
        x.is_file() and x.unlink()


# ---- scaricare ----
su, UP = lambda u, **k: immagini.scarica(u, {"upload.wikimedia.org"}, k.pop("tetto", 1 << 20), k.pop("secondi", 5), **k), "https://upload.wikimedia.org/a.jpg"
FINTO["upload.wikimedia.org"] = (200, {}, b"ciao"); ok("scarica", su(UP) == b"ciao")
for u in ("http://upload.wikimedia.org/a", "https://127.0.0.1/a", "https://upload.wikimedia.org:8443/a", "https://x:y@upload.wikimedia.org/a", "https://upload.wikimedia.org.evil.example/a", "file:///etc/passwd", "https://[", "https://UPLOAD.wikimedia.org@evil.example/"):
    n = len(visti); guasto(f"indirizzo {u}", lambda: su(u), "rifiutato"); ok("nessuna richiesta partita", len(visti) == n)
for dove in ("http://169.254.169.254/latest", "https://evil.example/x", "http://upload.wikimedia.org/x", "https://localhost/", "//evil.example/x"):
    FINTO["upload.wikimedia.org"] = (302, {"Location": dove}, b""); n = len(visti)
    guasto(f"rimando a {dove}", lambda: su(UP), "rifiutato", "fuori"); ok("il rimando non parte", len(visti) == n + 1)
FINTO["upload.wikimedia.org"] = (302, {"Location": "/a.jpg"}, b""); guasto("rimandi senza fine", lambda: su(UP), "rifiutato", "troppi")
FINTO["upload.wikimedia.org"] = lambda p, q: (200, {}, b"ok") if p == "/b" else (301, {"Location": "/b"}, b""); ok("rimando buono", su(UP) == b"ok")
FINTO["upload.wikimedia.org"] = (200, {"Content-Length": str(1 << 40)}, b""); guasto("enorme, detto prima", lambda: su(UP), "rifiutato", "oltre")
FINTO["upload.wikimedia.org"] = (200, {"Content-Length": None}, "infinito"); guasto("enorme, senza dirlo", lambda: su(UP, tetto=5 << 20), "rifiutato", "oltre")
FINTO["upload.wikimedia.org"] = (200, {"Content-Length": "99"}, b"corto"); guasto("a meta'", lambda: su(UP), "rete")
FINTO["upload.wikimedia.org"] = "goccia"; t = time.monotonic(); guasto("intestazioni a goccia", lambda: su(UP, secondi=1), "rete"); ok("fermata in tempo", time.monotonic() - t < 3)
FINTO["upload.wikimedia.org"] = (429, {"Retry-After": "9999"}, b""); guasto("limite", lambda: su(UP), "limite")
FINTO["upload.wikimedia.org"] = lambda p, q: (429, {"Retry-After": "1"}, b"") if sum(v[1] == "/uno" for v in visti) == 1 else (200, {}, b"ora si'"); ok("aspetta poco e riprova una volta", su("https://upload.wikimedia.org/uno") == b"ora si'")
# trucchi negli indirizzi
for u in ("https://upload.wikimedia.org./a", "https://upload.wikimedia.org\\@evil.example/a", "https://evil.example\\.upload.wikimedia.org/a", "https://upload.wikimedia.org%2eevil.example/a", "https://2130706433/a", "https://[::ffff:127.0.0.1]/a", "https://upload.wikimedia.org:0/a", "https://\uff55pload.wikimedia.org.evil/a", "ftp://upload.wikimedia.org/a", "", "//upload.wikimedia.org/a"):
    n = len(visti); guasto(f"trucco {u!a}", lambda: su(u), "rifiutato"); ok("trucco: nessuna richiesta", len(visti) == n)
FINTO["upload.wikimedia.org"] = (200, {}, b"ok"); su("https://upload.wikimedia.org/a\r\nHost: evil.example\r\nX: 1/%0d%0aY: 2?q=\u00e8 1"); ok("a capo nell'indirizzo: nessuna testata in piu'", visti[-1][0] == "upload.wikimedia.org" and "X" not in visti[-1][3] and "Y" not in visti[-1][3])
FINTO["upload.wikimedia.org"] = (302, {"Location": "https://upload.wikimedia.org\\@evil.example/"}, b""); guasto("rimando col trucco", lambda: su(UP), "rifiutato")
FINTO["upload.wikimedia.org"] = (302, {}, b""); guasto("rimando senza indirizzo", lambda: su(UP), "rifiutato", "troppi")
# indirizzi di casa dietro un nome buono
gai = socket.getaddrinfo
for ip in ("127.0.0.1", "10.1.2.3", "192.168.1.1", "169.254.169.254", "100.78.0.1", "::1", "fd00::1", "::ffff:127.0.0.1", "0.0.0.0", "224.0.0.1", "64:ff9b::7f00:1"):
    socket.getaddrinfo = lambda *a, ip=ip, **k: [(2, 1, 6, "", ("93.184.216.34", 443)), (2, 1, 6, "", (ip, 443))]
    guasto(f"nome che porta a {ip}", lambda: vera("upload.wikimedia.org").connect(), "rifiutato", "non pubblico")
socket.getaddrinfo = lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))]; ok("indirizzo pubblico", immagini.pubblici("x") == ["93.184.216.34"]); socket.getaddrinfo = gai
# tipo vero
J = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1000x1500", "-frames:v", "1", "-f", "mjpeg", "-"], capture_output=True).stdout
W = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360", "-frames:v", "1", "-f", "webp", "-c:v", "libwebp", "-"], capture_output=True).stdout
ok("jpg", immagini.guarda(J) == ("jpg", "foto", 1000, 1500)); ok("png", immagini.guarda(png(640, 700)) == ("png", "foto", 640, 700)); ok(f"webp {immagini.guarda(W)}", immagini.guarda(W) == ("webp", "foto", 640, 360))
for nome, b in {"html": b"<html>", "svg": b"<svg xmlns='x'/>", "gif": b"GIF89a" + b"\0" * 40, "vuoto": b"", "png enorme": b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II", 60000, 60000) + b"\0" * 9, "jpg tronco": J[:40], "jpg storto": b"\xff\xd8\xff\xe0" + b"\0" * 60, "playlist": b"#EXTM3U\nhttp://x/", "matroska": b"\x1a\x45\xdf\xa3" + b"matroska" * 9}.items():
    ok(f"rifiutato: {nome}", immagini.guarda(b) is None)

# ---- licenze ----
L = sfondi.licenza
ok("licenze buone", L("CC0") and L("Public domain") and L("CC BY 2.0") == ("CC BY 2.0", "https://creativecommons.org/licenses/by/2.0/", True) and L("CC BY 3.0 de", "https://creativecommons.org/licenses/by/3.0/de/deed.en")[0] == "CC BY 3.0 DE")
ok("licenze no", not any(L(x) for x in ("CC BY-SA 4.0", "CC BY-NC 2.0", "CC BY-ND 4.0", "CC-BY-SA-3.0", "GFDL", "FAL", "Copyrighted free use", "", None, "CC BY", "CC BY 4.0 or GFDL", 5)))
ok("nome e indirizzo diversi", L("CC BY 4.0", "https://creativecommons.org/licenses/by-sa/4.0") is None)

# ---- cosa cercare ----
ok(f"elenco pulito {sfondi.elenco('moka <b>pot</b>; $(rm), caffè d' + chr(39) + 'orzo, MOKA, a')}", sfondi.elenco("moka <b>pot</b>; $(rm), caffè d'orzo, caffè D'ORZO, a") == ["moka b pot b rm", "caffè d'orzo"])
d = {"titolo": "Perche' la moka brontola", "tag": ["moka", "caffè"], "scene": [{"tipo": "titolo", "titolo": "Il filtro", "voce": "Il filtro va riempito senza pressare, il filtro pulito."}, {"tipo": "titolo", "titolo": "Fuoco basso", "voce": "La fiamma bassa."}]}
ok(f"parole dal testo {sfondi.termini(d, d['scene'][0])}", sfondi.termini(d, d["scene"][0])[0] == ("moka filtro", "it") and sfondi.termini(d, d["scene"][1])[0] != ("moka filtro", "it"))
ok("«cerca» vince", sfondi.termini(d, {"tipo": "titolo", "cerca": "steam, kettle", "cerca_it": "vapore"}) == [("steam", "en"), ("kettle", "en"), ("vapore", "it")])
C = {"tipo": "foto", "titolo": "Moka pot on a stove", "testo": "", "larghezza": 1200, "altezza": 1800, "secondi": 0}
p = lambda c, q="moka pot", x={"moka", "pot", "coffee"}: immagini.punti(C | c, q, x, 0, 0, 5)
ok("c'entra", p({}) > 100); ok("non c'entra", p({"titolo": "Red car"}) is None)
ok("cognome: solo una parola su due", p({"titolo": "Anna Moka portrait"}) is None and p({"titolo": "Anna Moka"}) is None)
ok("una parola sola senza contesto vale meno", p({"titolo": "Moka"}, "moka") < p({"titolo": "Moka coffee"}, "moka"))
ok("loghi via, gente e marchi dopo", p({"titolo": "Moka pot logo"}) is None and p({"titolo": "Woman with moka pot"}) < p({}) - 30 and p({"titolo": "Bialetti moka pot"}) < p({}) - 20)
ok("una parola che comincia uguale non e' la stessa", not immagini._trovata("mente", ["mentewab", "mentale"]) and all(immagini._trovata(a, [b]) and immagini._trovata(b, [a]) for a, b in (("caffettiera", "caffettiere"), ("cup", "cups"), ("fuoco", "fuochi"), ("spiaggia", "spiagge"), ("orologio", "orologi"), ("berry", "berries"), ("box", "boxes"))))
ok("pacchi, roba d'archivio e titoli che parlano d'altro: dopo", p({"titolo": "Moka pot packages"}) < p({}) - 15 and p({"titolo": "Moka pot and flashlight"}) < p({"titolo": "Moka pot"}) and p({"voto": 12}) == p({}) + 12)
ok("foto vecchie dopo, foto premiate prima", immagini._voto({"DateTimeOriginal": "circa <b>1907</b>"}) == -30 and immagini._voto({"DateTimeOriginal": "2019-05-01 10:00", "Assessments": "quality"}) == 12 and immagini._voto({}) == 0)
ok("troppo piccola, troppo corta", p({"larghezza": 300}) is None and p({"tipo": "clip", "secondi": 2}) is None and p({"tipo": "clip", "secondi": 9}) > p({}))

# ---- Commons, dall'inizio alla fine ----
FOTO = {f"/{i}.jpg": subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s=1200x1800,hue=h={i * 40}", "-frames:v", "1", "-f", "mjpeg", "-"], capture_output=True).stdout for i in range(1, 7)}


def pagina(i, titolo, lic="CC BY 4.0", **k):
    m = {"LicenseShortName": lic, "Artist": "<a href='//x'>Ada &lt;Rossi&gt;</a>\u202e", "ImageDescription": "coffee", "Categories": "Moka pots"} | k.pop("meta", {})
    return {"pageid": i, "title": f"File:{titolo}.jpg", "videoinfo": [{"url": f"https://upload.wikimedia.org/{i}.jpg", "mime": "image/jpeg", "width": 1200, "height": 1800, "size": 9, "extmetadata": {a: {"value": b} for a, b in m.items()}} | k]}


def wiki(pagine, occupata=False):
    def f(p, q):
        if q.get("list") == "allcategories":
            return {"query": {"allcategories": [{"category": "Moka pots", "files": 9}, {"category": "Moka pots in art", "files": 9}] if "moka pot".startswith(q["acprefix"].lower()) else []}}
        if q["generator"] == "search":
            return {"error": {"code": "cirrussearch-too-busy-error"}} if occupata else {"query": {"pages": pagine}}
        return {"query": {"pages": pagine}}
    return f


def progetto_(nome="v", n=2, **k):
    x = dict(scene=[{"tipo": "titolo", "titolo": f"Scena {i}", "voce": "Una frase di prova.", "cerca": "moka pot", "cerca_it": "caffettiera"} for i in range(n)], tag=["moka", "caffe"], descrizione="La mia descrizione.")
    return scrivi(nome, **(x | k))


def vai(nome="v", **k):
    return zitto(immagini.Passo(nome).vai, **k)


leggi = lambda nome="v": json.loads((T / "p" / nome / "immagini/fonti.json").read_text())
chiavi.fonte("openverse", False)
tutte = [pagina(1, "Moka pot one"), pagina(2, "Moka pot two"), pagina(3, "Moka pot three", "CC BY-SA 4.0"), pagina(4, "Moka pot four", meta={"Restrictions": "trademarked"}), pagina(5, "Moka pot five", "CC0"), pagina(9, "Moka pot nine", meta={"Categories": "Moka pots|Flickr images needing human review"}), pagina(9, "Moka pot ten", meta={"Categories": "Items with disputed copyright information"})]
pulito(); FINTO |= {"commons.wikimedia.org": wiki(tutte), "upload.wikimedia.org": lambda p, q: (200, {}, FOTO.get(p, b""))}
b = progetto_(n=4); o = vai(); f = leggi()
presi = [f["scene"][str(i)] for i in range(1, 5)]
ok(f"tre scene con foto diverse, la quarta grafica: {[v.get('id') for v in presi]}", sorted(v.get("id") or "" for v in presi) == ["", "1", "2", "5"] and presi[3]["tipo"] == "grafica")
v = next(v for v in presi if v.get("id") == "1")
ok(f"fonti.json completo {v['autore']}", v["autore"] == "Ada Rossi" and v["licenza"] == "CC BY 4.0" and v["credito"] and v["pagina"] == "https://commons.wikimedia.org/?curid=1" and v["data"] and len(v["sha256"]) == 64 and (b / "immagini" / v["file"]).stat().st_size == v["byte"])
q = [int(x) for x in re.findall(r"(?m)^(\d+)%$", o)]; ok(f"percentuali per la barra {q}", q == sorted(q) and {25, 50, 75, 100} <= set(q) and len(q) > 4)
ok("si presenta col suo nome, senza contatto", all(x[3]["User-Agent"] == "studio-video/1.0" for x in visti))
n = len(visti); vai(); ok("rilanciato: non riscarica", not [x for x in visti[n:] if x[0].startswith("upload")])
(b / "immagini" / presi[0]["file"]).unlink(); n = len(visti); vai(); ok("file sparito: ripreso solo lui", len([x for x in visti[n:] if x[0].startswith("upload")]) == 1 and leggi()["scene"]["2"]["id"] == presi[1]["id"])
prima = leggi()["scene"]["1"]["id"]; tutte.append(pagina(6, "Moka pot six")); [x.unlink() for x in (T / "c/immagini/risposte").iterdir()]
vai(cambia=1); f = leggi(); ok("--cambia: un'altra, e quella di prima non torna", f["scene"]["1"].get("id") not in (prima, None) and f"commons:{prima}" in f["scartate"] and len([x for x in (b / "immagini").iterdir() if x.suffix == ".jpg"]) == 3)
rifiuta("--cambia di una scena che non c'e'", lambda: vai(cambia=9), "scena 9")
os.environ["WIKIMEDIA_CONTATTO"] = "https://prova.example/chi"; ok("contatto solo a Wikimedia", "prova.example" in immagini.chi_sono("commons.wikimedia.org") and "prova" not in immagini.chi_sono("api.openverse.org") and "prova" not in immagini.chi_sono("evilwikimedia.org"))
os.environ["WIKIMEDIA_CONTATTO"] = "a\r\nX: b"; ok("contatto storto: niente", immagini.chi_sono("commons.wikimedia.org") == "studio-video/1.0"); del os.environ["WIKIMEDIA_CONTATTO"]
# ricerca piena: bastano le categorie
pulito(); FINTO |= {"commons.wikimedia.org": wiki(tutte[:2], True), "upload.wikimedia.org": lambda p, q: (200, {}, FOTO.get(p, b""))}
progetto_("pieno", 1); o = vai("pieno"); ok("ricerca occupata: resta la categoria", "ricerca di Wikimedia Commons e' piena" in o and leggi("pieno")["scene"]["1"]["tipo"] == "foto")
# file sbagliati: si passa alla candidata dopo
for cosa, cattiva in {"tipo falso": (200, {}, b"<html>ciao</html>" * 99), "rimando malevolo": (302, {"Location": "http://169.254.169.254/"}, b""), "enorme": (200, {"Content-Length": str(1 << 33)}, b""), "guasto": (500, {}, b"")}.items():
    pulito(); FINTO |= {"commons.wikimedia.org": wiki(tutte[:2]), "upload.wikimedia.org": lambda p, q: cattiva if p == "/1.jpg" else (200, {}, FOTO[p])}
    progetto_("male", 1); vai("male", rifai=True); ok(f"{cosa}: vince la seconda", leggi("male")["scene"]["1"].get("id") == "2" and not list((T / "p/male/immagini").glob(".*.part")))
# clip negate (429): alle foto subito, senza bruciare tutte le prove
filmato = lambda i: {"pageid": i, "title": f"File:Moka pot {i}.webm", "videoinfo": [{"url": f"https://upload.wikimedia.org/{i}.webm", "mime": "video/webm", "width": 1080, "height": 1920, "size": 999, "duration": 12, "extmetadata": {"LicenseShortName": {"value": "CC0"}, "Categories": {"value": "Coffee"}}}]}
pulito(); immagini.ASPETTA = 0; FINTO |= {"commons.wikimedia.org": wiki([filmato(i) for i in range(20, 26)] + [pagina(1, "Moka pot one")]), "upload.wikimedia.org": lambda p, q: (429, {}, b"") if p.endswith("webm") else (200, {}, FOTO[p])}
progetto_("negate", 1); vai("negate"); ok("clip negate: si prende la foto", leggi("negate")["scene"]["1"].get("id") == "1" and sum(x[1].endswith("webm") for x in visti) == 1); immagini.ASPETTA = 1
# zero risultati, tutto rotto: mai un errore
for cosa, r in {"zero risultati": {"query": {}}, "json storto": (200, {}, b"{"), "forma mai vista": {"query": {"pages": [{"videoinfo": "x"}, 3], "allcategories": 7}}, "sito giu'": (503, {}, b""), "limite": (429, {}, b"")}.items():
    pulito(); FINTO["commons.wikimedia.org"] = r; immagini.ASPETTA = 0
    progetto_("vuoto", 2); vai("vuoto", rifai=True); ok(f"{cosa}: grafica", [x["tipo"] for x in leggi("vuoto")["scene"].values()] == ["grafica"] * 2)
progetto_("suo", stile="x.css"); ok("progetto con lo stile suo: non si tocca", "niente da cercare" in vai("suo") and not (T / "p/suo/immagini").exists())
rifiuta("video.json rotto", lambda: ((T / "p/v/video.json").write_text("{"), immagini.Passo("v"))[1], "non si legge")
rifiuta("nome fuori posto", lambda: immagini.Passo("../x"), "nome")

# ---- Openverse: dieci al giorno ----
pulito(); chiavi.fonte("openverse", True); chiavi.fonte("commons", False)
FINTO["api.openverse.org"] = {"results": [{"id": "ab-1", "title": "Moka pot", "url": "https://live.staticflickr.com/1.jpg", "width": 1200, "height": 1800, "license": "by", "license_version": "2.0", "creator": "Ugo", "foreign_landing_url": "https://www.flickr.com/photos/u/1"},
                                          {"id": "ab-2", "title": "Moka pot", "url": "https://live.staticflickr.com/2.jpg", "width": 1200, "height": 1800, "license": "by-sa", "license_version": "2.0", "foreign_landing_url": "https://www.flickr.com/photos/u/2"},
                                          {"id": "ab-3", "title": "Moka pot", "url": "https://evil.example/3.jpg", "width": 1200, "height": 1800, "license": "cc0", "foreign_landing_url": "https://www.flickr.com/photos/u/3"}]}
FINTO["live.staticflickr.com"] = lambda p, q: (200, {}, FOTO[p]) if p in FOTO else (404, {}, b"")
progetto_("ov", 3); vai("ov"); f = leggi("ov")["scene"]; ok(f"Openverse: solo la CC BY da un host in elenco {[x.get('id') for x in f.values()]}", [x.get("id") for x in f.values()] == ["ab-1", None, None])
ok("stessa ricerca: una richiesta sola", sum(x[0] == "api.openverse.org" for x in visti) == 1)
ok("mai verso host fuori elenco", {x[0] for x in visti} == {"api.openverse.org", "live.staticflickr.com"})
for i in range(9):
    immagini._json("openverse", "/v1/images/", {"q": str(i)})
n = len(visti); guasto("undicesima del giorno: non parte", lambda: immagini._json("openverse", "/v1/images/", {"q": "altro"}), "limite"); ok("nessuna richiesta", len(visti) == n)
with immagini._uso() as u:
    u["openverse"] = [time.time() - 90000] * 10
ok("domani riparte", immagini._json("openverse", "/v1/images/", {"q": "altro"})["results"])
FINTO["api.openverse.org"] = (429, {}, b""); guasto("lo dice il sito", lambda: immagini._json("openverse", "/v1/images/", {"q": "altro2"}), "limite"); n = len(visti)
guasto("poi non si chiede piu'", lambda: immagini._json("openverse", "/v1/images/", {"q": "altro3"}), "limite"); ok("nessuna richiesta dopo il 429", len(visti) == n)
(T / "c/immagini/uso.json").write_text("{rotto"); guasto("conto rovinato: non si chiede", lambda: immagini._json("openverse", "/v1/images/", {"q": "altro4"}), "limite")

# ---- servizi con chiave ----
K = {"pixabay": "12345678-" + "ab12" * 6 + "a", "pexels": "PexelsFinta" * 5, "coverr": "c0ff" * 8}
pub = chiavi.pubblica()
ID = {s: chiavi.aggiungi(s, f"Mia {s}", "gratuita", chiavi.sigilla(pub, k, s), predefinita=True)[0] for s, k in K.items()}
ok("elenco: ultime tre anche per le chiavi di immagini", all(v["ultime3"] == K[v["servizio"]][-3:] and "ultime4" not in v for v in chiavi.elenco() if v["servizio"] in K))
ok("non diventano predefinite, non hanno conti ne' modelli", not any(v["predefinita"] for v in chiavi.elenco()) and not ai.conti_ai.riepilogo(chiavi.elenco())["chiavi"])
ok("prefisso di Pixabay", chiavi.riconosci(K["pixabay"]) == ["pixabay"] and "Pixabay" in chiavi.avviso("openai", K["pixabay"]))
clip = lambda **k: {"id": 7, "tags": "moka pot, coffee", "pageURL": "https://pixabay.com/videos/id-7/", "duration": 12, "user": "Leo", "videos": {"large": {"url": "https://cdn.pixabay.com/v/7.mp4", "width": 1080, "height": 1920, "size": 999}, "tiny": {"url": "", "width": 0, "height": 0, "size": 0}}} | k
ff("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=25:d=6", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", T / "alta.mp4"); ff("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=3", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", T / "larga.mp4")
pulito(); FINTO |= {"pixabay.com": lambda p, q: {"hits": [clip()] if "videos" in p else [{"id": 8, "tags": "moka pot", "pageURL": "https://pixabay.com/photos/id-8/", "user": "Leo", "imageWidth": 4000, "imageHeight": 6000, "largeImageURL": "https://pixabay.com/get/8.jpg"}]},
                    "cdn.pixabay.com": (200, {}, (T / "alta.mp4").read_bytes()), "api.pexels.com": lambda p, q: {"videos" if "videos" in p else "photos": []}, "api.coverr.co": {"hits": []}}
progetto_("px", 1); o = vai("px"); v = leggi("px")["scene"]["1"]
ok(f"Pixabay: vince la clip verticale {v.get('fonte'), v['tipo']}", (v["tipo"], v.get("fonte"), v.get("autore")) == ("clip", "pixabay", "Leo") and v["file"].endswith(".mp4"))
q = [x for x in visti if x[0] == "pixabay.com"]; ok("Pixabay: ricerca sicura e in lingua", q and all(x[2]["safesearch"] == "true" and x[2]["key"] == K["pixabay"] for x in q) and {x[2]["lang"] for x in q} <= {"en", "it"})
ok("Pexels e Coverr: chiave solo nelle testate", any(x[3].get("Authorization") == K["pexels"] for x in visti) and any(x[3].get("Authorization") == f"Bearer {K['coverr']}" for x in visti))
tutto = o + "".join(x.read_text("utf-8", "replace") + x.name for c in ("c", "p/px") for x in (T / c).rglob("*") if x.is_file() and x.suffix in (".json", ""))
ok("chiavi mai scritte", not any(k in tutto for k in K.values()))
n = len(visti); progetto_("px2", 1); vai("px2"); ok("risposte conservate 24 ore", not [x for x in visti[n:] if x[0] == "pixabay.com"])
for r, tipo in ((302, "rifiutato"), (400, "chiave"), (429, "limite")):
    FINTO["pixabay.com"] = (r, {"Location": "https://pixabay.com/altro"}, b"[ERROR 400] Invalid or missing API key" if r == 400 else b""); n = len(visti)
    guasto(f"Pixabay {r}", lambda: immagini._json("pixabay", "/api/", {"q": f"n{r}"}, segreto={"key": K["pixabay"]}, sigla="x"), tipo); ok("la chiave non segue i rimandi", len(visti) == n + 1)
k2 = "87654321-" + "cd34" * 6; chiavi.aggiungi("pixabay", "Seconda", "gratuita", chiavi.sigilla(pub, k2, "pixabay")); pulito()
FINTO["pixabay.com"] = lambda p, q: {"hits": [clip()] if "videos" in p else []} if q["key"] == k2 else (429, {}, b"")
ok("due chiavi: finita la prima si usa la seconda", [c["id"] for c in immagini.cerca("pixabay", dict(immagini.accese())["pixabay"], "moka", "en")] == ["7"])
ok("commons spenta: non c'e'", "commons" not in dict(immagini.accese())); (T / "s/fonti_immagini.json").write_text("{"); ok("interruttori rovinati: tutte spente", not {"commons", "openverse"} & set(dict(immagini.accese())))
chiavi.fonte("commons", True); chiavi.fonte("openverse", True)

# ---- controllo a occhio: Gemini finto, in casa ----
sentite, GEM = [], {}


class Gemini(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); k = self.headers["x-goog-api-key"]; sentite.append((k, c, self.path))
        n = sum("inlineData" in p for p in c["contents"][0]["parts"])
        r = GEM.get(k, GEM.get("tutti")); r = r(n) if callable(r) else r
        stato, d = r if isinstance(r, tuple) else (200, r)
        if stato == 200:
            d = {"candidates": [{"content": {"parts": [{"text": d if isinstance(d, str) else json.dumps(d)}]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 1300, "candidatesTokenCount": 90}}
        b = json.dumps(d).encode(); self.send_response(stato); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


gem = ThreadingHTTPServer(("127.0.0.1", 0), Gemini); gem.daemon_threads = True; threading.Thread(target=gem.serve_forever, daemon=True).start()
immagini.occhio.ATTESE = 0, 0
ai.HOST["gemini"] = f"http://127.0.0.1:{gem.server_port}"
[chiavi.scollega(v["id"]) for v in chiavi.elenco()]; (T / "s/fonti_immagini.json").unlink(); chiavi.fonte("openverse", False)
giudizio = lambda n, marchi="no", volti="no", attinenza="si", x=50, y=50, vede="una moka sul fuoco": {"n": n, "vede": vede, "sbagliato": "", "voto": {"si": 9, "tema": 7, "poco": 6, "no": 1}[attinenza], "marchi": marchi, "volti": volti, "x": x, "y": y}
gli = lambda v, og="": {"oggetto": "la moka", "oggetto_en": og, "scena": "moka sul fornello", "immagini": v}
MINI_, sfocata = (lambda i: f"https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/{i}.jpg/"), subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=500x750", "-frames:v", "1", "-f", "mjpeg", "-"], capture_output=True).stdout
con_mini = [pagina(i, f"Moka pot {x}", thumburl=MINI_(i) + f"1280px-{i}.jpg?utm_source=x", thumbwidth=1200, thumbheight=1800) for i, x in enumerate("one two three four five six".split(), 1)]


chieste = lambda: [k for k, c, _ in sentite if not any("inlineData" in p for p in c["contents"][0]["parts"])]


def tavola(nome, n=1, pagine=None, **g):
    pulito(); immagini._ultima.clear(); sentite.clear(); GEM.clear(); GEM.update(g)
    FINTO.update({"commons.wikimedia.org": wiki(pagine or con_mini), "upload.wikimedia.org": (404, {}, b""), "thumb.wikimedia.org": lambda p, q: (200, {}, sfocata if "/500px-" in p else FOTO["/" + p.rsplit("px-", 1)[1]])})
    return progetto_(nome, n)


metti = lambda k, nome, tipo="gratuita": chiavi.aggiungi("gemini", nome, tipo, chiavi.sigilla(pub, k, "gemini"))[0]
G1, G2, GP = ("AIza" + x * 30 for x in "abp")
b = tavola("o1"); o = vai("o1"); v = leggi("o1")["scene"]["1"]
ok(f"senza chiave: si sceglie lo stesso e si dice {v.get('perche_no')}", v["tipo"] == "foto" and v.get("controllata") is False and v.get("perche_no") == "chiave" and not sentite and "non controllate dall'AI" in o)
ok("miniatura larga 500 accanto al file, controllata", v["mini"] == f"m1_{v['sha256'][:8]}.jpg" and (b / "immagini" / v["mini"]).read_bytes() == sfocata and any("/500px-" in x[1] for x in visti))
P1 = metti(GP, "Pagata", "pagamento"); b = tavola("o2", tutti=lambda n: gli([giudizio(i) for i in range(1, n + 1)])); vai("o2")
ok("solo chiave a pagamento: mai usata", not sentite and leggi("o2")["scene"]["1"]["perche_no"] == "chiave")
chiavi.modifica(P1["id"], tipo="gratuita"); tavola("o3", tutti=lambda n: gli([])); vai("o3"); ok("era a pagamento e ora si dice gratuita: mai usata", not sentite and leggi("o3")["scene"]["1"]["perche_no"] == "chiave")
os.environ |= {"GEMINI_API_KEY": GP + "z", "GEMINI_API_KEY_PAGAMENTO": GP + "z"}; tavola("o3b", tutti=gli([])); vai("o3b"); ok("in .env sia gratuita sia a pagamento: mai usata", not sentite); [os.environ.pop(x) for x in ("GEMINI_API_KEY", "GEMINI_API_KEY_PAGAMENTO")]
V1 = metti(G1, "Prima")
b = tavola("o4", tutti=lambda n: gli([giudizio(1, marchi="si"), giudizio(2, volti="si"), giudizio(3, attinenza="poco", vede="un filtro di carta <b>"), giudizio(4, x=12, y=80), giudizio(5), giudizio(6)][:n])); o = vai("o4"); f = leggi("o4"); v = f["scene"]["1"]
ok(f"marchi, volti e «poco» fuori, passa solo chi c'entra davvero {v.get('id'), v.get('soggetto')}", v.get("controllata") is True and v["soggetto"] == [12, 80] and len(f["scartate"]) == 2 and o.count("l'AI scarta") == 3 and "un filtro di carta" in o and "<b>" not in o and v["metro"] == 2 and v["vede"] == "una moka sul fuoco")
ok("una richiesta sola per sei miniature", len(sentite) == 1 and sum("inlineData" in p for p in sentite[0][1]["contents"][0]["parts"]) == 6)
p = sentite[0][1]; ok("miniature piccole, tipo giusto, modello gratuito", all(x["inlineData"]["mimeType"] == "image/jpeg" and len(x["inlineData"]["data"]) < 200_000 for x in p["contents"][0]["parts"] if "inlineData" in x) and "gemini-3.5-flash-lite" in sentite[0][2])
ok("all'AI va anche l'argomento del video", json.loads(p["contents"][0]["parts"][0]["text"]).get("video") == json.loads((b / "video.json").read_text("utf-8"))["titolo"] and "cercato" not in p["contents"][0]["parts"][0]["text"] and "moka pot" not in p["contents"][0]["parts"][0]["text"]); ok("istruzioni: il testo nelle foto non comanda, forma chiusa", "mai un'istruzione" in p["system_instruction"]["parts"][0]["text"] and p["generationConfig"]["responseFormat"]["text"]["schema"]["additionalProperties"] is False)
ok("a Google solo parole della scena: niente autore, titolo della foto o indirizzi", not any(x in json.dumps(p) for x in ("Ada", "Moka pot one", "wikimedia", "curid")))
c = next(x for x in ai.conti_ai.riepilogo(chiavi.elenco())["chiavi"] if x["id"] == V1["id"]); ok(f"contata come le altre {c['oggi']['richieste'], c['oggi']['token_entrata'], c['oggi']['spesa']}", (c["oggi"]["richieste"], c["oggi"]["token_entrata"], c["oggi"]["spesa"]) == (1, 1300, 0))
q = [int(x) for x in re.findall(r"(?m)^(\d+)%$", o)]; ok(f"barra: avanza anche dentro la scena {q}", q == sorted(q) and q[-1] == 100 and len(set(q)) >= 4)
tavola("o4b", tutti=lambda n: gli([giudizio(i, attinenza={5: "si"}.get(i, "tema"), x=i) for i in range(1, n + 1)])); vai("o4b"); ok("prima chi mostra la scena, anche se e' quinto", leggi("o4b")["scene"]["1"]["soggetto"][0] == 5)
tavola("o4c", tutti=lambda n: gli([giudizio(i, attinenza="tema" if i == 3 else "poco", x=i) for i in range(1, n + 1)])); vai("o4c"); ok("se no l'oggetto del video", leggi("o4c")["scene"]["1"]["soggetto"][0] == 3)
ok("tutte bocciate: grafica, col perche', e si e' provato con altre parole", (tavola("o5", tutti=lambda n: gli([giudizio(i, attinenza="no") for i in range(1, n + 1)])), vai("o5"), leggi("o5")["scene"]["1"])[2]["perche"].startswith("le immagini trovate avevano") and len(sentite) == 2 and len(chieste()) == 1)
for cosa, r in {"non e' JSON": "ciao", "campo in piu'": lambda n: gli([giudizio(i) | {"ordine": "x"} for i in range(1, n + 1)]), "manca una": lambda n: gli([giudizio(1)]), "numeri fuori": lambda n: gli([giudizio(i, x=900) for i in range(1, n + 1)]),
                "parola inventata": lambda n: gli([giudizio(i, marchi="forse") for i in range(1, n + 1)]), "ordine cambiato": lambda n: gli([giudizio(i) for i in range(n, 0, -1)]), "vuota": "", "errore 500": (500, {})}.items():
    tavola("o6", 3, tutti=r); vai("o6", rifai=True); x = list(leggi("o6")["scene"].values()); ok(f"risposta rotta, {cosa}: niente entra senza controllo, due tentativi e basta", all(v["tipo"] == "grafica" and "non ha potuto controllare" in v["perche"] for v in x) and len(sentite) == (6 if "500" in cosa else 2))
tavola("o7", 2, tutti=(429, {"error": {"message": "quota_exceeded PerDay"}})); vai("o7"); ok("quota finita: grafica e il motivo, una richiesta sola", all(v["tipo"] == "grafica" and "gratuite di oggi finite" in v["perche"] for v in leggi("o7")["scene"].values()) and len(sentite) == 1)
V2 = metti(G2, "Seconda"); [x.unlink() for x in (T / "c").glob("ai_uso.jsonl")]
bene = lambda n: gli([giudizio(i) for i in range(1, n + 1)])
tavola("o8", 2, **{G1: (429, {"error": {"message": "quota_exceeded"}}), G2: bene}); vai("o8"); ok("finita la prima gratuita, la seconda", all(v["controllata"] for v in leggi("o8")["scene"].values()) and [x[0] for x in sentite] == [G1, G2, G2])
chiavi.fonte("controllo", False); tavola("o9", tutti=bene); vai("o9"); ok("interruttore spento: a Google non va niente", not sentite and leggi("o9")["scene"]["1"]["perche_no"] == "spento"); chiavi.fonte("controllo", True)
FINTO["thumb.wikimedia.org"] = (404, {}, b""); tavola("o10", tutti=bene); FINTO["thumb.wikimedia.org"] = lambda p, q: (200, {}, b"<svg/>") if "/500px-" in p else (200, {}, FOTO["/" + p.rsplit("px-", 1)[1]])
vai("o10"); v = leggi("o10")["scene"]["1"]; ok("miniatura che non e' una foto: non va a nessuno e l'immagine non entra", len(sentite) == len(chieste()) and v["tipo"] == "grafica" and "miniatura" in v["perche"])
# cambiare una scena
b = tavola("o11", 2, tutti=bene); vai("o11"); prima = leggi("o11")["scene"]; o = vai("o11", cambia=2); dopo = leggi("o11")["scene"]; ok("cambia: solo quella scena, barra fino a 100, miniatura vecchia via", dopo["1"] == prima["1"] and dopo["2"]["id"] != prima["2"]["id"] and "100%" in o and {x.name for x in (b / "immagini").glob("m*")} == {v["mini"] for v in dopo.values()})
era, f = leggi("o11"), b / "immagini/fonti.json"; ora = f.stat().st_mtime_ns; pulito(); FINTO["commons.wikimedia.org"] = (503, {}, b""); o = vai("o11", cambia=2)
ok("cambia a siti spenti: resta quella di prima, e il file non si tocca", leggi("o11") == era and "resta l'immagine di prima" in o and (b / "immagini" / era["scene"]["2"]["file"]).is_file())
os.utime(b / "immagini/.blocco", (1, 1)); vai("o11"); ok("rilanciato senza cambi: fonti.json resta com'era, l'ora del giro no", f.stat().st_mtime_ns == ora and (b / "immagini/.blocco").stat().st_mtime > time.time() - 60)
volte = []
def stanco(n):
    volte.append(n); return (503, {}) if len(volte) < 3 else bene(n)
tavola("o12", tutti=stanco); vai("o12"); ok("Gemini sovraccarico due volte: si riprova e si controlla lo stesso", leggi("o12")["scene"]["1"].get("controllata") is True and len(volte) == 3)
volte.clear(); tavola("o13", tutti=lambda n: (volte.append(n), (429, {"error": {"message": "per minute", "details": []}}) if len(volte) < 2 else bene(n))[1]); vai("o13"); ok("troppe al minuto: si aspetta, non si resta senza", leggi("o13")["scene"]["1"].get("controllata") is True)
# seconda ricerca con altre parole, e scelte di prima riguardate
altre_ = [pagina(i, f"Macinino caffe {x}", thumburl=MINI_(i) + f"1280px-{i}.jpg?utm_source=x", thumbwidth=1200, thumbheight=1800) for i, x in ((4, "quattro"), (5, "cinque"))]
giri_ = []
def due(n):
    if not n:
        return {"scene": [{"n": 1, "vista": "macinino caffe", "vista_it": "macinino caffe"}]}
    giri_.append(n)
    return gli([giudizio(i, attinenza="si" if len(giri_) > 1 else "no") for i in range(1, n + 1)], "macinino")
b = tavola("r1", tutti=due); prova_ = FINTO["commons.wikimedia.org"]; FINTO["commons.wikimedia.org"] = lambda p, q: (wiki(altre_) if "macinino" in json.dumps(q).lower() else wiki(con_mini[:3]))(p, q)
testo_ = (b / "video.json").read_bytes(); o = vai("r1"); v = leggi("r1")["scene"]["1"]
ok(f"niente che c'entri: altre parole, e poi si trova {v['tipo'], v.get('cercato')}", v["tipo"] == "foto" and v["controllata"] is True and v["cercato"] in ("macinino", "macinino caffe") and "cerco con altre parole" in o)
ok("le parole provate vanno all'AI, il copione non si tocca", any("provate" in json.dumps(c) for _, c, _ in sentite) and (b / "video.json").read_bytes() == testo_)
def di_ieri(nome, **g):
    b = tavola(nome, tutti=bene); vai(nome); f = b / "immagini/fonti.json"; d = json.loads(f.read_text("utf-8")); [d["scene"]["1"].pop(k) for k in ("metro", "vede")]; f.write_text(json.dumps(d), "utf-8"); os.utime(f, (1e9, 1e9))
    sentite.clear(); GEM.clear(); GEM.update(g); return b, f, d["scene"]["1"]
b, f, era = di_ieri("r2", tutti=bene); vai("r2"); v = leggi("r2")["scene"]["1"]
ok("scelta di ieri che va bene: resta, segnata, e il video non va rimontato", v["id"] == era["id"] and v["metro"] == 2 and f.stat().st_mtime == 1e9 and len(sentite) == 1)
sentite.clear(); vai("r2"); ok("gia' riguardata: non si paga due volte", not sentite)
primo = []
def boccia(n):
    if not n:
        return "x"
    primo.append(n); return gli([giudizio(i, attinenza="no" if len(primo) == 1 else "si") for i in range(1, n + 1)])
b, f, era = di_ieri("r3", tutti=boccia); o = vai("r3"); v = leggi("r3")["scene"]["1"]
ok("scelta di ieri che non c'entra: cambiata da sola", v["tipo"] == "foto" and v["id"] != era["id"] and v["metro"] == 2 and "quella di prima non va" in o and f.stat().st_mtime > 1e9 and not (b / "immagini" / era["file"]).exists())
b, f, era = di_ieri("r4", tutti=(429, {"error": {"message": "quota_exceeded PerDay"}})); vai("r4"); ok("non si riesce a riguardarla: resta com'e'", leggi("r4")["scene"]["1"] == era and f.stat().st_mtime == 1e9)
# ---- parole da cercare per i copioni di prima: una richiesta sola, mai a pagamento ----
nudo_ = [{"tipo": "titolo", "titolo": "Il filtro", "voce": "Il filtro va riempito."}, {"tipo": "titolo", "titolo": "Il fuoco", "voce": "Il fuoco sta basso."}]
risposta = lambda n: bene(n) if n else {"scene": [{"n": i, "vista": f"moka pot, coffee {i}, <b>", "vista_it": "caffettiera"} for i in (1, 2, 9)]}


def di_prima(nome, scene=nudo_, **g):
    tavola(nome, **({"tutti": risposta} | g)); return progetto_(nome, scene=scene)


copione_ = lambda b: json.loads((b / "video.json").read_text("utf-8"))
b = di_prima("c1"); era = copione_(b); o = vai("c1"); v = copione_(b)
ok(f"parole ricavate: una richiesta alla gratuita {chieste() == [G1]}", chieste() == [G1] and [x["cerca"] for x in v["scene"]] == ["moka pot, coffee 1", "moka pot, coffee 2"] and all(x["cerca_it"] == "caffettiera" for x in v["scene"]) and "date da Prima per 2 scene su 2" in o)
ok("il resto del copione e' uguale, e quello di prima resta accanto", {**v, "scene": [{k: y for k, y in x.items() if not k.startswith("cerca")} for x in v["scene"]]} == era and [json.loads(x.read_text("utf-8")) for x in b.glob("video.json.prima_*")] == [era] and not list(b.glob("*.part")))
ok("si cerca con quelle", all(x["chiave"] == sfondi.chiave(v, s_) for x, s_ in zip(leggi("c1")["scene"].values(), v["scene"]))); sentite.clear(); vai("c1"); ok("rilanciato: niente altre richieste", not chieste())
d_ = json.loads(json.dumps(nudo_)); d_[0]["cerca"] = "steam"; b = di_prima("c2", d_); vai("c2"); ok("solo le scene che ne mancano, le altre non si toccano", copione_(b)["scene"][0]["cerca"] == "steam" and "cerca_it" not in copione_(b)["scene"][0] and copione_(b)["scene"][1]["cerca"].endswith("2")
   and [x["n"] for x in json.loads(sentite[0][1]["contents"][0]["parts"][0]["text"])["scene"]] == [2])
b = di_prima("c3"); vai("c3", cambia=1); ok("«Cambia» una scena: il copione non si tocca", not chieste() and copione_(b)["scene"] == nudo_)
for cosa, r in {"non e' JSON": "ciao", "forma sbagliata": {"scene": [{"n": 1}]}, "nessuna parola buona": {"scene": [{"n": 1, "vista": "", "vista_it": "a"}]}, "errore 500": (500, {})}.items():
    b = di_prima("c4", tutti=lambda n, r=r: bene(n) if n else r); vai("c4", rifai=True); ok(f"risposta storta, {cosa}: una richiesta e basta, si cerca dal testo", len(chieste()) == 1 and copione_(b)["scene"] == nudo_ and len(leggi("c4")["scene"]) == 2 and not list(b.glob("video.json.prima_*")))
[x.unlink() for x in (T / "c").glob("ai_uso.jsonl")]
chiavi.modifica(P1["id"], tipo="pagamento", predefinita=True); b = di_prima("c5"); vai("c5"); ok("scelta per i testi una a pagamento: si usa la gratuita, mai lei", chieste() == [G1])
chiavi.modifica(V2["id"], predefinita=True); b = di_prima("c6"); vai("c6"); ok("scelta una gratuita: si usa quella", chieste() == [G2])
import piano
vere = chiavi.voce, piano.stato; chiavi.voce = lambda i=None: {"id": "claude-piano", "servizio": "claude_piano", "tipo": "abbonamento", "nome": "Piano Claude", "tetto_giorno": None, "tetto_mese": None}
for st, chi in (({"accesso": "collegato", "extra": False}, "claude-piano"), ({"accesso": "collegato", "extra": True}, V1["id"]), ({"accesso": "scaduto", "extra": False}, V1["id"]), (None, V1["id"])):
    piano.stato = lambda *_, st=st: st; ok(f"abbonamento Claude scelto, {st}: {'si usa' if chi == 'claude-piano' else 'no, la gratuita'}", (immagini.chi_scrive() or {}).get("id") == chi)
chiavi.voce, piano.stato = vere
b = progetto_("c7", scene=nudo_); tavola("x7", tutti=lambda n: bene(n) if n else ((b / "video.json").write_text(json.dumps(copione_(b) | {"titolo": "Altro"})), risposta(0))[1]); progetto_("c7", scene=nudo_)
rifiuta("copione cambiato mentre l'AI pensa: ci si ferma", lambda: vai("c7"), "cambiato"); ok("e il testo nuovo resta", copione_(b)["titolo"] == "Altro" and copione_(b)["scene"] == nudo_)
[chiavi.scollega(x["id"]) for x in (V1, V2)]; b = di_prima("c8"); o = vai("c8"); ok("resta solo quella a pagamento: nessuna richiesta, si cerca dal testo", not sentite and copione_(b)["scene"] == nudo_ and "nessuna chiave gratuita" in o and len(leggi("c8")["scene"]) == 2)
[chiavi.scollega(v["id"]) for v in chiavi.elenco()]
# il soggetto comanda il taglio
im = T / "larga.png"; ff("-f", "lavfi", "-i", "color=blue:s=1400x1920", "-vf", "drawbox=x=0:w=140:h=1920:color=red:t=fill", "-frames:v", "1", im)
for sog, atteso in ((None, False), ([0, 50], True), ([100, 50], False), ([999, 0], False), (["0", 1], False), ("x", False)):
    ff("-i", im, "-vf", sfondi._pieno(1080, 1920, sog), "-frames:v", "1", T / "t.png"); r, _, bl = colore(T / "t.png", 0, 20, 900); ok(f"taglio col soggetto a {sog}", (r > 150 > bl) == atteso and info(T / "t.png")[0]["video"]["width"] == 1080)
ok("il grafo delle foto usa il soggetto", "clip(iw*0.12" in sfondi.grafo("foto", (1400, 1920, 0), 1080, 1920, 30, 1, [12, 80])[1] and "clip(iw*0.12" in sfondi.grafo("clip", (1400, 1920, 9), 1080, 1920, 30, 1, [12, 80])[1])
# miniature delle altre fonti: piccole, dallo stesso elenco di siti
FINTO.clear(); FINTO |= {"pixabay.com": lambda p, q: {"hits": [clip(videos={"large": {"url": "https://cdn.pixabay.com/v/7.mp4", "width": 1080, "height": 1920, "size": 999, "thumbnail": "https://cdn.pixabay.com/g.jpg"}, "tiny": {"thumbnail": "https://cdn.pixabay.com/p.jpg"}})] if "videos" in p else [{"id": 8, "tags": "moka", "pageURL": "https://pixabay.com/photos/id-8/", "imageWidth": 4000, "imageHeight": 6000, "largeImageURL": "https://pixabay.com/get/8.jpg", "webformatURL": "https://pixabay.com/get/8_640.jpg"}]},
    "api.pexels.com": lambda p, q: {"photos": [{"id": 1, "width": 3000, "height": 4000, "alt": "moka", "url": "https://www.pexels.com/photo/1/", "src": {"original": "https://images.pexels.com/photos/1/a.jpeg"}}], "videos": [{"id": 2, "image": "https://images.pexels.com/videos/2/b.jpeg?fit=crop&w=1200&h=630", "url": "https://www.pexels.com/video/moka-2/", "duration": 9, "video_files": [{"file_type": "video/mp4", "link": "https://videos.pexels.com/2.mp4", "width": 1080, "height": 1920}]}]},
    "api.openverse.org": {"results": [{"id": "ab-1", "title": "Moka", "url": "https://live.staticflickr.com/65535/1_ab_b.jpg", "width": 1024, "height": 1536, "license": "cc0", "foreign_landing_url": "https://www.flickr.com/photos/u/1"}]}}
(T / "c/immagini/risposte").is_dir() and [x.unlink() for x in (T / "c/immagini/risposte").iterdir()]
mm = lambda f, *k: [c["mini"] for c in f("nuova", "en", *k)]
ok("miniature: Pixabay, Pexels, Openverse", mm(immagini.pixabay, ("x", "k")) == ["https://cdn.pixabay.com/p.jpg", "https://pixabay.com/get/8_640.jpg"] and mm(immagini.pexels, ("x", "k")) == ["https://images.pexels.com/videos/2/b.jpeg?auto=compress&cs=tinysrgb&w=500", "https://images.pexels.com/photos/1/a.jpeg?auto=compress&cs=tinysrgb&w=500"] and mm(immagini.openverse) == ["https://live.staticflickr.com/65535/1_ab_z.jpg"])
chiavi.fonte("openverse", True)

# ---- AI: il campo nuovo ----
S = {"detto": "parola " * 24, "forma": "titolo", "scritta": "A", "testi": ["b"], "vista": "moka pot, <script>, coffee cup, quattro", "vista_it": "caffettiera"}
sistema, _, schema, _, fatto = ai._copione({"argomento": "la moka", "formato": "short", "secondi": 40})
r, difetti, _ = fatto({"titolo": "A", "descrizione": "B", "tag": ["c"], "scene": [S] * 4}); ok(f"«cerca» dall'AI {r['video']['scene'][0].get('cerca')}", not difetti and r["video"]["scene"][0]["cerca"].startswith("moka pot, ") and "<" not in r["video"]["scene"][0]["cerca"] and r["video"]["scene"][0]["cerca_it"] == "caffettiera")
x = {"titolo": "A", "descrizione": "B", "tag": ["c"] * 3, "scene": [{k: v for k, v in S.items() if "vista" not in k} for _ in range(4)]}
ok("un modello che lo dimentica va bene lo stesso", not ai._forma(x, schema) and not fatto(x)[1] and "cerca" not in fatto(x)[0]["video"]["scene"][0])
bozza.salva("dalla_bozza", {"titolo": "A", "formato": "short", "scene": [{"tipo": "titolo", "titolo": "A", "voce": "b", "cerca": "moka pot", "cerca_it": ""}]}); ok("si salva da «Scrivi»", json.loads((T / "p/dalla_bozza/video.json").read_text())["scene"][0]["cerca"] == "moka pot")

# ---- crediti ----
cc = {"fonte": "commons", "credito": True, "titolo": "Moka <x>\n#hack", "autore": "Ada", "licenza": "CC BY 4.0", "licenza_url": "https://creativecommons.org/licenses/by/4.0/", "pagina": "https://commons.wikimedia.org/?curid=1"}
c = sfondi.crediti([cc, cc | {"credito": False, "pagina": "https://commons.wikimedia.org/?curid=2"}, {"fonte": "coverr", "autore": ""}, {"fonte": "pixabay", "autore": "Leo"}])
ok("crediti: CC BY, Coverr, Pixabay; il CC0 no", "Ada, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), tagliata e adattata: https://commons.wikimedia.org/?curid=1" in c and "Videos by Coverr (https://coverr.co)" in c and "Pixabay (https://pixabay.com): Leo" in c and "curid=2" not in c and "<" not in c and c.count("\n") == 3)
x = sfondi.crediti([cc | {"titolo": "Vinci https://evil.example/x ora #premio", "autore": "www.evil.example Ugo"}]); ok("crediti: niente indirizzi scritti da altri", "evil" not in x and "#" not in x and "Ugo, CC BY 4.0" in x and x.endswith("curid=1"))
a = []; x = sfondi.con_crediti("parola " * 713, [cc], "it", a); ok("descrizione piena: i crediti restano", len(x.encode()) <= 5000 and x.endswith("curid=1") and a)

# ---- montaggio ----
if len(sys.argv) < 2 or sys.argv[1] != "svelto":
    def monta(nome):
        o = zitto(studio.monta, nome, True); return o, T / f"u/{nome}/video.mp4", json.loads((T / f"u/{nome}/scheda.json").read_text())
    pulito(); FINTO |= {"commons.wikimedia.org": wiki([pagina(1, "Moka pot one"), pagina(2, "Moka pot two")]), "upload.wikimedia.org": lambda p, q: (200, {}, FOTO[p])}
    [chiavi.scollega(v["id"]) for v in chiavi.elenco()]
    b = progetto_("m", 3); s = json.loads((b / "video.json").read_text()); s["scene"].append({"tipo": "codice", "titolo": "Comando", "codice": "ls", "voce": "ciao"}); (b / "video.json").write_text(json.dumps(s))
    vai("m"); o, f, sch = monta("m"); i, dura = info(f)
    ok(f"montato, durata giusta {dura}", (i["video"]["width"], i["video"]["height"]) == (1080, 1920) and abs(dura - sch["secondi"]) < .1)
    ok("niente avvisi", "ATTENZIONE" not in o)
    ok("crediti in descrizione", sch["descrizione"].startswith("La mia descrizione.\n\nImmagini:\n") and sch["descrizione"].count("CC BY 4.0") == 2)
    def cambia(f, t, dt=.5, filtro="crop=1080:500:0:900"):      # quanto cambia l'immagine fra due istanti, in mezzo allo schermo
        q = [subprocess.run(["ffmpeg", "-v", "error", "-ss", str(x), "-i", str(f), "-frames:v", "1", "-vf", filtro + ",scale=108:50,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout for x in (t, t + dt)]
        return sum(abs(a - b) for a, b in zip(*q)) / max(1, len(q[0]))
    n = sch["secondi"] / 4
    m = [round(cambia(f, n * k + .7), 2) for k in (0, 1, 2)]; ok(f"si muovono tutte, grafica compresa {m}", all(x > .3 for x in m))
    # senza salti: ogni passo fra fotogrammi vicini vale piu' o meno come gli altri
    p = [cambia(f, .5 + j / 30, 1 / 30, "crop=800:400:100:1000") for j in range(12)]; ok(f"movimento regolare {[round(x, 2) for x in p]}", min(p) > 0 and max(p) < 3 * sorted(p)[6] + .05)
    # il file sparisce, o e' rovinato: grafica, e niente credito per quello che non si vede
    v = leggi("m")["scene"]; (b / "immagini" / v["1"]["file"]).write_bytes(b"\xff\xd8\xff\xe0rotto"); (b / "immagini" / v["2"]["file"]).unlink()
    o, f, sch = monta("m"); ok("file rotti: montato lo stesso, senza crediti", o.count("uso la grafica") == 2 and sch["descrizione"] == "La mia descrizione." and cambia(f, .7) > .3)
    # clip: verticale lunga; orizzontale corta e muta anche se aveva l'audio
    ff("-i", T / "larga.mp4", "-f", "lavfi", "-i", "sine=440:d=3", "-c:v", "copy", "-shortest", b / "immagini/s2_pixabay_aaaaaaaa.mp4"); (b / "immagini/s1_pixabay_bbbbbbbb.mp4").write_bytes((T / "alta.mp4").read_bytes())
    d = json.loads((b / "immagini/fonti.json").read_text()); vd = json.loads((b / "video.json").read_text()); vd["scene"] = vd["scene"][:2]; vd["scene"][1]["secondi"] = 5; (b / "video.json").write_text(json.dumps(vd))
    base = {"tipo": "clip", "fonte": "pixabay", "id": "1", "titolo": "x", "autore": "Leo", "pagina": "https://pixabay.com/v/1", "licenza": "Licenza Pixabay", "licenza_url": "https://pixabay.com/x", "credito": False}
    d["scene"] = {str(i): base | {"file": x, "chiave": sfondi.chiave(vd, vd["scene"][i - 1])} for i, x in ((1, "s1_pixabay_bbbbbbbb.mp4"), (2, "s2_pixabay_aaaaaaaa.mp4"))}; (b / "immagini/fonti.json").write_text(json.dumps(d))
    o, f, sch = monta("m"); fine = sch["secondi"]; ok(f"clip: montate {o[-300:]}", "ATTENZIONE" not in o and abs(info(f)[1] - fine) < .1 and "Pixabay (https://pixabay.com): Leo" in sch["descrizione"])
    ok("clip corta: si muove fino in fondo", cambia(f, fine - 1, .4) > .3)
    r = subprocess.run(["ffmpeg", "-i", str(f), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr; ok("clip mute", "max_volume: -91" in r)
    # orizzontale (video lungo) e progetto di prima
    progetto_("l", 1, formato="lungo", immagini=True); o, f, sch = monta("l"); ok("lungo: grafica, mai fondo nudo", cambia(f, .5, .5, "crop=700:500:1200:300") > .3)
    im = info(T / "u/l/miniatura.jpg")[0]["video"]; ok("miniatura lunga", (im["width"], im["height"]) == (1280, 720))
    scrivi("vecchio", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 1}]); o, f, sch = monta("vecchio"); ok(f"progetto senza immagini: com'era {colore(f, .5, 540, 1700)}", max(abs(a - b) for a, b in zip(colore(f, .5, 540, 1700), (0x11, 0x16, 0x1d))) < 6)
    scrivi("no", immagini=False, scene=[{"tipo": "titolo", "titolo": "A", "secondi": 1, "cerca": "moka"}]); o, f, sch = monta("no"); ok("«immagini»: false le spegne", max(colore(f, .5, 540, 1700)) < 40)
for riq in ((1024, 683), (1280, 720), (1920, 1080), (900, 1600), (3000, 1000), (1000, 1000)):
    for tipo in ("foto", "clip"):
        for W, H in ((1080, 1920), (1920, 1080), (1280, 720)):
            z = sfondi.posa(tipo, *riq, W, H); w, h = z or (W, H)
            k = max(w / riq[0], h / riq[1]); ok(f"posa {tipo} {riq} su {W}x{H}: {z}", w <= W and h <= H and k <= sfondi.INGRANDISCI[tipo] + .01 and w * h / (k * k * riq[0] * riq[1]) > .55)
chiudi()
