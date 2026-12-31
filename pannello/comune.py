"""Cose che servono sia alla pagina sia all'operaio: elenco dei video, stati, azioni permesse. Solo lettura, niente segreti."""
import hashlib, json, os, re, stat, time, unicodedata
from pathlib import Path

PROGETTI, USCITE, CODA = (Path(os.environ.get(k, d)) for k, d in (("PROGETTI", "/progetti"), ("USCITE", "/uscite"), ("CODA", "/coda")))
RICHIESTE, ESITI, MONTAGGIO = CODA / "richieste", CODA / "esiti", CODA / "montaggio"
NOME = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}")            # come app/progetto.py
IDVIDEO = re.compile(r"[A-Za-z0-9_-]{11}")
RICHIESTA = re.compile(r"\d{19}-[0-9a-f]{16}")
SCADE = 30 * 60                                          # una richiesta ferma da mezz'ora non parte piu'

# azione: nome per chi legge, punti stimati (al massimo), caricamenti, vietato ripeterla senza aver guardato
AZIONI = {
    "tutto": ("Fai tutto", 452, 1, False),              # voce, immagini, montaggio e caricamento privato, uno dopo l'altro: catena.py. Mai la pubblicazione
    "voce": ("Fai la voce", 0, 0, False),               # niente punti di YouTube; puo' costare soldi, dentro i tetti di app/credito.py
    "immagini": ("Cerca le immagini", 0, 0, False),     # con «scena»: un'altra per quella sola
    "monta": ("Monta il video", 0, 0, False),
    "carica": ("Carica privato", 452, 1, True),         # canale 1, sottotitoli 400, lettura 1, copertina 50
    "sostituisci": ("Sostituisci", 110, 0, False),     # letture, due modifiche. Rifarla riprende da dove si era fermata
    "completa": ("Copertina e sottotitoli", 452, 0, False),
    "pubblica": ("Pubblica", 52, 0, True),              # letture 2, modifica 50
    "programma": ("Programma", 52, 0, False),          # mette, cambia o toglie la data di uscita di un video privato
    "telegram": ("Manda su Telegram", 1, 0, True),
    "via": ("Togli da tutte e due", 52, 0, False),      # prima «privato», poi «togli»: rifarle non fa danni
    "privato": ("Metti privato", 52, 0, False),         # letture 2, modifica 50
    "togli": ("Togli da Telegram", 0, 0, False),
    "annulla": ("Annulla", 0, 0, False),                # ferma «Pubblica» o «Manda su Telegram» ancora in fila
    "ferma": ("Ferma", 0, 0, False),                    # ferma «Fai tutto»
    "elimina": ("Elimina", 0, 0, False),                # nel cestino, solo se mai pubblicato: cestino.py
    "rimetti": ("Rimetti", 0, 0, False),
    "svuota": ("Elimina per sempre", 0, 0, False),
}
FERMABILI = ("pubblica", "programma", "telegram", "sostituisci")
MODI = ("privato", "cancella")                           # «Sostituisci»: cosa si fa del video vecchio
DA_SOLO = ("voce", "immagini", "monta", "carica")        # i passi di «Fai tutto», in ordine
URGENTI = {"via", "privato", "togli", "annulla", "ferma"}                    # passano davanti alla fila, e non aspettano le azioni lunghe
CONFERMA = URGENTI - {"annulla", "ferma"} | {"pubblica", "programma", "telegram", "elimina", "svuota", "sostituisci"}
DAL_CESTINO = ("rimetti", "svuota")                      # comandano un cassetto del cestino, non un video dell'elenco
CESTINO, GIORNI, BUTTATO = ".cestino", 30, re.compile(r"([a-z0-9][a-z0-9_-]{0,60})\.(\d{10})")
FRESCO = 120                                             # YouTube per un po' puo' ridare lo stato di prima: le letture cosi' vicine non contano
# Letture di tutto il canale, senza un video: stessa forma di AZIONI. Non cambiano niente su YouTube
LETTURE = {"stati": ("Aggiorna stati", 2, 0, False), "statistiche": ("Aggiorna i numeri", 7, 0, False), "consigli": ("Aggiorna i consigli", 6, 0, False)}
OGNI = 15 * 60                                           # ogni quanto l'operaio rilegge gli stati (1 punto ogni 50 video)
RIPETI = {"stati": 60, "statistiche": 15 * 60, "consigli": 3600}           # prima di cosi' a mano non si rilegge: non cambierebbe niente
PUNTI_GIORNO, CARICAMENTI_GIORNO = 10000, 100

# Collegamenti e testi: fila a parte, non aspetta i montaggi. azione -> (nome per chi legge, serve l'id di un collegamento)
RICHIESTE_AI, ESITI_AI = RICHIESTE / "ai", ESITI / "ai"
AZIONI_AI = {"aggiungi": ("Collega", False), "modifica": ("Cambia", True), "scollega": ("Togli", True), "prova": ("Prova", True), "modelli": ("Leggi i modelli", True),
             "scrivi": ("Scrivi", False), "salva": ("Salva il progetto", False), "fonte": ("Fonte di immagini", False)}
IDCHIAVE = re.compile(r"[0-9a-f]{8}|ollama|claude-piano|gemini-piano|codex-piano|locale-[0-9a-f]{8}")      # come app/ai.py
# --- la libreria della musica: la pagina lascia i file in coda/musica/, li apre solo il montatore (musicista.py)
MUSICA, ARRIVI = Path(os.environ.get("MUSICA", "/musica")), CODA / "musica"
BRANO, IMPRONTA_VOCE = re.compile(r"[0-9a-f]{16}"), re.compile(r"[0-9a-f]{20}")
MUSICA_PESO, MUSICA_MASSIMO, BRANI_MASSIMO = 90 << 20, 4 << 30, 300      # un file (Cloudflare ne lascia passare 100 MB), tutti insieme, quanti
VOLUME, VOLUME_SERIE = (0.05, 0.8), 0.25                 # il cursore. Misurato con voci vere: a 0.05 la voce sta 36 dB sopra la musica, a 0.25 22, a 0.8 12 e si capisce ancora
VOLUME_PAROLE = ((0.05, "Appena sotto"), (0.11, "Bassa"), (0.21, "Normale"), (0.36, "Forte"), (0.56, "Molto forte"))
# --- foto e video messi a mano in una scena: stessa strada, li apre solo il montatore (fotografo.py)
MATERIALE, FOTO_PESO = CODA / "materiale", 90 << 20
FOTO_SECONDI, FOTO_CLIP = 600, 60                        # quanto puo' durare un video caricato, e quanti secondi se ne tengono
HEIC = (b"heic", b"heix", b"hevc", b"heim", b"heis", b"mif1", b"msf1", b"avif", b"avis")      # il nostro ffmpeg delle foto dell'iPhone apre solo un pezzetto
PESO_AI = 400_000                                        # byte di una richiesta: ci sta il copione piu' lungo


# --- l'unico filtro per quello che finisce in registri, file ed esiti: segreti e dati di casa via PRIMA di tagliare
STRANI = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\u00ad\ud800-\udfff\U000e0000-\U000e007f]")      # come app/chiavi.py
SEGRETI = [re.compile(x) for x in (
    r"(?<!\d)\d{8,}(?::|%3[aA])[\w-]{4,}",                                           # bot di Telegram, anche tagliato
    r"(?<![A-Za-z0-9])(?:ya29\.[\w.-]+|(?:AQ\.|AIza|GOCSPX-|xai-|eyJ|gh[pousr]_|github_pat_)[\w.-]{4,})",
    r"(?<![A-Za-z])sk-[\w-]{4,}", r"(?<!\d)1//[\w-]{4,}", r"(?<!\d)4/0[\w-]{10,}", r"(?i:bearer)\s+\S+", r"(?i)\bbasic\s+[\w+/=.-]{8,}", r"(?i)(?<!\w)authorization[\"']?\s*[:=]\s*[^,;]+",
    r"[^\s:/@]{1,64}:(?!//)\S{1,200}@[\w.:\[\]-]+",                                 # utente:password@host
    r"""(?i)(?:token|password|passwd|pwd|secret|api[_-]?key|chiave|psk)["']?\s*[=:]\s*["']?[^\s"'&,;]{3,}""",
    r"""(?i)(?:ssid|wi-?fi)\s*[=:]?\s*(?:"[^"]*"|'[^']*'|«[^»]*»)""", r"(?i)ssid\s*[=:]\s*[^,;]+", r"(?i)(?<!\w)(?:ssid|wi-?fi)(?:\s*[:=]\s*|\s+)[^,;]{1,64}",      # anche senza virgolette ne' uguale: via fino alla virgola
    r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|169\.254|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))(?:\.\d{1,3}){2}(?!\.?\d)",      # IP di casa
    r"(?i)(?<![\w:])f(?:[cd][0-9a-f]{2}|e[89ab][0-9a-f]):[0-9a-f:]{2,}",
    r"(?<![\w-])[0-9a-fA-F]{32,}", r"(?<![\w-])(?=[\w-]*[A-Z])(?=[\w-]*[a-z])(?=[\w-]*\d)[\w-]{30,}")]      # pezzi lunghi senza la loro sigla


def oscura(x):
    """I segni invisibili si tolgono prima, senza lasciare spazi: un gettone spezzato da uno di loro torna intero e si riconosce."""
    x = STRANI.sub(lambda m: "" if unicodedata.category(m[0]) == "Cf" else " ", str(x))
    for r in SEGRETI:
        x = r.sub("[tolto]", x)
    return x


def pulisci(x, massimo=200):
    """Una riga sola, senza segreti ne' caratteri invisibili. Il taglio e' l'ultima cosa."""
    return oscura(x).strip()[:massimo]


class Rotto(Exception):
    """Il file c'e' ma non si puo' leggere: chi decide deve fermarsi."""


def apri(p, modi=os.O_RDONLY):
    """Solo un file normale: dove scrive un altro contenitore, mai un collegamento e mai fermi ad aspettare su una coda messa al suo posto."""
    fd = os.open(p, modi | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), 0o600)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise OSError("non e' un file normale")
    return fd


def leggi_json(p, massimo=1 << 20):
    """None se manca. Mai collegamenti, mai file speciali, mai roba enorme."""
    try:
        fd = apri(p)
    except FileNotFoundError:
        return None
    except OSError as e:
        raise Rotto(p.name) from e
    if os.fstat(fd).st_size > massimo:
        os.close(fd)
        raise Rotto(p.name)
    with os.fdopen(fd, "rb") as f:
        try:
            d = json.loads(f.read(massimo + 1))
        except (ValueError, OSError, RecursionError) as e:
            raise Rotto(p.name) from e
    if not isinstance(d, dict):
        raise Rotto(p.name)
    return d


def scrivi_json(p, d, insisti=0):
    """Tutto o niente. Un file che Windows tiene aperto (backup, antivirus) non si sostituisce: si riprova per `insisti` secondi."""
    t, limite = p.with_name(p.name + ".part"), time.monotonic() + insisti
    while True:
        try:
            t.unlink(missing_ok=True)
            with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
                f.flush(); os.fsync(f.fileno())
            return t.replace(p)
        except PermissionError:
            if time.monotonic() >= limite:
                raise
        time.sleep(.2)


def battito(p, secondi=40):
    """Quello che ha scritto un altro contenitore se e' vivo, se no None."""
    for k in range(3):                                   # sui dischi di Windows un file appena sostituito per un attimo manca o non si apre: non vuol dire «spento»
        try:
            if d := leggi_json(p, 200):
                break
        except Rotto:
            d = None
        k < 2 and time.sleep(.05)
    d = d or {}
    return d if type(d.get("ora")) in (int, float) and -60 < time.time() - d["ora"] < secondi else None


def file_vero(radice, *parti):
    """Il file solo se e' normale e nessun pezzo della strada e' un collegamento."""
    p = radice.joinpath(*parti)
    try:
        return p if p.is_file() and p.resolve() == radice.resolve().joinpath(*parti) else None
    except OSError:
        return None


def cartelle(radice):
    try:
        return sorted(x.name for x in os.scandir(radice) if x.is_dir(follow_symlinks=False) and NOME.fullmatch(x.name))
    except OSError:
        return []


def _testo(d, *chiavi):
    x = next((d[k] for k in chiavi if isinstance(d.get(k), str)), "")
    return x


def _id(d):
    i = d.get("id")
    if i is None:
        return None
    if not isinstance(i, str) or not IDVIDEO.fullmatch(i):
        raise Rotto("id")
    return i


def _ora(c, chiave="stato_ora"):
    """Quando lo stato sul PC e' stato visto su YouTube da «Pubblica» o «Metti privato». `sparito`: quando YouTube ha detto che il video non c'e' piu'."""
    o = c.get(chiave)
    return o if type(o) in (int, float) and 0 < o < time.time() + 60 else 0


def file_suoi(d):
    """Usa riprese, musica o immagini sue? Allora «Scrivi» non ne salva una versione nuova: i file resterebbero indietro. Come _file in app/bozza.py."""
    m, s, x = d.get("musica"), d.get("scene"), d.get("miniatura")
    return bool(m and not (isinstance(m, str) and re.fullmatch(r"libreria:[0-9a-f]{16}", m)) or any(d.get(k) for k in ("sopra", "stile")) or isinstance(x, dict) and x.get("file")
                or isinstance(s, list) and any(isinstance(y, dict) and any(y.get(k) for k in ("file", "figura", "audio")) for y in s))


def _progetto(n):
    e = {"chiave": n, "tipo": "progetto", "nome": n, "id": None, "problema": None}
    out = USCITE / n
    try:
        d, s, c = leggi_json(PROGETTI / n / "video.json") or {}, leggi_json(out / "scheda.json") or {}, leggi_json(out / "caricato.json")
        e["id"] = _id(c) if c is not None else None
        if c is not None and (not e["id"] or c.get("stato") not in ("private", "public")):
            raise Rotto("caricato.json")
    except Rotto as x:
        d, s, c = {}, {}, None
        e["problema"] = f"Un file di questo video non si legge ({x}). Va guardato dal PC."
    e["video"], e["copertina"] = file_vero(USCITE, n, "video.mp4"), file_vero(USCITE, n, "miniatura.jpg")
    e["titolo"], e["descrizione"] = _testo(s, "titolo") or _testo(d, "titolo") or n, _testo(s, "descrizione") or _testo(d, "descrizione")
    e["verticale"], e["muto"], e["secondi"] = d.get("formato") == "short", bool(s.get("muto")), s.get("secondi")
    e["stato_ora"], e["sparito"] = _ora(c or {}), _ora(c or {}, "sparito")
    try:                                                 # file di prima, senza l'ora: vale da quando e' stato scritto
        e["pubblico_da"] = e["stato_ora"] or (out / "caricato.json").stat().st_mtime
    except OSError:
        e["pubblico_da"] = float("inf")
    fatti = (c or {}).get("fatti")
    e["mancano"] = [x for x in ("miniatura", "sottotitoli") if x not in (fatti if isinstance(fatti, list) else [])] if c else []
    # mai stato pubblico, per quello che si sa da qui: solo allora si puo' eliminare
    e["uscito"] = bool(c) and (c["stato"] == "public" or c.get("uscito") is True)
    e["sostituisce"] = c["sostituisce"] if c and isinstance(c.get("sostituisce"), dict) else {}
    e["file_suoi"] = file_suoi(d)
    e["parla"] = any(isinstance(x, dict) and isinstance(x.get("voce"), str) and x["voce"].strip() for x in d["scene"]) if isinstance(d.get("scene"), list) else False
    e["scritti"] = not d.get("sopra") and bool(d.get("sottotitoli_video", e["verticale"]))      # sottotitoli dentro le immagini: come app/studio.py
    montato = bool(e["video"] and s)
    e["cambiato"] = bool(montato and not c and _piu_nuovo(PROGETTI / n / "video.json", e["video"]))
    e["montato"] = montato
    e["scene_foto"], e["salto"] = _sfondi(d), _salto(d)
    e["sfondi"] = [] if c else e["scene_foto"]
    scelte = immagini(n) if e["scene_foto"] else {}
    # quello che e' uscito davvero dal montaggio (app/studio.py): un'immagine scelta che non si apriva li' e' diventata grafica. Vale finche' le scelte, o il copione, non cambiano di nuovo
    uscite = s.get("vuote") if montato and not e["cambiato"] and isinstance(s.get("vuote"), list) and not _dopo(PROGETTI / n / "immagini/fonti.json", out / "scheda.json") else []
    e["rotte"] = [i for i, _ in e["scene_foto"] if i in uscite and scelte.get(i, {}).get("tipo") != "grafica"]
    vere = [scelte[i] for i, _ in e["scene_foto"] if scelte.get(i, {}).get("tipo") in ("foto", "clip") and i not in e["rotte"]]
    e["scelte"] = sum(i in scelte for i, _ in e["scene_foto"])
    # vuote: gia' cercate, e resta solo la grafica. Una mai cercata conta solo se il video e' gia' montato cosi'
    e["vuote"] = [(i, x) for i, x in e["scene_foto"] if scelte.get(i, {}).get("tipo") == "grafica" or i not in scelte and scelte and montato or i in e["rotte"]]
    e["da_rifare"] = bool(c and montato and e["scene_foto"] and _piu_nuovo(PROGETTI / n / "immagini/fonti.json", e["video"]))      # riempite dopo il caricamento: online c'e' ancora la versione di prima
    e["con_vuote"] = bool(e["vuote"] or e["da_rifare"])
    e["da_confermare"] = [i for i, _ in e["scene_foto"] if scelte.get(i, {}).get("confermare") is True and i not in e["rotte"]]      # messe a mano, poi il testo e' cambiato
    e["con_foto"], e["da_guardare"] = len(vere), sum(v.get("controllata") is not True and v.get("fonte") != "mio" for v in vere)      # da_guardare: l'AI non le ha viste, tocca a chi pubblica
    e["rimontare"] = bool(montato and e["sfondi"] and _piu_nuovo(PROGETTI / n / "immagini/fonti.json", e["video"]))      # immagini scelte dopo il montaggio
    e["vecchie"] = bool(e["sfondi"]) and _piu_nuovo(PROGETTI / n / "video.json", PROGETTI / n / "immagini/.blocco")      # testo cambiato dopo aver scelto le immagini
    e["da_cercare"] = len(e["sfondi"]) if e["vecchie"] else sum(i not in scelte for i, _ in e["sfondi"])      # una scena senza niente di adatto e' scritta lo stesso: «grafica»
    if c is None and not e["problema"] and os.path.lexists(out / "caricamento_in_corso"):
        e["problema"] = ("Un caricamento è in corso o è rimasto a metà. Se non sta girando, guarda in YouTube Studio se il video c'è: "
                         "si sblocca solo dal PC.")
    e["letture"], mancano = letture(n, d)
    e["senza_voce"], e["stima"] = (len(mancano), stima_voce(mancano)) if c is None else (0, 0)
    e["stato"] = ("controllare" if e["problema"] else {"private": "privato", "public": "pubblico"}[c["stato"]] if c else
                  "pronto" if montato and not e["muto"] else "montare")
    return e


VOCE_DI_SERIE = "gemini-3.8-flash-tts", "Kore"          # come app/voce.py: il nome del file di una lettura viene da qui


def _impronta_voce(d, x):
    k = "|".join((VOCE_DI_SERIE[0], d["voce"] if isinstance(d.get("voce"), str) and d["voce"] else VOCE_DI_SERIE[1], x.strip()))
    return hashlib.sha256(k.encode("utf-8", "replace")).hexdigest()[:20]


def voci_da_sentire(n):
    """(di chi, ["nome/impronta", ...]) per l'ascolto di prova in «Scrivi»: la voce del progetto; se manca, quella piu' nuova di un altro fatto su questo PC. Qui si guarda soltanto."""
    def pronte(p):
        try:
            casa = PROGETTI / p / "voce"
            return [] if casa.is_symlink() else [x[1] for x in sorted(((f.stat(follow_symlinks=False).st_mtime, f.name[:-4]) for f in os.scandir(casa)
                                                                        if IMPRONTA_VOCE.fullmatch(f.name[:-4]) and f.name.endswith(".wav") and f.is_file(follow_symlinks=False)), reverse=True)]
        except OSError:
            return []
    tutti = cartelle(PROGETTI)
    if n in tutti and (sue := pronte(n)):
        try:
            d = leggi_json(PROGETTI / n / "video.json") or {}
        except Rotto:
            d = {}
        testi = [s["voce"] for s in d["scene"] if isinstance(s, dict) and isinstance(s.get("voce"), str) and s["voce"].strip()] if isinstance(d.get("scene"), list) else []
        giuste = [k for k in dict.fromkeys(_impronta_voce(d, x) for x in testi) if k in sue]
        return ("sua", [f"{n}/{k}" for k in giuste[:4]]) if giuste else ("vecchia", [f"{n}/{k}" for k in sue[:4]])
    def quando(p):
        try:
            return (PROGETTI / p / "voce").stat().st_mtime
        except OSError:
            return 0
    for p in sorted((p for p in tutti if p != n), key=quando, reverse=True):
        if sue := pronte(p):
            return "altra", [f"{p}/{k}" for k in sue[:4]]
    return "", []


def volume_giusto(x):
    """Un volume che il montaggio accetta (app/progetto.py: da 0 a 2), se no None. Il confronto scarta da solo nan e infinito."""
    return float(x) if type(x) in (int, float) and 0 <= x <= 2 else None


def volume_al_passo(x):
    """Dove sta il cursore per un volume qualunque: i progetti scritti a mano possono avere 0.333 o 1.5."""
    return round(min(max(x, VOLUME[0]), VOLUME[1]), 2)


def volume_fuori(x):
    """Il cursore non ci arriva: la pagina lo dice, e offre la casella per tenerlo."""
    return abs(volume_al_passo(x) - x) > .0051


def volume_detto(x):
    return f"{next((p for da, p in reversed(VOLUME_PAROLE) if x >= da), VOLUME_PAROLE[0][1]) if x else 'Muta'}, {round(x * 100)}"


def volume_letto(testo, prima=None, tieni=False):
    """Dal modulo: None se non e' un punto del cursore. `prima` = quello del progetto: se il cursore non si e' mosso resta identico.
    Fuori dal cursore resta solo con la casella `tieni`: se no l'estremo del cursore non si potrebbe scegliere."""
    if not isinstance(testo, str) or not re.fullmatch(r"0\.[0-9]{1,2}", testo) or not VOLUME[0] <= float(testo) <= VOLUME[1]:
        return None
    prima = volume_giusto(prima)
    return prima if prima is not None and volume_al_passo(prima) == float(testo) and (tieni or not volume_fuori(prima)) else float(testo)


def letture(n, d):
    """(quanti testi diversi vanno letti ad alta voce, quelli ancora senza audio): con anche uno solo il montaggio si ferma."""
    base, tutti = PROGETTI / n / "voce", {}
    for s in d.get("scene") if isinstance(d.get("scene"), list) else []:
        x = s.get("voce") if isinstance(s, dict) and not s.get("audio") else None
        if isinstance(x, str) and x.strip():
            tutti[x.strip()] = (base / f"{_impronta_voce(d, x)}.wav").is_file()
    return len(tutti), [x for x, c_e in tutti.items() if not c_e]


def stima_voce(testi, adesso=None):
    """Dollari al massimo se servono le chiavi a pagamento. Come app/voce.py: la stima di ogni richiesta, e per un testo al massimo quattro
    (una risposta vuota si riprova, un audio troppo lungo si rifa')."""
    entra, esce = (1, 18) if (adesso or time.time()) >= 1798790400 else (0.5, 9)      # listino dal 1/1/2027, ora del Pacifico: app/credito.py
    secondi = lambda x: (len(x.split()) * 0.65 + 2.5 + 0.6 * len(re.findall(r"\d|[/\\:@#_=+*$%&|<>{}\[\]-]|\.(?=\S)", x)) + sum(max(0, len(p) - 14) for p in x.split()) / 8)
    return sum(4 * (int(len(x) / 3 + 10) * entra + int(secondi(x) * 25) * esce) for x in testi) / 1e6


def cestino():
    """Quello che c'e' nel cestino: cassetto -> cosa. Il nome del cassetto dice progetto e istante; non serve nessun registro."""
    try:
        nomi = sorted((x.name for x in os.scandir(PROGETTI / CESTINO) if x.is_dir(follow_symlinks=False) and BUTTATO.fullmatch(x.name)), key=lambda x: x[-10:], reverse=True)
    except OSError:
        return {}
    r = {}
    for x in nomi:
        nome, ora = BUTTATO.fullmatch(x).groups()
        def leggi(p):
            try:
                return leggi_json(p) or {}
            except Rotto:
                return {}
        c = leggi(USCITE / CESTINO / x / "caricato.json") if not (USCITE / CESTINO).is_symlink() else {}
        i = c.get("id")
        r[x] = {"chiave": x, "tipo": "cestino", "nome": nome, "titolo": _testo(leggi(PROGETTI / CESTINO / x / "video.json"), "titolo") or nome, "id": i if isinstance(i, str) and IDVIDEO.fullmatch(i) else None,
                "problema": None, "telegram": False, "stato": "cestino", "copertina": None, "verticale": False, "quando": int(ora), "scade": int(ora) + GIORNI * 86400}
    return r


def pubblicato(voci, chiave):
    """Fra le azioni segnate c'e' una pubblicazione, o un tentativo dall'esito ignoto."""
    # «Programma» riuscita non e' una pubblicazione: la data si puo' togliere, e finche' c'e' lo dice blocco()
    return any(v["oggetto"] == chiave and v["azione"] in FERMABILI and v["stato"] in (("incerto",) if v["azione"] == "programma" else ("fatto", "avvisi", "incerto", "meta")) for v in voci)


def prossimo(e):
    """Il primo passo che manca a un progetto per stare su YouTube, privato. None = non manca niente."""
    return (None if e["id"] else "voce" if e["senza_voce"] else "immagini" if e["da_cercare"] or e["vuote"] else
            "monta" if e["stato"] != "pronto" or e["cambiato"] or e["rimontare"] else "carica")


def passi_di(e):
    """I passi di «Fai tutto» che servono a questo video: senza scene adatte, o con le immagini spente, quel passo non c'e'."""
    return tuple(a for a in DA_SOLO if a != "immagini" or e["scene_foto"])


def catene():
    """A che punto e' «Fai tutto» per ogni progetto: lo scrive solo l'operaio (catena.py). Se non si legge, nessuna."""
    try:
        d = (leggi_json(ESITI / "catene.json") or {}).get("catene")
    except Rotto:
        d = None
    return {k: c for k, c in d.items() if isinstance(c, dict)} if isinstance(d, dict) else {}


def _sfondi(d):
    """[(numero, titolo)] delle scene che possono avere una foto o una clip dietro; vuoto se il progetto ha immagini o stile suoi. Come app/immagini.py."""
    if d.get("sopra") or d.get("immagini") is False or d.get("stile") and d.get("immagini") is not True or not isinstance(d.get("scene"), list):
        return []
    return [(i, _testo(s, "titolo")) for i, s in enumerate(d["scene"], 1) if isinstance(s, dict) and s.get("tipo") in ("titolo", "elenco")]


def _salto(d):
    """Perche' il passo delle immagini non si fa per questo video. Vuoto = si fa."""
    if _sfondi(d):
        return ""
    return "Le hai spente per questo video." if d.get("immagini") is False else "Questo video ha immagini o uno stile suoi." if d.get("sopra") or d.get("stile") and d.get("immagini") is not True else "Nessuna scena adatta."


MINI, PESO_MINI = re.compile(r"m\d{1,3}_[0-9a-f]{8}\.(?:jpg|png|webp)"), 1 << 20


def immagini(nome):
    """{scena: scelta} da progetti/<nome>/immagini/fonti.json. Quello che c'e' scritto viene anche da fuori: chi lo mostra lo controlla."""
    f = file_vero(PROGETTI, nome, "immagini", "fonti.json")
    try:
        d = (leggi_json(f) if f else None) or {}
    except Rotto:
        d = {}
    v = d.get("scene")
    return {int(k): x for k, x in v.items() if re.fullmatch(r"[1-9]\d{0,2}", k) and isinstance(x, dict)} if isinstance(v, dict) else {}


def miniatura(nome, scena):
    """(byte, tipo) della miniatura di una scena, o None: nome di forma chiusa, dentro il progetto, mai un collegamento, peso col tetto. Il tipo lo dicono i byte."""
    m = immagini(nome).get(scena, {}).get("mini")
    f = file_vero(PROGETTI, nome, "immagini", m) if isinstance(m, str) and MINI.fullmatch(m) else None
    try:
        with os.fdopen(apri(f), "rb") as h:
            b = h.read(PESO_MINI + 1)
    except (OSError, TypeError):
        return None
    tipo = "image/jpeg" if b[:3] == b"\xff\xd8\xff" else "image/png" if b[:8] == b"\x89PNG\r\n\x1a\n" else "image/webp" if b[:4] == b"RIFF" and b[8:12] == b"WEBP" else None
    return (b, tipo) if tipo and len(b) <= PESO_MINI else None


def _dopo(a, b):
    """Come _piu_nuovo, ma senza margine: fra due file scritti dai nostri programmi, uno dopo l'altro."""
    try:
        return a.stat().st_mtime_ns > b.stat().st_mtime_ns
    except OSError:
        return False


def _piu_nuovo(a, b):
    try:
        return a.stat().st_mtime > b.stat().st_mtime + 2
    except OSError:
        return False


def stati_veri():
    """Stato letto da YouTube dall'operaio: (ora, {id: stato}). Se manca o e' rotto valgono i file sul PC."""
    try:
        d = leggi_json(USCITE / "stati_canale.json") or {}
    except Rotto:
        return 0, {}
    ora, v = d.get("ora"), d.get("video")
    if type(ora) not in (int, float) or not 0 < ora < 1e11 or not isinstance(v, dict):
        return 0, {}
    return ora, {k: {"private": "privato", "public": "pubblico"}[s] for k, s in v.items() if s in ("private", "public")}


def spariti():
    """{id: quando} dei video che non sono piu' su YouTube, scritti da «Sostituisci»."""
    try:
        s = (leggi_json(USCITE / "stati_canale.json") or {}).get("spariti")
    except Rotto:
        s = None
    return {k: x for k, x in s.items() if type(x) in (int, float)} if isinstance(s, dict) else {}


def programmati():
    """{id: data} dei video privati che YouTube fara' uscire da solo, dall'ultima lettura degli stati."""
    try:
        s = (leggi_json(USCITE / "stati_canale.json") or {}).get("programmati")
    except Rotto:
        s = None
    return {k: x for k, x in s.items() if isinstance(x, str)} if isinstance(s, dict) else {}


def punti_usati(da):
    """Righe di uscite/punti.jsonl (app/punti.py) da un istante in poi: totale, parte della pagina, caricamenti, ultima riga. `finiti`: quando YouTube
    ha detto che lo sono, se da allora non ha piu' risposto; se invece ha risposto, `rifiuto` e `dopo` dicono quando."""
    r = {"tutti": 0, "pagina": 0, "caricamenti": 0, "finiti": None, "ultima": None, "dalle": None, "rifiuto": None, "dopo": None}
    try:
        with os.fdopen(apri(USCITE / "punti.jsonl"), "rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - (2 << 20)))
            righe = f.read(2 << 20).splitlines()
    except OSError:
        return r
    prima = None
    for x in righe:
        try:
            x = json.loads(x)
            ts, c = x["ts"], x["c"]
            if type(ts) is not int or type(c) is not int or not 0 <= c <= 1000 or not 0 < ts <= time.time() + 60:
                continue
        except (ValueError, KeyError, TypeError, RecursionError):
            continue
        prima = prima or ts
        if ts < da:
            continue
        r["dalle"] = prima if prima >= da else None          # registro nato oggi: di prima non si sa
        r["tutti"] += c
        r["pagina"] += c if x.get("da") == "pagina" else 0
        r["caricamenti"] += x.get("m") == "videos.insert" and not x.get("finiti")
        if x.get("finiti"):
            r["finiti"], r["rifiuto"], r["dopo"] = ts, ts, None
        elif c and not x.get("rete") and r["rifiuto"]:
            r["finiti"], r["dopo"] = None, ts
        r["ultima"] = ts
    return r


def elementi():
    """Elenco chiuso di tutto quello che la pagina puo' mostrare o comandare: chiave -> video."""
    try:
        tg = leggi_json(USCITE / "telegram_fatti.json") or {}
    except Rotto:
        tg = None                                        # non si sa cosa e' uscito: niente invii
    r = {}
    for n in cartelle(PROGETTI):
        if os.path.lexists(PROGETTI / n / "video.json"):
            r[n] = _progetto(n)
    letti, veri = stati_veri()
    for e in r.values():
        # vale la lettura, ma mai una piu' vecchia (o quasi) di «Metti privato» e «Pubblica»; e mai riaprire «Pubblica» per un file scritto dopo
        v = veri.get(e["id"]) if letti > max(e["stato_ora"], e["sparito"]) + FRESCO else None
        if v and (e["stato"] == "privato" or e["stato"] == "pubblico" and letti > e["pubblico_da"] + FRESCO):
            e["stato"] = v
        elif e["sparito"] > e["stato_ora"] and not v and e["stato"] != "controllare":
            e["stato"] = "sparito"
        # numero del messaggio = uscito; null = invio partito, esito ignoto (app/tg.py)
        e["telegram"] = None if tg is None or e["id"] in tg and tg[e["id"]] is None else e["id"] in tg
    return r


def ultimo_incerto(registro, azione, chiave):
    x = next((x for x in reversed(registro) if x["azione"] == azione and x["oggetto"] == chiave and x["stato"] != "rifiutata"), None)
    return bool(x and x["stato"] == "incerto")


RIMONTA = {"immagini": "Le immagini sono cambiate dopo il montaggio: su YouTube andrebbe il video di prima. Prima va rimontato.",
           "copione": "Il copione è cambiato dopo il montaggio: su YouTube andrebbe il video di prima. Prima va rimontato."}
CON_VUOTE = ("carica", "pubblica", "programma", "sostituisci")      # con una scena vuota partono solo se una persona lo dice apposta
PUBBLICATO = "È stato pubblicato: i video pubblicati da qui non si eliminano."


def scene_da_cambiare(e):
    """{numero: titolo} delle scene a cui si puo' cercare o mettere un'altra immagine. Gia' su YouTube: solo le vuote."""
    return dict(e["sfondi"]) or dict(e["vuote"])


def serve_si(azione, e, cambio=None):
    """Questa azione porterebbe avanti un video con una scena vuota: ci vuole la casella spuntata da una persona. Togliere una data no."""
    return azione in CON_VUOTE and e["con_vuote"] and not (azione == "programma" and not (cambio or {}).get("data"))


def quali(vuote):
    return f"la scena {vuote[0][0]} è vuota" if len(vuote) == 1 else f"le scene {', '.join(str(i) for i, _ in vuote[:-1])} e {vuote[-1][0]} sono vuote"


def _nomi(d):
    try:
        return os.listdir(d)
    except OSError:
        return []


def blocco(azione, e):
    """Perche' l'azione adesso non si puo' fare, in parole semplici. None = si puo'."""
    if azione not in AZIONI:
        return "Azione sconosciuta."
    if azione in ("annulla", "ferma"):
        return None                                      # cosa c'e' in fila, o al lavoro, lo sa chi legge la fila
    if e["tipo"] == "cestino":
        if azione not in DAL_CESTINO:
            return "È nel cestino: prima va rimesso."
        occupato = azione == "rimetti" and any(os.path.lexists(x / e["nome"]) for x in (PROGETTI, USCITE))
        return f"C'è già un progetto «{e['nome']}»: elimina quello, poi rimetti questo." if occupato else None
    if azione in DAL_CESTINO:
        return "Non è nel cestino."
    if e["problema"]:
        return e["problema"]
    s = e["stato"]
    if azione == "elimina":
        if e["nome"] == "canale" or any(x.endswith(".stato.json") for x in _nomi(USCITE / e["nome"])):
            return "In questa cartella ci sono anche altre cose del canale: da qui non si elimina."
        if e["id"] in programmati():
            return "Ha una data di uscita su YouTube: prima annulla la programmazione."
        return PUBBLICATO if e["uscito"] or e.get("vero", s) in ("pubblico", "youtube") or e["id"] and e["telegram"] is not False else None
    if s == "sparito" and azione != "togli" and not (azione == "via" and e["telegram"]):
        return "Su YouTube questo video non c'è più."
    if azione == "immagini":
        return (None if e["id"] and e["vuote"] else "È già su YouTube: cambiare qui le immagini non cambierebbe il video online." if e["id"] else None if e["sfondi"] else
                "Questo progetto ha immagini o uno stile suoi, o nessuna scena adatta: qui non si cercano.")
    if azione in ("tutto", "voce") and e["id"]:
        return "È già su YouTube."
    if azione == "tutto":
        return None
    if azione == "voce":
        return None if e["senza_voce"] else "La voce c'è già."
    if azione == "monta":
        return "È già su YouTube: rimontarlo qui non cambierebbe quello online." if e["id"] else "Prima serve la voce." if e["senza_voce"] else None
    if azione == "carica":
        return ("È già su YouTube." if e["id"] else "È una prova senza voce: va montato con la voce." if e["muto"] else
                "Prima va montato." if s != "pronto" else RIMONTA["immagini"] if e["rimontare"] else RIMONTA["copione"] if e["cambiato"] else None)
    if not e["id"]:
        return "Prima va caricato su YouTube."
    if azione in URGENTI:
        su_yt, su_tg = e.get("vero", s) == "pubblico", e["telegram"]
        if azione == "privato" or azione == "via" and not su_tg:
            return None if su_yt else "È già privato."
        return ("Non si sa se il post è uscito: guarda il canale Telegram. Si sblocca solo dal PC." if su_tg is None else
                None if su_tg else "Non ha un post su Telegram.")
    if azione == "pubblica":
        return "È già pubblico." if s == "pubblico" else None
    if azione == "programma":
        return ("È già pubblico." if s == "pubblico" else "È già stato pubblico: YouTube programma solo i video mai usciti." if e["uscito"] else None)
    if azione == "telegram":
        return ("Un invio è in corso, o non si sa com'è finito. Se non sta girando, guarda il canale Telegram: si sblocca solo dal PC." if e["telegram"] is None else
                "È già sul canale Telegram." if e["telegram"] else "Prima va reso pubblico." if s == "privato" else None)
    return None


def presto(azione, voci, adesso=None):
    """Perche' una lettura non riparte ancora, o None."""
    adesso = adesso or time.time()
    u = next((v for v in reversed(voci) if v["azione"] == azione and v["stato"] in ("in_corso", "fatto")), None)
    if u and u["stato"] == "in_corso":
        return "Sto già leggendo da YouTube."
    if u and 0 <= adesso - (u["fine"] or 0) < RIPETI[azione]:
        return f"Letti da YouTube meno di {'un minuto' if RIPETI[azione] == 60 else f'{RIPETI[azione] // 60} minuti'} fa: aspetta un momento."
    if azione == "consigli":                             # quelli fatti da soli non stanno nel registro, e ogni giro costa ricerche e una richiesta all'AI
        try:
            d = leggi_json(USCITE / "consigli.json", 1 << 20) or {}
        except Rotto:
            d = {}
        if type(d.get("ora")) in (int, float) and 0 <= adesso - d["ora"] < RIPETI[azione] and not d.get("guasto") and d.get("senza") not in ("risposta", "meta"):
            return "Fatti da meno di un'ora: aspetta un momento."
    return None


def bottoni_telegram(id_, descrizione):
    """Come app/tg.py: (scritta, indirizzo o None se il video non e' ancora su YouTube)."""
    playlist = re.search(r"https://www\.youtube\.com/playlist\?list=[A-Za-z0-9_-]+", descrizione)
    return [("Guarda su YouTube", f"https://youtu.be/{id_}" if id_ else None)] + ([("Guarda la playlist", playlist.group())] if playlist else [])


def post_telegram(titolo, descrizione):
    """Come lo compone app/tg.py."""
    righe = [r for r in descrizione.splitlines() if r.strip() and not r.startswith("#")][:2]
    tag = " ".join(re.findall(r"(?<!\S)#\w+", descrizione))
    coda = "\n\n" + tag[:200] if tag else ""
    testo = (titolo + "\n\n" + "\n".join(righe))[:800].encode("utf-16-le")[:2048 - len(coda.encode("utf-16-le"))]
    return testo.decode("utf-16-le", "ignore") + coda


def brani():
    """{impronta: {titolo, secondi, aggiunto, byte}}, il piu' nuovo per primo. Uno rovinato non c'e'."""
    r = {}
    try:
        nomi = [x.name for x in os.scandir(MUSICA) if x.name.endswith(".m4a") and BRANO.fullmatch(x.name[:-4]) and x.is_file(follow_symlinks=False)]
    except OSError:
        return r
    for n in nomi:
        try:
            d, peso = leggi_json(MUSICA / f"{n[:-4]}.json", 4096), (MUSICA / n).lstat().st_size
        except (Rotto, OSError):
            continue
        if d and isinstance(d.get("titolo"), str) and all(type(d.get(k)) in (int, float) and 0 <= d[k] < 1e11 for k in ("secondi", "aggiunto")):
            r[n[:-4]] = {"titolo": pulisci(d["titolo"], 80) or "Senza titolo", "secondi": d["secondi"], "aggiunto": d["aggiunto"], "byte": peso}
    return dict(sorted(r.items(), key=lambda x: -x[1]["aggiunto"]))


# --- il brano di tutti i video nuovi: musica/predefinito.json {"brano", "volume", "titolo"}. Lo scrive solo il montatore (musicista.py), su richiesta della pagina
def volume_del_cursore(x):
    return type(x) in (int, float) and VOLUME[0] <= x <= VOLUME[1]


def predefinito(tutti=None):
    """{"brano", "volume", "titolo"}; con "brano" vuoto se nel frattempo e' stato eliminato. None: nessuno, o file che non si legge."""
    try:
        d = leggi_json(MUSICA / "predefinito.json", 4096)
    except Rotto:
        return None
    if not d or not isinstance(d.get("brano"), str) or not (d["brano"] == "" or BRANO.fullmatch(d["brano"])) or not volume_del_cursore(d.get("volume")) or not isinstance(d.get("titolo"), str):
        return None
    b = (brani() if tutti is None else tutti).get(d["brano"])
    return {"brano": d["brano"] if b else "", "volume": volume_al_passo(d["volume"]), "titolo": b["titolo"] if b else pulisci(d["titolo"], 80) or "Senza titolo"}
