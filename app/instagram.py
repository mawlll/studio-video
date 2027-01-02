"""Manda gli Short su Instagram, come Reel, con Buffer: e' app/tiktok.py con un'altra rete (RETE). Stessi comandi e stessa prudenza, registro suo
(uscite/instagram_fatti.json), canale suo, stessa chiave e stesse richieste di Buffer, stessa copia pulita (app/tiktok_copia.py).
instagram.py prova | canali | scegli <id> | controlla <progetto> | pubblica <progetto> [--data=...] [--canale=<id>] [--guardato] --si
instagram.py annulla <progetto> --si | stati | sblocca <progetto> assente|presente --si"""
import importlib.util, sys

_s = importlib.util.find_spec("tiktok")
_m = importlib.util.module_from_spec(_s)
_m.RETE = "instagram"
_s.loader.exec_module(_m)

if __name__ == "__main__":
    _m.esegui(sys.argv[1:])
else:
    sys.modules[__name__] = _m
