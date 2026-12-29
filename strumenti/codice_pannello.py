"""Secondo lucchetto della dashboard: un codice di 6 cifre che cambia ogni 30 secondi, da un'app come Google Authenticator o Aegis.
Si lancia sul PC dopo password_pannello.py: mostra un disegno da inquadrare, chiede un codice di prova e solo allora salva.
Chi vede il disegno o la chiave puo' fare i codici: niente foto, niente schermo condiviso. Rilanciarlo toglie il telefono di prima.
«codice_pannello.py togli» torna alla sola password: serve quando il telefono e' perso. Le stesse cose si fanno dalla pagina Account."""
import base64, hashlib, hmac, os, re, secrets, sys, time
from pathlib import Path
from password_pannello import leggi, salva, sposta


def codice(segreto, contatore):
    h = hmac.new(base64.b32decode(segreto), contatore.to_bytes(8, "big"), hashlib.sha1).digest()
    q = h[-1] & 15
    return f"{(int.from_bytes(h[q:q + 4], 'big') & 0x7fffffff) % 10 ** 6:06d}"


def giusto(segreto, scritto):
    ora = int(time.time() // 30)
    return any(hmac.compare_digest(codice(segreto, ora + x), scritto) for x in (-1, 0, 1))


def indirizzo(segreto):
    """Corto apposta: piu' e' corto, meno e' fitto il disegno. Sei cifre, 30 secondi e SHA1 sono gia' la regola delle app."""
    return f"otpauth://totp/Dashboard%20YouTube?secret={segreto}"


def disegno(testo):
    """QR a mezzi blocchi, nero su bianco qualunque sia il colore del terminale. None se qui non si puo' fare."""
    sys.path.append(str(Path(__file__).resolve().parent.parent / "pannello"))      # in fondo: qui serve solo qr.py
    try:
        import qr
        "▀".encode(sys.stdout.encoding or "ascii")
        m = qr.griglia(testo)
    except (ImportError, ValueError):                    # UnicodeEncodeError e' un ValueError
        return None
    n = len(m) + 8                                       # quattro caselle bianche per lato
    m = [[0] * n] * 4 + [[0] * 4 + r + [0] * 4 for r in m] + [[0] * n] * 5
    return "\n".join("\x1b[38;5;16;48;5;231m" + "".join(" ▄▀█"[2 * a + b] for a, b in zip(m[y], m[y + 1])) + "\x1b[0m" for y in range(0, n, 2))


def togli():
    sposta()
    dati = leggi()
    if not dati.get("totp"):
        sys.exit("Il codice non e' attivo: niente da togliere.")
    if input("Da ora bastera' la password. Scrivi SI per togliere il codice: ").strip().upper() != "SI":
        sys.exit("Niente cambiato.")
    salva({k: v for k, v in dati.items() if k != "totp"} | {"senza_codice": True, "sessioni": secrets.token_hex(32)})
    print("Fatto: codice tolto. Gli accessi aperti sono chiusi, si rientra con la password.")


def main():
    sposta()
    dati = leggi()
    if not all(isinstance(dati.get(k), str) and dati[k] for k in ("utente", "sale", "impronta", "sessioni")):
        sys.exit("Prima va scelta la password: avvia password")
    if dati.get("totp") and input("C'e' gia' un codice. Il telefono di prima non funzionera' piu'. Scrivi SI per rifarlo: ").strip().upper() != "SI":
        sys.exit("Niente cambiato.")
    segreto = base64.b32encode(secrets.token_bytes(20)).decode()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if os.name == "nt":
        os.system("")                    # accende i colori nel terminale di Windows
    d = disegno(indirizzo(segreto))
    print("Apri l'app dei codici sul telefono e aggiungi un account" + (" inquadrando questo disegno:\n\n" + d if d else ":"))
    print(f"\n{'Se non si inquadra, scrivi' if d else 'Scrivi'} a mano questa chiave (tipo: a tempo):\n\n    {' '.join(re.findall('.{1,4}', segreto))}\n")
    for _ in range(5):
        if giusto(segreto, re.sub(r"\s", "", input("Codice di 6 cifre che vedi adesso nell'app: "))):
            break
        print("Non e' giusto. Aspetta il prossimo codice; se continua, controlla che l'ora del telefono sia automatica.")
    else:
        sys.exit("Niente salvato.")
    if os.name == "nt" or d:
        print("\x1b[2J\x1b[3J\x1b[H", end="")     # via disegno e chiave dallo schermo
    ora = leggi()
    if {k: v for k, v in ora.items() if k != "totp"} != {k: v for k, v in dati.items() if k != "totp"}:
        sys.exit("L'accesso e' cambiato nel frattempo. Niente salvato: rilancia.")
    salva({k: v for k, v in dati.items() if k != "senza_codice"} | {"totp": segreto})
    print("Fatto: da ora per entrare servono password e codice. Gli accessi aperti sono chiusi.")


if __name__ == "__main__":
    try:
        togli() if sys.argv[1:] == ["togli"] else main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nAnnullato, niente salvato.")
