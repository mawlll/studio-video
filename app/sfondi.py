"""Foto e clip dietro le scene: la parte del montatore, che non ha rete. Le ha scelte e scaricate app/immagini.py, che scrive progetti/<nome>/immagini/fonti.json.
Qui si decide come mostrarle (piene, o in un riquadro che sfuma nel suo stesso fondo sfocato), si muovono, ci si mettono sopra le scritte e si fanno i crediti.
Un file che manca o non si apre non ferma il video: la scena diventa grafica, coi colori del canale, sempre in movimento."""
import hashlib, html, json, math, re, struct, threading, unicodedata
from collections import Counter
from progetto import FORMATI, Errore, sonda

CARTELLA, ARCHIVIO = "immagini", "fonti.json"
TIPI = ("titolo", "elenco", "codice")                    # scene con lo sfondo; «codice» solo grafico, una foto dietro i comandi non si legge
FILE = re.compile(r"s\d{1,3}_[a-z]{3,12}_[0-9a-f]{8}\.(jpg|png|webp|mp4|webm)|m\d{1,3}_[0-9a-f]{8}\.(jpg|png|webp)")      # m = la miniatura per la pagina
INGRANDISCI = {"foto": 1.6, "clip": 1.5}                 # oltre si vede sgranato: meglio il riquadro
VISTA = 0.6                                              # quota dell'immagine che deve restare visibile per riempire lo schermo
SFUMA = 10                                               # fotogrammi di dissolvenza fra due scene
FPS = 30
ATTESA = 120_000                        # ms per una pagina o uno scatto: su un computer lento i 30 di serie non bastano
STRANI = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\u00ad\ud800-\udfff\U000e0000-\U000e007f<>]")


def scatta(pagina, **k):
    """Una foto della pagina. Se non arriva in tempo si riprova una volta: la pagina e' ferma, la foto e' la stessa."""
    from playwright.sync_api import TimeoutError
    try:
        return pagina.screenshot(**k, timeout=ATTESA)
    except TimeoutError:
        print("computer lento: foto non arrivata in tempo, riprovo", flush=True)
        return pagina.screenshot(**k, timeout=ATTESA)


# ---- cosa cercare ----
VUOTE = set("""alla alle allo anche ancora avere bene che chi come con cosa cosi cui dal dalla dalle dallo degli dei del della delle dello dentro deve devi dopo dove due ecco era essere fanno fare fatto fino fra
gia gli grazie hai hanno infine invece loro lui mai meno mentre molto nei nel nella nelle nello niente noi non nostra nostro ogni ora oppure per perche pero piu poco poi prima primo puo puoi qua quale quando quanto quasi quattro
quella quelle quelli quello questa queste questi questo qui quindi sara sei sempre senza sia siamo solo sono sopra sotto stai stato sua sue sugli sui sul sulla sulle suo suoi tanto tra tre tua tue tuo tutta tutte tutti tutto una uno
uscire usa usare vai viene volta volte vostro mezzo parte secondi minuti giorno anno anni cose modo oggi basta
about after also and are because been before but can does every first for from get have how into its just like make more most not now only other our out over really some than that the their them then there these they this those too very
video was way what when where which while who why will with without you your short""".split())


def nudo(x):
    """Minuscole senza accenti."""
    return "".join(c for c in unicodedata.normalize("NFKD", x) if not unicodedata.combining(c)).lower()


def parole(x):
    return [p for p in re.findall(r"[^\W_]+", nudo(x)) if len(p) > 2 and p not in VUOTE]


def elenco(x, quanti=3):
    """«moka pot, coffee cup» in ["moka pot", "coffee cup"]: solo parole, poche e corte. Quello che non lo e' si scarta."""
    r = []
    for p in (x if isinstance(x, str) else "").split(","):
        p = re.sub(r"[^\w' -]|_", " ", unicodedata.normalize("NFC", p)[:80])
        p = " ".join(re.sub(r"(?<!\w)[-']+|[-']+(?!\w)", " ", p).split()[:5])[:40].strip()
        if len(p) > 2 and p.lower() not in map(str.lower, r):
            r.append(p)
    return r[:quanti]


def termini(d, s):
    """[(parole, lingua)] da cercare per una scena. Senza «cerca» si ricavano dal testo: l'argomento del video piu' la parola che distingue la scena."""
    r = [(x, "en") for x in elenco(s.get("cerca"))] + [(x, "it") for x in elenco(s.get("cerca_it"), 2)]
    if r:
        return r
    testo = lambda s: " ".join(x for x in (s.get("titolo"), s.get("titolo"), s.get("sotto"), *(s.get("punti") or []), s.get("voce")) if isinstance(x, str))
    scene = [set(parole(testo(x))) for x in d["scene"] if isinstance(x, dict)]
    tutte = Counter(p for x in scene for p in x)
    tag = [t for t in d.get("tag") or [] if isinstance(t, str) and parole(t)]
    titolo = parole(d.get("titolo") if isinstance(d.get("titolo"), str) else "")
    tema = elenco(tag[0])[0] if tag and elenco(tag[0]) else max(titolo, key=lambda p: (tutte[p], len(p)), default="")
    mie = [p for p in parole(testo(s)) if p not in parole(tema)]
    conta = Counter(mie)
    mia = max(conta, key=lambda p: (conta[p], -tutte[p], len(p)), default="")
    lingua = "en" if str(d.get("lingua") or "it").startswith("en") else "it"
    return [(x, lingua) for x in dict.fromkeys(y for y in (f"{tema} {mia}".strip(), tema, *elenco(tag[1] if len(tag) > 1 else "")) if len(y) > 2)]


def chiave(d, s):
    """Cambia quando cambia cosa si cerca: una foto scelta per altre parole non si usa."""
    return hashlib.sha256(json.dumps(termini(d, s), ensure_ascii=False).encode()).hexdigest()[:12]


# ---- licenze e crediti ----
def licenza(nome, indirizzo=""):
    """(nome, indirizzo, chiede il nome dell'autore) se permette uso commerciale e modifiche senza obblighi sul video; None per tutto il resto, BY-SA compresa."""
    n = re.sub(r"[\s_-]+", " ", nome if isinstance(nome, str) else "").strip().lower()
    if n in ("cc0", "cc0 1.0", "cc zero"):
        return "CC0", "https://creativecommons.org/publicdomain/zero/1.0/", False
    if n in ("public domain", "pdm", "pdm 1.0", "public domain mark 1.0"):
        return "Pubblico dominio", "", False
    m = re.fullmatch(r"cc by (1\.0|2\.0|2\.5|3\.0|4\.0)(?: ([a-z]{2,4}))?", n)
    if not m:
        return None
    vero = re.fullmatch(r"https?://creativecommons\.org/licenses/by/\d\.\d(/[a-z]{2,4})?/?(deed\.\w+)?", indirizzo or "")
    if (indirizzo or "").strip() and not vero:           # nome e indirizzo non dicono la stessa cosa
        return None
    return f"CC BY {m[1]}" + (f" {m[2].upper()}" if m[2] else ""), f"https://creativecommons.org/licenses/by/{m[1]}/" + (f"{m[2]}/" if m[2] else ""), True


SERVIZI = {"pixabay": ("Pixabay", "https://pixabay.com"), "pexels": ("Pexels", "https://www.pexels.com"), "coverr": ("Coverr", "https://coverr.co"),
           "cloudflare": ("Cloudflare Workers AI", "https://developers.cloudflare.com/workers-ai/")}      # cloudflare non si cerca: genera
LIBERE = {"commons": "Wikimedia Commons", "openverse": "Openverse", "met": "The Metropolitan Museum of Art", "cleveland": "Cleveland Museum of Art",
          "aic": "Art Institute of Chicago", "nasa": "NASA Images"}
FONTI = {k: v[0] for k, v in SERVIZI.items()} | LIBERE
MIO = "mio"                                              # caricata dalla pagina da chi fa il video: non si giudica, non si cancella, niente crediti di altri


def riga(x, massimo=120):
    """Testo di altri in una riga: niente HTML, segni invisibili, < >."""
    x = html.unescape(re.sub(r"<[^>]{0,2000}>", " ", x if isinstance(x, str) else ""))
    return " ".join(STRANI.sub(" ", x).split())[:massimo].strip()


def crediti(usate, lingua="it"):
    """Righe per la descrizione: una per ogni file CC BY, una sola per ogni servizio."""
    it, r = str(lingua or "it").startswith("it"), []
    usate = [v for v in usate if v["fonte"] != MIO]
    usate = [v | {k: re.sub(r"(?i)\w+://\S*|\bwww\.\S*|#", " ", riga(v.get(k), 500)) for k in ("titolo", "autore")} for v in usate]      # niente collegamenti scritti da altri nella nostra descrizione
    for v in usate:
        if v["fonte"] in LIBERE and v.get("credito"):
            r.append(f"«{riga(v['titolo'], 80) or 'senza titolo'}», {riga(v['autore'], 60) or ('autore non indicato' if it else 'author not stated')}, {v['licenza']} ({v['licenza_url']}), "
                     f"{'tagliata e adattata' if it else 'cropped and adapted'}: {v['pagina']}")
    ci = {v["fonte"] for v in usate}
    if "coverr" in ci:                                   # le parole le chiede la loro licenza
        r.append("Videos by Coverr (https://coverr.co)")
    for f in ("pixabay", "pexels"):
        if f in ci:
            nomi = [n for n in dict.fromkeys(riga(v.get("autore"), 40) for v in usate if v["fonte"] == f) if n]
            r.append(f"{'Immagini e clip da' if it else 'Images and clips from'} {SERVIZI[f][0]} ({SERVIZI[f][1]})" + (f": {', '.join(nomi)}" if nomi else ""))
    if "nasa" in ci:                                     # la NASA chiede di essere indicata come fonte; il suo logo non si usa
        r.append(f"{'Immagini e video' if it else 'Images and video'}: NASA (https://images.nasa.gov)")
    if "cloudflare" in ci:
        r.append("Alcune immagini sono generate con AI (FLUX.1 schnell)." if it else "Some images are AI generated (FLUX.1 schnell).")
    r = [riga(x, 600) for x in dict.fromkeys(r)]
    return ("Immagini:\n" if it else "Images:\n") + "\n".join(r) if r else ""


def con_crediti(desc, usate, lingua, avvisi):
    """I crediti ci stanno sempre: se la descrizione e' troppo lunga si accorcia lei."""
    c = crediti(usate, lingua)
    if not c:
        return desc
    posto = 5000 - len(c.encode()) - 2
    if posto < 0:
        raise Errore("crediti delle immagini oltre 5000 byte: togliere qualche scena")
    if len(desc.encode()) > posto:
        desc = desc.encode()[:posto].decode("utf-8", "ignore").rsplit(None, 1)[0].rstrip()
        avvisi.append("descrizione accorciata per far stare i crediti delle immagini, che la licenza chiede")
    return f"{desc}\n\n{c}".strip()


# ---- archivio ----
def leggi(base):
    """{numero: scelta} di fonti.json. Rovinato, o con voci strane: quelle voci non ci sono."""
    try:
        f = base / CARTELLA / ARCHIVIO
        if f.stat().st_size > 1 << 20:
            return {}
        d = json.loads(f.read_text("utf-8"))["scene"]
        return {int(k): v for k, v in d.items() if k.isdecimal() and buona(v)} if isinstance(d, dict) else {}
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return {}


def buona(v):
    if not isinstance(v, dict) or not isinstance(v.get("chiave"), str):
        return False
    if v.get("tipo") == "grafica":
        return True
    if v.get("fonte") == MIO:
        return v.get("tipo") in ("foto", "clip") and isinstance(v.get("file"), str) and bool(FILE.fullmatch(v["file"]))
    if v.get("tipo") not in ("foto", "clip") or v.get("fonte") not in FONTI or not isinstance(v.get("file"), str) or not FILE.fullmatch(v["file"]) or not all(
            isinstance(v.get(k), str) for k in ("titolo", "autore", "pagina", "licenza", "licenza_url")) or not re.fullmatch(r"https://[\w.-]{4,80}/[^\s<>]{0,400}", v["pagina"]):
        return False
    if v["fonte"] not in LIBERE:
        return True
    l = licenza("public domain" if v["licenza"] == "Pubblico dominio" else v["licenza"], v["licenza_url"] if v["licenza"].startswith("CC BY") else "")
    return bool(l) and l[2] == (v.get("credito") is True)


def attivo(base, d):
    """Il montaggio nuovo vale se il passo «immagini» e' stato fatto, o se le scene dicono cosa cercare. I progetti con lo stile loro restano com'erano."""
    if d.get("immagini") is False or d.get("sopra") or (d.get("stile") and d.get("immagini") is not True):
        return False
    return d.get("immagini") is True or (base / CARTELLA / ARCHIVIO).is_file() or any(s.get("cerca") or s.get("cerca_it") for s in d["scene"])


def file_di(base, v):
    """Il file scelto, se c'e' ed e' proprio li' dentro."""
    if not v or v["tipo"] == "grafica":
        return None
    f = base / CARTELLA / v["file"]
    return f if (base / CARTELLA).is_dir() and not (base / CARTELLA).is_symlink() and f.is_file() and not f.is_symlink() else None


# ---- tipo vero e misure, dai primi byte ----
def guarda(b, resto=None):
    """(estensione, tipo, larghezza, altezza) oppure None. Le misure delle clip le guarda il montatore.
    resto(posto, quanti) legge piu' avanti nel file: un jpg uscito da un programma di fotoritocco puo' avere le misure dopo centinaia di KB di intestazioni."""
    w = h = 0
    if b[:3] == b"\xff\xd8\xff":
        i = 2
        for _ in range(4000):                            # un file fatto apposta non ci tiene qui a lungo
            x = b[i:i + 10]
            if len(x) < 10 and resto and i < 16 << 20:
                x = resto(i, 10)
            if len(x) < 10 or x[0] != 0xFF:
                break
            m = x[1]
            if m == 0xFF:
                i += 1
                continue
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", x[5:9])
                break
            i += 2 + struct.unpack(">H", x[2:4])[0]
        tipo = "jpg"
    elif b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR":
        (w, h), tipo = struct.unpack(">II", b[16:24]), "png"
    elif b[:4] == b"RIFF" and b[8:12] == b"WEBP" and len(b) > 30:
        tipo = "webp"
        if b[12:16] == b"VP8X":
            w, h = int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1
        elif b[12:16] == b"VP8 ":
            w, h = (x & 0x3FFF for x in struct.unpack("<HH", b[26:30]))
        elif b[12:16] == b"VP8L":
            n = int.from_bytes(b[21:25], "little")
            w, h = (n & 0x3FFF) + 1, (n >> 14 & 0x3FFF) + 1
    elif b[4:8] == b"ftyp" and b[8:12] not in (b"avif", b"heic", b"mif1", b"M4A "):
        return "mp4", "clip", 0, 0
    elif b[:4] == b"\x1a\x45\xdf\xa3" and b"webm" in b[:64]:
        return "webm", "clip", 0, 0
    else:
        return None
    return (tipo, "foto", w, h) if 0 < w <= 12000 and 0 < h <= 12000 and w * h <= 60_000_000 else None


def vale(d, s, v):
    """La scelta e' ancora per questa scena? Quella messa a mano qui vale comunque: l'ha decisa una persona. Ripetuta altrove no: li' l'ha messa il programma."""
    return v["tipo"] != "grafica" and (v.get("fonte") == MIO and not v.get("ripetuta") or v["chiave"] == chiave(d, s))


def detta(s):
    """L'impronta di quello che si legge e si sente in una scena: serve a ritrovarla se il copione cambia. Le parole da cercare no: le aggiunge anche il programma."""
    return hashlib.sha256(json.dumps([s.get(k) for k in ("titolo", "sotto", "punti", "voce")], ensure_ascii=False).encode("utf-8", "replace")).hexdigest()[:12]


def candidati(d, scene, scelte, i, no=(), ci_sono=lambda v: True):
    """[(scena, voce)] che potrebbero stare anche nella scena `i`, la migliore per prima: immagini del video gia' accettate per un'altra scena.
    Prima quelle che non stanno nella scena prima o dopo, poi le meno ripetute, le guardate dall'AI, e fra queste la piu' vicina a quello che si dice qui."""
    scene = dict(scene)
    testo = lambda s: {p for x in (s.get("titolo"), s.get("voce"), s.get("cerca"), s.get("cerca_it")) if isinstance(x, str) for p in parole(x)}
    accanto, qui, buone = {scelte[j].get("file") for j in (i - 1, i + 1) if j in scelte}, testo(scene[i]), {}
    for j, v in sorted(scelte.items(), key=lambda x: (bool(x[1].get("variante")), x[0])):      # le originali per prime
        if j != i and j in scene and vale(d, scene[j], v) and v["file"] not in no and v["file"] not in buone and ci_sono(v):
            buone[v["file"]] = j, v
    usi = {f: [v.get("variante") or 0 for v in scelte.values() if v.get("file") == f] for f in buone}

    def posto(x):
        j, v = x
        lei = testo(scene[j]) | {p for k in ("titolo", "cercato", "vede") if isinstance(v.get(k), str) for p in parole(v[k])}
        return v["file"] in accanto, len(usi[v["file"]]), v["fonte"] == MIO, v.get("controllata") is not True, -len(qui & lei), -(v.get("voto") or 0), abs(i - j)
    return sorted(buone.values(), key=posto)


def ripeti(d, s, scelte, i, j, v):
    """La voce della scena `i` che riusa quella della scena `j`. Il giudizio dell'AI non si copia: era per un'altra scena. Il numero sceglie anche ingrandimento e verso del movimento: diverso da chi la usa gia'."""
    usi = {x.get("variante") or 0 for k, x in scelte.items() if k != i and x.get("file") == v["file"]}
    return {k: x for k, x in v.items() if k not in ("variante", "ripetuta", "riprova", "perche", "perche_no", "controllata", "metro", "vede", "voto", "detta", "confermare")} | {
        "chiave": chiave(d, s), "ripetuta": j, "variante": next(k for k in range(1, 999) if k not in usi)}


def ripiego(d, scene, scelte, i, no=(), ci_sono=lambda v: True):
    """La voce per una scena rimasta senza, quando non c'e' nessuno che possa guardare: None = nel video non c'e' nemmeno un'immagine."""
    scene = dict(scene)
    x = candidati(d, scene.items(), scelte, i, no, ci_sono)
    return ripeti(d, scene[i], scelte, i, *x[0]) if x else None


def spartisci(scelte, possibili):
    """{scena: file} per tutte le scene vuote insieme. possibili = {scena: [file, il migliore per primo]}. Conta prima che due scene di fila non abbiano la stessa immagine: decise una alla volta, la prima
    puo' prendersi l'unica che andava bene per la seconda. Poi le meno ripetute, poi l'ordine."""
    fissi = {i: v.get("file") for i, v in scelte.items() if i not in possibili}
    usi, r = Counter(f for f in fissi.values() if f), {}
    strade = {None: ((0, 0, 0), {})}                     # ultimo file messo -> (costo, scelte fatte): si tiene solo la strada migliore per ognuno
    prima = None
    for i in sorted(k for k in possibili if possibili[k]):
        nuove = {}
        for posto, f in enumerate(possibili[i][:12]):
            for ultimo, (c, fatte) in strade.items():
                sotto = ultimo if prima == i - 1 else fissi.get(i - 1)
                x = c[0] + (sotto == f) + (fissi.get(i + 1) == f), c[1] + usi[f] + sum(y == f for y in fatte.values()), c[2] + posto
                if f not in nuove or x < nuove[f][0]:
                    nuove[f] = x, fatte | {i: f}
        strade, prima = nuove, i
    return min(strade.values(), key=lambda x: x[0])[1]


# ---- come si mostra ----
def misure(f):
    """(larghezza, altezza, secondi) viste dopo la rotazione; None se non si apre."""
    v = (sonda(f, ["-protocol_whitelist", "file", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation:format=duration"]))
    s = (v.get("streams") or [{}])[0]
    try:
        w, h = int(s["width"]), int(s["height"])
        if any(round(float(x.get("rotation") or 0)) % 180 == 90 for x in s.get("side_data_list", [])):
            w, h = h, w
        return (w, h, float((v.get("format") or {}).get("duration") or 0)) if 0 < w <= 12000 and 0 < h <= 12000 and w * h <= 60_000_000 else None
    except (KeyError, TypeError, ValueError):
        return None


def trasparente(f):
    """La foto puo' avere parti trasparenti: sotto ci sono colori a caso, che nel video diventerebbero strisce."""
    s = (sonda(f, ["-protocol_whitelist", "file", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt"]).get("streams") or [{}])[0]
    return bool(re.match(r"rgba|bgra|argb|abgr|yuva|gbrap|ya\d|pal8", str(s.get("pix_fmt") or "")))


def posa(tipo, w, h, W, H):
    """None = riempie lo schermo; se no (larghezza, altezza) del riquadro. Mai ingrandita oltre il limite, mai con meno di due terzi dell'immagine in vista."""
    limite, r = INGRANDISCI[tipo], w / h
    k = max(W / w, H / h)
    if k <= limite and W * H / (k * k * w * h) >= VISTA:
        return None
    a = max(r * .66, .9) if r > W / H else min(r / .66, 1.4)     # forma del riquadro
    a = min(max(a, min(r, W / H)), max(r, W / H))
    fw, fh = (W, W / a) if a > W / H else (H * a, H)
    q = max(fw / w, fh / h)
    if q > limite:
        fw, fh = fw * limite / q, fh * limite / q
    return round(fw / 2) * 2, round(fh / 2) * 2


def giro(n, i, sec, forte=False):
    """Zoom e spostamento lento, a velocita' costante: `perspective` lavora su frazioni di pixel, quindi non trema. Le scene pari si avvicinano, le dispari si allontanano."""
    p = f"min(on/{n},1)"
    q = p if i % 2 == 0 else f"(1-{p})"
    if forte:                                            # grafica: gira anche un po'. Lo zoom di partenza tiene gli angoli dentro il disegno
        z, t = f"(1.27+0.2*{q})", f"(0.12*(2*{p}-1)*{1 if i % 2 else -1})"
        x = lambda a, b: f"W/2+({a}*W/2*cos({t})-({b})*H/2*sin({t}))/{z}"
        y = lambda a, b: f"H/2+({a}*W/2*sin({t})+({b})*H/2*cos({t}))/{z}"
        punti = [(x(a, b), y(a, b)) for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1))]
    else:
        z = f"(1.05+{min(.3, .028 * sec):.4f}*{q})"
        cx, cy = ((f"(0.3+0.4*{p})", f"(0.62-0.24*{p})"), (f"(0.7-0.4*{p})", f"(0.38+0.24*{p})"))[(i // 2) % 2]
        x0, y0 = f"(W-W/{z})*{cx}", f"(H-H/{z})*{cy}"
        punti = [(x0, y0), (f"{x0}+W/{z}", y0), (x0, f"{y0}+H/{z}"), (f"{x0}+W/{z}", f"{y0}+H/{z}")]
    return "perspective=" + ":".join(f"x{k}='{a}':y{k}='{b}'" for k, (a, b) in enumerate(punti)) + ":interpolation=cubic:eval=frame"


FERMA = f"loop=loop=-1:size=1:start=0,settb=1/{FPS},setpts=N,fps={FPS}"      # un fotogramma solo, ripetuto senza ricalcolarlo
TV = "scale=out_color_matrix=bt709:out_range=tv"


def _pieno(W, H, sog=None):
    """Riempie e taglia. `sog` = centro del soggetto in centesimi, da app/occhio.py: il taglio gli sta attorno invece che in mezzo."""
    dove = ""
    if isinstance(sog, list) and len(sog) == 2 and all(type(x) is int and 0 <= x <= 100 for x in sog):
        dove = f":x='clip(iw*{sog[0] / 100}-ow/2,0,iw-ow)':y='clip(ih*{sog[1] / 100}-oh/2,0,ih-oh)'"
    return f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}{dove},setsar=1"


def pezzo(v):
    """(quanta immagine si tiene, da che punto della clip): la stessa cosa in due scene non deve sembrare la stessa ripresa."""
    k = v.get("variante") if type(v.get("variante")) is int and v["variante"] > 0 else 0
    return ((.8, .75), (.68, .5), (.88, 1.), (.74, 0.))[(k - 1) % 4] if k else (1, 0. if v.get("fonte") == MIO else .25)      # la clip di chi fa il video parte dal suo inizio


def _attorno(w, h, sog, k):
    """(taglio, larghezza, altezza, soggetto) tenendo una parte k dell'immagine attorno al soggetto."""
    if k >= 1 or min(w, h) * k < 340:                    # gia' piccola: si vedrebbe sgranata, cambia solo il movimento
        return "", w, h, sog
    s = sog if isinstance(sog, list) and len(sog) == 2 and all(type(x) is int and 0 <= x <= 100 for x in sog) else [50, 50]
    da = [min(max(x / 100 - k / 2, 0), 1 - k) for x in s]
    return f"crop=iw*{k}:ih*{k}:iw*{da[0]:.4f}:ih*{da[1]:.4f},", w * k, h * k, [round((x / 100 - y) / k * 100) for x, y in zip(s, da)]


def grafo(tipo, mis, W, H, n, i, sog=None, parte=(1, .25)):
    """(argomenti prima del file, grafo che dall'ingresso 0 fa [bg]). `parte`: vedi pezzo()."""
    sec, S = n / FPS, 1.2                                # si muove su una copia piu' grande, poi si riduce: bordi netti
    sw, sh = round(W * S / 2) * 2, round(H * S / 2) * 2
    if tipo == "grafica":
        return ["-f", "image2", "-pattern_type", "none"], f"[0:v]{_pieno(sw, sh)},{TV},format=yuv444p,{FERMA},{giro(n, i, sec, True)},scale={W}:{H}:flags=bicubic[bg]"
    w, h, dura = mis
    ritaglio, w, h, sog = _attorno(w, h, sog, parte[0])
    riq = posa(tipo, w, h, W, H)
    fw, fh = riq or (W, H)
    if tipo == "foto":
        ent = ["-f", "image2", "-pattern_type", "none"]
        gw, gh = round(fw * S / 2) * 2, round(fh * S / 2) * 2
        su = f"{_pieno(gw, gh, sog)},{TV},format=yuv444p,{FERMA},{giro(n, i, sec)},scale={fw}:{fh}:flags=bicubic"
        prima, dopo = ritaglio, f",{FERMA}"
    else:
        lento = min(1.34, max(1, sec / dura)) if dura else 1       # un po' corta: si rallenta. Molto corta: ricomincia
        da = max(0, dura - sec) * parte[1]
        ent = ["-stream_loop", "-1"] * (dura * lento < sec) + ["-ss", f"{min(da, 20 if parte[0] == 1 else 120):.3f}"]
        prima, dopo = f"{ritaglio}setpts=(PTS-STARTPTS)*{lento:.4f},fps={FPS}:start_time=0,", ""
        su = f"{_pieno(fw, fh, sog)},{TV},format=yuv444p"
    if not riq:
        return ent, f"[0:v]{prima}{su}[bg]"
    # riquadro: i bordi sfumano nella stessa immagine sfocata, cosi' non si vede una cornice
    px, py, f = (W - fw) // 2, (H - fh) // 2, 150
    lati = [x for c, a, b, tot in (("X", px, px + fw, W), ("Y", py, py + fh, H)) if b - a < tot for x in (f"clip(({c}-{a})/{f},0,1)", f"clip(({b - 1}-{c})/{f},0,1)")]
    e = "255*" + "*".join(lati)
    pw, ph = round(W / 16) * 2, round(H / 16) * 2
    return ent, (f"[0:v]{prima}split[a][b];[a]{su},pad={W}:{H}:{px}:{py}[c];"
                 f"[b]{_pieno(pw, ph)},{TV},gblur=sigma=7,eq=brightness=-0.05:saturation=1.1,scale={W}:{H}:flags=bicubic,format=yuv444p{dopo}[d];"
                 f"nullsrc=s={W}x{H}:r=1:d=1,format=yuv444p,geq=lum='{e}':cb='{e}':cr='{e}',{FERMA}[m];[d][c][m]maskedmerge[bg]")


def componi(ff, tipo, f, testo, W, H, n, i, uscita, colore, mis=None, sog=None, parte=(1, .25)):
    """Una scena: lo sfondo mosso con sopra le scritte (png trasparenti, l'ultimo resta). `uscita` .jpg = un fotogramma solo."""
    ent, g = grafo(tipo, mis, W, H, n, i, sog, parte)
    if tipo == "foto" and trasparente(f):                # il trasparente diventa bianco, come per le foto caricate a mano (pannello/fotografo.py)
        g = "[0:v]format=rgba,split[za][zb];[za]drawbox=t=fill:c=white:replace=1[zc];[zc][zb]overlay=format=rgb," + g.removeprefix("[0:v]")
    g += f";[1:v]{TV},format=yuva444p[t];[bg][t]overlay=eof_action=repeat:format=yuv444,format=yuv420p[v]"
    fine = ["-frames:v", 1, "-q:v", 3] if str(uscita).endswith(".jpg") else ["-frames:v", n, "-c:v", "libx264", "-preset", "veryfast", "-crf", 16, *colore]
    ff("-protocol_whitelist", "file", *ent, "-i", f, "-framerate", FPS, "-start_number", 0, "-i", testo, "-filter_complex_threads", 4, "-filter_complex", g, "-map", "[v]", "-an", *fine, uscita)


def dissolvi(ff, prima, np, dopo, n, uscita, colore):
    """La coda di una scena (i fotogrammi in piu' dopo `np`) sfuma nella successiva, che resta lunga uguale."""
    ff("-i", prima, "-i", dopo, "-filter_complex",
       f"[0:v]trim=start_frame={np}:end_frame={np + SFUMA},setpts=PTS-STARTPTS,settb=1/{FPS},fps={FPS}[a];[1:v]trim=end_frame={n},setpts=PTS-STARTPTS,settb=1/{FPS},fps={FPS}[b];"
       f"[a][b]xfade=transition=fade:duration={SFUMA / FPS:.5f}:offset=0,format=yuv420p[v]",
       "-map", "[v]", "-frames:v", n, "-c:v", "libx264", "-preset", "veryfast", "-crf", 16, *colore, uscita)


def disegno(colore, W, H, i):
    """La pagina della scena grafica: dischi e fasce larghe nel colore del canale. Piu' grande dello schermo, poi si muove."""
    c = colore or "#ffb000"
    x, y = ((18, 78), (84, 70), (12, 30), (80, 26))[i % 4]
    r = "".join(f"<circle cx='{x}%' cy='{y}%' r='{k}vmin' fill='none' stroke='{c}' stroke-width='{9 if j % 2 else 4}vmin' opacity='{o}'/>" for j, (k, o) in enumerate(((16, .95), (32, .6), (52, .42), (75, .3), (100, .2))))
    q = "".join(f"<rect x='{100 - x + a}%' y='-40%' width='5%' height='180%' fill='{c}' opacity='{o}' transform='rotate({24 if i % 2 else -24} {W / 2} {H / 2})'/>" for a, o in ((-8, .30), (2, .18), (12, .10)))
    return (f"<!doctype html><body style='margin:0;background:color-mix(in oklab,{c} 34%,#0c1118)'><svg width='{W}' height='{H}' style='display:block;background:linear-gradient(160deg,color-mix(in oklab,{c} 52%,#0c1118),"
            f"color-mix(in oklab,{c} 20%,#0c1118))'>{q}{r}</svg>")


class Sfondi:
    """Tutto quello che serve a studio.monta per le scene con lo sfondo."""
    def __init__(self, base, d, tmp, ff, colore):
        self.base, self.d, self.tmp, self.ff, self.colore, self.uno = base, d, tmp, ff, colore, threading.Lock()
        self.scelte, self.lavori, self.usate, self.lunghe, self.avvisi, self.rotte = leggi(base), [], {}, {}, [], set()
        self.cercate = bool(self.scelte)

    def scelta(self, i, s):
        """(tipo, file, misure, voce): la foto o la clip della scena, oppure la grafica."""
        v = self.scelte.get(i)
        f = file_di(self.base, v) if s["tipo"] != "codice" and v and vale(self.d, s, v) else None
        m = misure(f) if f else None
        if not m and s["tipo"] != "codice" and self.cercate:
            if v and v["tipo"] != "grafica":
                perche = "immagine mancante, rovinata o scelta per altre parole"
                f and self.rotte.add(v["file"])          # c'e' e non si apre: non va bene nemmeno altrove
            else:
                perche = "senza immagine"
            if x := self.altra(i, perche):
                return x
            self.avvisi.append(f"scena {i}: {perche}, uso la grafica. Rilanciare «immagini»")
        return (v["tipo"], f, m, v) if m else ("grafica", None, None, None)

    def altra(self, i, perche="immagine rovinata"):
        """La sua non c'e' o non si apre: un'altra immagine del video, prima della grafica. None se non ce n'e'."""
        while v := ripiego(self.d, enumerate(self.d["scene"], 1), self.scelte, i, self.rotte, lambda v: file_di(self.base, v)):
            if m := misure(file_di(self.base, v)):
                self.avvisi.append(f"scena {i}: {perche}, uso quella della scena {v['ripetuta']}. Rilanciare «immagini»")
                self.scelte[i] = v                       # chi viene dopo sa che questa e' gia' ripetuta
                return v["tipo"], file_di(self.base, v), m, v
            self.rotte.add(v["file"])
        return None

    def grafica(self, br, i, W, H):
        f = f"{self.tmp}/g{i}_{W}.png"
        pg = br.new_page(viewport={"width": round(W * 1.2), "height": round(H * 1.2)})
        pg.set_content(disegno(self.d.get("colore"), round(W * 1.2), round(H * 1.2), i))
        scatta(pg, path=f); pg.close()
        return f

    def scena(self, br, pg, i, s, n, animati, W, H):
        """Fotografa le scritte e mette in lista il lavoro. Torna il nome del pezzo finito."""
        for k in range(min(n, animati)):
            pg.evaluate("t=>disegna(t)", k / FPS)
            scatta(pg, path=f"{self.tmp}/t{i}_{k:05}.png", omit_background=True)
        # la grafica di riserva si disegna sempre: se una foto non si apre a meta' lavoro, il browser non c'e' piu'
        self.lavori.append((i, n, self.scelta(i, s), self.grafica(br, i, W, H), W, H))
        self.lunghe[i] = n
        return f"{self.tmp}/{i:03}.mp4"

    def _fai(self, x):
        i, n, (tipo, f, m, v), riserva, W, H = x
        testo, fuori, tutti = f"{self.tmp}/t{i}_%05d.png", f"{self.tmp}/e{i}.mp4", n + SFUMA
        while f:
            try:
                componi(self.ff, tipo, f, testo, W, H, tutti, i, fuori, self.colore, m, v.get("soggetto"), pezzo(v))
                if abs((misure(fuori) or (0, 0, 0))[2] - tutti / FPS) > .2:
                    raise Errore("sfondo piu' corto della scena")
                self.usate[i] = v
                return
            except Errore:
                with self.uno:
                    self.rotte.add(v["file"])
                    x = self.altra(i)
                if not x:
                    self.avvisi.append(f"scena {i}: {v['file']} non si apre, uso la grafica")
                tipo, f, m, v = x or ("grafica", None, None, None)
        componi(self.ff, "grafica", riserva, testo, W, H, tutti, i, fuori, self.colore)

    def monta(self, pool):
        """Compone tutto, poi le dissolvenze fra scene vicine."""
        list(pool.map(self._fai, self.lavori))

        def unisci(i):
            n = self.lunghe[i]
            if i - 1 in self.lunghe:
                return dissolvi(self.ff, f"{self.tmp}/e{i - 1}.mp4", self.lunghe[i - 1], f"{self.tmp}/e{i}.mp4", n, f"{self.tmp}/{i:03}.mp4", self.colore)
            self.ff("-i", f"{self.tmp}/e{i}.mp4", "-frames:v", n, "-c:v", "libx264", "-preset", "veryfast", "-crf", 16, *self.colore, f"{self.tmp}/{i:03}.mp4")
        list(pool.map(unisci, self.lunghe))

    def vuote(self):
        """Le scene finite davvero con la sola grafica, viste a montaggio finito: vanno in scheda.json, cosi' la pagina non si fida di quello che era stato scelto prima."""
        return sorted(i for i in self.lunghe if i not in self.usate and self.d["scene"][i - 1]["tipo"] != "codice")

    def miniatura(self, br, pg, W, H, uscita):
        """La prima foto o clip del video dietro il titolo."""
        scatta(pg, path=f"{self.tmp}/m_00000.png", omit_background=True)
        for i in sorted(self.usate):
            v = self.usate[i]
            f = file_di(self.base, v)
            try:
                return componi(self.ff, v["tipo"], f, f"{self.tmp}/m_%05d.png", W, H, 60, i, uscita, self.colore, misure(f), v.get("soggetto"), pezzo(v))
            except Errore:
                continue
        componi(self.ff, "grafica", self.grafica(br, 0, W, H), f"{self.tmp}/m_%05d.png", W, H, 60, 0, uscita, self.colore)
