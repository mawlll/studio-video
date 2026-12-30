"""Accesso, sessioni, freni e registro degli attacchi. Se qualcosa non torna, non entra nessuno."""
import asyncio, base64, hashlib, hmac, ipaddress, json, logging, logging.handlers, os, re, secrets, threading, time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from comune import Rotto, leggi_json, pulisci, scrivi_json

FILE = Path(os.environ.get("PANNELLO_FILE", "/segreti/pannello.json"))
LOG = Path(os.environ.get("SICUREZZA_LOG", "/coda/sicurezza/pannello.log"))
DURATA, DISPOSITIVO = 12 * 3600, 180 * 86400
FINTO = {"utente": "", "sale": "00" * 16, "impronta": "00" * 32, "n": 2 ** 15, "r": 8, "p": 3, "sessioni": "", "totp": "A" * 32}


# --- registro degli attacchi: una riga «SICUREZZA {json}» per evento
_reg = logging.getLogger("sicurezza")
_reg.propagate = False
_reg.setLevel(logging.INFO)
_conti, _lucchetto = {}, threading.Lock()


def apri_registro():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    for h in (logging.handlers.RotatingFileHandler(LOG, maxBytes=2 << 20, backupCount=5, encoding="utf-8"), logging.StreamHandler()):
        h.setFormatter(logging.Formatter("%(message)s"))
        _reg.addHandler(h)


def evento(tipo, chi, **altro):
    """Al piu' 5 righe ogni 10 minuti per (ip, tipo); mai password, codici o gettoni."""
    giro = int(time.time() // 600)
    with _lucchetto:
        if len(_conti) > 5000:
            _conti.clear()
        g, n = _conti.get((chi["ip"], tipo), (giro, 0))
        n = n + 1 if g == giro else 1
        _conti[chi["ip"], tipo] = giro, n
    if n > 5:
        return
    d = {"tipo": tipo, "ip": chi["ip"], **{k: pulisci(chi.get(k, "")) for k in ("paese", "metodo", "path", "ua")}, **altro}
    _reg.info(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z SICUREZZA " + json.dumps(d, ensure_ascii=False))


# --- freni
LARGO = 3                                                # un blocco IPv6 /48 vale al massimo come tre /64


class Finestra:
    """Al piu' `quanti` eventi per chiave negli ultimi `secondi`."""
    def __init__(self, quanti, secondi, chiavi=20000):
        self.q, self.s, self.k, self.d = quanti, secondi, chiavi, {}

    def conta(self, k):
        c, ora = self.d.get(k), time.monotonic()
        while c and c[0] <= ora - self.s:
            c.popleft()
        return len(c) if c else 0

    def segna(self, k):
        if k not in self.d and len(self.d) >= self.k:     # pieno: via i piu' vecchi arrivati
            for x in list(self.d)[:self.k // 4]:
                del self.d[x]
        c = self.d.setdefault(k, deque(maxlen=LARGO * self.q + 1))
        c.append(time.monotonic())

    def pieno(self, k, volte=1):
        return self.conta(k) >= self.q * volte

    def passa(self, k, volte=1):
        if self.pieno(k, volte):
            return False
        self.segna(k)
        return True


def chi_e(scope):
    """IP solo da cf-connecting-ip (lo scrive Cloudflare). IPv6 a blocchi /64, e anche /48: chi ne ha uno ha 65536 /64."""
    h = {}
    for k, v in scope["headers"]:
        h.setdefault(k.decode("latin-1"), []).append(v.decode("latin-1"))
    v = h.get("cf-connecting-ip", [])
    try:
        ip = ipaddress.ip_address(v[0]) if len(v) == 1 else None
    except ValueError:
        ip = None
    freni = [(str(ipaddress.ip_network((ip, x), strict=False)), v) for x, v in ((64, 1), (48, LARGO))] if ip and ip.version == 6 else [(str(ip or "senza"), 1)]
    return h, {"ip": str(ip or ""), "freni": freni, "paese": h.get("cf-ipcountry", [""])[0][:8], "metodo": scope["method"][:12],
               "path": scope["path"], "ua": h.get("user-agent", [""])[0]}


# --- accesso
def leggi_accesso():
    """L'accesso salvato, oppure None: file assente, rotto o con numeri fuori misura. Il codice a 6 cifre e' facoltativo, ma chi non lo usa
    deve averlo detto («senza_codice»): un file che lo ha perso e basta non fa entrare nessuno."""
    try:
        d = leggi_json(FILE, 4096)
        return d and valido(d)
    except Rotto:
        return None


def valido(d):
    try:
        n, r, p = d["n"], d["r"], d["p"]
        if any(type(x) is not int for x in (n, r, p)) or not (2 ** 14 <= n <= 2 ** 17 and n & (n - 1) == 0 and 1 <= r <= 16 and 1 <= p <= 4) or 128 * r * (n + p + 2) > 2 ** 27:
            return None
        if not re.fullmatch(r"[A-Za-z0-9._-]{3,32}", d["utente"]) or len(bytes.fromhex(d["sale"])) < 16 or len(bytes.fromhex(d["impronta"])) != 32:
            return None
        if len(bytes.fromhex(d["sessioni"])) < 32 or not (d.get("senza_codice") is True and "totp" not in d or "senza_codice" not in d and len(base64.b32decode(d["totp"])) >= 16):
            return None
        # ogni cambio del file cambia la chiave: i cookie di prima non valgono piu'
        return d | {"chiave": hmac.new(bytes.fromhex(d["sessioni"]), json.dumps(d, sort_keys=True).encode(), "sha256").digest()}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def codice(totp, contatore):
    h = hmac.new(base64.b32decode(totp), contatore.to_bytes(8, "big"), "sha1").digest()
    q = h[-1] & 15
    return f"{(int.from_bytes(h[q:q + 4], 'big') & 0x7fffffff) % 10 ** 6:06d}"


class Accesso:
    def __init__(self):
        self.segno = LOG.with_name("ultimo_codice.json")  # resta dopo un riavvio: un codice vale una volta sola
        try:
            self.ultimo = int((leggi_json(self.segno, 200) or {"n": 0})["n"])
        except (Rotto, KeyError, TypeError, ValueError):
            self.ultimo = int(time.time() // 30) + 1
        self.uno, self.scrypt, self.in_attesa = threading.Lock(), threading.BoundedSemaphore(2), 0
        self.sessioni = {}                                # in memoria: «Esci» e il riavvio le chiudono davvero
        self.scrive = threading.Lock()

    def _controlla(self, utente, password, cifre):
        """Stesso lavoro qualunque cosa sia sbagliata, e anche se il codice non e' attivo. utente None = chi e' gia' dentro conferma chi e'."""
        a = leggi_accesso()
        b = a or FINTO
        with self.scrypt:
            h = hashlib.scrypt(password[:200].encode("utf-8", "replace"), salt=bytes.fromhex(b["sale"]), n=b["n"], r=b["r"], p=b["p"], maxmem=2 ** 27, dklen=32)
        ora, buono = int(time.time() // 30), 0
        for c in (ora - 1, ora, ora + 1):
            buono |= c * hmac.compare_digest(codice(b.get("totp") or FINTO["totp"], c).encode(), cifre.encode("utf-8", "replace"))
        serve = "senza_codice" not in b
        giusto = (hmac.compare_digest(h, bytes.fromhex(b["impronta"])) & (len(password) <= 200)
                  & hmac.compare_digest(hashlib.sha256((b["utente"] if utente is None else utente).encode("utf-8", "replace")).digest(), hashlib.sha256(b["utente"].encode()).digest()))
        with self.uno:
            if not (a and giusto and (buono > self.ultimo or not serve)):
                return None
            if serve:
                self._brucia(buono)
            return a

    def _brucia(self, contatore):
        """Un codice vale una volta sola. Se non si puo' scrivere non vale nemmeno quella."""
        scrivi_json(self.segno, {"n": contatore}, 3)
        self.ultimo = contatore

    def solo_codice(self, cifre, totp=None):
        """Un codice fresco, per chi e' gia' dentro. `totp` = quello nuovo che si sta attivando."""
        a, ora = leggi_accesso(), int(time.time() // 30)
        s = totp or (a or {}).get("totp")
        if not a or not s:
            return False
        buono = max([c for c in (ora - 1, ora, ora + 1) if hmac.compare_digest(codice(s, c).encode(), cifre.encode("utf-8", "replace"))], default=0)
        with self.uno:
            if not buono or buono <= self.ultimo and not totp:
                return False
            self._brucia(max(buono, self.ultimo))
            return True

    def cambia(self, a, **k):
        """Riscrive l'accesso partendo da quello appena controllato (`a`); None toglie il campo. Tutto o niente, e solo se il risultato e' buono.
        Il segreto delle sessioni e' sempre nuovo: cookie e dispositivi di prima non valgono piu'."""
        with self.scrive:
            if (leggi_accesso() or {}).get("chiave") != a["chiave"]:
                return False                              # cambiato nel frattempo, da qui o dal PC
            d = {x: y for x, y in (a | k | {"sessioni": secrets.token_hex(32), "chiave": None}).items() if y is not None}
            if not valido(d):
                raise ValueError("accesso non valido: non scritto")
            scrivi_json(FILE, d, 3)
            self.sessioni = {}
            return True

    async def entra(self, utente, password, cifre, noto=None, casa=False):
        """(cookie, cookie del dispositivo), None se rifiutato, False se ci sono gia' troppi calcoli in fila."""
        if self.in_attesa >= (8 if noto else 6):          # due posti restano a chi e' gia' entrato da quel dispositivo
            return False
        self.in_attesa += 1
        try:
            a = await asyncio.to_thread(self._controlla, utente, password, cifre)
        finally:
            self.in_attesa -= 1
        return self.rilascia(a, noto, casa) if a else None

    def rilascia(self, a, noto=None, casa=False):
        """(cookie, cookie del dispositivo) nuovi. `casa` = dati in http su questo computer: firma diversa, fuori non valgono nemmeno con l'altro nome."""
        s, scade = secrets.token_hex(32), int(time.time()) + DURATA
        self.sessioni = {k: v for k, v in self.sessioni.items() if v > time.time()}
        while len(self.sessioni) >= 10:
            self.sessioni.pop(next(iter(self.sessioni)))
        self.sessioni[s] = scade
        d, fino = noto or secrets.token_hex(16), int(time.time()) + DISPOSITIVO
        return f"{s}.{scade}.{self._firma(a, 'cookie' + '-casa' * casa, s, scade)}", f"{d}.{fino}.{self._firma(a, 'dispositivo' + '-casa' * casa, d, fino)}"

    @staticmethod
    def _firma(a, uso, s, scade):
        return hmac.new(a["chiave"], f"{uso}|{s}|{scade}".encode(), "sha256").hexdigest()

    def sessione(self, cookie, casa=False):
        """(sessione, gettone dei moduli) oppure None."""
        m = re.fullmatch(r"([0-9a-f]{64})\.([0-9]{10})\.([0-9a-f]{64})", cookie or "")
        a = leggi_accesso() if m else None
        if not a or not hmac.compare_digest(self._firma(a, "cookie" + "-casa" * casa, m[1], m[2]), m[3]) or int(m[2]) <= time.time() or m[1] not in self.sessioni:
            return None
        return m[1], self._firma(a, "modulo", m[1], m[2])

    def dispositivo(self, cookie, casa=False):
        """Chi da qui e' gia' entrato una volta. Non fa entrare: evita solo il freno messo per colpa degli altri."""
        m = re.fullmatch(r"([0-9a-f]{32})\.([0-9]{10})\.([0-9a-f]{64})", cookie or "")
        a = leggi_accesso() if m else None
        return m[1] if a and hmac.compare_digest(self._firma(a, "dispositivo" + "-casa" * casa, m[1], m[2]), m[3]) and int(m[2]) > time.time() else None

    def esci(self, s):
        self.sessioni.pop(s, None)
