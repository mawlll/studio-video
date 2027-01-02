"""Collaudo di app/tiktok.py e app/tiktok_copia.py: Buffer finto in processo, video veri montati qui, senza rete ne' account.
docker run --rm --network none -v ./app:/app:ro -v ./tests:/tests:ro --entrypoint python <immagine studio> /tests/collaudo_tiktok.py"""
import base64, contextlib, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, "/app")
T = Path(tempfile.mkdtemp())
os.environ |= {"COLLEGAMENTI": str(T / "chiavi"), "SEGRETI": str(T / "chiavi"), "PROGETTI": str(T / "p"), "USCITE": str(T / "u")}
for x in ("chiavi", "p", "u", "vuoto"):
    (T / x).mkdir()
sys.path.insert(1, str(Path(__file__).parent))
import ai, buffer_schema, chiavi, tiktok, tiktok_copia
from buffer_finto import ADESSO, ALTRO, CANALE, CHIAVE, Buffer, limiti
chiavi.aggiungi("buffer", "Buffer", "gratuita", chiavi.sigilla(chiavi.pubblica(), CHIAVE, "buffer"))
esiti = []


def ok(cosa, v, visto=""):
    esiti.append(bool(v))
    if not v:
        print("ROSSO", cosa, "|", str(visto)[-500:], flush=True)


class Banco(Buffer):
    """Buffer finto (buffer_finto.py) e una cartella uscite/ sua. `modo[radice]`: cosa fare di quella richiesta: "perdi" (eseguita, risposta persa), un codice http, o la risposta intera."""
    def __init__(s, canali=(CANALE, ALTRO), **modo):
        s.programma, s.d = "/app/tiktok.py", Path(tempfile.mkdtemp(dir=T))
        (s.d / "u").mkdir()
        super().__init__(canali, **modo)

    def progetto(s, nome="v", contenuto=b"FILMATO" * 1000, **k):
        o = s.d / "u" / nome; o.mkdir(exist_ok=True)
        (o / "video.mp4").write_bytes(b"ORIGINALE"); (o / "tiktok.mp4").write_bytes(contenuto)
        d = {"da": hashlib.sha256(b"ORIGINALE").hexdigest(), "file": "tiktok.mp4", "sha": hashlib.sha256(contenuto).hexdigest(), "tolte": [], "larghezza": 1080, "altezza": 1920, "secondi": 30.0,
             "video_codec": "h264", "audio_codec": "aac", "fps": 30.0, "peso": len(contenuto), "titolo": "Titolo", "descrizione": "Riga uno.", "tag": ["faro"], "lingua": "it"} | k
        (o / "tiktok_copia.json").write_text(json.dumps(d))
        return s

    fatti = property(lambda s: json.loads((s.d / "u/tiktok_fatti.json").read_text("utf-8")) if (s.d / "u/tiktok_fatti.json").is_file() else {})
    stato = property(lambda s: s.fatti.get("v", {}).get("stato"))

    def cambia(s, **k):
        (s.d / "u/tiktok_fatti.json").write_text(json.dumps({n: v | k for n, v in s.fatti.items()}))

    def __call__(s, *a, **amb):
        p = s.base
        if "COLLEGAMENTI" not in amb and not (s.d / "s").exists():      # la scelta del canale e' di ogni banco: archivio copiato
            (s.d / "s").mkdir()
            for f in ("collegamenti.json", "operaio.chiave"):
                (s.d / "s" / f).write_bytes((T / "chiavi" / f).read_bytes())
        r = subprocess.run([sys.executable, s.programma, *a], capture_output=True, text=True, timeout=90, env=os.environ | {
            "PYTHONPATH": "/app", "TIKTOK_BASE": p, "TIKTOK_CARICO": p + "/uploads", "USCITE": str(s.d / "u"), "COLLEGAMENTI": str(s.d / "s"), "TIKTOK_GIRI": "0,0"} | amb)
        t = r.stdout + r.stderr
        tutto = t + "".join(f.read_text("utf-8", "replace") for f in (s.d / "u").rglob("*.json"))
        ok(f"{a}: niente traceback ne' chiave", "Traceback" not in t and CHIAVE not in tutto and "Zq7Zq7" not in tutto, t)
        return r.returncode, t


VIA = ("pubblica", "v", "--si")


def normale():
    b = Banco().progetto(); r = b(*VIA)
    v = next(x for n, x in b.arrivi if n == "createPost")["i"]
    ok("parte subito", r[0] == 0 and b.stato == "in_corso" and "IN CORSO" in r[1], r)
    ok("automatico, subito, etichetta AI", v["schedulingType"] == "automatic" and v["mode"] == "shareNow" and "dueAt" not in v and v["metadata"] == {"tiktok": {"isAiGenerated": True}}, v)
    ok("canale e file giusti", v["channelId"] == "can_1" and v["assets"] == [{"video": {"id": b.post_asset, "metadata": {"thumbnailOffset": 1500}}}], v)
    ok("a Buffer arriva proprio il file", b.file["f1"][0] == b"FILMATO" * 1000)
    a = next(x for n, x in b.arrivi if n == "apre")
    ok("apertura tus: nome neutro, organizzazione, nessun byte", a == {"filename": "video.mp4", "organizationId": "org_1", "lungo": 7000, "corpo": 0, "tus": "1.0.0"}, a)
    ok("testo", v["text"] == "Titolo\n\nRiga uno.\n\nSeguimi per il prossimo video.\n\n#faro", v["text"])
    for x in (VIA, (*VIA, "--guardato")):
        r = b(*x); ok("mai due volte", r[0] == 1 and "gia'" in r[1] and b.creati == 1, r)
    n = len(b.arrivi); r = b("stati"); ok("«stati» prima del tempo: nessuna richiesta", r[0] == 0 and len(b.arrivi) == n, r)
    b.cambia(dopo=0); b.post[0].update(status="sent", externalLink="https://www.tiktok.com/@prova/video/1"); r = b("stati")
    ok("poi pubblicato, col collegamento", b.stato == "pubblicato" and b.fatti["v"]["link"].endswith("/video/1"), r)
    n = len(b.arrivi); b("stati"); ok("finito: non si chiede piu' niente", len(b.arrivi) == n)
    b = Banco().progetto(); b.nasce["status"] = "error"; b.nasce["error"] = {"message": f"Video refused {CHIAVE} https://x.y/z"}; r = b(*VIA)
    ok("errore di TikTok: detto, senza chiave ne' indirizzi", r[0] == 1 and b.stato == "errore" and "Video refused [tolto] [tolto]" in b.fatti["v"]["testo"], (r, b.fatti))
    r = b(*VIA); ok("dopo un errore serve la conferma", r[0] == 1 and b.creati == 1, r)
    b.nasce = {"status": "sent", "schedulingType": "automatic", "error": None}; r = b(*VIA, "--guardato"); ok("confermato: si rifa'", r[0] == 0 and b.stato == "pubblicato" and b.creati == 2, r)
    b = Banco().progetto(); b.nasce["externalLink"] = "https://male.example/x"; b(*VIA); ok("collegamento strano: scartato", b.fatti["v"]["link"] == "", b.fatti)
    n = len(b.arrivi)
    for x in (("pubblica", "v"), ("pubblica", "../v", "--si"), ("pubblica", "v", "--si", "--boh"), ("annulla", "v"), ("sblocca", "v", "assente")):
        r = b(*x); ok(f"{x}: niente", r[0] == 1 and len(b.arrivi) == n, r)


def a_pezzi():
    b = Banco().progetto(contenuto=os.urandom(2_500_000)); r = b(*VIA, TIKTOK_PEZZO="1000000")
    ok("file grande a pezzi", r[0] == 0 and b.giri == [1_000_000, 2_000_000, 2_500_000] and hashlib.sha256(b.file["f1"][0]).hexdigest() == json.loads((b.d / "u/v/tiktok_copia.json").read_text())["sha"], (r, b.giri))
    ok("percentuali per la barra", "95%" in r[1].splitlines(), r[1][-200:])
    b = Banco(taglia=True).progetto(contenuto=os.urandom(3_000_000)); r = b(*VIA); ok("invio del file interrotto: niente segno, si puo' rifare", r[0] == 1 and b.fatti == {} and b.creati == 0 and "non e' uscito niente" in r[1], r)
    b.modo = {}; r = b(*VIA); ok("e rifatto va", r[0] == 0 and b.creati == 1, r)
    b = Banco(dove="https://altrove.example/f").progetto(); r = b(*VIA); ok("indirizzo di altri: la chiave non ci va", r[0] == 1 and "altro indirizzo" in r[1] and b.fatti == {}, r)
    for c, p in ((401, "rifiuta la chiave"), (403, "permessi"), (413, "pesante"), (415, "formato"), (422, "leggere"), (429, "troppe richieste"), (503, "503")):
        b = Banco(apre=c).progetto(); r = b(*VIA); ok(f"caricamento {c}", r[0] == 1 and p in r[1] and b.fatti == {} and b.creati == 0, r)
    b = Banco().progetto(); b.video = {"width": 1920, "height": 1080, "durationMs": 9000}; r = b(*VIA); ok("Buffer lo vede orizzontale: fermo", r[0] == 1 and b.creati == 0 and b.fatti == {}, r)


def programmato():
    q = ADESSO(7200); b = Banco().progetto(); b.nasce["status"] = "scheduled"; r = b("pubblica", "v", f"--data={q}", "--si")
    v = next(x for n, x in b.arrivi if n == "createPost")["i"]
    ok("programmato", r[0] == 0 and b.stato == "programmato" and v["mode"] == "customScheduled" and v["dueAt"] == q and b.fatti["v"]["quando"] == q, (r, v))
    ok("limite chiesto per quel giorno", next(x for n, x in b.arrivi if n == "dailyPostingLimits")["i"]["date"] == q)
    n = len(b.arrivi); b.cambia(dopo=0); b("stati"); ok("prima dell'ora non si chiede", len(b.arrivi) == n)
    r = b("annulla", "v", "--si"); ok("annullato", r[0] == 0 and b.stato == "annullato" and not b.post, r)
    r = b("annulla", "v", "--si"); ok("due volte no", r[0] == 1 and "niente da annullare" in r[1], r)
    r = b("pubblica", "v", f"--data={q}", "--si"); ok("poi si puo' rimandare", r[0] == 0 and b.creati == 2 and len(b.post) == 1, r)
    b.modo["deletePost"] = "perdi"; r = b("annulla", "v", "--si"); ok("risposta persa: non si dice annullato", r[0] == 1 and b.stato == "programmato" and "ripetere" in r[1], r)
    b.modo = {}; r = b("annulla", "v", "--si"); ok("ripetuto: non c'e' piu', annullato", r[0] == 0 and b.stato == "annullato", r)
    b = Banco().progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.post[0]["status"] = "sent"; r = b("annulla", "v", "--si")
    ok("gia' uscito: troppo tardi, e non si cancella", r[0] == 1 and b.stato == "pubblicato" and len(b.post) == 1 and "troppo tardi" in r[1], r)
    b = Banco().progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.cambia(quando=ADESSO(-600)); b.post.clear(); r = b("annulla", "v", "--si")
    ok("sparito dopo l'ora: non e' «annullato»", r[0] == 1 and b.stato == "errore", (r, b.fatti))
    b = Banco().progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.cambia(quando=ADESSO(-600), dopo=0); b.post[0].update(status="error", error={"message": "Token expired"}); b("stati")
    ok("all'ora giusta si guarda com'e' finita", b.stato == "errore" and "Token expired" in b.fatti["v"]["testo"], b.fatti)
    for stato in ("draft", "needs_approval", "error"):
        b = Banco().progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.post[0]["status"] = stato; r = b("annulla", "v", "--si")
        ok(f"annulla, in Buffer e' {stato}: si toglie, non «troppo tardi»", r[0] == 0 and b.stato == "annullato" and not b.post and "troppo tardi" not in r[1], (r, b.fatti))
    b = Banco().progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.post[0]["status"] = "draft"; b.modo["deletePost"] = 500; r = b("annulla", "v", "--si")
    ok("bozza che non si toglie: si dice di farlo a mano", r[0] == 1 and b.stato == "errore" and len(b.post) == 1 and "a mano" in r[1] and "troppo tardi" not in r[1], (r, b.fatti))
    b = Banco().progetto(); r = b("pubblica", "v", f"--data={ADESSO(200)}", "--si"); ok("troppo vicina: detto perche'", r[0] == 1 and "almeno 5 minuti" in r[1], r)
    for d in (ADESSO(60), ADESSO(-60), ADESSO(400 * 86400), "domani", "2027-02-31T00:00:00Z"):
        b = Banco().progetto(); r = b("pubblica", "v", f"--data={d}", "--si"); ok(f"data {d}: no", r[0] == 1 and not b.arrivi and "data" in r[1], r)


def perso():
    """Programmato dall'esito ignoto: «annulla» prima lo cerca, e toglie solo quello che trova."""
    q = ADESSO(7200)
    def dopo(**modo):
        b = Banco(**modo).progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.modo = {}; return b
    b = dopo(createPost="perdi"); r = b("annulla", "v", "--si"); ok("ritrovato e tolto", r[0] == 0 and b.stato == "annullato" and not b.post, r)
    b = dopo(createPost=500); r = b("annulla", "v", "--si"); ok("non c'e' ancora: resta ignoto", r[0] == 1 and b.stato == "invio" and "non si trova ancora" in r[1], r)
    b.cambia(ora=int(time.time()) - 700); b.modo = {"posts": NON_TROVA}; r = b("annulla", "v", "--si"); ok("la ricerca non va: resta ignoto", r[0] == 1 and b.stato == "invio" and "esito ignoto" in r[1], r)
    b.modo = {"posts": 500}; r = b("annulla", "v", "--si"); ok("Buffer giu': resta ignoto", r[0] == 1 and b.stato == "invio" and "esito ignoto" in r[1], r); b.modo = {}
    b.cambia(quando=ADESSO(-5)); r = b("annulla", "v", "--si"); ok("l'ora e' passata: non si dice tolto", r[0] == 1 and b.stato == "invio" and "guardare su TikTok" in r[1], r); b.cambia(quando=q)
    r = b("annulla", "v", "--si"); ok("cercato fino in fondo dopo dieci minuti: non c'e'", r[0] == 0 and b.stato == "annullato", r)
    b = dopo(createPost="perdi"); r = b("sblocca", "v", "presente", "--si"); ok("«c'e'» prima dell'ora: e' in coda, non pubblicato", r[0] == 0 and b.stato == "programmato", (r, b.fatti))
    r = b("annulla", "v", "--si"); ok("e si puo' ancora annullare", r[0] == 0 and b.stato == "annullato" and not b.post, r)
    b = dopo(createPost=500); r = b("sblocca", "v", "presente", "--si"); ok("«c'e'» prima dell'ora ma non in Buffer: resta in sospeso", r[0] == 1 and b.stato == "invio" and "non e' ancora arrivata" in r[1], (r, b.fatti))
    b.cambia(quando=ADESSO(-5)); r = b("sblocca", "v", "presente", "--si"); ok("«c'e'» a ora passata: pubblicato", r[0] == 0 and b.stato == "pubblicato", r)
    b = Banco(createPost="perdi").progetto(); b(*VIA); b.modo = {}; r = b("annulla", "v", "--si"); ok("uscita immediata dall'esito ignoto: non si annulla", r[0] == 1 and b.stato == "invio" and "niente da annullare" in r[1], r)


def confermato():
    """Solo sul canale visto da chi ha confermato."""
    b = Banco().progetto(); r = b(*VIA, "--canale=can_9"); ok("un altro canale: no", r[0] == 1 and "non e' piu' quello della conferma" in r[1] and b.creati == 0 and not (b.d / "s/tiktok_canale.json").exists(), r)
    for x in (("--canale=",), ("--canale=../x",), ("--canale=can_1", "--canale=can_2")):
        n = len(b.arrivi); r = b(*VIA, *x); ok(f"{x}: niente", r[0] == 1 and len(b.arrivi) == n, r)
    r = b(*VIA, "--canale=can_1"); ok("quello giusto: va", r[0] == 0 and b.creati == 1, r)


UNEXP = {"data": {"createPost": {"__typename": "UnexpectedError", "message": "boh"}}}
MEZZA = {"data": None, "errors": [{"message": "x", "path": ["createPost", "post", "externalLink"], "extensions": {"code": "NOT_FOUND"}}]}


def ignoto():
    for m in ("perdi", 502, 500, UNEXP, MEZZA, {"data": {"createPost": None}}, {"data": None, "errors": [{"message": "x", "extensions": {"code": "UNEXPECTED"}}]}):
        nome = m if isinstance(m, (str, int)) else json.dumps(m)[:60]
        b = Banco(createPost=m).progetto(); r = b(*VIA)
        ok(f"{nome}: esito ignoto", r[0] == 1 and b.stato == "invio" and "esito ignoto" in r[1] and "guardare" in r[1], r)
        b.modo = {}
        for x in (VIA, (*VIA, "--guardato")):
            r = b(*x); ok(f"{nome}: mai rimandato", r[0] == 1 and b.creati == 1 and "ignoto" in r[1], r)
        r = b("sblocca", "v", "assente", "--si"); ok("sblocca: troppo presto", r[0] == 1 and "troppo presto" in r[1], r)
        b.cambia(ora=int(time.time()) - 700)
        if m == "perdi":
            r = b("stati"); ok("ritrovato dal numero del file", b.stato == "in_corso" and b.fatti["v"]["post"] == "post_1", r)
        else:
            r = b("stati"); ok("non trovato: resta ignoto", b.stato == "invio" and "non si trova" in b.fatti["v"]["testo"], r)
            r = b("sblocca", "v", "assente", "--si"); ok("sbloccato dopo aver cercato", r[0] == 0 and b.fatti == {}, r)
            r = b(*VIA); ok("e si rimanda", r[0] == 0 and b.creati == 2, r)
    b = Banco(createPost="perdi").progetto(); b(*VIA); b.cambia(ora=int(time.time()) - 700); b.modo = {}; r = b("sblocca", "v", "assente", "--si")
    ok("sblocca «assente» ma c'e': agganciato, non dimenticato", r[0] == 0 and b.stato == "in_corso", r)
    b = Banco(createPost="perdi").progetto(); b(*VIA); b.cambia(ora=int(time.time()) - 700)
    b.modo = {"posts": {"data": {"posts": {"edges": [], "pageInfo": {"hasNextPage": True, "endCursor": "c"}}}}}; r = b("sblocca", "v", "assente", "--si"); ok("elenco non finito: non basta come prova", r[0] == 1 and b.stato == "invio", r)
    b.modo = {}; r = b("sblocca", "v", "presente", "--si"); ok("sblocca «presente»", r[0] == 0 and b.stato == "pubblicato", r)
    b = Banco().progetto(); (b.d / "u/tiktok_fatti.json").write_text(json.dumps({"v": {"stato": "carico", "ora": 1}})); r = b(*VIA); ok("fermato durante il caricamento: si rifa'", r[0] == 0 and b.creati == 1, r)
    (b.d / "u/tiktok_fatti.json").write_text(json.dumps({"v": {"stato": "carico", "ora": 1, "storto": True}})); r = b(*VIA); ok("ma se prima era andata male serve la conferma", r[0] == 1 and b.creati == 1, r)
    for x in ("{", "[]", '{"v": 3}', '{"v": {"stato": "boh", "ora": 1}}', '{"v": {"stato": "invio", "ora": 1}}'):
        (b.d / "u/tiktok_fatti.json").write_text(x); r = b(*VIA); ok(f"registro rovinato {x}: fermo", r[0] == 1 and "rovinato" in r[1] and b.creati == 1, r)


def ucciso():
    b = Banco().progetto(); aspetta, vero = threading.Event(), b.createPost
    def lento(v):
        r = vero(v); aspetta.set(); time.sleep(3); return r
    b.createPost = lento; b("canali")
    p = f"http://127.0.0.1:{b.srv.server_port}"
    amb = os.environ | {"TIKTOK_BASE": p, "TIKTOK_CARICO": p + "/uploads", "USCITE": str(b.d / "u"), "COLLEGAMENTI": str(b.d / "s")}
    q = subprocess.Popen([sys.executable, "/app/tiktok.py", *VIA], env=amb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok("in volo", aspetta.wait(30)); r = b(*VIA); ok("due insieme: il secondo no", r[0] == 1 and "altro comando" in r[1], r)
    q.kill(); q.wait(); b.createPost = vero; r = b(*VIA); ok("ucciso a meta': segno rimasto, nessun doppione", r[0] == 1 and b.stato == "invio" and b.creati == 1, r)


def due_video():
    """Un file lungo che viaggia non deve tenere fermo chi annulla un altro video."""
    b, r = Banco().progetto().progetto("w"), []; b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={ADESSO(7200)}", "--si")
    b.prima_dei_byte = lambda: r.append(b("annulla", "v", "--si")); r.append(b("pubblica", "w", "--si"))
    ok("annullato mentre un altro file viaggia, e il registro tiene tutti e due", [x[0] for x in r] == [0, 0] and (b.stato, b.fatti["w"]["stato"]) == ("annullato", "in_corso") and len(b.post) == 1, (r, b.fatti))


def rifiuti():
    tipo = lambda t, m="motivo loro": {"data": {"createPost": {"__typename": t, "message": m}}}
    for m, p in ((tipo("InvalidInputError"), "motivo loro"), (tipo("LimitReachedError"), "limite di Buffer"), (tipo("NotFoundError"), "motivo loro"), (400, "HTTP 400"), (429, "3 ore"), (401, "chiave"), (403, "permessi"),
                 ({"data": None, "errors": [{"message": "x", "extensions": {"code": "UNAUTHORIZED"}}]}, "chiave")):
        b = Banco(createPost=m).progetto(); r = b(*VIA); ok(f"rifiuto certo: {p}", r[0] == 1 and p in r[1] and b.fatti == {}, r)
        b.modo = {}; r = b(*VIA); ok("e si puo' riprovare", r[0] == 0 and len(b.post) == 1, r)
    for cambio, p in (({"isDisconnected": True}, "scollegato"), ({"isLocked": True}, "bloccato"), ({"isQueuePaused": True}, "in pausa"), ({"metadata": {"defaultToReminders": True}}, "notifica"), ({"metadata": None}, "notifica")):
        b = Banco(canali=[CANALE | cambio]).progetto(); r = b(*VIA); ok(f"canale {p}: niente parte", r[0] == 1 and p in r[1] and not any(n == "apre" for n, _ in b.arrivi) and b.fatti == {}, r)
        r = b("prova"); ok("e la prova lo dice", r[0] == 1 and p in r[1], r)
    b = Banco(canali=[ALTRO]).progetto(); r = b(*VIA); ok("nessun canale TikTok", r[0] == 1 and "nessun canale TikTok" in r[1], r)
    b = Banco(pieno=True).progetto(); r = b(*VIA); ok("limite del giorno", r[0] == 1 and "limite di TikTok" in r[1] and not b.file, r)
    b = Banco(channels="perdi").progetto(); r = b(*VIA); ok("rete giu' prima dell'invio: niente segno", r[0] == 1 and b.fatti == {} and "Non e' partito niente" in r[1], r)
    b = Banco().progetto(); r = b(*VIA, TIKTOK_BASE="http://127.0.0.1:9"); ok("Buffer irraggiungibile", r[0] == 1 and "non si raggiunge" in r[1] and b.fatti == {}, r)
    r = b(*VIA, COLLEGAMENTI=str(T / "vuoto")); ok("chiave mancante", r[0] == 1 and "manca la chiave di Buffer" in r[1] and not b.arrivi, r)
    for k in ({"schedulingType": "notification"}, {"notificationStatus": "notified"}, {"status": "needs_approval"}, {"status": "draft"}):
        b = Banco().progetto(); b.nasce |= k; r = b(*VIA); ok(f"{k}: tolto da Buffer e detto", r[0] == 1 and b.stato == "errore" and not b.post and "L'ho tolto" in b.fatti["v"]["testo"], (r, b.fatti))
    b = Banco(deletePost=500).progetto(); b.nasce["schedulingType"] = "notification"; r = b(*VIA); ok("se non si toglie, si dice", b.stato == "errore" and "a mano" in b.fatti["v"]["testo"], r)
    for k, p in (({"larghezza": 1920, "altezza": 1080}, "verticali"), ({"secondi": 200}, "troppo lungo"), ({"secondi": 2}, "troppo corto"), ({"peso": 2 << 30}, "troppo pesante"), ({"video_codec": "hevc"}, "formato"),
                 ({"da": "0"}, "rimontato"), ({"sha": "0"}, "cambiata"), ({"file": "../../s/x"}, "non torna"), ({"titolo": 3}, "non torna")):
        b = Banco().progetto(**k); r = b(*VIA); ok(f"{p}: fermo prima di mandare", r[0] == 1 and p in r[1] and not b.file and b.fatti == {}, r)
    b = Banco().progetto(); (b.d / "u/v/tiktok_copia.json").unlink(); r = b(*VIA); ok("senza copia", r[0] == 1 and "manca la copia" in r[1] and not b.arrivi, r)
    b = Banco().progetto(); f = b.d / "u/v/tiktok.mp4"; f.unlink(); f.symlink_to(T / "chiavi/operaio.chiave"); r = b(*VIA); ok("un collegamento al posto del video: non parte", r[0] == 1 and "collegamento" in r[1] and not b.file, r)


def scelta():
    due = [CANALE, CANALE | {"id": "can_2", "displayName": "Secondo \u202etrucco"}]
    b = Banco(canali=due).progetto(); r = b(*VIA); ok("due canali: prima si sceglie", r[0] == 1 and "piu' canali" in r[1] and not b.file, r)
    r = b("canali"); x = json.loads(r[1]); ok("elenco", [y["id"] for y in x] == ["can_1", "can_2"] and "\u202e" not in x[1]["nome"] and not any(y["scelto"] for y in x), r)
    r = b("scegli", "can_9"); ok("uno che non c'e'", r[0] == 1, r)
    r = b("scegli", "can_2"); ok("scelto", r[0] == 0 and [y["scelto"] for y in json.loads(b("canali")[1])] == [False, True], r)
    r = b(*VIA); ok("si usa quello", r[0] == 0 and next(v for n, v in b.arrivi if n == "createPost")["i"]["channelId"] == "can_2", r)
    b = Banco(canali=[CANALE]).progetto(); b("canali"); (b.d / "s/tiktok_canale.json").write_text(json.dumps({"id": "can_2", "org": "org_1", "nome": "x"})); r = b(*VIA)
    x = json.loads(b("canali")[1]); p = b("prova"); ok("scelto sparito: si vede col motivo, e la prova non passa all'altro", [(y["id"], y["scelto"], bool(y["intoppo"])) for y in x] == [("can_1", False, False), ("can_2", True, True)] and p[0] == 1 and "non c'e' piu'" in p[1], (x, p))
    ok("quello scelto e' sparito: mai un altro al suo posto", r[0] == 1 and "sceglierne" in r[1] and not b.file, r)
    r = Banco()("prova"); ok("prova", r[0] == 0 and "«Prova»" in r[1] and "Nessun video mandato" in r[1], r)
    b = Banco(); tiktok.BASE = f"http://127.0.0.1:{b.srv.server_port}"; i = chiavi.elenco()[0]
    ok("«Prova» di Collegamenti", "«Prova»" in ai.prova(i["id"]) and i["servizio"] == "buffer")
    for modo, tipo, base in (({}, "rete", "http://127.0.0.1:9"), ({"account": 429}, "troppe", None), ({"account": 401}, "chiave", None), ({"account": 403}, "permesso", None), ({"account": 500}, "rete", None)):
        g = Banco(**modo); tiktok.BASE = base or f"http://127.0.0.1:{g.srv.server_port}"
        try:
            ai.prova(i["id"]); ok(f"prova {tipo}", False)
        except ai.Guasto as x:
            ok(f"prova, guasto di tipo «{tipo}»", x.tipo == tipo, (x.tipo, x))
    tiktok.BASE = f"http://127.0.0.1:{b.srv.server_port}"; b.canali = []
    try:
        ai.prova(i["id"]); ok("senza canale la prova lo dice", False)
    except ai.Guasto as g:
        ok("senza canale la prova lo dice", g.tipo == "permesso" and "nessun canale TikTok" in str(g), g)
    ok("Buffer non scrive testi", "buffer" in chiavi.MUTI)


def schema():
    """Ogni nome sbagliato in una richiesta deve far fallire: se no il finto non prova niente."""
    vero = Path("/app/tiktok.py").read_text("utf-8")
    q = ADESSO(7200)
    VARIANTI = {
        "campi della risposta": (VIA, [("notificationStatus dueAt externalLink error { message }", "notifica_boh dueAt linkEsterno error { testo }")]),
        "tipo d'ingresso": (VIA, [("CreatePostInput!", "PostNuovoInput!")]), "campo in piu'": (VIA, [('"text": parole', '"text": parole, "campoInventato": 1')]),
        "campo in piu' programmato": (("pubblica", "v", f"--data={q}", "--si"), [('{"dueAt": iso(t)}', '{"dueAt": iso(t), "quandoBoh": 1}')]),
        "enum": (VIA, [('"schedulingType": "automatic", "mode"', '"schedulingType": "automatico", "mode"')]), "tipo del dato": (VIA, [('"isAiGenerated": True', '"isAiGenerated": "si"')]),
        "obbligatorio che manca": (VIA, [('"channelId": c["id"], "text"', '"text"')]),
        "campi dei canali": (VIA, [("isDisconnected isLocked isQueuePaused", "staccato bloccato fermo")]), "tipo dei canali": (VIA, [("... on TiktokMetadata", "... on TikTokMetadataBoh")]),
        "argomento di post": (("stati",), [("post(input: {id: $id})", "post(input: {postId: $id})")]), "argomento di deletePost": (("annulla", "v", "--si"), [("deletePost(input: {id: $id})", "deletePost(input: {numero: $id})")]),
        "ordine della ricerca": (("stati",), [('"field": "createdAt", "direction": "desc"', '"campo": "boh", "direction": "giu"')]), "first troppo grande": (("stati",), [("posts(first: 50", "posts(first: 5000")]),
        "filtro della ricerca": (("stati",), [('"channelIds": [v["id_canale"]]', '"canali": 7')])}
    for nome, (comando, cambi) in VARIANTI.items():
        rotto = vero
        for x, y in cambi:
            ok(f"variante «{nome}»: il pezzo da rompere c'e'", x in rotto); rotto = rotto.replace(x, y)
        b = Banco().progetto()
        if comando[0] in ("stati", "annulla"):          # serve gia' qualcosa in ballo
            cercare = "ricerca" in nome or "first" in nome
            b.modo = {"createPost": "perdi"} if cercare else {}; b.nasce["status"] = "scheduled"
            b(*(VIA if cercare else ("pubblica", "v", f"--data={q}", "--si"))); b.cambia(dopo=0, **({} if comando[0] == "annulla" or cercare else {"quando": ADESSO(-600)})); b.modo = {}
        n = b.creati; f = b.d / "tiktok_rotto.py"; f.write_text(rotto); b.programma = str(f); r = b(*comando)
        ok(f"richiesta rotta «{nome}»: rifiutata", r[0] == 1 and "HTTP 400" in r[1] and b.creati == n and any(x == "sbagliata" for x, _ in b.arrivi), (r, b.arrivi[-2:]))
    b = Banco().progetto(); b(*VIA); ok("il programma vero non ne fa di sbagliate", b.creati == 1 and not any(x == "sbagliata" for x, _ in b.arrivi))


NON_TROVA = {"data": None, "errors": [{"message": "x", "extensions": {"code": "NOT_FOUND"}}]}
CODICE = lambda c, **k: {"data": None, "errors": [{"message": "x", "extensions": {"code": c}} | k]}


def altro_conto():
    """La chiave e' stata cambiata con quella di un altro conto: «non trovo» non vuol dire «non c'e'»."""
    q = ADESSO(7200)
    for come in ("NOT_FOUND", "FORBIDDEN"):
        b = Banco().progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.org = "org_2"
        if come == "FORBIDDEN":
            b.modo["post"] = CODICE(come)
        r = b("annulla", "v", "--si"); ok(f"{come}: non si dice annullato", r[0] == 1 and b.stato == "programmato" and "non vede il conto" in r[1] and len(b.post) == 1, r)
        r = b(*VIA); ok(f"{come}: e non si rimanda", r[0] == 1 and b.creati == 1, r)
        b.cambia(quando=ADESSO(-600), dopo=0); r = b("stati"); ok(f"{come}: stati lo dice, senza inventare", r[0] == 0 and b.stato == "programmato" and "non vede il conto" in b.fatti["v"]["testo"] and "non c'è più" not in r[1], r)
        b.cambia(dopo=0, giri=len(tiktok.ATTESE)); b("stati"); r = b(*VIA); ok(f"{come}: alla fine errore, si rifa' solo confermando", b.stato == "errore" and r[0] == 1 and "confermando" in r[1] and b.creati == 1, r)
    b = Banco().progetto(); b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={q}", "--si"); b.org = "org_2"; b("annulla", "v", "--si"); b.org = "org_1"; r = b("annulla", "v", "--si")
    ok("rimessa la chiave di prima: si annulla", r[0] == 0 and b.stato == "annullato" and not b.post, r)
    b = Banco(createPost="perdi").progetto(); b(*VIA); b.cambia(ora=int(time.time()) - 700); b.modo = {}; b.org = "org_2"
    for giri in (0, 99):
        b.cambia(dopo=0, giri=giri); r = b("stati"); ok("esito ignoto, conto non visto: resta ignoto", r[0] == 0 and b.stato == "invio" and "non vede il conto" in r[1], r)
    r = b(*VIA, "--guardato"); ok("e non si rimanda nemmeno confermando", r[0] == 1 and b.creati == 1, r)
    r = b("sblocca", "v", "assente", "--si"); ok("ne' si sblocca", r[0] == 1 and b.stato == "invio" and "non vede il conto" in r[1], r)
    b.org = "org_1"; b.cambia(dopo=0); b("stati"); ok("con la chiave di prima si ritrova", b.stato == "in_corso", b.fatti)
    b = Banco(createPost="perdi").progetto(); b(*VIA); b.cambia(ora=int(time.time()) - 700, dopo=0); b.modo = {"posts": NON_TROVA}; r = b("stati"); ok("«non trovo» sulla ricerca, conto giusto: resta ignoto", r[0] == 0 and b.stato == "invio" and "ATTENZIONE" in r[1], r)
    b = Banco(createPost="perdi", pagina=1).progetto(); b(*VIA); b.modo = {"pagina": 1}
    for n in ("w", "x"):
        b.progetto(n); b("pubblica", n, "--si")
    f = b.fatti; f["v"].update(ora=int(time.time()) - 700, dopo=0); (b.d / "u/tiktok_fatti.json").write_text(json.dumps(f)); b("stati"); ok("ritrovato anche in terza pagina", b.stato == "in_corso" and b.fatti["v"]["post"] == "post_1", b.fatti)


def permessi():
    S_ = CODICE("INSUFFICIENT_SCOPE")
    b = Banco(createPost=S_).progetto(); r = b(*VIA); ok("permesso che manca: rifiuto certo", r[0] == 1 and "mancano dei permessi" in r[1] and "ignoto" not in r[1] and b.fatti == {}, r)
    b.modo = {}; r = b(*VIA); ok("e dopo si manda", r[0] == 0 and len(b.post) == 1, r)
    for dove in ("account", "channels"):
        for x in (S_, CODICE("INSUFFICIENT_SCOPE", path=[dove, "id"])):
            b = Banco(**{dove: x}).progetto(); r = b("prova"); ok(f"la prova dice che mancano ({dove})", r[0] == 1 and "mancano dei permessi" in r[1] and "strano" not in r[1], r)
    b = Banco(createPost="perdi").progetto(); b(*VIA); b.cambia(ora=int(time.time()) - 700); b.modo = {"posts": S_}
    for x in (("stati",), ("sblocca", "v", "assente", "--si")):
        r = b(*x); ok(f"{x[0]} senza permesso di leggere: lo dice, resta ignoto", r[0] == 1 and "mancano dei permessi" in r[1] and b.stato == "invio", r)
    for m in (tiktok.CHIAVE_NO, tiktok.PERMESSO_NO):
        ok("si rigenera la chiave che c'e', non se ne crea un'altra", "Regenerate" in m and "Settings, API" in m and "va creata nuova" not in m.lower(), m)
    # motivo scritto da Buffer, esito che resta ignoto
    for t in ("RestProxyError", "UnexpectedError"):
        b = Banco(createPost={"data": {"createPost": {"__typename": t, "message": f"This file is too long for TikTok {CHIAVE}"}}}).progetto(); r = b(*VIA)
        ok(f"{t}: ignoto, col motivo", r[0] == 1 and b.stato == "invio" and "too long for TikTok [tolto]" in r[1] and "too long for TikTok" in b.fatti["v"]["testo"], (r, b.fatti))
        b.modo = {}; b.cambia(ora=int(time.time()) - 700); b("stati"); ok(f"{t}: il motivo resta anche dopo aver cercato", "non si trova" in b.fatti["v"]["testo"] and "too long" in b.fatti["v"]["testo"], b.fatti)


def tetti():
    """Le intestazioni RateLimit di ogni risposta finiscono in uscite/buffer_limiti.json, senza richieste in piu'."""
    b = Banco().progetto(); f = b.d / "u/buffer_limiti.json"; r = b(*VIA); n = len(b.arrivi)
    ok("senza intestazioni non si scrive niente", r[0] == 0 and not f.exists(), r)
    b = Banco().progetto(); b.testate = limiti(); f = b.d / "u/buffer_limiti.json"; r = b(*VIA); d = json.loads(f.read_text())
    ok("le tre finestre, coi numeri di Buffer", r[0] == 0 and {k: (x["r"], x["t"], x["q"]) for k, x in d["finestre"].items()} == {"15m": (98, 600, 150), "24h": (598, 600, 600), "30d": (2969, 600, 3000)} and d["attesa"] == 0 and "pk" not in f.read_text(), d)
    ok("nessuna richiesta in piu'", len(b.arrivi) == n, (len(b.arrivi), n))
    b.testate = [("RateLimit", '"15m"; r=5; t=60, "24h"; r=7; t=70')]; b("annulla", "v", "--si"); b.cambia(dopo=0); b("stati"); d = json.loads(f.read_text())
    ok("unite in una riga sola: lette lo stesso, il tetto di prima resta se non ridetto", d["finestre"]["15m"]["r"] == 5 and d["finestre"]["24h"]["r"] == 7 and d["finestre"]["30d"]["r"] == 2969, d)
    b = Banco(createPost=429).progetto(); b.testate = limiti(0); f = b.d / "u/buffer_limiti.json"; r = b(*VIA); d = json.loads(f.read_text())
    ok("429: quanto aspettare", r[0] == 1 and d["finestre"]["15m"]["r"] == 0 and 7000 < d["attesa"] - time.time() <= 7200, d)
    b = Banco().progetto(); b.testate = [("RateLimit", '"15m"; r=abc; t=-1'), ("RateLimit-Policy", "boh")]; r = b(*VIA)
    ok("intestazioni storte: l'invio va lo stesso, niente numeri inventati", r[0] == 0 and not (b.d / "u/buffer_limiti.json").exists(), r)


def numeri_di_buffer():
    """«numeri»: una richiesta per tutti, i numeri restano salvati, uno zero non cancella, senza permesso lo si dice."""
    m = lambda **k: [{"type": t, "value": float(v), "unit": "count"} for t, v in k.items()]
    b = Banco().progetto(); f = b.d / "u/tiktok_numeri.json"; b(*VIA); n = len(b.arrivi); r = b("numeri")
    ok("niente di uscito: nessuna richiesta, niente file", r[0] == 0 and len(b.arrivi) == n and not f.exists(), r)
    b.cambia(dopo=0); b.post[0].update(status="sent"); b("stati"); n = len(b.arrivi); r = b("numeri"); d = json.loads(f.read_text()); p = b.fatti["v"]["post"]
    ok("una richiesta sola, senza chiedere conto ne' canali", r[0] == 0 and [x for x, _ in b.arrivi[n:]] == ["posts"] and b.arrivi[-1][1]["i"]["filter"]["status"] == ["sent"], b.arrivi[n:])
    ok("senza numeri ancora: la voce c'e', vuota", d["video"][p]["m"] == {} and d["video"][p]["nome"] == "v" and d["guasto"] == "" and d["provato"] == d["letto"] and "0 video su 1" in r[1], (d, r))
    b.post[0].update(metrics=m(views=120, reactions=0, totalTimeWatched=3.5, averageTimeWatched=2, reach=5), metricsUpdatedAt=ADESSO()); r = b("numeri"); x = json.loads(f.read_text())["video"][p]
    ok("salvati solo i sei che TikTok da'", x["m"] == {"views": 120, "reactions": 0, "totalTimeWatched": 3.5, "averageTimeWatched": 2} and abs(x["aggiornati"] - time.time()) < 120, x)
    b.post[0]["metrics"] = m(views=0, reactions=3); b("numeri"); x = json.loads(f.read_text())["video"][p]["m"]
    ok("uno zero non cancella il numero di prima; il resto si aggiorna", x["views"] == 120 and x["reactions"] == 3 and x["totalTimeWatched"] == 3.5, x)
    b.post[0]["metrics"] = None; r = b("numeri"); ok("numeri spariti da Buffer: restano", r[0] == 0 and json.loads(f.read_text())["video"][p]["m"] == x, r)
    for nome, modo, guasto, parole in (("ambito che manca", CODICE("INSUFFICIENT_SCOPE", path=["posts", "edges", 0, "node", "metrics"]), "permesso", "mancano dei permessi"),
                                       ("vietato dentro la risposta", CODICE("FORBIDDEN", path=["posts", "edges", 0, "node", "metrics"]), "permesso", "mancano dei permessi"),
                                       ("post dati, numeri negati", {"data": {"posts": {"edges": [], "pageInfo": {"hasNextPage": False}}}, "errors": CODICE("FORBIDDEN", path=["posts", "x"])["errors"]}, "permesso", "mancano dei permessi"),
                                       ("chiave rifiutata", 401, "chiave", "rifiuta la chiave"), ("troppe", 429, "troppe", "troppe richieste"), ("giu'", 500, "rete", "500")):
        prima = json.loads(f.read_text()); b.modo = {"posts": modo}; r = b("numeri"); d = json.loads(f.read_text())
        ok(f"numeri, {nome}: detto, e quelli di prima restano", r[0] == 1 and parole in r[1] and d["guasto"] == guasto and d["video"] == prima["video"] and d["letto"] == prima["letto"], (r, d))
    b.modo = {}; n = len(b.arrivi); (b.d / "vuota").mkdir(); r = b("numeri", COLLEGAMENTI=str(b.d / "vuota"))
    ok("senza chiave: nessuna richiesta, detto", r[0] == 1 and json.loads(f.read_text())["guasto"] == "chiave" and len(b.arrivi) == n, r)
    # due video, una pagina per volta
    b.post.append(b.post[0] | {"id": "post_2", "metrics": m(views=7)}); g = b.fatti; (b.d / "u/tiktok_fatti.json").write_text(json.dumps(g | {"w": g["v"] | {"post": "post_2"}}))
    b.modo = {"pagina": 1}; n = len(b.arrivi); r = b("numeri"); d = json.loads(f.read_text())
    ok("due video: pagine in fila finche' non si sono visti tutti", r[0] == 0 and len(b.arrivi) == n + 2 and d["video"]["post_2"]["m"] == {"views": 7} and d["video"][p]["m"]["views"] == 120, (r, d))
    b.modo = {}; n = len(b.arrivi); b("numeri"); ok("due video in una pagina: una richiesta", len(b.arrivi) == n + 1)
    prima = f.read_text(); vecchio = int(time.time()) - 32 * 86400; b.cambia(ora=vecchio, quando=None); n = len(b.arrivi); r = b("numeri")
    ok("usciti da oltre 31 giorni: non si chiede piu', restano salvati", r[0] == 0 and len(b.arrivi) == n and f.read_text() == prima, r)
    b.cambia(ora=int(time.time())); f.write_text("{rotto"); n = len(b.arrivi); r = b("numeri")
    ok("file dei numeri rovinato: non ci si scrive sopra", r[0] == 1 and f.read_text() == "{rotto" and len(b.arrivi) == n and "rovinato" in r[1], r)


def invito_di_serie():
    """La scena d'invito che il programma stesso mette in fondo (ai.chiudi, o il modello nel formato chiesto) si toglie tutta; il contenuto vero no."""
    T_ = tiktok.tiktok_testo
    base = lambda: [{"tipo": "titolo", "titolo": "Il bucato", "voce": "Stendi i panni vicino alla finestra."}, {"tipo": "titolo", "titolo": "L'aria", "voce": "Apri dieci minuti."}]
    d = {"titolo": "Asciugare il bucato in inverno", "tag": ["bucato"]}
    for lingua in ai.INVITI:
        for vuole in ((True, True), (True, False)):
            for corto in (False, True):
                s = base()
                if corto:
                    s[0]["voce"] = "parola " * 600
                ai.chiudi(s, lingua, d, vuole, corto=corto)
                try:
                    tieni, tolte = T_.inviti(s)
                except T_.Storto as x:
                    tieni, tolte = [], str(x)
                ok(f"ai.chiudi {lingua} {vuole} corto={corto}", len(s) == 3 and tolte == [3] and len(tieni) == 2, (s[-1], tolte))
    finale = lambda voce, titolo="Iscriviti e metti mi piace", **k: base() + [{"tipo": "titolo", "titolo": titolo, "voce": voce} | k]
    for voce, titolo in (("Se il tutorial ti è stato utile, iscriviti al canale e metti mi piace. Così il prossimo bucato invernale asciugherà prima.", "Iscriviti e metti mi piace"),
                         ("Se il video ti è piaciuto, iscriviti al canale e metti mi piace. Così il prossimo faro sarà ancora più semplice.", "Iscriviti e metti mi piace"),
                         ("If you enjoyed it, subscribe to the channel. That way the next crib will be even easier.", "Subscribe and leave a like"),
                         ("Suscríbete al canal. Así el próximo belén será más fácil. ¡Gracias!", "Suscríbete y dale a me gusta"),
                         ("Abonnez-vous à la chaîne. Comme ça la prochaine crèche sera plus simple.", "Abonnez-vous et mettez un j'aime"),
                         ("Abonniere den Kanal. So wird das nächste Brot noch besser. Bis bald!", "Abonniere und Daumen hoch"),
                         ("Inscreva-se no canal. Assim o próximo presépio fica mais fácil.", "Inscreva-se e deixe seu like"),
                         ("Subscreve o canal. Deixa um gosto.", "Subscreve e deixa um gosto"),
                         ("Metti mi piace. Iscriviti al canale. Ci vediamo al prossimo video!", "Iscriviti al canale")):
        try:
            r = T_.inviti(finale(voce, titolo))[1]
        except T_.Storto as x:
            r = str(x)
        ok(f"finale tolta: {voce[:50]}", r == [3], r)
    brutte = (finale("Stendi i panni larghi. Iscriviti al canale."), finale("Iscriviti al canale. Così il prossimo bucato asciuga. Ricorda di svuotare la vaschetta del deumidificatore."),
              finale("Iscriviti al canale. Poi passa la seconda mano di colla."), finale("Iscriviti al canale. Così il prossimo bucato asciugherà prima.", "Il deumidificatore"),
              finale("Iscriviti al canale. Così il prossimo bucato asciugherà prima.", punti=["Apri la finestra"]), finale("Iscriviti al canale. So the next step is sanding.", "Subscribe"),
              finale("Iscriviti al canale. Così il prossimo bucato asciugherà prima.") + base()[:1])      # non e' l'ultima
    for s in brutte:
        try:
            r = T_.inviti(s)
        except T_.Storto as x:
            r = (str(x),)
        ok(f"contenuto vero insieme all'invito: resta tutto {s[2]}", len(r) == 2 and r[1] == [] and r[0] == s and T_.invita(s[2]), r)


def nomi_uguali():
    b = Banco().progetto(); b.nasce["status"] = "sent"; b(*VIA); u = b.d / "u/v"; ok("segno nella cartella", (u / "tiktok_mandato.json").is_file())
    b.progetto(contenuto=b"RITOCCO" * 500); (u / "video.mp4").write_bytes(b"RIMONTATO"); c = json.loads((u / "tiktok_copia.json").read_text()); (u / "tiktok_copia.json").write_text(json.dumps(c | {"da": hashlib.sha256(b"RIMONTATO").hexdigest()}))
    r = b(*VIA, "--guardato"); ok("lo stesso progetto rimontato: mai due volte", r[0] == 1 and "gia' mandato" in r[1] and b.creati == 1, r)
    u.rename(b.d / "cestino"); b.progetto(); r = b(*VIA); ok("cartella nuova ma stesso video: mai due volte", r[0] == 1 and b.creati == 1, r)

    def nuovo():
        shutil.rmtree(u, ignore_errors=True); b.progetto(contenuto=b"NUOVO" * 500, titolo="Altro video"); (u / "video.mp4").write_bytes(b"ALTRO")
        c = json.loads((u / "tiktok_copia.json").read_text()); (u / "tiktok_copia.json").write_text(json.dumps(c | {"da": hashlib.sha256(b"ALTRO").hexdigest()}))
    nuovo(); r = b(*VIA); ok("progetto nuovo con un nome gia' usato: va", r[0] == 0 and b.creati == 2 and b.stato == "pubblicato", r)
    r = b(*VIA); ok("e poi nemmeno lui due volte", r[0] == 1 and b.creati == 2, r)
    b.cambia(stato="annullato"); shutil.rmtree(u); (b.d / "cestino").rename(u); r = b(*VIA); ok("quello vecchio rimesso dal cestino, il nuovo annullato: non riparte", r[0] == 1 and b.creati == 2 and "gia' stato mandato" in r[1], r)
    b = Banco().progetto(); u = b.d / "u/v"; b.nasce["status"] = "scheduled"; b("pubblica", "v", f"--data={ADESSO(7200)}", "--si"); nuovo(); r = b(*VIA); ok("quello di prima e' ancora in coda: prima si annulla", r[0] == 1 and "stesso nome" in r[1] and b.creati == 1, r)
    b("annulla", "v", "--si"); r = b(*VIA); ok("annullato, il nuovo va", r[0] == 0 and b.creati == 2, r)
    b = Banco().progetto(); u = b.d / "u/v"; b(*VIA); (b.d / "u/tiktok_fatti.json").unlink(); r = b(*VIA, "--guardato"); ok("registro perso: il segno basta a fermare", r[0] == 1 and b.creati == 1 and "gia' stato mandato" in r[1], r)
    b = Banco(createPost=400).progetto(); b(*VIA); ok("rifiuto certo: niente segno", not (b.d / "u/v/tiktok_mandato.json").exists() and b.fatti == {})
    # «Scrivi un video» non riscrive sopra a un progetto che e' su TikTok
    import bozza, progetto
    b = Banco().progetto("riscritto"); b("pubblica", "riscritto", "--si")
    V = {"titolo": "Il cielo", "descrizione": "Riga.", "tag": ["a"], "lingua": "it", "formato": "short", "scene": [{"tipo": "titolo", "titolo": "Cielo", "sotto": "", "voce": "Ciao a tutti."}]}
    for stato, atteso in (("in_corso", False), ("pubblicato", False), ("errore", True)):
        f = b.fatti; f["riscritto"]["stato"] = stato; (b.d / "u/tiktok_fatti.json").write_text(json.dumps(f)); progetto.PROGETTI = b.d / "p"; progetto.PROGETTI.mkdir(exist_ok=True); progetto.USCITE = b.d / "u"
        try:
            bozza.salva("riscritto", V, sopra=True); e = ""
        except bozza.Fermo as x:
            e = str(x)
        ok(f"riscrivere il testo quando su TikTok e' «{stato}»", ("TikTok" not in e and (progetto.PROGETTI / "riscritto/video.json").is_file()) if atteso else "già su TikTok" in e, e)


def storti():
    # la conferma resta necessaria anche dopo un tentativo rifiutato
    b = Banco(apre=503).progetto(); (b.d / "u/tiktok_fatti.json").write_text(json.dumps({"v": {"stato": "carico", "ora": 1, "storto": True}}))
    r = b(*VIA, "--guardato"); ok("rifiutato durante il caricamento", r[0] == 1 and b.fatti.get("v", {}).get("storto") is True, (r, b.fatti)); b.modo = {}
    r = b(*VIA); ok("la conferma serve ancora", r[0] == 1 and "confermando" in r[1] and b.creati == 0, r); r = b(*VIA, "--guardato"); ok("confermato va", r[0] == 0 and b.creati == 1, r)
    b = Banco().progetto(); r = b("pubblica", "v", "--data=", "--si"); ok("data vuota: rifiutata, non «subito»", r[0] == 1 and "data non valida" in r[1] and not b.arrivi, r)
    r = b("pubblica", "v", "--data", "--si"); ok("--data senza niente: rifiutata", r[0] == 1 and not b.arrivi, r)
    # una data impossibile non ferma gli altri
    for data in ("0001-01-01T00:00:00+14:00", "9999-12-31T23:59:59-14:00", "boh"):
        b = Banco().progetto(); b.progetto("w"); b.nasce["status"] = "scheduled"
        for n in "vw":
            b("pubblica", n, f"--data={ADESSO(7200)}", "--si")
        prima = ADESSO(-600); b.cambia(quando=prima, dopo=0); b.modo["post"] = [{"data": {"post": {"id": "post_1", "status": "scheduled", "schedulingType": "automatic", "dueAt": data}}}]; b.post[1]["status"] = "sent"
        vero = b.modo["post"]; b.modo["post"] = [*vero, None]; r = b("stati"); ok(f"data {data}: l'altro video va avanti", r[0] == 0 and b.fatti["w"]["stato"] == "pubblicato" and b.fatti["v"]["quando"] == prima, (r, b.fatti))
    for video in ({"width": "1080", "height": 1920}, {"width": 1080, "height": [1]}, {"width": 1080, "height": 1920, "durationMs": "x"}):
        b = Banco().progetto(); b.video = video; r = b(*VIA); ok(f"misure storte {video}: detto chiaro", r[0] == 1 and "misure" in r[1] and b.fatti == {} and b.creati == 0, r)
    b = Banco(dove="http://[").progetto(); r = b(*VIA); ok("indirizzo storto: detto chiaro", r[0] == 1 and "indirizzo che non si capisce" in r[1] and b.fatti == {}, r)
    b = Banco().progetto(titolo="Ciao \ud83d tutti", descrizione="Riga \udc00uno.", tag=["pre\ud83dsepe"]); r = b(*VIA); ok("mezzi caratteri: tolti, e si manda", r[0] == 0 and next(v for n, v in b.arrivi if n == "createPost")["i"]["text"].startswith("Ciao  tutti\n\nRiga uno."), r)
    # riscritto sul posto durante l'invio, con lo stesso peso
    b = Banco().progetto(contenuto=b"A" * 3_000_000); f = b.d / "u/v/tiktok.mp4"

    def riscrivi():
        with open(f, "r+b") as x:
            x.seek(1_000_000); x.write(b"B" * 2_000_000)
    b.prima_dei_byte = riscrivi; r = b(*VIA, TIKTOK_PEZZO="1000000")
    ok("file cambiato mentre partiva: il post non si crea", r[0] == 1 and b"B" in b.file["f1"][0] and b.creati == 0 and b.fatti == {} and "cambiata durante l'invio" in r[1], r)
    # la chiave a pezzi
    for nome, x in (("spezzata", CHIAVE[:20] + "\u200b" + CHIAVE[20:]), ("a capo", CHIAVE[:20] + "\n" + CHIAVE[20:]), ("un pezzo", "key " + CHIAVE[11:29] + " refused"), ("dentro una parola", "x" + CHIAVE[:30] + "y")):
        b = Banco().progetto(); b.nasce["status"] = "error"; b.nasce["error"] = {"message": x}; r = b(*VIA); ok(f"chiave {nome}: tolta", "Zq7" not in r[1] + json.dumps(b.fatti) and "[tolto]" in r[1], r)


def testi():
    d = {"titolo": "Faro", "descrizione": "Bello #natale davvero. Iscriviti al canale! Guarda https://youtu.be/AAAAAAAAAAA subito.\n#uno #due #youtube #shorts\n0:00 Inizio\n\nImmagini:\n«Moka», Tizio, CC BY 4.0 (https://x.y/), tagliata e adattata: https://x.y/z",
         "tag": ["Tre parole", "quattro", "cinque", "sei"], "lingua": "it"}
    t = tiktok.testo(d); lungo = lambda x: len(x.encode("utf-16-le")) // 2
    ok("testo ripulito", t.startswith("Faro\n\nBello natale davvero.\n\nSeguimi") and not re.search(r"(?i)iscriv|youtu|0:00", t), t)
    ok("testo pulito: nessun # rimasto a meta'", "# " not in t, t); ok("cinque hashtag", re.findall(r"#(\w+)", t) == ["natale", "uno", "due", "treparole", "quattro"], t)
    ok("crediti interi in fondo", t.endswith("https://x.y/z") and "CC BY 4.0" in t, t)
    t = tiktok.testo(d | {"descrizione": "\U0001F3B5 ciao" * 900 + "\n\nImmagini:\nCREDITO"}); ok(f"nei 2200 UTF-16: {lungo(t)}", 2100 < lungo(t) <= 2200 and t.endswith("CREDITO") and "\ufffd" not in t)
    t = tiktok.testo({"titolo": "Faro in 30 secondi #shorts", "descrizione": "Codice C# e #natale su https://a.b/#uno\n\nImmagini:\n«#1 Moka», T, CC BY 4.0: https://x.y/z#foto", "tag": [], "lingua": "it"})
    ok("#shorts via intero, indirizzi interi", t == "Faro in 30 secondi\n\nCodice C# e natale su https://a.b/#uno\n\nSeguimi per il prossimo video.\n\n#natale\n\nImmagini:\n«1 Moka», T, CC BY 4.0: https://x.y/z#foto", t)
    ok("altra lingua", "Follow for" in tiktok.testo(d | {"lingua": "en-US"}) and "Seguimi" in tiktok.testo(d | {"lingua": None}))
    try:
        tiktok.testo(d | {"descrizione": "a\n\nImmagini:\n" + "x" * 2300}); ok("crediti che non ci stanno: fermo", False)
    except tiktok.Rifiuto:
        ok("crediti che non ci stanno: fermo", True)
    si = ["Iscriviti!", "Iscriviti al canale", "iscriviti al mio canale", "Iscriviti e attiva la campanella", "Clicca sulla campanella", "Subscribe now", "Don't forget to subscribe to my channel", "Abonnez-vous", "Suscríbete", "Abonniere"]
    no = ["Iscriviti al corso di cucina", "Gli iscritti sono mille", "Suona la campanella della scuola", "subscribe to a topic", "client.subscribe()", "La tavola dell'acqua", "Un video su YouTube"]
    for x in si + no:
        ok(f"invito: {x}", bool(tiktok_copia.INVITO.search(x)) == (x in si))


def copie():
    from attrezzi import colore, ff, info
    import progetto, sfondi, studio
    tiktok_copia.USCITE, tiktok_copia.PROGETTI = studio.USCITE, progetto.PROGETTI
    P, U = progetto.PROGETTI, studio.USCITE

    def scrivi(nome, **d):
        b = P / nome; b.mkdir(parents=True, exist_ok=True)
        ff("-f", "lavfi", "-i", "sine=440:d=2", b / "v.wav")
        (b / "video.json").write_text(json.dumps({"formato": "short", "titolo": "Prova", "immagini": False, "scene": [scena()]} | d)); return b
    scena = lambda t="Uno", voce_="Una frase.", **k: {"tipo": "titolo", "titolo": t, "voce": voce_, "audio": "v.wav", "secondi": 2} | k
    def fallo(f, *a):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            try: f(*a); e = ""
            except progetto.Errore as x: e = str(x)
        return e, o.getvalue()
    tutto = lambda n: {f.name: youtube.hash_di(f) for f in (U / n).iterdir() if f.is_file() and not f.name.startswith("tiktok")}
    leggi = lambda n: json.loads((U / n / "tiktok_copia.json").read_text("utf-8"))
    import youtube
    scrivi("a", scene=[scena(), scena("Due")]); studio.monta("a"); prima = tutto("a"); e = fallo(tiktok_copia.prepara, "a")
    ok("senza logo ne' inviti: si usa il video che c'e'", e[0] == "" and leggi("a")["file"] == "video.mp4" and not (U / "a/tiktok.mp4").exists() and tutto("a") == prima, e)
    r = leggi("a"); ok("misure", (r["larghezza"], r["altezza"], r["video_codec"], r["audio_codec"], r["fps"]) == (1080, 1920, "h264", "aac", 30.0) and 3 < r["secondi"] < 7, r)
    L = P / "canale/logo_short.png"; L.parent.mkdir(); ff("-f", "lavfi", "-i", "color=0xff00ff:s=600x600", "-frames:v", 1, L)
    scrivi("b", scene=[scena("Uno"), scena("Iscriviti", "Iscriviti al canale!"), scena("Tre", cerca="moka")]); studio.monta("b"); prima = tutto("b"); fucsia = lambda q: q[0] > 170 and q[2] > 170 and q[1] < 70
    ok("il video di YouTube ha il logo", fucsia(colore(U / "b/video.mp4", 0.5, 997, 892)))
    vere = studio.leggi, studio.USCITE, sfondi.leggi, sfondi.chiave; e = fallo(tiktok_copia.prepara, "b"); f = U / "b/tiktok.mp4"
    ok("copia fatta, video di YouTube intatto", e[0] == "" and leggi("b")["file"] == "tiktok.mp4" and tutto("b") == prima, e)
    ok("niente logo, dall'inizio alla fine", all(not fucsia(colore(f, t, 997, 892)) for t in (0.5, 2.5, 4)), [colore(f, t, 997, 892) for t in (0.5, 2.5, 4)])
    ok("scena dell'invito tolta e detta", leggi("b")["tolte"] == [2] and "2" in e[1] and abs(info(U / "b/video.mp4")[1] - info(f)[1] - 2.5) < 0.6, (e, info(f)[1]))
    ok("niente resti, montaggio com'era", not list((U / "b").glob(".tiktok_*")) and vere == (studio.leggi, studio.USCITE, sfondi.leggi, sfondi.chiave))
    ok("la impronta di YouTube non cambia", youtube.impronta(U / "b") == hashlib.sha256((U / "b/video.mp4").read_bytes() + (U / "b/scheda.json").read_bytes()).hexdigest())
    os.utime(L.parent); L.unlink(); e = fallo(tiktok_copia.prepara, "b"); ok("logo tolto dopo il montaggio: si rimonta lo stesso", leggi("b")["file"] == "tiktok.mp4", e)
    # immagini scelte per numero di scena e per parole di tutto il testo: tolta la seconda, la terza tiene la sua
    b = scrivi("c", immagini=True, tag=["moka"], scene=[scena(), scena("Iscriviti", "Iscriviti!"), scena("Tre")]); (b / "immagini").mkdir(); d = json.loads((b / "video.json").read_text())
    for n, c in ((1, "red"), (3, "lime")):
        ff("-f", "lavfi", "-i", f"color={c}:s=1080x1920", "-frames:v", 1, b / f"immagini/s{n}_pixabay_0000000{n}.jpg")
    voce1 = lambda n: {"chiave": sfondi.chiave(d, d["scene"][n - 1]), "tipo": "foto", "fonte": "pixabay", "file": f"s{n}_pixabay_0000000{n}.jpg", "titolo": "t", "autore": f"autore{n}", "pagina": "https://pixabay.com/x", "licenza": "l", "licenza_url": ""}
    (b / "immagini/fonti.json").write_text(json.dumps({"scene": {"1": voce1(1), "3": voce1(3)}}))
    e = fallo(studio.monta, "c"); ok("le foto finte si usano davvero", "autore3" in (U / "c/scheda.json").read_text(), e)
    e = fallo(tiktok_copia.prepara, "c"); ok("tolta la seconda, la terza tiene la sua foto", e[0] == "" and "autore1" in leggi("c")["descrizione"] and "autore3" in leggi("c")["descrizione"], (e, leggi("c") if not e[0] else ""))
    q = colore(U / "c/tiktok.mp4", 4, 100, 200); ok(f"e si vede {q}", q[1] > q[0] + 20)
    for n, k, p in (("d", {"scene": [scena(voce_="Una cosa vera. Iscriviti!")]}, "prima va montato"), ("d", {"scene": [scena("Iscriviti", "Iscriviti!")]}, "nessuna scena"), ("d", {"titolo": "Iscriviti al canale"}, "titolo"),
                    ("d", {"formato": "lungo"}, "verticali"), ("d", {}, "prima va montato")):
        scrivi(n, **k); e = fallo(tiktok_copia.prepara, n); ok(f"{p}: fermo", p in e[0], e)
    time.sleep(.05); os.utime(P / "a/video.json"); e = fallo(tiktok_copia.prepara, "a"); ok("testo cambiato dopo il montaggio: fermo", "rimontato" in e[0], e)
    scrivi("m"); studio.monta("m", muto=True); e = fallo(tiktok_copia.prepara, "m"); ok("montaggio muto: fermo", "senza voce" in e[0], e)
    # dalla copia vera fino a Buffer
    B = Banco(); r = B("controlla", "b", USCITE=str(U)); ok("controlla: testo e scene tolte", r[0] == 0 and json.loads(r[1])["tolte"] == [2] and not B.arrivi, r)
    r = B("pubblica", "b", "--si", USCITE=str(U)); ok("mandata la copia senza logo", r[0] == 0 and B.file["f1"][0] == f.read_bytes(), r)


def parte(f):
    try:
        f()
    except Exception as e:
        ok(f"parte interrotta: {f.__name__} {type(e).__name__} {e} riga {e.__traceback__.tb_next.tb_lineno}", False)


PARTI = [numeri_di_buffer, invito_di_serie, tetti, normale, a_pezzi, programmato, perso, confermato, ignoto, ucciso, due_video, rifiuti, testi, schema, altro_conto, permessi, storti]
with ThreadPoolExecutor(len(PARTI)) as e:
    list(e.map(parte, PARTI))
parte(nomi_uguali); parte(scelta); parte(copie)          # cambiano le cartelle dei moduli: una per volta
sorgente = Path("/app/tiktok.py").read_text("utf-8")
ok("mai in notifica, nel programma", '"schedulingType": "automatic"' in sorgente and '"schedulingType": "notification"' not in sorgente)
print(f"{sum(esiti)}/{len(esiti)} verdi")
sys.exit(sum(esiti) != len(esiti))
