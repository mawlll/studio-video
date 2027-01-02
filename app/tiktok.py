"""Manda gli Short su TikTok con Buffer (piano gratuito, chiave personale messa in Collegamenti). Il file parte da qui verso Buffer: nessun indirizzo pubblico, niente da aprire.
Sempre in automatico: mai la notifica sul telefono. La copia da mandare la prepara prima il montatore (app/tiktok_copia.py).
tiktok.py prova | canali | scegli <id del canale> | controlla <progetto> (cosa partirebbe: niente rete)
tiktok.py pubblica <progetto> [--data=2027-01-31T08:00:00Z] [--canale=<id confermato: un altro, no>] [--guardato] --si
tiktok.py annulla <progetto> --si (solo se e' ancora in coda; un invio programmato dall'esito ignoto prima lo cerca)
tiktok.py stati (guarda com'e' finita; se non e' ora non chiede niente a Buffer)
tiktok.py numeri (visite e reazioni dei video mandati da qui: una richiesta per tutti, serve il permesso insightsRead)
invio dall'esito ignoto, dopo aver guardato TikTok e Buffer: tiktok.py sblocca <progetto> assente|presente --si

uscite/tiktok_fatti.json: {progetto: {stato, ora, quando, testo, link, canale, ...}}. stato:
  carico       il file sta andando a Buffer: niente di pubblico, se si ferma si puo' rifare
  invio        richiesta partita, risposta mai vista: NON si rimanda. «stati» cerca il post da Buffer
  programmato | in_corso | pubblicato
  errore       Buffer dice di no, o non uscira': si rifa' solo con --guardato
  annullato    tolto dalla coda prima di uscire: si puo' rimandare
uscite/<progetto>/tiktok_mandato.json: segno che va nel cestino col progetto. Senza segno e con un altro video, il nome e' di un progetto nuovo: non e' «gia' mandato».
Lo stesso programma manda i Reel su Instagram (app/instagram.py lo carica con RETE = "instagram"): cambiano canale, registro, metadati e nome; la copia e' la stessa."""
import base64, contextlib, fcntl, hashlib, http.client, json, os, re, socket, ssl, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import ai, chiavi, descrizioni, tiktok_testo, youtube
from progetto import USCITE, Errore, accoda, cartella
from tiktok_testo import SECONDI

RETE = globals().get("RETE", "tiktok")                  # app/instagram.py la mette prima di eseguire questo file
IG = RETE == "instagram"
NOME = "Instagram" if IG else "TikTok"
BASE = os.environ.get("TIKTOK_BASE", "https://api.buffer.com")
CARICO = os.environ.get("TIKTOK_CARICO", "https://uploads.buffer.com/uploads")
FATTI, SEGNO = USCITE / f"{RETE}_fatti.json", f"{RETE}_mandato.json"
SCELTO = chiavi.SEGRETI / f"{RETE}_canale.json"
LIMITI = USCITE / "buffer_limiti.json"                   # quanto resta del piano, detto da Buffer nelle intestazioni: lo legge la pagina
NUMERI = USCITE / "tiktok_numeri.json"                   # visite e reazioni dei video mandati da qui: restano anche quando Buffer non le rinfresca piu'
GIORNI_NUMERI = 31                                       # piano gratuito: Buffer da' i numeri dei post degli ultimi 31 giorni
MISURE = ("views", "reactions", "comments", "shares", "totalTimeWatched", "averageTimeWatched")      # follower: Buffer non li da'
STATI = {"carico", "invio", "programmato", "in_corso", "pubblicato", "errore", "annullato"}
ID = re.compile(r"[A-Za-z0-9_-]{1,80}")
PEZZO = int(os.environ.get("TIKTOK_PEZZO", 48 << 20))      # Buffer: meno di 100 MB per richiesta
PESO = 300 << 20 if IG else 1 << 30                    # Reel mandati da un programma: 300 MB
GIRI = [int(x) for x in os.environ.get("TIKTOK_GIRI", "5,10,20,40").split(",") if x]      # subito dopo l'invio
ATTESE = [60, 120, 300, 600, 1800, 3600, 6 * 3600]       # poi, da «stati»: Buffer gratuito fa 1000 richieste in 30 giorni
dormi = time.sleep


class Rifiuto(Errore):
    """Di sicuro non e' successo niente. `tipo`: come lo chiama la pagina Collegamenti (ERRORI)."""
    tipo = "permesso"


class ChiaveNo(Rifiuto):
    tipo = "chiave"


class Lontano(Rifiuto):
    tipo = "rete"


class Troppe(Rifiuto):
    tipo = "troppe"


class Negato(Rifiuto):
    """Alla chiave manca un permesso, o la cosa e' di un altro."""


class Sparito(Rifiuto):
    """Buffer non conosce (piu') quello che si cerca."""


class Altrove(Rifiuto):
    """Il conto da cui era partito, con la chiave di adesso, non si vede: dal silenzio di Buffer non si capisce niente."""


class Ignoto(Errore):
    """La richiesta puo' essere arrivata."""


# ---- rete: nessun errore porta con se' intestazioni o indirizzi, li' c'e' la chiave ----
_chiave, _quale = [], []


def chiave():
    if not _chiave:
        v = max((x for x in chiavi.elenco() if x["servizio"] == "buffer"), key=lambda x: x["creata"] or 0, default=None)
        if not v:
            raise Rifiuto("manca la chiave di Buffer: si mette nella pagina Collegamenti")
        _chiave.append(chiavi.valore(v["id"]))
        _quale[:] = [v["id"]]
    return _chiave[0]


def pulito(x, massimo=200):
    """Parole di Buffer da mostrare: niente chiave (nemmeno a pezzi da 8), indirizzi ne' segni invisibili."""
    x = chiavi.STRANI.sub("", re.sub(r"\s", " ", x[:5000])) if isinstance(x, str) else ""      # prima i segni invisibili: possono spezzare la chiave
    for k in _chiave:
        i = 0
        while i <= len(x) - 8:
            n = 8
            if x[i:i + n] in k:
                while i + n < len(x) and x[i:i + n + 1] in k:
                    n += 1
                x = x[:i] + "[tolto]" + x[i + n:]
                i += 6
            i += 1
    x = re.sub(r"(?i)bearer\s+\S+|\w+://\S+|[\w-]{40,}", "[tolto]", x)
    return " ".join(x.split())[:massimo]


def rete(indirizzo, corpo, testate, metodo="POST", secondi=60):
    """(codice, intestazioni, risposta). Rimandi mai seguiti: la chiave non va altrove."""
    q = urllib.request.Request(indirizzo, corpo, {"Authorization": f"Bearer {chiave()}", "Accept": "application/json", "User-Agent": "studio-video"} | testate, method=metodo)
    try:
        try:
            r = ai.RETE.open(q, timeout=secondi)
        except urllib.error.HTTPError as e:
            r = e
        with r:
            return r.status, r.headers, ai._tutto(r, time.monotonic() + secondi)
    except (OSError, http.client.HTTPException, ValueError) as e:
        perche = getattr(e, "reason", e)
    if isinstance(perche, (ConnectionRefusedError, socket.gaierror, ssl.SSLCertVerificationError)):      # di sicuro mai partita
        raise Lontano("Buffer non si raggiunge: controllare internet e riprovare")
    raise Ignoto("Buffer non risponde, o ha chiuso a meta'")


def oggetto(b):
    try:
        d = json.loads(b)
    except (ValueError, RecursionError):
        d = None
    return d if isinstance(d, dict) else {}


# rigenerare, non crearne un'altra: il piano gratuito puo' ammettere una chiave sola
# mai «chiave» seguita dai due punti: comune.oscura() lo prenderebbe per un segreto, e coprirebbe proprio la parola che conta
RIGENERA = "Sul sito di Buffer, in Settings, API, si preme «Regenerate» nel menu «⋮» della chiave"
CHIAVE_NO = f"Buffer rifiuta la chiave, perche' e' scaduta, tolta o copiata male. {RIGENERA} (se la chiave non c'e' piu', crearne una), poi mettere quella nuova in Collegamenti"
PERMESSO_NO = f"alla chiave di Buffer mancano dei permessi. {RIGENERA}, lasciando accesi tutti i permessi, poi mettere quella nuova in Collegamenti"


def aspetta(h):
    n = h.get("Retry-After") or ""
    n = int(n) if n.isascii() and n.isdigit() and len(n) < 8 else 900
    return f"troppe richieste a Buffer: riprovare fra {f'{n // 86400 + 1} giorni' if n > 86400 else f'{n // 3600 + 1} ore' if n > 3600 else f'{n // 60 + 1} minuti'}"


def segna_limiti(st, h):
    """`RateLimit: "15m"; r=98; t=897` e `RateLimit-Policy: "15m"; q=150; w=900`, una intestazione per finestra (developers.buffer.com/guides/api-limits.html).
    Si salva solo quello che Buffer ha detto, senza richieste in piu'. Se non si scrive, pazienza."""
    if not _quale:                                       # «Prova» di una chiave non ancora salvata: non si sa di chi sono i numeri
        return
    nuove = {}
    for nome in ("RateLimit", "RateLimit-Policy"):
        for finestra, resto in re.findall(r'"(15m|24h|30d)"((?:\s*;\s*\w+=[^;,"]*)*)', ", ".join(h.get_all(nome) or [])):
            for k, v in re.findall(r";\s*(r|t|q)=(\d{1,9})(?![^;\s])", resto):
                nuove.setdefault(finestra, {})[k] = int(v)
    n = h.get("Retry-After") or ""
    attesa = int(time.time()) + int(n) if st == 429 and n.isascii() and n.isdigit() and len(n) < 8 else 0
    if not nuove and not attesa:
        return
    try:
        try:
            d = youtube.leggi(LIMITI)
        except (OSError, ValueError, Errore):
            d = {}
        d = d if isinstance(d, dict) and d.get("chiave") == _quale[0] and isinstance(d.get("finestre"), dict) else {"chiave": _quale[0], "finestre": {}}
        d["finestre"] |= {k: x | {"ora": int(time.time())} for k, x in nuove.items()}
        youtube.scrivi(LIMITI, json.dumps(d | {"attesa": attesa}))
    except (OSError, Errore):
        pass


def chiama(radice, domanda, **variabili):
    """Il valore di `radice`. Rifiuto solo quando e' certo che Buffer non ha fatto niente: tutto il resto e' Ignoto."""
    st, h, b = rete(BASE, json.dumps({"query": domanda, "variables": variabili}).encode(), {"Content-Type": "application/json"})
    segna_limiti(st, h)
    d = oggetto(b)
    dati, errori = d.get("data"), d.get("errors")
    monco = bool(errori) and domanda == LETTI            # senza il permesso Buffer puo' dare i post e tacere i numeri: non va preso per buono
    if st == 200 and isinstance(dati, dict) and dati.get(radice) is not None and not monco:
        return dati[radice]
    primo = errori[0] if isinstance(errori, list) and errori and isinstance(errori[0], dict) else {}
    sigla = primo["extensions"].get("code") if isinstance(primo.get("extensions"), dict) else None
    if isinstance(primo.get("path"), list) and len(primo["path"]) > 1 and not (sigla in ("INSUFFICIENT_SCOPE", "FORBIDDEN") and domanda.startswith("query")):      # si e' rotta la risposta, non la richiesta: puo' averla gia' fatta
        raise Ignoto("Buffer ha risposto a meta'")
    if st == 403 or sigla in ("FORBIDDEN", "INSUFFICIENT_SCOPE"):
        raise Negato(PERMESSO_NO)
    if st == 401 or sigla in ("UNAUTHORIZED", "UNAUTHENTICATED"):
        raise ChiaveNo(CHIAVE_NO)
    if st == 429 or sigla == "RATE_LIMIT_EXCEEDED":
        raise Troppe(aspetta(h))
    if sigla == "NOT_FOUND" and st < 500:
        raise Sparito("Buffer non trova quello che gli si chiede")
    if st in (400, 404, 405, 413, 415, 422) or sigla in ("GRAPHQL_VALIDATION_FAILED", "GRAPHQL_PARSE_FAILED", "BAD_USER_INPUT"):
        raise Rifiuto(f"Buffer non capisce la richiesta (HTTP {st}): forse il programma va aggiornato")
    raise Ignoto(f"Buffer ha risposto in modo strano (HTTP {st})")


# ---- canali ----
ORG = "query { account { organizations { id } } }"
CANALI = """query($org: OrganizationId!) { channels(input: {organizationId: $org}) { id name displayName service isDisconnected isLocked isQueuePaused
  metadata { ... on TiktokMetadata { defaultToReminders } } } }"""
if IG:                                                   # il tipo serve: un profilo personale accetta solo la notifica
    CANALI = CANALI.replace("service isDisconnected", "service type isDisconnected").replace("TiktokMetadata", "InstagramMetadata")


def voci(x):
    return [y for y in x if isinstance(y, dict)] if isinstance(x, list) else []


def buono(x):
    return isinstance(x, str) and bool(ID.fullmatch(x))


def conti():
    return [x["id"] for x in voci(oggetto_di(chiama("account", ORG)).get("organizations")) if buono(x.get("id"))]


def canali(org=None):
    r = []
    for o in [org] if org else conti()[:5]:
        for c in voci(chiama("channels", CANALI, org=o)):
            if c.get("service") == RETE and buono(c.get("id")):
                r.append({"id": c["id"], "org": o, "nome": pulito(c.get("displayName") or c.get("name"), 60) or f"{NOME}", "scollegato": c.get("isDisconnected") is not False,
                          "bloccato": c.get("isLocked") is not False, "fermo": c.get("isQueuePaused") is not False, "personale": c.get("type") == "profile",
                          "notifica": oggetto_di(c.get("metadata")).get("defaultToReminders") is not False})      # se non lo dice, si tratta come un no
    return r


def oggetto_di(x):
    return x if isinstance(x, dict) else {}


def intoppo(c):
    """Perche' su questo canale non si puo' mandare; None se si puo'."""
    if c["scollegato"]:
        return f"il canale {NOME} «{c['nome']}» e' scollegato da Buffer: va ricollegato dal sito di Buffer, in Channels"
    if c["bloccato"]:
        return f"Buffer ha bloccato il canale {NOME} «{c['nome']}»: di solito sono troppi canali per il piano gratuito"
    if c["fermo"]:
        return f"la coda di «{c['nome']}» e' in pausa: va riaccesa dal sito di Buffer"
    if c.get("personale"):
        return f"«{c['nome']}» e' un profilo personale: Buffer lo manda solo con una notifica sul telefono. Su Instagram passare a un account professionale (creator o aziendale), poi ricollegarlo in Buffer"
    if c["notifica"]:
        return (f"«{c['nome']}» in Buffer e' impostato per pubblicare con una notifica sul telefono. Sul sito di Buffer: impostazioni del canale, General, "
                "spegnere «Enable Notifications by default»")
    return None


PERSO = f"il canale {NOME} scelto non c'e' piu' in Buffer: sceglierne un altro in Collegamenti"
NESSUNO = f"in Buffer non c'e' nessun canale {NOME}: va collegato dal sito di Buffer, in Channels"


def ricorda_scelta(c):
    chiavi._scrivi(SCELTO, json.dumps({k: c[k] for k in ("id", "org", "nome")}, ensure_ascii=False))


def scelta():
    try:
        d = json.loads(SCELTO.read_text("utf-8"))
        return d if buono(d["id"]) and buono(d["org"]) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def canale(atteso=None):
    """Quello scelto, riletto adesso da Buffer. Senza scelta: l'unico che c'e'. `atteso`: quello che ha visto chi ha confermato; se non e' piu' lui, no."""
    s = scelta()
    try:
        tutti = canali(s and s["org"])
    except Rifiuto as e:                                 # chiave di un altro conto: l'organizzazione di prima non si vede piu'
        if not s or not isinstance(e, (Sparito, Negato)):
            raise
        tutti = canali()
    if not tutti:
        raise Rifiuto(NESSUNO)
    c = next((x for x in tutti if s and x["id"] == s["id"]), None)
    if not c and s:
        raise Rifiuto(PERSO)
    if not c and len(tutti) > 1:
        raise Rifiuto(f"in Buffer ci sono piu' canali {NOME}: prima va scelto quale usare, in Collegamenti")
    c = c or tutti[0]
    if atteso and c["id"] != atteso:
        raise Rifiuto(f"il canale {NOME} non e' piu' quello della conferma: adesso sarebbe «{c['nome']}». In Collegamenti premere «Prova», guardare il canale, poi confermare di nuovo")
    if x := intoppo(c):
        raise Rifiuto(x)
    s or ricorda_scelta(c)
    return c


def prova(k=None):
    """Sola lettura: la chiave va, e quale canale si userebbe."""
    if k:
        _chiave[:] = [k]
    tutti = canali()
    if not tutti:
        raise Rifiuto("la chiave va bene, ma " + NESSUNO)
    s = scelta()
    c = next((x for x in tutti if s and x["id"] == s["id"]), tutti[0] if len(tutti) == 1 and not s else None)
    if s and not c:
        raise Rifiuto(f"la chiave va bene, ma {PERSO}")
    if not c:
        return f"Chiave riconosciuta. Canali {NOME}: " + ", ".join(f"«{x['nome']}»" for x in tutti) + ". Adesso va scelto quale usare. Nessun video mandato."
    if x := intoppo(c):
        raise Rifiuto("la chiave va bene, ma " + x)
    return f"Chiave riconosciuta. Canale {NOME}: «{c['nome']}». Nessun video mandato."


# ---- cosa si manda ----
def testo(d):
    try:
        return tiktok_testo.testo(d | {"rete": NOME})
    except tiktok_testo.Storto as e:
        raise Rifiuto(str(e)) from None


def blocchi(nome):
    """I blocchi di «Descrizioni» scelti per TikTok (di serie nessuno: li' i link non si aprono)."""
    try:
        cfg = descrizioni.leggi()
    except descrizioni.Storto as e:
        raise Rifiuto(str(e)) from None
    try:
        i = youtube.leggi(USCITE / nome / "caricato.json")["id"]
    except (youtube.Errore, OSError, ValueError, KeyError, TypeError):
        i = None
    return descrizioni.parti(cfg, RETE, (nome, i))


def copia(nome):
    """La copia preparata dal montatore, controllata. Il video qui non si apre mai: le misure le ha prese lui, e Buffer le ripete."""
    cartella(nome)
    out = USCITE / nome
    try:
        d = youtube.leggi(out / "tiktok_copia.json")
        if (not isinstance(d, dict) or d["file"] not in ("video.mp4", "tiktok.mp4") or not all(isinstance(d[k], str) for k in ("da", "sha", "titolo", "descrizione")) or not isinstance(d["tag"], list)
                or not all(isinstance(t, str) for t in d["tag"]) or not isinstance(d["lingua"], str | None) or not all(type(d[k]) in (int, float) for k in ("secondi", "larghezza", "altezza", "fps", "peso"))):
            raise ValueError
        if youtube.hash_di(out / "video.mp4") != d["da"]:
            raise Rifiuto(f"il video e' stato rimontato: va rifatta la copia per {NOME}")
    except FileNotFoundError:
        raise Rifiuto(f"manca la copia per {NOME}: prima va preparata") from None
    except (ValueError, KeyError, TypeError):
        raise Rifiuto(f"la copia per {NOME} non torna: va rifatta") from None
    if d["larghezza"] >= d["altezza"]:
        raise Rifiuto(f"su {NOME} vanno solo i video verticali: questo e' orizzontale o quadrato")
    if d["secondi"] > SECONDI[1] + .5:
        raise Rifiuto(f"troppo lungo per {NOME}: {d['secondi']:.0f} secondi, al massimo {SECONDI[1]}")
    if d["secondi"] < SECONDI[0]:
        raise Rifiuto(f"troppo corto per {NOME}: almeno {SECONDI[0]} secondi")
    if d["peso"] > PESO:
        raise Rifiuto(f"troppo pesante per {NOME}: al massimo {'300 MB' if IG else '1 GB'}")
    if d.get("video_codec") != "h264" or d.get("audio_codec") != "aac" or not 23 <= d["fps"] <= 60 or d["larghezza"] < 360:
        raise Rifiuto(f"formato del video non adatto a {NOME}: serve H.264 con audio AAC, da 23 a 60 fotogrammi al secondo, largo almeno 360 punti")
    return d


def istante(data):
    """La data chiesta, in secondi. Troppo vicina o troppo lontana: no, cosa farebbe Buffer non e' scritto da nessuna parte."""
    t = youtube.istante(data) if re.fullmatch(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", data) else None
    if t is None:
        raise Rifiuto("data non valida")
    if t < time.time() + 300:
        raise Rifiuto("data passata o troppo vicina: a Buffer servono almeno 5 minuti prima dell'uscita")
    if t > time.time() + 365 * 86400:
        raise Rifiuto("data troppo lontana: al massimo un anno")
    return t


# ---- caricamento ----
class Pezzo:
    """Un tratto del file, letto a blocchi: mai il video intero in memoria. Le percentuali le legge l'operaio per la barra."""
    def __init__(self, h, da, quanti, tutto, sha):
        self.h, self.resta, self.da, self.tutto, self.sha, self.detto = h, quanti, da, tutto, sha, None

    def read(self, n=-1):
        b = self.h.read(self.resta if n < 0 else min(n, self.resta))
        self.sha.update(b)
        self.resta, self.da = self.resta - len(b), self.da + len(b)
        if (p := self.da * 95 // self.tutto) != self.detto:
            self.detto = p
            print(f"{p}%", flush=True)
        return b


def carica(h, peso, org, sha):
    """L'asset pronto, se i byte mandati sono quelli controllati (`sha`). Rifarlo non fa danni: un file mai usato Buffer lo cancella dopo 7 giorni."""
    b64 = lambda x: base64.b64encode(x.encode()).decode()
    tus, tipo = {"Tus-Resumable": "1.0.0"}, {"Content-Type": "application/offset+octet-stream"}
    apre = tus | {"Upload-Length": str(peso), "Upload-Metadata": f"filename {b64('video.mp4')},organizationId {b64(org)}"}

    def bene(x, *attesi):
        st, t, b = x
        if st in attesi:
            return t, b
        raise Rifiuto({401: CHIAVE_NO, 403: PERMESSO_NO, 413: "per Buffer il video e' troppo pesante", 415: "Buffer non accetta questo formato di video",
                       422: "Buffer non riesce a leggere il video", 429: aspetta(t)}.get(st, f"Buffer non ha preso il video (HTTP {st}): riprovare fra poco"))
    try:
        # prima si apre, senza byte: un permesso che manca si vede subito, non come un invio interrotto
        t, b = bene(rete(CARICO, None, apre), 201)
        fatti, mandati = 0, hashlib.sha256()
        try:
            dove = urljoin(CARICO, t.get("Location") or "")
            nostro = urlsplit(dove)[:2] == urlsplit(CARICO)[:2] and dove != CARICO
        except ValueError:
            raise Rifiuto("Buffer da' un indirizzo che non si capisce per mandare il video: riprovare fra poco") from None
        if not nostro:
            raise Rifiuto("Buffer manda il video a un altro indirizzo: per sicurezza la chiave non ci va")
        while fatti < peso:
            n = min(PEZZO, peso - fatti)
            t, b = bene(rete(dove, Pezzo(h, fatti, n, peso, mandati), tus | tipo | {"Upload-Offset": str(fatti), "Content-Length": str(n)}, "PATCH", 300), 204 if fatti + n < peso else 200)
            fatti += n
    except Ignoto:
        raise Rifiuto(f"l'invio del file a Buffer si e' interrotto: riprovare. Su {NOME} non e' uscito niente") from None
    if mandati.hexdigest() != sha:                       # riscritto sul posto mentre partiva
        raise Rifiuto(f"la copia per {NOME} e' cambiata durante l'invio: va rifatta. Su {NOME} non e' uscito niente")
    a = oggetto(b)
    v = oggetto_di(a.get("video"))
    if not buono(a.get("id")) or a.get("type") != "video" or a.get("status") != "ready":
        raise Rifiuto("Buffer ha preso il file ma non lo da' per pronto: riprovare fra poco")
    if any(v.get(k) is not None and type(v[k]) not in (int, float) for k in ("width", "height", "durationMs")):
        raise Rifiuto(f"Buffer da' misure del video che non si capiscono: riprovare fra poco. Su {NOME} non e' uscito niente")
    if v.get("width") and v.get("height") and v["width"] >= v["height"] or v.get("durationMs") and not SECONDI[0] * 1000 <= v["durationMs"] <= SECONDI[1] * 1000 + 500:
        raise Rifiuto("Buffer vede un video orizzontale o di durata sbagliata: non si manda")
    return a["id"]


# ---- post ----
LINK = r"https://(?:www\.)?instagram\.com/[\w./?=&%-]{1,300}" if IG else r"https://(?:www\.|vm\.)?tiktok\.com/[\w@./?=&%-]{1,300}"
CAMPI = "id status schedulingType notificationStatus dueAt externalLink error { message }"
CREA = "mutation($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { " + CAMPI + " } } ... on MutationError { message } } }"
LEGGI = "query($id: PostId!) { post(input: {id: $id}) { " + CAMPI + " } }"
VIA = "mutation($id: PostId!) { deletePost(input: {id: $id}) { __typename ... on MutationError { message } } }"
CERCA = "query($i: PostsInput!, $dopo: String) { posts(first: 50, after: $dopo, input: $i) { edges { node { " + CAMPI + " assets { id } } } pageInfo { hasNextPage endCursor } } }"
LETTI = "query($i: PostsInput!, $dopo: String) { posts(first: 100, after: $dopo, input: $i) { edges { node { id metricsUpdatedAt metrics { type value unit } } } pageInfo { hasNextPage endCursor } } }"
LIMITE = "query($i: DailyPostingLimitsInput!) { dailyPostingLimits(input: $i) { channelId isAtLimit limit } }"


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def c_e_posto(c, t):
    for x in voci(chiama("dailyPostingLimits", LIMITE, i={"channelIds": [c["id"]], "date": iso(t or time.time())})):
        if x.get("channelId") == c["id"] and x.get("isAtLimit") is True:
            raise Rifiuto(f"limite di {NOME} raggiunto per quel giorno ({x.get('limit') if type(x.get('limit')) is int else 15} video): scegliere un altro giorno")


def crea(c, asset, parole, t, secondi):
    r = chiama("createPost", CREA, i={"channelId": c["id"], "text": parole, "schedulingType": "automatic", "mode": "customScheduled" if t else "shareNow", **({"dueAt": iso(t)} if t else {}),
                                      "assets": [{"video": {"id": asset, "metadata": {"thumbnailOffset": int(min(1500, secondi * 500))}}}], "metadata": {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}} if IG else {"tiktok": {"isAiGenerated": True}}})
    r = oggetto_di(r)
    p, come = oggetto_di(r.get("post")), r.get("__typename")
    if come == "PostActionSuccess" and buono(p.get("id")):
        return p
    if come == "LimitReachedError":
        raise Rifiuto(f"limite di Buffer raggiunto (piano gratuito: 10 video in attesa). Buffer dice: «{pulito(r.get('message'))}»")
    if come in ("InvalidInputError", "NotFoundError", "UnauthorizedError"):
        raise Rifiuto(f"Buffer non accetta il post: «{pulito(r.get('message'))}»")
    m = pulito(r.get("message"))                          # RestProxyError, UnexpectedError: il documento non dice se il post c'e' o no
    raise Ignoto("Buffer non dice se ha creato il post" + (f". Buffer dice: «{m}»" if m else ""))


def segna(v, p):
    """Lo stato del post com'e' da Buffer, dentro la voce del registro."""
    s, l = p.get("status"), p.get("externalLink")
    v.update(post=p["id"] if buono(p.get("id")) else v.get("post"), testo="", ora_stato=int(time.time()))
    if isinstance(l, str) and re.fullmatch(LINK, l):
        v["link"] = l
    if p.get("schedulingType") == "notification" or p.get("notificationStatus"):
        v.update(stato="errore", testo="Buffer l'ha messo come notifica sul telefono: non esce da solo. Va guardato sul sito di Buffer.")
    elif s == "sent":
        v["stato"] = "pubblicato"
    elif s == "error":
        v.update(stato="errore", testo="Non è uscito. Buffer dice: «" + (pulito(oggetto_di(p.get("error")).get("message")) or "nessun motivo") + "»")
    elif s in ("draft", "needs_approval"):
        v.update(stato="errore", testo="In Buffer è una bozza, o aspetta un'approvazione: non esce da solo.")
    elif s == "scheduled" and v.get("quando"):
        v["stato"] = "programmato"
        if 1.7e9 < (t := youtube.istante(p.get("dueAt")) or 0) < 4e9:      # spostato a mano dal sito di Buffer. Fuori dal 2023-2096 non e' una data vera
            v["quando"] = iso(t)
    elif s in ("scheduled", "sending"):
        v["stato"] = "in_corso"
    else:
        raise Ignoto("Buffer da' uno stato che non conosco")


def elimina(i):
    r = oggetto_di(chiama("deletePost", VIA, id=i))
    if r.get("__typename") != "DeletePostSuccess":
        raise Ignoto(f"Buffer non l'ha tolto: «{pulito(r.get('message'))}»")


def rileggi(v):
    return oggetto_di(chiama("post", LEGGI, id=v["post"]))


def guarda(v, come):
    """`come(v)`, ma «non c'e'» vale solo se la chiave di adesso vede il conto da cui era partito: potrebbe essere quella di un altro."""
    try:
        return come(v)
    except (Sparito, Negato):
        if v.get("org") in conti():
            raise
    raise Altrove("la chiave di Buffer di adesso non vede il conto da cui era partito questo video: rimettere quella di prima in Collegamenti, o guardare sul sito di Buffer con quel conto")


def cerca(v):
    """Il post nato da un invio dall'esito ignoto: si riconosce dal file, che ha un numero suo. None = letti tutti, non c'e'."""
    dopo = None
    for _ in range(5):
        r = oggetto_di(chiama("posts", CERCA, i={"organizationId": v["org"], "filter": {"channelIds": [v["id_canale"]], "createdAt": {"start": iso(v["ora"] - 3600)}},
                                                "sort": [{"field": "createdAt", "direction": "desc"}]}, dopo=dopo))
        if not isinstance(r.get("edges"), list) or not isinstance(r.get("pageInfo"), dict):
            break
        for p in (oggetto_di(e.get("node")) for e in voci(r["edges"])):
            if any(a.get("id") == v["asset"] for a in voci(p.get("assets"))):
                return p
        if r["pageInfo"].get("hasNextPage") is False:
            return None
        dopo = r["pageInfo"].get("endCursor")
    raise Ignoto("l'elenco dei post di Buffer non si legge fino in fondo")


# ---- registro ----
# Due blocchi: «tiktok_invio» per tutto l'invio di un video, uno per volta; «tiktok» intorno al registro e alle richieste corte.
# Mentre il file viaggia, che puo' durare molti minuti, il secondo si lascia: chi annulla un altro video non deve aspettare.
def stringi(h, attesa=0):
    limite = time.monotonic() + attesa
    while True:
        try:
            return fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if time.monotonic() >= limite:
                raise Rifiuto(f"un altro comando {NOME} e' in corso: aspettare che finisca") from None
        time.sleep(.2)


@contextlib.contextmanager
def blocco(attesa=0, nome=f"{RETE}.blocco"):
    with accoda(FATTI.with_name(nome)) as h:
        stringi(h, attesa)
        yield h


@contextlib.contextmanager
def libero(h):
    fcntl.flock(h, fcntl.LOCK_UN)
    try:
        yield
    finally:
        stringi(h, 120)


def leggi():
    try:
        f = youtube.leggi(FATTI)
    except FileNotFoundError:
        return {}
    except (ValueError, Errore):
        f = None
    if not isinstance(f, dict) or not all(isinstance(v, dict) and v.get("stato") in STATI and type(v.get("ora")) is int and all(
            buono(v.get(k)) for k in {"invio": ("asset", "org", "id_canale"), "programmato": ("post",), "in_corso": ("post",)}.get(v["stato"], ())) for v in f.values()):
        raise Rifiuto(f"{FATTI} e' rovinato: ripararlo a mano. Non cancellarlo: ricorda i video gia' usciti")
    return f


def salva(f):
    """Sul disco davvero, non solo nella memoria del sistema: deve reggere anche se manca la corrente subito dopo."""
    youtube.scrivi(FATTI, json.dumps(f, ensure_ascii=False))
    with open(FATTI, "rb") as h:
        os.fsync(h.fileno())


def metti(nome, v):
    """Una voce sola, sul registro com'e' adesso: mentre il file viaggiava un altro comando puo' averne cambiate altre."""
    f = leggi()
    f.pop(nome, None)
    salva(f | ({nome: v} if v else {}))


DETTO = {"programmato": "PROGRAMMATO", "in_corso": "IN CORSO: Buffer lo sta mandando", "pubblicato": "PUBBLICATO", "errore": "NON USCITO", "annullato": "ANNULLATO", "invio": "ESITO IGNOTO"}


def dillo(nome, v):
    print(f"{DETTO[v['stato']]}: {nome} {v.get('quando') or ''} {v.get('link') or ''} {v.get('testo') or ''}".strip(), flush=True)


def segno(nome):
    """Il numero scritto nella cartella del progetto; None se non c'e'. Rovinato: un numero che non torna con niente."""
    try:
        return str(youtube.leggi(USCITE / nome / SEGNO)["giro"])
    except FileNotFoundError:
        return None
    except (Errore, OSError, ValueError, KeyError, TypeError):
        return "?"


def via_segno(nome):
    with contextlib.suppress(OSError):
        (USCITE / nome / SEGNO).unlink()


def altro_video(nome, v):
    """La voce e' di un progetto eliminato, e questo ha solo lo stesso nome: il segno non c'e' piu' e il video e' un altro."""
    if not v.get("giro") or not v.get("da") or segno(nome) is not None:
        return False
    try:
        return youtube.hash_di(USCITE / nome / "video.mp4") != v["da"]
    except (Errore, OSError):
        return False


def pubblica(nome, data, guardato, h_, atteso=None):
    """`h_`: il blocco del registro, che si lascia mentre il file viaggia e nelle attese."""
    cartella(nome)
    prima = leggi().get(nome)
    if prima and prima["stato"] in ("programmato", "in_corso", "pubblicato", "errore") and altro_video(nome, prima):
        if prima["stato"] in ("programmato", "in_corso"):
            raise Rifiuto(f"un video di prima con questo stesso nome sta ancora andando su {NOME}: aspettare che finisca, o annullarlo se e' in coda")
        prima = None
    s = prima["stato"] if prima else None
    if s == "invio":
        raise Rifiuto(f"l'ultimo invio di {nome} ha l'esito ignoto: non si rimanda. Guardare {NOME} e Buffer; «stati» lo cerca da solo")
    if s in ("programmato", "in_corso", "pubblicato"):
        raise Rifiuto(f"gia' {'programmato' if s == 'programmato' else 'mandato'} su {NOME}")
    storto = s == "errore" or s == "carico" and prima.get("storto") is True      # rifatto dopo un errore, e fermato a meta'
    if storto and not guardato:
        raise Rifiuto(f"l'ultima volta non e' andata bene: controllare che su {NOME} non ci sia, poi ripetere confermando")
    if (x := segno(nome)) is not None and x != (prima or {}).get("giro"):
        raise Rifiuto(f"la cartella del progetto dice che e' gia' stato mandato su {NOME}, ma nel registro non c'e'. Guardare su {NOME}: solo se non c'e', cancellare uscite/{nome}/{SEGNO} e riprovare")
    d = copia(nome)
    parole, t = testo(d | {"blocchi": blocchi(nome)}), None if data is None else istante(data)
    try:
        c = canale(atteso)
        c_e_posto(c, t)
    except Ignoto as e:
        raise Rifiuto(f"{e}. Non e' partito niente: riprovare fra poco") from None

    def indietro():
        """Rifiuto certo: come se non si fosse provato."""
        metti(nome, prima if s != "carico" or storto else None)      # chi era storto lo resta: la conferma serve ancora
        storto or via_segno(nome)
    with youtube.sicuro(USCITE / nome / d["file"]) as h:      # si apre una volta sola, e si manda proprio quello controllato
        sha, peso = hashlib.sha256(), 0
        while b := h.read(1 << 20):
            sha.update(b); peso += len(b)
        if sha.hexdigest() != d["sha"]:
            raise Rifiuto(f"la copia per {NOME} e' cambiata: va rifatta")
        h.seek(0)
        v = {"stato": "carico", "ora": int(time.time()), "quando": iso(t) if t else None, "canale": c["nome"], "id_canale": c["id"], "org": c["org"], "storto": storto, "testo": "", "link": "",
                       "giro": (prima or {}).get("giro") or os.urandom(8).hex(), "da": d["da"]}
        metti(nome, v)
        try:
            with libero(h_):
                v["asset"] = carica(h, peso, c["org"], d["sha"])
            if t and t < time.time() + 60:
                raise Rifiuto("durante l'invio del file l'ora scelta e' passata: sceglierne un'altra")
            youtube.scrivi(USCITE / nome / SEGNO, json.dumps({"giro": v["giro"]}))
        except Exception:                                # anche un guasto non previsto: qui di pubblico non c'e' ancora niente
            indietro()
            raise
    v.update(stato="invio", ora=int(time.time()))        # PRIMA della richiesta: da qui in poi, senza una risposta, non si rimanda
    metti(nome, v)
    try:
        p = crea(c, v["asset"], parole, t, d["secondi"])
    except Rifiuto:
        indietro()
        raise
    except Ignoto as e:
        v["motivo"] = str(e)
        v["testo"] = f"Non si sa se uscirà: {e}."
        metti(nome, v)
        raise Ignoto(f"{e}: non si sa se il video uscira'. Prima di riprovare guardare {NOME} e Buffer") from None
    v["post"] = p["id"]
    segna(v, p)
    if v["stato"] == "errore" and p.get("status") != "error":      # notifica o bozza: non uscirebbe mai da solo, si toglie
        try:
            elimina(p["id"])
            v["testo"] += " L'ho tolto da Buffer."
        except Errore:
            v["testo"] += " Non sono riuscito a toglierlo: va tolto a mano dal sito di Buffer."
    metti(nome, v)
    for n in GIRI if v["stato"] == "in_corso" else ():
        with libero(h_):
            dormi(n)
        try:
            segna(v, rileggi(v))
        except Errore:                                   # e' partito: com'e' finita lo dira' «stati»
            continue
        metti(nome, v)
        if v["stato"] != "in_corso":
            break
    dillo(nome, v)
    if v["stato"] == "errore":
        raise Rifiuto(v["testo"])


def stati():
    """Solo chi e' ancora in ballo, e solo quando e' ora: le attese si allungano da sole."""
    f, ora, fatte = leggi(), int(time.time()), 0
    for nome, v in f.items():
        if v["stato"] not in ("invio", "programmato", "in_corso") or fatte == 10 or ora < v.get("dopo", v["ora"] + 60) or (
                v["stato"] == "programmato" and ora < (youtube.istante(v.get("quando")) or 0) + 60):
            continue
        fatte += 1
        n = v.get("giri", 0)
        v.update(giri=n + 1, dopo=ora + ATTESE[min(n, len(ATTESE) - 1)])
        try:
            p = guarda(v, cerca if v["stato"] == "invio" else rileggi)
            if p:
                segna(v, p)
                if v["stato"] == "in_corso" and n >= len(ATTESE):
                    v["testo"] = f"Buffer non dice ancora com'è finita: guarda su {NOME}."
            else:
                v["testo"] = f"In Buffer non si trova. Guarda su {NOME}: se non c'è si può sbloccare." + (f" Quando è partito: {v['motivo']}." if v.get("motivo") else "")
        except Altrove as e:
            v["testo"] = f"Non si sa com'è finita: {e}."
            if v["stato"] != "invio" and n >= len(ATTESE):      # non si aspetta per sempre: poi si rifa' solo dopo aver guardato
                v["stato"] = "errore"
        except Sparito as e:
            if v["stato"] == "invio":                    # non si e' potuto cercare: resta com'e'
                print(f"ATTENZIONE: {nome}: {e}")
            else:
                v.update(stato="errore", testo=f"In Buffer non c'è più. Guarda su {NOME} se era già uscito.")
        except Ignoto as e:
            print(f"ATTENZIONE: {nome}: {e}")
        except Rifiuto:                                  # chiave o limite: vale per tutti
            salva(f)
            raise
        salva(f)
        dillo(nome, v)


def annulla(nome):
    f = leggi()
    v = f.get(nome)
    perso = bool(v) and v["stato"] == "invio" and bool(v.get("quando"))      # programmato, ma la risposta non si e' mai vista: prima si cerca
    if not v or v["stato"] != "programmato" and not perso:
        raise Rifiuto(f"questo video non e' in coda per {NOME}: niente da annullare")
    try:
        p = guarda(v, cerca if perso else rileggi)
        if not p:
            if time.time() < v["ora"] + 600:
                raise Rifiuto("in Buffer non si trova ancora: puo' metterci qualche minuto a mostrarlo")
            if (youtube.istante(v["quando"]) or 0) < time.time() + 60:
                raise Rifiuto(f"in Buffer non si trova, e l'ora scelta e' arrivata: guardare su {NOME}")
            v.update(stato="annullato", testo=f"In Buffer non c'era: su {NOME} non esce.")
            salva(f)
            via_segno(nome)
            return dillo(nome, v)
        segna(v, p)
        salva(f)
        if v["stato"] == "errore" and p.get("status") in ("draft", "needs_approval", "error", "scheduled"):     # non esce da solo: si toglie lo stesso
            try:
                elimina(v["post"])
            except Errore:
                raise Rifiuto(v["testo"] + " Non sono riuscito a toglierlo: va tolto a mano dal sito di Buffer.") from None
        elif v["stato"] != "programmato" or (youtube.istante(v["quando"]) or 0) < time.time() + 60:
            raise Rifiuto(f"troppo tardi: sta uscendo, o e' gia' uscito. Si toglie dal sito di {NOME}")
        else:
            elimina(v["post"])
    except Sparito:                                      # tolto a mano dal sito di Buffer. Se l'ora era passata, forse dopo essere uscito
        if perso:                                        # non si e' potuto cercare: non vuol dire che non c'e'
            raise Ignoto("Buffer non fa cercare fra i post: non si sa se e' in coda. Si puo' ripetere senza danni") from None
        if (youtube.istante(v["quando"]) or 0) < time.time():
            v.update(stato="errore", testo=f"In Buffer non c'è più. Guarda su {NOME} se era già uscito.")
            salva(f)
            raise Rifiuto(v["testo"]) from None
    except Ignoto:
        raise Ignoto("Buffer non ha confermato: non si sa se e' stato tolto dalla coda. Si puo' ripetere senza danni") from None
    v.update(stato="annullato", testo="Tolto dalla coda prima di uscire.")
    salva(f)
    via_segno(nome)
    dillo(nome, v)


def sblocca(nome, come):
    f = leggi()
    v = f.get(nome)
    if not v or v["stato"] != "invio":
        raise Rifiuto(f"{nome} non e' in sospeso: niente da sbloccare")
    if come == "presente":
        if (youtube.istante(v.get("quando")) or 0) <= time.time():
            v.update(stato="pubblicato", testo="Segnato a mano.")
        elif p := guarda(v, cerca):                      # prima dell'ora non puo' essere uscito: e' in coda, e resta annullabile
            segna(v, p)
        else:
            raise Rifiuto(f"l'ora scelta non e' ancora arrivata e in Buffer non si trova: su {NOME} non puo' essere gia' uscito. Riprovare fra qualche minuto")
    elif time.time() < v["ora"] + 600:
        raise Rifiuto("e' troppo presto: Buffer puo' metterci qualche minuto a mostrarlo. Riprovare dopo 10 minuti dall'invio")
    elif p := guarda(v, cerca):
        segna(v, p)
    else:
        del f[nome]
    salva(f)
    nome in f or via_segno(nome)
    dillo(nome, f[nome]) if nome in f else print("sbloccato: si puo' mandare di nuovo")


def usciti(f):
    """{post: (progetto, voce, quando e' uscito)} dei video mandati da qui di cui Buffer puo' ancora dare i numeri."""
    r, limite = {}, time.time() - GIORNI_NUMERI * 86400
    for nome, v in f.items():
        quando = int(youtube.istante(v.get("quando")) or v["ora"])
        if v["stato"] == "pubblicato" and buono(v.get("post")) and buono(v.get("org")) and quando >= limite:
            r[v["post"]] = (nome, v, quando)
    return r


def chiedi_numeri(miei):
    """{post: nodo di Buffer}: i post usciti di ogni conto, cento per volta, finche' non si sono visti tutti i miei."""
    r = {}
    for org in sorted({v["org"] for _, v, _ in miei.values()}):
        attesi = {p for p, (_, v, _) in miei.items() if v["org"] == org}
        inizio, dopo = min(miei[p][1]["ora"] for p in attesi) - 3600, None
        for _ in range(5):
            x = oggetto_di(chiama("posts", LETTI, i={"organizationId": org, "filter": {"status": ["sent"], "createdAt": {"start": iso(inizio)}},
                                                    "sort": [{"field": "createdAt", "direction": "desc"}]}, dopo=dopo))
            if not isinstance(x.get("edges"), list) or not isinstance(x.get("pageInfo"), dict):
                raise Ignoto("l'elenco dei post di Buffer non si legge")
            for p in (oggetto_di(e.get("node")) for e in voci(x["edges"])):
                if p.get("id") in attesi:
                    attesi.discard(p["id"])
                    r[p["id"]] = p
            if not attesi or x["pageInfo"].get("hasNextPage") is not True:
                break
            dopo = x["pageInfo"].get("endCursor")
    return r


def numeri():
    """Uno zero che arriva dopo un numero non lo cancella: sono conteggi che non scendono, e per Buffer 0 e' anche «la rete non l'ha dato»."""
    miei = usciti(leggi())
    if not miei:
        return print(f"nessun video mandato da qui e uscito negli ultimi {GIORNI_NUMERI} giorni: niente da leggere")
    try:
        d = youtube.leggi(NUMERI)
    except (OSError, ValueError, Errore):
        d = None
    if d is None and NUMERI.exists():                    # rovinato: non si riscrive sopra a numeri che Buffer non ridarebbe
        raise Rifiuto(f"{NUMERI} e' rovinato: va riparato o spostato a mano")
    d = d if isinstance(d, dict) else {}
    video = d.get("video") if isinstance(d.get("video"), dict) else {}
    adesso = int(time.time())
    salva_numeri = lambda guasto, letto: youtube.scrivi(NUMERI, json.dumps({"provato": adesso, "letto": letto, "guasto": guasto, "video": video}, ensure_ascii=False))
    try:
        try:
            chiave()
        except Rifiuto as e:
            raise ChiaveNo(str(e)) from None
        nuovi = chiedi_numeri(miei)
    except (Rifiuto, Ignoto) as e:
        salva_numeri(next((g for c, g in ((ChiaveNo, "chiave"), (Negato, "permesso"), (Troppe, "troppe"), (Lontano, "rete"), (Ignoto, "rete")) if isinstance(e, c)), "richiesta"), d.get("letto"))
        raise
    con = 0
    for post, (nome, v, quando) in miei.items():
        x = video.get(post) if isinstance(video.get(post), dict) else {}
        x |= {"nome": nome, "quando": quando, "link": v.get("link") or ""}
        p = nuovi.get(post, {})
        m = x.get("m") if isinstance(x.get("m"), dict) else {}
        for y in voci(p.get("metrics")):
            k, n = y.get("type"), y.get("value")
            if k in MISURE and type(n) in (int, float) and 0 <= n < 1e12 and (n or not m.get(k)):
                m[k] = n
        if t := youtube.istante(p.get("metricsUpdatedAt")):
            x["aggiornati"] = int(t)
        video[post] = x | {"m": m}
        con += bool(m)
    salva_numeri("", adesso)
    print(f"numeri di {NOME} letti: {con} video su {len(miei)} ne hanno")


def main(a):
    opzioni, a = {x for x in a if x.startswith("--")}, [x for x in a if not x.startswith("--")]
    data = [x[7:] for x in opzioni if x.startswith("--data=")]
    su = [x[9:] for x in opzioni if x.startswith("--canale=")]
    altre = {x for x in opzioni if not x.startswith(("--data=", "--canale="))}
    if a == ["prova"] and not opzioni:
        print(prova())
    elif a == ["canali"] and not opzioni:
        s, tutti = scelta(), canali()
        r = [{"id": c["id"], "nome": c["nome"], "scelto": bool(s and s["id"] == c["id"]), "intoppo": intoppo(c)} for c in tutti]
        if s and not any(x["scelto"] for x in r):        # si vede ancora, col motivo: se no la pagina mostrerebbe un altro canale come quello buono
            r.append({"id": s["id"], "nome": pulito(s.get("nome"), 60) or f"{NOME}", "scelto": True, "intoppo": "non c'e' piu' in Buffer: scegline un altro"})
        print(json.dumps(r))
    elif len(a) == 2 and a[0] == "scegli" and not opzioni:
        c = next((x for x in canali() if x["id"] == a[1]), None)
        if not c:
            raise Rifiuto(f"questo canale non c'e' fra quelli {NOME} di Buffer")
        ricorda_scelta(c)
        print(f"canale scelto: «{c['nome']}»" + (f". ATTENZIONE: {x}" if (x := intoppo(c)) else ""))
    elif len(a) == 2 and a[0] == "controlla" and not opzioni:
        d = copia(a[1])
        print(json.dumps({"testo": testo(d | {"blocchi": blocchi(a[1])}), "secondi": d["secondi"], "file": d["file"], "tolte": d.get("tolte") or []}))
    elif len(a) == 2 and a[0] == "pubblica" and "--si" in altre and altre <= {"--si", "--guardato"} and len(data) <= 1 and len(su) <= 1 and all(map(buono, su)):
        with blocco(nome=f"{RETE}_invio.blocco"), blocco(10) as h:
            pubblica(a[1], data[0] if data else None, "--guardato" in altre, h, su[0] if su else None)
    elif a == ["stati"] and not opzioni:
        with blocco():
            stati()
    elif a == ["numeri"] and not opzioni:
        numeri()
    elif len(a) == 2 and a[0] == "annulla" and opzioni == {"--si"}:
        with blocco(100):
            annulla(a[1])
    elif len(a) == 3 and a[0] == "sblocca" and a[2] in ("assente", "presente") and opzioni == {"--si"}:
        with blocco(100):
            sblocca(a[1], a[2])
    else:
        sys.exit(__doc__)


def esegui(argomenti):
    try:
        main(argomenti)
    except Ignoto as e:
        sys.exit(f"ERRORE: esito ignoto: {e}")
    except (Errore, chiavi.Errore) as e:
        sys.exit(f"ERRORE: {e}")
    except Exception as e:                               # mai il messaggio: puo' contenere pezzi della richiesta
        sys.exit(f"ERRORE: {type(e).__name__}")


if __name__ == "__main__":
    esegui(sys.argv[1:])
