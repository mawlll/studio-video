"""«Segnala un problema»: pulizia del testo e invio al raccoglitore. Solo libreria standard: lo usano la pagina (anteprima) e l'operaio (invio).
Il testo non va in nessun registro."""
import json, os, re, time, unicodedata, urllib.error, urllib.request
from urllib.parse import urlsplit
from comune import SEGRETI

MASSIMO = 4000                                           # caratteri scritti da chi segnala
TETTO_INVIO = 20_000                                     # byte del messaggio intero: il raccoglitore ne accetta 32 KB
INTESTAZIONE = "Studio Video - segnalazione"


def indirizzo():
    """SEGNALAZIONI_URL, solo se e' un https senza credenziali, domande ne' pezzi strani. Se no None: la funzione non esiste."""
    u = os.environ.get("SEGNALAZIONI_URL", "").strip()
    if not u or len(u) > 300 or not u.isascii() or any(c <= " " or c == "\\" for c in u):
        return None
    try:
        p = urlsplit(u)
        p.port
    except ValueError:
        return None
    return u if p.scheme == "https" and p.hostname and "@" not in p.netloc and not p.query and not p.fragment and "?" not in u and "#" not in u else None


# --- pulizia: quello che dice chi sei o apre qualcosa. Meglio togliere troppo: chi scrive vede il risultato prima di mandarlo
PRIMA = [(re.compile(a), b) for a, b in (
    (r"://[^/\s@<>]+@", "://<utente>@"),
    (r"[\w.%+-]{1,64}(?:@|%40)[\w-]{1,63}(?:\.[\w-]{1,63})+", "<email>"),                                   # anche con le lettere accentate
    (r"(?i)\b(?:password|passwd)\s+(?:è|e'|is)\s+\S+", "<password>"),
    (r"(?i)\bapi[ _-]?key\s*[:=]\s*\S+", "<chiave>"),
    (r"(?i)([?&](?:key|sig|code|access_token)=)[^&\s\"'<>]+", r"\1<codice>"))]
DOPO = [(re.compile(a), b) for a, b in (
    (r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b", "<mac>"),
    (r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\.?\d)", "<ip>"),
    (r"(?i)\b(?:[0-9a-f]{1,4}:){3,7}:?[0-9a-f]{1,4}(?::{1,2}[0-9a-f]{1,4})*\b|\b(?:[0-9a-f]{1,4}:){1,6}:(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4})*)?", "<ip>"),
    (r"(?i)\bfile:[^\s\"'<>]+", "<percorso>"),
    # percorsi di Windows, di rete, di Unix: fino a dove possono finire (i nomi hanno spazi)
    (r"(^|[^A-Za-z0-9])(?:[A-Za-z]:[\\/]|\\\\|~[\\/])(?:[^\n\"<>|»”:]|:[^\s])*", r"\1<percorso>"),
    (r"(?<![\w/.\-~\\<])/[^/\s:|][^/\n:|]{0,200}/(?:[^\n\"<>|»”:]|:[^\s])*", "<percorso>"),      # anche dopo «:», «`», «>», virgole
    (r"(?i)(?:%[a-z_]{2,30}%|\$\{?(?:HOME|USERPROFILE)\}?)[\\/](?:[^\n\"<>|»”:]|:[^\s])*", "<percorso>"),
    (r"(?i)(?<![\w.])\\(?:users|home)\\(?:[^\n\"<>|»”:]|:[^\s])*", "<percorso>"),
    (r"(?<![\w.:/\\-])(?:[\w.-]{1,80}[\\/]){1,12}[\w.-]{1,80}\.[A-Za-z0-9]{1,8}(?![\w\\/])", "<percorso>"),
    (r"[A-Za-z0-9_-]{32,}", "<codice>"))]


def _riga(x):
    for r, con in PRIMA:
        x = r.sub(con, x)
    for r in SEGRETI:                                    # chiavi e gettoni: lo stesso filtro dei registri (comune.oscura)
        x = r.sub("[tolto]", x)
    for r, con in DOPO:
        x = r.sub(con, x)
    return x


def pulisci(testo):
    """Senza segni invisibili ne' di controllo, e senza dati personali. Rifarla sul risultato non cambia niente."""
    testo = unicodedata.normalize("NFC", testo[:2 * MASSIMO]).replace("\r\n", "\n").replace("\r", "\n")
    testo = "".join(c for c in testo if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Zl", "Zp")).strip()[:MASSIMO]
    for _ in range(6):                                   # una sostituzione puo' scoprirne un'altra
        nuovo = "\n".join(map(_riga, testo.split("\n")))[:MASSIMO].strip()      # le sostituzioni possono allungare
        if nuovo == testo:
            break
        testo = nuovo
    return testo


def componi(corpo, giorno, pagina):
    """Esattamente quello che parte."""
    return "\n".join([INTESTAZIONE, f"Data: {giorno}", *([f"Pagina: {pagina}"] if pagina else []), "", corpo])


class _Fermo(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None                                      # un rimando diventa un errore: il testo va solo dove e' stato detto


def invia(url, testo, tempo=10):
    """{"ok": True, "testo": ...} o {"ok": False, "errore": ...}, con parole gia' pronte per chi legge."""
    no = lambda x: {"ok": False, "tipo": "servizio", "errore": x}
    richiesta = urllib.request.Request(url, testo.encode("utf-8", "replace"), {"Content-Type": "text/plain; charset=utf-8", "User-Agent": "StudioVideo"})
    try:
        with urllib.request.build_opener(_Fermo).open(richiesta, timeout=tempo) as r:
            corpo, fine = b"", time.monotonic() + tempo
            while len(corpo) <= 10_000 and time.monotonic() < fine and (pezzo := r.read1(4096)):
                corpo += pezzo
        numero = json.loads(corpo)["numero"] if len(corpo) <= 10_000 else None
        if not (isinstance(numero, str) and re.fullmatch(r"[A-Za-z0-9]{1,12}", numero)):
            raise ValueError
    except urllib.error.HTTPError as e:
        e.close()
        return no("Non è partita: ci sono troppe segnalazioni in questo momento. Riprova fra qualche minuto." if e.code == 429 else f"Non è partita: il raccoglitore ha risposto con un errore ({e.code}).")
    except (ValueError, KeyError, TypeError, RecursionError):
        return no("Il raccoglitore ha risposto in modo strano: non so se è arrivata.")
    except Exception as e:                               # noqa: BLE001 - rete: si dice il tipo, mai il messaggio
        return no("Il raccoglitore non ha risposto in tempo: non so se è arrivata." if "timeout" in type(getattr(e, "reason", e)).__name__.lower()
                  else "Non è partita: il raccoglitore non si raggiunge. Controlla la connessione e riprova.")
    return {"ok": True, "testo": f"Segnalazione ricevuta, numero {numero}."}


def dal_modulo(testo):
    """La strada dell'operaio: ricontrolla tutto, la pagina non e' fidata."""
    url = indirizzo()
    if not url:
        return {"ok": False, "tipo": "richiesta", "errore": "Non è partita: l'operaio non ha l'indirizzo delle segnalazioni. Va riacceso dal PC."}
    if not (isinstance(testo, str) and testo.startswith(INTESTAZIONE + "\n") and len(testo.encode("utf-8", "replace")) <= TETTO_INVIO):
        return {"ok": False, "tipo": "richiesta", "errore": "Non è partita: richiesta non valida."}
    return invia(url, testo)
