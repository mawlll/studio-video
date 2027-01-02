"""Pubblica sul canale Telegram i video gia' PUBBLICI su YouTube. Token: quello messo in Collegamenti, se no segreti/telegram.env.
tg.py canali (i canali dove il bot e' amministratore, col loro numero: serve per TG_CANALE)
tg.py prova | benvenuto --si | anteprima <idvideo> | pubblica <idvideo> --si | aggiorna <idvideo> --si | togli <idvideo> --si
invio dall'esito ignoto, dopo aver guardato il canale: tg.py sblocca <idvideo|benvenuto> assente|<numero del messaggio> --si"""
import contextlib, fcntl, json, os, re, sys, time, urllib.error, urllib.request
from pathlib import Path
import descrizioni, chiavi, youtube
from progetto import Errore, accoda

CANALE = os.environ.get("TG_CANALE", "").strip()
BASE = os.environ.get("TG_BASE", "https://api.telegram.org")
SEGRETO = Path(os.environ.get("TG_FILE", "/segreti/telegram.env"))
FATTI = Path(os.environ.get("TG_FATTI", "/uscite/telegram_fatti.json"))


class Rifiuto(SystemExit):
    """Telegram ha detto no (4xx): di sicuro non e' uscito niente."""


@contextlib.contextmanager
def blocco():
    """Un comando per volta, anche fra container. File a parte: quello dei fatti viene sostituito a ogni scrittura."""
    with accoda(FATTI.with_name("telegram.blocco")) as h:
        try:
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("un altro comando Telegram e' in corso: aspettare che finisca")
        yield


def leggi():
    """{chiave: numero del messaggio, oppure None = invio partito, esito ignoto}"""
    try:
        f = youtube.leggi(FATTI)
    except FileNotFoundError:
        return {}
    except (ValueError, Errore):          # rotto, o al suo posto c'e' un collegamento
        f = None
    if not isinstance(f, dict):
        sys.exit(f"{FATTI} e' rovinato: ripararlo a mano guardando il canale. Non cancellarlo: ricorda i post gia' usciti")
    return f


def salva(f):
    youtube.scrivi(FATTI, json.dumps(f))


def numero(f, chiave):
    if f[chiave] is None:
        sys.exit(f"invio di {chiave} dall'esito ignoto: guardare il canale, poi «sblocca {chiave} assente --si» se il post non c'e', "
                 f"«sblocca {chiave} <numero del messaggio> --si» se c'e'")
    return f[chiave]


def invia(f, chiave, foto=None, **dati):
    """Il segno si scrive PRIMA dell'invio e si toglie solo se il rifiuto e' certo."""
    token()                                 # se manca, nessun segno appeso
    f[chiave] = None
    salva(f)
    try:
        r = manda_foto(foto, dati)
    except Rifiuto:
        del f[chiave]
        salva(f)
        raise
    f[chiave] = r["message_id"]
    print("pubblicato, messaggio", f[chiave], flush=True)
    salva(f)


def canale():
    if not chiavi.canale()[1]:
        sys.exit("manca TG_CANALE in .env: il canale dove stanno i post, @nome o il suo numero" if not CANALE else "TG_CANALE in .env e' scritto male: serve @nome del canale, o il suo numero")


def token():
    """L'ultimo messo dalla pagina Collegamenti; se non c'e', o l'archivio non si apre, telegram.env come prima."""
    guasto = None
    try:
        v = max((x for x in chiavi.elenco() if x["servizio"] == "telegram" and x["origine"] == "pagina"), key=lambda x: x["creata"] or 0, default=None)
        if v:
            return chiavi.valore(v["id"])
    except (chiavi.Errore, OSError) as e:
        guasto = str(e) if isinstance(e, chiavi.Errore) else type(e).__name__
    for r in SEGRETO.read_text("utf-8-sig").splitlines() if SEGRETO.is_file() else []:
        k, _, v = r.partition("=")
        if k.strip() == "TELEGRAM_TOKEN" and v.strip():
            guasto and print(f"ATTENZIONE: bot di Collegamenti non usato ({guasto}): vale quello di telegram.env")
            return v.strip().strip('"')
    sys.exit(f"ERRORE: bot di Collegamenti non usabile: {guasto}" if guasto else "manca TELEGRAM_TOKEN in segreti/telegram.env, o un bot nella pagina Collegamenti")


def manda_foto(foto, dati):
    """Telegram a volte non riesce a scaricare la copertina da YouTube («failed to get HTTP URL content»): e' un rifiuto certo, non e' partito niente, e la copertina si manda come file."""
    try:
        return chiama("sendPhoto", foto, **dati)
    except Rifiuto as e:
        url = dati.get("photo") or ""
        if foto or "HTTP URL" not in str(e) or not (b := copertina(url)):
            raise
    return chiama("sendPhoto", b, **{k: v for k, v in dati.items() if k != "photo"})


def copertina(url):
    """I byte della copertina, solo dai server delle immagini di YouTube e fino a 10 MB (il tetto di Telegram). None = non si puo'."""
    if not re.fullmatch(r"https://i\d?\.ytimg\.com/[\w./?=&%-]+", url):
        return None
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            b = r.read(10_000_001)
    except Exception:
        return None
    return b if b and len(b) <= 10_000_000 else None


def chiama(metodo, _foto=None, **dati):
    # l'indirizzo contiene il token: nessun errore di rete viene mostrato per intero
    if _foto:
        lim = "----" + os.urandom(12).hex()
        corpo = b"".join(f'--{lim}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v if isinstance(v, str) else json.dumps(v)}\r\n'.encode() for k, v in dati.items())
        corpo += f'--{lim}\r\nContent-Disposition: form-data; name="photo"; filename="foto.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + _foto + f"\r\n--{lim}--\r\n".encode()
        tipo = f"multipart/form-data; boundary={lim}"
    else:
        corpo, tipo = json.dumps(dati).encode(), "application/json"
    q = urllib.request.Request(f"{BASE}/bot{token()}/{metodo}", corpo, {"Content-Type": tipo})
    try:
        with urllib.request.urlopen(q, timeout=30) as r:
            return json.load(r)["result"]
    except urllib.error.HTTPError as e:
        try:
            d = json.load(e).get("description", "")
        except Exception:
            d = ""
        if 400 <= e.code < 500:
            raise Rifiuto(f"Telegram rifiuta {metodo}: {e.code} {d}")
        sys.exit(f"Telegram in errore su {metodo}: {e.code} {d} (prima di riprovare guardare il canale)")
    except Exception as e:
        sys.exit(f"Telegram non risponde a {metodo}: {type(e).__name__} (prima di riprovare guardare il canale)")


def bottoni(v):
    """Un bottone per riga: il video e, se la descrizione porta a una playlist, anche quella."""
    righe = [[{"text": "Guarda su YouTube", "url": f"https://youtu.be/{v['id']}"}]]
    playlist = re.search(r"https://www\.youtube\.com/playlist\?list=[A-Za-z0-9_-]+", v["snippet"]["description"])
    if playlist:
        righe.append([{"text": "Guarda la playlist", "url": playlist.group()}])
    return {"inline_keyboard": righe}


def taglia(t, n):
    """Telegram conta in unita' UTF-16: un'emoji ne vale due."""
    return t.encode("utf-16-le")[:2 * n].decode("utf-16-le", "ignore")


def messaggio(v):
    s = v["snippet"]
    # l'estratto, gli hashtag e il bottone dell'album vengono dalla descrizione senza i blocchi di YouTube; in coda vanno quelli scelti per Telegram
    try:
        cfg = descrizioni.leggi()
        chiavi = (v["id"], youtube.di_chi(v["id"]))
        m = descrizioni.messe(youtube.USCITE, v["id"], cfg)
        base = descrizioni.togli(s["description"], descrizioni.noti(cfg, m, "youtube", chiavi))
        testo = descrizioni.post_telegram(s["title"], base, *descrizioni.parti(cfg, "telegram", chiavi))
    except descrizioni.Storto as e:
        raise youtube.Errore(str(e)) from None
    v = v | {"snippet": s | {"description": base}}
    foto = max(s["thumbnails"].values(), key=lambda t: t["width"])["url"]
    return {"chat_id": CANALE, "photo": foto, "caption": testo,
            "reply_markup": bottoni(v)}


# testo e immagine del messaggio di benvenuto: li mette chi ha il canale. Senza, niente benvenuto
BENVENUTO = Path(os.environ.get("TG_BENVENUTO", "/progetti/canale/telegram_benvenuto.txt"))


def benvenuto():
    f = leggi()
    if "benvenuto" not in f:
        foto, c = BENVENUTO.with_suffix(".jpg"), youtube.SEGRETI / "canale.json"
        testo = BENVENUTO.read_text("utf-8-sig").strip() if BENVENUTO.is_file() else ""
        if not testo or not foto.is_file():
            sys.exit(f"manca il benvenuto: testo in {BENVENUTO}, immagine in {foto}. Niente inviato")
        if len(testo.encode("utf-16-le")) // 2 > 1024:
            sys.exit(f"{BENVENUTO}: troppo lungo, Telegram accetta 1024 caratteri. Niente inviato")
        i = json.loads(c.read_text("utf-8"))["id"] if c.is_file() else ""
        invia(f, "benvenuto", foto.read_bytes(), chat_id=CANALE, caption=testo, **({"reply_markup": {"inline_keyboard": [
            [{"text": "Apri il canale YouTube", "url": f"https://www.youtube.com/channel/{i}?sub_confirmation=1"}]]}} if re.fullmatch(r"UC[A-Za-z0-9_-]{22}", i) else {}))
    chiama("pinChatMessage", chat_id=CANALE, message_id=numero(f, "benvenuto"), disable_notification=True)
    c = chiama("getChat", chat_id=CANALE)
    print("fissato", c.get("pinned_message", {}).get("message_id") == f["benvenuto"])


def video(i):
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", i):
        sys.exit("id del video non valido: sono gli 11 caratteri dopo youtu.be/")
    x = youtube.servizio().videos().list(part="snippet,status", id=i).execute()["items"]
    if not x or x[0]["status"]["privacyStatus"] != "public":
        sys.exit("il video non e' pubblico su YouTube: niente post")
    c = youtube.SEGRETI / "canale.json"
    if not c.is_file() or json.loads(c.read_text("utf-8"))["id"] != x[0]["snippet"].get("channelId"):
        sys.exit("il video non e' del canale collegato: niente post")
    return x[0]


def ricorda(i, n, come):
    """Storia dei post tolti, in un file a parte: telegram_fatti.json resta com'e' per chi lo legge."""
    try:
        with accoda(FATTI.with_name("telegram_tolti.jsonl")) as h:
            h.write(json.dumps({"video": i, "messaggio": n, "ora": int(time.time()), "come": come}) + "\n")
    except OSError:
        print("ATTENZIONE: post tolto, ma la storia non si scrive", flush=True)


def togli(i):
    """Il numero si dimentica solo quando il post di sicuro non c'e' piu'. Rifarlo non fa danni, quindi nessun segno prima.
    Regole (core.telegram.org/bots/api#deletemessage): fino a 48 ore dall'invio; il bot deve essere amministratore del canale e poter pubblicare o eliminare."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", i):         # «benvenuto» compreso
        sys.exit("id del video non valido: sono gli 11 caratteri dopo youtu.be/")
    f = leggi()
    if i not in f:
        sys.exit("questo video non ha un post su Telegram")
    n = numero(f, i)
    if type(n) is not int or n < 1 or any(x == n for k, x in f.items() if k != i):
        sys.exit(f"{FATTI} e' rovinato: il numero del post non e' solo di questo video. Non si toglie niente")
    come = "tolto"
    token()                                 # se manca si dice quello, non «esito ignoto»
    try:
        if chiama("deleteMessage", chat_id=CANALE, message_id=n) is not True:
            sys.exit("risposta strana")
    except Rifiuto as e:
        if "message to delete not found" not in str(e).lower():
            raise
        come = "non c'era gia' piu'"
    except SystemExit:
        sys.exit("Telegram non ha confermato: non si sa se il post e' stato tolto. Si puo' rifare senza danni")
    ricorda(i, n, come)
    del f[i]
    salva(f)
    print(f"post {come}, messaggio {n}")


def main(a):
    if a and a[0] in ("prova", "benvenuto", "anteprima", "aggiorna", "pubblica", "togli"):
        canale()
    if a == ["canali"]:                     # sola lettura: chi l'ha aggiunto e i post delle ultime 24 ore
        visti = {}
        for u in chiama("getUpdates"):
            c = next((u[k]["chat"] for k in ("channel_post", "my_chat_member") if isinstance(u.get(k), dict)), {})
            if c.get("type") == "channel":
                visti[c["id"]] = chiavi.STRANI.sub("", str(c.get("title", "")))[:60]
        print("\n".join(f"TG_CANALE={i}    {n}" for i, n in visti.items()) or "Nessun canale: scrivi un post qualsiasi nel canale, poi rilancia questo comando")
    elif a == ["prova"]:                    # sola lettura
        io, c = chiama("getMe"), chiama("getChat", chat_id=CANALE)
        m = chiama("getChatMember", chat_id=CANALE, user_id=io["id"])
        print("bot", io["username"], "| canale", c.get("title"), "@" + c["username"] if c.get("username") else "(privato)",
              "| ruolo", m["status"], "| puo' pubblicare", m.get("can_post_messages"), "| puo' fissare", m.get("can_edit_messages"))
    elif a == ["benvenuto", "--si"]:
        with blocco():
            benvenuto()
    elif len(a) == 2 and a[0] == "anteprima":
        print(json.dumps(messaggio(video(a[1])), ensure_ascii=False, indent=1))
    elif len(a) == 3 and a[0] == "aggiorna" and a[2] == "--si":   # rifa' testo e bottoni di un post gia' uscito
        with blocco():
            f = leggi()
            if a[1] not in f:
                sys.exit("questo video non ha un post su Telegram")
            n = numero(f, a[1])
            m = messaggio(video(a[1]))
            chiama("editMessageCaption", chat_id=CANALE, message_id=n, caption=m["caption"], reply_markup=m["reply_markup"])
        print("aggiornato, messaggio", n)
    elif len(a) == 3 and a[0] == "pubblica" and a[2] == "--si":
        with blocco():
            f = leggi()
            if a[1] in f:
                numero(f, a[1])
                sys.exit("gia' pubblicato su Telegram")
            invia(f, a[1], **messaggio(video(a[1])))
    elif len(a) == 3 and a[0] == "togli" and a[2] == "--si":
        with blocco():
            togli(a[1])
    elif len(a) == 4 and a[0] == "sblocca" and a[3] == "--si" and re.fullmatch(r"assente|[1-9][0-9]*", a[2]):
        with blocco():
            f = leggi()
            if a[1] not in f or f[a[1]] is not None:
                sys.exit(f"{a[1]} non e' in sospeso: niente da sbloccare")
            if a[2] == "assente":
                del f[a[1]]
            else:
                f[a[1]] = int(a[2])
            salva(f)
        print("sbloccato:", "si puo' pubblicare di nuovo" if a[2] == "assente" else f"registrato il messaggio {a[2]}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except youtube.Errore as e:
        sys.exit(f"ERRORE: {e}")
    except Exception as e:  # mai il messaggio intero: puo' contenere dati della richiesta
        sys.exit(" ".join(["ERRORE:", type(e).__name__, str(getattr(getattr(e, "resp", None), "status", "")), *youtube.motivi(e)]))
