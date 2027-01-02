"""youtube collega | canale | elenco | carica <progetto> | completa <progetto> | pubblica <video> --si | privato <video> --si | stato <progetto>
sostituisci <progetto> --vecchio=<id> --modo privato|cancella --si
Carica SEMPRE privato. Pubblico solo con `pubblica ... --si`. <video> = nome del progetto."""
import argparse, contextlib, errno, fcntl, hashlib, http.client, io, json, os, stat, sys, time
from datetime import datetime, timezone
from pathlib import Path
import descrizioni
from progetto import USCITE, Errore, accoda, cartella

class Sparito(Errore):
    """YouTube non ha (piu') questo video."""


SEGRETI = Path(os.environ.get("SEGRETI", "/segreti"))
AMBITI = ["https://www.googleapis.com/auth/youtube.force-ssl", "https://www.googleapis.com/auth/youtube.readonly",
          "https://www.googleapis.com/auth/yt-analytics.readonly"]
PORTA = 28765
ATTESA_STATI = 15          # secondi: molto meno dei 90 che la dashboard da' a «Metti privato»
dormi = time.sleep


def scrivi(f, testo):
    """Tutto o niente, leggibile solo dal proprietario. Nome provvisorio per processo: due comandi insieme non si pestano.
    Un file che Windows tiene aperto non si sostituisce: si riprova per 5 secondi."""
    t = f.with_name(f"{f.name}.{os.getpid()}.part")
    for giro in range(25):
        t.unlink(missing_ok=True)
        with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as h:
            h.write(testo)
        try:
            return t.replace(f)
        except PermissionError:
            if giro == 24:
                t.unlink(missing_ok=True)
                raise
        time.sleep(.2)


@contextlib.contextmanager
def solo_io():
    """Leggi, cambia e riscrivi gli stati uno per volta, anche fra container: «Metti privato» puo' girare insieme a «completa».
    Chi lo tiene ci mette un attimo; il file pero' lo vede anche il montatore: dopo ATTESA_STATI secondi si va avanti lo stesso, togliere un video vale di piu'."""
    try:
        h = accoda(USCITE / "stati.blocco")
    except OSError as e:
        print(f"ATTENZIONE: lucchetto degli stati non usabile ({type(e).__name__}): guardare uscite/stati.blocco", flush=True)
        yield
        return
    with h:
        fine = time.monotonic() + ATTESA_STATI
        while True:
            try:
                fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > fine:
                    print("ATTENZIONE: lucchetto degli stati occupato da troppo: vado avanti senza", flush=True)
                    break
                time.sleep(.05)
        yield


def aggiorna(f, **k):
    if f is None:                             # video del canale senza un file sul PC
        return k
    with solo_io():
        c = leggi(f) | k
        scrivi(f, json.dumps(c))
    return c


def segna(f, v, stato, **altro):
    """Lo stato appena visto su YouTube, nel file del video e nell'ultima lettura del canale: la pagina e' giusta subito."""
    if f and "public" in (stato, leggi(f).get("stato")):
        altro["uscito"] = True                # e' stato pubblico: da qui in poi non si elimina dalla pagina
    aggiorna(f, stato=stato, stato_ora=time.time(), **altro)
    g = USCITE / "stati_canale.json"
    with solo_io():
        try:
            # video senza un file sul PC: questo e' l'unico posto che lo ricorda, quindi si crea. Con ora 0 la pagina lo ignora fino alla prossima lettura
            d = (_stati() or {"ora": 0, "video": {}}) if f is None else leggi(g)
            d["video"][v] = stato
            if isinstance(d.get("programmati"), dict):
                d["programmati"].pop(v, None)     # la data vera la ridice la prossima lettura
            scrivi(g, json.dumps(d))
        except (Errore, OSError, ValueError, KeyError, TypeError):
            pass                              # manca o e' rotto: basta stato_ora nel file del video


def salva(cred):
    scrivi(SEGRETI / "permesso.json", cred.to_json())


def mio(yt):
    v = yt.channels().list(part="snippet", mine=True).execute().get("items") or []
    if not v:
        raise Errore("questo account non ha un canale")
    return v[0]["id"], v[0]["snippet"]["title"]


def stesso_canale(yt):
    f = SEGRETI / "canale.json"
    if not f.is_file() or json.loads(f.read_text("utf-8"))["id"] != mio(yt)[0]:
        raise Errore("canale diverso da quello collegato: rifare «collega»")


def apri(f):
    """uscite/<nome>/<file> aperto in lettura, senza mai seguire un collegamento, nemmeno al posto della cartella: li' scrive anche il montatore, e un
    collegamento messo a meta' dell'invio manderebbe a YouTube un file dei segreti. Si apre una volta e si manda quello: chi cambia il nome dopo non conta."""
    d = os.open(f.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        n = os.open(f.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=d)
    finally:
        os.close(d)
    if not stat.S_ISREG(os.fstat(n).st_mode):
        os.close(n)
        raise Errore(f"{f.name}: non e' un file normale")
    return os.fdopen(n, "rb")


def sicuro(f):
    """Come `apri`, ma un collegamento diventa un messaggio chiaro."""
    try:
        return apri(f)
    except FileNotFoundError:
        raise
    except OSError as e:
        if e.errno in (errno.ELOOP, errno.ENOTDIR):
            raise Errore(f"{f.name}: al suo posto c'e' un collegamento, non si manda. Guardarlo dal PC") from None
        raise


def leggi(f):
    with sicuro(f) as x:
        return json.loads(x.read().decode("utf-8"))


def mangia(h, f):
    """A pezzi: un video intero in memoria supererebbe il tetto del contenitore."""
    try:
        x = sicuro(f)
    except FileNotFoundError:
        return h
    with x:
        while b := x.read(1 << 20):
            h.update(b)
    return h


def hash_di(f):
    return mangia(hashlib.sha256(), f).hexdigest()


EXTRA = {"sottotitoli": "sottotitoli.srt", "miniatura": "miniatura.jpg"}


def motivi(e):
    """Sigle di Google (quotaExceeded, forbidden...), mai il messaggio."""
    d = getattr(e, "error_details", None)
    return [str(x.get("reason")) for x in d if isinstance(x, dict) and x.get("reason")] if isinstance(d, list) else []


def impronta(out):
    h = hashlib.sha256()
    for n in ("video.mp4", "scheda.json"):
        mangia(h, out / n)
    return h.hexdigest()


def collega():
    from google_auth_oauthlib.flow import InstalledAppFlow
    from oauthlib.oauth2 import OAuth2Error
    c = SEGRETI / "client.json"
    if not c.is_file():
        raise Errore("manca segreti/client.json (Google Cloud, client OAuth di tipo «App desktop»)")
    fl = InstalledAppFlow.from_client_secrets_file(str(c), AMBITI)
    try:
        cred = fl.run_local_server(host="localhost", bind_addr="0.0.0.0", port=PORTA, open_browser=False,
                                   authorization_prompt_message="Apri nel browser di QUESTO computer:\n{url}",
                                   success_message="Ricevuto. Guarda il terminale, puoi chiudere la pagina.")
    except OAuth2Error as e:
        raise Errore(f"collegamento non riuscito ({type(e).__name__}): permesso negato, o un'altra pagina ha aperto "
                     f"l'indirizzo locale prima di Google. Rilanciare «collega» e usare il link nuovo")
    salva(cred)
    i, t = mio(servizio())
    scrivi(SEGRETI / "canale.json", json.dumps({"id": i, "titolo": t}, ensure_ascii=False))
    print(f"collegato al canale: {t}")


def servizio(nome="youtube", ver="v3"):
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    f = SEGRETI / "permesso.json"
    if not f.is_file():
        raise Errore("non collegato: lancia prima «collega»")
    cred = Credentials.from_authorized_user_file(str(f), AMBITI)
    if not cred.valid:
        try:
            cred.refresh(Request())
        except RefreshError:
            raise Errore("permesso scaduto o tolto: rifare «collega» (app Google «in prova»: scade ogni 7 giorni, metterla «in produzione»)")
        salva(cred)
    import punti
    return build(nome, ver, credentials=cred, cache_discovery=False, requestBuilder=punti.richiesta())


def blocchi():
    """Le impostazioni di «Descrizioni». Se non si leggono non si manda niente."""
    try:
        return descrizioni.leggi()
    except descrizioni.Storto as e:
        raise Errore(str(e)) from None


def ricorda(video, ora, forse=None, pagato=False, visto=False, legami=()):
    """Quello che e' stato messo in quel video, per toglierlo o cambiarlo un giorno senza toccare il resto."""
    d = descrizioni.cartella(USCITE)
    d.mkdir(parents=True, exist_ok=True)
    if d.is_symlink() or d.parent.is_symlink():
        raise OSError("al posto della cartella c'e' un collegamento")
    scrivi(d / f"{video}.json", json.dumps({"ora": ora, "forse": forse, "pagato": pagato, "visto": visto, "legami": list(legami), "quando": time.time()}, ensure_ascii=False))


def corpo(s):
    return {"snippet": {"title": s["titolo"], "description": s["descrizione"], "tags": s["tag"],
                        "categoryId": s["categoria"], "defaultLanguage": s["lingua"], "defaultAudioLanguage": s["lingua"]},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": s["per_bambini"]} | ({"containsSyntheticMedia": True} if s.get("sintetico") else {})}      # immagini generate dall'AI: YouTube vuole saperlo


def rete():
    import google.auth.exceptions, httplib2
    return (OSError, http.client.HTTPException, httplib2.HttpLib2Error, google.auth.exceptions.TransportError)


def carica(nome, yt=None):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaIoBaseUpload
    cartella(nome)
    out = USCITE / nome
    segno, corso = out / "caricato.json", out / "caricamento_in_corso"
    if segno.exists():
        raise Errore(f"gia' caricato: {leggi(segno)['id']} (miniatura e sottotitoli: «completa»)")
    if not (out / "video.mp4").is_file() or not (out / "scheda.json").is_file():
        raise Errore("prima «studio monta»")
    if leggi(out / "scheda.json")["muto"]:
        raise Errore("montato con --muto: e' una prova, non si carica")
    yt = yt or servizio()
    stesso_canale(yt)
    try:
        corso.touch(exist_ok=False)
    except FileExistsError:
        raise Errore("un caricamento e' rimasto a meta': guardare in YouTube Studio se il video c'e', "
                     "e solo se manca togliere uscite/<nome>/caricamento_in_corso")
    # da qui nessun altro carica o rimonta: si rilegge tutto
    try:
        if segno.exists():
            raise Errore("gia' caricato da un altro comando")
        s = leggi(out / "scheda.json")
        if s["muto"]:
            raise Errore("montato con --muto: e' una prova, non si carica")
        h = impronta(out)
        cfg = blocchi()
        prima, dopo = descrizioni.parti(cfg, "youtube", (nome,))
        dichiara = descrizioni.pagato(cfg, (nome,))
        collega = descrizioni.legame(cfg, (nome,))
        if prima or dopo:
            s = s | {"descrizione": descrizioni.componi(s["descrizione"], prima, dopo)}
            if no := descrizioni.troppo_youtube(s["descrizione"]):
                raise Errore(no)
        filmato = sicuro(out / "video.mp4")      # resta aperto fino alla fine dell'invio
    except BaseException:
        corso.unlink()
        raise
    parti, b = "snippet,status", corpo(s)
    if dichiara:                            # developers.google.com/youtube/v3/docs/videos: «paid product placement»
        parti, b = parti + ",paidProductPlacementDetails", b | {"paidProductPlacementDetails": {"hasPaidProductPlacement": True}}
    r = yt.videos().insert(part=parti, body=b, notifySubscribers=False,
                           media_body=MediaIoBaseUpload(filmato, "video/mp4", chunksize=8 << 20, resumable=True))
    ris, prove, dubbio = None, 0, False     # dubbio: risposta persa a sessione aperta, il video potrebbe gia' esserci
    while ris is None:
        try:
            st, ris = r.next_chunk()
            prove = 0
            if st:
                print(f"{st.progress():.0%}", flush=True)
        except (HttpError, *rete()) as e:
            prove += 1
            if isinstance(e, HttpError) and e.resp.status < 500:
                if dubbio:
                    raise Errore(f"caricamento dall'esito incerto ({e.resp.status} dopo una risposta persa): guardare in YouTube Studio se il "
                                 "video c'e', e solo se manca togliere uscite/<nome>/caricamento_in_corso")
                corso.unlink()                  # rifiuto certo: nessun video creato
                raise
            dubbio = dubbio or getattr(r, "resumable_uri", None) is not None
            if prove > 7:
                raise
            dormi(min(60, 2 ** prove))
    print(f"caricato PRIVATO: https://youtu.be/{ris['id']}", flush=True)
    scrivi(segno, json.dumps({"id": ris["id"], "stato": "private", "impronta": h, "fatti": []}))
    corso.unlink()
    if prima or dopo or dichiara:
        try:
            ricorda(ris["id"], [*prima, *dopo], pagato=dichiara, visto=dichiara, legami=[collega] if collega else [])
        except OSError:
            print("ATTENZIONE: blocchi di «Descrizioni» messi, ma non segnati sul PC", flush=True)
    completa(nome, yt)


def completa(nome, yt=None):
    """Miniatura e sottotitoli mancanti; si puo' rilanciare."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaIoBaseUpload
    v = id_di(nome)
    out = USCITE / nome
    segno = out / "caricato.json"
    c, s = leggi(segno), leggi(out / "scheda.json")
    if impronta(out) != c.get("impronta"):
        raise Errore("rimontato dopo il caricamento: miniatura e sottotitoli non sono di quel video")
    if yt is None:
        yt = servizio()
        stesso_canale(yt)

    def miniatura():
        vuoti = 0
        for _ in range(30):      # Google: negli Short solo a elaborazione finita
            x = yt.videos().list(part="processingDetails", id=v).execute().get("items")
            vuoti = 0 if x else vuoti + 1
            if vuoti == 3:       # non al primo: un video appena caricato puo' tardare a comparire
                raise Errore("video non trovato sul canale: guardare in YouTube Studio")
            come = (x or [{}])[0].get("processingDetails", {}).get("processingStatus")
            if come == "succeeded":
                break
            if come in ("failed", "terminated"):
                raise Errore("YouTube non e' riuscito a elaborare il video: guardare in YouTube Studio")
            dormi(10)
        else:
            raise TimeoutError
        yt.thumbnails().set(videoId=v, media_body=MediaIoBaseUpload(sicuro(out / "miniatura.jpg"), "image/jpeg")).execute()

    def sottotitoli():
        with sicuro(out / "sottotitoli.srt") as f:
            scritto = f.read(4 << 20)
        if scritto:
            def testo():
                return MediaIoBaseUpload(io.BytesIO(scritto), "application/octet-stream")
            try:
                yt.captions().insert(part="snippet", body={"snippet": {"videoId": v, "language": s["lingua"], "name": "", "isDraft": False}},
                                     media_body=testo()).execute()
            except HttpError as e:
                if e.resp.status != 409:
                    raise
                # ci sono gia' (risposta persa, o testo cambiato): si sostituiscono
                for x in yt.captions().list(part="snippet", videoId=v).execute().get("items", []):
                    q = x["snippet"]
                    if q.get("language") == s["lingua"] and not q.get("name") and q.get("trackKind") != "asr":
                        yt.captions().update(part="snippet", body={"id": x["id"], "snippet": {"isDraft": False}}, media_body=testo()).execute()
                        return
                raise
    for cosa, fn in (("sottotitoli", sottotitoli), ("miniatura", miniatura)):
        h = hash_di(out / EXTRA[cosa])
        if cosa in c["fatti"] and c.setdefault("messi", {}).get(cosa, h) == h:
            continue
        try:
            fn()
            c["fatti"] = [x for x in c["fatti"] if x != cosa] + [cosa]
            c.setdefault("messi", {})[cosa] = h
            aggiorna(segno, fatti=c["fatti"], messi=c["messi"])       # solo il suo pezzo: lo stato puo' essere cambiato intanto
            print(f"{cosa}: a posto")
        except (HttpError, *rete()) as e:
            m, st = motivi(e), getattr(getattr(e, "resp", None), "status", None)
            dopo = ("verificare il canale su youtube.com/verify, poi «completa»" if "forbidden" in m and cosa == "miniatura" else
                    "quota di oggi finita: «completa» dopo la mezzanotte del Pacifico" if any("quota" in x.lower() for x in m) else
                    "rilanciare «completa»" if st is None or st >= 500 or st == 429 else "rilanciare non basta: guardare in YouTube Studio")
            print(f"ATTENZIONE: {cosa}: non a posto ({' '.join([str(st or type(e).__name__), *m])}): {dopo}")


def id_di(nome):
    cartella(nome)
    f = USCITE / nome / "caricato.json"
    if not f.is_file():
        raise Errore("non ancora caricato")
    return leggi(f)["id"]


def posto(nome):
    """File che ricorda id e stato del video, e quello che c'e' scritto."""
    cartella(nome)
    f = USCITE / nome / "caricato.json"
    c = leggi(f) if f.is_file() else None
    if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not c["id"]:
        raise Errore("non ancora caricato")
    return f, c


# status intero: update azzera i campi che non si rimandano. publishAt no: con un video pubblico non serve, con uno privato lo farebbe uscire
def da_tenere(q):
    return {k: q[k] for k in ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia") if k in q}


def pubblica(nome, si, yt=None):
    f, c = posto(nome)
    v = c["id"]
    if not si:
        raise Errore("diventa visibile a tutti: serve --si")
    controlla_file(nome, c)
    yt = yt or servizio()
    stesso_canale(yt)
    voci = yt.videos().list(part="status", id=v).execute()["items"]
    if not voci:
        raise Errore("video non trovato sul canale")
    q = voci[0]["status"]
    if q.get("uploadStatus") in ("failed", "rejected", "deleted"):
        raise Errore(f"YouTube non lo accetta: {q['uploadStatus']} {q.get('rejectionReason') or q.get('failureReason') or ''}")
    r = yt.videos().update(part="status", body={"id": v, "status": da_tenere(q) | {"privacyStatus": "public"}}).execute()
    if r.get("status", {}).get("privacyStatus") != "public":
        raise Errore("YouTube ha risposto, ma il video non risulta pubblico: guardare in YouTube Studio")
    segna(f, v, "public")
    print(f"PUBBLICO: https://youtu.be/{v}")


def istante(x):
    """Una data di YouTube («…Z», anche coi millesimi) in secondi; None se non e' una data."""
    try:
        d = datetime.fromisoformat(x.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return d.timestamp() if d.tzinfo else None


def programma(nome, data, si, yt=None):
    """`data` (UTC, «2027-01-31T08:00:00Z»): quel momento YouTube rende pubblico il video da solo. Vuota: toglie la data, resta privato.
    Vale solo per un video privato e mai uscito."""
    f, c = posto(nome)
    v = c["id"]
    if not si:
        raise Errore("cambia quando il video diventa visibile a tutti: serve --si")
    if data:
        quando = istante(data)
        if quando is None:
            raise Errore("data non valida")
        if quando < time.time() + 300:
            raise Errore("quella data è passata o troppo vicina")
        if c.get("uscito") or c.get("stato") == "public":
            raise Errore("è già stato pubblico: YouTube programma solo i video mai usciti")
        if f.name == "caricato.json":
            controlla_file(nome, c)
    yt = yt or servizio()
    stesso_canale(yt)
    voci = yt.videos().list(part="status", id=v).execute()["items"]
    if not voci:
        raise Errore("video non trovato sul canale")
    q = voci[0]["status"]
    if q.get("uploadStatus") in ("failed", "rejected", "deleted"):
        raise Errore(f"YouTube non lo accetta: {q['uploadStatus']} {q.get('rejectionReason') or q.get('failureReason') or ''}")
    if q.get("privacyStatus") != "private":
        raise Errore("il video non è privato: la data si mette solo a un video privato")
    if data or q.get("publishAt"):
        nuovo = da_tenere(q) | {"privacyStatus": "private"} | ({"publishAt": data} if data else {})
        r = yt.videos().update(part="status", body={"id": v, "status": nuovo}).execute().get("status", {})
        detta = istante(r.get("publishAt"))
        if r.get("privacyStatus") != "private" or (detta != istante(data) if data else detta is not None):
            raise RuntimeError("YouTube ha risposto, ma la data non risulta quella chiesta: guardare in YouTube Studio")
    segna(f, v, "private")
    g = USCITE / "stati_canale.json"
    with solo_io():
        d = _stati() or {"ora": 0, "video": {v: "private"}}
        p = d.get("programmati") if isinstance(d.get("programmati"), dict) else {}
        d["programmati"] = {i: x for i, x in p.items() if i != v} | ({v: data} if data else {})
        scrivi(g, json.dumps(d))
    print(f"PROGRAMMATO: https://youtu.be/{v} {data}" if data else "PROGRAMMAZIONE TOLTA: il video resta privato")


def controlla_file(nome, c):
    if impronta(USCITE / nome) != c.get("impronta"):
        raise Errore("rimontato dopo il caricamento: su YouTube c'e' la versione vecchia. Toglierla li', cancellare caricato.json e ricaricare")
    vecchi = [x for x, f in EXTRA.items() if x in c["fatti"] and c.get("messi", {}).get(x) not in (None, hash_di(USCITE / nome / f))]
    if vecchi:
        raise Errore(f"cambiati dopo il caricamento: {', '.join(vecchi)}. Prima «completa»")
    for x in EXTRA:
        if x not in c["fatti"]:
            print(f"ATTENZIONE: {x} mai messi su YouTube («completa»)")


def status_mio(yt, v):
    """Lo status, solo se il video e' del canale collegato: qui il controllo non costa un punto in piu'."""
    x = yt.videos().list(part="snippet,status", id=v).execute().get("items")
    if not x:
        raise Sparito("video non trovato sul canale")
    c = SEGRETI / "canale.json"
    if not c.is_file() or json.loads(c.read_text("utf-8"))["id"] != x[0]["snippet"].get("channelId"):
        raise Errore("il video non e' di questo canale: non si tocca")
    return x[0]["status"]


def privato(nome, si, yt=None, v=None):
    """Ripetibile senza danni. Il file cambia solo quando YouTube ha detto «private», o che il video non c'e' piu'.
    `v`: l'id, per un video del canale che sul PC non ha un file."""
    from googleapiclient.errors import HttpError
    f, c = (None, {"id": v}) if v else posto(nome)
    v = c["id"]
    if not si:
        raise Errore("chi ha il collegamento non lo apre piu': serve --si")
    caduta = lambda e: not isinstance(e, HttpError) or e.resp.status >= 500
    try:
        yt = yt or servizio()
        q = None
        for giro in range(3):                 # una risposta vuota da sola non basta per dire che non c'e' piu'
            if giro:
                dormi(2 * giro)
            with contextlib.suppress(Sparito):
                q = status_mio(yt, v)
                break
        if q is None:
            stesso_canale(yt)
    except (HttpError, *rete()) as e:
        if not caduta(e):
            raise
        raise Errore("YouTube non si raggiunge: non e' cambiato niente")
    if q is None:
        aggiorna(f, sparito=time.time())
        print("non trovato sul canale: su YouTube questo video non c'e' piu'")
        return True
    if q["privacyStatus"] == "private":
        segna(f, v, "private")
        if q.get("publishAt"):
            print("ATTENZIONE: era gia' privato ma programmato: ha una data di uscita su YouTube")
        print("era gia' privato")
        return
    detto = False
    try:
        r = yt.videos().update(part="status", body={"id": v, "status": da_tenere(q) | {"privacyStatus": "private"}}).execute()
        detto = r.get("status", {}).get("privacyStatus") == "private"
    except (HttpError, *rete()) as e:
        if not caduta(e):
            raise
        print("risposta persa: si rilegge", flush=True)
    visto = None
    for giro in range(3):                     # la rilettura puo' arrivare in ritardo
        if giro:
            dormi(2 * giro)
        try:
            visto = status_mio(yt, v)["privacyStatus"]
        except (Errore, HttpError, *rete()):
            continue
        if visto == "private":
            break
    if visto != "private" and not (visto is None and detto):
        raise Errore(f"YouTube lo da' ancora {visto}: guardare in YouTube Studio" if visto else "non si sa se e' privato: guardare in YouTube Studio")
    segna(f, v, "private")
    if visto is None:
        print("ATTENZIONE: YouTube ha risposto «privato», ma la rilettura non e' riuscita")
    print(f"PRIVATO: https://youtu.be/{v}")


def di_chi(v):
    """Il nome, come lo vuole posto(), del video con questo id. None = sul PC non ha un file."""
    for f in sorted(USCITE.glob("*/*.json")):
        a, b = f.parent.name, f.name.removesuffix(".stato.json")
        if f.name != "caricato.json" and b == f.name:
            continue
        n = a if f.name == "caricato.json" else f"{a}.{b}"
        with contextlib.suppress(Errore, OSError, ValueError):
            if posto(n)[1]["id"] == v:
                return n
    return None


def _status(yt, v, giri=3):
    """status_mio, ma una risposta vuota da sola non basta per dire che il video non c'e'. None = non c'e'."""
    for giro in range(giri):
        if giro:
            dormi(2 * giro)
        with contextlib.suppress(Sparito):
            return status_mio(yt, v)
    return None


def sostituisci(nome, vecchio, modo, si, yt=None, giro_=""):
    """Il video nuovo prende il posto del vecchio. YouTube non cambia il file di un video: sono due video, con due indirizzi.
    Il vecchio si tocca per ultimo, e solo se il nuovo e' stato riletto pubblico ed elaborato. Rifarlo riprende da dove si era fermato.
    Il segno in caricato.json dice di quale richiesta e' (`giro`) e com'e' finita davvero (`sparito`): quello di una volta prima non vale per questa."""
    from googleapiclient.errors import HttpError
    f, c = posto(nome)
    v = c["id"]
    if not si:
        raise Errore("il vecchio video sparisce dal canale: serve --si")
    if f.name != "caricato.json" or modo not in ("privato", "cancella") or vecchio == v:
        raise Errore("sostituzione non valida: serve un progetto caricato, e un altro video da togliere")
    segno = {"id": vecchio, "modo": modo, "giro": giro_}
    try:
        yt = yt or servizio()
        stesso_canale(yt)
        q = _status(yt, vecchio)              # di un altro canale: si ferma qui
        nuovo = _status(yt, v)
    except (HttpError, *rete()) as e:
        if isinstance(e, HttpError) and e.resp.status < 500:
            raise
        raise Errore("YouTube non si raggiunge: non e' cambiato niente")
    if nuovo is None:
        raise Errore("il video nuovo non e' sul canale: non e' cambiato niente")
    if q is None and (c.get("sostituisce") or {}).get("id") != vecchio:
        raise Errore("il video vecchio non c'e' piu' sul canale: non e' cambiato niente")
    if nuovo.get("uploadStatus") != "processed" and nuovo.get("uploadStatus") not in ("failed", "rejected", "deleted"):
        raise Errore("YouTube sta ancora elaborando il video nuovo: non e' cambiato niente")
    if nuovo["privacyStatus"] != "public":
        pubblica(nome, True, yt)
    aggiorna(f, sostituisce=segno | {"fatto": False})
    for giro in range(4):                     # la rilettura puo' arrivare in ritardo
        if giro:
            dormi(2 * giro)
        try:
            nuovo = _status(yt, v, 1) or {}
        except (HttpError, *rete()):
            nuovo = {}
        if nuovo.get("privacyStatus") == "public" and nuovo.get("uploadStatus") == "processed":
            break
    else:
        raise Errore("il nuovo non risulta ancora pubblico: il vecchio non e' stato toccato")
    segna(f, v, "public")
    suo, sparito = di_chi(vecchio), True
    if q is None:
        print("il vecchio non c'era gia' piu'")
    elif modo == "privato":
        sparito = privato(suo, True, yt, None if suo else vecchio) is True
    else:
        cancella(yt, vecchio)
    if sparito:
        via_dal_canale(vecchio)
        if suo:
            aggiorna(posto(suo)[0], sparito=time.time())
    aggiorna(f, sostituisce=segno | {"fatto": True, "sparito": sparito})
    print(f"SOSTITUITO: https://youtu.be/{v} al posto di {vecchio}")


def via_dal_canale(v):
    """Non c'e' piu': la pagina non lo mostra, anche se l'elenco del canale e' di prima. Un guasto qui non cambia com'e' finita."""
    g = USCITE / "stati_canale.json"
    with solo_io():
        try:
            d = leggi(g) if g.is_file() else {"ora": 0, "video": {}}
            d["video"].pop(v, None)
            d["spariti"] = _spariti(d) | {v: time.time()}
            scrivi(g, json.dumps(d))
        except (Errore, OSError, ValueError, KeyError, TypeError, AttributeError):
            print("ATTENZIONE: elenco del canale non aggiornato: premere «Aggiorna il canale»")


def _spariti(d):
    """{id: quando}. Dopo un mese l'elenco del canale e' stato riletto da un pezzo."""
    s = d.get("spariti")
    return {k: x for k, x in s.items() if type(x) in (int, float) and time.time() - x < 30 * 86400} if isinstance(s, dict) else {}


def cancella(yt, v):
    """Per sempre. Solo da `sostituisci`, che ha gia' controllato di chi e' il video. Fatto = YouTube non lo trova piu'."""
    from googleapiclient.errors import HttpError
    vuote = 1
    try:
        yt.videos().delete(id=v).execute()
    except (HttpError, *rete()) as e:
        if isinstance(e, HttpError) and e.resp.status < 500 and e.resp.status != 404:
            raise
        vuote = 2                             # non si sa se e' partito: una risposta vuota da sola non basta
        print("risposta persa: si rilegge", flush=True)
    for giro in range(5):
        if giro:
            dormi(2 * giro)
        try:
            status_mio(yt, v)
        except Sparito:
            vuote -= 1
            if vuote:
                continue
            print(f"CANCELLATO: {v}")
            return
        except (HttpError, *rete()):
            continue
    raise Errore("non si sa se il vecchio e' cancellato: guardare in YouTube Studio")


def canale():
    for c in servizio().channels().list(part="snippet,statistics", mine=True).execute().get("items", []):
        t = c["statistics"]
        print(f"{c['snippet']['title']}: {t.get('subscriberCount')} iscritti, {t.get('videoCount')} video, {t.get('viewCount')} visite")


def pagine(risorsa, **k):
    r = risorsa.list(maxResults=50, **k)
    while r is not None:
        x = r.execute()
        yield from x.get("items", [])
        r = risorsa.list_next(r, x)


def elenco(yt=None):
    """Sola lettura: tutti i video e tutte le playlist, in uscite/canale.json."""
    from googleapiclient.errors import HttpError
    yt = yt or servizio()
    c = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    try:
        ids = [x["contentDetails"]["videoId"] for x in pagine(
            yt.playlistItems(), part="contentDetails", playlistId=c["contentDetails"]["relatedPlaylists"]["uploads"])]
    except HttpError as e:
        if "playlistNotFound" not in motivi(e):
            raise
        ids = []                          # canale senza video
    video = []
    for i in range(0, len(ids), 50):
        for x in yt.videos().list(part="snippet,status,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()["items"]:
            video.append({"id": x["id"], "titolo": x["snippet"]["title"], "data": x["snippet"]["publishedAt"][:10],
                          "stato": x["status"]["privacyStatus"], "durata": x["contentDetails"].get("duration"),
                          "visite": int(x["statistics"].get("viewCount", 0))})
    liste = [{"id": p["id"], "titolo": p["snippet"]["title"], "stato": p["status"]["privacyStatus"],
              "video": [x["contentDetails"]["videoId"] for x in pagine(yt.playlistItems(), part="contentDetails", playlistId=p["id"])]}
             for p in pagine(yt.playlists(), part="snippet,status", mine=True)]
    scrivi(USCITE / "canale.json", json.dumps({"video": video, "playlist": liste}, ensure_ascii=False, indent=1))
    for v in video:
        print(v["data"], v["stato"], v["visite"], v["titolo"], sep=" | ")
    for p in liste:
        print(f"playlist | {p['stato']} | {len(p['video'])} video | {p['titolo']}")


def _stati():
    try:
        d = leggi(USCITE / "stati_canale.json")
    except (Errore, OSError, ValueError):
        return {}
    return d if isinstance(d, dict) and isinstance(d.get("video"), dict) else {}


def stati(yt=None):
    """Sola lettura, 1 punto ogni 50 video: stato vero dei video conosciuti dal PC, in uscite/stati_canale.json."""
    ids = []
    for f in sorted(USCITE.glob("*/caricato.json")):
        try:
            i = leggi(f).get("id")
        except (Errore, OSError, ValueError, AttributeError):
            continue
        if isinstance(i, str) and i not in ids:
            ids.append(i)
    prima = _stati()                          # messi privati da «Sostituisci» senza un file sul PC: si seguono lo stesso
    seguiti = [i for i in prima.get("video", {}) if i not in ids]
    ids += seguiti
    ora = time.time()                         # l'ora di prima della lettura: quello che cambia intanto e' piu' nuovo
    yt, r, date = yt or servizio(), {}, {}
    for n in range(0, len(ids), 50):
        for x in yt.videos().list(part="status", id=",".join(ids[n:n + 50])).execute()["items"]:
            r[x["id"]] = x["status"]["privacyStatus"]
            if x["status"].get("publishAt"):
                date[x["id"]] = x["status"]["publishAt"]      # privato, ma quel giorno esce
    with solo_io():
        d = _stati()                          # quello che un altro comando ha scritto mentre si leggeva resta
        # cambiati mentre si leggeva: piu' nuovi della lettura
        nuovi, s = {i: x for i, x in d.get("video", {}).items() if prima.get("video", {}).get(i) != x}, _spariti(d)
        s = {i: x for i, x in s.items() if i not in r or ora <= x + 120}      # riletto vivo un bel po' dopo: non era sparito
        # senza un file sul PC e non tornato: una risposta vuota da sola non basta, resta com'era. Lo toglie `via_dal_canale`, o la pagina quando non e' piu' nell'elenco
        nuovi = {i: x for i, x in prima.get("video", {}).items() if i in seguiti and i not in r} | nuovi
        scrivi(USCITE / "stati_canale.json", json.dumps({"ora": ora, "video": {i: x for i, x in (r | nuovi).items() if i not in s}} | ({"spariti": s} if s else {})
                                                        | ({"programmati": p} if (p := {i: x for i, x in date.items() if i not in nuovi and i not in s}) else {})))
    print(f"stati aggiornati: {len(r)} video su {len(ids)}")


def stato(nome):
    v = id_di(nome)
    x = servizio().videos().list(part="status,statistics,processingDetails", id=v).execute()["items"]
    print(json.dumps(x[0] if x else {}, indent=1))
    a = servizio("youtubeAnalytics", "v2").reports().query(
        ids="channel==MINE", startDate="2005-01-01", endDate=time.strftime("%Y-%m-%d"), filters=f"video=={v}",
        metrics="views,estimatedMinutesWatched,averageViewPercentage,subscribersGained").execute()
    print(dict(zip([h["name"] for h in a["columnHeaders"]], (a.get("rows") or [[]])[0])))


if __name__ == "__main__":
    p = argparse.ArgumentParser(prog="youtube", description=__doc__)
    q = p.add_subparsers(dest="c", required=True)
    q.add_parser("collega"); q.add_parser("canale"); q.add_parser("elenco"); q.add_parser("stati")
    for c in ("carica", "completa", "pubblica", "privato", "stato"):
        x = q.add_parser(c); x.add_argument("nome")
        if c in ("pubblica", "privato"):
            x.add_argument("--si", action="store_true")
    x = q.add_parser("programma"); x.add_argument("nome"); x.add_argument("--data", default=""); x.add_argument("--si", action="store_true")
    x = q.add_parser("sostituisci"); x.add_argument("nome"); x.add_argument("--vecchio", required=True); x.add_argument("--modo", choices=("privato", "cancella"), required=True); x.add_argument("--si", action="store_true"); x.add_argument("--giro", default="")
    a = p.parse_args()
    try:
        {"collega": collega, "canale": canale, "elenco": elenco, "stati": stati, "carica": lambda: carica(a.nome), "completa": lambda: completa(a.nome),
         "pubblica": lambda: pubblica(a.nome, a.si), "privato": lambda: privato(a.nome, a.si), "programma": lambda: programma(a.nome, a.data, a.si), "stato": lambda: stato(a.nome),
         "sostituisci": lambda: sostituisci(a.nome, a.vecchio, a.modo, a.si, None, a.giro)}[a.c]()
    except Errore as e:
        sys.exit(f"ERRORE: {e}")
    except Exception as e:  # mai il messaggio intero: puo' contenere dati della richiesta
        sys.exit(" ".join(["ERRORE:", type(e).__name__, str(getattr(getattr(e, "resp", None), "status", "")), *motivi(e)]))
