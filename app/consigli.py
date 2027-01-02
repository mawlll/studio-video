"""Consigli per i prossimi video, sola lettura: gli ultimi video pubblici del canale, cosa esce in Italia sugli stessi argomenti e, se c'e' una chiave
che non costa, idee scritte dall'AI. Scrive uscite/consigli.json. I numeri sono quelli di YouTube, uno per uno: medie, percentuali e punteggi ricavati
dai suoi dati le regole dell'API li vietano. Quelli dei video altrui valgono 30 giorni, poi si buttano. Costa di solito 5 punti; le ricerche (3 al massimo) hanno
un tetto a parte. I numeri si salvano prima di chiedere le idee («senza»: "meta"): se qualcosa interrompe l'AI, entro un'ora si riparte da li' senza rifare le ricerche."""
import json, re, sys, time
from datetime import datetime, timedelta, timezone
from progetto import USCITE, Errore
import ai, chiavi, conti_ai, immagini, statistiche, youtube

FILE, VECCHI = "consigli.json", 30 * 86400
MIEI, ARGOMENTI, PER_ARGOMENTO, GIORNI, SFOGLIA = 12, 3, 6, 60, 200
MUSICA = "10"                                            # categoria di YouTube: il titolo di un brano non e' un argomento da cercare
DETTO = {"quota": "quota finita, si riprova domani", "collegare": statistiche.DETTO["collegare"], "rete": "YouTube non risponde"}


def numero(s, k):
    return int(s[k]) if str(s.get(k, "")).isdigit() else None      # nascosto dal proprietario: non si sa, non e' zero


def secondi(x):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", x or "")
    return sum(int(v or 0) * q for v, q in zip(m.groups(), (86400, 3600, 60, 1))) or None if m else None      # in diretta o non ancora uscito: non si sa


def testo(x, n):
    return " ".join(ai._via(x).split())[:n]              # niente segni invisibili o che rovesciano la riga: lo scrive chiunque


def video(yt, ids):
    r = {}
    for n in range(0, len(ids), 50):
        for x in yt.videos().list(part="snippet,status,statistics,contentDetails", id=",".join(ids[n:n + 50])).execute().get("items", []):
            r[x["id"]] = x
    return [r[i] for i in ids if i in r]


def scheda(x):
    s, q = x["snippet"], x.get("statistics", {})
    return {"id": x["id"], "titolo": testo(s["title"], 200), "uscito": s["publishedAt"][:10], "quando": s["publishedAt"][:25], "secondi": secondi(x.get("contentDetails", {}).get("duration")), "visite": numero(q, "viewCount")}


def ricerca(s):
    """Due parole al massimo: i tag che stanno davvero nel titolo o nella descrizione (quelli tutti attaccati non li cerca nessuno), se no il primo, se no il titolo."""
    tag = [t.strip().lower() for t in s.get("tags") or [] if 2 < len(t.strip()) <= 40]
    dentro = f"{s['title']} {s.get('description', '')}".lower()
    buoni = [t for t in tag if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", dentro)]
    q = " ".join(dict.fromkeys(buoni[:2] or tag[:1])) or s["title"][:60].lower()
    return " ".join(re.sub(r"(?<!\S)-+|[|\"]", " ", ai._via(q)).split())      # per YouTube «|» e' oppure, «-parola» e' escludi


def leggi(yt):
    youtube.stesso_canale(yt)
    c = yt.channels().list(part="contentDetails,statistics", mine=True).execute()["items"][0]
    ids, miei = [], []
    if int(c["statistics"].get("videoCount") or 0):
        for x in youtube.pagine(yt.playlistItems(), part="contentDetails", playlistId=c["contentDetails"]["relatedPlaylists"]["uploads"]):
            ids.append(x["contentDetails"]["videoId"])
            if len(ids) % 50 == 0:                       # molti caricati ma ancora privati: si guarda piu' indietro
                miei += video(yt, ids[-50:])
                if len(ids) >= SFOGLIA or sum(x["status"]["privacyStatus"] == "public" for x in miei) >= MIEI:
                    ids = []
                    break
    miei += video(yt, ids[len(ids) // 50 * 50:])
    miei = [x for x in miei if x["status"]["privacyStatus"] == "public" and testo(x["snippet"]["title"], 200)]
    miei = sorted(miei, key=lambda x: x["snippet"]["publishedAt"], reverse=True)[:MIEI]
    argomenti, viste, cercati = [], set(), set()
    dopo = (datetime.now(timezone.utc) - timedelta(days=GIORNI)).strftime("%Y-%m-%dT00:00:00Z")
    for x in sorted(miei, key=lambda x: numero(x.get("statistics", {}), "viewCount") or 0, reverse=True):
        q = ricerca(x["snippet"])
        if x["snippet"].get("categoryId") == MUSICA or not q or q in cercati:
            continue
        cercati.add(q)
        # per attinenza: ordinati per visite arrivano video stranieri che non c'entrano
        t = yt.search().list(part="snippet", q=q, type="video", order="relevance", publishedAfter=dopo, regionCode="IT", relevanceLanguage="it", safeSearch="moderate", maxResults=15).execute()
        argomenti.append({"da": testo(x["snippet"]["title"], 200), "q": q, "ids": [i for y in t.get("items", []) if (i := y.get("id", {}).get("videoId")) and y.get("snippet", {}).get("channelId") != c["id"]]})
        if len(argomenti) == ARGOMENTI:
            break
    altri = {x["id"]: x for x in video(yt, list(dict.fromkeys(i for a in argomenti for i in a["ids"])))}
    for a in argomenti:
        a["video"] = []
        for i in a.pop("ids"):
            x = altri.get(i)
            lingua = x and (x["snippet"].get("defaultAudioLanguage") or x["snippet"].get("defaultLanguage") or "it")
            if x and i not in viste and x["snippet"]["channelId"] != c["id"] and testo(x["snippet"]["title"], 200) and lingua.lower().startswith("it") and len(a["video"]) < PER_ARGOMENTO:
                viste.add(i)
                a["video"].append(scheda(x) | {"canale": testo(x["snippet"].get("channelTitle", ""), 100)})
    return {"miei": [scheda(x) | {"mi_piace": numero(x.get("statistics", {}), "likeCount"), "commenti": numero(x.get("statistics", {}), "commentCount")} for x in miei], "argomenti": argomenti}


def pensa(d):
    """I consigli dell'AI, solo con una chiave che non costa. Senza, o se non riesce, restano quelli di prima, o solo i numeri, e si dice perche'."""
    if not d["miei"]:
        return {"consigli": None, "chi": None, "scritti": None, "senza": "vuoto"}
    v = immagini.chi_scrive()
    if not v:
        return {"senza": "chiave"}
    altri = [x for a in d["argomenti"] for x in a["video"]]
    prima = ai.ATTESA_LOCALE
    ai.ATTESA_LOCALE = 240         # intanto la fila aspetta
    try:
        r = ai.scrivi(v["id"], None, "consigli", {"miei": [{k: x[k] for k in ("titolo", "uscito", "secondi", "visite", "mi_piace", "commenti")} for x in d["miei"]],
                                                  "altri": [{k: x[k] for k in ("titolo", "canale", "uscito", "secondi", "visite")} for x in altri]}, 1 if v["tipo"] == "abbonamento" else 2)["risultato"]      # col piano un giro puo' durare 11 minuti: due non ci stanno
    except (ai.Guasto, chiavi.Errore, conti_ai.Fuori, OSError) as e:
        print(f"consigli: {v['nome']} non li ha scritti ({getattr(e, 'tipo', type(e).__name__)})", flush=True)
        return {"senza": "risposta"}
    finally:
        ai.ATTESA_LOCALE = prima
    for x in r["idee"]:
        n = x.pop("simile")
        x["simile"] = altri[n - 1]["id"] if n else None
    return {"consigli": r, "chi": v["nome"], "scritti": time.time(), "senza": None}


def aggiorna(yt=None):
    """Torna il tipo di guasto, None se e' andata."""
    f = USCITE / FILE
    try:
        d = youtube.leggi(f) if f.stat().st_size < 1 << 20 else {}
        d = d if isinstance(d, dict) and 0 <= time.time() - d["ora"] < VECCHI else {}
    except (OSError, ValueError, KeyError, TypeError, RecursionError, Errore):
        d = {}
    s = d.get("scritti")
    if type(s) not in (int, float) or not 0 <= time.time() - s < VECCHI:      # le idee nascono da numeri altrui: scadono con loro
        d |= {"consigli": None, "chi": None, "scritti": None} if d else {}
    guasto = None
    try:
        if not (d.get("senza") == "meta" and time.time() - d["ora"] < 3600):
            d = {"consigli": None, "chi": None, "scritti": None} | d | leggi(yt or youtube.servizio()) | {"ora": time.time(), "senza": "meta"}
            youtube.scrivi(f, json.dumps(d | {"provato": time.time(), "guasto": None}, ensure_ascii=False))
        print("80%", flush=True)                         # da qui YouTube non serve piu': l'operaio lascia passare le anteprime
        d |= pensa(d)
    except Exception as e:                               # il messaggio non si mostra: puo' contenere dati della richiesta
        guasto = statistiche.tipo(e)
    youtube.scrivi(f, json.dumps(d | {"provato": time.time(), "guasto": guasto}, ensure_ascii=False))
    return guasto


if __name__ == "__main__":
    g = aggiorna()
    if g:
        sys.exit(f"ERRORE: consigli: {DETTO.get(g, 'lettura non riuscita')}")
    print("consigli aggiornati")
