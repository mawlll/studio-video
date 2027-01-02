"""Numeri, grafici e aspetto, dal PC:  python tests/collaudo_numeri.py  (circa mezzo minuto; stesse variabili di collaudo_pannello.py: PAGINA, STUDIO,
FOTO, PARTI; OGGI=aaaa-mm-gg per provare tutto come se fosse quel giorno). Quattro parti insieme, senza rete: «lettura» (googleapiclient vero, risposte finte), «pagina» (dati strani e vuoti), «giorni» (un canale finto letto giorno dopo giorno), «occhi» (Chromium, dati finti)."""
import json, os, random, re, shutil, subprocess, sys, tempfile, threading, time
from datetime import date, datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_collegamenti as K
from collaudo_pannello import PAGINA, PAROLA, STUDIO, accesso, ambiente, dati, esito, ok
QUI = Path(__file__).resolve().parent
OGGI = date.fromisoformat(os.environ["OGGI"]) if os.environ.get("OGGI") else date.today()
# giorni finti in cui il grafico cambia forma (cambio d'anno e di mese, bisestile): provati sempre, qualunque giorno sia oggi
CAMBI = [date.fromisoformat(x) for x in "2022-12-30 2022-12-31 2023-01-01 2023-01-02 2023-01-03 2023-01-04 2023-02-01 2023-03-01 2023-03-02 2023-03-03 2023-06-15 2024-01-01 2024-02-29".split()]
GIORNI_VISTI = [date(2023, m, 2) for m in range(1, 13)] + [date.fromisoformat(x) for x in ("2022-12-31", "2023-01-01", "2023-01-03", "2024-01-01")]


def numeri_finti(fine, giorni=700, seme=7):
    """Dati finti: poche visite, picchi dopo ogni uscita."""
    r, inizio = random.Random(seme), fine - timedelta(days=giorni)
    usciti = sorted({inizio + timedelta(days=r.randrange(5, giorni - 3)) for _ in range(34)} | {fine - timedelta(days=x) for x in (9, 16, 80, 87, 150, 200)})
    g = []
    for k in range(giorni + 1):
        q = inizio + timedelta(days=k)
        spinta = sum(max(0, 40 - 6 * (q - u).days) for u in usciti if 0 <= (q - u).days < 7) * (0.05 if k > giorni - 28 else .4 if k > giorni - 364 else 1)
        v = int(r.random() * (1.4 if k > giorni - 56 else 6) + spinta * r.random())
        g.append([q.isoformat(), v, round(v * (.6 + r.random() * 2), 1), int(r.random() < v / 90)])
    nomi = ["Come nasce un faro di cartone", "Cavi in ordine in dieci minuti", "La lampada del nonno torna a fare luce", "Un banco da lavoro con due assi", "Perché il ferro arrugginisce", "La vite spanata: tre rimedi",
            "Colla o viti?", "Il trapano a colonna, da zero", "Una mensola che non cade", "Ho provato la vernice più economica del negozio, e questo è il risultato dopo sei mesi all'aperto"]
    ids = [f"FINTO{k:06d}" for k in range(len(usciti))]
    titoli = {i: nomi[k % len(nomi)] + (f" {k // len(nomi) + 1}" if k >= len(nomi) else "") for k, i in enumerate(ids)}
    primi = lambda m: [{"id": ids[k], "titolo": titoli[ids[k]], "visite": x} for k, x in enumerate(m)]
    return {"inizio": inizio.isoformat(), "fino": fine.isoformat(), "giorni": g, "uscite": [[u.isoformat(), i] for u, i in zip(usciti, ids)], "titoli": titoli,
            "video": {"28": primi([9, 6, 4, 2, 1]), "12": primi([400, 200, 100, 50, 40, 30, 20, 10, 8, 5]), "tutto": primi([500, 400, 300, 200, 100, 50, 40, 30, 20, 10])},
            "canale": {"visite": sum(x[1] for x in g) + 12, "video": len(ids), "iscritti": 100}, "ora": time.time() - 3700, "provato": time.time() - 3700, "guasto": None}


def con_coda(d, pochi=False, uniti=False, oggi=OGGI):
    """Come d, con sette video usciti da quando Analytics si e' fermato (tre giorni fa) e i loro contatori. `pochi`: quasi nessuna visita gia' contata, 35 su 3.170. Tre giorni stimati, o con `uniti` gli ultimi due insieme; con "prima" i primi due."""
    fino = date.fromisoformat(d["fino"])
    nuovi = {f"NUOVO{k:06d}": (fino + timedelta(days=k // 2), n, x) for k, (n, x) in enumerate((("Un tavolo da due pallet", 1000), ("Affilare uno scalpello", 800), ("La cerniera che cigola", 600), ("Una scatola senza chiodi", 400), ("Stuccare un buco nel muro", 200), ("Il nodo che non si scioglie", 100), ("Un gancio con il filo di ferro", 50)))}
    g = [[a, v, m, s] if not pochi or a < (oggi - timedelta(days=30)).isoformat() else [a, {3: 20, 0: 15}.get(k, 0), {3: 8, 0: 3}.get(k, 0), 0] for k, (a, v, m, s) in ((((fino - date.fromisoformat(x[0])).days), x) for x in d["giorni"])]
    q = [(fino + timedelta(days=k)).isoformat() for k in (1, 2, 3)]; stime = [[q[0], q[1], 2450], [q[2], q[2], 685]] if uniti == "prima" else [[q[0], q[0], 1000], [q[1], q[2], 2135]] if uniti else [[q[0], q[0], 1000], [q[1], q[1], 1450], [q[2], q[2], 685]]
    lista = [{"id": i, "titolo": t, "visite": n} for i, (_, t, n) in nuovi.items()]
    return d | {"giorni": g, "uscite": d["uscite"] + [[q.isoformat(), i] for i, (q, _, _) in nuovi.items()], "titoli": d["titoli"] | {i: t for i, (_, t, _) in nuovi.items()},
                "video": {k: sorted(lista + v, key=lambda x: -x["visite"])[:10] for k, v in d["video"].items()},
                "adesso": {"ora": time.time() - 600, "oggi": oggi.isoformat(), "soglia": (oggi - timedelta(days=27)).isoformat(), "coda": 3135, "stime": stime, "vecchi": True, "video": {i: 150 for _, i in d["uscite"]} | {i: n for i, (_, _, n) in nuovi.items()}}}


def consigli_finti():
    v = lambda i, titolo, visite, **k: {"id": i, "titolo": titolo, "uscito": "2026-12-20", "secondi": 65, "visite": visite} | k
    idea = lambda titolo, formato, simile: {"titolo": titolo, "formato": formato, "argomento": "Si mostrano tre viti diverse e quando si usa ognuna. Alla fine una prova di tenuta sullo stesso pezzo di legno.", "perche": "Il video sulla vite spanata ha 839 visite.", "simile": simile}
    return {"ora": time.time() - 60, "provato": time.time() - 60, "guasto": None, "senza": None, "chi": "Gemini", "scritti": time.time() - 60,
            "miei": [v("AAAAAAAAAA1", "La vite spanata: tre rimedi", 839, mi_piace=12, commenti=3), v("AAAAAAAAAA2", "Colla o viti?", 57, mi_piace=None, commenti=0)],
            "argomenti": [{"da": "La vite spanata", "q": "viti legno", "video": [v("BBBBBBBBBB1", "Viti da legno: quale scegliere, spiegato una volta per tutte senza parole difficili", 1200, canale="Falegname"), v("BBBBBBBBBB2", "Colla forte", None, canale="Banco")]}, {"da": "x", "q": "vuota", "video": []}],
            "consigli": {"andamento": ["Il video più visto spiega un guasto comune e dà rimedi pratici.", "I dati sono ancora pochi per dirlo con sicurezza."], "idee": [idea("Tre viti per il legno", "short", "BBBBBBBBBB1"), idea("Colla e viti insieme", "lungo", None), idea("Togliere una vite rotta", "short", "BBBBBBBBBB2")]}}


# ------------------------------------------------------------------ parte «lettura»
def lettura():
    t = Path(tempfile.mkdtemp()); os.environ["USCITE"] = str(t); sys.path.insert(0, "/app")
    import conti_ai, credito, progetto, punti, statistiche, youtube
    from googleapiclient.discovery import build
    from googleapiclient.http import HttpMockSequence
    for m in (progetto, youtube, statistiche):
        m.USCITE = t
    youtube.SEGRETI = t; (t / "canale.json").write_text('{"id": "UCmio", "titolo": "Mio"}')
    si = lambda d: ({"status": "200"}, json.dumps(d))
    no = lambda s, m: ({"status": str(s), "content-type": "application/json"}, json.dumps({"error": {"code": s, "message": "SEGRETO", "errors": [{"reason": m}]}}))
    canale = lambda i="UCmio", n=3: {"items": [{"id": i, "snippet": {"title": "Mio", "publishedAt": "2026-01-10T05:00:00Z"}, "statistics": {"viewCount": "50", "videoCount": str(n), "subscriberCount": "100"},
                                                "contentDetails": {"relatedPlaylists": {"uploads": "UUx"}}}]}
    video = {"items": [{"id": "AAAAAAAAAA1", "snippet": {"title": "Uno", "publishedAt": "2026-03-05T03:00:00Z"}, "status": {"privacyStatus": "public"}},
                       {"id": "AAAAAAAAAA2", "snippet": {"title": "Nascosto", "publishedAt": "2026-03-06T12:00:00Z"}, "status": {"privacyStatus": "private"}}]}
    tab = lambda nomi, righe: si({"columnHeaders": [{"name": x} for x in nomi], "rows": righe} if righe is not None else {"columnHeaders": [{"name": x} for x in nomi]})
    G = ("day", "views", "estimatedMinutesWatched", "subscribersGained", "subscribersLost")

    class Sequenza(HttpMockSequence):
        def __init__(self, *a):
            super().__init__(*a); self.viste = []

        def request(self, uri, *a, **k):
            self.viste.append(uri)
            return super().request(uri, *a, **k)

    def fai(yt, an):
        a, b = Sequenza(list(yt)), Sequenza(list(an))
        g = statistiche.aggiorna(build("youtube", "v3", http=a, cache_discovery=False, requestBuilder=punti.richiesta()),
                                 build("youtubeAnalytics", "v2", http=b, cache_discovery=False, requestBuilder=punti.richiesta()), date(2026, 3, 31))
        return g, json.loads((t / "statistiche.json").read_text("utf-8")), b.viste
    base = (si(canale()), si(canale()), si({"items": [{"contentDetails": {"videoId": x}} for x in ("AAAAAAAAAA1", "AAAAAAAAAA2")]}), si(video))
    buone = (tab(G, [["2026-03-27", 3, 7.26, 2, 1], ["2026-03-28", 0, 0, 0, 1]]), tab(("video", "views"), [["AAAAAAAAAA1", 3], ["AAAAAAAAAA9", 0]]), tab(("video", "views"), [["AAAAAAAAAA9", 5]]), tab(("video", "views"), None))
    g, d, viste = fai(base, buone)
    ok("senza contatori: niente coda, il pubblico resta con numero ignoto e non zero", d["adesso"] | {"ora": 0} == {"ora": 0, "oggi": "2026-03-31", "soglia": "2026-03-04", "coda": 0, "stime": [[f"2026-03-{x}"] * 2 + [0] for x in (29, 30, 31)], "vecchi": False, "interi": False, "letti": 2, "video": {"AAAAAAAAAA1": None}, "tolti": {}} and time.time() - d["adesso"]["ora"] < 9)
    ok(f"letti: nessun guasto {g}", g is None and d["guasto"] is None and time.time() - d["ora"] < 9)
    ok("giorni: visite, minuti, iscritti netti", d["giorni"] == [["2026-03-27", 3, 7.3, 1], ["2026-03-28", 0, 0.0, -1]] and d["fino"] == "2026-03-28")
    ok("inizio e uscite nel giorno del Pacifico, come i giorni di YouTube", d["inizio"] == "2026-01-09" and d["uscite"] == [["2026-03-04", "AAAAAAAAAA1"]])
    ok("un privato non e' un'uscita e il suo titolo non esce", "Nascosto" not in json.dumps(d))
    ok("i piu' visti: zeri fuori, video tolto senza titolo inventato", d["video"] == {"28": [{"id": "AAAAAAAAAA1", "titolo": "Uno", "visite": 3}], "12": [{"id": "AAAAAAAAAA9", "titolo": None, "visite": 5}], "tutto": []})
    ok("28 giorni e 52 settimane contati dall'ultimo giorno vero", "startDate=2026-03-01&endDate=2026-03-28" in viste[1] and "startDate=2026-01-09" in viste[2] and "maxResults=200" in viste[1] and all("ids=channel%3D%3DMINE" in x for x in viste))
    p = [json.loads(x) for x in (t / "punti.jsonl").read_text().splitlines()]
    ok(f"costo: 4 punti, le statistiche non ne tolgono {[x['m'] for x in p]}", sum(x["c"] for x in p) == 4)
    prima = d
    for nome, yt, an, atteso in (("permesso mancante", base, [no(403, "insufficientPermissions")], "permesso"), ("API spenta", base, [no(403, "accessNotConfigured")], "spento"), ("403 senza sigla nota", base, [no(403, "boh")], "permesso"),
                                 ("quota", [no(403, "quotaExceeded")], [], "quota"), ("YouTube in errore", [no(503, "backendError")], [], "rete"), ("un altro canale", [si(canale("UCaltro"))], [], "collegare"), ("risposta strana", [si({"items": [{}]})], [], "altro")):
        g, d, _ = fai(yt, an)
        ok(f"{nome}: {g}, restano i numeri di prima", g == d["guasto"] == atteso and {k: v for k, v in d.items() if k not in ("provato", "guasto")} == {k: v for k, v in prima.items() if k not in ("provato", "guasto")} and "SEGRETO" not in json.dumps(d))
    # la coda: visite dopo l'ultimo giorno di Analytics. Il caso tipico: Analytics fermo a tre giorni fa, 35 visite contate, migliaia nei contatori
    T, OGGI = ("video", "views"), date(2022, 12, 31)
    def coda_(video, giorni, gia, liste=(None, None, None), oggi=OGGI, nato="2021-01-10T05:00:00Z"):
        """video = [(id, uscito il, contatore o None, stato)]"""
        c = canale(n=len(video)); c["items"][0]["snippet"]["publishedAt"] = nato
        v = {"items": [{"id": i, "snippet": {"title": "T" + i, "publishedAt": f"{g}T20:00:00Z"}, "status": {"privacyStatus": s}, "statistics": {} if n is None else {"viewCount": str(n)}} for i, g, n, s in video]}
        a, b = Sequenza([si(c), si(c), si({"items": [{"contentDetails": {"videoId": x[0]}} for x in video]}), si(v)]), Sequenza([tab(G, giorni), *([tab(T, gia)] if gia is not None else []), *(tab(T, x) for x in liste)])
        (t / "statistiche.json").unlink(missing_ok=True)      # ogni caso senza storia: quella la prova la parte «giorni»
        g = statistiche.aggiorna(build("youtube", "v3", http=a, cache_discovery=False, requestBuilder=punti.richiesta()), build("youtubeAnalytics", "v2", http=b, cache_discovery=False, requestBuilder=punti.richiesta()), oggi)
        d = json.loads((t / "statistiche.json").read_text("utf-8")); assert g is None, d
        return d, a.viste, b.viste
    V = lambda k: f"NUOVO{k:06d}"
    nuovi = [(V(1), "2022-12-28", 1000, "public"), (V(2), "2022-12-29", 800, "public"), (V(3), "2022-12-29", 600, "public"), (V(4), "2022-12-30", 400, "public"), (V(5), "2022-12-30", 200, "public"), (V(6), "2022-12-31", 100, "public"), (V(7), "2022-12-31", 50, "public")]
    vecchio = ("VECCHIO0001", "2022-06-01", 5000, "public"); (t / "punti.jsonl").unlink()
    d, yt, an = coda_([*nuovi, vecchio], [["2022-06-02", 6000, 90, 1, 0], ["2022-12-20", 20, 8, 0, 0], ["2022-12-28", 15, 3, 0, 0]], [[V(1), 15]], ([["VECCHIO0001", 20], [V(1), 15]], [["VECCHIO0001", 6020]], [["VECCHIO0001", 6020]]))
    somma28 = sum(v for g, v, *_ in d["giorni"] if g >= "2022-12-01")
    ok(f"caso tipico: 35 di Analytics + {d['adesso']['coda']} = {somma28 + d['adesso']['coda']}, la somma dei contatori recenti piu' le visite del vecchio", somma28 == 35 and d["adesso"]["coda"] == 3135 and d["adesso"]["vecchi"] and d["adesso"]["soglia"] == "2022-12-04")
    ok("i contati si chiedono dall'inizio del canale fino all'ultimo giorno, solo dei recenti", "startDate=2021-01-09&endDate=2022-12-28" in an[1] and "filters=video%3D%3D" + "%2C".join(V(k) for k in range(1, 8)) + "&" in an[1] and "VECCHIO" not in an[1])
    ok("coda di un vecchio ignota: la finestra finisce all'ultimo giorno contato", not d["adesso"]["interi"] and "startDate=2022-12-01&endDate=2022-12-28" in an[2] and "startDate=2021-12-30&endDate=2022-12-28" in an[3])
    x, yt, an = coda_(nuovi, [["2022-12-28", 10, 2, 0, 0]], [[V(1), 10]], ([[V(1), 10]], [[V(1), 10]], [[V(1), 10]])); ok("solo video recenti: si sa tutto, la finestra arriva a oggi", x["adesso"]["interi"] and "startDate=2022-12-04&endDate=2022-12-28" in an[2] and "startDate=2022-01-02&endDate=2022-12-28" in an[3])
    ok("i piu' visti coi contatori: nei 28 giorni il vecchio ha solo le sue 20", [(x["id"], x["visite"]) for x in d["video"]["28"]] == [*((i, n) for i, _, n, _ in nuovi[:6]), (V(7), 50), ("VECCHIO0001", 20)] and d["video"]["12"][0] == {"id": "VECCHIO0001", "titolo": "TVECCHIO0001", "visite": 6020})
    p = [json.loads(x) for x in (t / "punti.jsonl").read_text().splitlines()][:4]
    ok(f"stesso costo di prima: {sum(x['c'] for x in p)} punti, {len(yt)} richieste", sum(x["c"] for x in p) == 4 == len(yt) and "statistics" in yt[3])
    uno_ = lambda *x, **k: coda_(*x, **k)[0]["adesso"]
    S28 = [["2022-12-28", 10, 2, 0, 0]]
    ok("uscito nell'ultimo giorno contato, contato in parte", uno_([(V(1), "2022-12-28", 100, "public")], S28, [[V(1), 10]])["coda"] == 90)
    ok("contatore piu' basso di Analytics: niente meno, e non mangia gli altri", uno_([(V(1), "2022-12-20", 5, "public"), (V(2), "2022-12-20", 30, "public")], S28, [[V(1), 9], [V(2), 1]])["coda"] == 29)
    x = uno_([(V(1), "2022-12-29", None, "public"), (V(2), "2022-12-29", 7, "public")], S28, [])
    ok("contatore assente: ignoto, non zero", x["coda"] == 7 and x["video"] == {V(1): None, V(2): 7})
    ok("il 28esimo giorno e' dentro, il 29esimo fuori", uno_([(V(1), "2022-12-04", 50, "public"), (V(2), "2022-12-03", 1000, "public")], S28, [])["coda"] == 50)
    ok("solo video vecchi: la differenza coi totali storici non si usa", uno_([("VECCHIO0001", "2022-06-01", 9000, "public")], S28, None)["coda"] == 0)
    x, yt, an = coda_([("VECCHIO0001", "2022-06-01", 9000, "public")], S28, None); ok("senza coda i 28 giorni finiscono all'ultimo contato", "startDate=2022-12-01&endDate=2022-12-28" in an[1])
    x = uno_([(V(1), "2022-12-29", 7, "private"), (V(2), "2022-12-29", 0, "private")], S28, []); ok("messo privato dopo: le sue visite contano, quello mai visto non c'e'", x["coda"] == 7 and list(x["video"]) == [V(1)])
    x, yt, an = coda_([(V(1), "2022-12-30", 80, "public")], None, None, (), nato="2022-12-29T20:00:00Z")
    ok("canale nuovo senza Analytics: una sola richiesta, coda e piu' visti ci sono", x["fino"] is None and x["giorni"] == [] and x["adesso"]["coda"] == 80 and len(an) == 1 and x["video"]["28"] == [{"id": V(1), "titolo": "T" + V(1), "visite": 80}])
    x, yt, an = coda_([(V(1), "2022-12-30", 80, "public"), (V(2), "2023-01-01", 20, "public")], [["2022-12-30", 5, 1, 0, 0]], [[V(1), 5]], oggi=date(2023, 1, 2))
    ok("cambio d'anno", x["adesso"]["coda"] == 95 and x["adesso"]["soglia"] == "2022-12-06" and "startDate=2022-12-06&endDate=2022-12-30" in an[2] and x["uscite"][-1] == ["2023-01-01", V(2)])
    x, yt, an = coda_([(V(1), "2022-12-30", 80, "public")], [["2022-10-01", 5, 1, 0, 0]], [], (None, None)); ok("Analytics fermo da mesi: i 28 giorni non si chiedono al contrario", len(an) == 4 and x["adesso"]["coda"] == 80)
    ok("ogni guasto ha parole sue", all(g in statistiche.DETTO for _, g in statistiche.MOTIVI))
    (t / "statistiche.json").write_text("{rotto")
    g, d, _ = fai([si(canale(n=0)), si(canale(n=0))], [tab(G, None)])
    ok("canale senza video e senza visite: vuoto, non rotto", g is None and d["giorni"] == [] and d["fino"] is None and not any(d["video"].values()) and d["adesso"]["coda"] == 0)
    (t / "altrui.json").write_text('{"refresh_token": "SEGRETISSIMO"}'); (t / "statistiche.json").unlink(); (t / "statistiche.json").symlink_to(t / "altrui.json")
    g, d, _ = fai([no(503, "backendError")], []); ok("statistiche.json e' un collegamento: il segreto non viene ricopiato", g == "rete" and "SEGRETISSIMO" not in json.dumps(d) and not (t / "statistiche.json").is_symlink() and "SEGRETISSIMO" in (t / "altrui.json").read_text())
    r = subprocess.run([sys.executable, "/app/statistiche.py"], capture_output=True, text=True, env=os.environ | {"SEGRETI": str(t / "nulla"), "USCITE": str(t)})
    ok(f"non collegato: errore pulito {r.stderr.strip()[-90:]}", r.returncode == 1 and r.stderr.startswith("ERRORE: statistiche: canale non collegato"))
    ok("ambito chiesto a Google: basta quello che c'e'", "https://www.googleapis.com/auth/yt-analytics.readonly" in youtube.AMBITI)
    # consigli
    import ai, consigli, immagini
    consigli.USCITE = t; (t / "punti.jsonl").unlink()
    def uno(i, titolo, visite, tags=(), stato="public", cat="27", canale="UCmio", lingua=None, quando="2026-12-20T10:00:00Z", d=""):
        return {"id": i, "status": {"privacyStatus": stato}, "contentDetails": {"duration": "PT1M5S"}, "statistics": {} if visite is None else {"viewCount": str(visite), "likeCount": "2"},
                "snippet": {"title": titolo, "description": d, "publishedAt": quando, "tags": list(tags), "categoryId": cat, "channelId": canale, "channelTitle": "Canale " + canale} | ({"defaultAudioLanguage": lingua} if lingua else {})}
    M = [uno("AAAAAAAAAA1", "Usare la moka", 839, ("moka", "caffè", "tuttoattaccato"), d="Un caffè buono"), uno("AAAAAAAAAA2", "Segreto", 9999, ("x",), "private"), uno("AAAAAAAAAA3", "Brano", 5000, ("rock",), cat="10"), uno("AAAAAAAAAA4", "La camomilla", 57, ("camomilla", "acquabollente"))]
    A = [uno("BBBBBBBBBB1", "Moka pulita", 1200, canale="UCa", lingua="it-IT"), uno("BBBBBBBBBB2", "Moka pot", 10 ** 6, canale="UCb", lingua="en"), uno("BBBBBBBBBB3", "Tisana", None, canale="UCc")]
    trovati = lambda *x: si({"items": [{"id": {"videoId": i}, "snippet": {"channelId": c}} for i, c in x]})
    giro = lambda: [si(canale()), si(canale()), si({"items": [{"contentDetails": {"videoId": x["id"]}} for x in M]}), si({"items": M}), trovati(("BBBBBBBBBB1", "UCa"), ("BBBBBBBBBB2", "UCb"), ("AAAAAAAAAA1", "UCmio")), trovati(("BBBBBBBBBB1", "UCa"), ("BBBBBBBBBB3", "UCc")), si({"items": A})]

    def consiglia(yt, chi=None, risposta=None):
        h, viste = Sequenza(list(yt)), []
        immagini.chi_scrive = lambda: chi
        def scrivi(i, m, c, dd, giri=2):
            viste.append((i, c, dd))
            if isinstance(risposta, Exception):
                raise risposta
            return {"risultato": json.loads(json.dumps(risposta))}
        ai.scrivi = scrivi
        g = consigli.aggiorna(build("youtube", "v3", http=h, cache_discovery=False, requestBuilder=punti.richiesta()))
        return g, json.loads((t / "consigli.json").read_text("utf-8")), h.viste, viste
    g, c, viste, chieste = consiglia(giro())
    ok(f"consigli: letti, senza chiave gratuita solo i numeri {g}", g is None and c["guasto"] is None and c["consigli"] is None and c["senza"] == "chiave" and not chieste)
    ok("consigli: solo i miei pubblici, numeri uguali a quelli di YouTube", [(x["id"], x["visite"], x["mi_piace"], x["commenti"], x["secondi"]) for x in c["miei"]] == [("AAAAAAAAAA1", 839, 2, None, 65), ("AAAAAAAAAA3", 5000, 2, None, 65), ("AAAAAAAAAA4", 57, 2, None, 65)] and "Segreto" not in json.dumps(c))
    ok(f"consigli: ricerche dai tag veri, brani musicali fuori {[a['q'] for a in c['argomenti']]}", [a["q"] for a in c["argomenti"]] == ["moka caffè", "camomilla"])
    ok("consigli: niente video miei, stranieri o doppi; numero nascosto = non si sa", [[(x["id"], x["visite"]) for x in a["video"]] for a in c["argomenti"]] == [[("BBBBBBBBBB1", 1200)], [("BBBBBBBBBB3", None)]])
    ok("consigli: ricerca in Italia, per attinenza, recente", all(x in viste[4] for x in ("regionCode=IT", "relevanceLanguage=it", "order=relevance", "publishedAfter=", "type=video")))
    p = [json.loads(x) for x in (t / "punti.jsonl").read_text().splitlines()]; ok(f"consigli: 5 punti, 2 ricerche a parte {[x['m'] for x in p]}", sum(x["c"] for x in p) == 5 and sum(x["m"] == "search.list" for x in p) == 2)
    R = {"andamento": ["Va bene la moka."], "idee": [{"titolo": "Pulire la moka", "formato": "short", "argomento": "Come si fa.", "perche": "Nasce dalla moka.", "simile": 1}, {"titolo": "Altro", "formato": "lungo", "argomento": "Boh.", "perche": "", "simile": 0}]}
    g, c, _, chieste = consiglia(giro(), {"id": "k1", "nome": "Finta", "tipo": "gratuita"}, R)
    ok("consigli: idee dell'AI, il numero diventa il video simile", g is None and c["chi"] == "Finta" and c["senza"] is None and [x["simile"] for x in c["consigli"]["idee"]] == ["BBBBBBBBBB1", None])
    ok("consigli: i dati mandati passano il controllo del compito", chieste[0][:2] == ("k1", "consigli") and len(ai.COMPITI["consigli"](chieste[0][2])) == 5 and "AAAAAAAAAA1" not in json.dumps(chieste[0][2]))
    prima = c; g, c, _, _ = consiglia([no(403, "quotaExceeded")])
    ok("consigli: quota finita, restano quelli di prima", g == c["guasto"] == "quota" and c["consigli"] == prima["consigli"] and c["ora"] == prima["ora"] and "SEGRETO" not in json.dumps(c))
    (t / "consigli.json").write_text(json.dumps(prima | {"ora": time.time() - 31 * 86400})); g, c, _, _ = consiglia([no(503, "backendError")])
    ok("consigli: oltre 30 giorni i numeri altrui si buttano", g == "rete" and set(c) == {"provato", "guasto"})
    K1 = {"id": "k1", "nome": "Finta", "tipo": "gratuita"}
    g, c, _, _ = consiglia(giro(), K1, ai.Guasto("rete", "SEGRETO")); ok("consigli: AI rotta, i numeri restano", g is None and c["senza"] == "risposta" and c["consigli"] is None and len(c["miei"]) == 3)
    (t / "consigli.json").write_text(json.dumps(prima)); g, c, _, _ = consiglia(giro(), K1, ai.Guasto("limite", "x"))
    ok("consigli: AI rotta, le idee di prima restano con la loro data", g is None and c["senza"] == "risposta" and c["consigli"] == prima["consigli"] and c["scritti"] == prima["scritti"] and c["ora"] > prima["ora"])
    (t / "consigli.json").write_text(json.dumps(prima | {"scritti": time.time() - 31 * 86400})); g, c, _, _ = consiglia(giro(), K1, ai.Guasto("limite", "x")); ok("consigli: idee oltre 30 giorni buttate", c["consigli"] is None and c["scritti"] is None)
    meta = c | {"senza": "meta", "ora": time.time() - 600}; (t / "consigli.json").write_text(json.dumps(meta)); g, c, viste, chieste = consiglia([], K1, R)
    ok("consigli: interrotti durante l'AI, si riparte senza rifare ricerche", g is None and viste == [] and len(chieste) == 1 and c["senza"] is None and len(c["consigli"]["idee"]) == 2)
    (t / "consigli.json").write_text("[" * 200000); g, c, _, _ = consiglia(giro()); ok("consigli: file di prima rovinato, si rifa'", g is None and len(c["miei"]) == 3)
    class Morto(BaseException): pass
    try:
        ai_, immagini.chi_scrive = immagini.chi_scrive, None; consigli.immagini = type("I", (), {"chi_scrive": staticmethod(lambda: (_ for _ in ()).throw(Morto()))}); (t / "consigli.json").unlink()
        consigli.aggiorna(build("youtube", "v3", http=Sequenza(giro()), cache_discovery=False, requestBuilder=punti.richiesta()))
    except Morto:
        pass
    consigli.immagini = immagini; c = json.loads((t / "consigli.json").read_text()); ok("consigli: ucciso durante l'AI, i numeri sono gia' salvati", c["senza"] == "meta" and len(c["miei"]) == 3 and c["provato"] > 1)
    M2 = [uno("CCCCCCCCCC1", "Usare la | moka -guida \u202e", 5)]; A2 = [uno("BBBBBBBBBB4", "\u200b\u200e", 1, canale="UCa"), uno("BBBBBBBBBB5", "Best pot", 1, canale="UCa") | {}, uno("BBBBBBBBBB6", "In \u202ediretta", 1, canale="UC\u202eb")]
    A2[1]["snippet"]["defaultLanguage"] = "en"; A2[2]["contentDetails"] = {"duration": "P0D"}; (t / "consigli.json").unlink()
    g, c, viste, _ = consiglia([si(canale()), si(canale()), si({"items": [{"contentDetails": {"videoId": "CCCCCCCCCC1"}}]}), si({"items": M2}), si({"items": [{"id": {}}, *({"id": {"videoId": x["id"]}} for x in A2)]}), si({"items": A2})])
    ok(f"consigli: ricerca senza segni speciali {[a['q'] for a in c['argomenti']]}", c["argomenti"][0]["q"] == "usare la moka guida")
    ok("consigli: titoli vuoti e lingue dichiarate fuori, segni strani via, durata non nota", [(x["titolo"], x["canale"], x["secondi"]) for x in c["argomenti"][0]["video"]] == [("In diretta", "Canale UCb", None)] and "\\u202e" not in json.dumps(c))
    P = [uno(f"P{k:010d}", "Privato", 0, stato="private") for k in range(50)]
    g, c, _, _ = consiglia([si(canale()), si(canale()), si({"items": [{"contentDetails": {"videoId": x["id"]}} for x in P + M2]}), si({"items": P}), si({"items": M2}), si({"items": []})]); ok("consigli: 50 privati davanti non nascondono i pubblici", [x["id"] for x in c["miei"]] == ["CCCCCCCCCC1"])
    g, c, _, _ = consiglia([si(canale(n=0)), si(canale(n=0))]); ok("consigli: canale vuoto", g is None and c["senza"] == "vuoto" and c["miei"] == c["argomenti"] == [])
    # storia dell'AI
    ora = int(time.time())
    credito._aggiungi({"ts": ora, "k": "a", "pag": 1, "in": 100, "out": 1000}); credito._aggiungi({"ts": ora, "k": "b", "esaurita": 1})
    x = conti_ai.giorni([{"ts": ora, "k": "z", "in": 5, "out": 7, "usd": .5}, {"ts": ora, "k": "z", "errore": "rete"}, {"ts": ora - 40 * 86400, "k": "z", "in": 5, "out": 7, "usd": .5}, {"ts": ora - 86400 * 3, "k": "z", "in": 1, "out": 1, "usd": None}])
    q = x["giorni"][x["fino"]]
    ok(f"storia AI: testi e voce, senza errori ne' giorni vecchi {x}", len(x["giorni"]) == 2 and (q["testi"], q["voce"], q["token"]) == (1, 1, 12) and .5 < q["usd"] < .6)
    esito()


# ------------------------------------------------------------------ parte «pagina»
def pagina():
    t = Path(tempfile.mkdtemp()); dati(t); accesso(t / "segreti_pannello/pannello.json")
    os.environ.update(ambiente(t) | {"TITOLO": " Canale <b>di\u202e prova</b> "})
    sys.path.insert(0, "/pannello")
    import comune, numeri, pagine, web
    from types import SimpleNamespace as S
    f = t / "uscite/statistiche.json"
    ok("titolo da configurazione, innocuo", pagine.NOME == "Canale &lt;b&gt;di prova&lt;/b&gt;" and pagine.NOME in pagine.cornice("", "n", "g") and "Canale" not in pagine.accesso())
    r = subprocess.run([sys.executable, "-c", "import pagine; print(pagine.NOME)"], capture_output=True, text=True, cwd="/pannello", env=os.environ | {"TITOLO": "  "})
    ok("titolo non messo: quello neutro", r.stdout.strip() == "Il mio canale")
    ok("fuori non si vede nemmeno il menu", "Numeri" not in pagine.accesso())

    def vedi(d=None, periodo="12"):
        if d is not None:
            f.write_text(d if isinstance(d, str) else json.dumps(d))
        req = S(query_params={"periodo": periodo} if periodo else {}, scope={"gettone": "G", "path": "/numeri"})
        r = numeri.pagina(req)
        x = r.body.decode()
        assert r.status_code == 200 and "unsafe-inline" not in r.headers["content-security-policy"]
        return x
    canale = lambda x: x[x.index('class="visite"'):x.index('id="ai"')]
    x = canale(vedi()); ok("mai letti: lo dice, nessun numero", "non sono ancora stati letti" in x and "<svg" not in x and "<dd>" not in x)
    for nome, d in {"rotto": "{", "lista": "[]", "vuoto": "{}", "giorni strani": {"ora": 1, "inizio": "2026-01-01", "fino": "2026-01-02", "giorni": [["x", 1, 1, 1]]}, "infinito": '{"ora": 1e999, "inizio": 5}', "rovescio": {"ora": 1, "inizio": "2026-05-01", "fino": "2026-01-02"},
                    "anno 1": {"ora": 1, "inizio": "0001-01-01", "fino": "9999-12-31"}, "video strani": {"ora": 1, "inizio": "2026-01-01", "fino": "2026-01-02", "giorni": [], "video": {"12": [{"id": 5, "visite": 1}]}}}.items():
        ok(f"file {nome}: pagina in piedi, nessun numero", "non sono ancora stati letti" in canale(vedi(d)))
    x = canale(vedi({"provato": time.time(), "guasto": "permesso"}))
    ok("senza permesso: lo dice e spiega cosa fare", "non ha il permesso delle statistiche" in x and "collega" in x and "<svg" not in x and "non sono ancora stati letti" not in x)
    ok("API spenta e guasto sconosciuto: parole giuste", "YouTube Analytics API" in canale(vedi({"guasto": "spento"})) and "non è riuscita" in canale(vedi({"guasto": "<x>"})) and "non è riuscita" in canale(vedi({"guasto": ["a"]})))
    fine = date(2026, 3, 25)
    d = numeri_finti(fine)
    x = canale(vedi(d | {"guasto": "rete"})); ok("guasto con numeri vecchi: si vedono, con la data", "non ha risposto" in x and "numeri letti" in x and "<svg" in x)
    y = {date.fromisoformat(a): b for a, b, _, _ in d["giorni"]}
    for periodo, n in (("28", 28), ("12", 364), ("tutto", 9999)):
        x = canale(vedi(d, periodo))
        vero = sum(v for g, v in y.items() if fine - g < timedelta(days=n))
        tabella = [int(z.replace(".", "")) for z in re.findall(r"</th><td>([\d.]+)</td><td>", x)]
        quanti = {"28": 28, "12": 52}.get(periodo) or len({(g.year, g.month) for g in y})
        cifra = int(re.search(r"Visite</dt><dd><b>([\d.]+)", x)[1].replace(".", ""))
        ok(f"{periodo}: cifra {cifra} = tabella = dati {vero}, {len(tabella)} righe", cifra == vero == sum(tabella) and len(tabella) == quanti)
        ok(f"{periodo}: tre disegni, stesse colonne, senza stili ne' script", x.count("<svg") == 3 and x.count('class="voce"') == 3 * quanti and "style=" not in x and "<script" not in x)
        prima = sum(v for g, v in y.items() if n <= (fine - g).days < 2 * n)
        ok(f"{periodo}: confronto col periodo prima", (f"{numeri.mila(prima)} nei" in x) if periodo == "28" else ("niente confronto" in x) if periodo == "12" else "dal " in x)
        usciti = sum(int(z or 0) for z in re.findall(r"</td><td>(\d*)</td></tr>", x)); ok(f"{periodo}: uscite segnate tutte {usciti}", usciti == sum(fine - date.fromisoformat(u) < timedelta(days=n) for u, _ in d["uscite"]))
    ok("di serie 12 mesi", 'periodo=12" aria-current=true' in vedi(d, "") and 'periodo=12" aria-current=true' in vedi(d, "<x>"))
    def code_(oggi, ok):
        # visite fino a oggi: la coda
        v = lambda s: int(s.replace(".", "")) if s != "?" else None
        cifra = lambda x: v(re.search(r"Visite</dt><dd><b>([\d.?]+)", x)[1])
        tab_ = lambda x: [v(z) for z in re.findall(r"</th><td>([\d.?]+)</td><td>", x)]
        fino = oggi - timedelta(days=3); G_ = lambda g: g.isoformat()
        vero = {"inizio": G_(oggi - timedelta(days=600)), "fino": G_(fino), "ora": time.time() - 60, "provato": time.time() - 60, "guasto": None, "canale": {"visite": 8000, "video": 40, "iscritti": 100}, "titoli": {},
                "giorni": [[G_(oggi - timedelta(days=200)), 6000, 900, 3], [G_(fino - timedelta(days=40)), 14, 5, 0], [G_(fino - timedelta(days=8)), 20, 8, 0], [G_(fino), 15, 3, 0]],
                "uscite": [[G_(oggi - timedelta(days=200)), "VECCHIO0001"], *([G_(fino + timedelta(days=k // 2)), f"NUOVO{k:06d}"] for k in range(7))],
                "video": {k: [{"id": "NUOVO000001", "titolo": "Nuovo", "visite": 1000}] for k in ("28", "12", "tutto")},
                "adesso": {"ora": time.time() - 60, "oggi": G_(oggi), "soglia": G_(oggi - timedelta(days=27)), "coda": 3135, "vecchi": True, "video": {"VECCHIO0001": 5000, "NUOVO000001": 3150}}}
        for periodo, atteso in (("28", 3170), ("12", 9184), ("tutto", 9184)):
            x = canale(vedi(vero, periodo)); r = tab_(x)
            # in «Tutto» (colonne di un mese) i primi giorni del mese cambiano le cose: giorni uniti a cavallo di due mesi hanno una colonna loro, e un mese senza giorni contati e' tutto stima
            in_parte = periodo == "12" or periodo == "tutto" and fino.month == oggi.month
            insieme = periodo == "28" or periodo == "tutto" and fino.month != oggi.month
            ok(f"coda {periodo}: cifra {cifra(x)} = tabella, nessuna riga doppia", cifra(x) == atteso == sum(r) and r[0] >= 3135 and (r[0] == 3135 or periodo != "28") and x.count('class="colonna conto"') == 3 and x.count("<small>") == 1 and ("in parte stima<" in x) == in_parte)
            ok(f"coda {periodo}: spiegata in legenda e testo, uscite di quei giorni segnate", "Tratteggio: stima dai contatori dei video, dal" in x and ("insieme: le letture non bastano a separarli" in x) == insieme and "mancano quelle dopo il" in x and re.search(r"stima.*?</small></th><td>[\d.]+</td><td>[567]</td>", x) and "numeri piccoli" not in x)
            ok(f"coda {periodo}: minuti e iscritti col loro ultimo giorno", x.count(f"<span>fino al {numeri.gg(fino)}") == 2 and "100 iscritti" in x)
        x = canale(vedi(vero, "28")); ok("coda: il contatore in ritardo del canale non si usa, la somma dei video si'", "8.000" not in x and "8.150" in x and "14 nei 28 giorni prima" in x and "11 min" in x)
        ok("Tutto piu' alto dei contatori: detto perche'", "video cancellati" in canale(vedi(vero, "tutto")) and "video cancellati" not in x)
        ok("pochi giorni di Analytics accanto a migliaia: colonna bassa, non sparita", all(float(a) - float(b) >= 1.9 for a, b in re.findall(r'class="colonna" d="M[\d.]+ (\d+)V([\d.]+)', re.sub(r"V([\d.]+)q0 -([\d.]+)", lambda m: f"V{float(m[1]) - float(m[2]):.1f}q", x))))
        vecchio = {k: z for k, z in vero.items() if k != "adesso"}
        x = canale(vedi(vecchio, "28")); ok("file di prima, senza contatori: come ieri, col giorno in cui finisce", cifra(x) == 35 and "conto" not in re.sub(r"contat", "", x) and "Visite contate fino al" in x and len(tab_(x)) == 28 and "resta indietro" in x)
        con = lambda **k: vero | {"adesso": vero["adesso"] | k}
        for periodo in ("28", "12", "tutto"):
            x = canale(vedi(con(coda=0), periodo)); ok(f"coda ignota, {periodo}: sotto il posto vuoto niente «stima»", "stima</text>" not in x and "graffa" not in x and "Tratteggio" not in x and "stima" not in " ".join(re.findall(r'aria-label="(Visite[^"]*)"', x)) and "non ancora contate" in x)
            x = canale(vedi(con(coda=0, interi=True, vecchi=False, stime=[[G_(fino + timedelta(days=k))] * 2 + [0] for k in (1, 2, 3)]), periodo)); ok(f"stima tutta zero, {periodo}: niente tratteggio, niente legenda del tratteggio", "stima</text>" not in x and "graffa" not in x and "Tratteggio" not in x and "colonna conto" not in x and "non sono saliti" in x and " a ora. Il valore" in x and "non ancora contate" not in x)
        x = canale(vedi(con(coda=0), "28")); ok("coda ignota: «?», mai zero, e il totale dice fin dove arriva", cifra(x) == 35 and tab_(x)[0] is None and "Visite contate fino al" in x and "colonna conto" not in x and "non ancora contate" in x)
        x = canale(vedi(con(ora=time.time() - 3 * 86400) | {"guasto": "rete"}, "28")); ok("numeri di tre giorni fa: niente «a ora»", "a ora" not in re.sub("ancora", "", x) and "alle" in x and "3.170" in x)
        ok("contatore non detto: si dice", "Di un video YouTube non dice" in canale(vedi(con(video={"NUOVO000001": 3150, "NUOVO000002": None}), "28")))
        x = canale(vedi(vero | {"fino": None, "giorni": [], "inizio": G_(oggi - timedelta(days=2))}, "28")); ok("canale nuovo: le visite ci sono, minuti e iscritti ignoti, nessun grafico", cifra(x) == 3135 and x.count("<b>?</b>") == 2 and "<svg" not in x and "Nuovo" in x)
        x = canale(vedi(vero | {"giorni": [[G_(oggi - timedelta(days=60)), 500, 9, 0]], "fino": G_(oggi - timedelta(days=60))}, "28")); ok("Analytics fermo da due mesi: solo la coda, nessun confronto inventato", cifra(x) == 3135 and tab_(x) == [3135] and "nei 28 giorni prima" not in re.sub(r"<span>fino.*?</span>", "", x) and "non ha ancora" not in x)
        cent = [[G_(oggi - timedelta(days=k)), 200, 9, 0] for k in range(3, 120)]
        x = canale(vedi(vero | {"giorni": cent}, "28")); ok("aumento solo della coda: detto a parte, il confronto e' fra giorni contati", "5.600 fino al" in x and "5.600 nei 28 giorni prima<" in x and cifra(x) == 8735)
        x = canale(vedi(con(interi=True, vecchi=False) | {"giorni": cent}, "28")); ok("coda di tutti: 28 giorni fino a oggi contro i 28 prima", cifra(x) == 25 * 200 + 3135 and "5.600 nei 28 giorni prima, +45%" in x and "mancano" not in x)
        x = canale(vedi(con(coda=1), "28")); ok("una visita sola: al singolare, nel testo, nel fumetto e in tabella", "1 visita è arrivata" in x and "non l'ha ancora divisa" in x and "1 visita, stima" in x and "stima</small>" in x and "1 visite" not in x and "nel grafico è una stima" in x)
        x = canale(vedi(con(coda=1), "12")); ok("una sola visita stimata nella settimana: al singolare", "di cui 1 stimata" in x and "1 stimate" not in x)
        aria = lambda x: re.search(r'aria-label="(Visite[^"]*)"', x)[1]
        x = aria(canale(vedi(con(coda=1) | {"giorni": [[G_(fino), 8999, 9, 0]]}, "12"))); ok(f"chi ascolta: colonna quasi tutta contata, solo in parte stima {x[:110]}", "9.000, dal" in x and ", in parte stima. " in x)
        x = aria(canale(vedi(vero, "28"))); ok("chi ascolta: colonna tutta stimata", "3.135, " in x and ", stima. " in x and "in parte" not in x)
        for periodo, n in (("28", "i 28 giorni"), ("12", "i 12 mesi")):
            x, y = (numeri.spiega(numeri.leggi(), periodo) for _ in (1, 2) if vedi(con(coda=3135 if _ == 1 else 0)))
            ok(f"{periodo}: la frase non smentisce il grafico, che va avanti dopo l'ultimo giorno contato", "finiscono" not in x + y and x.endswith(f"nel totale ci sono {n} fino a lì e la stima dei giorni dopo.") and y.endswith(f"nel totale ci sono {n} fino a lì."))
        x = canale(vedi(con(coda=0, interi=True, vecchi=False), "28")); ok("coda zero di tutti i video: e' uno zero vero", tab_(x)[0] == 0 and "non sono saliti" in x)
        x = canale(vedi(con(coda=0), "tutto")); ok("coda zero coi vecchi ignoti: detto cosa manca", "mancano quelle dopo il" in x and "Visite contate fino al" in x)
        # le stime, giorno per giorno
        S3 = lambda *n: [[G_(fino + timedelta(days=k + 1)), G_(fino + timedelta(days=k + 1)), x] for k, x in enumerate(n)]
        righe_ = lambda x: re.findall(r'<tr><th scope="row">(.*?)</th><td>([\d.?]+)</td>', x)
        x = canale(vedi(con(stime=S3(1000, 1500, 635)), "28")); r = righe_(x); viva = datetime.now(numeri.ROMA).date() == oggi
        ok(f"tre giorni stimati: una colonna l'uno, scritto «stima», oggi non finito {r[:3]}", [b for _, b in r[:3]] == ["635", "1.500", "1.000"] and all("<small>stima</small>" in a for a, _ in r[:3]) and (", oggi, finora<" if viva else ", finora<") in r[0][0]
           and x.count('class="colonna conto"') == 9 and x.count('class="sotto">stima</text>') == 3 and cifra(x) == 3170 == sum(tab_(x)) and "insieme" not in x and "3135" not in x)
        ok("la stima e' detta anche a chi ascolta", all("stima dai contatori" in a for a in re.findall(r'aria-label="(Visite[^"]*)"', x)) and x.count('data-valore="635 visite, stima') == 3)
        due = [S3(1000)[0], [G_(oggi - timedelta(days=1)), G_(oggi), 2135]]
        x = canale(vedi(con(stime=due), "28")); r = righe_(x); nome = numeri.tratto(oggi - timedelta(days=1), oggi)
        ok(f"due giorni uniti: una colonna sola, col nome di tutti e due {r[:2]}", r[0][1] == "2.135" and r[0][0].startswith(nome) and x.count(f">{nome}</text>") == 3 and f"{nome.capitalize()} insieme: le letture non bastano" in x and len(r) == 30 and sum(tab_(x)) == 3170)
        x = canale(vedi(con(stime=[[G_(fino + timedelta(days=1)), G_(fino + timedelta(days=2)), 2500], S3(0, 0, 635)[2]]), "28")); nome = numeri.tratto(fino + timedelta(days=1), fino + timedelta(days=2))
        ok(f"giorni uniti prima di un altro: il grafico dice quali sono, a ogni larghezza {nome}", x.count(f'class="sotto">stima, {nome} insieme</text>') == 3)
        mezzo = [("x", 9, None, [], "")] * 5 + [("x", 9, None, [], "", 9, "stima"), ("x", 0, None, [], "", 0, "non ancora contate", True), ("x", 9, "oggi", [], "", 9, "stima")]; k = numeri.colonne(mezzo, 328); ok("giorno che non si sa fra due stimati: fuori dalla graffa, «stima» una volta sola", k.count('class="graffa"') == 2 and k.count(">stima</text>") == 1)
        larghe = [("x", 9, None, [], "")] * 9 + [("x", 9, f"2{k}-2{k + 1} dic", [], "", 9, "stima") for k in range(9)] + [("x", 9, "oggi", [], "", 9, "stima")]; ok("troppi giorni uniti per lo spazio: detto senza elenco", ">stima, alcuni giorni insieme</text>" in numeri.colonne(larghe, 328, 242))
        ok("nomi dei giorni uniti", [numeri.tratto(date(2022, 12, a), b) for a, b in ((30, date(2022, 12, 31)), (31, date(2023, 1, 1)), (31, date(2022, 12, 31)))] == ["30-31 dic", "31 dic-1 gen", "31 dic"])
        for nome, z in {"manca": None, "testo": "x", "coppie strane": [[1]], "somma sbagliata": S3(1, 2, 3), "negativa": S3(-5, 3135, 5), "giorno saltato": [S3(1000, 0, 0)[0], S3(0, 0, 2135)[2]], "non arriva a oggi": S3(1000, 2135), "virgola": S3(1000.5, 1500, 634.5), "vuota": [], "infinita": [[G_(oggi), G_(oggi), 1e999]], "anno 9999": [[G_(fino + timedelta(days=1)), "9999-12-31", 0], [G_(fino + timedelta(days=1)), G_(oggi), 3135]]}.items():
            x = canale(vedi(con(stime=z), "28")); ok(f"stime rovinate ({nome}): totale uguale, i giorni in una colonna sola", cifra(x) == 3170 and tab_(x)[0] == 3135 and len(tab_(x)) == 29)
        x = canale(vedi(con(stime=S3(3135, 0, 0)), "28")); ok("zero sui soli video che si sanno: «?», non zero", tab_(x)[:3] == [None, None, 3135])
        x = canale(vedi(con(stime=S3(3135, 0, 0), interi=True, vecchi=False), "28")); ok("zero di tutti i video: e' zero", tab_(x)[:3] == [0, 0, 3135])
        for periodo in ("12", "tutto"):
            x = canale(vedi(con(stime=S3(1000, 1500, 635)), periodo)); r = tab_(x)
            detta = "stima" if periodo == "tutto" and (fino + timedelta(days=1)).month != fino.month else "in parte stima"      # tre giorni tutti in un mese nuovo
            ok(f"{periodo}: la stima sta nella sua settimana o mese, dichiarata", sum(r) == cifra(x) == 9184 and ("di cui" in x and "stimate, dal" in x if detta != "stima" else "visite, stima" in x) and "stimate&quot;" not in x and f'class="sotto">{detta}</text>' in x)
        D_ = lambda m, g, a=2022: date(a, m, g); T3 = lambda *x: [(i, f, 1) for i, f in x]
        p = lambda da, a, k, *x: numeri.pezzi(da, a, k, T3(*x))
        r = p(D_(1, 5), D_(1, 2, 2023), "tutto", (D_(12, 30), D_(1, 1, 2023)), (D_(1, 2, 2023),) * 2)
        ok(f"giorni uniti a cavallo di due mesi: una colonna loro, dicembre si ferma prima e gennaio comincia dopo {[x[2] for x in r[-3:]]}", [x[2] for x in r[-3:]] == ["dicembre 2022, fino al 29", "30 dic-1 gen 2023", "2 gen 2023"])
        r = [p(D_(1, 5), a, "tutto", (D_(12, 31), D_(1, 1, 2023)), (D_(1, 2, 2023), a))[-1][2] for a in (D_(1, 3, 2023), D_(1, 31, 2023))]; ok(f"il mese che comincia dopo i giorni uniti ha un nome chiaro {r}", r == ["2-3 gen 2023", "gennaio 2023, dal 2"])
        r = p(D_(1, 5), D_(1, 2, 2023), "tutto", *((g,) * 2 for g in (D_(12, 31), D_(1, 1, 2023), D_(1, 2, 2023)))); ok("giorni divisi a cavallo di due mesi: ognuno nel suo", [len(x[4]) for x in r[-3:]] == [0, 1, 2] and r[-2][2] == "dicembre 2022")
        caso, male = random.Random(5), []
        for _ in range(400):
            a = D_(12, 1) + timedelta(days=caso.randrange(60)); da, k = a - timedelta(days=caso.choice((0, 3, 27, 366, 900, 4000))), caso.choice(("28", "12", "tutto")); z, u = a, []
            while z >= da and len(u) < caso.randrange(1, 6):
                i = max(da, z - timedelta(days=caso.choice((0, 0, 1, 2, 9)))); u.insert(0, (i, z, 1)); z = i - timedelta(days=1)
            if k == "28" and (a - da).days > 40:
                continue
            r = numeri.pezzi(da, a, k, u)
            if not (r[0][0] == da and r[-1][1] == a and all(x[0] <= x[1] for x in r) and all((q[0] - p_[1]).days == 1 for p_, q in zip(r, r[1:])) and [s for x in r for s in x[4]] == u):
                male.append((da, a, k, u))
        ok(f"a caso: ogni giorno in una colonna sola, ogni stima una volta {male[:1]}", not male)
        class Notte(datetime):
            now = classmethod(lambda c, z=None: datetime(oggi.year, oggi.month, oggi.day, 3, tzinfo=z) + timedelta(days=1))
        numeri.datetime = Notte; x = canale(vedi(con(stime=S3(1000, 1500, 635)), "28")); numeri.datetime = datetime
        ok("di notte in Italia e' gia' domani: si scrive la data e non «oggi»", f"{numeri.gg(oggi, True)}, finora<" in x and ", oggi" not in x and f">{numeri.gg(oggi)}</text>" in x)
        for q in (9e11, -5, time.time() + 3 * 86400):
            for periodo in ("28", "12", "tutto"):
                ok(f"ora assurda {q:.0f}, {periodo}: come un file rotto", all("non sono ancora stati letti" in canale(vedi(z, periodo)) for z in (con(ora=q), vero | {"ora": q})))
        x = canale(vedi(vero | {"giorni": [[a, 200 if b > -4 else 2000, 9, 0] for b, (a, *_) in enumerate(cent[::-1], -92)][:]} | {"adesso": vero["adesso"] | {"coda": 5}}, "28")); ok("calo dei giorni contati: detto, perche' e' alla pari", re.search(r"5.600 fino al .*? 56.000 nei 28 giorni prima, −90%", x))
        for nome, z in {"lista": [], "data": {"oggi": "x"}, "prima dell'ultimo giorno": {"oggi": "2020-01-01"}, "negativa": {"coda": -5}, "testo": {"coda": "9"}, "infinita": {"coda": 1e999}, "video": {"video": [1]}, "contatore": {"video": {"NUOVO000001": "x"}}, "anno 9999": {"oggi": "9999-12-31"}}.items():
            x = canale(vedi(vero | {"adesso": vero["adesso"] | z if isinstance(z, dict) else [1]}, "28")); ok(f"contatori strani ({nome}): pagina in piedi, nessun numero", "non sono ancora stati letti" in x)
    code_(OGGI, ok)
    for g in CAMBI:
        code_(g, lambda nome, vale, g=g: ok(f"oggi {g}: {nome}", vale))
    pochi = d | {"giorni": [[a, 1 if k % 30 == 0 else 0, 1, 0] for k, (a, *_) in enumerate(d["giorni"])]}
    x = canale(vedi(pochi, "28")); ok("pochi numeri: lo dice, nessuna percentuale", "numeri piccoli" in x and "%" not in re.sub(r'<svg.*?</svg>', "", x))
    x = canale(vedi(d | {"giorni": [[a, 0, 0, 0] for a, *_ in d["giorni"]], "video": {}}, "28")); ok("zero visite: una frase, nessun grafico vuoto", "Nessuna visita dal" in x and "<svg" not in x and "I più visti" not in x)
    x = canale(vedi(d | {"fino": None, "giorni": []})); ok("canale nuovo: numeri non ancora arrivati", "non ha ancora nessun numero" in x and "<svg" not in x)
    x = canale(vedi(d | {"titoli": {i: "<script>x</script>" for i in d["titoli"]}, "video": {"12": [{"id": "AAAAAAAAAA1", "titolo": "<img src=x>", "visite": 3}, {"id": "../x", "titolo": "y", "visite": 2}, {"id": "AAAAAAAAAA2", "titolo": None, "visite": 1}]}}))
    ok("titoli innocui, id strani fuori, video tolto detto", "<script>" not in x and "<img src=x" not in x and "../x" not in x and "Video non più sul canale" in x)
    gg = lambda a, b: numeri.gruppi(a, b, "tutto")
    ok("vent'anni: mai piu' di 60 colonne, nessun giorno perso", all(len(g := gg(a, fine)) <= 60 and g[0][0] == a and g[-1][1] == fine and all((q[0] - p[1]).days == 1 for p, q in zip(g, g[1:])) for a in (date(2005, 2, 14), date(2016, 5, 31), date(2021, 1, 1), date(2024, 11, 30), fine)))
    ok("tacche tonde e intere", all(s[0] == 0 and s[-1] >= m and len(s) <= 6 and all(type(k) is int for k in s) for m in [*range(1, 400), 999, 1001, 12345, 9 * 10 ** 8] for s in [numeri.scala(m)]))
    # consigli
    import consigli_pagina
    fc = t / "uscite/consigli.json"
    def parte():                                          # le idee della settimana stanno in «Consigli»
        x = consigli_pagina.pagina(S(query_params={}, scope={"gettone": "G", "path": "/consigli"})).body.decode()
        return x[x.index('id="consigli"'):x.index('</main>')]
    def cons(z):
        fc.write_text(z if isinstance(z, str) else json.dumps(z)); return parte()
    ok("consigli mai letti: lo dice", "Non sono ancora pronti" in parte())
    k = consigli_finti()
    x = cons(k); ok("consigli: idee, miei video, video altrui", all(y in x for y in ("Idee per i prossimi video", "I tuoi ultimi video", "Ricerca: viti legno", "839", "1.200", "Scritte da Gemini")) and x.count("Scrivi il copione") == 3)
    ok("consigli: numero nascosto = ?, nessuna percentuale", "<td>?</td>" in x and "%" not in re.sub(r'href="[^"]*"', "", x))
    ok("consigli: il bottone porta l'idea in Scrivi", 'href="/scrivi?argomento=Tre+viti' in x and "formato=lungo" in x and "formato=short" in x)
    import scrivi
    sc = lambda **q: scrivi.inizio(S(query_params=q, scope={"gettone": "G", "path": "/scrivi"})).body.decode()
    scrivi.usabili = lambda q: [1]; scrivi.scelta = lambda *a: ""
    x = sc(argomento="Idea <b>&\n x", formato="lungo"); ok("Scrivi precompilato, innocuo", "Idea &lt;b&gt;&amp; x</textarea>" in x and '<option value="lungo" selected>' in x and 'value="180"' in x)
    x = sc(argomento="y" * 9000, formato="<x>"); ok("Scrivi: argomento enorme tagliato, formato strano ignorato", "y" * 1000 in x and "y" * 1001 not in x and '<option value="short" selected>' in x)
    ok("Scrivi senza idea: come prima", "required></textarea>" in sc())
    x = cons(k | {"ora": time.time() - 31 * 86400}); ok("consigli oltre 30 giorni: non si vedono", "Non sono ancora pronti" in x and "youtu.be" not in x)
    x = cons(k | {"guasto": "quota"}); ok("consigli: guasto con quelli di prima", "letture di oggi sono finite" in x and "quelli di prima" in x and "Idee per" in x)
    x = cons(k | {"guasto": "rete"}); ok("consigli: rete, si riprova domani e non fra ore", "da solo domani" in x and "fra qualche ora" not in x)
    x = cons(k | {"senza": "risposta"}); ok("consigli: idee di prima dette come tali", "restano quelle di prima" in x and "Idee per" in x)
    x = cons(k | {"scritti": time.time() - 31 * 86400}); ok("consigli: idee scadute non si vedono, i numeri si'", "Idee per" not in x and "I tuoi ultimi video" in x)
    x = cons(k | {"argomenti": []}); ok("consigli: solo musica, non da' colpa a YouTube", "brani musicali" in x and "non ha dato video" not in x)
    x = cons(k | {"argomenti": [k["argomenti"][1]]}); ok("consigli: ricerca senza risultati", "non ha dato video recenti" in x)
    x = cons(json.loads(json.dumps(k).replace("Falegname", "Fale\\u202egname"))); ok("consigli: segni che rovesciano la riga via", "<bdi>Falegname</bdi>" in x)
    P0 = lambda voci=(), **z: (fc.write_text(json.dumps(k | z)), comune.presto("consigli", list(voci)))[1]
    ok("consigli fatti da soli da poco: il bottone aspetta", P0() and not P0(ora=time.time() - 3700) and not P0(guasto="rete") and not P0(senza="meta") and not P0(senza="risposta"))
    import operaio
    L, fatte_ = operaio.Letture(None), []
    L.fai = lambda cosa: fatte_.append(cosa) or True
    def quando_(cosa, ogni, ore, **z):
        fatte_.clear(); (t / f"uscite/{cosa}.json").write_text(json.dumps({"provato": time.time() - ore * 3600, "guasto": None} | z)); L.lettura(cosa, ogni); return bool(fatte_)
    C7, S1 = ("consigli", 7 * 86400), ("statistiche", 3600)
    ok("cadenza dei consigli: 7 giorni, un giorno dopo un guasto o senza idee", [quando_(*C7, h, **z) for h, z in ((6 * 24, {}), (7 * 24 + 1, {}), (23, {"guasto": "rete"}), (25, {"guasto": "rete"}), (23, {"senza": "meta"}), (25, {"senza": "risposta"}), (30, {"senza": "chiave"}))] == [False, True, False, True, False, True, False])
    ok("cadenza dei numeri: un'ora, tre dopo un guasto", [quando_(*S1, h, **z) for h, z in ((.9, {}), (1.1, {}), (2, {"guasto": "rete"}), (4, {"guasto": "rete"}))] == [False, True, False, True])
    canale_di = lambda n: {"adesso": {"video": {str(k): 1 for k in range(n)}}}
    ok("canale grande: piu' di rado, mai oltre 500 punti al giorno", [quando_(*S1, h, **canale_di(n)) for h, n in ((1.1, 450), (1.9, 1000), (2.1, 1000))] == [True, False, True] and not quando_(*S1, .5, adesso=[1]))
    def punti_(n, letti, guasto=None):                   # 24 ore di orologio finto, una lettura appena si puo'
        spesi, ore, ora0 = 0, 0, time.time()
        while ore < 24:
            fatte_.clear(); (t / "uscite/statistiche.json").write_text(json.dumps(canale_di(n) | {"provato": ora0 - punti_.da * 3600, "guasto": guasto})) if letti is None else (t / "uscite/statistiche.json").write_text(json.dumps({"adesso": canale_di(n)["adesso"] | {"letti": letti}, "provato": ora0 - punti_.da * 3600, "guasto": guasto}))
            L.lettura(*S1); ore += .1; punti_.da += .1
            if fatte_:
                spesi += 2 + 2 * -(-(letti or n) // 50); punti_.da = 0
        return spesi
    punti_.da = 99
    tutti_ = {(n, letti, g): punti_(n, letti, g) for n, letti, g in ((40, 40, None), (400, 2000, None), (3000, 3000, "permesso"), (3000, 3000, None), (40, 40, "rete"))}
    ok(f"mai oltre 500 punti al giorno, coi privati che non si vedono e dopo un guasto {tutti_}", all(x <= 500 for x in tutti_.values()) and tutti_[40, 40, None] >= 80)
    (t / "uscite/statistiche.json").unlink(); (t / "uscite/consigli.json").unlink(); ok("dopo una lettura si riguarda fra un'ora", L.lettura(*S1) == 3600 and L.lettura(*C7) == 3 * 3600)
    x = cons(k | {"consigli": None, "chi": None, "senza": "chiave"}); ok("consigli senza chiave gratuita: numeri e motivo", "non costa" in x and "I tuoi ultimi video" in x and "Idee per" not in x)
    for nome, z in {"rotto": "{", "lista": "[]", "senza ora": k | {"ora": "x"}, "futuro": k | {"ora": time.time() + 9999}, "id strano": k | {"miei": [k["miei"][0] | {"id": "../x"}]}, "data strana": k | {"miei": [k["miei"][0] | {"uscito": 5}]},
                    "argomenti strani": k | {"argomenti": [5]}, "consigli strani": k | {"consigli": {"idee": 5}}, "simile strano": k | {"consigli": {"andamento": [], "idee": [k["consigli"]["idee"][0] | {"simile": []}]}}}.items():
        x = cons(z); ok(f"consigli {nome}: pagina in piedi, niente di inventato", "youtu.be" not in x and "Aggiorna i consigli" in x or "spento" in x and "youtu.be" not in x)
    x = cons(json.loads(json.dumps(k).replace("Tre viti", "<img src=x>").replace("Colla", "<script>"))); ok("consigli: testi innocui", "<img" not in x and "<script" not in x)
    fc.unlink()
    # AI
    e = t / "coda/esiti/collegamenti.json"
    ai = lambda: (x := vedi(d))[x.index('id="ai"'):]
    ok("AI: conti non pronti, lo dice", "non sono ancora pronti" in ai())
    q = {"ora": 1, "pubblica": None, "collegamenti": [], "modelli": {}, "guasto": None, "conti": {"chiavi": [], "scollegate": {p: {"richieste": 0, "voce": 0, "spesa": 0} for p in ("oggi", "mese")}, "totale": {p: {"richieste": 0, "voce": 0, "spesa": 0} for p in ("oggi", "mese")}, "prezzi_letti": "", "storia": {"fino": "2026-03-31", "quanti": 28, "giorni": {}}}}
    e.write_text(json.dumps(q)); ok("AI: nessun uso, nessun grafico", "Nessuna richiesta all'AI" in (x := ai()) and "<svg" not in x)
    q["conti"]["storia"]["giorni"] = {"2026-03-31": {"testi": 3, "voce": 2, "token": 9, "usd": .01}}; e.write_text(json.dumps(q)); x = ai()
    ok("AI: 28 colonne, somma giusta, stima detta", x.count('class="voce"') == 84 and "3 testi, 2 letture" in x and "Sono stime" in x)
    # timbro solo sui pubblici, bottoni Telegram
    casa = web.pagine.elenco(comune.elementi(), web.quadro(), {"conti": None}, "G", None)
    ok("timbro: solo sui video pubblici", casa.count('class="timbro"') == 2 and casa.index("<h2>Pubblici") < casa.index('class="timbro"'))
    ok("nell'elenco niente stato ripetuto sotto il suo titolo", 'class="stato privato"' not in casa and "Privati su YouTube" in casa)
    el = comune.elementi(); det = lambda k: web.pagine.dettaglio(el[k], web.quadro(), {a: None for a in (*comune.AZIONI, "una_scena")}, {a: False for a in comune.AZIONI}, "G")
    ok("anteprima Telegram: bottone vero, spento se non e' su YouTube", '<a href="https://youtu.be/AAAAAAAAAA1"' in det("privato").split('class="tastiera"')[1] and "<span>Guarda su YouTube</span>" in det("pronto"))
    ok("accenti: niente apostrofi al loro posto", not re.search(r"\b(c'e|e|puo|piu|gia|perche|cosi)'(?=[ .,:<])", re.sub(r"<[^>]+>", " ", casa + det("nuovo") + det("pronto") + vedi(d))))
    esito()


# ------------------------------------------------------------------ parte «giorni»
class Mondo:
    """Un canale finto coerente, letto un giorno dopo l'altro: v = {id: (uscito, visite(giorno))}, terzo = data che dice YouTube se diversa; esce = {id: ora di uscita}, senno' a mezzanotte. Analytics indietro di `lag` giorni, contatori a ora."""
    def __init__(self, nato, v, lag=3, ora=23.9999, via=None):
        self.nato, self.v, self.lag, self.ora, self.via, self.sporco, self.stato, self.chieste, self.esce = nato, v, lag, ora, via or {}, {}, {}, [], {}

    def conta(self, i, a, b):
        n, f = self.v[i][:2]; a, b = max(a, n), min(b, self.via.get(i, date.max) - timedelta(days=1))
        return sum(f(a + timedelta(days=k)) for k in range((b - a).days + 1))

    def leggi(self, g):
        import numeri, statistiche
        from zoneinfo import ZoneInfo
        from types import SimpleNamespace as S
        t = datetime(g.year, g.month, g.day, tzinfo=ZoneInfo("America/Los_Angeles")).timestamp(); t += ((datetime(g.year, g.month, g.day, tzinfo=ZoneInfo("America/Los_Angeles")) + timedelta(days=1)).timestamp() - t) * self.ora / 24       # il giorno del cambio d'ora dura 23 o 25 ore
        statistiche.time = S(time=lambda: t); R = lambda x: S(execute=lambda: x); quando = lambda q: q if "T" in str(q) else f"{q}T20:00:00Z"
        da_ = lambda i: self.esce.get(i, 0) if g == self.v[i][0] else 0; oggi = lambda i: round(self.v[i][1](g) * (self.ora - da_(i)) / (24 - da_(i))) if g >= self.v[i][0] else 0
        vivi = [i for i in self.v if self.v[i][0] <= g < self.via.get(i, date.max) and self.ora >= da_(i)]
        can = {"items": [{"id": "UCmio", "snippet": {"title": "x", "publishedAt": quando(self.nato)}, "statistics": {"viewCount": "0", "videoCount": str(len(vivi)), "subscriberCount": "1"}, "contentDetails": {"relatedPlaylists": {"uploads": "U"}}}]}
        uno = lambda i: {"id": i, "snippet": {"title": i, "publishedAt": (datetime(*self.v[i][0].timetuple()[:3], tzinfo=ZoneInfo("America/Los_Angeles")) + timedelta(hours=self.esce[i])).isoformat() if i in self.esce else quando(self.v[i][-1] if len(self.v[i]) > 2 else self.v[i][0])}, "status": {"privacyStatus": self.stato.get(i, "public")}, "statistics": {"viewCount": str(self.conta(i, date.min, g - timedelta(days=1)) + oggi(i) + self.sporco.get(i, 0))}}
        yt = S(channels=lambda: S(list=lambda **k: R(can)), playlistItems=lambda: S(list=lambda **k: R({"items": [{"contentDetails": {"videoId": i}} for i in vivi]}), list_next=lambda *a: None), videos=lambda: S(list=lambda id, **k: R({"items": [uno(i) for i in id.split(",")]})))
        self.chieste = []

        def query(startDate, endDate, dimensions, filters="", maxResults=None, **k):
            a, b = date.fromisoformat(startDate), min(g - timedelta(days=self.lag), date.fromisoformat(endDate)); self.chieste.append((dimensions, startDate, filters))
            assert a <= date.fromisoformat(endDate) and filters.count(",") < 200
            if dimensions == "day":
                nomi, r = ("day", "views", "estimatedMinutesWatched", "subscribersGained", "subscribersLost"), [[q.isoformat(), sum(self.conta(i, q, q) for i in self.v), 1, 0, 0] for q in (a + timedelta(days=k) for k in range((b - a).days + 1))]
            else:
                nomi, r = ("video", "views"), sorted(([i, n] for i in (filters[7:].split(",") if filters else self.v) if (n := self.conta(i, a, b))), key=lambda x: -x[1])[:maxResults]
            return R({"columnHeaders": [{"name": x} for x in nomi], "rows": r})
        guasto = statistiche.aggiorna(yt, S(reports=lambda: S(query=query))); assert guasto is None, guasto
        numeri.time = S(time=lambda: t + 60); d = numeri.leggi(); assert d, "file rifiutato"
        self.d, self.g = json.loads((numeri.USCITE / "statistiche.json").read_text("utf-8")), g
        self.x = {k: numeri.canale(d, k, "G", "") for k in ("28", "12", "tutto")}
        self.tot = [int(re.search(r"Visite</dt><dd><b>([\d.]+)", x)[1].replace(".", "")) for x in self.x.values()]
        self.primi = {k: {y["id"]: y["visite"] for y in v} for k, v in self.d["video"].items()}
        self.accanto = {k: re.search(r"Visite</dt><dd><b>[\d.]+</b>(?:<span>(.*?)</span>)?", x)[1] for k, x in self.x.items()}
        # vale sempre: nessuno supera il totale, e il file resta piccolo
        assert all(sum(v.values()) <= n for v, n in zip(self.primi.values(), self.tot)) and len(self.d["storia"]) <= 12, (self.primi, self.tot)
        assert sum(n for *_, n in self.d["adesso"]["stime"]) == self.d["adesso"]["coda"] and len(self.d["vicine"]) <= 24
        return self

    def stime(self):
        return [(i[5:] if i == f_ else f"{i[5:]}/{f_[5:]}", n) for i, f_, n in self.d["adesso"]["stime"]]

    def ore(self, g, ore):
        for o in ore:
            self.ora = o; self.leggi(g)
        return self

    def vero(self):
        return [sum(self.conta(i, self.g - timedelta(days=n - 1), self.g) for i in self.v) for n in (28, 364, 99999)]


def giorni():
    t = Path(tempfile.mkdtemp()); dati(t); accesso(t / "segreti_pannello/pannello.json"); os.environ.update(ambiente(t))
    sys.path.insert(0, "/pannello"); sys.path.append("/app")
    import statistiche, youtube
    for m in (youtube, statistiche):
        m.USCITE = t / "uscite"
    youtube.SEGRETI = t; (t / "canale.json").write_text('{"id": "UCmio"}'); f = t / "uscite/statistiche.json"
    D, fisso = (lambda m, g, a=2022: date(a, m, g)), (lambda n: lambda g: n)
    A, B = "AAAAAAAAAA1", "BBBBBBBBBB1"

    def giri(m, da, quanti, nuovo=True):
        if nuovo:
            f.unlink(missing_ok=True)
        return [(m.leggi(da + timedelta(days=k)).tot, m.vero()) for k in range(quanti)]
    m = Mondo(D(6, 1), {A: (D(12, 1), fisso(1000))}); r = giri(m, D(12, 28), 8)
    ok(f"video che passa i 28 giorni: ogni totale e' quello vero, mai in calo {[x[0] for x in r[:3]]}", all(a == b for a, b in r) and r[1][0] == [28000, 29000, 29000])
    m = Mondo(D(6, 1), {A: (D(12, 1), fisso(1000))}, ora=9); r = giri(m, D(12, 26), 9); ok("lo stesso letto alle 9 di mattina: mai in calo", all(x[0][2] < y[0][2] for x, y in zip(r, r[1:])))
    m = Mondo(D(6, 1), {A: (D(12, 1), fisso(1000))}); giri(m, D(12, 29), 1); ok("prima lettura dopo i 28 giorni: coda ignota, e la pagina dice cosa manca", m.tot[2] == 26000 and "Dei video usciti prima del 2 dic mancano quelle dopo il 26 dic" in m.x["tutto"] and "nel totale ci sono i 28 giorni fino a lì" in m.x["28"])
    m = Mondo(D(6, 1), {A: (D(12, 1), fisso(1000))}); giri(m, D(12, 27), 1); x = [m.leggi(q).tot[2] for q in (D(12, 31), D(1, 9, 2023))]; ok(f"PC spento per giorni: si va in proporzione, il totale resta quello vero {x}", x == [31000, 40000])
    vecchio = {A: (D(1, 1, 2021), lambda g: 1100 if g >= D(12, 4) else 1000), B: (D(12, 20), fisso(20))}
    m = Mondo(D(1, 1, 2021), vecchio); giri(m, D(12, 31), 1)
    ok(f"28 giorni alla pari: contati con contati, la crescita si vede {m.accanto['28']}", m.accanto["28"] == "30.680 fino al 28 dic, 28.000 nei 28 giorni prima, +10%" and m.tot[0] == 30740)
    r = giri(m, D(12, 26), 6); ok(f"dopo tre giorni di letture la coda c'e' anche dei vecchi: totali veri {r[-1]}", all(a == b for a, b in r[3:]) and m.accanto["28"] == "28.000 nei 28 giorni prima, +11%" and "mancano" not in m.x["tutto"])
    sett = {f"V{k:010d}": (D(1, 1, 2021) + timedelta(days=7 * k), lambda g, n=D(1, 1, 2021) + timedelta(days=7 * k): {0: 200, 1: 100, 2: 50, 3: 25}.get((g - n).days // 7, 20)) for k in range(104)}
    m = Mondo(D(1, 1, 2021), sett); giri(m, D(12, 31), 1); ok(f"104 video, uno a settimana: crescita, non calo {m.accanto['28']}", m.accanto["28"].endswith("nei 28 giorni prima, +4%"))
    uno = {A: (D(1, 1, 2021), fisso(100))}
    m = Mondo(D(1, 1, 2021), uno); giri(m, D(12, 31), 1); senza = m.tot; m = Mondo(D(1, 1, 2021), uno | {B: (D(12, 31), fisso(1))}); giri(m, D(12, 31), 1)
    ok(f"una visita in piu' su un video nuovo: totali su di uno {senza} {m.tot}", senza == [2800, 36400, 72700] and [b - a for a, b in zip(senza, m.tot)] == [1, 1, 1])
    r = giri(m, D(12, 24), 9); ok("e dai giorni senza storia a quelli con la storia: 28 giorni mai in calo", all(x[0][0] <= y[0][0] for x, y in zip(r, r[1:])) and r[-1][0] == r[-1][1])
    tardi = {A: (D(12, 2), lambda g: 500 if g > D(12, 28) else 0)}
    m = Mondo(D(6, 1), tardi); giri(m, D(12, 31), 1); ok("piu' visti senza storia: niente 1.500 sotto un totale di zero", m.tot == [0, 0, 0] and not any(m.primi.values()))
    giri(m, D(12, 28), 4); ok("piu' visti con la storia: 1.500 nel totale e nella lista", m.tot == [1500] * 3 and m.primi["28"] == {A: 1500})
    m = Mondo(D(6, 1), {A: (D(6, 1), lambda g: 100 if g < D(7, 21) else 0, D(12, 26)), B: (D(12, 20), fisso(10))}); giri(m, D(12, 31), 1)
    ok(f"reso pubblico di nuovo: le visite di giugno non entrano nei 28 giorni {m.primi['28']}", m.primi["28"] == {B: 120} and m.primi["tutto"] == {A: 5000, B: 120} and m.tot[0] == 120)
    m = Mondo(D(6, 1), {A: (D(12, 29), fisso(1000)), B: (D(12, 20), fisso(10))}, via={A: D(12, 31)}); r = giri(m, D(12, 29), 7)
    ok(f"video recente cancellato: le sue visite restano {[x[0][2] for x in r]}", all(a == b for a, b in r) and not m.d["adesso"]["tolti"])
    giri(m, D(12, 29), 3); ok("cancellato: nei piu' visti senza titolo", "Video non più sul canale" in m.x["28"])
    m = Mondo(D(1, 1, 2021), {A: (D(1, 1, 2021), fisso(100))}); m.sporco = {A: 9000}; r = giri(m, D(12, 20), 9); ok("contatore vecchio sporco: la differenza di anni non entra nella coda", r[-1][0] == r[-1][1] and m.d["adesso"]["coda"] == 300)
    m.sporco = {A: -9000}; m.leggi(D(12, 29)); ok("YouTube toglie visite a un vecchio: coda zero, mai sotto", m.d["adesso"]["coda"] == 0 and m.tot[0] == 2500 and "non sono saliti" in m.x["28"])
    m = Mondo(D(1, 1, 2021), {f"W{k:010d}": (D(1, 1, 2021), fisso(k)) for k in range(230)} | {B: (D(1, 1, 2021), lambda g: 0 if g < D(12, 27) else 9000 if g > D(12, 28) else 1)}); giri(m, D(12, 26), 6)
    ok("230 video: chi e' fuori dai primi 200 ma cresce adesso si vede, con lo stesso numero", m.primi["28"].get(B) == 27002 and any(B in q[2] for q in m.chieste) and m.tot == m.vero())
    m = Mondo(D(1, 1, 2021), uno); giri(m, D(12, 26), 6); buono = json.loads(f.read_text())
    for nome, z in {"testo": "x", "coppie strane": [[1]], "contatore testo": [[1, {A: "9"}]], "infinito": [[1, {A: 1e999}]], "misto": [["x", {}], [1, {}]]}.items():
        f.write_text(json.dumps(buono | {"storia": z})); m.leggi(D(12, 31)); ok(f"storia rovinata ({nome}): si riparte da capo, senza inventare", m.d["adesso"]["coda"] == 0 and m.d["adesso"]["vecchi"] and m.tot[0] == 2800)
    f.write_text(json.dumps(buono)); m = Mondo(D(2, 1, 2021), {B: (D(12, 20), fisso(10))}); m.leggi(D(12, 31)); ok("altro canale: i video di prima non diventano «cancellati»", not m.d["adesso"]["tolti"] and m.tot[0] == 120)
    m = Mondo(D(1, 1, 2021), uno, lag=60); giri(m, D(12, 20), 9); ok("Analytics fermo da due mesi: nei 28 giorni non entra la crescita di prima", m.tot[0] <= 2800 and m.d["adesso"]["vecchi"])

    # le stime giorno per giorno: letture ogni ora, Analytics indietro di tre giorni
    TUTTE, ESATTO = [x + .5 for x in range(24)], {A: (D(12, 1), lambda g: g.day * 240), B: (D(6, 1), lambda g: 24 * (40 - g.day)), "CCCCCCCCCC1": (D(12, 30), fisso(480))}
    circa = lambda a, b: len(a) == len(b) and all(x[0] == y[0] and abs(x[1] - y[1]) <= 30 for x, y in zip(a, b))       # fra due letture si va in proporzione
    di = lambda g: sum(v[1](g) for v in ESATTO.values() if v[0] <= g)
    f.unlink(missing_ok=True); m = Mondo(D(6, 1), ESATTO)
    for k in range(5):
        m.ore(D(12, 26) + timedelta(days=k), TUTTE)
    m.ore(D(12, 31), [9.5]); prima_ = json.loads(f.read_text())
    ok(f"letture ogni ora: ogni giorno le sue visite, oggi quelle finora {m.stime()}", circa(m.stime(), [("12-29", di(D(12, 29))), ("12-30", di(D(12, 30))), ("12-31", round(di(D(12, 31)) * 9.5 / 24))]) and m.x["28"].count('class="colonna conto"') == 9)
    m.lag = 2; m.ora = 10.5; m.leggi(D(12, 31)); x = [g for g in m.d["giorni"] if g[0] == "2022-12-29"]
    ok(f"Analytics conta il 29: la sua stima sparisce, resta il dato vero {m.stime()}", x and x[0][1] == di(D(12, 29)) and circa(m.stime(), [("12-30", di(D(12, 30))), ("12-31", round(di(D(12, 31)) * 10.5 / 24))]) and m.tot[2] == sum(n for _, n, *_ in m.d["giorni"]) + m.d["adesso"]["coda"])
    m.lag = 1; m.ora = 11.5; m.leggi(D(12, 31)); m.lag = 3; ok("e poi il 30", [a for a, _ in m.stime()] == ["12-31"])
    for buco, (a, b), atteso in (("12 ore giuste", (18, 6), 3), ("12 ore e mezza", (18, 6.5), 2), ("una notte di 8 ore", (20, 4), 3)):
        f.unlink(); m = Mondo(D(6, 1), ESATTO); [m.ore(D(12, x), TUTTE) for x in (27, 28, 29)]; m.ore(D(12, 30), [x for x in TUTTE if x < a] + [a]); m.ore(D(12, 31), [b, 12]); s = m.stime()
        ok(f"PC spento, {buco}: {s}", len(s) == atteso and (s[1][0] == "12-30/12-31" if atteso == 2 else abs(s[1][1] - di(D(12, 30))) < 150) and abs(s[0][1] - di(D(12, 29))) <= 30)
    f.unlink(); m = Mondo(D(6, 1), ESATTO); [m.ore(D(12, x), TUTTE) for x in (27, 28)]; m.ore(D(12, 31), [9, 10]); ok(f"PC spento due giorni: tutto insieme, niente zeri {m.stime()}", [a for a, _ in m.stime()] == ["12-29/12-31"] and m.stime()[0][1] == m.d["adesso"]["coda"] > 0)
    f.unlink(); m = Mondo(D(6, 1), {A: (D(12, 31), fisso(960))}); m.ore(D(12, 31), [12]); ok(f"uscito oggi, una lettura sola: i giorni prima sono zero veri, le visite sono di oggi {m.stime()}", m.stime() == [("12-29", 0), ("12-30", 0), ("12-31", 480)])
    f.unlink(); m = Mondo(D(6, 1), {A: (D(12, 31), fisso(960)), B: (D(12, 20), fisso(240))}); m.ore(D(12, 31), [12]); ok(f"uno uscito oggi e uno di prima, una lettura sola: insieme {m.stime()}", m.stime() == [("12-29/12-31", 1080)])
    # uscito fra l'ultima lettura del giorno e la mezzanotte: prima dell'uscita valeva zero, non serve una lettura
    for h, dopo_, atteso in ((23.2, [.5, 1.5], 3), (23.6, [.5, 1.5], 3), (23.9, [.5, 1.5], 3), (23.6, [11], 3), (23.6, [12], 2)):
        f.unlink(); m = Mondo(D(6, 1), {"DDDDDDDDDD1": (D(12, 30), lambda g, h=h: round(60 * (24 - h)) if g == D(12, 30) else 1440)} | ESATTO); m.esce = {"DDDDDDDDDD1": h}; [m.ore(D(12, x), TUTTE) for x in (28, 29, 30)]; m.ore(D(12, 31), dopo_); s = m.stime()
        ok(f"uscito alle {h}, letto alle {dopo_[0]} del giorno dopo: {s}", len(s) == atteso and (atteso == 2 or abs(s[1][1] - di(D(12, 30)) - 60 * (24 - h)) <= 30))
    f.unlink(); m = Mondo(D(6, 1), {A: (D(12, 28), fisso(960)), B: (D(12, 20), fisso(240))}); [m.ore(D(12, x), TUTTE) for x in (28, 29, 30)]; m.ore(D(12, 31), [6]); s = m.stime()
    m.v[A] = (*m.v[A], "2022-12-31T07:54:00Z"); m.ora = 6.01; m.leggi(D(12, 31)); ok(f"data di uscita cambiata dopo (era gia' visibile): la mezzanotte dopo viene dalle letture {m.stime()}", m.stime()[-1][0] == "12-31" and abs(m.stime()[-1][1] - s[-1][1]) <= 1)
    # video tolto, e messo privato: le sue visite restano nei giorni in cui sono arrivate
    f.unlink(); m = Mondo(D(6, 1), {A: (D(12, 28), fisso(960)), B: (D(12, 20), fisso(240))}, via={A: D(12, 31)}); [m.ore(D(12, x), TUTTE) for x in (28, 29, 30)]; m.ore(D(12, 31), [6, 12])
    ok(f"video tolto il 31: le visite del 29 e del 30 restano li' {m.stime()}", m.stime() == [("12-29", 1200), ("12-30", 1180), ("12-31", 120)] and A in m.d["adesso"]["tolti"])
    f.unlink(); m = Mondo(D(6, 1), {A: (D(12, 28), fisso(960)), B: (D(12, 20), fisso(240))}); [m.ore(D(12, x), TUTTE) for x in (28, 29, 30)]; m.stato = {A: "private"}; m.ore(D(12, 31), [6, 12])
    ok(f"video messo privato il 31: contano ancora, nei loro giorni {m.stime()}", m.stime() == [("12-29", 1200), ("12-30", 1200), ("12-31", 600)] and A not in [i for _, i in m.d["uscite"]])
    f.unlink(); m = Mondo(D(6, 1), {B: (D(12, 20), fisso(240))}); [m.ore(D(12, x), TUTTE) for x in (28, 29, 30)]; m.sporco = {B: -300}; m.ore(D(12, 31), [6, 12]); ok(f"YouTube toglie visite: nessun giorno sotto zero, somma giusta {m.stime()}", all(n >= 0 for _, n in m.stime()) and m.d["adesso"]["coda"] == 300)
    # il cambio d'ora in California: 13 marzo 2022 (giorno di 23 ore) e 6 novembre 2022 (25)
    for g in (D(3, 13), D(11, 6)):
        f.unlink(); m = Mondo(D(1, 1), {A: (D(1, 1), lambda q: 960 + 24 * q.day)}); [m.ore(g + timedelta(days=k), TUTTE) for k in (-3, -2, -1, 0, 1)]; m.ore(g + timedelta(days=2), [5]); s, v = m.stime(), [960 + 24 * (g + timedelta(days=k)).day for k in (0, 1)]
        ok(f"cambio d'ora del {g}: ogni giorno il suo {s}", [a for a, _ in s] == [(g + timedelta(days=k)).isoformat()[5:] for k in (0, 1, 2)] and all(abs(n - y) <= 30 for (_, n), y in zip(s, v)))
    # sette giorni di ritardo e un'uscita al giorno: i giorni restano separati, il file piccolo
    f.unlink(); m = Mondo(D(1, 1), {f"U{k:010d}": (D(12, 10) + timedelta(days=k), fisso(240)) for k in range(22)}, lag=8); [m.ore(D(12, 20) + timedelta(days=k), TUTTE) for k in range(12)]
    ok(f"otto giorni di ritardo, un video al giorno: {len(m.stime())} giorni separati, {len(m.d['vicine'])} letture, {f.stat().st_size} byte", len(m.stime()) == 8 and len(m.d["vicine"]) <= 24 and len(m.d["storia"]) <= 12)
    # un file di prima delle stime (tutto inventato)
    vero_ = json.loads((QUI / "dati_numeri_vecchio.json").read_text("utf-8")); f.write_text(json.dumps(vero_)); numeri_, a = sys.modules["numeri"], vero_["adesso"]
    numeri_.time = type("T", (), {"time": staticmethod(lambda: a["ora"] + 60)}); d = numeri_.leggi(); x = numeri_.canale(d, "28", "G", "")
    ok("file di prima delle stime: 2.750 visite, 30-31 dic in una colonna sola", d.adesso.stime == [(D(12, 30), D(12, 31), 2750)] and ">30-31 dic</text>" in x and "2.750" in x and x.count('class="colonna conto"') == 3)
    con_, senza_, ultimi_ = statistiche.ricordi(vero_, D(3, 8, 2021), a["ora"] + 3600)[::-1]; ok("dal file di prima si tiene l'ultima lettura: serve alla mezzanotte che viene", list(con_) == [a["ora"]] and len(ultimi_) == 3 and len(senza_) == 40)
    m = Mondo(D(6, 1), ESATTO); f.unlink(); [m.ore(D(12, x), TUTTE) for x in (28, 29, 30)]; z = json.loads(f.read_text()); z["adesso"].pop("stime"); z.pop("vicine"); f.write_text(json.dumps(z)); m.ore(D(12, 31), [.5])
    ok(f"passaggio dal file di prima: si separa la mezzanotte dopo l'ultima lettura, le altre no {m.stime()}", [a for a, _ in m.stime()] == ["12-29/12-30", "12-31"])
    for nome, w in {"testo": "x", "coppie strane": [[1]], "contatore testo": [[1, {A: "9"}]], "infinito": [[1, {A: 1e999}]], "lista": [[1, [2]]], "numero": 5}.items():
        f.write_text(json.dumps(prima_)); m = Mondo(D(6, 1), ESATTO); m.ore(D(12, 31), [10]); t0 = (m.tot, m.d["adesso"]["coda"], m.d["video"]); f.write_text(json.dumps(prima_ | {"vicine": w})); m.ore(D(12, 31), [10])
        ok(f"letture vicine rovinate ({nome}): totali uguali, i giorni si riuniscono", t0 == (m.tot, m.d["adesso"]["coda"], m.d["video"]) and len(m.stime()) < 3)
    esito()


# ------------------------------------------------------------------ parti «servi» e «occhi»
FINTE = {
    "youtube.py": 'import json, os, sys, time\nif sys.argv[1:] != ["stati"]: sys.exit("ERRORE: finto")\ntime.sleep(1)\nopen(os.environ["USCITE"] + "/stati_canale.json", "w").write(json.dumps({"ora": time.time(), "video": {}}))',
    "consigli.py": "",
    "statistiche.py": 'import json, os, time\np = os.environ["USCITE"] + "/statistiche.json"\nd = json.load(open(p)); time.sleep(1); d |= {"ora": time.time(), "provato": time.time()}\nopen(p, "w").write(json.dumps(d))'}


def servi():
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    a = os.environ | K.amb(t) | {"TITOLO": "Officina del sabato di prova", "OLLAMA_URL": "http://127.0.0.1:9"}
    subprocess.Popen([sys.executable, "/pannello/operaio.py"], env=a | {"ERRORI_LOG": f"{t}/coda/operaio.log"}); subprocess.Popen([sys.executable, "/pannello/montatore.py"], env=a | {"ERRORI_LOG": f"{t}/coda/montatore.log"})
    (t / "date").mkdir(exist_ok=True); subprocess.run([sys.executable, __file__, "date"], env=a | {"USCITE": f"{t}/date"}, check=True)
    subprocess.run([sys.executable, "/pannello/web.py"], env={k: v for k, v in a.items() if k not in ("COLLEGAMENTI", "SEGRETI", "GEMINI_API_KEY")})


VIDEO = [("faro", "lungo", "Come nasce un faro di cartone", "pronto", "#234e70", "Il faro"), ("banco", "lungo", "Un banco da lavoro con due assi", "montare", None, ""), ("lampada", "lungo", "La lampada del nonno torna a fare luce", "private", "#6b2f1a", "Torna la luce"),
         ("cavi", "lungo", "Cavi in ordine in dieci minuti", "public", "#1f5c46", "Cavi in ordine"), ("ruggine", "lungo", "Perché il ferro arrugginisce", "public", "#7a4b12", "La ruggine"), ("vite", "short", "La vite spanata: tre rimedi", "public", "#3b3560", "Vite spanata"),
         ("colla", "short", "Colla o viti?", "public", "#5c1f3a", "Colla o viti?"), ("mensola", "short", "Una mensola che non cade", "private", "#2c4a1e", "Non cade")]


SOVRAPPOSTE = """[...document.querySelectorAll('.grafico')].flatMap(g=>{const s=[...g.querySelectorAll('svg')].find(s=>getComputedStyle(s).display!='none');
                    const r=[...s.querySelectorAll('text')].map(x=>[x.textContent,x.getBoundingClientRect()]),q=g.getBoundingClientRect();
                    return r.filter(([,a],i)=>a.left<q.left-1||a.right>q.right+1||r.some(([,b],j)=>j>i&&a.left<b.right+2&&b.left<a.right+2&&a.top<b.bottom-2&&b.top<a.bottom-2)).map(x=>x[0])})"""


def occhi():
    from playwright.sync_api import sync_playwright
    t, foto, guai, casa_ = Path("/dati"), Path("/foto") if Path("/foto").is_dir() else None, [], "http://localhost:8000"
    for x in ("progetti", "uscite", "coda/richieste", "coda/esiti", "coda/sicurezza", "coda/montaggio", "coda/avvisi", "segreti", "segreti_pannello", "segreti_collegamenti", "app"):
        (t / x).mkdir(parents=True, exist_ok=True)
    accesso(t / "segreti_pannello/pannello.json", totp=None, senza_codice=True)
    for n, x in {**K.FINTA_APP, **FINTE}.items():
        (t / "app" / n).write_text(x)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=2", "-pix_fmt", "yuv420p", "/tmp/v.mp4"], check=True)
        for k, (nome, formato, titolo, stato, tinta, scritta) in enumerate(VIDEO):
            de = "Si parte da due pezzi e si arriva in fondo senza buttare niente.\nMisure e materiali sono nel video.\n\nTutta la serie: https://www.youtube.com/playlist?list=PLfinta000\n\n#officina #faidate"
            (t / "progetti" / nome).mkdir(); (t / "progetti" / nome / "video.json").write_text(json.dumps({"formato": formato, "titolo": titolo, "descrizione": de})); u = t / "uscite" / nome; u.mkdir()
            if stato == "montare":
                continue
            w, h = (720, 1280) if formato == "short" else (1280, 720)
            pg.set_viewport_size({"width": w, "height": h})
            pg.set_content(f"<body style='margin:0;height:100vh;background:{tinta};color:#fff;font:800 {110 if w > h else 120}px/1.05 Inter,sans-serif;display:flex;align-items:end;padding:64px;box-sizing:border-box;letter-spacing:-.03em'>{scritta}</body>")
            pg.screenshot(path=u / "miniatura.jpg", type="jpeg"); shutil.copy("/tmp/v.mp4", u / "video.mp4")
            (u / "scheda.json").write_text(json.dumps({"titolo": titolo, "descrizione": de, "muto": False, "secondi": 2}))
            if stato != "pronto":
                (u / "caricato.json").write_text(json.dumps({"id": f"FINTO{k:06d}", "stato": stato, "fatti": ["miniatura", "sottotitoli"]}))
        pg.close()
        (t / "uscite/telegram_fatti.json").write_text(json.dumps({"FINTO000003": 5}))
        ora = int(time.time())
        (t / "uscite/punti.jsonl").write_text("".join(json.dumps(x) + "\n" for x in ({"ts": ora - 200000, "m": "videos.list", "c": 1, "da": "pc"}, *({"ts": ora, "m": m, "c": c, "da": da} for m, c, da in (("videos.insert", 0, "pagina"), ("captions.insert", 400, "pagina"), ("thumbnails.set", 50, "pagina"), ("videos.update", 50, "pc"))))))
        r = random.Random(3)
        (t / "uscite/ai_uso.jsonl").write_text("".join(json.dumps({"ts": ora - 86400 * k - 60, "k": "ollama", "s": "ollama", "m": "x", "c": "copione", "in": 900, "out": 700, "usd": 0.0, "ms": 9000}) + "\n"
                                                       for k in range(28) for _ in range(r.choice((0, 0, 0, 1, 2, 4)) if k else 3)))
        f = t / "uscite/statistiche.json"; numeri_ = con_coda(numeri_finti(OGGI - timedelta(days=3))); f.write_text(json.dumps(numeri_)); f.chmod(0o666)
        fc = t / "uscite/consigli.json"; fc.write_text(json.dumps(consigli_finti())); fc.chmod(0o666)
        v = {"avanzamento": None, "righe": [], "punti": 52, "caricamenti": 0, "giorno": "2026-01-01"}
        (t / "coda/esiti/registro.json").write_text(json.dumps({"voci": [v | {"id": f"{'1' * 19}-{'a' * 16}", "azione": "pubblica", "oggetto": "colla", "titolo": "Colla o viti?", "stato": "fatto", "testo": "Pubblico.", "inizio": ora - 9000, "fine": ora - 8990},
                                                                  v | {"id": f"{'2' * 19}-{'a' * 16}", "azione": "carica", "oggetto": "mensola", "titolo": "Una mensola che non cade", "stato": "avvisi", "testo": "YouTube chiede di verificare il canale su youtube.com/verify, poi «Copertina e sottotitoli».", "righe": ["ATTENZIONE: miniatura: non a posto (403)"], "inizio": ora - 5000, "fine": ora - 4900}]}))
        (t / "pronto").touch()
        for giro, (w, h) in enumerate([(360, 740), (1280, 800), (768, 1024)]):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
            pg = cx.new_page(); pg.set_default_timeout(20000)
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e)))
            pg.on("request", lambda r: None if r.url.startswith(casa_) else guai.append("fuori: " + r.url))

            def vedi(nome):
                pg.wait_for_load_state("load")
                largo = pg.evaluate("document.documentElement.scrollWidth")
                ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                if w < 500:
                    corti = pg.evaluate("[...document.querySelectorAll('button,.bottone,.tastiera>*,.periodi a,select,textarea,header nav a,summary,input:not([type=hidden],[type=checkbox],[type=radio])')].filter(b=>b.offsetParent&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,80))")
                    ok(f"{w} {nome}: tutto da dito {corti[:2]}", not corti)
                piccole = pg.evaluate("[...document.querySelectorAll('main *')].filter(x=>x.offsetParent&&[...x.childNodes].some(n=>n.nodeType==3&&n.data.trim())&&parseFloat(getComputedStyle(x).fontSize)<11).length")
                ok(f"{w} {nome}: nessuna scritta sotto 11 px", piccole == 0)
                if foto and giro < 2:
                    pg.evaluate("(async()=>{document.querySelectorAll('img[loading]').forEach(i=>i.loading='eager');await Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))})()")
                    pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)
            def scritte(k):
                ov = pg.evaluate(SOVRAPPOSTE)
                ok(f"{w} {k}: scritte del grafico non si toccano ne' escono {ov}", not ov)
            for _ in range(60):
                try:
                    pg.goto(casa_ + "/"); break
                except Exception:
                    time.sleep(.25)
            guai.clear()
            vedi("accesso")
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.click("button"); pg.wait_for_selector("header")
            ok(f"{w} titolo da configurazione", pg.inner_text(".casa") == "Officina del sabato di prova")
            for _ in range(60):                          # prime letture e primi conti dell'operaio
                pg.goto(casa_ + "/progetti")
                if "letto da YouTube" in pg.inner_text(".testa") and "richieste di testo" in pg.inner_text(".punti"):
                    break
                time.sleep(.5)
            vedi("video")
            if not giro:                                 # il menu: dieci voci intere, una riga in alto, quella attiva si vede
                for w2 in (320, 360, 393, 719, 720, 800, 899, 900, 1280):
                    w = w2; pg.set_viewport_size({"width": w, "height": h}); pg.goto(casa_ + "/progetti"); tel = w < 720
                    ok(f"{w} menu: {'il bottone dice dove si e' + chr(39) if tel else 'le voci in riga'}", pg.locator(".menu").is_visible() == tel and pg.locator(".barra").is_visible() != tel and (not tel or pg.inner_text(".menu summary b") == "Progetti sul PC"))
                    if tel:
                        pg.click(".menu summary")
                    v = pg.evaluate("""[...document.querySelectorAll('header nav a')].filter(a=>a.offsetParent).map(a=>{const s=getComputedStyle(a),r=document.createRange();r.selectNodeContents(a);
                        return [a.textContent,a.offsetHeight,r.getClientRects().length,a.getAttribute('aria-current')==='page',s.backgroundColor+s.boxShadow,a.getBoundingClientRect().right<=innerWidth]})""")
                    ok(f"{w} menu: dieci voci da dito, su una riga, dentro lo schermo {[x[:3] for x in v]}", [x[0] for x in v] == ["Canale", "Progetti sul PC", "Numeri", "Consigli", "Scrivi", "Descrizioni", "Musica", "Collegamenti", "Account", "Aiuto"] and all(x[1] >= 44 and x[2] == 1 and x[5] for x in v))
                    ok(f"{w} menu: una sola attiva, con un aspetto suo", [x[0] for x in v if x[3]] == ["Progetti sul PC"] and sum(x[4] == v[1][4] for x in v) == 1)
                    vedi("menu")
                    if tel:
                        pg.keyboard.press("Escape"); ok(f"{w} menu: Esc lo chiude", not pg.locator(".menu nav").is_visible()); pg.click(".menu summary"); pg.click(".menu nav a:text-is('Aiuto')"); pg.wait_for_url("**/aiuto")
                w = 360; pg.set_viewport_size({"width": w, "height": h}); pg.goto(casa_ + "/progetti")
            ok(f"{w} punti in cima, prima dei video", pg.evaluate("document.querySelector('.punti').getBoundingClientRect().top<document.querySelector('.video').getBoundingClientRect().top") and "500 di 10.000" in pg.inner_text(".punti"))
            alto = pg.evaluate("[...document.querySelectorAll('.video .riquadro')].map(x=>[x.closest('.short')!=null,x.offsetHeight/x.offsetWidth])")
            ok(f"{w} Short in piedi, lunghi distesi", all(abs(q - (16 / 9 if s else 9 / 16)) < .02 for s, q in alto) and {s for s, _ in alto} == {True, False})
            if not giro:
                pg.click("button:text('Aggiorna stati')"); pg.wait_for_selector(".adesso:has-text('Aggiorna stati')")
                pg.wait_for_selector(".lavori:has-text('Letti da YouTube')"); pg.wait_for_selector(".adesso", state="detached")
                ok("aggiorna stati: letto davvero, bottone fermo un minuto", pg.locator("button:text('Aggiorna stati')").count() == 0)
            pg.goto(casa_ + "/v/lampada"); vedi("scheda_privato")
            pg.click("button:text('Pubblica')"); vedi("conferma")
            pg.goto(casa_ + "/v/colla"); vedi("scheda_short")
            for k in ("12", "28", "tutto"):
                pg.goto(casa_ + f"/numeri?periodo={k}")
                ok(f"{w} {k}: un disegno solo per grafico", pg.evaluate("[...document.querySelectorAll('.grafico')].every(g=>[...g.querySelectorAll('svg')].filter(s=>getComputedStyle(s).display!='none').length==1)"))
                scritte(k)
                vedi(f"numeri_{k}")
            pg.goto(casa_ + "/consigli"); vedi("consigli")
            pg.goto(casa_ + "/numeri"); s = pg.locator(".visite .grafico svg:visible")
            s.scroll_into_view_if_needed(); q = s.locator(".voce").nth(52).locator(".tocca").bounding_box(); pg.mouse.move(q["x"] + q["width"] / 2, q["y"] + 60)
            fu = pg.locator(".visite .fumetto"); testo = fu.inner_text(); b = fu.bounding_box()
            ok(f"{w} fumetto sull'ultima colonna, dentro lo schermo {testo!r}", "di cui 3.135 stimate" in testo and b["x"] >= 0 and b["x"] + b["width"] <= w)
            if foto and giro < 2:
                pg.screenshot(path=foto / f"{w}_fumetto.png")
            s.focus(); pg.keyboard.press("Home"); primo = fu.inner_text(); pg.keyboard.press("ArrowRight"); ok(f"{w} anche con le frecce", primo != fu.inner_text() != testo); pg.keyboard.press("Escape"); ok(f"{w} Esc lo chiude", not fu.is_visible())
            pg.goto(casa_ + "/consigli"); pg.locator("#consigli .idee .bottone").nth(1).click(); pg.wait_for_url("**/scrivi?argomento=*"); vedi("scrivi_da_idea"); campo = lambda: pg.input_value("[name=argomento]"); idea_ = pg.url
            ok(f"{w} idea nel modulo, formato lungo", campo().startswith("Colla e viti insieme.") and pg.input_value("[name=formato]") == "lungo" and pg.input_value("[name=secondi]") == "180")
            pg.fill("[name=argomento]", "Idea corretta da me"); pg.wait_for_timeout(600); pg.goto(casa_ + "/numeri"); pg.goto(idea_)
            ok(f"{w} idea corretta e riaperta: la correzione resta", campo() == "Idea corretta da me" and "Ho rimesso" in pg.inner_text(".bozza"))
            pg.goto(casa_ + "/consigli"); pg.locator("#consigli .idee .bottone").first.click(); pg.wait_for_url("**/scrivi?argomento=Tre*")
            ok(f"{w} altra idea: il testo di prima non si perde", campo() == "Idea corretta da me"); pg.click(".bozza button:has-text('Butta e usa')"); ok(f"{w} poi si usa l'idea", campo().startswith("Tre viti") and pg.locator(".bozza").count() == 0)
            pg.goto(casa_ + "/numeri")
            pg.click(".visite summary"); ok(f"{w} tabella: 52 settimane e i giorni prima", pg.locator(".visite .tabella tr").count() == 54 and pg.locator(".visite .tabella table").is_visible()); vedi("tabella")
            if giro == 1:                                # stati senza dati: il file si cambia sotto, come farebbe l'operaio
                for nome, d in (("senza_permesso", {"provato": time.time(), "guasto": "permesso"}), ("mai_letti", {"provato": time.time()}), ("zero", numeri_ | {"provato": time.time(), "giorni": [[a, 0, 0, 0] for a, *_ in numeri_["giorni"]], "video": {}, "adesso": None}), ("file_di_prima", {k: v for k, v in numeri_.items() if k != "adesso"} | {"provato": time.time()})):
                    for w2 in (360, 1280):
                        w = w2; pg.set_viewport_size({"width": w, "height": 800}); f.write_text(json.dumps(d)); pg.goto(casa_ + "/numeri?periodo=28"); vedi(nome)
                for w2 in (360, 390, 768, 1280):          # tre giorni stimati, e due che le letture non separano
                    for caso in ("tre_giorni", "due_uniti", "uniti_poi_oggi"):
                        f.write_text(json.dumps(con_coda(numeri_finti(OGGI - timedelta(days=3)), True, {"due_uniti": True, "uniti_poi_oggi": "prima"}.get(caso))))
                        for k in ("28", "12", "tutto"):
                            w = w2; pg.set_viewport_size({"width": w, "height": 860}); pg.goto(casa_ + f"/numeri?periodo={k}"); vedi(f"{caso}_{k}"); scritte(f"{caso} {k}")
                            sc = pg.evaluate("[...document.querySelectorAll('.visite .grafico svg')].filter(s=>getComputedStyle(s).display!='none').map(s=>[...s.querySelectorAll('.sotto')].map(x=>x.textContent))[0]")
                            # «Tutto», colonne di un mese: se il primo tratto stimato non sta nel mese dell'ultimo giorno contato, la stima non ha colonne miste
                            fino = OGGI - timedelta(days=3)
                            mista = k == "12" or (fino + timedelta(days=2 if caso == "uniti_poi_oggi" else 1)).month == fino.month
                            ok(f"{w} {caso} {k}: «stima» si legge nel grafico {sc}", ("in parte stima" if mista else "stima") in sc if k != "28" else "stima" in sc if caso != "uniti_poi_oggi" else any(re.fullmatch(r"stima, \d.*-.* insieme", x) for x in sc))
                            if k == "28":
                                ok(f"{w} {caso}: 3.170 in grande", pg.inner_text(".prima_cifra b") == "3.170")
                                ok(f"{w} {caso}: colonne tratteggiate, l'ultima ha il suo nome", pg.locator(".visite .grafico svg:visible .conto").count() == (3 if caso == "tre_giorni" else 2) and ("-" in sc[-1] if caso == "due_uniti" else "-" not in sc[-1]))
                                pg.click(".visite summary"); vedi(f"{caso}_tabella")
                w = 1280; f.write_text(json.dumps(numeri_ | {"provato": time.time()})); pg.set_viewport_size({"width": w, "height": h})
            for via, nome in (("/scrivi", "scrivi"), ("/collegamenti", "collegamenti"), ("/collegamenti/ollama", "collegamento"), ("/collegamenti/nuovo", "servizi"), ("/collegamenti/nuovo/gemini", "guida"), ("/collegamenti/nuovo/openai/chiave", "incolla"), ("/account", "account")):
                pg.goto(casa_ + via); vedi(nome)
            cx.close()
        scritte_date(br, SOVRAPPOSTE)
        br.close()
    ok(f"console pulita, niente richieste esterne {guai[:4]}", not guai)
    esito()


def scritte_date(br, ov):
    """La scritta sotto l'ultima colonna (mese, anno, giorno) sta sul bordo destro: ogni mese e i giorni attorno a capodanno. Le pagine le ha gia' scritte date_():
    chieste al server, tante insieme, dal tetto per IP in poi arriverebbero senza foglio di stile."""
    pg = br.new_page()

    def dai(r):
        via = r.request.url.split("http://pagine", 1)[1]
        f = Path("/pannello/statici") / via[3:] if via.startswith("/s/") else Path("/dati/date") / via[1:]
        r.fulfill(path=str(f)) if f.is_file() else r.fulfill(status=404, body="")
    pg.route("http://pagine/**", dai)
    for _ in range(200):
        if Path("/dati/date/fatto").exists():
            break
        time.sleep(.1)
    pagine_ = sorted(Path("/dati/date").glob("*.html"))
    ok(f"pagine dei giorni finti: {len(pagine_)}", len(pagine_) == 6 * len(GIORNI_VISTI))
    for h in pagine_:
        g, tipo, k = h.stem.split("_")
        pg.goto("http://pagine/" + h.name)
        ok(f"oggi {g} {tipo} {k}: pagina col suo foglio di stile", pg.evaluate("getComputedStyle(document.querySelector('.grafico')).position") == "relative")
        for w in (360, 390):
            pg.set_viewport_size({"width": w, "height": 860})
            v = pg.evaluate(ov)
            ok(f"{w} oggi {g} {tipo} {k}: scritte del grafico non si toccano ne' escono {v}", not v)
    pg.close()


def date_():
    """Dentro «servi»: le pagine dei Numeri come sarebbero in quei giorni, con le stime e senza."""
    sys.path.insert(0, "/pannello")
    from types import SimpleNamespace as S
    import numeri, web
    f = Path(os.environ["USCITE"]) / "statistiche.json"
    for g in GIORNI_VISTI:
        d = numeri_finti(g - timedelta(days=3))
        for tipo, z in (("stime", con_coda(d, True, oggi=g)), ("contate", d)):
            f.write_text(json.dumps(z))
            for k in ("28", "12", "tutto"):
                x = numeri.pagina(S(query_params={"periodo": k}, scope={"gettone": "G", "path": "/numeri"})).body.decode()
                (f.parent / f"{g}_{tipo}_{k}.html").write_text(x)
    (f.parent / "fatto").touch()


# ------------------------------------------------------------------ dal PC
def fuori():
    pannello, app = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve(), QUI.parent / "app"
    tmp, sigla = Path(tempfile.mkdtemp(prefix="numeri_prova")), f"numeri_prova_{os.getpid()}"
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp", "-e", f"OGGI={os.environ.get('OGGI', '')}",
              "-v", f"{pannello}:/pannello:ro", "-v", f"{QUI}:/tests:ro", "-v", f"{app}:/app:ro"]
    parti = os.environ.get("PARTI", "lettura pagina giorni occhi").split()

    def parte(nome, immagine, *altro):
        return subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, "/tests/collaudo_numeri.py", nome],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    pezzi, tot = {}, [0, 0]
    try:
        for x in parti:
            if x == "occhi":
                parte("servi", PAGINA, "--network", "none", "-v", f"{tmp}:/dati")
                for _ in range(100):
                    if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_servi"], capture_output=True, text=True).stdout.strip() == "true":
                        break
                    time.sleep(.2)
                pezzi[x] = parte(x, STUDIO, "--network", f"container:{sigla}_servi", "-v", f"{tmp}:/dati", *(["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []))
            else:
                pezzi[x] = parte(x, PAGINA if x in ("pagina", "giorni") else STUDIO, "--network", "none")
        for nome, p in pezzi.items():
            o = p.communicate(timeout=240)[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{nome}: {u[0] if u else 'NON FINITO'}")
            if p.returncode or not u:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-4000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
    finally:
        for x in (*parti, "servi"):
            subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{tot[0]}/{tot[1]} verdi")
    sys.exit(tot[0] != tot[1])


if __name__ == "__main__":
    {"lettura": lettura, "pagina": pagina, "giorni": giorni, "servi": servi, "date": date_, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
