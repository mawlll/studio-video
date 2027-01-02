"""Collaudo di app/instagram.py (app/tiktok.py con un'altra rete) e del riuso della copia pulita: Buffer finto in processo, senza rete ne' account.
docker run --rm --network none -v ./app:/app:ro -v ./tests:/tests:ro --entrypoint python <immagine studio> /tests/collaudo_instagram.py"""
import hashlib, json, os, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "/app")
T = Path(tempfile.mkdtemp())
os.environ |= {"COLLEGAMENTI": str(T / "chiavi"), "SEGRETI": str(T / "chiavi"), "PROGETTI": str(T / "p"), "USCITE": str(T / "u")}
for x in ("chiavi", "p", "u"):
    (T / x).mkdir()
sys.path.insert(1, str(Path(__file__).parent))
import ai, chiavi, instagram, tiktok, tiktok_copia
from buffer_finto import ADESSO, ALTRO, CANALE, CANALE_IG, CHIAVE, Buffer
chiavi.aggiungi("buffer", "Buffer", "gratuita", chiavi.sigilla(chiavi.pubblica(), CHIAVE, "buffer"))
esiti = []


def ok(cosa, v, visto=""):
    esiti.append(bool(v))
    if not v:
        print("ROSSO", cosa, "|", str(visto)[-500:], flush=True)


class Banco(Buffer):
    def __init__(s, canali=(CANALE, CANALE_IG, ALTRO), descrizione="Riga uno.", peso=None, tag=("faro",), **modo):
        s.d = Path(tempfile.mkdtemp(dir=T))
        o = s.d / "u/v"; o.mkdir(parents=True)
        contenuto = b"FILMATO" * 1000
        (o / "video.mp4").write_bytes(b"ORIGINALE"); (o / "tiktok.mp4").write_bytes(contenuto)
        (o / "tiktok_copia.json").write_text(json.dumps({"da": hashlib.sha256(b"ORIGINALE").hexdigest(), "file": "tiktok.mp4", "sha": hashlib.sha256(contenuto).hexdigest(), "tolte": [],
            "larghezza": 1080, "altezza": 1920, "secondi": 30.0, "video_codec": "h264", "audio_codec": "aac", "fps": 30.0, "peso": peso or len(contenuto), "titolo": "Titolo", "descrizione": descrizione, "tag": list(tag), "lingua": "it"}))
        (s.d / "s").mkdir()
        for f in ("collegamenti.json", "operaio.chiave"):
            (s.d / "s" / f).write_bytes((T / "chiavi" / f).read_bytes())
        super().__init__(canali, **modo)

    def __call__(s, *a, programma="instagram"):
        r = subprocess.run([sys.executable, f"/app/{programma}.py", *a], capture_output=True, text=True, timeout=90, env=os.environ | {
            "PYTHONPATH": "/app", "TIKTOK_BASE": s.base, "TIKTOK_CARICO": s.base + "/uploads", "USCITE": str(s.d / "u"), "COLLEGAMENTI": str(s.d / "s"), "TIKTOK_GIRI": "0,0"})
        t = r.stdout + r.stderr
        tutto = t + "".join(f.read_text("utf-8", "replace") for f in (s.d / "u").rglob("*.json"))
        ok(f"{a}: niente traceback ne' chiave", "Traceback" not in t and CHIAVE not in tutto, t)
        return r.returncode, t

    def fatti(s, rete="instagram"):
        f = s.d / f"u/{rete}_fatti.json"
        return json.loads(f.read_text("utf-8")) if f.is_file() else {}
    stato = property(lambda s: s.fatti().get("v", {}).get("stato"))
    mandati = property(lambda s: [v["i"] for n, v in s.arrivi if n == "createPost"])

    def cambia(s, **k):
        (s.d / "u/instagram_fatti.json").write_text(json.dumps({n: v | k for n, v in s.fatti().items()}))


VIA = ("pubblica", "v", "--si")
ok("due programmi, due registri; TikTok come prima", (tiktok.NOME, instagram.NOME, tiktok.FATTI.name, instagram.FATTI.name, instagram.SCELTO.name) == ("TikTok", "Instagram", "tiktok_fatti.json", "instagram_fatti.json", "instagram_canale.json"))

b = Banco(tag=("a1", "b2", "c3", "d4", "e5", "f6", "g7")); r = b(*VIA)
if not b.mandati: sys.exit(f"niente createPost: {r} {b.arrivi[-3:]}")
v = b.mandati[0]
ok("parte subito sul canale Instagram", r[0] == 0 and v["channelId"] == "ig_1" and v["mode"] == "shareNow" and v["schedulingType"] == "automatic" and b.stato == "in_corso", (r, v))
ok("Reel, anche nel feed, con l'etichetta AI", v["metadata"] == {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}}, v["metadata"])
ok("al massimo 5 hashtag, entro 2200, nessun invito", v["text"].count("#") == 5 and len(v["text"]) <= 2200 and "iscriv" not in v["text"].lower(), v["text"])
ok("il file e' la stessa copia di TikTok", b.file["f1"][0] == b"FILMATO" * 1000)
ok("segno e registro suoi", (b.d / "u/v/instagram_mandato.json").is_file() and not (b.d / "u/tiktok_fatti.json").exists() and not (b.d / "u/v/tiktok_mandato.json").exists())
r = b(*VIA, "--guardato"); ok("mai due volte", r[0] == 1 and "mandato su Instagram" in r[1] and b.creati == 1, r)
r = b(*VIA, programma="tiktok"); ok("su TikTok va comunque, a parte", r[0] == 0 and b.creati == 2 and b.mandati[1]["channelId"] == "can_1" and b.mandati[1]["metadata"] == {"tiktok": {"isAiGenerated": True}}, r)
b.cambia(dopo=0); b.post[0].update(status="sent", externalLink="https://www.instagram.com/reel/Abc_1-/"); b("stati")
ok("pubblicato, col collegamento", b.stato == "pubblicato" and b.fatti()["v"]["link"].endswith("/reel/Abc_1-/"), b.fatti())
b = Banco(); b.nasce["externalLink"] = "https://www.tiktok.com/@a/video/1"; b(*VIA); ok("collegamento di un'altra rete: scartato", b.fatti()["v"]["link"] == "", b.fatti())

b = Banco(descrizione="x" * 5000); r = b(*VIA); ok("descrizione lunga: accorciata a 2200", r[0] == 0 and len(b.mandati[0]["text"].encode("utf-16-le")) // 2 <= 2200, len(b.mandati[0]["text"]))
b = Banco(peso=301 << 20); r = b(*VIA); ok("oltre 300 MB: no", r[0] == 1 and "300 MB" in r[1] and not b.arrivi, r)
b = Banco(canali=(CANALE, ALTRO)); r = b(*VIA); ok("senza canale Instagram: detto, niente parte", r[0] == 1 and "nessun canale Instagram" in r[1] and b.creati == 0 and b.fatti() == {}, r)
for cambio, p in (({"type": "profile"}, "profilo personale"), ({"isDisconnected": True}, "scollegato"), ({"metadata": {"defaultToReminders": True}}, "notifica"), ({"metadata": None}, "notifica")):
    b = Banco(canali=(CANALE, CANALE_IG | cambio)); r = b(*VIA); ok(f"canale {cambio}: {p}", r[0] == 1 and p in r[1] and b.creati == 0, r)
b = Banco(createPost={"data": {"createPost": {"__typename": "LimitReachedError", "message": "pieno"}}}); r = b(*VIA); ok("coda di Buffer piena: detto, niente segno", r[0] == 1 and "10 video in attesa" in r[1] and b.fatti() == {}, r)

q = ADESSO(7200); b = Banco(); b.nasce["status"] = "scheduled"; r = b("pubblica", "v", f"--data={q}", "--si")
ok("programmato", r[0] == 0 and b.stato == "programmato" and b.mandati[0]["dueAt"] == q, r)
r = b("annulla", "v", "--si"); ok("annullato", r[0] == 0 and b.stato == "annullato" and not b.post, r)

for m in ("perdi", 502):
    b = Banco(createPost=m); r = b(*VIA); ok(f"{m}: esito ignoto", r[0] == 1 and b.stato == "invio" and "Instagram" in r[1], r)
    b.modo = {}
    for x in (VIA, (*VIA, "--guardato")):
        r = b(*x); ok(f"{m}: mai rimandato", r[0] == 1 and b.creati == 1, r)
    b.cambia(ora=int(time.time()) - 700)
    if m == 502:
        r = b("sblocca", "v", "assente", "--si"); ok("sbloccato dopo aver cercato", r[0] == 0 and b.fatti() == {}, r)
    else:
        b("stati"); ok("ritrovato dal file", b.stato == "in_corso", b.fatti())

# «Prova» in Collegamenti: con il solo Instagram la chiave va bene
for canali, p, si in (((CANALE_IG,), "Canale Instagram: «Prova IG»", True), ((CANALE, CANALE_IG), "Canale TikTok", True), ((ALTRO,), "nessun canale TikTok", False)):
    b = Banco(canali=canali)
    tiktok.BASE = b.base
    for m in (tiktok, instagram):
        m._chiave.clear()
    try:
        x, bene = ai.prova(next(v["id"] for v in chiavi.elenco() if v["servizio"] == "buffer")), True
    except Exception as e:
        x, bene = str(e), False
    ok(f"prova con {[c['service'] for c in canali]}: {p}", bene is si and p in x, x)

# il tetto di 5 hashtag di Instagram vale anche coi blocchi di «Descrizioni»; TikTok come prima
d = {"titolo": "Titolo", "descrizione": "Riga.", "tag": ["a1", "uno", "c3", "d4", "e5", "f6"], "lingua": "it", "rete": "Instagram"}
T_ = instagram.tiktok_testo
x = T_.testo(d | {"blocchi": (["#Uno"], ["#due https://e.invalid/p#ancora n. #1"])})
ok("5 in tutto coi blocchi, senza doppioni", x.count("#Uno") == 1 and x.endswith("#a1 #c3 #d4"), x)
ok("TikTok: blocchi a parte, come prima", T_.testo(d | {"rete": "TikTok", "blocchi": ((), ["#due"])}).endswith("#a1 #uno #c3 #d4 #e5"))
ok("5 nei soli blocchi: nessun automatico", "#a1" not in T_.testo(d | {"blocchi": ((), ["#g #h #i #l #m"])}))
try:
    x = T_.testo(d | {"blocchi": (["#g #h #i"], ["#l #m #n"])})
except T_.Storto as e:
    x = str(e)
ok("6 nei soli blocchi: detto, non si manda", "al massimo 5" in x, x)

# la copia pulita si rifa' solo se serve
o = Banco().d / "u/v"; vero = o / "video.mp4"
ok("copia di prima: vale", tiktok_copia.pronta(o, vero, 0))
ok("testo cambiato dopo: no", not tiktok_copia.pronta(o, vero, time.time() + 60))
(o / "tiktok.mp4").write_bytes(b"ALTRO"); ok("file cambiato: no", not tiktok_copia.pronta(o, vero, 0))
print(f"{sum(esiti)}/{len(esiti)} verdi")
sys.exit(not all(esiti))
