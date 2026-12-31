"""La libreria della musica, lato montatore: senza rete ne' segreti. Prende quello che la pagina lascia in coda/musica/, lo apre SOLO qui, lo rifa' da capo (AAC, volume pari, niente
copertine ne' etichette) e lo mette in musica/<impronta>.m4a con accanto <impronta>.json. Gira in un filo suo: un brano non aspetta un montaggio.
Richieste, elenco chiuso: <id>.json {"cosa": "aggiungi" | "nome" | "elimina" | "predefinito" | "togli_predefinito", "titolo", "brano", "volume"}; per «aggiungi» il file e' <id>.audio, gia' intero quando arriva il json.
Esiti in musica/esiti.json, gli ultimi trenta."""
import hashlib, json, os, shutil, signal, subprocess, threading, time
import canale_comune as cc
import comune
from avvisi import log
from comune import ARRIVI, BRANO, BRANI_MASSIMO, MUSICA, MUSICA_MASSIMO, MUSICA_PESO, NOME, PROGETTI, RICHIESTA, USCITE, Rotto, apri, brani, leggi_json, pulisci, scrivi_json

GENERI = "mp3,wav,aiff,aac,flac,ogg,mov,matroska"        # contenitori che ffmpeg puo' provare: niente elenchi di altri file (hls, concat)
SECONDI, TEMPO, SERVE = (1, 3600), 240, 2 << 30          # durata ammessa, tempo per rifare un brano, spazio che deve restare libero


class No(Exception):
    """Testo da mostrare."""


def _lancia(argomenti, fd, tempo=None):
    """ffmpeg o ffprobe sul file gia' aperto. Fermato da solo, coi figli, se ci mette troppo."""
    p = subprocess.Popen(argomenti, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, pass_fds=(fd,), start_new_session=True)
    try:
        fuori = p.communicate(timeout=tempo or TEMPO)[0]
        return p.returncode, fuori
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); p.wait()
        return None, b""


def _aggiungi(qui, i, titolo):
    try:
        fd = apri(qui / f"{i}.audio")
    except OSError:
        raise No("Il file non è arrivato intero: ricaricalo.") from None
    try:
        if not 0 < os.fstat(fd).st_size <= MUSICA_PESO:
            raise No("File vuoto o troppo grande.")
        gia = brani()
        if len(gia) >= BRANI_MASSIMO or sum(b["byte"] for b in gia.values()) > MUSICA_MASSIMO or shutil.disk_usage(MUSICA).free < SERVE:
            raise No("La libreria è piena, o manca spazio sul disco: elimina qualche brano.")
        strada, sicuro = f"/proc/self/fd/{fd}", ["-protocol_whitelist", "file", "-format_whitelist", GENERI]
        _, b = _lancia(["ffprobe", "-v", "error", *sicuro, "-select_streams", "a:0", "-show_entries", "stream=codec_type:format=duration", "-of", "json", strada], fd)
        try:
            d = json.loads(b); sec = float(d["format"]["duration"]); assert d["streams"]
        except (ValueError, KeyError, TypeError, AssertionError, RecursionError):
            raise No("Non è un file audio che so leggere. Vanno bene mp3, wav, m4a, aac, flac, ogg, opus.") from None
        if not SECONDI[0] <= sec <= SECONDI[1]:
            raise No("Troppo corto o troppo lungo: da un secondo a un'ora.")
        t = MUSICA / f".{i}.part.m4a"
        try:
            codice, _ = _lancia(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2", *sicuro, "-i", strada, "-map", "0:a:0", "-vn", "-map_metadata", "-1", "-map_chapters", "-1", "-t", str(SECONDI[1]),
                                 "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-fflags", "+bitexact", "-movflags", "+faststart", str(t)], fd)
            if codice != 0 or t.stat().st_size < 1000:
                raise No("Il file si apre ma l'audio è rovinato.")
            n = hashlib.sha256(t.read_bytes()).hexdigest()[:16]
            if n in gia:
                raise No(f"C'è già: «{gia[n]['titolo']}».")
            t.chmod(0o644); t.replace(MUSICA / f"{n}.m4a")
        finally:
            t.unlink(missing_ok=True)
        scrivi_json(MUSICA / f"{n}.json", {"titolo": titolo or "Senza titolo", "secondi": round(sec, 1), "aggiunto": time.time()}, 3)
        return f"«{titolo or 'Senza titolo'}» è pronto: lo trovi in «Scrivi»."
    finally:
        os.close(fd)


def usato(n):
    """I progetti non ancora su YouTube che usano il brano: senza, non si monterebbero piu'."""
    r = []
    for p in PROGETTI.iterdir():
        if NOME.fullmatch(p.name) and not os.path.lexists(USCITE / p.name / "caricato.json"):
            try:
                d = leggi_json(p / "video.json") or {}
            except Rotto:
                continue
            if d.get("musica") == f"libreria:{n}":
                r.append(pulisci(d.get("titolo") if isinstance(d.get("titolo"), str) else p.name, 60))
    return r


def esegui(qui, i, d):
    cosa, titolo, n = d.get("cosa"), d.get("titolo"), d.get("brano")
    titolo = pulisci(titolo, 80) if isinstance(titolo, str) else ""
    if set(d) - {"cosa", "titolo", "brano", "volume"} or cosa not in ("aggiungi", "nome", "elimina", "predefinito", "togli_predefinito"):
        raise No("Richiesta non valida.")
    if cosa == "aggiungi":
        return _aggiungi(qui, i, titolo)
    if cosa == "togli_predefinito":
        (MUSICA / "predefinito.json").unlink(missing_ok=True)
        return "Tolto il brano predefinito: i prossimi video partono senza musica."
    b = brani().get(n) if isinstance(n, str) and BRANO.fullmatch(n) else None
    if not b:
        raise No("Questo brano non c'è più.")
    if cosa == "nome":
        if not titolo:
            raise No("Scrivi un titolo.")
        scrivi_json(MUSICA / f"{n}.json", {k: b[k] for k in ("secondi", "aggiunto")} | {"titolo": titolo}, 3)
        return f"Ora si chiama «{titolo}»."
    if cosa == "predefinito":
        if not comune.volume_del_cursore(d.get("volume")):
            raise No("Volume non valido: ricarica la pagina.")
        scrivi_json(MUSICA / "predefinito.json", {"brano": n, "volume": d["volume"], "titolo": b["titolo"]}, 3)
        return f"«{b['titolo']}» è il brano di tutti i prossimi video."
    if u := usato(n):
        raise No(f"Lo usa «{u[0]}»{f' e altri {len(u) - 1}' if len(u) > 1 else ''}, non ancora su YouTube: prima scegli un'altra musica lì.")
    era = comune.predefinito()
    if era := era if era and era["brano"] == n else None:      # prima questo: ricaricare lo stesso file non lo rimette da solo
        scrivi_json(MUSICA / "predefinito.json", era | {"brano": ""}, 3)
    (MUSICA / f"{n}.json").unlink(missing_ok=True); (MUSICA / f"{n}.m4a").unlink(missing_ok=True)
    return f"«{b['titolo']}» eliminato." + (" Era il predefinito: i prossimi video partono senza musica." if era else "")


def giro():
    """Una richiesta, se c'e'. La cartella d'arrivo la scrive la pagina: si apre lei, mai quello a cui potrebbe rimandare."""
    with cc.aperta(ARRIVI) as qui:
        nomi = sorted(x.name for x in os.scandir(qui) if x.is_file(follow_symlinks=False))
        for n in nomi:                                   # resti di un caricamento interrotto
            try:
                if not n.endswith(".json") and time.time() - (qui / n).lstat().st_mtime > 3600 and f"{n.split('.')[0]}.json" not in nomi:
                    (qui / n).unlink(missing_ok=True)
            except FileNotFoundError:                    # la pagina ha appena finito di riceverlo, e gli ha cambiato nome
                pass
        for n in nomi:
            i = n[:-5]
            if not n.endswith(".json") or not RICHIESTA.fullmatch(i):
                continue
            try:
                d = leggi_json(qui / n, 4096) or {}
            except Rotto:
                d = {}
            try:
                ok, testo = True, esegui(qui, i, d)
            except No as e:
                ok, testo = False, str(e)
                if d.get("cosa") == "aggiungi" and isinstance(d.get("titolo"), str) and (n_ := pulisci(d["titolo"], 80)):      # di piu' file caricati insieme, quale
                    testo = f"«{n_}»: {testo}"
            except OSError:
                log.error("libreria della musica", exc_info=True)
                ok, testo = False, "Non riesco a scrivere sul disco."
            try:
                voci = (leggi_json(MUSICA / "esiti.json") or {}).get("voci", [])
            except (Rotto, AttributeError):
                voci = []
            scrivi_json(MUSICA / "esiti.json", {"voci": [*(voci if isinstance(voci, list) else []), {"id": i, "ok": ok, "testo": testo, "ora": time.time()}][-30:]}, 5)
            (qui / f"{i}.audio").unlink(missing_ok=True); (qui / n).unlink(missing_ok=True)
            return True
    return False


def avvia(fine):
    def gira():
        for x in MUSICA.glob(".*.part.m4a"):             # spento a meta'
            x.unlink(missing_ok=True)
        muta = 0
        while not fine.is_set():
            try:
                if giro():
                    continue
            except Exception:
                if time.monotonic() > muta:
                    muta = time.monotonic() + 600
                    log.error("filo della musica", exc_info=True)
            fine.wait(1)
    if MUSICA.is_dir() and ARRIVI.is_dir():
        threading.Thread(target=gira, name="musica", daemon=True).start()
    else:
        log.warning("cartelle della musica mancanti: la libreria e' spenta")
