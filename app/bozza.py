"""Salva un testo scritto nella dashboard come progetti/<nome>/video.json. Lo lancia l'operaio, una riga JSON in uscita come ai.py.

  python bozza.py < {"nome", "video", "base"?, "sopra"?}
      video   titolo, descrizione, tag, lingua, formato, scene: solo testi; titolo_video: si' o no; musica: solo della libreria, "" = nessuna. Niente percorsi, niente stili: quelli restano del progetto di partenza
      base    progetto da cui si parte: scene uguali per numero e tipo, cambiano solo i testi
      sopra   true = l'utente ha confermato di sostituire «nome»; il file di prima resta accanto, con data e ora nel nome

Mai i file del progetto (riprese, musica): qui non si aprono, li controlla il montaggio, che non ha rete ne' segreti."""
import json, os, re, shutil, sys
from datetime import datetime
from zoneinfo import ZoneInfo
import ai, progetto, sfondi

TESTATA = {"titolo", "descrizione", "tag", "lingua", "formato", "scene", "titolo_video", "musica", "volume_musica"}
SCENE = {"titolo": ("titolo", "sotto", "voce", "cerca", "cerca_it"), "elenco": ("titolo", "punti", "voce", "cerca", "cerca_it"), "codice": ("titolo", "codice", "voce"),
         "clip": ("scritta", "voce"), "immagine": ("scritta", "voce"), "battuta": ("voce",)}
NUOVE = ("titolo", "elenco", "codice")


class Fermo(Exception):
    """tipo: dati, esiste, youtube, file."""
    def __init__(self, tipo, testo):
        self.tipo = tipo
        super().__init__(testo)


def _file(d):
    """Il progetto usa file suoi? Allora il testo da solo in un'altra cartella non si monterebbe."""
    m = d.get("musica")
    return bool(m and not progetto.LIBRERIA.fullmatch(str(m))) or any(d.get(k) for k in ("sopra", "stile")) or bool((d.get("miniatura") or {}).get("file")) or any(
        s.get(k) for s in d["scene"] for k in ("file", "figura", "audio"))


def unisci(base, v):
    """(video.json nuovo, avvisi)."""
    if not isinstance(v, dict) or set(v) - TESTATA or not isinstance(v.get("scene"), list) or not 1 <= len(v["scene"]) <= 200:
        raise Fermo("dati", "Testo non valido: ricaricare la pagina.")
    if any(not isinstance(s, dict) or not isinstance(s.get("tipo"), str) or s["tipo"] not in SCENE or set(s) - {"tipo", *SCENE[s["tipo"]]} for s in v["scene"]):
        raise Fermo("dati", "Scene non valide: ricaricare la pagina.")
    if base is None:
        if any(s["tipo"] not in NUOVE for s in v["scene"]):
            raise Fermo("dati", "Un progetto nuovo da qui ha solo scene di testo.")
        d = {"scene": [{} for _ in v["scene"]]}
    else:
        d = json.loads(json.dumps(base))
        if [s["tipo"] for s in v["scene"]] != [s.get("tipo") for s in d["scene"]] or v.get("formato") not in (None, d.get("formato")):
            raise Fermo("dati", "Il progetto di partenza è cambiato nel frattempo: riaprirlo da «Scrivi».")
    if v.get("musica") and not (isinstance(v["musica"], str) and progetto.LIBRERIA.fullmatch(v["musica"])):
        raise Fermo("dati", "Musica non valida: ricaricare la pagina.")
    if "musica" in v and (d.get("sopra") or d.get("musica") and not progetto.LIBRERIA.fullmatch(str(d["musica"]))):
        raise Fermo("dati", "Questo video ha già il suo audio: la musica da qui non si mette.")
    if v.get("volume_musica") is not None and not (type(v["volume_musica"]) in (int, float) and 0 <= v["volume_musica"] <= 2):      # nan e infinito non passano il confronto
        raise Fermo("dati", "Volume della musica non valido: ricaricare la pagina.")
    avvisi = []
    for k in TESTATA - {"scene"}:
        if v.get(k) is not None:
            d[k] = v[k]
    if v.get("musica") == "":
        d.pop("musica", None); d.pop("volume_musica", None)
    for i, (s, n) in enumerate(zip(d["scene"], v["scene"]), 1):
        prima = s.get("voce")
        s["tipo"] = n["tipo"]
        for k in SCENE[n["tipo"]]:
            if n.get(k):
                s[k] = n[k]
            else:
                s.pop(k, None)
        if s.get("audio") and s.get("voce") != prima:
            avvisi.append(f"Scena {i}: usa una voce registrata, il testo nuovo cambia solo i sottotitoli.")
        if "quando" in s:                                # parole della voce a cui si accende ogni punto
            w, voce = s["quando"], s.get("voce", "").strip()
            pos = [voce.find(x) for x in w] if isinstance(w, list) and all(isinstance(x, str) for x in w) else [-1]
            if -1 in pos or pos != sorted(set(pos)) or len(w) != len(s.get("punti", [])):
                del s["quando"]
                avvisi.append(f"Scena {i}: i punti non si accendono più a tempo con la voce, perché le parole sono cambiate.")
    return d, avvisi


def _controlla(d):
    """Le regole di progetto.py sui testi, senza toccare i file."""
    finto = {k: x for k, x in d.items() if k not in ("musica", "sopra", "stile", "miniatura", "volume_originale", "fermo")}
    finto["scene"] = [{k: x for k, x in s.items() if k not in ("figura", "audio")} if s["tipo"] in NUOVE else
                      {"tipo": "titolo", "titolo": s.get("scritta") or "x", "voce": s.get("voce", "")} for s in d["scene"]]
    if difetti := ai._controlla(finto):
        raise Fermo("dati", "Non si può salvare così: " + difetti[0])


def _porta_immagini(da, a):
    """Una versione nuova parte con le immagini gia' scelte, comprese quelle caricate a mano: senza, il materiale di chi fa il video resterebbe nel progetto vecchio. Il passo delle immagini
    riguarda solo le scene cambiate. Se non riesce non e' un guaio: si cercano da capo."""
    try:
        scelte = {i: v for i, v in sfondi.leggi(da).items() if v["tipo"] != "grafica" and sfondi.file_di(da, v)}
        if not scelte:
            return
        t = a / f".{sfondi.CARTELLA}.part"
        shutil.rmtree(t, ignore_errors=True)
        t.mkdir()
        for n in {v.get(k) for v in scelte.values() for k in ("file", "mini")}:
            x = da / sfondi.CARTELLA / n if isinstance(n, str) and sfondi.FILE.fullmatch(n) else None
            if x and x.is_file() and not x.is_symlink():
                shutil.copyfile(x, t / n)
        (t / sfondi.ARCHIVIO).write_text(json.dumps({"versione": 1, "scritto": datetime.now().astimezone().isoformat(timespec="seconds"), "scene": {str(i): v for i, v in scelte.items()}, "scartate": []}, ensure_ascii=False, indent=1), "utf-8")
        (t / ".blocco").touch()
        os.utime(t / ".blocco", (1, 1))                  # il copione e' piu' nuovo: la pagina sa che vanno riguardate
        t.replace(a / sfondi.CARTELLA)
    except OSError:
        shutil.rmtree(a / f".{sfondi.CARTELLA}.part", ignore_errors=True)


def salva(nome, video, base=None, sopra=False):
    if not isinstance(nome, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}", nome):
        raise Fermo("dati", "Nome del progetto: lettere minuscole senza accenti, numeri, _ e -, senza spazi.")
    prima = None
    if base is not None:
        if not isinstance(base, str):
            raise Fermo("dati", "Progetto di partenza non valido.")
        try:
            prima = json.loads((progetto.cartella(base) / "video.json").read_text("utf-8"))
            assert isinstance(prima, dict) and isinstance(prima["scene"], list) and all(isinstance(s, dict) for s in prima["scene"])
        except (OSError, ValueError, KeyError, AssertionError, progetto.Errore):
            raise Fermo("dati", "Il progetto di partenza non si legge.") from None
    d, avvisi = unisci(prima, video)
    if base not in (None, nome) and _file(d):
        raise Fermo("file", "Questo progetto usa riprese, musica o immagini sue: il testo si può salvare solo dentro lo stesso progetto.")
    _controlla(d)
    casa, u = progetto.PROGETTI / nome, progetto.USCITE / nome
    if casa.is_symlink() or any(os.path.lexists(u / x) for x in ("caricato.json", "caricamento_in_corso")):
        raise Fermo("youtube", "Questo progetto è già su YouTube, o ci sta andando: scegliere un altro nome.")
    testo = json.dumps(d, ensure_ascii=False, indent=1)
    if sopra is not True:
        try:
            casa.mkdir()                                 # chi arriva secondo trova la cartella: mai sopra per caso
        except FileExistsError:
            raise Fermo("esiste", f"C'è già un progetto «{nome}»: cambiare nome, oppure confermare di sostituirlo.") from None
    casa.mkdir(exist_ok=True)
    f, t = casa / "video.json", casa / f"video.json.{os.getpid()}.part"
    if f.is_symlink():
        raise Fermo("file", "Il file di questo progetto è un collegamento: va guardato dal PC.")
    try:
        with open(t, "x", encoding="utf-8", newline="\n") as h:
            h.write(testo)
            h.flush(); os.fsync(h.fileno())
        if f.exists():
            copia = casa / f"video.json.prima_{datetime.now(ZoneInfo(os.environ.get('FUSO') or 'Europe/Rome')):%Y%m%d_%H%M%S}"      # ora di FUSO: il contenitore sta su UTC
            copia.write_bytes(f.read_bytes())
            avvisi.append(f"Il testo di prima è in {copia.name}, nella cartella del progetto.")
        t.replace(f)
        if base not in (None, nome) and not os.path.lexists(casa / sfondi.CARTELLA):
            _porta_immagini(progetto.cartella(base), casa)
    finally:
        t.unlink(missing_ok=True)
        if sopra is not True and not f.exists():         # non riuscito: niente cartella vuota che poi risulta «gia' presa»
            casa.rmdir()
    return {"nome": nome, "avvisi": avvisi}


def main():
    try:
        d = json.loads(sys.stdin.buffer.read(400_001))
        if not isinstance(d, dict) or set(d) - {"nome", "video", "base", "sopra"}:
            raise ValueError
        r = {"ok": True} | salva(d.get("nome"), d.get("video"), d.get("base"), d.get("sopra", False))
    except Fermo as e:
        r = {"ok": False, "tipo": e.tipo, "errore": str(e)}
    except (ValueError, RecursionError):
        r = {"ok": False, "tipo": "dati", "errore": "Richiesta non valida."}
    except OSError as e:
        r = {"ok": False, "tipo": "disco", "errore": f"Non si riesce a scrivere nella cartella progetti ({type(e).__name__})."}
    except Exception as e:                               # mai la traccia
        r = {"ok": False, "tipo": "interno", "errore": f"Errore del programma ({type(e).__name__})."}
    print(json.dumps(r))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
