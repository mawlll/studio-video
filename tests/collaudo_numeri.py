"""Numeri, grafici e aspetto, dal PC:  python tests/collaudo_numeri.py  (circa mezzo minuto; stesse variabili di collaudo_pannello.py: PAGINA, STUDIO,
FOTO, PARTI). Quattro parti insieme, senza rete: «lettura» (googleapiclient vero, risposte finte), «pagina» (dati strani e vuoti), «giorni» (un canale finto letto giorno dopo giorno), «occhi» (Chromium, dati finti)."""
import json, os, random, re, shutil, subprocess, sys, tempfile, time
from datetime import date, datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_collegamenti as K
from collaudo_pannello import PAGINA, PAROLA, STUDIO, accesso, ambiente, dati, esito, ok
QUI = Path(__file__).resolve().parent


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


def con_coda(d, pochi=False):
    """Come d, con sette video usciti da quando Analytics si e' fermato (tre giorni fa) e i loro contatori. `pochi`: quasi nessuna visita gia' contata, 35 su 3.170."""
    oggi, fino = date.today(), date.fromisoformat(d["fino"])
    nuovi = {f"NUOVO{k:06d}": (fino + timedelta(days=k // 2), n, x) for k, (n, x) in enumerate((("Un tavolo da due pallet", 1000), ("Affilare uno scalpello", 800), ("La cerniera che cigola", 600), ("Una scatola senza chiodi", 400), ("Stuccare un buco nel muro", 200), ("Il nodo che non si scioglie", 100), ("Un gancio con il filo di ferro", 50)))}
    g = [[a, v, m, s] if not pochi or a < (oggi - timedelta(days=30)).isoformat() else [a, {3: 20, 0: 15}.get(k, 0), {3: 8, 0: 3}.get(k, 0), 0] for k, (a, v, m, s) in ((((fino - date.fromisoformat(x[0])).days), x) for x in d["giorni"])]
    lista = [{"id": i, "titolo": t, "visite": n} for i, (_, t, n) in nuovi.items()]
    return d | {"giorni": g, "uscite": d["uscite"] + [[q.isoformat(), i] for i, (q, _, _) in nuovi.items()], "titoli": d["titoli"] | {i: t for i, (_, t, _) in nuovi.items()},
                "video": {k: sorted(lista + v, key=lambda x: -x["visite"])[:10] for k, v in d["video"].items()},
                "adesso": {"ora": time.time() - 600, "oggi": oggi.isoformat(), "soglia": (oggi - timedelta(days=27)).isoformat(), "coda": 3135, "vecchi": True, "video": {i: 150 for _, i in d["uscite"]} | {i: n for i, (_, _, n) in nuovi.items()}}}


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
    ok("senza contatori: niente coda, il pubblico resta con numero ignoto e non zero", d["adesso"] | {"ora": 0} == {"ora": 0, "oggi": "2026-03-31", "soglia": "2026-03-04", "coda": 0, "vecchi": False, "interi": False, "letti": 2, "video": {"AAAAAAAAAA1": None}, "tolti": {}} and time.time() - d["adesso"]["ora"] < 9)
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
    # visite fino a oggi: la coda
    v = lambda s: int(s.replace(".", "")) if s != "?" else None
    cifra = lambda x: v(re.search(r"Visite</dt><dd><b>([\d.?]+)", x)[1])
    tab_ = lambda x: [v(z) for z in re.findall(r"</th><td>([\d.?]+)</td><td>", x)]
    oggi = date.today(); fino = oggi - timedelta(days=3); G_ = lambda g: g.isoformat()
    tipo = {"inizio": G_(oggi - timedelta(days=600)), "fino": G_(fino), "ora": time.time() - 60, "provato": time.time() - 60, "guasto": None, "canale": {"visite": 8000, "video": 40, "iscritti": 100}, "titoli": {},
            "giorni": [[G_(oggi - timedelta(days=200)), 6000, 900, 3], [G_(fino - timedelta(days=40)), 14, 5, 0], [G_(fino - timedelta(days=8)), 20, 8, 0], [G_(fino), 15, 3, 0]],
            "uscite": [[G_(oggi - timedelta(days=200)), "VECCHIO0001"], *([G_(fino + timedelta(days=k // 2)), f"NUOVO{k:06d}"] for k in range(7))],
            "video": {k: [{"id": "NUOVO000001", "titolo": "Nuovo", "visite": 1000}] for k in ("28", "12", "tutto")},
            "adesso": {"ora": time.time() - 60, "oggi": G_(oggi), "soglia": G_(oggi - timedelta(days=27)), "coda": 3135, "vecchi": True, "video": {"VECCHIO0001": 5000, "NUOVO000001": 3150}}}
    for periodo, atteso in (("28", 3170), ("12", 9184), ("tutto", 9184)):
        x = canale(vedi(tipo, periodo)); r = tab_(x)
        ok(f"coda {periodo}: cifra {cifra(x)} = tabella, la coda in una riga sua", cifra(x) == atteso == sum(r) and r[0] == 3135 and x.count('class="colonna conto"') == 3 and x.count("non ancora divise per giorno</small>") == 1)
        ok(f"coda {periodo}: spiegata in legenda e testo, uscite di quei giorni segnate", "tutto insieme" in x and "mancano quelle dopo il" in x and re.search(r"divise per giorno</small></th><td>3.135</td><td>5</td>", x) and "numeri piccoli" not in x)
        ok(f"coda {periodo}: minuti e iscritti col loro ultimo giorno", x.count(f"<span>fino al {numeri.gg(fino)}") == 2 and "100 iscritti" in x)
    x = canale(vedi(tipo, "28")); ok("coda: il contatore in ritardo del canale non si usa, la somma dei video si'", "8.000" not in x and "8.150" in x and "14 nei 28 giorni prima" in x and "11 min" in x)
    ok("Tutto piu' alto dei contatori: detto perche'", "video cancellati" in canale(vedi(tipo, "tutto")) and "video cancellati" not in x)
    ok("pochi giorni di Analytics accanto a migliaia: colonna bassa, non sparita", all(float(a) - float(b) >= 1.9 for a, b in re.findall(r'class="colonna" d="M[\d.]+ (\d+)V([\d.]+)', re.sub(r"V([\d.]+)q0 -([\d.]+)", lambda m: f"V{float(m[1]) - float(m[2]):.1f}q", x))))
    vecchio = {k: z for k, z in tipo.items() if k != "adesso"}
    x = canale(vedi(vecchio, "28")); ok("file di prima, senza contatori: come ieri, col giorno in cui finisce", cifra(x) == 35 and "conto" not in re.sub(r"contat", "", x) and "Visite contate fino al" in x and len(tab_(x)) == 28 and "resta indietro" in x)
    con = lambda **k: tipo | {"adesso": tipo["adesso"] | k}
    x = canale(vedi(con(coda=0), "28")); ok("coda ignota: «?», mai zero, e il totale dice fin dove arriva", cifra(x) == 35 and tab_(x)[0] is None and "Visite contate fino al" in x and "colonna conto" not in x and "non ancora contate" in x)
    x = canale(vedi(con(ora=time.time() - 3 * 86400) | {"guasto": "rete"}, "28")); ok("numeri di tre giorni fa: niente «a ora»", "a ora" not in re.sub("ancora", "", x) and "alle" in x and "3.170" in x)
    ok("contatore non detto: si dice", "Di un video YouTube non dice" in canale(vedi(con(video={"NUOVO000001": 3150, "NUOVO000002": None}), "28")))
    x = canale(vedi(tipo | {"fino": None, "giorni": [], "inizio": G_(oggi - timedelta(days=2))}, "28")); ok("canale nuovo: le visite ci sono, minuti e iscritti ignoti, nessun grafico", cifra(x) == 3135 and x.count("<b>?</b>") == 2 and "<svg" not in x and "Nuovo" in x)
    x = canale(vedi(tipo | {"giorni": [[G_(oggi - timedelta(days=60)), 500, 9, 0]], "fino": G_(oggi - timedelta(days=60))}, "28")); ok("Analytics fermo da due mesi: solo la coda, nessun confronto inventato", cifra(x) == 3135 and tab_(x) == [3135] and "nei 28 giorni prima" not in re.sub(r"<span>fino.*?</span>", "", x) and "non ha ancora" not in x)
    cent = [[G_(oggi - timedelta(days=k)), 200, 9, 0] for k in range(3, 120)]
    x = canale(vedi(tipo | {"giorni": cent}, "28")); ok("aumento solo della coda: detto a parte, il confronto e' fra giorni contati", "5.600 fino al" in x and "5.600 nei 28 giorni prima<" in x and cifra(x) == 8735)
    x = canale(vedi(con(interi=True, vecchi=False) | {"giorni": cent}, "28")); ok("coda di tutti: 28 giorni fino a oggi contro i 28 prima", cifra(x) == 25 * 200 + 3135 and "5.600 nei 28 giorni prima, +45%" in x and "mancano" not in x)
    x = canale(vedi(con(coda=1), "28")); ok("una visita sola: al singolare, nel testo, nel fumetto e in tabella", "1 visita è arrivata" in x and "1 visita, non ancora divisa per giorno" in x and "non ancora divisa per giorno</small>" in x and "1 visite" not in x and "1 visita, non ancora divise" not in x)
    x = canale(vedi(con(coda=0, interi=True, vecchi=False), "28")); ok("coda zero di tutti i video: e' uno zero vero", tab_(x)[0] == 0 and "non sono saliti" in x)
    x = canale(vedi(con(coda=0), "tutto")); ok("coda zero coi vecchi ignoti: detto cosa manca", "mancano quelle dopo il" in x and "Visite contate fino al" in x)
    for q in (9e11, -5, time.time() + 3 * 86400):
        for periodo in ("28", "12", "tutto"):
            ok(f"ora assurda {q:.0f}, {periodo}: come un file rotto", all("non sono ancora stati letti" in canale(vedi(z, periodo)) for z in (con(ora=q), tipo | {"ora": q})))
    x = canale(vedi(tipo | {"giorni": [[a, 200 if b > -4 else 2000, 9, 0] for b, (a, *_) in enumerate(cent[::-1], -92)][:]} | {"adesso": tipo["adesso"] | {"coda": 5}}, "28")); ok("calo dei giorni contati: detto, perche' e' alla pari", re.search(r"5.600 fino al .*? 56.000 nei 28 giorni prima, −90%", x))
    for nome, z in {"lista": [], "data": {"oggi": "x"}, "prima dell'ultimo giorno": {"oggi": "2020-01-01"}, "negativa": {"coda": -5}, "testo": {"coda": "9"}, "infinita": {"coda": 1e999}, "video": {"video": [1]}, "contatore": {"video": {"NUOVO000001": "x"}}, "anno 9999": {"oggi": "9999-12-31"}}.items():
        x = canale(vedi(tipo | {"adesso": tipo["adesso"] | z if isinstance(z, dict) else [1]}, "28")); ok(f"contatori strani ({nome}): pagina in piedi, nessun numero", "non sono ancora stati letti" in x)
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
    fc, parte = t / "uscite/consigli.json", lambda x: x[x.index('id="consigli"'):x.index('id="ai"')]
    def cons(z):
        fc.write_text(z if isinstance(z, str) else json.dumps(z)); return parte(vedi(d))
    ok("consigli mai letti: lo dice", "Non sono ancora pronti" in parte(vedi(d)))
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
    """Un canale finto coerente, letto un giorno dopo l'altro: v = {id: (uscito, visite(giorno))}, terzo = data che dice YouTube se diversa. Analytics indietro di `lag` giorni, contatori a ora."""
    def __init__(self, nato, v, lag=3, ora=23.9999, via=None):
        self.nato, self.v, self.lag, self.ora, self.via, self.sporco, self.chieste = nato, v, lag, ora, via or {}, {}, []

    def conta(self, i, a, b):
        n, f = self.v[i][:2]; a, b = max(a, n), min(b, self.via.get(i, date.max) - timedelta(days=1))
        return sum(f(a + timedelta(days=k)) for k in range((b - a).days + 1))

    def leggi(self, g):
        import numeri, statistiche
        from zoneinfo import ZoneInfo
        from types import SimpleNamespace as S
        t = datetime(g.year, g.month, g.day, tzinfo=ZoneInfo("America/Los_Angeles")).timestamp() + self.ora * 3600
        statistiche.time = S(time=lambda: t); R = lambda x: S(execute=lambda: x); quando = lambda q: f"{q}T20:00:00Z"
        oggi = lambda i: round(self.v[i][1](g) * self.ora / 24) if g >= self.v[i][0] else 0
        vivi = [i for i in self.v if self.v[i][0] <= g < self.via.get(i, date.max)]
        can = {"items": [{"id": "UCmio", "snippet": {"title": "x", "publishedAt": quando(self.nato)}, "statistics": {"viewCount": "0", "videoCount": str(len(vivi)), "subscriberCount": "1"}, "contentDetails": {"relatedPlaylists": {"uploads": "U"}}}]}
        uno = lambda i: {"id": i, "snippet": {"title": i, "publishedAt": quando(self.v[i][-1] if len(self.v[i]) > 2 else self.v[i][0])}, "status": {"privacyStatus": "public"}, "statistics": {"viewCount": str(self.conta(i, date.min, g - timedelta(days=1)) + oggi(i) + self.sporco.get(i, 0))}}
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
    m = Mondo(D(6, 1), {A: (D(12, 1), fisso(1000))}); giri(m, D(12, 29), 1); ok("prima lettura dopo i 28 giorni: coda ignota, e la pagina dice cosa manca", m.tot[2] == 26000 and "Dei video usciti prima del 2 dic mancano quelle dopo il 26 dic" in m.x["tutto"] and "finiscono lì" in m.x["28"])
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
    subprocess.run([sys.executable, "/pannello/web.py"], env={k: v for k, v in a.items() if k not in ("COLLEGAMENTI", "SEGRETI", "GEMINI_API_KEY")})


VIDEO = [("faro", "lungo", "Come nasce un faro di cartone", "pronto", "#234e70", "Il faro"), ("banco", "lungo", "Un banco da lavoro con due assi", "montare", None, ""), ("lampada", "lungo", "La lampada del nonno torna a fare luce", "private", "#6b2f1a", "Torna la luce"),
         ("cavi", "lungo", "Cavi in ordine in dieci minuti", "public", "#1f5c46", "Cavi in ordine"), ("ruggine", "lungo", "Perché il ferro arrugginisce", "public", "#7a4b12", "La ruggine"), ("vite", "short", "La vite spanata: tre rimedi", "public", "#3b3560", "Vite spanata"),
         ("colla", "short", "Colla o viti?", "public", "#5c1f3a", "Colla o viti?"), ("mensola", "short", "Una mensola che non cade", "private", "#2c4a1e", "Non cade")]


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
        f = t / "uscite/statistiche.json"; numeri_ = con_coda(numeri_finti(date.today() - timedelta(days=3))); f.write_text(json.dumps(numeri_)); f.chmod(0o666)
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
            if not giro:                                 # il menu: otto voci intere, una riga in alto, quella attiva si vede
                for w2 in (320, 360, 393, 719, 720, 1280):
                    w = w2; pg.set_viewport_size({"width": w, "height": h}); pg.goto(casa_ + "/progetti"); tel = w < 720
                    ok(f"{w} menu: {'il bottone dice dove si e' + chr(39) if tel else 'le voci in riga'}", pg.locator(".menu").is_visible() == tel and pg.locator(".barra").is_visible() != tel and (not tel or pg.inner_text(".menu summary b") == "Progetti sul PC"))
                    if tel:
                        pg.click(".menu summary")
                    v = pg.evaluate("""[...document.querySelectorAll('header nav a')].filter(a=>a.offsetParent).map(a=>{const s=getComputedStyle(a),r=document.createRange();r.selectNodeContents(a);
                        return [a.textContent,a.offsetHeight,r.getClientRects().length,a.getAttribute('aria-current')==='page',s.backgroundColor+s.boxShadow,a.getBoundingClientRect().right<=innerWidth]})""")
                    ok(f"{w} menu: otto voci da dito, su una riga, dentro lo schermo {[x[:3] for x in v]}", [x[0] for x in v] == ["Canale", "Progetti sul PC", "Numeri", "Scrivi", "Musica", "Collegamenti", "Account", "Aiuto"] and all(x[1] >= 44 and x[2] == 1 and x[5] for x in v))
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
                ov = pg.evaluate("""[...document.querySelectorAll('.grafico')].flatMap(g=>{const s=[...g.querySelectorAll('svg')].find(s=>getComputedStyle(s).display!='none');
                    return ['.sotto','.tacca'].flatMap(c=>{const r=[...s.querySelectorAll(c)].map(x=>x.getBoundingClientRect());return r.filter((a,i)=>r.some((b,j)=>j>i&&a.left<b.right+2&&b.left<a.right+2&&a.top<b.bottom-2&&b.top<a.bottom-2))})
                      .concat([...s.querySelectorAll('text')].map(x=>x.getBoundingClientRect()).filter(a=>a.left<g.getBoundingClientRect().left-1||a.right>g.getBoundingClientRect().right+1))}).length""")
                ok(f"{w} {k}: scritte del grafico non si toccano ne' escono ({ov})", ov == 0)
                vedi(f"numeri_{k}")
            pg.goto(casa_ + "/numeri"); s = pg.locator(".visite .grafico svg:visible")
            s.scroll_into_view_if_needed(); q = s.locator(".voce").nth(52).locator(".tocca").bounding_box(); pg.mouse.move(q["x"] + q["width"] / 2, q["y"] + 60)
            fu = pg.locator(".visite .fumetto"); testo = fu.inner_text(); b = fu.bounding_box()
            ok(f"{w} fumetto sull'ultima colonna, dentro lo schermo {testo!r}", "3.135 visite, non ancora divise per giorno" in testo and b["x"] >= 0 and b["x"] + b["width"] <= w)
            if foto and giro < 2:
                pg.screenshot(path=foto / f"{w}_fumetto.png")
            s.focus(); pg.keyboard.press("Home"); primo = fu.inner_text(); pg.keyboard.press("ArrowRight"); ok(f"{w} anche con le frecce", primo != fu.inner_text() != testo); pg.keyboard.press("Escape"); ok(f"{w} Esc lo chiude", not fu.is_visible())
            pg.locator("#consigli .idee .bottone").nth(1).click(); pg.wait_for_url("**/scrivi?argomento=*"); vedi("scrivi_da_idea"); campo = lambda: pg.input_value("[name=argomento]"); idea_ = pg.url
            ok(f"{w} idea nel modulo, formato lungo", campo().startswith("Colla e viti insieme.") and pg.input_value("[name=formato]") == "lungo" and pg.input_value("[name=secondi]") == "180")
            pg.fill("[name=argomento]", "Idea corretta da me"); pg.wait_for_timeout(600); pg.goto(casa_ + "/numeri"); pg.goto(idea_)
            ok(f"{w} idea corretta e riaperta: la correzione resta", campo() == "Idea corretta da me" and "Ho rimesso" in pg.inner_text(".bozza"))
            pg.goto(casa_ + "/numeri"); pg.locator("#consigli .idee .bottone").first.click(); pg.wait_for_url("**/scrivi?argomento=Tre*")
            ok(f"{w} altra idea: il testo di prima non si perde", campo() == "Idea corretta da me"); pg.click(".bozza button:has-text('Butta e usa')"); ok(f"{w} poi si usa l'idea", campo().startswith("Tre viti") and pg.locator(".bozza").count() == 0)
            pg.goto(casa_ + "/numeri")
            pg.click(".visite summary"); ok(f"{w} tabella: 52 settimane e la coda", pg.locator(".visite .tabella tr").count() == 54 and pg.locator(".visite .tabella table").is_visible()); vedi("tabella")
            if giro == 1:                                # stati senza dati: il file si cambia sotto, come farebbe l'operaio
                for nome, d in (("senza_permesso", {"provato": time.time(), "guasto": "permesso"}), ("mai_letti", {"provato": time.time()}), ("zero", numeri_ | {"provato": time.time(), "giorni": [[a, 0, 0, 0] for a, *_ in numeri_["giorni"]], "video": {}, "adesso": None}), ("file_di_prima", {k: v for k, v in numeri_.items() if k != "adesso"} | {"provato": time.time()})):
                    for w2 in (360, 1280):
                        w = w2; pg.set_viewport_size({"width": w, "height": 800}); f.write_text(json.dumps(d)); pg.goto(casa_ + "/numeri?periodo=28"); vedi(nome)
                f.write_text(json.dumps(con_coda(numeri_finti(date.today() - timedelta(days=3)), pochi=True)))
                for w2 in (412, 1280):
                    for k in ("28", "12", "tutto"):
                        w = w2; pg.set_viewport_size({"width": w, "height": 860}); pg.goto(casa_ + f"/numeri?periodo={k}"); vedi(f"caso_tipico_{k}")
                        if k == "28":
                            ok(f"{w} quasi tutto nella coda: 3.170 in grande", pg.inner_text(".prima_cifra b") == "3.170")
                            sc = pg.evaluate("[...document.querySelectorAll('.visite .grafico svg')].filter(s=>getComputedStyle(s).display!='none').map(s=>[...s.querySelectorAll('.sotto')].at(-1).textContent)[0]"); ok(f"{w} la coda ha la sua scritta sotto {sc!r}", sc == "a ora")
                            pg.click(".visite summary"); vedi("caso_tipico_tabella")
                w = 1280; f.write_text(json.dumps(numeri_ | {"provato": time.time()})); pg.set_viewport_size({"width": w, "height": h})
            for via, nome in (("/scrivi", "scrivi"), ("/collegamenti", "collegamenti"), ("/collegamenti/ollama", "collegamento"), ("/collegamenti/nuovo", "servizi"), ("/collegamenti/nuovo/gemini", "guida"), ("/collegamenti/nuovo/openai/chiave", "incolla"), ("/account", "account")):
                pg.goto(casa_ + via); vedi(nome)
            cx.close()
        br.close()
    ok(f"console pulita, niente richieste esterne {guai[:4]}", not guai)
    esito()


# ------------------------------------------------------------------ dal PC
def fuori():
    pannello, app = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve(), QUI.parent / "app"
    tmp, sigla = Path(tempfile.mkdtemp(prefix="numeri_prova")), f"numeri_prova_{os.getpid()}"
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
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
    {"lettura": lettura, "pagina": pagina, "giorni": giorni, "servi": servi, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
