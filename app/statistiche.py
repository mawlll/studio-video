"""Numeri del canale per la dashboard, sola lettura: visite, minuti guardati e iscritti di ogni giorno (YouTube Analytics), i 10 video piu' visti
in tre periodi, i giorni di uscita. Analytics arriva due o tre giorni dopo: le visite di quei giorni («coda») si prendono dai contatori, video per video.
Usciti da meno di 28 giorni: contatore meno quello che Analytics ha gia' contato. Piu' vecchi: li' quella differenza e' sporca (visite tolte, conti rifatti in anni),
quindi si guarda quanto e' cresciuto il contatore, dalle letture tenute in «storia» (una al giorno). Finche' una lettura cosi' vecchia non c'e', di quel video la coda
non si sa («vecchi») e la finestra dei periodi finisce all'ultimo giorno contato; quando si sa di tutti («interi») finisce oggi. Mai a seconda di quanto vale la coda: una visita
in piu' non deve spostare la finestra. La coda e' la stessa in ogni periodo e nei piu' visti. Le «stime» la dividono per giorno, con le letture attorno a ogni mezzanotte
(«vicine»): il totale non cambia mai, e i giorni che le letture non separano restano insieme. Scrive uscite/statistiche.json. Se qualcosa non riesce resta la lettura di prima, col motivo accanto:
mai uno zero al posto di un numero che non si sa. Costa 2 punti piu' 2 ogni 50 video; le statistiche hanno un conto loro."""
import json, sys, time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from progetto import USCITE, Errore
import youtube

FILE = "statistiche.json"
RECENTI = 28                                             # giorni, oggi compreso: la finestra piu' corta della pagina, cosi' un recente ci sta dentro con tutte le sue visite
PERIODI = {"28": RECENTI, "12": 364, "tutto": None}           # 364 = 52 settimane intere
LETTURE = 12                                             # tenute in «storia»: bastano per una decina di giorni di ritardo, e il file resta piccolo
VICINE = 24                                              # la prima e l'ultima lettura di ogni giorno della coda, per dodici giorni: servono solo alle stime
BUCO = 12 * 3600                                         # fra le due letture attorno a una mezzanotte. Di piu' (PC spento), quanto stia prima e quanto dopo sarebbe inventato: i due giorni restano insieme
LA = ZoneInfo("America/Los_Angeles")                     # i giorni di YouTube girano a mezzanotte del Pacifico
MOTIVI = [      # sigla di Google -> tipo di guasto; la prima che torna
    (("insufficientPermissions", "ACCESS_TOKEN_SCOPE_INSUFFICIENT", "insufficientScopes"), "permesso"),
    (("accessNotConfigured", "SERVICE_DISABLED"), "spento"),
    (("quotaExceeded", "rateLimitExceeded", "userRateLimitExceeded", "RATE_LIMIT_EXCEEDED"), "quota"),
    (("forbidden",), "permesso")]
DETTO = {"permesso": "manca il permesso delle statistiche: rifare «collega» e lasciare spuntata la voce di YouTube Analytics",
         "spento": "YouTube Analytics API non abilitata nel progetto Google", "quota": "quota finita, si riprova domani",
         "collegare": "canale non collegato o permesso scaduto", "rete": "YouTube non risponde", "altro": "lettura non riuscita"}


def istante(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def giorno(iso):
    return istante(iso).astimezone(LA).date()


def righe(an, **k):
    r = an.reports().query(ids="channel==MINE", **k).execute()
    nomi = [h["name"] for h in r.get("columnHeaders", [])]
    return [dict(zip(nomi, x)) for x in r.get("rows") or []]


def mezzanotte(g):
    return datetime(g.year, g.month, g.day, tzinfo=LA).timestamp()


def ricordi(prima, inizio, ora):
    """(storia, ultimi, vicine) dal file di prima. storia = [[quando, {video: contatore}]] in ordine; ultimi = {video: (quando, contatore)} dell'ultima volta visto; vicine = {quando: {video: contatore}}, compresa l'ultima lettura. Vuoti se rovinati o di un altro canale."""
    numero = lambda x: type(x) in (int, float) and 0 <= x < 1e12
    try:
        if prima.get("inizio") != inizio.isoformat():
            return [], {}, {}
        s = sorted([q, dict(v)] for q, v in prima.get("storia") or [] if numero(q) and q < ora)
        a = prima["adesso"]
        u = {i: (q, n) for i, (q, n) in (a.get("tolti") or {}).items()} | {i: (a["ora"], n) for i, n in a["video"].items() if n is not None}
        if not all(numero(n) for _, v in s for n in v.values()) or not all(numero(q) and q < ora and numero(n) for q, n in u.values()):
            return [], {}, {}
    except (AttributeError, KeyError, TypeError, ValueError):
        return [], {}, {}
    try:                                                  # a parte: se sono rovinate i totali non cambiano, mancano solo le stime
        w = {q: dict(v) for q, v in prima.get("vicine") or [] if numero(q) and q < ora and all(numero(n) for n in v.values())}
    except (AttributeError, TypeError, ValueError):
        w = {}
    return s, u, w | ({a["ora"]: {i: n for i, n in a["video"].items() if n is not None}} if u and numero(a["ora"]) else {})


def cresciuto(storia, i, da, quando, n):
    """Di quanto e' salito il contatore dal momento `da` a `quando`, dove vale n. Fra due letture si va in proporzione al tempo. None se nessuna lettura e' cosi' vecchia."""
    p = [(q, v[i]) for q, v in storia if i in v and q < quando]
    prima = [x for x in p if x[0] <= da]
    if not prima:
        return None
    if da >= quando:
        return 0
    (q0, n0), (q1, n1) = prima[-1], next((x for x in p if x[0] > da), (quando, n))
    return max(0, round(n - n0 - (n1 - n0) * (da - q0) / (q1 - q0)))


def alle(p, m):
    """Il contatore all'ora m, da p = [(quando, contatore)] di un video, in ordine. None se le letture attorno sono troppo lontane."""
    q0, n0 = next((x for x in reversed(p) if x[0] <= m), (None, None))
    q1, n1 = next((x for x in p if x[0] > m), (None, None))
    if q0 == m or n0 is not None and n0 == n1:           # fermo fra le due letture, per lontane che siano: non c'e' niente da dividere
        return n0
    if q0 is None:                                       # la prima e' la mezzanotte in cui e' uscito: fino a li' valeva uguale
        return n1 if q1 == mezzanotte(datetime.fromtimestamp(q1, LA).date()) else None
    return n0 + (n1 - n0) * (m - q0) / (q1 - q0) if q1 and q1 - q0 <= BUCO else None


def dividi(primo, da, oggi, code, letture, fine):
    """La coda giorno per giorno: [[dal, al, visite]] da `primo` a oggi, somma sempre uguale alla coda. Si taglia a una mezzanotte solo se si sa di ogni video quanto valeva li';
    fine = {video: (quando, contatore)} dell'ultima volta visto."""
    r, date_, letture = [], dict.fromkeys(code, 0), sorted(letture.items())
    di = {i: [(q, v[i]) for q, v in letture if i in v and q < fine[i][0]] + [fine[i]] for i in code}
    g = da + timedelta(days=1)
    while g <= oggi:
        m = mezzanotte(g)
        n = {i: fine[i][1] if m >= fine[i][0] else alle(p, m) for i, p in di.items()}
        if None not in n.values():
            ora = {i: min(code[i], max(date_[i], round(code[i] - fine[i][1] + x))) for i, x in n.items()}      # mai indietro: YouTube a volte toglie visite
            r.append([primo.isoformat(), (g - timedelta(days=1)).isoformat(), sum(ora.values()) - sum(date_.values())])
            primo, date_ = g, ora
        g += timedelta(days=1)
    return r + [[primo.isoformat(), oggi.isoformat(), sum(code.values()) - sum(date_.values())]]


def leggi(yt, an, oggi=None, prima=None):
    youtube.stesso_canale(yt)
    c = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()["items"][0]
    ora = time.time()
    s, inizio, oggi = c["statistics"], giorno(c["snippet"]["publishedAt"]), oggi or datetime.fromtimestamp(ora, LA).date()
    ids, titoli, uscite, nati, usciti, contatori = [], {}, [], {}, {}, {}
    # per primi: se manca il permesso si smette qui, dopo 2 punti e senza elencare i video
    giorni = [[r["day"], int(r["views"]), round(float(r["estimatedMinutesWatched"]), 1), int(r["subscribersGained"]) - int(r["subscribersLost"])]
              for r in righe(an, startDate=inizio.isoformat(), endDate=oggi.isoformat(), dimensions="day", sort="day",
                             metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost")]
    fino = max((g[0] for g in giorni), default=None)      # gli ultimi due o tre giorni YouTube non li ha ancora contati
    if int(s.get("videoCount") or 0):
        ids = [x["contentDetails"]["videoId"] for x in youtube.pagine(yt.playlistItems(), part="contentDetails", playlistId=c["contentDetails"]["relatedPlaylists"]["uploads"])]
    for n in range(0, len(ids), 50):
        for x in yt.videos().list(part="snippet,status,statistics", id=",".join(ids[n:n + 50])).execute()["items"]:
            titoli[x["id"]] = x["snippet"]["title"][:200]
            v, pubblico = (x.get("statistics") or {}).get("viewCount"), x["status"]["privacyStatus"] == "public"
            if pubblico or int(v or 0):                       # None: YouTube non lo dice. Le visite di un video poi messo privato restano del canale
                nati[x["id"]], contatori[x["id"]] = giorno(x["snippet"]["publishedAt"]), None if v is None else int(v)
                usciti[x["id"]] = istante(x["snippet"]["publishedAt"]).timestamp()
            if pubblico:                                      # di un privato la data e' quella del caricamento: non e' un'uscita
                uscite.append([nati[x["id"]].isoformat(), x["id"]])
    soglia = oggi - timedelta(days=RECENTI - 1)
    recenti, gia = [i for i, n in contatori.items() if n and nati[i] >= soglia], {}
    di = lambda q, da: {r["video"]: int(r["views"]) for r in righe(an, startDate=da, endDate=fino, dimensions="video", filters="video==" + ",".join(q), metrics="views", sort="-views", maxResults=200)}
    for n in range(0, len(recenti), 200) if fino else ():       # quello che Analytics ha gia' contato di ognuno: non si conta due volte
        gia |= di(recenti[n:n + 200], inizio.isoformat())
    # la coda, video per video
    dopo = date.fromisoformat(fino) + timedelta(days=1) if fino else inizio      # il primo giorno non contato
    da = mezzanotte(max(dopo, soglia))                    # Analytics fermo da settimane: di un vecchio al massimo 28 giorni, il resto manca
    storia, ultimi, vicine = ricordi(prima or {}, inizio, ora)
    tolti = {i: x for i, x in ultimi.items() if x[1] and x[0] > da and i not in contatori}       # non piu' sul canale, ma Analytics non ci e' ancora arrivato
    noto = {i: gia.get(i, 0) for i in recenti}              # quanto valevano a quell'ora: serve il giorno che passano i 28, e se spariscono
    semi = {}
    for i, n in noto.items():                               # anche alla mezzanotte in cui e' uscito: fino a li' valeva uguale
        for q in {da, max(da, mezzanotte(nati[i]))}:
            semi.setdefault(q, {})[i] = n
    storia = {q: dict(v) for q, v in storia}
    for q, v in semi.items():
        if q < ora:
            storia[q] = storia.get(q, {}) | v
    storia = [[q, storia[q]] for q in sorted(storia)]
    code = {i: contatori[i] - noto[i] for i in recenti} | {i: cresciuto(storia, i, da, ora, n) if n else 0 for i, n in contatori.items() if n is not None and i not in noto}
    vecchi = None in code.values() or dopo < soglia and any(g < soglia for g in nati.values())
    interi = not vecchi and None not in contatori.values()
    code = {i: n for i, n in (code | {i: cresciuto(storia, i, da, *x) for i, x in tolti.items()}).items() if n and n > 0}
    coda = sum(code.values())
    letture = dict(vicine)
    for q, v in storia:
        letture[q] = letture.get(q, {}) | v
    for i, n in noto.items():                              # e all'ora in cui e' uscito: senza, chi esce fra l'ultima lettura e la mezzanotte unirebbe due giorni a tutti
        if da < (q := usciti[i]) < ora and not any(i in v for p, v in vicine.items() if p < q):       # gia' letto prima: era visibile, valgono le letture
            letture[q] = {i: n} | letture.get(q, {})
    stime = dividi(min(dopo, oggi), max(dopo, soglia), oggi, code, letture, {i: (ora, n) for i, n in contatori.items()} | tolti)
    per_giorno = {}
    for q in sorted(q for q in vicine if q >= da):         # quella di adesso si aggiunge la prossima volta: sta gia' in «adesso»
        per_giorno.setdefault(datetime.fromtimestamp(q, LA).date(), []).append([q, vicine[q]])
    vicine = [x for v in per_giorno.values() for x in v[:1] + v[1:][-1:]][-VICINE:]
    if not any(q > mezzanotte(oggi) for q, _ in storia):    # la prima lettura di oggi si tiene
        storia.append([ora, {i: n for i, n in contatori.items() if n is not None}])
    vere = [q for q, _ in storia if q <= da and q != mezzanotte(datetime.fromtimestamp(q, LA).date())]
    storia = [x for x in storia if not vere or x[0] >= vere[-1]]                # prima dell'ultima che serve non serve niente
    storia = storia[:4] + storia[4:][4 - LETTURE:]
    video, a = {}, oggi if interi or not fino or dopo <= soglia else date.fromisoformat(fino)       # come ultimo() in numeri.py
    for k, quanti in PERIODI.items():
        da, v = max(inizio, a - timedelta(days=quanti - 1)) if quanti else inizio, {}
        if fino and da.isoformat() <= fino:
            v = {r["video"]: int(r["views"]) for r in righe(an, startDate=da.isoformat(), endDate=fino, dimensions="video", metrics="views", sort="-views", maxResults=200)}
            altri = [i for i in code if i not in v] if len(v) >= 200 else []        # fuori dai primi 200, ma con visite nella coda
            for n in range(0, len(altri), 200):
                v |= di(altri[n:n + 200], da.isoformat())
        v |= {i: v.get(i, 0) + n for i, n in code.items()}      # gli stessi numeri del totale: nessuno puo' superarlo
        video[k] = [{"id": i, "titolo": titoli.get(i), "visite": n} for i, n in sorted(v.items(), key=lambda x: -x[1])[:10] if n]
    return {"inizio": inizio.isoformat(), "fino": fino, "giorni": giorni, "video": video, "uscite": sorted(uscite), "titoli": {i: titoli[i] for _, i in uscite},
            "adesso": {"ora": ora, "oggi": oggi.isoformat(), "soglia": soglia.isoformat(), "coda": coda, "stime": stime, "vecchi": vecchi, "interi": interi, "letti": len(ids), "video": contatori, "tolti": tolti},
            "storia": storia, "vicine": vicine,
            "canale": {"visite": int(s.get("viewCount") or 0), "video": int(s.get("videoCount") or 0),
                       "iscritti": None if s.get("hiddenSubscriberCount") else int(s.get("subscriberCount") or 0)}}


def tipo(e):
    from googleapiclient.errors import HttpError
    if isinstance(e, Errore):
        return "collegare"
    if isinstance(e, HttpError):
        m = set(youtube.motivi(e))
        return next((t for sigle, t in MOTIVI if m & set(sigle)), "permesso" if e.resp.status == 403 else "rete" if e.resp.status >= 500 else "altro")
    return "rete" if isinstance(e, youtube.rete()) else "altro"


def aggiorna(yt=None, an=None, oggi=None):
    """Torna il tipo di guasto, None se e' andata."""
    f = USCITE / FILE
    try:
        d = youtube.leggi(f)
        d = d if isinstance(d, dict) else {}
    except (OSError, ValueError, Errore):
        d = {}
    guasto = None
    try:
        d = leggi(yt or youtube.servizio(), an or youtube.servizio("youtubeAnalytics", "v2"), oggi, d) | {"ora": time.time()}
    except Exception as e:                               # il messaggio non si mostra: puo' contenere dati della richiesta
        guasto = tipo(e)
    youtube.scrivi(f, json.dumps(d | {"provato": time.time(), "guasto": guasto}, ensure_ascii=False))
    return guasto


if __name__ == "__main__":
    g = aggiorna()
    if g:
        sys.exit(f"ERRORE: statistiche: {DETTO[g]}")
    print("statistiche aggiornate")
