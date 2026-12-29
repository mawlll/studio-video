"""Numeri del canale per la dashboard, sola lettura: visite, minuti guardati e iscritti di ogni giorno (YouTube Analytics), i 10 video piu' visti
in tre periodi, i giorni di uscita. Scrive uscite/statistiche.json. Se qualcosa non riesce resta la lettura di prima, col motivo accanto:
mai uno zero al posto di un numero che non si sa. Costa 3 punti piu' 2 ogni 50 video; le statistiche hanno un conto loro."""
import json, sys, time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from progetto import USCITE, Errore
import youtube

FILE = "statistiche.json"
PERIODI = {"28": 28, "12": 364, "tutto": None}           # 364 = 52 settimane intere
LA = ZoneInfo("America/Los_Angeles")                     # i giorni di YouTube girano a mezzanotte del Pacifico
MOTIVI = [      # sigla di Google -> tipo di guasto; la prima che torna
    (("insufficientPermissions", "ACCESS_TOKEN_SCOPE_INSUFFICIENT", "insufficientScopes"), "permesso"),
    (("accessNotConfigured", "SERVICE_DISABLED"), "spento"),
    (("quotaExceeded", "rateLimitExceeded", "userRateLimitExceeded", "RATE_LIMIT_EXCEEDED"), "quota"),
    (("forbidden",), "permesso")]
DETTO = {"permesso": "manca il permesso delle statistiche: rifare «collega» e lasciare spuntata la voce di YouTube Analytics",
         "spento": "YouTube Analytics API non abilitata nel progetto Google", "quota": "quota finita, si riprova domani",
         "collegare": "canale non collegato o permesso scaduto", "rete": "YouTube non risponde", "altro": "lettura non riuscita"}


def giorno(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(LA).date()


def finestra(quanti, fino, inizio):
    return (max(inizio, fino - timedelta(days=quanti - 1)) if quanti else inizio), fino


def righe(an, **k):
    r = an.reports().query(ids="channel==MINE", **k).execute()
    nomi = [h["name"] for h in r.get("columnHeaders", [])]
    return [dict(zip(nomi, x)) for x in r.get("rows") or []]


def leggi(yt, an, oggi=None):
    youtube.stesso_canale(yt)
    c = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()["items"][0]
    s, inizio, oggi = c["statistics"], giorno(c["snippet"]["publishedAt"]), oggi or datetime.now(LA).date()
    ids, titoli, uscite = [], {}, []
    if int(s.get("videoCount") or 0):
        ids = [x["contentDetails"]["videoId"] for x in youtube.pagine(yt.playlistItems(), part="contentDetails", playlistId=c["contentDetails"]["relatedPlaylists"]["uploads"])]
    for n in range(0, len(ids), 50):
        for x in yt.videos().list(part="snippet,status", id=",".join(ids[n:n + 50])).execute()["items"]:
            titoli[x["id"]] = x["snippet"]["title"][:200]
            if x["status"]["privacyStatus"] == "public":      # di un privato la data e' quella del caricamento: non e' un'uscita
                uscite.append([giorno(x["snippet"]["publishedAt"]).isoformat(), x["id"]])
    giorni = [[r["day"], int(r["views"]), round(float(r["estimatedMinutesWatched"]), 1), int(r["subscribersGained"]) - int(r["subscribersLost"])]
              for r in righe(an, startDate=inizio.isoformat(), endDate=oggi.isoformat(), dimensions="day", sort="day",
                             metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost")]
    fino = max((g[0] for g in giorni), default=None)      # gli ultimi due o tre giorni YouTube non li ha ancora contati
    video = {}
    for k, quanti in PERIODI.items() if fino else ():
        da, a = finestra(quanti, date.fromisoformat(fino), inizio)
        video[k] = [{"id": r["video"], "titolo": titoli.get(r["video"]), "visite": int(r["views"])} for r in righe(
            an, startDate=da.isoformat(), endDate=a.isoformat(), dimensions="video", metrics="views", sort="-views", maxResults=10) if int(r["views"])]
    return {"inizio": inizio.isoformat(), "fino": fino, "giorni": giorni, "video": video, "uscite": sorted(uscite), "titoli": {i: titoli[i] for _, i in uscite},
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
        d = leggi(yt or youtube.servizio(), an or youtube.servizio("youtubeAnalytics", "v2"), oggi) | {"ora": time.time()}
    except Exception as e:                               # il messaggio non si mostra: puo' contenere dati della richiesta
        guasto = tipo(e)
    youtube.scrivi(f, json.dumps(d | {"provato": time.time(), "guasto": guasto}, ensure_ascii=False))
    return guasto


if __name__ == "__main__":
    g = aggiorna()
    if g:
        sys.exit(f"ERRORE: statistiche: {DETTO[g]}")
    print("statistiche aggiornate")
