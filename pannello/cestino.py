"""Il cestino dei progetti mai pubblicati. Solo l'operaio sposta i file. Ogni cassetto e' <nome>.<istante>, uno in progetti/.cestino/ e uno in uscite/.cestino/:
le due cartelle sono montate a parte, e da una all'altra non si sposta.
Dove sta il progetto dice dov'e' tutto: per eliminare si muove prima lui, per rimettere per ultimo. Cosi' un progetto non e' mai in vista senza le sue uscite,
dove c'e' scritto se e' gia' su YouTube: senza, si caricherebbe due volte. Se ci si spegne in mezzo, `sistema` finisce il lavoro alla riaccensione.
In uscite/ scrive anche il montatore: le cartelle si aprono senza seguire collegamenti (canale_comune.aperta) e si lavora solo da li'."""
import contextlib, fcntl, os, shutil, stat, time
from canale_comune import aperta
from comune import BUTTATO, CESTINO, GIORNI, PROGETTI, USCITE

VIA = ".via"                                             # cassetto gia' condannato: non si vede piu', si finisce di cancellare
APERTO = "Un file di questo video è aperto in un altro programma del PC. Chiudilo e riprova: non ho spostato niente."
INSISTI = 5


class Fermo(Exception):
    """Il motivo, da dire cosi' com'e'. Niente e' cambiato."""


@contextlib.contextmanager
def posti(radice):
    """(la cartella, il suo cestino), aperte."""
    with aperta(radice) as r:
        with contextlib.suppress(FileExistsError):
            os.mkdir(r / CESTINO, 0o755)
        with aperta(r / CESTINO) as c:
            yield r, c


def cartella(p):
    """True se c'e'. Se al suo posto c'e' altro (un collegamento, un file) ci si ferma."""
    try:
        m = os.stat(p, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISDIR(m):
        raise Fermo("Fra le cartelle di questo video c'è un collegamento: va guardato dal PC.")
    return True


def muovi(da, a):
    """Su Windows una cartella con un file aperto non si sposta: si insiste qualche secondo."""
    if os.path.lexists(a):
        raise FileExistsError(a.name)
    limite = time.monotonic() + INSISTI
    while True:
        try:
            return os.rename(da, a)
        except OSError:
            if time.monotonic() >= limite:
                raise
        time.sleep(.3)


def elimina(nome):
    x = f"{nome}.{int(time.time()):010d}"
    with posti(PROGETTI) as (pv, pc), posti(USCITE) as (uv, uc):
        if not cartella(pv / nome):
            raise Fermo("Il progetto non si trova più sul PC.")
        uscite = cartella(uv / nome)
        leggendo(pv / nome)
        try:
            muovi(pv / nome, pc / x)
        except OSError:
            raise Fermo(APERTO) from None
        try:
            uscite and muovi(uv / nome, uc / x)
        except OSError:
            try:
                muovi(pc / x, pv / nome)
            except OSError:
                return "avvisi", "Nel cestino, ma un file del video è ancora aperto in un altro programma: lo sposto appena si chiude."
            raise Fermo(APERTO) from None
    return "fatto", f"Nel cestino. Per {GIORNI} giorni lo puoi rimettere."


def leggendo(casa):
    """Voce e immagini fatte da un comando dal PC tengono un lucchetto ciascuna."""
    for dove, cosa in (("voce", "facendo la voce"), ("immagini", "cercando le immagini")):
        try:
            with open(casa / dove / ".blocco", "rb") as h:
                fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Fermo(f"Un comando dal PC sta {cosa} di questo video: aspetta che finisca.") from None
        except OSError:
            pass                                         # nessuna ancora


def rimetti(x):
    nome = BUTTATO.fullmatch(x)[1]
    with posti(PROGETTI) as (pv, pc), posti(USCITE) as (uv, uc):
        if not cartella(pc / x):
            raise Fermo("Non è più nel cestino.")
        if os.path.lexists(pv / nome) or os.path.lexists(uv / nome):
            raise Fermo(f"C'è già un progetto «{nome}»: elimina quello, poi rimetti questo.")
        uscite = cartella(uc / x)
        try:
            uscite and muovi(uc / x, uv / nome)
            muovi(pc / x, pv / nome)
        except OSError:                                  # quello che e' gia' tornato indietro lo rimette nel cestino `sistema`
            sistema()
            raise Fermo(APERTO) from None
    return "fatto", "Rimesso fra i progetti, com'era."


def svuota(x):
    """Per sempre. Prima il nome che lo toglie dalla vista e da «Rimetti»: cancellato a meta' non deve poter tornare senza sapere che era su YouTube."""
    with posti(PROGETTI) as (_, pc):
        if not cartella(pc / x):
            raise Fermo("Non è più nel cestino.")
        try:
            muovi(pc / x, pc / (x + VIA))
        except OSError:
            raise Fermo(APERTO) from None
    return ("fatto", "Cancellato per sempre dal PC.") if finisci(x) else ("avvisi", "Cancellato. Qualche file è ancora aperto in un altro programma: lo tolgo appena si chiude.")


def finisci(x):
    with posti(PROGETTI) as (_, pc), posti(USCITE) as (_, uc):
        for p in (uc / x, pc / (x + VIA)):               # il condannato per ultimo: finche' c'e', si sa che resta da finire
            try:
                if os.path.lexists(p):
                    shutil.rmtree(p)                     # non segue collegamenti: ne toglie il nome e basta
            except OSError:
                return False
    return True


def sistema(adesso=None):
    """Alla riaccensione e una volta l'ora: finisce quello che era rimasto a meta' e cancella cio' che e' scaduto."""
    adesso = adesso or time.time()
    with posti(PROGETTI) as (pv, pc), posti(USCITE) as (uv, uc):
        nomi = sorted((y.name for y in os.scandir(pc) if y.is_dir(follow_symlinks=False)), key=lambda x: x[-10:], reverse=True)      # il piu' recente per primo: le uscite rimaste sono sue
        for x in nomi:
            if (m := BUTTATO.fullmatch(x)) and not os.path.lexists(uc / x) and not os.path.lexists(pv / m[1]):
                try:
                    cartella(uv / m[1]) and muovi(uv / m[1], uc / x)
                except (OSError, Fermo):
                    pass                                 # ancora aperto: al prossimo giro
    for x in nomi:
        if x.endswith(VIA) and BUTTATO.fullmatch(x[:-len(VIA)]):
            finisci(x[:-len(VIA)])
        elif (m := BUTTATO.fullmatch(x)) and int(m[2]) + GIORNI * 86400 < adesso:
            with contextlib.suppress(Fermo):
                svuota(x)


FA = {"elimina": lambda e: elimina(e["nome"]), "rimetti": lambda e: rimetti(e["chiave"]), "svuota": lambda e: svuota(e["chiave"])}
