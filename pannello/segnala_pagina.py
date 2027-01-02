"""La pagina «Segnala un problema»: scrivi, guardi l'anteprima (esattamente quello che parte), invii. C'e' solo se SEGNALAZIONI_URL e' valido.
La pagina non esce in rete: lascia la richiesta all'operaio (corsia.py) e aspetta com'e' andata, cosi' se non parte il testo resta nel modulo."""
import re, secrets, threading, time
from datetime import date
from types import SimpleNamespace
from urllib.parse import parse_qsl
from starlette.exceptions import HTTPException
from starlette.routing import Route
import collegamenti, segnala
from avvisi import log
from comune import ESITI, RICHIESTE_AI, battito, scrivi_json
from pagine import t
from sicurezza import Finestra

C, _uno = SimpleNamespace(), threading.Lock()
frequenza = Finestra(5, 3600)                            # invii l'ora
ATTESA = 30                                              # secondi per l'operaio


def _pagina(x):
    """Solo la sezione di provenienza («/v», «/musica»): il resto dell'indirizzo puo' essere il nome di un progetto."""
    m = re.match(r"/(?:[a-z]{1,20}(?=/|\Z)|\Z)", x or "")
    return m[0] if m else ""


def modulo(req, testo="", da="", errore=""):
    g = req.scope["gettone"]
    return C.mostra(req, f"""<h1>Segnala un problema</h1>{f'<div class="allarme" role="alert"><p>{t(errore)}</p></div>' if errore else ""}
<p>Scrivi che cosa stavi facendo e che cosa è andato storto. Prima di mandarlo vedi esattamente cosa parte.</p>
<form class="modulo" method="post" action="/segnala"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="da" value="{t(da)}">
<label>Che cosa è successo<textarea name="testo" rows="8" maxlength="{segnala.MASSIMO}" required>
{t(testo)}</textarea></label><button>Anteprima</button></form>""")


def anteprima(req, corpo, da, errore=""):
    g, giorno = req.scope["gettone"], date.today().isoformat()
    nascosti = f'<input type="hidden" name="gettone" value="{g}"><input type="hidden" name="da" value="{t(da)}"><input type="hidden" name="testo" value="{t(corpo)}">'
    return C.mostra(req, f"""<h1>Anteprima</h1>{f'<div class="allarme" role="alert"><p>{t(errore)}</p></div>' if errore else ""}
<p>Parte questo, e nient'altro:</p><pre class="anteprima">{t(segnala.componi(corpo, giorno, da))}</pre>
<p class="nota">Tolgo le email, gli indirizzi IP, i percorsi di file, le chiavi e le password che riconosco. Nomi di persone, di video o di file restano: controlla.</p>
<div class="fila bottoni"><form method="post" action="/segnala/invia">{nascosti}<input type="hidden" name="data" value="{giorno}"><button>Invia</button></form>
<form method="post" action="/segnala">{nascosti}<button class="piano" name="cambia" value="1">Modifica</button></form></div>""")


def _attiva():
    if not segnala.indirizzo():
        raise HTTPException(404)


def scrivi(req):
    _attiva()
    return modulo(req, da=_pagina(dict(parse_qsl(req.url.query, max_num_fields=8)).get("da")) if len(req.url.query) < 300 else "")


def guarda(req):
    _attiva()
    m = req.scope["modulo"]
    corpo, da = segnala.pulisci(m.get("testo", "")), _pagina(m.get("da"))
    if not corpo or m.get("cambia"):
        return modulo(req, corpo, da, "" if corpo else "Il testo è vuoto.")
    return anteprima(req, corpo, da)


def manda(req):
    _attiva()
    m = req.scope["modulo"]
    scritto = m.get("testo", "").replace("\r\n", "\n")
    corpo, da, giorno = segnala.pulisci(scritto), _pagina(m.get("da")), m.get("data", "")
    if not corpo:
        return modulo(req, "", da, "Il testo è vuoto.")
    if corpo != scritto or giorno != date.today().isoformat():      # parte solo quello che si e' visto
        return anteprima(req, corpo, da, "L'anteprima è cambiata: ricontrolla e premi di nuovo «Invia».")
    if not battito(ESITI / "battito.json"):
        return modulo(req, corpo, da, "Non è partita: l'operaio è spento, va riacceso dal PC.")
    if not _uno.acquire(blocking=False):
        return modulo(req, corpo, da, "Non è partita: ne sto già mandando un'altra.")
    try:
        if not frequenza.passa("tutti"):
            return modulo(req, corpo, da, "Non è partita: hai già mandato diverse segnalazioni. Riprova fra un'ora.")
        bene, detto = _aspetta(segnala.componi(corpo, giorno, da))
    finally:
        _uno.release()
    if bene:
        return C.mostra(req, f'<h1>Mandata</h1><p role="status">{t(detto)}</p><p><a href="/aiuto">Torna all\'aiuto</a></p>')
    return modulo(req, corpo, da, detto)


def _aspetta(testo):
    i = f"{time.time_ns():019d}-{secrets.token_hex(8)}"
    f = RICHIESTE_AI / f"{i}.json"
    try:
        RICHIESTE_AI.mkdir(exist_ok=True)
        scrivi_json(f, {"azione": "segnala", "quando": time.time(), "dati": {"testo": testo}}, 3)
    except OSError:
        log.error("segnalazione non messa in fila", exc_info=True)
        return False, "Non è partita: non riesco a scrivere la richiesta sul PC. Riprova fra poco."
    fine = time.monotonic() + ATTESA
    while time.monotonic() < fine:
        v = next((x for x in collegamenti.voci() if x["id"] == i), None)
        if v and v["stato"] in ("fatto", "errore"):
            return v["stato"] == "fatto", v["testo"]
        time.sleep(.2)
    try:
        f.unlink()                                       # ancora in fila: la ritiro, e di sicuro non parte
        return False, "Non è partita: l'operaio è impegnato. Riprova fra qualche minuto."
    except OSError:
        return False, "Non so se è partita: l'operaio non ha ancora risposto."


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/segnala", scrivi), Route("/segnala", guarda, methods=["POST"]), Route("/segnala/invia", manda, methods=["POST"])]
