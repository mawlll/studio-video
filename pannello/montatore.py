"""Montatore: «studio.py monta <nome>», o «tiktok_copia.py <nome>» per la copia da mandare su TikTok. Senza rete e senza segreti: legge riprese e immagini, che possono essere di chiunque.
L'ordine arriva dall'operaio in coda/montaggio/lavoro.json; se l'operaio lo toglie, il montaggio si ferma. L'esito va in esito.json."""
import math, os, signal, sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from avvisi import log, prepara
from comando import lancia, occupa
import fotografo, musicista
from comune import MONTAGGIO, NOME, RICHIESTA, Rotto, leggi_json, scrivi_json

FA = {"monta": lambda n: ["studio.py", "monta", n], "tiktok": lambda n: ["tiktok_copia.py", n],
      "instagram": lambda n: ["tiktok_copia.py", n, "--riusa"]}      # stessa copia pulita: se c'e' gia' non si rimonta
LAVORO, ESITO, TEMPO = MONTAGGIO / "lavoro.json", MONTAGGIO / "esito.json", 5400
fine = threading.Event()


def solo_i_miei():
    """Quanti processori concede il compose: senza dirlo, ffmpeg e Chromium partono per tutti quelli del PC (e la memoria usata puo' triplicare)."""
    try:
        quota, periodo = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        liberi = sorted(os.sched_getaffinity(0))
        if quota != "max":
            os.sched_setaffinity(0, liberi[-max(1, math.ceil(int(quota) / int(periodo))):])
    except (OSError, ValueError):
        log.warning("limite dei processori non letto", exc_info=True)


def ordine():
    """(id, nome, cosa); None se non c'e' lavoro; False se adesso non si legge."""
    try:
        d = leggi_json(LAVORO, 2048)
    except Rotto:
        return False
    if not d:
        return None
    i, n, c = d.get("id"), d.get("nome"), d.get("cosa", "monta")
    return (i, n, c) if isinstance(i, str) and isinstance(n, str) and isinstance(c, str) and c in FA and RICHIESTA.fullmatch(i) and NOME.fullmatch(n) else False


def batti():
    try:
        scrivi_json(MONTAGGIO / "battito.json", {"ora": time.time()})
    except OSError:
        pass


def consegna(i, **d):
    """L'esito si scrive finche' non riesce: senza, l'operaio aspetterebbe per niente."""
    while True:
        batti()
        try:
            return scrivi_json(ESITO, {"id": i, "finito": True, "codice": None, "righe": [], "avanzamento": None} | d, 5)
        except OSError:
            log.warning("esito del montaggio non scritto", exc_info=True)
            if not (x := ordine()) and x is not False or fine.wait(1):
                return None


def monta(i, nome, cosa):
    uno = occupa()
    if not uno:                                          # l'operaio sta ancora parlando con YouTube o Telegram
        return
    with uno:
        scrivi_json(ESITO, {"id": i, "finito": False, "codice": None, "righe": [], "avanzamento": None}, 5)

        detto = None

        def giro(fatte):
            nonlocal detto
            batti()
            if fatte != detto:                           # quante scene, per la barra: se non si scrive, pazienza
                try:
                    scrivi_json(ESITO, {"id": i, "finito": False, "codice": None, "righe": [], "avanzamento": fatte})
                    detto = fatte
                except OSError:
                    pass
            return ordine() in (False, (i, nome, cosa))        # None o un altro ordine: ci si ferma
        try:
            codice, righe, fermato = lancia(FA[cosa](nome), TEMPO, giro, uno)
        except OSError:
            log.error("montaggio non partito", exc_info=True)
            codice, righe, fermato = None, [], True
    consegna(i, codice=None if fermato else codice, righe=righe, avanzamento=detto)


def main():
    prepara("montatore")
    solo_i_miei()
    for s in (signal.SIGTERM, signal.SIGINT):            # finisce quello che sta facendo, poi esce
        signal.signal(s, lambda *_: fine.set())
    try:
        d = leggi_json(ESITO, 1 << 16) or {}
    except Rotto:
        d = {}
    fatto = d.get("id")
    if d and d.get("finito") is not True and isinstance(fatto, str):
        consegna(fatto)                                  # era a meta' quando ci si e' spenti: non riparte da solo
    musicista.avvia(fine)
    fotografo.avvia(fine)
    log.info("montatore pronto, processori %d" % len(os.sched_getaffinity(0)))
    while not fine.is_set():
        batti()
        o = ordine()
        if o and o[0] != fatto:
            try:
                monta(*o)
                d = leggi_json(ESITO, 1 << 16) or {}
                fatto = d.get("id")
            except (OSError, Rotto):
                log.warning("cartella del montaggio", exc_info=True)
        fine.wait(1)


if __name__ == "__main__":
    main()
