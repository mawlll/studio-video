"""docker run --rm --network none -v <app>:/app:ro -v <tests>:/tests:ro --entrypoint python youtube-studio /tests/collaudo_punti.py
Registro dei punti con le richieste vere di googleapiclient e risposte finte."""
import json, os, sys, tempfile, time
from pathlib import Path
T = Path(tempfile.mkdtemp()); os.environ["USCITE"] = str(T); sys.path.insert(0, "/app")
import punti, youtube
youtube.USCITE = T
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import HttpMock, HttpMockSequence, MediaInMemoryUpload
n = ko = 0


def ok(cosa, v):
    global n, ko
    n += 1
    if not v:
        ko += 1; print("ROSSO", cosa)


def righe():
    r = [json.loads(x) for x in punti.FILE.read_text().splitlines()] if punti.FILE.exists() else []
    punti.FILE.unlink(missing_ok=True)
    return r


def yt(*risposte):
    return build("youtube", "v3", http=HttpMockSequence(list(risposte)), cache_discovery=False, requestBuilder=punti.richiesta())


si = ({"status": "200"}, '{"items": []}')
no = lambda s, m: ({"status": str(s), "content-type": "application/json"}, json.dumps({"error": {"code": s, "message": m, "errors": [{"reason": m}]}}))
yt(si).videos().list(part="id", id="x").execute(); r = righe()
ok("lettura 1 punto, dal pc", [(x["m"], x["c"], x["da"]) for x in r] == [("videos.list", 1, "pc")] and abs(r[0]["ts"] - time.time()) < 5)
yt(si).videos().update(part="snippet", body={}).execute(); ok("modifica 50", [x["c"] for x in righe()] == [50])
yt(si).captions().insert(part="snippet", body={}).execute(); ok("sottotitoli 400", [x["c"] for x in righe()] == [400])
yt(si).search().list(part="id").execute(); ok("ricerca a parte", [x["c"] for x in righe()] == [0])
os.environ["PUNTI_DA"] = "pagina"; yt(si).playlistItems().insert(part="id", body={}).execute(); ok("dalla pagina", [(x["c"], x["da"]) for x in righe()] == [(50, "pagina")]); del os.environ["PUNTI_DA"]
for s, m, attesi in ((403, "forbidden", [(50, None)]), (403, "quotaExceeded", [(0, 1)])):
    try:
        yt(no(s, m)).videos().update(part="id", body={}).execute(); ok(m, False)
    except HttpError as e:
        ok(f"{m}: contata bene ed errore intatto", [(x["c"], x.get("finiti")) for x in righe()] == attesi and m in youtube.motivi(e))
q = yt(({"status": "200", "location": "http://x/y"}, ""), ({"status": "308", "range": "0-262143"}, ""), ({"status": "200"}, '{"id": "a"}')).videos().insert(
    part="snippet", body={}, media_body=MediaInMemoryUpload(b"x" * 300000, "video/mp4", chunksize=262144, resumable=True))
f = None
while f is None:
    _, f = q.next_chunk()
ok("caricamento a pezzi: uno solo, zero punti", f == {"id": "a"} and [(x["m"], x["c"]) for x in righe()] == [("videos.insert", 0)])
a = build("youtubeAnalytics", "v2", http=HttpMock(headers={"status": "200"}) if False else HttpMockSequence([si]), cache_discovery=False, requestBuilder=punti.richiesta())
a.reports().query(ids="x", startDate="x", endDate="x", metrics="x").execute(); ok("statistiche: non contano", righe() == [])
punti.FILE.mkdir(); yt(si).videos().list(part="id").execute(); punti.FILE.rmdir(); ok("registro non scrivibile: la richiesta passa", True)
# il registro sta dove scrive anche il montatore: tenuto fermo, o sostituito da una coda, un comando non si blocca
import fcntl, threading
def svelta(cosa, secondi=4):
    x = threading.Thread(target=lambda: yt(si).videos().list(part="id").execute(), daemon=True); a = time.time(); x.start(); x.join(secondi); ok(f"{cosa}: la richiesta passa", not x.is_alive() and time.time() - a < secondi)
with open(punti.FILE, "a") as h:
    fcntl.flock(h, fcntl.LOCK_EX); svelta("registro tenuto da un altro")
time.sleep(.2); ok("e la riga c'e' lo stesso", [x["c"] for x in righe()] == [1])
os.mkfifo(punti.FILE); svelta("una coda al posto del registro")
try: os.close(os.open(punti.FILE, os.O_RDONLY | os.O_NONBLOCK))
except OSError: pass
punti.FILE.unlink()
class Giu:
    def request(s, *a, **k): raise ConnectionResetError
try: build("youtube", "v3", http=HttpMockSequence([si]), cache_discovery=False, requestBuilder=punti.richiesta()).videos().list(part="id").execute(http=Giu())
except ConnectionResetError: pass
ok("caduta di rete: contata, ma segnata", [(x["c"], x.get("rete")) for x in righe()] == [(1, 1)])
(T / "a").mkdir(); (T / "a/caricato.json").write_text('{"id": "AAAAAAAAAAA"}'); (T / "b").mkdir(); (T / "b/caricato.json").write_text("{rotto"); (T / "a/b.stato.json").write_text('{"id": "BBBBBBBBBBB"}')
youtube.stati(yt(({"status": "200"}, '{"items": [{"id": "AAAAAAAAAAA", "status": {"privacyStatus": "public"}}]}')))
d = json.loads((T / "stati_canale.json").read_text()); ok("stati scritti, 1 punto", d["video"] == {"AAAAAAAAAAA": "public"} and [x["c"] for x in righe()] == [1])
youtube.SEGRETI = T; (T / "canale.json").write_text('{"id": "MIO"}')
v = lambda s: ({"status": "200"}, json.dumps({"status": {"privacyStatus": s}, "items": [{"id": "AAAAAAAAAAA", "snippet": {"channelId": "MIO"}, "status": {"privacyStatus": s, "license": "youtube"}}]}))
youtube.privato("a", True, yt(v("public"), v("private"), v("private"))); ok("metti privato: 52 punti", [(x["m"], x["c"]) for x in righe()] == [("videos.list", 1), ("videos.update", 50), ("videos.list", 1)])
youtube.privato("a", True, yt(v("private"))); ok("gia' privato: 1 punto", [x["c"] for x in righe()] == [1])
print(f"{n - ko}/{n} verdi"); sys.exit(bool(ko))
