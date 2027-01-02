"""Le scene vuote, e le foto o i video messi a mano, dal PC:  python tests/collaudo_vuote.py  (due minuti circa; stesse variabili di collaudo_pannello.py).
Quattro parti senza rete: «file» (fotografo.py con ffmpeg vero e file ostili), «video» (immagini.py e montaggio veri, guardando i fotogrammi), «pagina» (caricamento, cancelli, conferme),
«occhi» (pagina, operaio e montatore veri usati con un browser a 412 e 1280 punti, e senza JavaScript)."""
import contextlib, http.client, io, json, os, re, shutil, struct, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_collegamenti as C, collaudo_da_solo as D
from collaudo_pannello import PAROLA, ambiente, dati, esito, ok, parla

FF = ["ffmpeg", "-v", "error", "-y"]
# app/immagini.py vero, coi siti finti: `immagini` in uscite/ dice cosa trova (niente | una | tutte)
FINTE = r'''
import hashlib, os, sys
from pathlib import Path
os.environ["GEMINI_API_KEY"] = ""; sys.path.insert(0, "/app"); import immagini
U, FOTO = Path(os.environ["USCITE"]), Path(os.environ["USCITE"], "modello.jpg").read_bytes()
with open(U / "chiesto.log", "a") as f: f.write(" ".join(sys.argv[1:]) + "\n")
modo = lambda: (U / "immagini").read_text()
def prendi(c, casa, i):
    b = FOTO + str(i).encode(); h = hashlib.sha256(b).hexdigest(); nome = f"s{i}_commons_{h[:8]}.jpg"; (casa / nome).write_bytes(b)
    return {k: c[k] for k in ("tipo", "fonte", "id", "titolo", "autore", "pagina", "licenza", "licenza_url", "credito", "secondi")} | {"file": nome, "larghezza": 1600, "altezza": 1200, "byte": len(b), "sha256": h, "data": "2026-01-02"}
def candidate(self, s, tt=None):
    p = immagini.sfondi.termini(self.d, s)[0][0]
    if modo() == "niente" or modo() == "una" and "uno" not in p: return []
    return [(120, {"tipo": "foto", "fonte": "commons", "id": p, "titolo": p, "autore": "Ada", "pagina": "https://commons.wikimedia.org/?curid=" + str(sum(map(ord, p))), "licenza": "CC BY 4.0", "licenza_url": "https://creativecommons.org/licenses/by/4.0/", "credito": True, "secondi": 0, "mini": "x", "url": "x"}, p) for p in ((p, p + " bis") if modo() == "tutte due" else (p,))]
immagini.CALMA, immagini.SUBITO, immagini.prendi, immagini.miniatura, immagini.accese, immagini.Passo.candidate = (0, 0), 0, prendi, lambda c: (FOTO + c["id"].encode(), "jpg"), lambda: [("commons", None)], candidate
if __name__ == "__main__": immagini.main(sys.argv[1:])
'''


def ff(*a):
    subprocess.run([*FF, *map(str, a)], check=True)


def copione(n=4, secondi=2.5, **k):
    return {"formato": "short", "titolo": "Apparecchiare la tavola", "descrizione": "D", "tag": ["tavola"], "lingua": "it",
            "scene": [{"tipo": "titolo", "titolo": f"Scena {x}", "secondi": secondi, "cerca": f"table {x}", "cerca_it": f"tavola {x}"} for x in ("uno", "due", "tre", "quattro")[:n]]} | k


def scritto(t, nome, **k):
    p = t / "progetti" / nome; p.mkdir(exist_ok=True); (p / "video.json").write_text(json.dumps(copione(**k)), "utf-8"); return p


def exif(gira, testo=b"SEGRETO"):
    """Un pezzo EXIF con l'orientamento, la marca e la posizione."""
    v = 8 + 2 + 3 * 12 + 4; gps = v + len(testo) + 1; gps += gps % 2
    t = b"II*\0" + struct.pack("<IH", 8, 3) + struct.pack("<HHII", 0x10F, 2, len(testo) + 1, v) + struct.pack("<HHIHH", 0x112, 3, 1, gira, 0) + struct.pack("<HHII", 0x8825, 4, 1, gps) + b"\0" * 4 + testo + b"\0"
    t = t.ljust(gps, b"\0") + struct.pack("<H", 1) + struct.pack("<HHI4s", 1, 2, 2, b"N\0\0\0") + b"\0" * 4
    return b"\xff\xe1" + struct.pack(">H", len(t) + 8) + b"Exif\0\0" + t


def visto(f):
    return json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f], capture_output=True, text=True).stdout or "{}")


def colore(f, x, y, da=0):
    """Il colore in un punto (parti di larghezza e altezza) del fotogramma al secondo `da`."""
    b = subprocess.run(["ffmpeg", "-v", "error", *(["-ss", str(da)] if da else []), "-i", str(f), "-frames:v", "1", "-vf", f"crop=8:8:(iw-8)*{x}:(ih-8)*{y},scale=1:1,format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    return tuple(b[:3])


rosso, blu = (lambda c: c[0] > 170 and c[2] < 90), (lambda c: c[2] > 170 and c[0] < 90)


def file_():
    t = Path(tempfile.mkdtemp()); dati(t); (t / "coda/materiale").mkdir(); (t / "coda/montaggio/foto").mkdir(); os.environ.update(ambiente(t)); sys.path[:0] = ["/pannello", "/app"]
    import fotografo, traceback; guasti = []; fotografo.log.error = lambda *a, **k: (guasti.append(str(a)), traceback.print_exc())
    A, Q, n = t / "coda/materiale", t / "coda/montaggio/foto", [0]

    def chiedi(d, da=None):
        """(esito, il file rifatto, la miniatura)"""
        n[0] += 1; i, m = f"{time.time_ns():019d}-{n[0]:016x}", f"{time.time_ns():019d}-{n[0] + (1 << 40):016x}"
        if da is not None:
            da(A / f"{m}.file") if callable(da) else shutil.copy(da, A / f"{m}.file"); d = {"cosa": "mio", "materiale": m}
        (Q / f"{i}.json").write_text(d if isinstance(d, str) else json.dumps(d)); fotografo.giro(); e = json.loads((Q / f"{i}.esito").read_text())
        r = [t / f"{n[0]}.{x}" if (Q / f"{i}.{x}").exists() else None for x in ("mio", "mini.jpg")]
        for x, y in zip(("mio", "mini.jpg"), r):
            y and shutil.move(Q / f"{i}.{x}", y)
        (Q / f"{i}.esito").unlink(); ok(f"  non resta niente in giro: {str(e.get('testo') or 'fatto')[:70]}", not list(Q.iterdir()) and not list(A.iterdir()))
        return e, *r
    f = t / "f"; f.mkdir(); apre = lambda x: chiedi({"cosa": "prova", "progetto": "nuovo", "file": x})[0]
    DUE = "color=red:s=400x600:d=3,pad=800:600:0:0:blue"; ff("-f", "lavfi", "-i", DUE, "-frames:v", "1", f / "a.jpg")
    b = (f / "a.jpg").read_bytes(); (f / "girata.jpg").write_bytes(b[:2] + exif(6) + b[2:] + b"PK\x03\x04SEGRETO<script>")
    e, x, m = chiedi(None, f / "girata.jpg"); y = x.read_bytes() if x else b""
    ok(f"jpg girato dal telefono: dritto {e} {colore(x, .5, .1)} {colore(x, .5, .9)}", e["ok"] and (e["larghezza"], e["altezza"], e["secondi"]) == (600, 800, 0) and rosso(colore(x, .5, .1)) and blu(colore(x, .5, .9)))
    ok("senza posizione, marca, ne' quello che era attaccato in coda", y[:3] == b"\xff\xd8\xff" and not any(z in y for z in (b"Exif", b"SEGRETO", b"PK\x03\x04", b"<script>")) and b"SEGRETO" in (f / "girata.jpg").read_bytes())
    s = visto(m)["streams"][0]; ok(f"miniatura piccola e dritta {s['width']}x{s['height']}", s["width"] <= 500 and s["height"] > s["width"] and rosso(colore(m, .5, .1)))
    ff("-f", "lavfi", "-i", "color=red@0:s=640x480,format=rgba", "-frames:v", "1", f / "vetro.png"); e, x, _ = chiedi(None, f / "vetro.png"); ok(f"png trasparente: sfondo bianco {colore(x, .5, .5) if x else e}", e["ok"] and min(colore(x, .5, .5)) > 240)
    ff("-f", "lavfi", "-i", "testsrc2=s=5000x3000", "-frames:v", "1", f / "larga.png"); e, x, _ = chiedi(None, f / "larga.png"); ok(f"foto grande: ridotta {e.get('larghezza')}x{e.get('altezza')}", (e.get("larghezza"), e.get("altezza")) == (2400, 1440))
    try:
        ff("-f", "lavfi", "-i", DUE, "-frames:v", "1", "-c:v", "libwebp", f / "a.webp"); e, x, _ = chiedi(None, f / "a.webp"); ok(f"webp {e}", e["ok"] and rosso(colore(x, .1, .5)))
    except subprocess.CalledProcessError:
        print("webp non provato: ffmpeg qui non lo scrive")
    # clip: girata, con audio e posizione
    ff("-f", "lavfi", "-i", DUE + ",fps=30", "-f", "lavfi", "-i", "sine=500:d=3", "-shortest", "-pix_fmt", "yuv420p", "-metadata", "comment=SEGRETO", "-metadata", "location=+41.9+12.5/", f / "b.mp4")
    ff("-display_rotation", "-90", "-i", f / "b.mp4", "-c", "copy", "-movflags", "use_metadata_tags", "-metadata", "com.apple.quicktime.location.ISO6709=+41.9+12.5/", f / "b.mov")
    e, x, m = chiedi(None, f / "b.mov"); d = visto(x) if x else {}; ok(f"mov girato: dritto e muto {e} {[z['codec_name'] for z in d.get('streams', [])]}", e["ok"] and (e["larghezza"], e["altezza"]) == (600, 800) and 2.8 < e["secondi"] < 3.2 and [z["codec_name"] for z in d["streams"]] == ["h264"] and rosso(colore(x, .5, .1, 1)) and rosso(colore(m, .5, .1)))
    ok("clip senza posizione ne' commenti", not any(z in x.read_bytes() for z in (b"SEGRETO", b"+41.9")) and b"+41.9" in (f / "b.mov").read_bytes())
    ff("-i", f / "b.mp4", "-c:v", "libvpx-vp9", "-b:v", "1M", "-an", f / "b.webm"); e, x, _ = chiedi(None, f / "b.webm"); ok(f"webm {e}", e["ok"] and x.read_bytes()[4:8] == b"ftyp")
    try:
        ff("-f", "lavfi", "-i", "testsrc2=s=640x1138:d=2,format=yuv420p10le", "-c:v", "libx265", "-x265-params", "log-level=none:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc", "-color_primaries", "bt2020", "-color_trc", "smpte2084", "-colorspace", "bt2020nc", "-tag:v", "hvc1", f / "hdr.mov")
        e, x, _ = chiedi(None, f / "hdr.mov"); s = visto(x)["streams"][0] if x else {}; ok(f"video HDR del telefono: colori normali {e} {s.get('color_transfer')} {s.get('pix_fmt')}", e["ok"] and s["color_transfer"] == "bt709" and s["pix_fmt"] == "yuv420p")
    except subprocess.CalledProcessError:
        print("HDR non provato: ffmpeg qui non lo scrive")
    ff("-f", "lavfi", "-i", "testsrc2=s=320x568:r=10:d=80", "-pix_fmt", "yuv420p", "-preset", "ultrafast", f / "lunga.mp4"); e, x, _ = chiedi(None, f / "lunga.mp4"); ok(f"80 secondi: se ne tengono 60 {e.get('secondi')}", e["ok"] and 59 < e["secondi"] < 61)
    ff("-f", "lavfi", "-i", "testsrc2=s=320x320:r=1:d=640", "-pix_fmt", "yuv420p", "-preset", "ultrafast", f / "infinita.mp4"); ff("-f", "lavfi", "-i", "testsrc2=s=320x320:d=0.4", "-pix_fmt", "yuv420p", f / "lampo.mp4"); ff("-f", "lavfi", "-i", "testsrc2=s=200x200", "-frames:v", "1", f / "minuscola.jpg")
    ff("-f", "lavfi", "-i", "sine=500:d=3", f / "sola_voce.mp4")
    # ostili
    png = (f / "vetro.png").read_bytes(); (f / "bomba.png").write_bytes(png[:16] + struct.pack(">II", 60000, 60000) + png[24:]); (f / "bomba2.png").write_bytes(png[:16] + struct.pack(">II", 11999, 11999) + png[24:])
    (f / "segreto.mp4").write_bytes((f / "b.mp4").read_bytes()); (f / "hls").write_text(f"#EXTM3U\n#EXT-X-TARGETDURATION:3\n#EXTINF:3,\nfile://{f}/segreto.mp4\n#EXT-X-ENDLIST\n"); (f / "concat").write_text(f"ffconcat version 1.0\nfile '{f}/segreto.mp4'\n")
    (f / "a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="900" height="900"><image href="file:///etc/passwd"/></svg>'); (f / "testo").write_text("ciao " * 900); (f / "vuoto").write_bytes(b""); (f / "tagliato.jpg").write_bytes(b[:400]); (f / "tagliato.mp4").write_bytes((f / "b.mp4").read_bytes()[:3000])
    (f / "foto.heic").write_bytes(b"\0\0\0\x18ftypheic\0\0\0\0mif1heic" + b"\0" * 900); ff("-f", "lavfi", "-i", "testsrc2=s=400x400:d=2", f / "a.gif")
    for x, dice in (("infinita.mp4", "lungo"), ("lampo.mp4", "corto"), ("minuscola.jpg", "piccola"), ("sola_voce.mp4", ""), ("bomba.png", "troppo grande"), ("bomba2.png", "troppo grande"), ("hls", "Non è una foto"), ("concat", "Non è una foto"), ("a.svg", "Non è una foto"), ("testo", "Non è una foto"),
                    ("vuoto", "vuoto"), ("tagliato.jpg", ""), ("tagliato.mp4", ""), ("foto.heic", "HEIC"), ("a.gif", "Non è una foto")):
        a = time.time(); e, y, m = chiedi(None, f / x); ok(f"{x}: rifiutato in {time.time() - a:.1f} s, «{e.get('testo')}»", not e["ok"] and dice in e["testo"] and not y and not m)
    e, *_ = chiedi(None, lambda p: p.symlink_to(f / "a.jpg")); ok("collegamento al posto del file: no", not e["ok"]); e, *_ = chiedi(None, lambda p: os.mkfifo(p)); ok("coda al posto del file: no, senza fermarsi", not e["ok"])
    for x in ("{", "[]", "null", "[" * 1900, {"cosa": "rm"}, {"cosa": "mio"}, {"cosa": "mio", "materiale": "../../progetti/x"}, {"cosa": "mio", "materiale": 7}, {"cosa": "mini", "progetto": "..", "file": "s1_commons_0a1b2c3d.jpg"}, {"cosa": "mini", "progetto": "nuovo", "file": "../video.json"},
              {"cosa": "mini", "progetto": "nuovo", "file": "s1_commons_0a1b2c3d.jpg"}, {"cosa": "mini", "progetto": "nuovo", "file": "s1_commons_0a1b2c3d.jpg", "altro": 1}):
        ok(f"richiesta storta: no {str(x)[:60]}", not chiedi(x)[0]["ok"])
    # sani, che prima si rifiutavano
    j = (f / "a.jpg").read_bytes(); (f / "ritoccata.jpg").write_bytes(j[:2] + (b"\xff\xed" + struct.pack(">H", 65002) + b"x" * 65000) * 5 + j[2:]); e, x, _ = chiedi(None, f / "ritoccata.jpg"); ok(f"jpg con 325 KB di intestazioni prima delle misure {e}", e["ok"] and (e["larghezza"], e["altezza"]) == (800, 600) and rosso(colore(x, .1, .5)))
    ff("-f", "lavfi", "-i", "testsrc2=s=720x1280:d=4", "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-f", "webm", "-live", "1", f / "diretta.webm"); ok("(il webm in diretta non dice la durata)", "duration" not in visto(f / "diretta.webm")["format"]); e, x, _ = chiedi(None, f / "diretta.webm"); ok(f"webm registrato in diretta: preso, la durata si misura dopo {e}", e["ok"] and 3.8 < e["secondi"] < 4.2)
    ff("-f", "lavfi", "-i", "testsrc2=s=320x568:d=0.4", "-c:v", "libvpx-vp9", "-f", "webm", "-live", "1", f / "lampo.webm"); e, x, _ = chiedi(None, f / "lampo.webm"); ok(f"in diretta ma troppo corto: no {e}", not e["ok"] and "corto" in e["testo"] and not x)
    # un file gia' scaricato si apre davvero?
    d = t / "progetti/nuovo/immagini"; d.mkdir()
    for n_, (y, b_, si) in enumerate((("jpg", j, True), ("jpg", j[:700], False), ("jpg", j[:200] + b"\0" * 3000, False), ("mp4", (f / "b.mp4").read_bytes(), True), ("mp4", (f / "b.mp4").read_bytes()[:3000], False), ("webm", (f / "b.webm").read_bytes(), True), ("webm", (f / "b.webm").read_bytes()[:400], False), ("png", (f / "vetro.png").read_bytes(), True), ("jpg", b"ciao" * 200, False)), 1):
        (d / f"s{n_}_commons_0a1b2c3d.{y}").write_bytes(b_); e = apre(f"s{n_}_commons_0a1b2c3d.{y}"); ok(f"prova di apertura {n_} {y}: {e}", e["ok"] and e["apre"] is si)
    ok("file che non c'e': non si sa, non «rovinato»", apre("s99_commons_0a1b2c3d.jpg")["ok"] is False); shutil.rmtree(d)
    # la miniatura di un file gia' scaricato
    d = t / "progetti/nuovo/immagini"; d.mkdir(); shutil.copy(f / "b.mp4", d / "s1_pexels_0a1b2c3d.mp4"); e, x, m = chiedi({"cosa": "mini", "progetto": "nuovo", "file": "s1_pexels_0a1b2c3d.mp4"}); ok(f"miniatura di una clip scaricata {e}", e["ok"] and m and not x and rosso(colore(m, .1, .5)) and (d / "s1_pexels_0a1b2c3d.mp4").exists())
    (A / "vecchio.part").write_bytes(b"x"); os.utime(A / "vecchio.part", (1, 1)); (A / "fresco.part").write_bytes(b"x"); fotografo.spazza(); ok("resti vecchi via, quelli freschi no", [x.name for x in A.iterdir()] == ["fresco.part"])
    ok(f"nessun guasto {guasti[:2]}", not guasti); esito()


def video():
    t = Path(tempfile.mkdtemp()); dati(t); (t / "coda/materiale").mkdir(); (t / "conti").mkdir(); (t / "app").mkdir(); (t / "app/immagini.py").write_text(FINTE, "utf-8")
    a = ambiente(t) | {"CONTI": f"{t}/conti", "COLLEGAMENTI": f"{t}/no", "MUSICA": f"{t}/no"}; os.environ.update(a); sys.path[:0] = ["/pannello", "/app"]
    ff("-f", "lavfi", "-i", "testsrc2=s=1600x1200", "-frames:v", "1", t / "uscite/modello.jpg"); foto = Path("/foto") if Path("/foto").is_dir() else None
    mo = subprocess.Popen([sys.executable, "/pannello/montatore.py"], env=os.environ | a | {"APP": "/app"}, stdout=open(t / "mo.log", "w"), stderr=subprocess.STDOUT)
    def lancia(*x):
        r = subprocess.run([sys.executable, str(t / "app/immagini.py"), *x], capture_output=True, text=True, env=os.environ | a); return r.returncode, r.stdout + r.stderr
    fonti = lambda n: json.loads((t / f"progetti/{n}/immagini/fonti.json").read_text("utf-8"))["scene"]
    for _ in range(100):
        if (t / "coda/montaggio/battito.json").exists():
            break
        time.sleep(.1)
    import comune, sfondi, studio, bozza
    # niente da nessuna parte: tutte vuote, e lo dice
    p = scritto(t, "tavola"); (t / "uscite/immagini").write_text("niente"); c, o = lancia("tavola"); e = comune.elementi()["tavola"]; ok(f"niente trovato: quattro vuote, col numero e il titolo {e['vuote']}", c == 0 and e["vuote"] == [(i, f"Scena {x}") for i, x in enumerate(("uno", "due", "tre", "quattro"), 1)] and "ATTENZIONE: scene vuote: 1, 2, 3, 4" in o)
    ok("il passo dopo e' di nuovo la ricerca, mai il montaggio", comune.prossimo(e) == "immagini")
    # una sola buona: le altre la riusano, tagliata diversa
    (t / "uscite/immagini").write_text("una"); c, o = lancia("tavola", "--vuote"); v = fonti("tavola"); e = comune.elementi()["tavola"]
    ok(f"una sola immagine buona: nessuna scena vuota {[(x['tipo'], x.get('ripetuta'), x.get('variante')) for x in v.values()]}", c == 0 and not e["vuote"] and all(x["tipo"] == "foto" for x in v.values()) and not v["1"].get("ripetuta") and all(v[i].get("ripetuta") for i in "234") and len({x["file"] for x in v.values()}) == 1)
    ok("tagli diversi fra vicine", all(v[str(i)].get("variante") != v[str(i + 1)].get("variante") for i in (1, 2, 3)))
    # una messa a mano
    ff("-f", "lavfi", "-i", "color=red:s=900x1600:d=4,fps=30", "-pix_fmt", "yuv420p", t / "mia.mp4"); m = f"{1:019d}-{1:016x}"; shutil.copy(t / "mia.mp4", t / f"coda/materiale/{m}.file")
    c, o = lancia("tavola", "--metti", "3", m); v = fonti("tavola"); ok(f"messa a mano: nella scena giusta, mai giudicata, senza crediti {v['3']}", c == 0 and v["3"]["fonte"] == "mio" and v["3"]["tipo"] == "clip" and not v["3"].get("autore") and re.fullmatch(r"s3_mio_[0-9a-f]{8}\.mp4", v["3"]["file"]) and not list((t / "coda/materiale").iterdir()))
    cr = sfondi.crediti(list(v.values())); ok(f"crediti: la ripetuta una volta sola, la sua mai {cr!r}", cr.count("Ada") == 1 and "mio" not in str(cr))
    mio = p / "immagini" / v["3"]["file"]; (t / "uscite/immagini").write_text("tutte")
    c, o = lancia("tavola", "--cambia", "1"); v2 = fonti("tavola"); ok("cambiata l'originale: il file che le ripetute usano ancora resta", c == 0 and all((p / "immagini" / x["file"]).is_file() for x in v2.values()))
    c, o = lancia("tavola", "--rifai"); ok("anche rifacendo tutto, quella messa a mano resta dov'era", fonti("tavola")["3"]["file"] == mio.name and mio.is_file())
    m = f"{2:019d}-{2:016x}"; (t / f"coda/materiale/{m}.file").write_text("ciao " * 300); c, o = lancia("tavola", "--metti", "2", m); ok(f"file che non va: motivo chiaro, la scena resta com'era {o.strip().splitlines()[-1]}", c != 0 and "ERRORE: materiale: " in o and fonti("tavola")["2"]["tipo"] == "foto")
    # copia con un nome nuovo («Rifare questo video»)
    d = json.loads((p / "video.json").read_text()); d["scene"] = [{"tipo": x["tipo"], "titolo": x["titolo"]} for x in d["scene"]]; r = bozza.salva("tavola_2", d, "tavola"); e = comune.elementi()["tavola_2"]; ok(f"versione nuova: si porta dietro le immagini, la sua compresa {r}", not e["vuote"] and fonti("tavola_2")["3"]["fonte"] == "mio" and (t / "progetti/tavola_2/immagini" / mio.name).is_file() and mio.is_file())
    # file rovinati o spariti, e scene mai riempite: il montaggio dice com'e' uscito davvero
    import catena; buona = (t / "uscite/modello.jpg").read_bytes(); stato = lambda n: (e := comune.elementi()[n]) and ([i for i, _ in e["vuote"]], comune.prossimo(e), comune.serve_si("carica", e), e["con_foto"])
    def monta(n):
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            studio.monta(n)
        return [x for x in o.getvalue().splitlines() if "ATTENZIONE" in x]
    (t / "uscite/modello.jpg").write_bytes(buona[:700]); (t / "uscite/immagini").write_text("tutte"); scritto(t, "rotte", n=3, secondi=1); c, o = lancia("rotte"); ok(f"siti che danno file rovinati: scartati appena arrivati, scene vuote prima di montare {stato('rotte')}", stato("rotte") == ([1, 2, 3], "immagini", True, 0) and "rovinat" in o and not list((t / "progetti/rotte/immagini").glob("s*")))
    (t / "uscite/modello.jpg").write_bytes(buona); scritto(t, "dopo", n=3, secondi=1); lancia("dopo"); im = t / "progetti/dopo/immagini"; [x.write_bytes(x.read_bytes()[:300].ljust(x.stat().st_size, b"\0")) for x in im.glob("s*")]
    ok("(scelte buone, rovinate dopo sul disco: stesso peso)", stato("dopo") == ([], "monta", False, 3)); a_ = monta("dopo"); ok(f"montato: la pagina sa che sono tutte vuote, niente caricamento senza conferma {stato('dopo')} {a_[:1]}", stato("dopo") == ([1, 2, 3], "immagini", True, 0) and len(a_) == 3 and json.loads((t / "uscite/dopo/scheda.json").read_text())["vuote"] == [1, 2, 3])
    k = catena.Catena(lambda f: f.unlink()); i_ = f"{7:019d}-{7:016x}"; k.tutte = {"dopo": {"stato": "attiva", "passo": "monta", "richiesta": i_, "fatti": ["voce", "immagini"], "perche": "", "ora": 1}}; k.avanti(type("R", (), {"voci": [{"id": i_, "oggetto": "dopo", "azione": "monta", "stato": "avvisi", "testo": "", "fine": 2}]})); ok(f"«Fai tutto»: fermo prima del caricamento {k.tutte['dopo']}", k.tutte["dopo"]["stato"] == "ferma" and k.tutte["dopo"]["attende"] == "vuote" and "non si apriva" in k.tutte["dopo"]["perche"] and not list((t / "coda/richieste").glob("*.json")))
    (t / "uscite/immagini").write_text("tutte due"); c, o = lancia("dopo", "--cambia", "2"); ok(f"riempita solo la 2: le altre due restano vuote, non tornano «buone» {stato('dopo')}", stato("dopo")[0] == [1, 3] and stato("dopo")[2]); c, o = lancia("dopo", "--vuote"); v = fonti("dopo"); ok(f"«Riempi» le cambia tutte: si aprono {stato('dopo')}", stato("dopo")[0] == [] and all(sfondi.misure(im / x["file"]) for x in v.values())); time.sleep(2.2); (im / "fonti.json").touch(); ok("rimontato: a posto", not monta("dopo") and stato("dopo") == ([], "carica", False, 3))
    (t / "uscite/immagini").write_text("tutte"); scritto(t, "spariti", n=2, secondi=1); lancia("spariti"); [x.unlink() for x in (t / "progetti/spariti/immagini").glob("s*")]; monta("spariti"); ok(f"file spariti dal disco: lo stesso {stato('spariti')}", stato("spariti") == ([1, 2], "immagini", True, 0))
    scritto(t, "vecchio", n=3, secondi=1); lancia("vecchio"); f_ = t / "progetti/vecchio/immagini/fonti.json"; d = json.loads(f_.read_text()); d["scene"]["2"] = {"tipo": "grafica", "chiave": d["scene"]["2"]["chiave"], "perche": "x"}; f_.write_text(json.dumps(d)); a_ = monta("vecchio"); ok(f"scena segnata vuota, le altre buone: nel video c'e' una di quelle, e il montaggio lo dice {a_}", json.loads((t / "uscite/vecchio/scheda.json").read_text())["vuote"] == [] and len(a_) == 1 and "scena 2" in a_[0] and "uso quella della scena" in a_[0])
    scritto(t, "nuova", n=2, secondi=1); lancia("nuova"); scritto(t, "nuova", n=3, secondi=1); a_ = monta("nuova"); ok(f"scena aggiunta e mai cercata: lo stesso {a_}", len(a_) == 1 and "scena 3" in a_[0] and json.loads((t / "uscite/nuova/scheda.json").read_text())["vuote"] == [])
    d = copione(n=1) | {"formato": "lungo"}; d["scene"] = [{"tipo": "titolo", "titolo": f"Scena uno {i}", "secondi": .5, "cerca": f"uno {i}"} for i in range(1, 43)]; (t / "progetti/lungo").mkdir(); (t / "progetti/lungo/video.json").write_text(json.dumps(d)); c, o = lancia("lungo"); a_ = monta("lungo"); ok(f"42 scene, montate davvero: nessuna vuota {stato('lungo')} {a_[:2]}", stato("lungo")[0] == [] and stato("lungo")[3] == 42 and json.loads((t / "uscite/lungo/scheda.json").read_text())["vuote"] == [] and not a_)
    # il video vero: una scena sola con immagine, tre ripetute
    scritto(t, "vista"); (t / "uscite/immagini").write_text("una"); lancia("vista"); studio.monta("vista"); x = json.loads((t / "uscite/vista/scheda.json").read_text())["descrizione"]; ok(f"descrizione: l'autore una volta sola {x!r}", x.count("curid=") == 1); f = t / "uscite/vista/video.mp4"; lungo = float(visto(f)["format"]["duration"]); quadri = []
    for i in range(4):
        q = t / f"q{i}.png"; ff("-ss", f"{lungo * (i + .5) / 4:.2f}", "-i", f, "-frames:v", "1", "-vf", "scale=270:-2", q); quadri.append(q); foto and shutil.copy(q, foto / f"montaggio_scena_{i + 1}.png")
    def lontani(x, y):
        s = subprocess.run(["ffmpeg", "-i", str(x), "-i", str(y), "-lavfi", "crop=iw:ih*.25:0:0[a];[1:v]crop=iw:ih*.25:0:0[b];[a][b]psnr", "-f", "null", "-"], capture_output=True, text=True).stderr; return re.search(r"average:([\d.]+|inf)", s)[1]
    z = [lontani(quadri[i], quadri[i + 1]) for i in range(3)]; ok(f"montato: ogni scena ha la foto, tagliata diversa dalla vicina (somiglianza {z}, 30 = uguali)", all(x != "inf" and float(x) < 25 for x in z))
    pieni = [len({colore(q, x, y) for x in (.1, .5, .9) for y in (.05, .2, .9)}) for q in quadri]; ok(f"nessun fotogramma e' solo grafica: colori diversi {pieni}", min(pieni) >= 5)
    mo.terminate(); mo.wait(); ok("nessun errore del montatore", "Traceback" not in (t / "mo.log").read_text()); esito()


def pagina():
    t = C.casa(); (t / "coda/materiale").mkdir(); s = C.Sito(t); import comune, materiale_pagina as mp; mp.LIBERO = 1 << 20
    A, R = t / "coda/materiale", t / "coda/richieste"; p = scritto(t, "tavola"); im = p / "immagini"; im.mkdir()
    G = {"tipo": "grafica", "perche": "Gemini <b>non ha risposto bene"}; F = lambda n, **k: {"tipo": "foto", "fonte": "commons", "titolo": "x", "autore": "Ada", "licenza": "CC0", "file": f"s{n}_commons_0a1b2c3{n}.jpg", "controllata": True} | k
    def metti(d, nome="tavola"):
        (t / f"progetti/{nome}/immagini/fonti.json").write_text(json.dumps({"scene": {str(k): x for k, x in d.items()}}))
    metti({1: F(1), 2: G, 3: F(3), 4: G}); acceso = [True]
    def batti():
        while True:
            comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time(), "montaggio": acceso[0]}, 1); time.sleep(.3)
    threading.Thread(target=batti, daemon=True).start(); time.sleep(.3); fuori_ = s.chiedi("/")
    b, g, _ = s.entra(); vai = lambda via="/v/tavola": (s.libera(), s.web._vista.update(ora=-99), s.chiedi(via, b=b))[2][2]
    coda = lambda: [json.loads(x.read_text()) for x in sorted(R.glob("*.json"))]
    def svuota():
        [x.unlink() for x in (*R.glob("*.json"), *A.iterdir())]
    x = vai(); q = re.search(r'(?s)<section class="allarme vuote".*?</section>', x); q = q[0] if q else ""
    ok("riquadro in cima, prima del filmato, coi numeri e i titoli", "Attenzione, 2 scene vuote" in q and "Scena 2: Scena due" in q and "Scena 4: Scena quattro" in q and x.index("vuote") < x.index('class="guarda'))
    ok("due strade per ogni scena, e una per tutte", q.count(">Riempi automaticamente</button>") == 2 and q.count("Riempi manualmente<input") == 2 and q.count("Riempi automaticamente tutte e 2</button>") == 1); ok("il motivo c'e', senza HTML suo", "&lt;b&gt;non ha risposto" in q and "<b>non ha" not in q)
    ok("in Progetti: il segno", "Scena vuota</span>" in vai("/progetti")); ok("script della pagina giusta, col nonce", 'src="/s/materiale.js"' in x and "materiale.js" not in vai("/aiuto"))
    fa = lambda **m: (s.libera(), s.web._vista.update(ora=-99), s.chiedi("/azione", {"gettone": g, "azione": "immagini", "oggetto": "tavola"} | m, b=b))[2]
    fj = t / "progetti/tavola/immagini/fonti.json"; c_era = fj.read_bytes() if fj.exists() else None; fj.parent.mkdir(exist_ok=True); fj.write_text('{"scene": {}}'); os.utime(fj, (1000, 1000)); f1 = s.web.quadro()["firma"]; os.utime(fj, (2000, 2000)); f2 = s.web.quadro()["firma"]; ok("una scena salvata cambia la firma: la pagina aperta rifa' le immagini", f1 != f2 and f2 == s.web.quadro()["firma"]); fj.write_bytes(c_era) if c_era else fj.unlink()
    r = fa(scena="2"); ok(f"riempi la 2: in fila solo lei {coda()}", r[0] == 303 and [(y["azione"], y.get("scena")) for y in coda()] == [("immagini", 2)])
    x = vai(); ok("mentre cerca: lei aspetta, l'altra si puo' riempire", "Sto cercando" in x and x.count(">Riempi automaticamente</button>") == 1); ok("anche la 4, senza aspettare la 2", fa(scena="4")[0] == 303 and len(coda()) == 2); ok("due volte la stessa: no", fa(scena="4")[0] == 409); svuota()
    r = fa(vuote="tutte"); x = vai(); ok("mentre le cerca tutte: lo dice, senza allarme", "2 scene sono ancora vuote: sto cercando" in x and "Attenzione" not in x); ok("tutte: una richiesta sola, solo le vuote", r[0] == 303 and [(y.get("scena"), y.get("vuote")) for y in coda()] == [(None, True)]); svuota()
    for m in ({"vuote": "si"}, {"vuote": "tutte", "scena": "2"}, {"scena": "9"}, {"vuote": "tutte", "azione": "monta"}):
        ok(f"richiesta storta {m}: no", fa(**m)[0] == 404 and not coda())

    def carica(corpo=b"\xff\xd8\xff" + b"x" * 5000, **h):
        s.libera(); c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20)
        h_ = {"cf-connecting-ip": "198.51.100.9", "Cookie": b, "Origin": "http://localhost:8000", "x-gettone": g, "x-progetto": "tavola", "x-scena": "2", "content-type": "application/octet-stream"} | h
        c.request("POST", "/materiale/carica", corpo, {x: y for x, y in h_.items() if y is not None}); r = c.getresponse(); z = r.status, dict(r.getheaders()), r.read().decode(); c.close(); return z
    vuota = lambda: not list(A.iterdir()) and not coda()
    r = carica(Cookie=None); ok("senza sessione: porta, niente sul disco", '"ok"' not in r[2] and vuota() and s.chiedi("/materiale/carica")[2] == fuori_[2])
    ok("gettone sbagliato", carica(**{"x-gettone": "no"})[0] == 403 and vuota()); ok("altra origine", carica(Origin="https://altro.example")[0] == 403 and vuota()); ok("senza origine", carica(Origin=None)[0] == 403 and vuota())
    ok("tipo sbagliato", carica(**{"content-type": "multipart/form-data"})[0] == 413 and vuota()); ok("vuoto", carica(b"")[0] == 413 and vuota()); ok("a pezzi senza lunghezza", carica(iter([b"x" * 10]))[0] == 413 and vuota())
    x = mp.FOTO_PESO; mp.FOTO_PESO = 4000; ok("troppo grande", carica()[0] == 413 and vuota()); mp.FOTO_PESO = x; ok(f"tetto sotto i 100 MB di Cloudflare {x}", x < 100_000_000)
    for y in ("0", "9", "2;id", "", "-1", "02", "9" * 40):
        ok(f"scena {y[:9]!r}: no", carica(**{"x-scena": y})[0] in (404, 409) and vuota())
    for y in ("nessuno", "../tavola", "", "pubblico", "collegato"):
        ok(f"progetto {y!r}: no", carica(**{"x-progetto": y})[0] == 409 and vuota())
    for y, z in ((b"<svg xmlns='http://www.w3.org/2000/svg'/>", "Non è una foto"), (b"ciao " * 90, "Non è una foto"), (b"\0\0\0\x18ftypheic" + b"\0" * 90, "HEIC"), (b"GIF89a" + b"x" * 90, "Non è una foto"), (b"%PDF-1.7" + b"x" * 90, "Non è una foto")):
        r = carica(y); ok(f"{y[:12]!r}: rifiutato subito, col motivo", r[0] == 415 and z in json.loads(r[2])["testo"] and vuota())
    r = carica(); n = [x.name for x in A.iterdir()]; c = coda(); ok(f"arrivato: file con un nome nostro, in fila per la sua scena {n} {c}", r[0] == 200 and json.loads(r[2])["ok"] and len(n) == 1 and re.fullmatch(r"\d{19}-[0-9a-f]{16}\.file", n[0]) and [(y["azione"], y["scena"], y["materiale"]) for y in c] == [("immagini", 2, n[0][:-5])])
    ok("header su ogni risposta", all(x in {k.lower() for k in r[1]} for x in ("strict-transport-security", "content-security-policy", "x-content-type-options", "referrer-policy", "permissions-policy"))); x = vai(); ok("la pagina: lo preparo", "Preparo quello che hai caricato" in x); ok("la stessa scena due volte: no", carica()[0] == 409 and len(list(A.iterdir())) == 1); ok("un'altra scena si'", carica(**{"x-scena": "4"})[0] == 200); svuota()
    import socket
    c = socket.create_connection(("127.0.0.1", 8000)); c.sendall(f"POST /materiale/carica HTTP/1.1\r\nHost: localhost:8000\r\nCookie: {b}\r\nOrigin: http://localhost:8000\r\nx-gettone: {g}\r\nx-progetto: tavola\r\nx-scena: 2\r\ncf-connecting-ip: 198.51.100.9\r\ncontent-type: application/octet-stream\r\ncontent-length: 90000\r\n\r\n".encode() + b"\xff\xd8\xff" + b"x" * 1000)
    time.sleep(.5); ok("arriva: un file a meta'", len(list(A.glob("*.part"))) == 1); c.close(); time.sleep(.7); ok("staccato: pulito", vuota() and not mp.in_carico)
    mp.in_carico += ["a", "b"]; ok("due insieme al massimo", carica()[0] == 429); mp.in_carico.clear(); x = mp.LIBERO; mp.LIBERO = 1 << 60; ok("disco pieno: detto", carica()[0] == 409 and vuota()); mp.LIBERO = x
    # montatore spento: si dice subito perche', e niente si accumula
    acceso[0] = False; time.sleep(.8)
    for _ in range(12):
        r = carica()
    ok(f"montatore spento: rifiutato col motivo vero, dodici volte, niente sul disco {r[2]}", r[0] == 409 and "spento" in json.loads(r[2])["testo"] and vuota()); acceso[0] = True; time.sleep(.8)
    for k_ in range(10):
        y = A / f"{k_:019d}-{k_:016x}.file"; y.write_bytes(b"x"); os.utime(y, (time.time() - 300,) * 2)
    attesa_ = f"{99:019d}-{99:016x}"; (A / f"{attesa_}.file").write_bytes(b"x"); os.utime(A / f"{attesa_}.file", (time.time() - 300,) * 2); comune.scrivi_json(R / f"{98:019d}-{98:016x}.json", {"azione": "immagini", "oggetto": "tavola", "quando": time.time(), "guardato": False, "scena": 4, "materiale": attesa_}); r = carica(); n = [x.name for x in A.iterdir()]; ok(f"dieci file rimasti da richieste finite male: tolti, si carica; quello ancora in fila resta {len(n)}", r[0] == 200 and len(n) == 2 and f"{attesa_}.file" in n); svuota()
    for k_ in range(10):
        (A / f"{k_:019d}-{k_:016x}.file").write_bytes(b"x")
    r = carica(); ok(f"dieci davvero appena arrivati: aspetta, e il motivo e' quello {r[2]}", r[0] == 429 and "da preparare" in r[2] and len(list(A.iterdir())) == 10); svuota()
    # testo cambiato sotto una foto propria; ripetuta che l'AI non ha guardato per questa scena
    metti({1: F(1), 2: F(1, ripetuta=1, variante=1, controllata=False, perche_no="quota", riprova=True), 3: F(3, fonte="mio", confermare=True), 4: F(4)}); x = vai(); ok("da confermare: detto accanto alla foto; ripetuta non guardata: detto, e si puo' cercare ancora", "Hai cambiato il testo di questa scena" in x and "Non controllata dall'AI: le richieste gratuite di oggi sono finite" in x and "Cerca di nuovo per le ripetute</button>" in x)
    # ripetute
    metti({1: F(1), 2: F(1, ripetuta=True, variante=1), 3: F(3), 4: F(3, fonte="mio")}); x = vai(); ok("ripetuta: detto quale e di chi, e si puo' cambiare", "Immagine ripetuta" in x and "la stessa della scena 1" in x and "La scena 2 usa un'immagine già vista" in x and x.count("Metti la tua<") == 4 and "Foto caricata da te" in x and "Attenzione, scena vuota" not in x and "Scena vuota</span>" not in vai("/progetti"))
    # montata prima con una scena vuota, da caricare: solo con la casella
    metti({1: F(1), 2: G, 3: F(3), 4: F(4)}); u = t / "uscite/tavola"; u.mkdir(); (u / "video.mp4").write_bytes(b"x" * 99); (u / "miniatura.jpg").write_bytes(b"\xff\xd8\xff"); (u / "scheda.json").write_text('{"titolo": "T", "descrizione": "D", "muto": false}'); [os.utime(y, (time.time() - 90,) * 2) for y in (p / "video.json", im / "fonti.json")]
    x = vai(); ok("un video montato prima cosi': riquadro anche li'", "Attenzione, scena vuota" in x and "Scena 2: Scena due" in x and "scena vuota: riempila" in x)
    r = fa(azione="carica"); ok("carica: prima la domanda, con la casella", "Caricare con una scena vuota?" in r[2] and "name='vuote'" in r[2] and "la scena 2 è vuota" in r[2] and not coda()); k = re.search(r'name="conferma" value="([\w-]+)"', r[2])[1]; dice = lambda **m: (s.libera(), s.chiedi("/conferma", {"gettone": g, "conferma": k} | m, b=b))[1]
    r = dice(); ok("senza casella: no", r[0] == 409 and "vuota" in r[2] and not coda()); r = fa(azione="carica"); k = re.search(r'name="conferma" value="([\w-]+)"', r[2])[1]; r = dice(vuote="si"); ok(f"con la casella: in fila, e l'operaio lo sa {coda()}", r[0] == 303 and [(y["azione"], y.get("vuote")) for y in coda()] == [("carica", True)]); svuota()
    # l'immagine c'era, ma al montaggio non si e' aperta: scheda.json lo dice
    metti({1: F(1), 2: F(2), 3: F(3), 4: F(4)}); os.utime(im / "fonti.json", (time.time() - 90,) * 2); (u / "scheda.json").write_text('{"titolo": "T", "descrizione": "D", "muto": false, "vuote": [2]}'); x = vai(); q = re.search(r'(?s)<section class="allarme vuote".*?</section>', x)
    ok("uscita vuota dal montaggio: riquadro, motivo, conto giusto e le due strade", q and "Attenzione, scena vuota" in q[0] and "Scena 2: Scena due" in q[0] and "non si apre" in q[0] and "Riempi manualmente<" in q[0] and ">Riempi automaticamente</button>" in q[0] and "3 su 4 con foto o clip, 1 scena vuota" in x and "4 su 4" not in x)
    r = fa(azione="carica"); ok("e per caricare vuole la casella", "name='vuote'" in r[2] and not coda()); (u / "scheda.json").write_text('{"titolo": "T", "descrizione": "D", "muto": false, "vuote": ["2", null, 7, {}]}'); ok("scheda con roba strana: non conta", "Attenzione, scena vuota" not in vai()); (u / "scheda.json").write_text('{"titolo": "T", "descrizione": "D", "muto": false}'); metti({1: F(1), 2: G, 3: F(3), 4: F(4)}); os.utime(im / "fonti.json", (time.time() - 90,) * 2)
    # gia' su YouTube
    (u / "caricato.json").write_text(json.dumps({"id": "CCCCCCCCCC1", "stato": "private", "fatti": ["miniatura", "sottotitoli"]})); x = vai(); ok("gia' su YouTube e vuota: si riempie, e si dice che online non cambia", "riempire qui non cambia il video online" in x and x.count(">Riempi automaticamente</button>") == 1 and x.count("Riempi manualmente<") == 1 and "Cambia</button>" not in x)
    r = fa(azione="pubblica"); ok("pubblica: la casella", "Va bene così, anche con la scena vuota" in r[2]); ok("le piene online non si toccano", fa(scena="1")[0] in (404, 409) and carica(**{"x-scena": "1"})[0] == 409); r = fa(scena="2"); ok("la vuota si'", r[0] == 303 and coda()[0]["scena"] == 2); svuota()
    os.utime(u / "video.mp4", (time.time() - 60,) * 2); metti({i: F(i) for i in (1, 2, 3, 4)}); x = vai(); ok("riempita dopo il caricamento: dice come rifarlo, da solo no", "Il video su YouTube è ancora quello di prima" in x and "Rifare questo video" in x and "Sostituisci" in x and not coda())
    ok("col bottone per tenere versioni diverse", 'value="tieni"' in x and "tengo versioni diverse" in x)
    r = fa(azione="tieni"); ok(f"tocco: in fila per l'operaio {coda()}", r[0] == 303 and [y["azione"] for y in coda()] == ["tieni"]); ok("con la richiesta in fila il bottone sparisce", 'value="tieni"' not in vai()); svuota()
    (u / "versioni.json").write_text(json.dumps({"fino": time.time() + 5})); x = vai(); ok("tenute: niente allarme, resta detto cosa c'e' online", "ancora quello di prima" not in x and "Tieni versioni diverse" in x and 'value="tieni"' not in x)
    ok("dopo: niente da segnare", fa(azione="tieni")[0] == 409)
    ok("nessun errore nei registri", "Traceback" not in s.schermo.getvalue()); esito()


def servi():
    """Pagina e operaio. Il montatore gira nella parte «occhi», dove c'e' ffmpeg."""
    vera = subprocess.Popen; C.subprocess = type("S", (), {"Popen": staticmethod(lambda a, **k: None if a[-1].endswith("montatore.py") else vera(a, **k)), "run": staticmethod(subprocess.run)}); C.servi()


def leggo(f):
    """Un file che un altro contenitore sta sostituendo: sul disco di Windows per un attimo puo' non esserci."""
    for giro in range(20):
        try:
            return json.loads(f.read_text())
        except (OSError, ValueError):
            if giro == 19:
                raise
            time.sleep(.1)


def occhi():
    from playwright.sync_api import sync_playwright
    t = Path("/dati"); C.casa(t, totp=None, senza_codice=True); (t / "coda/materiale").mkdir(exist_ok=True); (t / "app/immagini.py").write_text(FINTE, "utf-8"); [(t / f"app/{x}.py").write_text(D.LAVORI, "utf-8") for x in ("youtube", "canale", "statistiche", "consigli", "tg")]
    ff("-f", "lavfi", "-i", "testsrc2=s=1600x1200", "-frames:v", "1", t / "uscite/modello.jpg"); ff("-f", "lavfi", "-i", "mandelbrot=s=1200x1600", "-frames:v", "1", "/tmp/mia.jpg"); ff("-f", "lavfi", "-i", "testsrc2=s=720x1280:d=4", "-pix_fmt", "yuv420p", "/tmp/mia.mov"); Path("/tmp/finta.jpg").write_text("ciao " * 500)
    Path("/tmp/telefono.heic").write_bytes(b"\0\0\0\x18ftypheic\0\0\0\0mif1heic" + b"\0" * 900)
    (t / "uscite/immagini").write_text("niente"); (t / "pronto").touch(); a = os.environ | C.amb(t) | {"APP": "/app", "ERRORI_LOG": "/tmp/mo_err.log"}; mo = subprocess.Popen([sys.executable, "/pannello/montatore.py"], env=a, stdout=open("/tmp/mo.log", "w"), stderr=subprocess.STDOUT)
    foto, guai, qui = Path("/foto") if Path("/foto").is_dir() else None, [], "http://localhost:8000"; privato = lambda n: (t / f"uscite/{n}/caricato.json").exists()
    with sync_playwright() as pw:
        br = pw.chromium.launch(); pulisci = lambda: guai.__setitem__(slice(None), [x for x in guai if "404" not in x])      # il progetto appena scritto non era ancora nell'elenco

        def entra(pg):
            for _ in range(80):
                try:
                    pg.goto(qui + "/"); break
                except Exception:
                    time.sleep(.25)
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.click("button"); pg.wait_for_selector("header")
        for giro, (w, h) in enumerate([(412, 915), (1280, 800)]):
            pg = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"}).new_page(); pg.set_default_timeout(40000); parla(pg)

            def vedi(nome):
                pg.wait_for_load_state("load"); largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{w} {nome}: dentro lo schermo ({largo})", largo <= w)
                corti = pg.evaluate("[...document.querySelectorAll('main button,main .bottone')].filter(b=>b.offsetParent&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,80))"); ok(f"{w} {nome}: bottoni da dito {corti[:2]}", w > 500 or not corti)
                foto and pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)
            entra(pg); guai.clear(); pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e))); pg.on("request", lambda r: None if r.url.startswith((qui, "blob:")) else guai.append("fuori: " + r.url))
            n = f"tavola_{w}"; (t / "uscite/immagini").write_text("niente"); scritto(t, n, secondi=1)
            for _ in range(20):                          # l'elenco e' tenuto per un attimo
                if pg.goto(qui + f"/v/{n}").status == 200:
                    break
                time.sleep(.5)
            pulisci(); pg.locator(".ora button[value=tutto]").click(); pg.wait_for_selector(".vuote h2:text('Attenzione, 4 scene vuote')"); pg.wait_for_selector(".ora:has-text('Fermo')"); vedi("1_scene_vuote")
            ok(f"{w} fermo prima del montaggio, niente caricato {pg.locator('.vuote > p').first.inner_text()[-120:]!r}", not (t / f"uscite/{n}/video.mp4").exists() and not privato(n) and "riparte da solo" in pg.locator(".vuote").inner_text())
            alto = pg.evaluate("document.querySelector('.vuote').getBoundingClientRect().top + scrollY"); ok(f"{w} il riquadro sta in alto ({alto:.0f})", alto < 420)
            pg.goto(qui + "/progetti"); ok(f"{w} segno nell'elenco", pg.locator(f"a[href='/v/{n}']").first.locator("xpath=ancestor-or-self::*[self::li or self::article or self::a][1]").inner_text().count("Scena vuota") == 1); vedi("2_elenco"); pg.goto(qui + f"/v/{n}")
            # file che non vanno: detto sotto il bottone
            campo = lambda i: pg.locator(f".vuote .materiale[data-scena='{i}'] input")
            for f_, dice in (("/tmp/telefono.heic", "HEIC"), ("/tmp/finta.jpg", "Non")):
                campo(1).set_input_files(f_); pg.wait_for_selector(f".vuote .materiale[data-scena='1'] .allarme:has-text('{dice}')"); ok(f"{w} {f_}: rifiutato, e il perche' accanto", campo(1).is_enabled())
            vedi("3_file_no"); guai[:] = [x for x in guai if "415" not in x]
            campo(1).focus(); ok(f"{w} da tastiera si vede dove si e'", pg.evaluate("getComputedStyle(document.querySelector('.vuote .materiale label')).outlineStyle") == "solid")
            campo(1).set_input_files("/tmp/mia.jpg"); pg.wait_for_selector(".vuote h2:text('Attenzione, 3 scene vuote')"); ok(f"{w} messa una foto: la scena e' piena, senza ricaricare la pagina a mano", pg.locator("#immagini :text('Foto caricata da te')").count() == 1)
            campo(2).set_input_files("/tmp/mia.mov"); pg.wait_for_selector(".vuote h2:text('Attenzione, 2 scene vuote')"); vedi("4_riempite_due")
            (t / "uscite/immagini").write_text("tutte"); pg.click("button:text-is('Riempi automaticamente tutte e 2')"); pg.wait_for_selector(".vuote", state="detached"); vedi("5_riparte")
            for _ in range(600):
                if privato(n):
                    break
                time.sleep(.2)
            v = json.loads((t / f"progetti/{n}/immagini/fonti.json").read_text())["scene"]; ok(f"{w} piene: riparte da solo, monta e carica privato {[(x['tipo'], x['fonte']) for x in v.values()]}", privato(n) and [x["fonte"] for x in v.values()] == ["mio", "mio", "commons", "commons"] and v["2"]["tipo"] == "clip")
            f = t / f"uscite/{n}/video.mp4"; ok(f"{w} video vero", f.exists() and f.stat().st_size > 50000 or f.read_bytes()[:5]); pg.goto(qui + f"/v/{n}"); pg.wait_for_selector("text=Pronto da guardare"); vedi("6_pronto")
            # la pagina cambia sotto mentre si sceglie il file dal telefono: la foto non si perde
            s_ = f"sceglie_{w}"; scritto(t, s_, n=4, secondi=1); (t / "uscite/immagini").write_text("niente"); time.sleep(2)
            for _ in range(20):
                if pg.goto(qui + f"/v/{s_}").status == 200:
                    break
                time.sleep(.5)
            pulisci(); pg.click("button:text-is('Cerca le immagini')"); pg.wait_for_selector(".vuote h2:text('Attenzione, 4 scene vuote')")
            arrivi = []; pg.on("request", lambda r: arrivi.append(r.url) if r.url.endswith("/materiale/carica") else None); pg.evaluate("window.casa_ = document.querySelector('main')")
            with pg.expect_file_chooser() as fc:
                pg.locator(".vuote .materiale[data-scena='3'] label").click()
            (t / "uscite/immagini").write_text("tutte"); q_ = f"{time.time_ns():019d}-{'e' * 16}"; (t / f"coda/richieste/{q_}.json").write_text(json.dumps({"azione": "immagini", "oggetto": s_, "quando": time.time(), "guardato": False, "scena": 4})); fonti_ = lambda: leggo(t / f"progetti/{s_}/immagini/fonti.json")["scene"]
            for _ in range(100):
                if fonti_()["4"]["tipo"] == "foto":
                    break
                time.sleep(.2)
            pg.wait_for_timeout(5000); fermo_ = pg.evaluate("window.casa_.isConnected"); fc.value.set_files("/tmp/mia.jpg")
            for _ in range(100):
                if fonti_()["3"].get("fonte") == "mio":
                    break
                pg.wait_for_timeout(200)
            ok(f"{w} scelgo la foto mentre un'altra scena si riempie: la pagina aspetta, e la foto arriva {fermo_} {len(arrivi)} {fonti_()['3'].get('fonte')}", fermo_ and len(arrivi) == 1 and fonti_()["3"]["fonte"] == "mio" and fonti_()["4"]["tipo"] == "foto"); pg.wait_for_selector(".vuote h2:text('Attenzione, 2 scene vuote')")
            with pg.expect_file_chooser() as fc:
                pg.locator(".vuote .materiale[data-scena='2'] label").click()
            ok(f"{w} scelta annullata: la pagina riprende ad aggiornarsi", pg.evaluate("inviato") is True and pg.evaluate("document.querySelector('.vuote .materiale input').dispatchEvent(new Event('cancel', {bubbles: true})), inviato") is False)
            # ripetuta: si vede e si cambia
            r = f"ripete_{w}"; scritto(t, r, n=3, secondi=1); (t / "uscite/immagini").write_text("una"); time.sleep(2)
            for _ in range(20):
                if pg.goto(qui + f"/v/{r}").status == 200:
                    break
                time.sleep(.5)
            pulisci(); pg.click("button:text-is('Cerca le immagini')"); pg.wait_for_selector("#immagini .ripetuta"); vedi("7_ripetute"); ok(f"{w} dice quali sono ripetute", "Le scene 2, 3 usano" in pg.locator("#immagini").inner_text() and not pg.locator(".vuote").count())
            pg.locator("#immagini li").nth(1).locator("input[type=file]").set_input_files("/tmp/mia.jpg"); pg.wait_for_selector("#immagini li:nth-child(2) :text('Foto caricata da te')"); ok(f"{w} «Metti la tua» al posto di una ripetuta", "La scena 3 usa" in pg.locator("#immagini").inner_text())
            pg.context.close()
        # senza JavaScript: il riempimento automatico funziona lo stesso
        pg = br.new_context(viewport={"width": 412, "height": 915}, java_script_enabled=False, extra_http_headers={"cf-connecting-ip": "192.0.2.77"}).new_page(); pg.set_default_timeout(20000); entra(pg)
        n = "senza_js"; p = scritto(t, n); (t / "uscite/immagini").write_text("niente"); subprocess.run([sys.executable, str(t / "app/immagini.py"), n], env=a, stdout=subprocess.DEVNULL); (t / "uscite/immagini").write_text("tutte"); 
        for _ in range(20):
            if pg.goto(qui + f"/v/{n}").status == 200:
                break
            time.sleep(.5)
        foto and pg.screenshot(path=foto / "412_8_senza_js.png", full_page=True); ok("senza JavaScript: detto, e il bottone automatico c'e'", "serve JavaScript" in pg.content()); pg.click(".vuote li:first-of-type button"); vuote = 9
        for _ in range(60):
            pg.goto(qui + f"/v/{n}"); vuote = pg.locator(".vuote li").count()
            if vuote == 3:
                break
            time.sleep(.5)
        ok(f"senza JavaScript: «Riempi automaticamente» riempie solo la sua {vuote}", vuote == 3)
        ok(f"nessun errore in pagina, niente fuori casa {guai[:3]}", not guai)
    mo.terminate(); ok("nessun errore del montatore", "Traceback" not in Path("/tmp/mo.log").read_text()); ok("nessun file lasciato in giro", not list((t / "coda/materiale").iterdir()) and not list((t / "coda/montaggio/foto").iterdir())); esito()


def fuori():
    os.environ.setdefault("PARTI", "file video pagina occhi"); os.environ.setdefault("TEMPO", "900"); C.fuori(__file__)


if __name__ == "__main__":
    try:
        {"file": file_, "video": video, "pagina": pagina, "occhi": occhi, "servi": servi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
    except Exception:
        import traceback
        traceback.print_exc(); sys.exit(1)
