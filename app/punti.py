"""Punti di YouTube usati, da chiunque (dashboard e comandi): una riga per richiesta in uscite/punti.jsonl.
Costi: pagina ufficiale determine_quota_cost. E' una stima: il numero vero e' nella pagina delle quote di Google Cloud. Mai fermare una richiesta."""
import fcntl, json, os, time
from pathlib import Path
from progetto import accoda

FILE = Path(os.environ.get("USCITE", "/uscite")) / "punti.jsonl"
A_PARTE = {"videos.insert", "search.list"}                # tetti separati: non tolgono punti
COSTI = {"captions.insert": 400, "captions.update": 450, "captions.list": 50, "captions.download": 200}


def costo(metodo):
    """«youtube.videos.update» -> punti. Letture 1, ogni modifica 50. None = non e' l'API dei video (le statistiche hanno conti loro)."""
    if not (metodo or "").startswith("youtube."):
        return None
    m = metodo.removeprefix("youtube.")
    return 0 if m in A_PARTE else COSTI.get(m, 1 if m.endswith(".list") else 50)


def _prendi(f):
    """Il lucchetto, ma mai per piu' di mezzo secondo: il file lo vede anche il montatore, e un conto non deve fermare «Metti privato»."""
    for _ in range(10):
        try:
            return fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            time.sleep(.05)                               # poi si scrive lo stesso: una riga corta in fondo non si mescola alle altre


def segna(metodo, finiti=False, rete=False):
    """`rete`: nessuna risposta. Puo' essere arrivata, quindi costa; ma non dice che YouTube risponde."""
    c = costo(metodo)
    if c is None:
        return
    r = {"ts": int(time.time()), "m": metodo.removeprefix("youtube."), "c": 0 if finiti else c, "da": os.environ.get("PUNTI_DA", "pc")}
    try:
        with accoda(FILE) as f:
            _prendi(f)
            f.write(json.dumps(r | ({"finiti": 1} if finiti else {}) | ({"rete": 1} if rete else {})) + "\n")
    except OSError:
        pass


def richiesta():
    from googleapiclient.errors import HttpError
    from googleapiclient.http import HttpRequest

    class Contata(HttpRequest):
        def _conta(self, fai, *a, **k):
            if getattr(self, "_dentro", False):           # execute chiama next_chunk: una volta sola
                return fai(*a, **k)
            self._dentro = True
            try:
                r = fai(*a, **k)
            except HttpError as e:
                if b"quotaExceeded" in (e.content or b""):
                    segna(self.methodId, finiti=True)
                else:
                    self._una()
                raise
            except Exception:                             # rete caduta: puo' essere arrivata, si conta
                self._una(rete=True)
                raise
            finally:
                self._dentro = False
            self._una()
            return r

        def _una(self, rete=False):
            if not getattr(self, "_contata", False):      # un caricamento a pezzi e' una richiesta sola
                self._contata = True
                segna(self.methodId, rete=rete)

        def execute(self, *a, **k):
            return self._conta(super().execute, *a, **k)

        def next_chunk(self, *a, **k):
            return self._conta(super().next_chunk, *a, **k)
    return Contata
