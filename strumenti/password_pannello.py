"""Sceglie utente e password della dashboard. La password non viene mostrata ne' salvata:
in segreti_pannello/pannello.json resta solo l'impronta (scrypt). Rilanciarlo cambia la password e chiude ogni accesso aperto;
il codice a 6 cifre, facoltativo (pagina Account o codice_pannello.py), resta quello di prima se c'e'.
«password_pannello.py sposta» porta qui l'accesso creato da una versione precedente (segreti/pannello.json): lo fa da solo il compose a ogni accensione."""
import getpass, hashlib, json, os, re, secrets, sys, time
from pathlib import Path

FILE = Path(os.environ.get("PANNELLO_FILE", Path(__file__).resolve().parent.parent / "segreti_pannello" / "pannello.json"))
VECCHIO = FILE.parent.parent / "segreti" / "pannello.json"       # posizione usata da versioni precedenti
N, R, P = 2 ** 15, 8, 3
MINIMO = 14


def impronta(password, sale):
    return hashlib.scrypt(password.encode(), salt=sale, n=N, r=R, p=P, maxmem=2 ** 27, dklen=32)


def leggi(f=None):
    """L'accesso gia' salvato, {} se manca o non si legge."""
    try:
        d = json.loads((f or FILE).read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def salva(dati):
    """Tutto o niente: la dashboard vede la cartella, quindi il file nuovo le arriva subito."""
    if FILE.is_dir():                    # Docker acceso prima di scegliere la password: crea una cartella vuota con quel nome
        FILE.rmdir()
    FILE.parent.mkdir(mode=0o700, exist_ok=True)
    prova = FILE.with_name(FILE.name + ".part")
    prova.unlink(missing_ok=True)
    with os.fdopen(os.open(prova, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(json.dumps(dati))
        f.flush(); os.fsync(f.fileno())
    for x in range(50):
        try:
            return prova.replace(FILE)
        except PermissionError:          # Windows: la dashboard lo sta leggendo in questo istante
            if x == 49:
                raise
            time.sleep(.1)


def sposta():
    """Il file di prima si toglie solo dopo aver riletto la copia. Se ce n'e' gia' uno nuovo vale quello, e il vecchio diverso non si usa mai:
    in segreti/ scrive anche l'operaio, che non deve poter decidere chi entra."""
    if VECCHIO == FILE or VECCHIO.is_symlink() or not VECCHIO.is_file():
        return
    prima, ora = leggi(VECCHIO), leggi()
    if not FILE.exists() or FILE.is_dir():
        if not prima.get("impronta"):
            print("segreti/pannello.json non si legge: non spostato. Va scelta di nuovo la password.")
            return
        salva(prima)
        ora = leggi()
        print("Accesso spostato in segreti_pannello/: password e codice restano quelli di prima.")
    if ora and ora == prima:
        VECCHIO.unlink()
    else:
        print("ATTENZIONE: in segreti/pannello.json c'e' un accesso diverso da quello in uso: non vale. Se non serve, cancellalo.")


def main():
    sposta()
    utente = input("Nome utente [admin]: ").strip() or "admin"
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,32}", utente):
        sys.exit("Nome utente: da 3 a 32 lettere, numeri, punto, trattino. Niente salvato.")
    while True:
        print(f"Password: almeno {MINIMO} caratteri, usata solo qui. Mentre scrivi non si vede nulla: e' normale.")
        a = getpass.getpass("Password: ")
        if len(a) < MINIMO or len(set(a)) < 6 or utente.lower() in a.lower():
            print("Troppo corta, troppo ripetitiva o contiene il nome utente. Riprova.\n")
        elif len(a) > 200:
            print("Troppo lunga (massimo 200). Riprova.\n")
        elif a != getpass.getpass("Ripeti password: "):
            print("Non coincidono. Riprova.\n")
        else:
            break
    sale = secrets.token_bytes(16)
    dati = {"utente": utente, "sale": sale.hex(), "impronta": impronta(a, sale).hex(),
            "n": N, "r": R, "p": P, "sessioni": secrets.token_hex(32)}
    vecchi = leggi()
    if vecchi.get("totp"):
        dati["totp"] = vecchi["totp"]
    else:
        dati["senza_codice"] = True      # detto apposta: un file a cui il codice manca per errore non fa entrare nessuno
    salva(dati)
    print(f"Fatto: accesso salvato per «{utente}».")
    if "totp" not in dati:
        print("Si entra con la sola password. Consigliato anche il codice a 6 cifre: pagina Account, oppure  avvia codice")


if __name__ == "__main__":
    try:
        sposta() if sys.argv[1:] == ["sposta"] else main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nAnnullato, niente salvato.")
