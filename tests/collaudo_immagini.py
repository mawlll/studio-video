"""Collaudo di app/immagini.py e sfondi.py: siti finti in casa, nessuna rete. Con «montaggio» anche i video di prova.
docker compose run --rm --entrypoint python studio ../tests/collaudo_immagini.py"""
import base64, contextlib, http.client, io, json, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time, zlib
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
immagini.PAUSA, immagini.ATTESE, immagini.ASPETTA, immagini.CALMA, immagini.SUBITO = 0, (0, 0), 1, (0, 0), 0
visti, FINTO, corpi = [], {}, []                          # (host, strada, parametri, testate); host -> cosa risponde; corpi dei POST


def png(w, h, tinta=0):
    r = b"".join(b"\0" + bytes((tinta, 90, 200)) * w for _ in range(h))
    p = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + p(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + p(b"IDAT", zlib.compress(r, 1)) + p(b"IEND", b"")


class Sito(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        self.rfile_ = self.rfile.read(int(self.headers["Content-Length"]))
        self.do_GET()

    def do_GET(self):
        h, u = self.headers["Host"].split(":")[0], urlsplit(self.path)
        visti.append((h, u.path, {k: v[0] for k, v in parse_qs(u.query).items()}, dict(self.headers)))
        if self.command == "POST":
            corpi.append(json.loads(self.rfile_))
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
NUOVE = ("met", "cleveland", "aic", "nasa")               # gli archivi nuovi: provati in fondo, qui spenti perche' le attese sulle richieste restino quelle
chiavi.fonte("openverse", False); [chiavi.fonte(x, False) for x in NUOVE]
tutte = [pagina(1, "Moka pot one"), pagina(2, "Moka pot two"), pagina(3, "Moka pot three", "CC BY-SA 4.0"), pagina(4, "Moka pot four", meta={"Restrictions": "trademarked"}), pagina(5, "Moka pot five", "CC0"), pagina(9, "Moka pot nine", meta={"Categories": "Moka pots|Flickr images needing human review"}), pagina(9, "Moka pot ten", meta={"Categories": "Items with disputed copyright information"})]
pulito(); FINTO |= {"commons.wikimedia.org": wiki(tutte), "upload.wikimedia.org": lambda p, q: (200, {}, FOTO.get(p, b""))}
b = progetto_(n=4); o = vai(); f = leggi()
presi = [f["scene"][str(i)] for i in range(1, 5)]
ok(f"tre scene con foto diverse, la quarta riprende quella piu' lontana e si dice: {[v.get('id') for v in presi]}", sorted(v["id"] for v in presi[:3]) == ["1", "2", "5"] and presi[3]["file"] in (presi[0]["file"], presi[1]["file"]) and presi[3]["ripetuta"] in (1, 2) and presi[3]["variante"] == 1 and not any("ripetuta" in v for v in presi[:3]) and "Uso di nuovo" in o)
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
progetto_("ov", 3); vai("ov"); f = leggi("ov")["scene"]; ok(f"Openverse: solo la CC BY da un host in elenco {[x.get('id') for x in f.values()]}", {x.get("id") for x in f.values()} == {"ab-1"} and [bool(x.get("ripetuta")) for x in f.values()] == [False, True, True])
ok("stessa ricerca: una richiesta sola, piu' una per il tema del video", sum(x[0] == "api.openverse.org" for x in visti) == 2)
ok("mai verso host fuori elenco", {x[0] for x in visti} == {"api.openverse.org", "live.staticflickr.com"})
for i in range(8):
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
[chiavi.scollega(v["id"]) for v in chiavi.elenco()]; (T / "s/fonti_immagini.json").unlink(); chiavi.fonte("openverse", False); [chiavi.fonte(x, False) for x in NUOVE]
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
    tavola("o6", 3, tutti=r); vai("o6", rifai=True); x = list(leggi("o6")["scene"].values()); ok(f"risposta rotta, {cosa}: niente entra senza controllo, e si smette presto ({len(sentite)} richieste)", all(v["tipo"] == "grafica" and "non ha potuto controllare" in v["perche"] for v in x) and len(sentite) <= (45 if "500" in cosa else 21))
tavola("o7", 2, tutti=(429, {"error": {"message": "quota_exceeded PerDay"}})); vai("o7"); ok("quota finita: grafica e il motivo, una richiesta sola", all(v["tipo"] == "grafica" and "gratuite di oggi finite" in v["perche"] for v in leggi("o7")["scene"].values()) and len(sentite) == 1)
V2 = metti(G2, "Seconda"); [x.unlink() for x in (T / "c").glob("ai_uso.jsonl")]
bene = lambda n: gli([giudizio(i) for i in range(1, n + 1)])
tavola("o8", 2, **{G1: (429, {"error": {"message": "quota_exceeded"}}), G2: bene}); vai("o8"); ok("finita la prima gratuita, la seconda", all(v["controllata"] for v in leggi("o8")["scene"].values()) and [x[0] for x in sentite] == [G1, G2, G2])
chiavi.fonte("controllo", False); tavola("o9", tutti=bene); vai("o9"); ok("interruttore spento: a Google non va niente", not sentite and leggi("o9")["scene"]["1"]["perche_no"] == "spento"); chiavi.fonte("controllo", True)
FINTO["thumb.wikimedia.org"] = (404, {}, b""); tavola("o10", tutti=bene); FINTO["thumb.wikimedia.org"] = lambda p, q: (200, {}, b"<svg/>") if "/500px-" in p else (200, {}, FOTO["/" + p.rsplit("px-", 1)[1]])
vai("o10"); v = leggi("o10")["scene"]["1"]; ok("miniatura che non e' una foto: a Google va il file intero, che e' piccolo, e l'immagine entra guardata", v["tipo"] == "foto" and v["controllata"] is True and v["mini"].startswith("m1_") and len(sentite) == 1 and not any(b"svg" in ai.base64.b64decode(p["inlineData"]["data"]) for p in sentite[0][1]["contents"][0]["parts"] if "inlineData" in p) if hasattr(ai, "base64") else v["tipo"] == "foto" and v["controllata"] is True and len(sentite) == 1)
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
# ---- nessuna scena vuota: un gradino per volta ----
U_ = "https://upload.wikimedia.org/wikipedia/commons/"
ok("miniatura di una foto larga fino a 1920 (la causa di «Le posate del dolce»): dall'indirizzo del file", immagini._ridotta(U_ + "3/3f/John_Smart_spoon.jpg?utm_source=x", 1920) == U_ + "thumb/3/3f/John_Smart_spoon.jpg/500px-John_Smart_spoon.jpg"
   and immagini._ridotta(U_ + "3/3f/a.png", 480) == U_ + "3/3f/a.png" and immagini._ridotta(U_ + "3/3f/" + "%C3%A8" * 90 + ".jpg", 1900).endswith("/500px-thumbnail.jpg")
   and not any(immagini._ridotta(x, 1900) for x in (None, 5, "https://evil.example/wikipedia/commons/3/3f/a.jpg", U_ + "3/3f/a.svg", U_ + "../3/3f/a.jpg", U_ + "3/3f/a/b.jpg")))
def larga(i, titolo, **k):                               # come risponde Commons: la miniatura e' il file stesso
    p = pagina(i, titolo, **k); p["videoinfo"][0] |= {"url": U_ + f"a/ab/{i}.jpg", "thumburl": U_ + f"a/ab/{i}.jpg"}; return p
def su_wiki(p, q):
    return (200, {}, sfocata) if "/thumb/" in p else (200, {}, FOTO["/" + p.rsplit("/", 1)[1]])
tavola("t1", tutti=bene, pagine=[larga(1, "Moka pot one")]); FINTO["upload.wikimedia.org"] = su_wiki; vai("t1"); v = leggi("t1")["scene"]["1"]
ok("tavola apparecchiata: la candidata senza misura nel nome adesso si guarda ed entra", v["tipo"] == "foto" and v["controllata"] is True and any("/thumb/a/ab/1.jpg/500px-1.jpg" in x[1] for x in visti))
# il motivo dice la verita': bocciate, non «senza miniatura»
tavola("t2", tutti=lambda n: gli([giudizio(i, attinenza="no") for i in range(1, n + 1)]), pagine=con_mini[:2] + [pagina(5, "Moka pot five", thumburl="https://upload.wikimedia.org/rotta.jpg")])
FINTO["upload.wikimedia.org"] = (404, {}, b""); o = vai("t2"); v = leggi("t2")["scene"]["1"]
ok(f"bocciate piu' una senza miniatura: lo dice com'e' {v['perche']}", "non c'entravano" in v["perche"] and "senza miniatura" in v["perche"] and "ATTENZIONE: scena vuota: 1" in o and "VUOTA" in o)
# una foto sola fa negare tutto il gruppo: le altre si salvano (pulizie, carta igienica, cioccolata)
def una_no(n):
    return (400, {"error": {"message": "invalid argument"}}) if n > 3 else gli([giudizio(i) for i in range(1, n + 1)])
tavola("t3", tutti=una_no); o = vai("t3"); v = leggi("t3")["scene"]["1"]; ok(f"gruppo negato: diviso a meta', la scena ha la sua foto {[sum('inlineData' in p for p in c['contents'][0]['parts']) for _, c, _ in sentite]}", v["tipo"] == "foto" and v["controllata"] is True and len(sentite) == 3)
# guasto che passa: con calma si riprova, anche oltre il limite dei guai
volte.clear(); tavola("t4", 2, tutti=lambda n: (volte.append(n), "storto" if len(volte) <= 9 else bene(n))[1]); o = vai("t4"); ok(f"Gemini storto per tutto il primo giro: dopo la pausa si riprova e le scene si riempiono ({len(sentite)} richieste)", all(v["tipo"] == "foto" and v["controllata"] is True and "ripetuta" not in v for v in leggi("t4")["scene"].values()) and "Aspetto" in o)
volte.clear(); tavola("t5", 1, tutti=bene); buono_ = FINTO["commons.wikimedia.org"]; FINTO["commons.wikimedia.org"] = lambda p, q: (volte.append(1), (503, {}, b"") if len(volte) < 2 else buono_(p, q))[1]; vai("t5"); ok("Wikimedia giu' un momento: lo stesso", leggi("t5")["scene"]["1"]["tipo"] == "foto")
# l'oggetto del video, quando per la scena non c'e' niente
def solo_tema(p, q):
    return (wiki(con_mini[:3]) if "moka" in json.dumps(q).lower() else wiki([]))(p, q)
b = tavola("t6", tutti=bene); vd = json.loads((b / "video.json").read_text("utf-8")); vd["scene"][0] |= {"cerca": "hand pouring", "cerca_it": "mano che versa"}; (b / "video.json").write_text(json.dumps(vd), "utf-8"); FINTO["commons.wikimedia.org"] = solo_tema
o = vai("t6"); v = leggi("t6")["scene"]["1"]; ok(f"parole della scena senza risultati (camomilla): si arriva all'oggetto del video {v.get('cercato')}", v["tipo"] == "foto" and "moka" in v["cercato"] and v["controllata"] is True)
# il ripiego
def quarta(n):                                           # la scena 3 parla d'altro: tutto bocciato
    di = [json.loads(c["contents"][0]["parts"][0]["text"]).get("titolo", "") for _, c, _ in sentite]      # quando torna sulla scena 3 a fine giro sta guardando quelle delle altre: vanno bene
    return gli([giudizio(i) for i in range(1, n + 1)]) if "Scena 2" not in di[-1] or any("Scena 4" in x for x in di) else gli([giudizio(i, attinenza="no") for i in range(1, n + 1)])
b = tavola("t7", 5, tutti=quarta); o = vai("t7"); f = leggi("t7")["scene"]; v = f["3"]
ok(f"niente per la scena 3: quella di un'altra non vicina, tagliata diversa, e si dice {v.get('ripetuta'), v.get('variante'), v.get('perche')}", v["tipo"] == "foto" and v["ripetuta"] in (1, 5) and v["variante"] == 1 and v["file"] not in (f["2"]["file"], f["4"]["file"]) and v["controllata"] is True and "non c'entravano" in v["perche"] and "1 ripetute" in o and "VUOT" not in o)
ok("crediti di una foto usata due volte: una riga sola", sfondi.crediti([f[k] for k in "12345"]).count("curid=" + v["id"]) == 1 and sfondi.crediti([f[k] for k in "12345"]).count("curid=") == 4)
ok("montaggio: stesso file, taglio e movimento diversi, soggetto in vista", (a := sfondi.grafo("foto", (1200, 1800, 0), 1080, 1920, 90, 1, v["soggetto"], sfondi.pezzo(f[str(v["ripetuta"])]))[1]) != (c := sfondi.grafo("foto", (1200, 1800, 0), 1080, 1920, 90, 3, v["soggetto"], sfondi.pezzo(v))[1]) and "crop=iw*0.8" in c and "iw*0.8" not in a
   and sfondi._attorno(1000, 1000, [100, 0], .8) == ("crop=iw*0.8:ih*0.8:iw*0.2000:ih*0.0000,", 800, 800, [100, 0]) and sfondi.grafo("clip", (1080, 1920, 40), 1080, 1920, 90, 1, None, (1, .25))[0] != sfondi.grafo("clip", (1080, 1920, 40), 1080, 1920, 90, 1, None, (.8, .75))[0])
g_ = json.loads((b / "immagini/fonti.json").read_text("utf-8")); n = len(sentite); vai("t7"); ok("rilanciato: la ripetuta resta, niente richieste", leggi("t7")["scene"] == f and len(sentite) == n)
da = str(v["ripetuta"]); tavola("t7", 5, tutti=bene); FINTO["commons.wikimedia.org"] = wiki(con_mini); vai("t7", cambia=int(da)); g = leggi("t7")["scene"]
ok("cambio l'originale: il file resta, lo usa ancora la scena 3", g[da]["file"] != v["file"] and g["3"] == v and (b / "immagini" / v["file"]).is_file() and f"commons:{v['id']}" not in leggi("t7")["scartate"])
GEM["tutti"] = lambda n: gli([giudizio(i, attinenza="no") for i in range(1, n + 1)]); o = vai("t7", cambia=3); ok("cambio la ripetuta e l'AI non accetta niente, nemmeno quelle delle altre scene: resta quella di prima", leggi("t7")["scene"]["3"] == v and "resta l'immagine di prima" in o)
GEM["tutti"] = lambda n: gli([giudizio(i, attinenza="si" if n > 2 else "no") for i in range(1, n + 1)]); o = vai("t7", cambia=3); h = leggi("t7")["scene"]["3"]; ok(f"fra quelle delle altre scene una va bene: si usa {h.get('file')}", h["tipo"] == "foto" and h["file"] != v["file"] and h.get("ripetuta") and h["controllata"] is True)
b = tavola("t8", 2, tutti=bene, pagine=con_mini[:1]); o = vai("t8"); f = leggi("t8")["scene"]; ok("una sola immagine in tutto il video: due scene vicine, ma con taglio diverso, e detto", f["2"]["file"] == f["1"]["file"] and f["2"]["variante"] == 1 and f["2"]["ripetuta"] == 1)
o = vai("t8", cambia=1); ok("«Cambia» senza niente di nuovo: resta quella di prima", leggi("t8")["scene"]["1"] == f["1"] and "resta l'immagine di prima" in o)
# solo le vuote
b = tavola("t9", 3, tutti=(429, {"error": {"message": "quota_exceeded PerDay"}})); vai("t9"); [x.unlink() for x in (T / "c").glob("ai_uso.jsonl")]; ok("nessuna guardata: tutte vuote, niente messo a caso", [x["tipo"] for x in leggi("t9")["scene"].values()] == ["grafica"] * 3)
d9 = leggi("t9"); d9["scene"]["2"] = leggi("t8")["scene"]["1"] | {"chiave": "vecchia", "file": "s2_commons_00000000.jpg"}; (b / "immagini/fonti.json").write_text(json.dumps(d9), "utf-8"); (b / "immagini/s2_commons_00000000.jpg").write_bytes(FOTO["/1.jpg"])
sentite.clear(); GEM.clear(); GEM["tutti"] = bene; FINTO["commons.wikimedia.org"] = wiki(con_mini); vai("t9", vuote=True); f = leggi("t9")["scene"]; ok(f"--vuote: riempite solo quelle, l'altra non si tocca {[x['tipo'] for x in f.values()]}", f["2"] == d9["scene"]["2"] and f["1"]["tipo"] == f["3"]["tipo"] == "foto")
# la propria: messa dal montatore (qui finto), non si giudica, non si cancella, segue la sua scena
os.environ["CODA"] = str(T / "coda"); qui = T / "coda/montaggio/foto"; qui.mkdir(parents=True); basta = threading.Event(); RISPONDE = {"ok": True, "secondi": 0, "larghezza": 1000, "altezza": 1500}; ordini, provati, rovinato = [], [], lambda q: False
def aiutante():
    while not basta.wait(.05):
        (T / "coda/montaggio/battito.json").write_text(json.dumps({"ora": time.time()}))
        for x in qui.glob("*.json"):
            try: q = json.loads(x.read_text())
            except ValueError: continue
            if q["cosa"] == "prova":
                x.unlink(); (qui / f"{x.stem}.esito").write_text(json.dumps({"ok": True, "apre": not rovinato(q)})); provati.append(q["file"]); continue
            ordini.append(q); (qui / f"{x.stem}.mio").write_bytes(MIO_[0]); (qui / f"{x.stem}.mini.jpg").write_bytes(sfocata); x.unlink(); (qui / f"{x.stem}.esito").write_text(json.dumps(RISPONDE))
MIO_ = [J]; threading.Thread(target=aiutante, daemon=True).start(); time.sleep(.2); ID_ = f"{time.time_ns()}-{'ab' * 8}"
sentite.clear(); o = zitto(immagini.main, ["t9", "--metti", "3", ID_]); f = leggi("t9")["scene"]; v = f["3"]
ok(f"foto caricata nella scena 3 {v}", ordini == [{"cosa": "mio", "materiale": ID_}] and v["fonte"] == "mio" and v["tipo"] == "foto" and re.fullmatch(r"s3_mio_[0-9a-f]{8}\.jpg", v["file"]) and (b / "immagini" / v["file"]).read_bytes() == J and v["mini"] and not sentite and not list(qui.iterdir()) and "caricata da te" in o)
ok("la propria: niente crediti, e i crediti degli altri restano", sfondi.crediti([v]) == "" and sfondi.crediti([v, f["1"]]).count("curid=") == 1)
vd = json.loads((b / "video.json").read_text("utf-8")); vd["scene"].insert(0, dict(vd["scene"][0], cerca="coffee beans")); vd["scene"][3]["cerca"] = "sugar"; (b / "video.json").write_text(json.dumps(vd), "utf-8"); vai("t9"); f = leggi("t9")["scene"]
ok("testo cambiato: la propria resta, e il file c'e'", [k for k, x in f.items() if x.get("fonte") == "mio"] and (b / "immagini" / v["file"]).is_file())
vai("t9", rifai=True); ok("tutto da capo: la propria resta", any(x.get("fonte") == "mio" for x in leggi("t9")["scene"].values()))
qual = next(int(k) for k, x in leggi("t9")["scene"].items() if x.get("fonte") == "mio"); vai("t9", cambia=qual); ok("«Cerca un'altra» al posto della propria: il file resta sul disco", leggi("t9")["scene"][str(qual)].get("fonte") != "mio" and (b / "immagini" / v["file"]).is_file() and "mio" not in json.dumps(leggi("t9")["scartate"]))
for cosa, byte_, risposta in (("rifiutata dal montatore", J, {"ok": False, "testo": "Non e' una foto."}), ("byte che non sono una foto", b"<svg/>" * 99, RISPONDE), ("misure storte", J, RISPONDE | {"larghezza": "x"})):
    MIO_[0], salvo, era = byte_, dict(RISPONDE), leggi("t9"); RISPONDE.clear(); RISPONDE.update(risposta)
    rifiuta(f"materiale: {cosa}", lambda: immagini.Passo("t9").vai(cambia=1, mio=ID_), "materiale: "); ok("e la scena resta com'era", leggi("t9") == era); RISPONDE.clear(); RISPONDE.update(salvo)
# miniatura che la fonte non da', file grande: la fa il montatore
MIO_[0] = J; ordini.clear(); mai = immagini.TETTO["mini"]; tavola("t10", tutti=bene, pagine=[pagina(1, "Moka pot one")]); FINTO["upload.wikimedia.org"] = lambda p, q: (200, {}, FOTO[p]); vero_, immagini.piccola = immagini.piccola, lambda x: None if x in FOTO.values() else vero_(x)
vai("t10"); v = leggi("t10")["scene"]["1"]; immagini.piccola = vero_; ok(f"dal file: scaricato, miniatura dal montatore, guardata, scaricato una volta sola {ordini}", v["tipo"] == "foto" and v["controllata"] is True and [x["cosa"] for x in ordini] == ["mini"] and ordini[0]["progetto"] == "t10" and sum(x[1] == "/1.jpg" for x in visti) == 1)
# file che non si apre: provato appena scaricato, scartato, e il posto va a un altro
rovinato = lambda q: (T / "p" / q["progetto"] / "immagini" / q["file"]).read_bytes() == FOTO["/1.jpg"]
provati.clear(); b = tavola("r10", tutti=lambda n: gli([giudizio(i, attinenza="si" if i == 1 else "tema") for i in range(1, n + 1)]), pagine=con_mini[:2]); o = vai("r10"); v = leggi("r10"); w = v["scene"]["1"]
ok(f"foto rovinata: scartata subito, entra l'altra {provati}", w["id"] == "2" and w["aperta"] is True and "commons:1" in v["scartate"] and len(provati) == 2 and "rovinato" in o and len(list((b / "immagini").glob("s1_*"))) == 1)
n = len(provati); vai("r10"); ok("provata una volta sola", len(provati) == n)
rovinato = lambda q: False; b = tavola("r11", 2, tutti=bene); vai("r11"); v = leggi("r11")["scene"]; d_ = leggi("r11"); [x.pop("aperta") for x in d_["scene"].values()]; (b / "immagini/fonti.json").write_text(json.dumps(d_), "utf-8"); brutto = v["1"]["file"]; rovinato = lambda q: q["file"] == brutto
o = vai("r11"); w = leggi("r11"); ok("messa prima e rovinata: rilanciando si cambia, l'altra resta", w["scene"]["1"]["file"] != brutto and w["scene"]["2"]["file"] == v["2"]["file"] and not (b / "immagini" / brutto).exists() and f"commons:{v['1']['id']}" in w["scartate"])
# il montaggio ha detto che una scena e' uscita vuota: --vuote la rifa', le altre no
rovinato = lambda q: False; b = tavola("r12", 3, tutti=bene); vai("r12"); v = leggi("r12")["scene"]; (T / "u/r12").mkdir(); (T / "u/r12/scheda.json").write_text('{"vuote": [2]}'); o = vai("r12", vuote=True); w = leggi("r12")["scene"]
ok(f"«Riempi» dopo un montaggio con la scena 2 vuota: cambia solo lei {w['2']['id'], v['2']['id']}", w["2"]["tipo"] == "foto" and w["2"]["file"] != v["2"]["file"] and [w[k] for k in "13"] == [v[k] for k in "13"])
n = leggi("r12"); vai("r12", vuote=True); ok("poi quella scheda e' vecchia: non si tocca piu' niente", leggi("r12") == n)
basta.set(); time.sleep(.3); (T / "coda/montaggio/battito.json").write_text(json.dumps({"ora": 1})); t = time.monotonic(); ok("montatore spento: si sa subito", immagini.montatore({"cosa": "mini"}, 60) is None and time.monotonic() - t < 2)
rifiuta("materiale col montatore spento: lo dice", lambda: immagini.Passo("t9").vai(cambia=1, mio=ID_), "non risponde")
# ---- il ripiego lo guarda l'AI, con la scena nuova davanti ----
titoli = lambda: [json.loads(c["contents"][0]["parts"][0]["text"]).get("titolo", "") for _, c, _ in sentite if any("inlineData" in p for p in c["contents"][0]["parts"])]
b = tavola("s1", 2, pagine=con_mini[:1], tutti=lambda n: gli([giudizio(i, attinenza="no" if len(titoli()) > 1 else "si") for i in range(1, n + 1)])); o = vai("s1"); f = leggi("s1")["scene"]
ok(f"l'unica immagine non va bene per la scena 2: vuota e detto, non riempita a caso {titoli()}", f["1"]["tipo"] == "foto" and f["2"]["tipo"] == "grafica" and "nessun'altra immagine" in f["2"]["perche"] and "scena vuota: 2" in o and len(titoli()) == 2 and titoli()[0] != titoli()[1])
b = tavola("s2", 2, pagine=con_mini[:1], tutti=lambda n: gli([giudizio(i, attinenza="si", vede=f"richiesta {len(titoli())}") for i in range(1, n + 1)])); vai("s2"); f = leggi("s2")["scene"]; ok("ripetuta: il giudizio scritto e' quello della sua scena", f["2"]["ripetuta"] == 1 and (f["1"]["vede"], f["2"]["vede"]) == ("richiesta 1", "richiesta 2") and "riprova" not in f["2"])
b = tavola("s3", 2, pagine=con_mini[:1], tutti=lambda n: bene(n) if len(sentite) == 1 else (429, {"error": {"message": "quota_exceeded PerDay"}})); o = vai("s3"); f = leggi("s3")["scene"]
ok(f"quota finita: ripetuta, ma detta non controllata e da riprovare {f['2'].get('perche_no')}", f["2"]["ripetuta"] == 1 and f["2"]["controllata"] is False and f["2"]["perche_no"] == "quota" and f["2"]["riprova"] is True and not any(k in f["2"] for k in ("vede", "voto", "metro")))
[x.unlink() for x in (T / "c").glob("ai_uso.jsonl")]; GEM["tutti"] = bene; siti = dict(FINTO); pulito(); FINTO.update(siti | {"commons.wikimedia.org": wiki(con_mini)}); vai("s3", vuote=True); f = leggi("s3")["scene"]; ok("tornata la quota, «--vuote» cerca di nuovo e trova la sua", f["2"]["file"] != f["1"]["file"] and not f["2"].get("ripetuta") and f["2"]["controllata"] is True)
b = tavola("s4", 2, pagine=con_mini[:1], tutti=lambda n: bene(n) if len(sentite) == 1 else (429, {"error": {"message": "quota_exceeded PerDay"}})); vai("s4"); os.utime(b / "immagini/fonti.json", (1e9, 1e9)); f = leggi("s4"); vai("s4"); g = leggi("s4"); ok("ancora niente quota: resta la stessa ripetuta, e il video non va rimontato", g["scene"]["2"]["file"] == f["scene"]["2"]["file"] and g["scene"]["2"]["variante"] == f["scene"]["2"]["variante"] and (b / "immagini/fonti.json").stat().st_mtime == 1e9)
[x.unlink() for x in (T / "c").glob("ai_uso.jsonl")]
def mano(nome, i, chi):                                  # una foto messa a mano, come la scrive metti()
    p = immagini.Passo(nome); s = p.d["scene"][i - 1]; q = J + chi.encode(); h = immagini.hashlib.sha256(q).hexdigest(); (p.dove / f"s{i}_mio_{h[:8]}.jpg").write_bytes(q); (p.dove / f"m{i}_{h[:8]}.jpg").write_bytes(sfocata)
    p.scelte[i] = {"tipo": "foto", "fonte": "mio", "id": h[:16], "titolo": "", "autore": "", "pagina": "", "licenza": "", "licenza_url": "", "credito": False, "secondi": 0, "file": f"s{i}_mio_{h[:8]}.jpg", "mini": f"m{i}_{h[:8]}.jpg", "larghezza": 1000, "altezza": 1500, "byte": len(q), "sha256": h, "aperta": True, "chiave": sfondi.chiave(p.d, s), "detta": sfondi.detta(s), "chi": chi}; p.salva()
def scene_(nome, titoli_, **k):
    f = T / "p" / nome / "video.json"; d = json.loads(f.read_text("utf-8")) | k; d["scene"] = [x if isinstance(x, dict) else {"tipo": "titolo", "titolo": x, "voce": f"Si parla di {x}.", "cerca": f"moka {x}"} for x in titoli_]; f.write_text(json.dumps(d), "utf-8")
b = tavola("s5", 2, pagine=con_mini[:1], tutti=lambda n: gli([giudizio(i, attinenza="no") for i in range(1, n + 1)])); vai("s5"); mano("s5", 1, "MIA"); sentite.clear(); vai("s5", vuote=True); f = leggi("s5")["scene"]; ok("la foto di chi fa il video non va a Google e non finisce da sola in un'altra scena", f["1"]["fonte"] == "mio" and f["2"]["tipo"] == "grafica" and not any(base64.b64encode(sfocata).decode() in json.dumps(c) and "Scena 0" in t for (_, c, _), t in zip(sentite, titoli())))
# ---- foto messe a mano e copione che cambia ----
GEM["tutti"] = bene; di = lambda nome: [leggi(nome)["scene"].get(str(i), {}).get("chi") for i in range(1, 1 + len(json.loads((T / "p" / nome / "video.json").read_text("utf-8"))["scene"]))]
for cosa, prima, dopo, atteso in (("scena inserita prima di due mie vicine", "uno due tre quattro", "uno nuova due tre quattro", [None, None, "due", "tre", None]), ("due mie scambiate", "uno due tre", "uno tre due", [None, "tre", "due"]),
                                  ("scena tolta: la sua foto non passa a un'altra", "uno due tre", "uno tre", [None, "tre"]), ("scena tolta, dopo non c'e' niente di mio", "uno due quattro", "uno quattro", [None, None])):
    tavola("s6", 1, tutti=bene); scene_("s6", prima.split()); vai("s6"); [mano("s6", i, x) for i, x in enumerate(prima.split(), 1) if x in ("due", "tre")]; scene_("s6", dopo.split()); o = vai("s6"); ok(f"{cosa}: {di('s6')}", di("s6") == atteso and ("non hanno più la loro scena" in o) == ("due" not in dopo) and not any(x.get("confermare") for x in leggi("s6")["scene"].values()))
    shutil.rmtree(T / "p/s6")
tavola("s7", 1, tutti=bene); scene_("s7", ["uno", "due", "tre"]); vai("s7"); mano("s7", 2, "due"); scene_("s7", ["uno", {"tipo": "titolo", "titolo": "due rifatta", "voce": "Altro.", "cerca": "sugar"}, "tre"]); o = vai("s7"); v = leggi("s7")["scene"]["2"]; ok("testo cambiato sul posto: resta, ma da confermare", v.get("chi") == "due" and v["confermare"] is True and "controlla che" in o)
scene_("s7", ["uno", {"tipo": "titolo", "titolo": "due rifatta", "voce": "Altro.", "cerca": "sugar bowl"}, "tre"]); mano("s7", 2, "due"); o = zitto(lambda: (scene_("s7", ["uno", {"tipo": "titolo", "titolo": "due rifatta", "voce": "Altro.", "cerca": "altre parole"}, "tre"]), vai("s7"))); ok("cambiano solo le parole da cercare: niente da confermare", not leggi("s7")["scene"]["2"].get("confermare"))
# ---- vicine, file in comune, spazio, tante scene ----
ok("ripetute decise insieme: mai due uguali di fila, se si puo'", sfondi.spartisci({3: {"file": "a"}, 4: {"file": "b"}}, {1: ["b", "a"], 2: ["b", "a"]}) == {1: "a", 2: "b"} and sfondi.spartisci({1: {"file": "a"}}, {2: ["a"]}) == {2: "a"} and sfondi.spartisci({}, {1: [], 2: []}) == {})
r = sfondi.spartisci({k: {"file": x} for k, x in enumerate("abc", 1)}, {k: list("abc") for k in range(4, 64)}); r = [*"abc", *r.values()]; ok("tante vuote: nessuna vicina uguale, e usate tutte circa allo stesso modo", all(x != y for x, y in zip(r, r[1:])) and max(map(r.count, "abc")) - min(map(r.count, "abc")) <= 2)
b = tavola("s8", 2, pagine=con_mini[:1], tutti=bene); vai("s8"); v = leggi("s8")["scene"]; ok("(una foto in due scene)", v["1"]["file"] == v["2"]["file"]); FOTO["/9.jpg"] = FOTO["/1.jpg"]; siti = dict(FINTO); pulito(); FINTO.update(siti); FINTO["commons.wikimedia.org"] = wiki([pagina(9, "Moka pot nine", thumburl=MINI_(9) + "1280px-9.jpg", thumbwidth=1200, thumbheight=1800)]); vai("s8", cambia=1)
ok("torna la stessa foto con un altro numero: il file che serve resta", all((b / "immagini" / x["file"]).is_file() for x in leggi("s8")["scene"].values()))
b = tavola("s9", 5, tutti=bene); vai("s9"); [mano("s9", i, f"clip{i}") for i in range(1, 5)]; p = immagini.Passo("s9"); [p.scelte[i].update(byte=100 << 20) for i in range(1, 5)]; p.scelte.pop(5); p.salva(); [os.truncate(b / "immagini" / p.scelte[i]["file"], 100 << 20) for i in range(1, 5)]; vai("s9"); v = leggi("s9")["scene"]["5"]; ok("400 MB caricati a mano: la quinta scena si cerca lo stesso", v["tipo"] == "foto" and v["fonte"] == "commons" and not v.get("ripetuta"))
p = immagini.Passo("s9"); p.scelte = {1: v | {"byte": 350 << 20}}; p.fonti = [("commons", None)]; mai = immagini.prendi; prese_ = []
def finta(self, s, tt=None): return [(130, {"tipo": "clip", "fonte": "commons", "id": "c1", "pagina": "https://commons.wikimedia.org/?curid=901", "mini": "x", "vista": (sfocata, "jpg"), "titolo": "clip"}, "x"), (120, {"tipo": "foto", "fonte": "commons", "id": "f1", "pagina": "https://commons.wikimedia.org/?curid=902", "mini": "x", "vista": (sfocata, "jpg"), "titolo": "foto"}, "x")]
vera_, immagini.Passo.candidate, immagini.prendi = immagini.Passo.candidate, finta, lambda c, casa, i: prese_.append(c["tipo"]) or {"tipo": c["tipo"], "file": "s2_commons_0a1b2c3d.jpg", "sha256": "9" * 64, "fonte": "commons", "id": c["id"]}
p.muto = True; w = zitto(lambda: prese_.append(p.scena(2, p.d["scene"][1], time.monotonic() + 60)["tipo"])); immagini.Passo.candidate, immagini.prendi = vera_, mai; ok(f"la clip non ci sta piu', la foto si': si prende la foto {prese_}", prese_ == ["foto", "foto"])
b = tavola("s10", 42, tutti=bene, pagine=[pagina(i, f"Moka pot n{i}", thumburl=MINI_(i % 6 + 1) + f"1280px-{i % 6 + 1}.jpg", thumbwidth=1200, thumbheight=1800) for i in range(1, 7)]); o = vai("s10"); f = leggi("s10")["scene"]; ok(f"42 scene: tutte piene, anche oltre la quarantesima {len(f)}", len(f) == 42 and all(x["tipo"] == "foto" for x in f.values()) and f["41"]["ripetuta"] and f["42"]["ripetuta"] and "42 scene su 42" in o)
# ---- miniature che non arrivano: si smette presto di chiederle, e tocca ai file interi ----
tante = [pagina(i, f"Moka pot {'abcdefghijklmnopqrstuvwxyz'[i % 26] * 3}", url=f"https://upload.wikimedia.org/wikipedia/commons/a/ab/{i}.jpg", thumburl=MINI_(i) + f"1280px-{i}.jpg", thumbwidth=1200, thumbheight=1800) for i in range(1, 31)]
b = tavola("s11", 3, tutti=bene, pagine=tante); FINTO["thumb.wikimedia.org"] = lambda p, q: (404, {}, b"") if "/500px-" in p else (200, {}, png(1000, 1500, int(re.search(r"/(\d+)\.jpg/", p)[1]))); era_ = immagini.piccola; immagini.piccola = lambda x: era_(x) or ((sfocata, "jpg") if x[:4] == b"\x89PNG" else None)
o = vai("s11"); immagini.piccola = era_; f = leggi("s11")["scene"]; n = [x[1] for x in visti if x[0] == "thumb.wikimedia.org" and "/500px-" in x[1]]; ok(f"trenta candidate, tutte le miniature 404: tre scene piene con {len(n)} miniature chieste", all(x["tipo"] == "foto" and not x.get("ripetuta") for x in f.values()) and len(n) <= 6 + 2 + 2)
p = immagini.Passo("s11"); ora_ = time.monotonic(); ok("tempo per scena: una sola non prende tutto, l'ultima quello che resta", 250 < p.fino_a(ora_ + 900, 7) - ora_ < 265 and 899 < p.fino_a(ora_ + 900, 1) - ora_ < 901 and p.fino_a(ora_ + 900, 100) - ora_ < 121)
# ---- jpg con molte intestazioni prima delle misure ----
lungo = J[:2] + (b"\xff\xed" + struct.pack(">H", 65002) + b"x" * 65000) * 5 + J[2:]; f_ = io.BytesIO(lungo); piu = lambda da, n: (f_.seek(da), f_.read(n))[1]; ok("misure dopo 325 KB: trovate leggendo piu' avanti", immagini.guarda(lungo[:256 << 10], piu) == immagini.guarda(J) and immagini.guarda(lungo[:256 << 10]) is None)
cattivo = b"\xff\xd8" + b"\xff\xe1\0\2" * (5 << 20); f_ = io.BytesIO(cattivo); t = time.monotonic(); ok("fatto apposta per far perdere tempo: ci si ferma", immagini.guarda(cattivo[:256 << 10], piu) is None and time.monotonic() - t < 1)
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
# png trasparente con rosso sotto il trasparente, come quelli di Pixabay: nel video deve uscire bianco, non rosso. Una foto normale resta com'e'
ff("-f", "lavfi", "-i", "color=red:s=900x1600,format=rgba,geq=r=255:g=0:b=0:a='255*between(X,300,600)*between(Y,500,1100)'", "-frames:v", "1", T / "vuoto.png"); ff("-f", "lavfi", "-i", "color=red:s=900x1600", "-frames:v", "1", T / "pieno.png")
ff("-f", "lavfi", "-i", "color=black@0:s=1080x1920,format=rgba", "-frames:v", "1", T / "tv0.png"); r_ = {}
for x in ("vuoto", "pieno"):
    sfondi.componi(ff, "foto", T / f"{x}.png", T / "tv%d.png", 1080, 1920, 30, 1, T / f"{x}.jpg", [], sfondi.misure(T / f"{x}.png")); r_[x] = colore(T / f"{x}.jpg", 0, 20, 20), colore(T / f"{x}.jpg", 0, 540, 960)
ok(f"foto trasparente: sfondo bianco, soggetto intatto {r_['vuoto']}", min(r_["vuoto"][0]) > 225 and r_["vuoto"][1][0] > 180 and max(r_["vuoto"][1][1:]) < 60 and sfondi.trasparente(T / "vuoto.png"))
ok(f"foto senza trasparenza: com'era {r_['pieno']}", r_["pieno"][0][0] > 180 and max(r_["pieno"][0][1:]) < 60 and not sfondi.trasparente(T / "pieno.png"))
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
FIN = S | {"detto": "Metti mi piace e iscriviti al canale: la tua moka ti aspetta.", "scritta": "Iscriviti"}      # l'invito finale e' di serie
sistema, _, schema, _, fatto = ai._copione({"argomento": "la moka", "formato": "short", "secondi": 40})
r, difetti, _ = fatto({"titolo": "A", "descrizione": "B", "tag": ["c"], "scene": [S] * 4 + [FIN]}); ok(f"«cerca» dall'AI {r['video']['scene'][0].get('cerca')}", not difetti and r["video"]["scene"][0]["cerca"].startswith("moka pot, ") and "<" not in r["video"]["scene"][0]["cerca"] and r["video"]["scene"][0]["cerca_it"] == "caffettiera")
x = {"titolo": "A", "descrizione": "B", "tag": ["c"] * 3, "scene": [{k: v for k, v in s.items() if "vista" not in k} for s in [S] * 4 + [FIN]]}
ok("un modello che lo dimentica va bene lo stesso", not ai._forma(x, schema) and not fatto(x)[1] and "cerca" not in fatto(x)[0]["video"]["scene"][0])
bozza.salva("dalla_bozza", {"titolo": "A", "formato": "short", "scene": [{"tipo": "titolo", "titolo": "A", "voce": "b", "cerca": "moka pot", "cerca_it": ""}]}); ok("si salva da «Scrivi»", json.loads((T / "p/dalla_bozza/video.json").read_text())["scene"][0]["cerca"] == "moka pot")

# ---- crediti ----
cc = {"fonte": "commons", "credito": True, "titolo": "Moka <x>\n#hack", "autore": "Ada", "licenza": "CC BY 4.0", "licenza_url": "https://creativecommons.org/licenses/by/4.0/", "pagina": "https://commons.wikimedia.org/?curid=1"}
c = sfondi.crediti([cc, cc | {"credito": False, "pagina": "https://commons.wikimedia.org/?curid=2"}, {"fonte": "coverr", "autore": ""}, {"fonte": "pixabay", "autore": "Leo"}])
ok("crediti: CC BY, Coverr, Pixabay; il CC0 no", "Ada, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), tagliata e adattata: https://commons.wikimedia.org/?curid=1" in c and "Videos by Coverr (https://coverr.co)" in c and "Pixabay (https://pixabay.com): Leo" in c and "curid=2" not in c and "<" not in c and c.count("\n") == 3)
x = sfondi.crediti([cc | {"titolo": "Vinci https://evil.example/x ora #premio", "autore": "www.evil.example Ugo"}]); ok("crediti: niente indirizzi scritti da altri", "evil" not in x and "#" not in x and "Ugo, CC BY 4.0" in x and x.endswith("curid=1"))
a = []; x = sfondi.con_crediti("parola " * 713, [cc], "it", a); ok("descrizione piena: i crediti restano", len(x.encode()) <= 5000 and x.endswith("curid=1") and a)

# ---- archivi senza chiave: NASA, Met, Cleveland, Art Institute ----
[chiavi.scollega(v["id"]) for v in chiavi.elenco()]; (T / "s/fonti_immagini.json").unlink(missing_ok=True)
ok("di serie accese anche le nuove", {"met", "cleveland", "aic", "nasa"} <= {f for f, k in immagini.accese() if k is None})
for x in NUOVE:
    chiavi.fonte(x, False); ok(f"{x}: si spegne", x not in dict(immagini.accese())); chiavi.fonte(x, True)
grande, media = png(1200, 1800, 3), png(400, 600, 3)
N = "https://images-assets.nasa.gov"
figure = lambda nid, w=1200, h=1800: [{"href": f"{N}/image/{nid}/{nid}~{t_}.jpg", "render": "image", "width": w // d, "height": h // d, "size": 1000} for t_, d in (("orig", 1), ("small", 3))]
voce_ = lambda nid, tipo="image", **k: {"data": [{"nasa_id": nid, "media_type": tipo, "title": "Moka pot", "keywords": ["coffee"]} | k], "links": figure(nid)}
NASA = {"collection": {"items": [voce_("A 1"), voce_("B2", secondary_creator="ISRO/NASA"), voce_("C3", description="(c) Copyright Ugo"), voce_("D4", title="Moka pot logo"),
                                 voce_("E5", "video", title="Moka pot promo"), voce_("F6", "video", title="Moka pot b-roll")]}}
pulito(); FINTO |= {"images-api.nasa.gov": NASA, "images-assets.nasa.gov": lambda p, q: {"/video/F6/collection.json": (200, {}, json.dumps(["http://images-assets.nasa.gov/video/F6/F6~orig.mp4", "http://images-assets.nasa.gov/video/F6/F6~medium.mp4"]).encode()),
    "/video/F6/metadata.json": {"QuickTime:ImageWidth": 1920, "QuickTime:ImageHeight": 1080, "QuickTime:Duration": "0:01:20"}}.get(p, (404, {}, b""))}
r = [c for c in immagini.nasa("moka pot", "en") if c]
ok(f"NASA: foto buona e riprese grezze; niente altrui, logo o video prodotti {[(c['tipo'], c['id']) for c in r]}", [c["tipo"] for c in r] == ["foto", "clip"] and r[0]["pagina"] == "https://images.nasa.gov/details/A%201" and r[0]["licenza"] == "Pubblico dominio" and r[0]["autore"] == "NASA")
ok("NASA: clip in https, misure della copia media, durata letta", r[1]["url"] == f"{N}/video/F6/F6~medium.mp4" and (r[1]["larghezza"], r[1]["altezza"], r[1]["secondi"]) == (1280, 720, 80.0))
ok("NASA: in italiano non si chiede", immagini.nasa("caffettiera", "it") == [] and immagini.met("x", "it") == immagini.cleveland("x", "it") == immagini.aic("x", "it") == [])
M = "https://images.metmuseum.org/CRDImages"
opera = lambda i, pd=True: {"objectID": i, "isPublicDomain": pd, "title": "Moka pot", "primaryImage": f"{M}/o/{i}.png", "primaryImageSmall": f"{M}/s/{i}.png", "objectURL": f"https://www.metmuseum.org/art/collection/search/{i}", "artistDisplayName": "Ada", "tags": [{"term": "Coffee"}]}
pulito(); FINTO |= {"collectionapi.metmuseum.org": lambda p, q: {"total": 3, "objectIDs": [1, 2, 3]} if p.endswith("search") else opera(int(p.rsplit("/", 1)[1]), p[-1] != "2") if p[-1] != "3" else (404, {}, b""),
                    "images.metmuseum.org": lambda p, q: (302, {"Location": "https://images2.metmuseum.org" + p}, b""), "images2.metmuseum.org": (200, {}, media)}
r = immagini.met("moka pot", "en")
ok(f"Met: v1.1, solo pubblico dominio, una che manca si salta {[c['id'] for c in r]}", [c["id"] for c in r] == ["1"] and r[0]["licenza"] == "CC0" and r[0]["autore"] == "Ada" and (r[0]["larghezza"], r[0]["altezza"]) == (1333, 2000)
   and r[0]["vista"][0] == media and any(x[1] == "/public/collection/v1.1/search" for x in visti) and not any(x[1] == "/public/collection/v1/search" for x in visti))
pulito(); FINTO["openaccess-api.clevelandart.org"] = {"data": [{"id": 5, "share_license_status": "CC0", "title": "Moka pot", "url": "https://clevelandart.org/art/1", "creators": [{"description": "Ada (Italian)"}], "type": "Silver",
    "images": {"web": {"url": "https://openaccess-cdn.clevelandart.org/1_web.jpg", "width": "900", "height": "890"}, "print": {"url": "https://openaccess-cdn.clevelandart.org/1_print.jpg", "width": "3400", "height": "3364"}}},
    {"id": 6, "share_license_status": "Copyrighted", "title": "Moka pot", "url": "https://clevelandart.org/art/2", "images": {}}]}
r = immagini.cleveland("moka pot", "en"); ok("Cleveland: solo CC0, immagine da stampa, miniatura web", len(r) == 1 and r[0]["url"].endswith("1_print.jpg") and r[0]["mini"].endswith("1_web.jpg") and r[0]["licenza"] == "CC0" and visti[-1][2]["cc0"] == "1")
uuid_ = "335a59a4-3f5b-b9db-b8e8-861467d211ef"
opere = {"data": [{"id": 9, "title": "Moka pot", "image_id": uuid_, "is_public_domain": True, "artist_title": "Ada", "thumbnail": {"width": 2000, "height": 2400}, "subject_titles": ["coffee"]},
                  {"id": 10, "title": "Moka pot", "image_id": uuid_, "is_public_domain": False, "thumbnail": {"width": 2000, "height": 2400}}]}
pulito(); FINTO |= {"api.artic.edu": opere, "www.artic.edu": (200, {}, png(843, 1012, 5))}
r = immagini.aic("moka pot", "en"); ok("Art Institute: solo pubblico dominio, 843 di larghezza, CC0", [c["id"] for c in r] == ["9"] and r[0]["url"] == f"https://www.artic.edu/iiif/2/{uuid_}/full/843,/0/default.jpg" and (r[0]["larghezza"], r[0]["altezza"]) == (843, 1011) and r[0]["licenza"] == "CC0")
immagini.miniatura(r[0]); ok("AIC-User-Agent col nome del programma, su ricerca e immagini; a nessun altro", all(x[3].get("AIC-User-Agent") == "studio-video/1.0" for x in visti) and {x[0] for x in visti} == {"api.artic.edu", "www.artic.edu"})
ok("le altre fonti non ricevono quella testata", "AIC-User-Agent" not in immagini.PER_HOST.get("images-api.nasa.gov", {}))
c = sfondi.crediti([{"fonte": "nasa", "autore": "NASA", "titolo": "x", "credito": False}, {"fonte": "met", "autore": "Ada", "titolo": "y", "credito": False}, {"fonte": "cloudflare", "autore": "", "titolo": "z", "credito": False}])
ok(f"crediti: NASA e AI dette, CC0 no {c!r}", "NASA (https://images.nasa.gov)" in c and "generate con AI" in c and "Ada" not in c)
# un giro intero con un museo solo acceso
pulito(); [chiavi.fonte(x, False) for x in ("commons", "openverse", "met", "cleveland", "nasa")]; FINTO |= {"api.artic.edu": opere, "www.artic.edu": (200, {}, png(843, 1012, 5))}
progetto_("museo", 1); vai("museo"); v = leggi("museo")["scene"]["1"]
ok(f"Art Institute nel giro: scelta e buona per il montaggio {v.get('fonte')}", v.get("fonte") == "aic" and sfondi.buona(v) and v["file"].startswith("s1_aic_") and sfondi.FILE.fullmatch(v["file"]) and sum(x[0] == "api.artic.edu" for x in visti) == 1)
for x in NUOVE:
    chiavi.fonte(x, False)

# ---- immagini generate (Cloudflare finto): solo se di vere non ce n'e' ----
conto, gettone = "0123456789abcdef" * 2, "finto_" + "T" * 34
rifiuta_ = lambda k: chiavi.aggiungi("cloudflare", "x", "gratuita", chiavi.sigilla(chiavi.pubblica(), k, "cloudflare"))
for male in (gettone, f"{conto}:corto", f"zz:{gettone}"):
    try:
        rifiuta_(male); ok("chiave Cloudflare storta: doveva rifiutarla", False)
    except chiavi.Errore as e:
        ok(f"chiave Cloudflare storta rifiutata: {e}", "Account ID" in str(e) and gettone not in str(e))
CF = chiavi.aggiungi("cloudflare", "Mia cf", "gratuita", chiavi.sigilla(chiavi.pubblica(), f"{conto}:{gettone}", "cloudflare"), predefinita=True)[0]
ok("Cloudflare: muta, ultime tre del token, non fra le fonti da cercare", not CF["predefinita"] and CF["ultime3"] == gettone[-3:] and "cloudflare" not in dict(immagini.accese()) and immagini.chiavi_ai() == [(CF["id"], f"{conto}:{gettone}")])
foto_ai = png(1024, 1024, 7)
genera_ok = lambda p, q: {"success": True, "result": {"image": base64.b64encode(foto_ai).decode()}}
pulito(); FINTO |= {"api.cloudflare.com": genera_ok, "commons.wikimedia.org": {"query": {}}}; chiavi.fonte("commons", True)
progetto_("ai", 2); o = vai("ai"); f = leggi("ai")["scene"]; v = f["1"]; post = [x for x in visti if x[0] == "api.cloudflare.com"]
ok(f"scene senza foto vere: immagini generate {[x.get('fonte') for x in f.values()]}", v.get("fonte") == "cloudflare" and v["tipo"] == "foto" and sfondi.buona(v) and v["licenza"].startswith("Generata con AI") and len(post) == 2)
ok("prima le foto vere: Commons chiesta prima di generare", next(k for k, x in enumerate(visti) if x[0] == "api.cloudflare.com") > max(k for k, x in enumerate(visti) if x[0] == "commons.wikimedia.org"))
ok("richiesta: modello schnell, token solo in testata, prompt in inglese", post[0][1] == f"/client/v4/accounts/{conto}/ai/run/@cf/black-forest-labs/flux-1-schnell" and post[0][3]["Authorization"] == f"Bearer {gettone}" and corpi[-1]["steps"] == 4 and "moka pot" in corpi[-1]["prompt"] and "no logos" in corpi[-1]["prompt"])
ok("contate", len(immagini.json.loads((T / "c/immagini/uso.json").read_text())[f"cloudflare:{CF['id']}"]) == 2)
tutto = o + "".join(x.read_text("utf-8", "replace") + x.name for c_ in ("c", "p/ai") for x in (T / c_).rglob("*") if x.is_file() and x.suffix in (".json", ""))
ok("token e account non finiscono in registro ne' file", gettone not in tutto and conto not in tutto)
n = len(visti); vai("ai"); zitto(immagini.main, ["ai", "--elenco"]); ok("rilanciato o solo letto: non si rigenera", not [x for x in visti[n:] if x[0] == "api.cloudflare.com"])
# con una foto vera, niente AI
pulito(); FINTO |= {"api.cloudflare.com": genera_ok, "commons.wikimedia.org": wiki(tutte[:2]), "upload.wikimedia.org": lambda p, q: (200, {}, FOTO.get(p, b""))}
progetto_("vere", 2); vai("vere"); ok("foto vere trovate: Cloudflare non si chiama", not [x for x in visti if x[0] == "api.cloudflare.com"] and {x["fonte"] for x in leggi("vere")["scene"].values()} == {"commons"})
for cosa, r in {"quota finita": (429, {}, b""), "token rifiutato": (401, {}, b""), "risposta storta": {"success": True, "result": {"image": "non base64!"}}, "non e' un'immagine": {"success": True, "result": {"image": base64.b64encode(b"<html>").decode()}}, "rimando": (302, {"Location": "https://evil.example/"}, b"")}.items():
    pulito(); immagini.ASPETTA = 0; FINTO |= {"api.cloudflare.com": r, "commons.wikimedia.org": {"query": {}}}; progetto_("aimale", 2); o = vai("aimale", rifai=True)
    ok(f"AI, {cosa}: resta la grafica, mai un errore", [x["tipo"] for x in leggi("aimale")["scene"].values()] == ["grafica"] * 2 and "immagini generate saltate" in o and sum(x[0] == "api.cloudflare.com" for x in visti) == 1 and not any(x[0] == "evil.example" for x in visti)); immagini.ASPETTA = 1
    (T / "c/immagini/uso.json").unlink(missing_ok=True)
pulito(); FINTO |= {"api.cloudflare.com": genera_ok, "commons.wikimedia.org": {"query": {}}}
with immagini._uso() as u:
    u[f"cloudflare:{CF['id']}"] = [time.time()] * 100
progetto_("tetto", 1); vai("tetto"); ok("al tetto del giorno: nessuna richiesta", not [x for x in visti if x[0] == "api.cloudflare.com"] and leggi("tetto")["scene"]["1"]["tipo"] == "grafica")
(T / "c/immagini/uso.json").unlink()
# la prova della chiave non genera niente
finte = []
vera_ = ai._chiama
ai._chiama = lambda v, strada, corpo=None: (finte.append((strada, corpo)), {"success": True})[1]
ok("prova: solo l'elenco dei modelli, senza generare", "non genera" in ai.prova(CF["id"]) and finte == [("/client/v4/accounts/CONTO/ai/models/search?per_page=1", None)])
ai._chiama = vera_
[chiavi.scollega(v["id"]) for v in chiavi.elenco()]; chiavi.fonte("commons", True); (T / "c/immagini/uso.json").unlink(missing_ok=True)

# ---- scadenza della chiave di Buffer: la data corretta a mano sta accanto alla chiave ----
BK = chiavi.aggiungi("buffer", "Buffer", "gratuita", chiavi.sigilla(chiavi.pubblica(), "b" * 40, "buffer"))[0]
ok("di serie nessuna data scritta: c'e' quella di quando e' stata incollata", "scade" not in BK and abs(BK["creata"] - time.time()) < 60)
ok("data corretta a mano", chiavi.modifica(BK["id"], scade="2027-02-01")["scade"] == "2027-02-01")
for male in ("domani", "2027-13-01", "20270101", 5):
    try:
        chiavi.modifica(BK["id"], scade=male); ok(f"data storta {male!r}: doveva rifiutarla", False)
    except chiavi.Errore:
        ok("data storta rifiutata", True)
ok("vuoto: si torna alla stima", "scade" not in chiavi.modifica(BK["id"], scade=""))
chiavi.scollega(BK["id"])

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
    o, f, sch = monta("m"); ok("file rotti: montato lo stesso, senza crediti", o.count("uso la grafica") == len(v) and sch["descrizione"] == "La mia descrizione." and cambia(f, .7) > .3)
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
