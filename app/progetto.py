"""Legge e controlla progetti/<nome>/video.json."""
import json, os, re, stat, subprocess
from pathlib import Path

PROGETTI, USCITE = Path(os.environ.get("PROGETTI", "/progetti")), Path(os.environ.get("USCITE", "/uscite"))


def accoda(f):
    """Un file di uscite/ aperto per aggiungere in fondo. Li' scrive anche il montatore: mai un collegamento, e mai fermi ad aspettare su una coda messa al suo posto."""
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), 0o644)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise OSError(f"{Path(f).name}: non e' un file normale")
    return os.fdopen(fd, "a", encoding="utf-8")


CONTI = os.environ.get("CONTI")           # registri delle spese: cartella loro, che il montatore non vede. Senza, stanno in uscite/


def conti():
    return Path(CONTI) if CONTI else USCITE


def dimenticati():
    """Registri rimasti nella cartella di prima: chi conta in conti/ non li vede, e i tetti partirebbero da zero."""
    return [n for n in ("gemini_uso.jsonl", "ai_uso.jsonl") if (USCITE / n).exists()] if CONTI else []


def rovinato(f):
    """Un registro delle spese a cui mancano troppe righe conta meno del vero: con una chiave a pagamento allora non si parte. Uno spegnimento a meta'
    lascia una riga spezzata: fino a tre si tollerano, una lunga no, ne nasconde tante."""
    try:
        righe = [x.strip("\0 ") for x in f.read_text("utf-8", errors="replace").splitlines()]
    except FileNotFoundError:
        return False
    male = []
    for x in filter(None, righe):
        try:
            isinstance(json.loads(x), dict) or male.append(x)
        except (ValueError, RecursionError):
            male.append(x)
    return len(male) > 3 or any(len(x) > 1000 for x in male)


FORMATI = {"short": (1080, 1920), "lungo": (1920, 1080)}
TIPI = {"titolo", "elenco", "codice", "clip", "immagine", "battuta"}


COMUNI = {"tipo", "voce", "audio", "secondi", "capitolo"}
CHIAVI = {"titolo": {"titolo", "sotto", "figura", "cerca", "cerca_it"}, "elenco": {"titolo", "punti", "figura", "quando", "cerca", "cerca_it"}, "codice": {"titolo", "codice", "figura"},
          "clip": {"file", "scritta", "da", "a", "velocita", "copri"}, "immagine": {"file", "scritta", "copri"}, "battuta": {"da"}}
TESTATA = {"tema", "formato", "lingua", "titolo", "descrizione", "tag", "categoria", "colore", "voce", "musica", "volume_musica", "miniatura",
           "sottotitoli_video", "per_bambini", "scene", "sopra", "volume_originale", "fermo", "stile", "movimento", "logo", "immagini", "titolo_video", "invito"}


LIBRERIA = re.compile(r"libreria:[0-9a-f]{16}")          # musica scelta dalla libreria della dashboard, non un file del progetto


class Errore(Exception):
    pass


def cartella(nome):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}", nome):
        raise Errore(f"nome progetto non valido: {nome!r} (solo a-z 0-9 _ -)")
    return PROGETTI / nome


def interno(base, nome):
    """File del progetto: mai fuori dalla sua cartella."""
    p = (base / nome).resolve()
    if not p.is_relative_to(base.resolve()):
        raise Errore(f"file fuori dal progetto: {nome}")
    try:
        if p.is_file():
            return p
        c = next((x.name for x in p.parent.iterdir() if x.name.casefold() == p.name.casefold()), None)
    except OSError:
        c = None
    raise Errore(f"file mancante: {nome}" + (f" (c'e' «{c}»: maiuscole e minuscole contano)" if c else ""))


def brano(base, d):
    """Il file della musica del video: della libreria, o del progetto."""
    m = d["musica"]
    if not LIBRERIA.fullmatch(m):
        return interno(base, m)
    f = Path(os.environ.get("MUSICA", "/musica")) / f"{m[9:]}.m4a"
    if f.is_symlink() or not f.is_file():
        raise Errore("la musica scelta non e' piu' nella libreria: sceglierne un'altra in «Scrivi»")
    return f


def sonda(p, cosa):
    r = subprocess.run(["ffprobe", "-v", "error", *cosa, "-of", "json", str(p)], capture_output=True, text=True)
    try:
        return json.loads(r.stdout or "{}")
    except ValueError:
        return {}


def durata(p):
    try:
        return float(sonda(p, ["-show_entries", "format=duration"])["format"]["duration"])
    except (KeyError, ValueError):
        raise Errore(f"video illeggibile: {p.name}")


def durata_video(p):
    """Solo la traccia video: l'audio puo' essere piu' lungo."""
    v = (sonda(p, ["-select_streams", "v:0", "-show_entries", "stream=duration"]).get("streams") or [{}])[0].get("duration")
    try:
        return float(v)
    except (TypeError, ValueError):
        return durata(p)


def ferma_misura(p):
    """Telefono girato durante la ripresa: «copri» scoprirebbe i dati e i tempi salterebbero."""
    f = sonda(p, ["-select_streams", "v:0", "-skip_frame", "nokey", "-show_entries", "frame=width,height"]).get("frames", [])
    if len({(x.get("width"), x.get("height")) for x in f}) > 1:
        raise Errore(f"{p.name}: schermo girato a metà ripresa, dividerla in due clip")


def immagine(p):
    if p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        raise Errore(f"{p.name}: immagine png, jpg o webp")


def _testo(x, dove, massimo=5000):
    if not isinstance(x, str) or len(x) > massimo:
        raise Errore(f"{dove}: serve un testo")


def _numero(d, k, dove, minimo, massimo):
    x = d.get(k)
    if x is None and k not in d:
        return
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not minimo <= x <= massimo:      # nan e infinito non passano il confronto
        raise Errore(f"{dove}: {k} deve essere un numero fra {minimo} e {massimo}")


def _chiavi(d, ammesse, dove):
    if not isinstance(d, dict):
        raise Errore(f"{dove}: struttura non valida")
    if set(d) - ammesse:
        raise Errore(f"{dove}: voci sconosciute {', '.join(sorted(set(d) - ammesse))}")


def leggi(nome):
    base = cartella(nome)
    try:
        d = json.loads((base / "video.json").read_text("utf-8"))
    except FileNotFoundError:
        raise Errore(f"manca {base}/video.json")
    except ValueError as e:
        raise Errore(f"video.json non valido: {e}")
    _chiavi(d, TESTATA, "video.json")
    if d.get("tema") is not None and not (isinstance(d["tema"], str) and re.fullmatch(r"[a-z][a-z0-9_]{1,24}", d["tema"])):      # come pannello/temi.py
        raise Errore("tema: non valido")
    if d.get("formato") not in FORMATI:
        raise Errore("formato: short oppure lungo")
    for k in ("titolo", "descrizione", "lingua", "colore", "voce", "musica", "sopra", "stile"):
        if d.get(k) is not None:
            _testo(d[k], k)
    t = d.get("titolo") or ""
    if not t.strip() or len(t) > 100 or re.search("[<>]", t):
        raise Errore("titolo: da 1 a 100 caratteri, senza < >")
    if re.search("[<>]", d.get("descrizione") or "") or len((d.get("descrizione") or "").encode()) > 5000:
        raise Errore("descrizione: YouTube rifiuta < > e oltre 5000 byte")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", d.get("colore") or "#000000"):
        raise Errore("colore: come #ffb000")
    if "lingua" in d and not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]+)*", d["lingua"] or ""):
        raise Errore("lingua: sigla come it, en, pt-BR")
    if "categoria" in d and (isinstance(d["categoria"], bool) or not re.fullmatch(r"[0-9]{1,3}", str(d["categoria"]))):
        raise Errore("categoria: il numero di YouTube, per esempio 28")
    tag = d.get("tag", [])
    if not isinstance(tag, list) or not all(isinstance(x, str) for x in tag) or sum(len(x) + 3 for x in tag) > 500 or any(re.search("[<>]", x) for x in tag):
        raise Errore("tag: elenco di testi, al massimo 500 caratteri in tutto, senza < >")
    for k in ("volume_musica", "volume_originale"):
        _numero(d, k, "video.json", 0, 2)
    _numero(d, "fermo", "video.json", 0, 43200)
    if "miniatura" in d:
        _chiavi(d["miniatura"], {"titolo", "sotto", "file"}, "miniatura")
        for k, x in d["miniatura"].items():
            _testo(x, f"miniatura {k}", 200)
        if "file" in d["miniatura"]:
            immagine(interno(base, d["miniatura"]["file"]))
    for k in ("movimento", "per_bambini", "sottotitoli_video", "logo", "immagini", "titolo_video", "invito"):
        if not isinstance(d.get(k, False), bool):
            raise Errore(f"{k}: true oppure false")
    if d.get("stile") and interno(base, d["stile"]).suffix.lower() != ".css":
        raise Errore("stile: un file .css del progetto")
    if not isinstance(d.get("scene"), list) or not d["scene"]:
        raise Errore("nessuna scena")
    for i, s in enumerate(d["scene"], 1):
        q = f"scena {i}"
        if not isinstance(s, dict) or s.get("tipo") not in TIPI:
            raise Errore(f"{q}: tipo fra {', '.join(sorted(TIPI))}")
        _chiavi(s, COMUNI | CHIAVI[s["tipo"]], q)
        for k in ("titolo", "sotto", "codice", "scritta", "voce", "capitolo", "audio", "file", "figura"):
            if k in s:
                _testo(s[k], f"{q}, {k}")
        for k in ("cerca", "cerca_it"):
            if k in s:
                _testo(s[k], f"{q}, {k}", 200)
        if "punti" in s and (not isinstance(s["punti"], list) or not all(isinstance(x, str) for x in s["punti"])):
            raise Errore(f"{q}: punti = elenco di testi")
        if "quando" in s:
            w = s["quando"]
            if not isinstance(w, list) or not all(isinstance(x, str) and x for x in w) or len(w) != len(s.get("punti", [])):
                raise Errore(f"{q}: quando = parole della voce, una per punto")
            pos = [s.get("voce", "").strip().find(x) for x in w]
            if -1 in pos or pos != sorted(set(pos)):
                raise Errore(f"{q}: quando: parole non trovate nella voce, o non in ordine")
        _numero(s, "secondi", q, 0.1, 3600)
        _numero(s, "da", q, 0, 43200)
        _numero(s, "a", q, 0, 43200)
        _numero(s, "velocita", q, 0.25, 20)
        if s["tipo"] in ("clip", "immagine"):
            f = interno(base, s.get("file") or "")
            if s["tipo"] == "immagine":
                immagine(f)
            if s["tipo"] == "clip":
                da, a, tot = s.get("da", 0), s.get("a"), durata(f)
                if da >= tot or (a is not None and not da < a <= tot + 0.1):
                    raise Errore(f"{q}: taglio fuori dalla ripresa ({tot:.1f}s)")
                ferma_misura(f)
        if s.get("figura"):
            if d["formato"] == "short":
                raise Errore(f"{q}: figura solo nel formato lungo")
            immagine(interno(base, s["figura"]))
        if s.get("audio"):
            interno(base, s["audio"])
        c = s.get("copri", [])
        if not isinstance(c, list) or not all(isinstance(r, list) and len(r) == 4 and all(
                isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1 for v in r) for r in c):
            raise Errore(f"{q}: copri = [[x, y, larghezza, altezza]] fra 0 e 1")
    if d.get("sopra"):
        f = interno(base, d["sopra"])
        if d.get("musica") or d.get("sottotitoli_video"):
            raise Errore("con «sopra» musica e sottotitoli_video non valgono: vanno già dentro il video")
        v = (sonda(f, ["-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation"]).get("streams") or [{}])[0]
        if any(round(float(x.get("rotation") or 0)) % 180 == 90 for x in v.get("side_data_list", [])):    # telefono: il verso sta nei metadati
            v["width"], v["height"] = v["height"], v["width"]
        if v.get("width") and (v["height"] > v["width"]) != (d["formato"] == "short"):
            raise Errore("«sopra»: video verticale = formato short, orizzontale = lungo")
        da = [s.get("da") for s in d["scene"]]
        if any(s["tipo"] != "battuta" or not s.get("voce", "").strip() for s in d["scene"]) or None in da or da != sorted(da):
            raise Errore("con «sopra» servono solo scene «battuta» con voce e da (secondi), in ordine")
    elif any(s["tipo"] == "battuta" for s in d["scene"]):
        raise Errore("«battuta» vale solo con «sopra» (video già fatto)")
    if d.get("musica") and not LIBRERIA.fullmatch(d["musica"]):      # quella della libreria si cerca al montaggio: qui puo' non vedersi
        interno(base, d["musica"])
    return base, d
