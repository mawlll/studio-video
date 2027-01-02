"""Buffer finto, in processo, per i collaudi di app/tiktok.py e della dashboard: caricamento tus e GraphQL. Ogni richiesta passa da buffer_schema.py, copiato dal riferimento pubblico.
Nessuna rete vera: ascolta su 127.0.0.1. `nucleo(dati, base)` scrive un tiktok.py che lancia quello vero contro questo."""
import base64, json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import buffer_schema

CHIAVE = "bufferFinta" + "Zq7" * 12
CANALE = {"id": "can_1", "name": "prova", "displayName": "Prova", "service": "tiktok", "isDisconnected": False, "isLocked": False, "isQueuePaused": False, "type": "account", "metadata": {"defaultToReminders": False}}
ALTRO = {"id": "yt_1", "name": "y", "displayName": "Y", "service": "youtube", "isDisconnected": False, "isLocked": False, "isQueuePaused": False, "type": "channel", "metadata": None}
CANALE_IG = {"id": "ig_1", "name": "prova_ig", "displayName": "Prova IG", "service": "instagram", "type": "business", "isDisconnected": False, "isLocked": False, "isQueuePaused": False, "metadata": {"defaultToReminders": False}}
ADESSO = lambda t=0: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + t))


class Buffer:
    """Ogni richiesta passa da buffer_schema.py: nomi o tipi sbagliati sono rifiutati, e si risponde solo quello che e' chiesto.
    `modo[radice]`: cosa fare di quella richiesta: "perdi" (eseguita, risposta persa), un codice http, o la risposta intera."""
    def __init__(s, canali=(CANALE, ALTRO), porta=0, **modo):
        s.org, s.asset, s.prima_dei_byte = "org_1", set(), None
        s.canali, s.modo, s.post, s.arrivi, s.file, s.giri = list(canali), modo, [], [], {}, []
        s.nasce = {"status": "sending", "schedulingType": "automatic", "notificationStatus": None}
        s.video = {"width": 1080, "height": 1920, "durationMs": 30000}
        s.testate = []                                   # (nome, valore) da mettere sulle risposte GraphQL: RateLimit, uno per finestra

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(h, *a): pass

            def dai(h, st, d=None, piu=(), **t):
                b = b"" if d is None else d if isinstance(d, bytes) else json.dumps(d).encode()
                h.send_response(st)
                for k, v in [*((k.replace("_", "-"), v) for k, v in t.items()), *piu]:
                    h.send_header(k, v)
                h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)

            def do_POST(h):
                corpo = h.rfile.read(int(h.headers["Content-Length"] or 0))
                if h.headers["Authorization"] != f"Bearer {CHIAVE}":
                    return h.dai(401, {"errors": [{"message": "no", "extensions": {"code": "UNAUTHORIZED"}}]})
                if h.path == "/uploads":
                    m = dict(x.split(" ") for x in h.headers["Upload-Metadata"].split(","))
                    s.arrivi.append(("apre", {k: base64.b64decode(v).decode() for k, v in m.items()} | {"lungo": int(h.headers["Upload-Length"]), "corpo": len(corpo), "tus": h.headers["Tus-Resumable"]}))
                    if "apre" in s.modo:
                        return h.dai(s.modo["apre"], {"error": f"parole di Buffer {CHIAVE}"})
                    s.file["f1"] = [b"", int(h.headers["Upload-Length"])]
                    return h.dai(201, Location=s.modo.get("dove", "/uploads/f1"))
                q = json.loads(corpo); d, v = q["query"], q["variables"]
                try:
                    radice, args, forma = buffer_schema.leggi(d, v)
                except buffer_schema.Sbagliata as e:
                    s.arrivi.append(("sbagliata", str(e)))
                    return h.dai(400, {"errors": [{"message": str(e), "extensions": {"code": "GRAPHQL_VALIDATION_FAILED"}}]})
                s.arrivi.append((radice, v))
                m = s.modo.get(radice)
                m = m.pop(0) if isinstance(m, list) else m
                if isinstance(m, int):
                    return h.dai(m, {"errors": [{"message": f"{CHIAVE}"}]}, s.testate, Retry_After="7200")
                if isinstance(m, dict):
                    return h.dai(200, m)
                r = getattr(s, "leggi_post" if radice == "post" else radice)(args)
                if m == "perdi":
                    return h.connection.close()
                h.dai(200, r if "errors" in r else {"data": {radice: forma(r["r"])}}, s.testate)

            def do_PATCH(h):
                f = s.file[h.path.rsplit("/", 1)[1]]
                if s.modo.get("taglia"):
                    h.rfile.read(1000)
                    return h.connection.close()
                if s.prima_dei_byte:
                    s.prima_dei_byte = s.prima_dei_byte()
                assert int(h.headers["Upload-Offset"]) == len(f[0]) and h.headers["Content-Type"] == "application/offset+octet-stream" and h.headers["Authorization"]
                f[0] += h.rfile.read(int(h.headers["Content-Length"])); s.giri.append(len(f[0]))
                if len(f[0]) < f[1]:
                    return h.dai(204, Upload_Offset=str(len(f[0])))
                s.post_asset = f"asset_{len(s.giri)}_{len(s.post)}"; s.asset.add(s.post_asset)
                h.dai(200, {"id": s.post_asset, "type": "video", "status": "ready", "video": s.video})
        s.srv = ThreadingHTTPServer(("127.0.0.1", porta), H); s.srv.handle_error = lambda *a: None
        threading.Thread(target=s.srv.serve_forever, daemon=True).start()

    # le risposte, con le forme del riferimento di Buffer
    account = lambda s, v: {"r": {"organizations": [{"id": s.org}]}}
    tipati = lambda s: [c | {"metadata": c["metadata"] | {"__typename": "InstagramMetadata" if c["service"] == "instagram" else "TiktokMetadata"}} if c.get("metadata") else c for c in s.canali]
    channels = lambda s, v: {"r": s.tipati()} if v["input"]["organizationId"] == s.org else s.ness()
    dailyPostingLimits = lambda s, v: {"r": [{"channelId": c, "isAtLimit": bool(s.modo.get("pieno")), "limit": 15} for c in v["input"]["channelIds"]]}

    def createPost(s, v):
        i = v["input"]
        if not all(a["video"].get("id") in s.asset for a in i["assets"]) or i["channelId"] not in [c["id"] for c in s.canali] or (i["mode"] == "customScheduled") != bool(i.get("dueAt")):
            return {"r": {"__typename": "InvalidInputError", "message": "file, canale o data che non tornano"}}
        p = {"id": f"post_{len(s.post) + 1}", "externalLink": None, "error": None, "dueAt": i.get("dueAt"), "assets": [{"id": i["assets"][0]["video"]["id"]}],
             "org": s.org, "channelId": i["channelId"], "createdAt": ADESSO()} | s.nasce
        s.post.append(p)
        return {"r": {"__typename": "PostActionSuccess", "post": p}}

    def uno(s, i):
        return next((p for p in s.post if p["id"] == i and p["org"] == s.org), None)

    def ness(s):
        return {"data": None, "errors": [{"message": "x", "extensions": {"code": "NOT_FOUND"}}]}

    def leggi_post(s, v):
        p = s.uno(v["input"]["id"])
        return {"r": p} if p else s.ness()

    def posts(s, v):
        i, f = v["input"], v["input"].get("filter") or {}
        if i["organizationId"] != s.org:
            return s.ness()
        t = [p for p in s.post if p["org"] == s.org and p["channelId"] in f.get("channelIds", [p["channelId"]]) and (f.get("createdAt") or {}).get("start", "") <= p["createdAt"] and ("status" not in f or p["status"] in f["status"])]
        for o in reversed(i.get("sort") or []):
            t.sort(key=lambda p: p[o["field"]] or "", reverse=o["direction"] == "desc")
        da = int(v.get("after") or 0); fine = da + min(v.get("first") or 10, s.modo.get("pagina", 100))
        return {"r": {"edges": [{"cursor": "x", "node": p} for p in t[da:fine]], "pageInfo": {"hasNextPage": fine < len(t), "hasPreviousPage": False, "endCursor": str(fine)}}}

    def deletePost(s, v):
        p = s.uno(v["input"]["id"])
        if not p:
            return s.ness()
        s.post.remove(p)
        return {"r": {"__typename": "DeletePostSuccess", "id": p["id"]}}

    creati = property(lambda s: sum(r == "createPost" for r, _ in s.arrivi))
    base = property(lambda s: f"http://127.0.0.1:{s.srv.server_port}")


def limiti(r15=98, r24=598, r30=2969, t=600):
    """Le intestazioni come le scrive la guida di Buffer: una per finestra."""
    v = (("15m", r15, 150, 900), ("24h", r24, 600, 86400), ("30d", r30, 3000, 2592000))
    return [("RateLimit", f'"{k}"; r={r}; t={min(t, w)}') for k, r, _, w in v] + [("RateLimit-Policy", f'"{k}"; q={q}; w={w}; pk=:ZjJjZjVm:') for k, _, q, w in v]


def nucleo(app, base, nome="tiktok.py", giri="0,0"):
    """app/<nome> della dashboard finta: il programma VERO di /app, ma con Buffer finto. Le variabili non passano dall'operaio, quindi stanno nel file."""
    (app / nome).write_text(f"""import os, runpy, sys
os.environ.update(TIKTOK_BASE={base!r}, TIKTOK_CARICO={base + "/uploads"!r}, TIKTOK_GIRI={giri!r})
sys.path[0] = "/app"; sys.argv[0] = "/app/{nome}"
runpy.run_path(sys.argv[0], run_name="__main__")
""", "utf-8")
