"""Chi apre le foto e le clip, lato montatore: senza rete ne' segreti. Tre lavori, chiesti da app/immagini.py in coda/montaggio/foto/<id>.json, elenco chiuso:
  {"cosa": "mini", "progetto", "file"}     la miniatura di un file gia' scaricato in progetti/<progetto>/immagini/, quando la fonte non la da'
  {"cosa": "prova", "progetto", "file"}    un file gia' scaricato si apre davvero? Risponde anche {"apre"}: false solo se e' il file a essere rovinato
  {"cosa": "mio", "materiale"}             una foto o una clip caricata dalla pagina, coda/materiale/<materiale>.file: si rifa' da capo (jpg o mp4), girata giusta, senza posizione ne' altri dati
Risponde con <id>.esito {"ok", "testo", "larghezza", "altezza", "secondi"} e accanto <id>.mini.jpg e <id>.mio. Il tipo lo dicono i byte, mai il nome; prima di aprire si guardano le misure
scritte nel file, e il decodificatore e' uno solo, quello di quel tipo. Gira in un filo suo."""
import json, os, sys, threading, time
import canale_comune as cc
from avvisi import log
from comune import FOTO_CLIP, FOTO_PESO, FOTO_SECONDI, HEIC, MATERIALE, MONTAGGIO, NOME, PROGETTI, RICHIESTA, Rotto, apri, file_vero, leggi_json, scrivi_json
from musicista import No, _lancia
sys.path += [os.environ.get("APP", "/app"), "/app"]
import sfondi

QUI = MONTAGGIO / "foto"
FOTO = {"jpg": ("jpeg_pipe", "mjpeg"), "png": ("png_pipe", "png"), "webp": ("webp_pipe", "webp")}
CLIP = "h264,hevc,vp8,vp9,av1,mpeg4,prores,mjpeg"
# ffprobe apre il decodificatore di ogni traccia, anche quelle che poi si buttano: senza questi un video con l'audio non si legge
ALTRE = "aac,aac_latm,mp3,mp3float,opus,libopus,vorbis,libvorbis,ac3,eac3,alac,amrnb,amrwb,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s24be,pcm_s32le,pcm_f32le,pcm_mulaw,pcm_alaw,mov_text,webvtt,srt,subrip"
LATO, PUNTI, TEMPO = 2400, 60_000_000, 420                # lato piu' lungo di una foto rifatta, punti al massimo, secondi per rifare un file
NON_SO = "Non è una foto né un video che so leggere. Vanno bene jpg, png, webp, mp4, mov, webm."


def tipo(fd):
    """(jpg | png | webp | mov | matroska) dai primi byte, o No."""
    testa = os.pread(fd, 256 << 10, 0)
    if testa[4:8] == b"ftyp" and testa[8:12] in HEIC:
        raise No("È una foto HEIC, che qui non so aprire. Sul telefono salvala come JPEG (iPhone: Impostazioni, Fotocamera, Formati, «Più compatibile»), o mandane uno screenshot.")
    if testa[4:8] in (b"moov", b"wide", b"mdat", b"free", b"skip"):      # .mov di una volta, senza intestazione
        return "mov"
    if g := sfondi.guarda(testa, lambda da, n: os.pread(fd, n, da)):
        return g[0] if g[1] == "foto" else {"mp4": "mov", "webm": "matroska"}[g[0]]
    raise No("La foto è troppo grande, o rovinata: al massimo 12000 punti per lato e 60 milioni in tutto." if testa[:3] == b"\xff\xd8\xff" or testa[:4] == b"\x89PNG" or testa[8:12] == b"WEBP" else NON_SO)


def ingresso(che, fd):
    """Gli argomenti per aprire quel file e nient'altro: niente rete, niente elenchi di altri file, un decodificatore solo."""
    comune_ = ["-protocol_whitelist", "file", "-max_pixels", str(PUNTI)]
    return [*comune_, *(["-f", FOTO[che][0], "-c:v", FOTO[che][1]] if che in FOTO else ["-format_whitelist", che + (",webm" if che == "matroska" else ""), "-codec_whitelist", f"{CLIP},{ALTRE}"]), "-i", f"/proc/self/fd/{fd}"]


def misure(che, fd):
    """(larghezza, altezza, secondi, luce) come si vede, gia' girato. Se non si apre, No."""
    _, b = _lancia(["ffprobe", "-v", "error", *([x for x in ingresso(che, fd) if x not in ("-c:v", FOTO.get(che, ("", ""))[1])]), "-select_streams", "v:0", "-show_entries",
                    "stream=width,height,color_transfer:stream_side_data=rotation:format=duration", "-of", "json"], fd, 60)
    try:
        d = json.loads(b); s = d["streams"][0]
        w, h, sec = int(s["width"]), int(s["height"]), float((d.get("format") or {}).get("duration") or 0)
        if any(round(float(x.get("rotation") or 0)) % 180 == 90 for x in s.get("side_data_list", [])):
            w, h = h, w
    except (ValueError, KeyError, TypeError, IndexError, RecursionError):
        raise No(NON_SO) from None
    if not 0 < w <= 12000 or not 0 < h <= 12000 or w * h > PUNTI:
        raise No("È troppo grande: al massimo 12000 punti per lato e 60 milioni in tutto.")
    return w, h, sec, s.get("color_transfer")


def _ff(ent, fd, uscita, *arg, tempo=TEMPO):
    codice, _ = _lancia(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "4", *ent, "-an", "-sn", "-dn", "-map_metadata", "-1", "-map_chapters", "-1", *arg, "-fflags", "+bitexact", "-flags", "+bitexact", str(uscita)], fd, tempo)
    return codice == 0 and uscita.is_file() and uscita.stat().st_size > 500


def piccola(che, fd, uscita, sec):
    """Un fotogramma largo al massimo 500. Di una clip, quello da dove di solito parte nel video (sfondi.pezzo)."""
    ent = ingresso(che, fd)
    return _ff((["-ss", f"{min(sec * .25, 20):.2f}"] if sec > 1 else []) + ent, fd, uscita, "-map", "0:v:0", "-frames:v", "1", "-vf", "scale=500:1500:force_original_aspect_ratio=decrease,format=yuvj420p", "-f", "mjpeg", "-q:v", "4", tempo=60)


def scaricato(d):
    """Il file aperto di una richiesta «mini» o «prova», o No."""
    n, f = d.get("progetto"), d.get("file")
    if not isinstance(n, str) or not NOME.fullmatch(n) or not isinstance(f, str) or not sfondi.FILE.fullmatch(f) or not (p := file_vero(PROGETTI, n, "immagini", f)):
        raise No("Il file non c'è.")
    return apri(p)


def prova(d, i):
    """Si decodifica un pezzetto e si contano i fotogrammi usciti. Se manca il tempo non e' colpa del file: non si sa."""
    fd = scaricato(d)
    try:
        try:
            che = tipo(fd)
            _, _, sec, _ = misure(che, fd)
        except No:
            return {"apre": False}
        codice, b = _lancia(["ffmpeg", "-v", "error", "-nostdin", "-threads", "4", *(["-ss", f"{min(sec * .25, 20):.2f}"] if sec > 1 else []), *ingresso(che, fd), "-map", "0:v:0", "-frames:v", "5" if che not in FOTO else "1",
                             "-vf", "scale=64:64", "-f", "framemd5", "-"], fd, 60)
        if codice is None:
            raise No("Non ho fatto in tempo a provarlo.")
        return {"apre": codice == 0 and any(x and x[:1] != b"#" for x in b.splitlines())}
    finally:
        os.close(fd)


def mini(d, i):
    fd = scaricato(d)
    try:
        che = tipo(fd)
        w, h, sec, _ = misure(che, fd)
        if not piccola(che, fd, QUI / f"{i}.mini.jpg", sec):
            raise No("Il file è rovinato.")
        return {"larghezza": w, "altezza": h, "secondi": round(sec, 2)}
    finally:
        os.close(fd)


def rifai(che, fd, uscita):
    """La foto o la clip di chi fa il video, riscritta: del file arrivato non resta un byte."""
    w, h, sec, luce = misure(che, fd)
    if min(w, h) < 300:
        raise No("È troppo piccola: servono almeno 300 punti per lato.")
    if che in FOTO:
        g = f"[0:v:0]scale=w='min({LATO},iw)':h='min({LATO},ih)':force_original_aspect_ratio=decrease:flags=lanczos"
        g += ",format=yuvj420p[v]" if che == "jpg" else ",format=rgba,split[a][b];[a]drawbox=t=fill:c=white:replace=1[s];[s][b]overlay,format=yuvj420p[v]"      # il trasparente diventa bianco
        if not _ff(ingresso(che, fd), fd, uscita, "-filter_complex", g, "-map", "[v]", "-frames:v", "1", "-f", "mjpeg", "-q:v", "2"):
            raise No("La foto si apre ma è rovinata, o è animata: salvala come jpg e riprova.")
        return "jpg"
    if sec and not 1 <= sec <= FOTO_SECONDI:             # 0 = non c'e' scritto (chi registra in diretta non lo sa): si prende l'inizio, e la durata si guarda dopo
        raise No(f"Troppo corto o troppo lungo: da un secondo a {FOTO_SECONDI // 60} minuti.")
    sdr = "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv," if luce in ("smpte2084", "arib-std-b67") else ""      # i telefoni girano in HDR: senza, i colori sono slavati
    if not _ff(ingresso(che, fd), fd, uscita, "-map", "0:v:0", "-t", str(FOTO_CLIP), "-vf", f"{sdr}scale=w='min(1920,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,fps=30,format=yuv420p,setsar=1",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "12M", "-bufsize", "24M", "-movflags", "+faststart", "-f", "mp4"):
        raise No("Il video si apre ma è rovinato, o ci vuole troppo a prepararlo.")
    return "mov"


def mio(d, i):
    n = d.get("materiale")
    if not isinstance(n, str) or not RICHIESTA.fullmatch(n):
        raise No("Richiesta non valida.")
    with cc.aperta(MATERIALE) as arrivi:
        try:
            fd = apri(arrivi / f"{n}.file")
        except OSError:
            (arrivi / f"{n}.file").unlink(missing_ok=True)      # un collegamento o una coda al suo posto: via anche quelli
            raise No("Il file non c'è più: ricaricalo.") from None
        try:
            if not 0 < os.fstat(fd).st_size <= FOTO_PESO:
                raise No("File vuoto o troppo grande.")
            fuori = QUI / f"{i}.mio"
            che = rifai(tipo(fd), fd, fuori)
        finally:
            os.close(fd)
            (arrivi / f"{n}.file").unlink(missing_ok=True)
    fd = apri(fuori)
    try:
        w, h, sec, _ = misure(che, fd)
        if che == "mov" and sec < .95:
            raise No(f"Troppo corto o troppo lungo: da un secondo a {FOTO_SECONDI // 60} minuti.")
        piccola(che, fd, QUI / f"{i}.mini.jpg", sec)
        return {"larghezza": w, "altezza": h, "secondi": round(sec, 2) if che == "mov" else 0}
    finally:
        os.close(fd)


def giro():
    """Una richiesta, se c'e'. Le scrive l'operaio."""
    for f in sorted(QUI.glob("*.json")):
        i = f.stem
        if not RICHIESTA.fullmatch(i):
            continue
        try:
            d = leggi_json(f, 2048) or {}
        except Rotto:
            d = {}
        try:
            cosa = {"mini": mini, "mio": mio, "prova": prova}.get(d.get("cosa"))
            if not cosa or set(d) != ({"cosa", "materiale"} if cosa is mio else {"cosa", "progetto", "file"}):
                raise No("Richiesta non valida.")
            e = {"ok": True} | cosa(d, i)
        except No as x:
            e = {"ok": False, "testo": str(x)}
        except OSError:
            log.error("foto e clip", exc_info=True)
            e = {"ok": False, "testo": "Non riesco a scrivere sul disco."}
        if not e["ok"]:
            for n in ("mio", "mini.jpg"):
                (QUI / f"{i}.{n}").unlink(missing_ok=True)
        f.unlink(missing_ok=True)
        scrivi_json(QUI / f"{i}.esito", e, 5)
        return True
    return False


def spazza():
    """Quello che nessuno e' venuto a prendere."""
    for dove, ore in ((QUI, 1), (MATERIALE, 25)):        # chi ha caricato puo' aspettare in fila fino a un giorno (operaio.una)
        for x in os.scandir(dove):
            if not x.is_dir(follow_symlinks=False) and time.time() - x.stat(follow_symlinks=False).st_mtime > (1 if x.name.endswith(".part") else ore) * 3600:
                os.unlink(x.path)


def avvia(fine):
    def gira():
        muta = pulito = 0
        while not fine.is_set():
            try:
                if time.monotonic() > pulito:
                    pulito = time.monotonic() + 600
                    spazza()
                if giro():
                    continue
            except Exception:
                if time.monotonic() > muta:
                    muta = time.monotonic() + 600
                    log.error("filo delle foto", exc_info=True)
            fine.wait(.5)
    QUI.mkdir(exist_ok=True)
    if MATERIALE.is_dir():
        threading.Thread(target=gira, name="foto", daemon=True).start()
    else:
        log.warning("manca coda/materiale: le foto caricate dalla pagina non si aprono")
