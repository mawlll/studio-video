"""Cartelle del PC scelte dall'utente («avvia cartelle aggiungi»), montate in sola lettura sotto /cartelle/<nome>.
Qui si elencano, si cercano e si COPIANO file in progetti/<nome>: il montaggio lavora sempre e solo sulle copie.
La dashboard non vede queste cartelle: le legge solo «studio».

  avvia esegui studio cartelle elenco [<cartella>[/<percorso>]] [--da N]
  avvia esegui studio cartelle cerca <testo> [--in <cartella>]
  avvia esegui studio cartelle copia <progetto> <cartella>/<percorso> [...]
Con --json davanti: una riga JSON {"ok": true, ...} oppure {"ok": false, "errore"}. Uscita 0 o 1.
Con --dentro davanti gli argomenti arrivano da stdin come elenco JSON: nessun nome di file nella riga di comando.

Difese: ogni pezzo della strada si apre da solo, partendo dal precedente e senza seguire collegamenti; solo file normali con
estensione multimediale e contenuto dello stesso genere; tetti a voci, profondita', tempo e byte."""
import argparse, contextlib, errno, fcntl, json, os, re, secrets, stat, subprocess, sys, time, unicodedata
from pathlib import Path
import progetto
from progetto import Errore

RADICE = Path(os.environ.get("CARTELLE", "/cartelle"))
GENERI = {"audio": {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus"},
          "video": {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"},
          "foto": {".png", ".jpg", ".jpeg", ".webp"}}
GENERE = {e: g for g, x in GENERI.items() for e in x}
CARTELLA = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,39}")          # come nome_buono in avvia.sh
VOCI, PROFONDO, PAGINA, SECONDI = 20000, 8, 200, 20          # voci guardate per richiesta, livelli, righe date, tempo
FILE_MAX, PROGETTO_MAX, LIBERI = 8 << 30, 40 << 30, 2 << 30  # byte: un file, tutto il progetto, spazio da lasciare libero
COPIE = 50                                                   # file per richiesta
PEZZO = 1 << 20
# segni che non si vedono o girano il testo: nel nome mostrato diventano spazi
STRANI = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")
VIETATI = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")   # controlli e byte che non sono testo: voce saltata
STACCATA = {errno.EIO, errno.ENOTCONN, errno.ESTALE, errno.ENODEV, errno.ENXIO, errno.EHOSTDOWN, errno.EHOSTUNREACH, errno.ETIMEDOUT, errno.ENOMEDIUM}
CONTENITORI = "mov,mp4,matroska,webm,avi,mp3,wav,w64,flac,ogg,aac"       # niente elenchi (m3u8, concat): aprirebbero altri file


def _nfc(x):
    return unicodedata.normalize("NFC", x)


def _piatto(x):
    """Per cercare: senza accenti ne' maiuscole."""
    return "".join(c for c in unicodedata.normalize("NFKD", x) if not unicodedata.combining(c)).casefold()


def mostra(x):
    return STRANI.sub(" ", _nfc(x))[:200]


def _guaio(e, cosa):
    if isinstance(e, PermissionError) or e.errno in (errno.EACCES, errno.EPERM):
        return Errore(f"{cosa}: il sistema non lascia leggere")
    if e.errno in STACCATA:
        return Errore(f"{cosa}: disco staccato o rete assente")
    if e.errno in (errno.ELOOP, errno.ENOTDIR):
        return Errore(f"{cosa}: e' un collegamento o non e' una cartella, non si apre")
    if e.errno == errno.ENOENT:
        return Errore(f"{cosa}: non c'e' (piu')")
    return Errore(f"{cosa}: lettura non riuscita ({errno.errorcode.get(e.errno, e.errno)})")


def _pezzi(percorso):
    """«cartella/a/b» -> pezzi sicuri. Il resto lo fa _apri: anche un pezzo buono non puo' essere un collegamento."""
    if not isinstance(percorso, str) or len(percorso) > 4096:
        raise Errore("percorso non valido")
    p = percorso.split("/")
    if not CARTELLA.fullmatch(p[0]) or any(x in ("", ".", "..") or VIETATI.search(x) or len(x) > 255 for x in p[1:]):
        raise Errore("percorso non valido")
    if len(p) > PROFONDO + 2:
        raise Errore(f"troppo in profondita': al massimo {PROFONDO} cartelle")
    return p


def _apri1(nome, dove, cartella):
    # O_NONBLOCK: una fifo con nome da video non blocca nessuno
    return os.open(nome, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | (os.O_DIRECTORY if cartella else os.O_NONBLOCK), dir_fd=dove)


@contextlib.contextmanager
def _apri(pezzi, cartella):
    """Descrittore dell'ultimo pezzo. Il Mac scrive gli accenti staccati (NFD): se il nome esatto manca si cerca lo stesso nome in NFC."""
    fd = None
    try:
        try:
            fd = _apri1(RADICE, None, True)
            for i, x in enumerate(pezzi):
                c = cartella or i < len(pezzi) - 1
                try:
                    nuovo = _apri1(x, fd, c)
                except FileNotFoundError:
                    with os.scandir(fd) as s:
                        g = next((v.name for _, v in zip(range(VOCI), s) if _nfc(v.name) == _nfc(x)), None)
                    if g is None or i == 0:
                        raise
                    nuovo = _apri1(g, fd, c)
                os.close(fd)
                fd = nuovo
        except OSError as e:
            if e.errno == errno.ENOENT and (fd is None or i == 0):
                raise Errore(f"cartella «{mostra(pezzi[0]) if pezzi else ''}» non collegata o disco staccato: rilanciare «avvia»")
            raise _guaio(e, mostra(pezzi[-1]) if pezzi else "cartelle")
        yield fd
    finally:
        if fd is not None:
            os.close(fd)


def scelte():
    try:
        return sorted(x.name for x in os.scandir(RADICE) if CARTELLA.fullmatch(x.name) and x.is_dir(follow_symlinks=False))
    except FileNotFoundError:
        return []
    except OSError as e:
        raise _guaio(e, "cartelle")


class _Conto:
    """Tetti di una richiesta sola."""
    def __init__(self):
        self.voci, self.fine, self.saltati, self.troncato = 0, time.monotonic() + SECONDI, 0, False

    def pieno(self):
        self.voci += 1
        if self.voci > VOCI or time.monotonic() > self.fine:
            self.troncato = True
        return self.troncato


def _voci(fd, strada, conto):
    """Le voci buone di una cartella aperta. Saltate e contate: nomi impossibili, collegamenti, file speciali o illeggibili."""
    r = []
    with os.scandir(fd) as s:
        for v in s:
            if conto.pieno():
                break
            est = os.path.splitext(v.name)[1].lower()
            if v.name.startswith((".", "$")) or VIETATI.search(v.name):     # .DS_Store, ._foto.jpg del Mac, $RECYCLE.BIN
                conto.saltati += bool(VIETATI.search(v.name))
                continue
            try:
                if v.is_dir(follow_symlinks=False):
                    r.append({"percorso": f"{strada}/{v.name}", "nome": mostra(v.name), "genere": "cartella"})
                elif est in GENERE:
                    st = v.stat(follow_symlinks=False)
                    if not stat.S_ISREG(st.st_mode):
                        conto.saltati += 1
                        continue
                    r.append({"percorso": f"{strada}/{v.name}", "nome": mostra(v.name), "genere": GENERE[est], "byte": st.st_size,
                              "modificato": int(st.st_mtime)})
            except OSError:
                conto.saltati += 1
    return sorted(r, key=lambda x: (x["genere"] != "cartella", _piatto(x["nome"]), x["percorso"]))


def elenco(percorso="", da=0):
    """Senza percorso: le cartelle scelte. Altrimenti sottocartelle e file di un livello, PAGINA per volta."""
    if not percorso:
        return {"voci": [{"percorso": x, "nome": x, "genere": "cartella"} for x in scelte()], "totale": len(scelte()), "saltati": 0, "troncato": False}
    conto, p = _Conto(), _pezzi(percorso)
    with _apri(p, True) as fd:
        try:
            v = _voci(fd, "/".join(p), conto)
        except OSError as e:
            raise _guaio(e, mostra(p[-1]))
    da = max(0, int(da))
    return {"voci": v[da:da + PAGINA], "totale": len(v), "saltati": conto.saltati, "troncato": conto.troncato}


def cerca(testo, dove=None):
    """Tutte le parole nel nome del file, senza badare ad accenti e maiuscole."""
    parole = _piatto(testo).split() if isinstance(testo, str) and len(testo) <= 200 else []
    if not parole:
        raise Errore("scrivere cosa cercare")
    conto, trovati, chiuse = _Conto(), [], []
    fila = [_pezzi(dove)] if dove else [[x] for x in scelte()]
    while fila and not conto.troncato:
        p = fila.pop(0)
        try:
            with _apri(p, True) as fd:
                v = _voci(fd, "/".join(p), conto)
        except (Errore, OSError):                        # una cartella chiusa o un disco staccato non fermano le altre
            conto.saltati += 1
            chiuse += [p[0]] if len(p) == 1 else []
            continue
        for x in v:
            if x["genere"] == "cartella":
                if len(p) <= PROFONDO:
                    fila.append(x["percorso"].split("/"))
                else:
                    conto.troncato = True
            elif all(k in _piatto(x["nome"]) for k in parole):
                trovati.append(x)
    return {"voci": trovati[:PAGINA], "totale": len(trovati), "saltati": conto.saltati, "troncato": conto.troncato, "chiuse": chiuse}


# ---- copia ----

def _nome(originale):
    """Nome semplice, uguale su tutti i sistemi: serve anche dentro video.json."""
    base, est = os.path.splitext(originale)
    b = re.sub(r"[^a-z0-9]+", "_", _piatto(base)).strip("_")[:60] or "file"
    return b + "_f" * (b in {"con", "prn", "aux", "nul"} or bool(re.fullmatch(r"(com|lpt)\d", b))), est.lower()


def _controlla(p, genere):
    """Il contenuto deve essere del genere detto dall'estensione: un elenco m3u8 rinominato .mp4 farebbe aprire altri file a ffmpeg."""
    if genere == "foto":
        with open(p, "rb") as f:
            t = f.read(12)
        if not (t.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")) or t[:4] == b"RIFF" and t[8:] == b"WEBP"):
            raise Errore("non e' un'immagine png, jpg o webp")
        return
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-format_whitelist", CONTENITORI, "-show_entries",
                            "stream=codec_type:stream_disposition=attached_pic", "-of", "json", f"file:{p}"], capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
        s = {x.get("codec_type") for x in json.loads(r.stdout or b"{}").get("streams", []) if not x.get("disposition", {}).get("attached_pic")}
    except (subprocess.TimeoutExpired, ValueError):
        s = set()
    if genere not in s:
        raise Errore(f"dentro non c'e' {genere}, o il file e' rovinato")


def _occupato(b):
    tot = 0
    for su, _, file in os.walk(b, followlinks=False):
        for x in file:
            with contextlib.suppress(OSError):
                tot += os.lstat(os.path.join(su, x)).st_size
    return tot


def _uguali(a, b):
    with open(a, "rb") as x, open(b, "rb") as y:
        while True:
            m, n = x.read(PEZZO), y.read(PEZZO)
            if m != n:
                return False
            if not m:
                return True


def _una(pezzi, base, avanza):
    genere = GENERE.get(os.path.splitext(pezzi[-1])[1].lower())
    if len(pezzi) < 2 or not genere:
        raise Errore(f"{mostra(pezzi[-1])}: solo musica, video e foto ({' '.join(sorted(GENERE))})")
    parte = base / f".copia-{secrets.token_hex(6)}.part"
    chi = mostra(pezzi[-1])
    try:
        with _apri(pezzi, False) as fd:
            s = os.fstat(fd)
            if not stat.S_ISREG(s.st_mode):
                raise Errore(f"{chi}: non e' un file normale")
            if not s.st_size:
                raise Errore(f"{chi}: file vuoto")
            if s.st_size > FILE_MAX:
                raise Errore(f"{chi}: troppo grande ({s.st_size >> 20} MB, massimo {FILE_MAX >> 20})")
            if _occupato(base) + s.st_size > PROGETTO_MAX:
                raise Errore(f"{chi}: il progetto supererebbe {PROGETTO_MAX >> 30} GB")
            v = os.statvfs(base)
            if v.f_bavail * v.f_frsize - s.st_size < LIBERI:
                raise Errore(f"{chi}: disco quasi pieno")
            fatti = 0
            with os.fdopen(os.open(parte, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644), "wb") as f:
                while True:
                    try:
                        b = os.read(fd, PEZZO)
                    except OSError as e:
                        raise _guaio(e, chi)
                    if not b:
                        break
                    fatti += len(b)
                    if fatti > s.st_size:
                        break
                    f.write(b)
                    avanza(len(b))
            ora = os.fstat(fd)
            if fatti != s.st_size or (ora.st_size, ora.st_mtime_ns) != (s.st_size, s.st_mtime_ns):
                raise Errore(f"{chi}: e' cambiato durante la copia, riprovare")
        try:
            _controlla(parte, genere)
        except Errore as e:
            raise Errore(f"{chi}: {e}")
        n, est = _nome(pezzi[-1])
        for k in range(1, 1000):
            q = base / (f"{n}{est}" if k == 1 else f"{n}_{k}{est}")
            if not os.path.lexists(q):
                parte.rename(q)
                return {"file": q.name, "da": "/".join(pezzi), "genere": genere, "byte": fatti, "nuovo": True}
            if q.is_file() and not q.is_symlink() and q.stat().st_size == fatti and _uguali(q, parte):
                return {"file": q.name, "da": "/".join(pezzi), "genere": genere, "byte": fatti, "nuovo": False}
        raise Errore(f"{chi}: troppi file con lo stesso nome")
    except OSError as e:
        raise Errore(f"{chi}: copia non riuscita ({errno.errorcode.get(e.errno, e.errno)})")
    finally:
        parte.unlink(missing_ok=True)


def copia(nome, percorsi, avanza=lambda byte: None):
    """Copia nel progetto. Mai sopra un file che c'e': stesso contenuto = non si ricopia, diverso = nome_2. Un file sbagliato non ferma gli altri."""
    base = progetto.cartella(nome)
    if not base.is_dir() or base.is_symlink():
        raise Errore(f"progetto mancante: {nome}")
    if not isinstance(percorsi, list) or not 1 <= len(percorsi) <= COPIE:
        raise Errore(f"da 1 a {COPIE} file per volta")
    tutti = [_pezzi(x) for x in percorsi]
    try:
        blocco = open(base / ".copia.blocco", "a")
    except OSError as e:
        raise _guaio(e, f"progetto {nome}")
    with blocco:
        fcntl.flock(blocco, fcntl.LOCK_EX)
        for x in base.glob(".copia-*.part"):             # resti di una copia uccisa a meta'
            x.unlink(missing_ok=True)
        fatti, errori = [], []
        for p in tutti:
            try:
                fatti.append(_una(p, base, avanza))
            except Errore as e:
                errori.append(str(e))
    return {"copiati": fatti, "errori": errori}


def main():
    a = sys.argv[1:]
    js = "--json" in a[:2]
    if "--dentro" in a[:2]:
        a = a[:a.index("--dentro")] + [str(x) for x in json.loads(sys.stdin.read(1 << 20))]
    p = argparse.ArgumentParser(prog="cartelle")
    p.add_argument("--json", action="store_true")
    q = p.add_subparsers(dest="c", required=True)
    x = q.add_parser("elenco"); x.add_argument("percorso", nargs="?", default=""); x.add_argument("--da", type=int, default=0)
    x = q.add_parser("cerca"); x.add_argument("testo"); x.add_argument("--in", dest="dove")
    x = q.add_parser("copia"); x.add_argument("progetto"); x.add_argument("percorsi", nargs="+")
    a = p.parse_args(a)
    try:
        r = elenco(a.percorso, a.da) if a.c == "elenco" else cerca(a.testo, a.dove) if a.c == "cerca" else copia(a.progetto, a.percorsi)
    except Errore as e:
        if js:
            print(json.dumps({"ok": False, "errore": str(e)}, ensure_ascii=False))
            sys.exit(1)
        sys.exit(f"ERRORE: {e}")
    male = a.c == "copia" and not r["copiati"]
    if js:
        print(json.dumps({"ok": not male} | r | ({"errore": r["errori"][0]} if male else {}), ensure_ascii=False))
    elif a.c == "copia":
        for x in r["copiati"]:
            print(f"{'copiato' if x['nuovo'] else "c'era gia'"}: progetti/{a.progetto}/{x['file']}")
        for x in r["errori"]:
            print("ERRORE:", x)
    else:
        for x in r["voci"]:
            print(f"{x['genere']:9}{x.get('byte', 0) >> 20:>7} MB  {STRANI.sub('?', x['percorso'])}" if "byte" in x else f"{'cartella':9}{'':10}  {STRANI.sub('?', x['percorso'])}")
        print(f"{r['totale']} voci" + (f", mostrate {len(r['voci'])}" if len(r["voci"]) < r["totale"] else "") + (f", saltate {r['saltati']}" if r["saltati"] else "")
              + (", elenco incompleto (tetto di voci, tempo o profondita')" if r["troncato"] else "") + (f", non raggiungibili: {' '.join(r['chiuse'])}" if r.get("chiuse") else ""))
        if not r["voci"] and a.c == "elenco" and not a.percorso:
            print("Nessuna cartella scelta: avvia cartelle aggiungi")
    sys.exit(1 if male or a.c == "copia" and r["errori"] else 0)


if __name__ == "__main__":
    main()
