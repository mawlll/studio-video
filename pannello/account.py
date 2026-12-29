"""Pagina «Account»: codice a 6 cifre facoltativo, password, uscita da tutti i dispositivi. Una sessione rubata non basta: per ogni cambio
servono la password e, se il codice e' attivo, un codice mai usato, con gli stessi freni della porta."""
import asyncio, base64, hashlib, re, secrets, time
from html import escape as t
from types import SimpleNamespace
from starlette.responses import RedirectResponse
from starlette.routing import Route
import qr
from avvisi import log
from sicurezza import evento, leggi_accesso

C = SimpleNamespace()                                    # quello che serve da web.py, messo da `rotte`
ATTESA, SBAGLI, MINIMO = 600, 5, 14                      # secondi per finire l'attivazione; errori dopo cui la sessione si chiude; come strumenti/password_pannello.py
# sessione -> (segreto da attivare, scadenza, accesso di allora); sessioni che devono ancora vedere il segreto; sessione -> quanti errori
nuovi, da_vedere, sbagli = {}, set(), {}


async def conferma(req, password=True):
    """L'accesso, se chi sta davanti ha dimostrato di essere lui; se no la risposta da dare. password=False: basta il codice, se c'e'."""
    m, s, chi = req.scope["modulo"], req.scope["sessione"], req.scope["chi"]
    if not all(C.tentativi.passa(*k) for k in chi["freni"]):
        evento("troppe", chi)
        return None, "Troppi tentativi: aspetta un minuto."
    a, cifre = leggi_accesso(), re.sub(r"\s", "", m.get("codice", ""))[:12]
    if not a:
        return None, "L'accesso salvato non si legge: va guardato dal PC."
    solo_password = "senza_codice" in a
    if not password and "senza_codice" not in a:
        buono = await asyncio.to_thread(C.accesso.solo_codice, cifre)
    else:
        if C.accesso.in_attesa >= 6:
            return None, "Troppe richieste insieme: riprova."
        C.accesso.in_attesa += 1
        try:
            a = await asyncio.to_thread(C.accesso._controlla, None, m.get("password", ""), cifre)
        finally:
            C.accesso.in_attesa -= 1
        buono = bool(a)
    if buono:
        sbagli.pop(s, None)
        return a, ""
    evento("conferma_fallita", chi)
    [C.colpi.segna(k) for k, _ in chi["freni"]]
    if len(sbagli) > 100:
        sbagli.clear()
    sbagli[s] = sbagli.get(s, 0) + 1
    if sbagli[s] >= SBAGLI:                              # chi ha trovato la pagina aperta non ha tentativi senza fine
        sbagli.pop(s, None)
        C.accesso.esci(s)
        return None, "Troppi errori: sei fuori. Rientra dalla pagina di accesso."
    if solo_password:
        return None, "Password non giusta."
    return None, ("Password o codice non giusti." if password else "Codice non giusto.") + " Ogni codice vale una volta sola: se l'hai appena usato, aspetta il prossimo."


def campi(codice, password=True):
    r = ""
    if password or not codice:
        r += '<label>Password di adesso<input name="password" type="password" autocomplete="current-password" maxlength="200" required></label>'
    if codice:
        r += '<label>Codice di 6 cifre<input name="codice" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]{6,7}" maxlength="7" required></label>'
    return r


def pagina(req, errore="", stato=200, bene=""):
    a = leggi_accesso() or {}
    attivo, g = "senza_codice" not in a, req.scope["gettone"]
    modulo = lambda via, dentro: f'<form method="post" action="/account/{via}" class="modulo"><input type="hidden" name="gettone" value="{g}">{dentro}</form>'
    if attivo:
        codice = ("<p>Attivo: per entrare servono la password e il codice del telefono.</p><details><summary>Togli il codice</summary>"
                  "<p class='allarme'>Senza codice basta la password. Se qualcuno la scopre, entra e comanda il tuo canale.</p>"
                  + modulo("togli", campi(True) + "<label class='casella'><input type='checkbox' name='sicuro' value='si' required> Ho capito, voglio entrare solo con la password</label><button>Togli il codice</button>") + "</details>")
    else:
        codice = ("<p>Non attivo: si entra con la sola password. Con il codice, chi scopre la password resta fuori.</p>"
                  "<p class='nota'>Serve un'app come Aegis, Google Authenticator o 2FAS sul telefono.</p>" + modulo("prepara", campi(False) + "<button>Attiva il codice</button>"))
    corpo = f"""<h1>Account</h1>{f"<p class='allarme' role='alert'>{t(errore)}</p>" if errore else ""}{f"<p class='bene' role='status'>{t(bene)}</p>" if bene else ""}
<section><h2>Codice di 6 cifre</h2>{codice}</section>
<section><h2>Password</h2>{modulo("password", campi(attivo) + f'''<label>Password nuova<input name="nuova" type="password" autocomplete="new-password" minlength="{MINIMO}" maxlength="200" required></label>
<label>Ripeti password nuova<input name="ancora" type="password" autocomplete="new-password" minlength="{MINIMO}" maxlength="200" required></label><p class="nota">Almeno {MINIMO} caratteri, usata solo qui.</p><button>Cambia la password</button>''')}</section>
<section><h2>Dispositivi</h2><p>Chiude tutti gli accessi aperti, anche questo, e fa dimenticare i dispositivi conosciuti.</p>{modulo("fuori", '<button class="piano">Esci da tutti i dispositivi</button>')}</section>
<p class="nota">Telefono perso? Sul PC lancia <code>python strumenti/codice_pannello.py togli</code>: serve il PC, non questa pagina.</p>"""
    return C.mostra(req, corpo, stato)


def fatto(req, a, cosa, bene, **k):
    """Scrive, chiude tutte le altre sessioni e ne da' una nuova a chi ha fatto il cambio."""
    try:
        if not C.accesso.cambia(a, **k):
            return pagina(req, "L'accesso è cambiato nel frattempo. Riprova.", 409)
    except OSError:
        log.error("accesso non scritto", exc_info=True)
        return pagina(req, "Non si è potuto scrivere: niente è cambiato. Va guardato dal PC.", 500)
    nuovi.clear()
    evento("accesso_cambiato", req.scope["chi"], cosa=cosa)
    log.error("accesso cambiato: %s", cosa, extra={"tipo": "AccessoCambiato_" + cosa})      # avviso in privato: se non sei stato tu, devi saperlo
    r = RedirectResponse(f"/account/{bene}", 303)
    C.biscotti(r, C.accesso.rilascia(leggi_accesso(), casa=req.scope["casa"]), req.scope["casa"])
    return r


async def prepara(req):
    a, no = await conferma(req)
    if not a:
        return pagina(req, no, 403)
    if "senza_codice" not in a:
        return pagina(req, "Il codice è già attivo.", 409)
    s = base64.b32encode(secrets.token_bytes(20)).decode()
    nuovi.clear()
    nuovi[req.scope["sessione"]] = s, time.monotonic() + ATTESA, a
    da_vedere.clear(); da_vedere.add(req.scope["sessione"])
    return RedirectResponse("/account/codice", 303)      # la pagina si puo' ricaricare senza rimandare la password


def codice(req):
    """Il segreto si vede una volta sola: se la pagina si riapre c'e' solo il posto per il codice, cosi' una sessione rubata non lo rilegge."""
    s, scade, _ = nuovi.get(req.scope["sessione"], (None, 0, None))
    if not s or scade < time.monotonic():
        return RedirectResponse("/account", 303)
    if req.scope["sessione"] not in da_vedere:
        return prova(req)
    da_vedere.clear()
    testo = f"otpauth://totp/Dashboard%20YouTube?secret={s}"            # come strumenti/codice_pannello.py
    return prova(req, f"""<h1>Inquadra il disegno</h1>
<p>Apri l'app dei codici, aggiungi un account e inquadra. Chi vede il disegno può fare i codici: niente foto e niente schermo condiviso.</p>
<p class="bottoni"><a class="bottone piano" href="{t(testo)}">Sei sul telefono? Apri nell'app dei codici</a></p>{qr.svg(testo)}
<p>Non si inquadra? Scrivi o incolla questa chiave, tipo «a tempo»:</p><p class="chiave" id="chiave_codice">{" ".join(re.findall(".{1,4}", s))}</p>
<p><button type="button" class="piano" data-copia="chiave_codice" hidden>Copia la chiave</button></p>
<p class="nota">Si vede una volta sola: se ricarichi la pagina sparisce. Il codice si attiva solo dopo la prova qui sotto, entro 10 minuti.</p>""")


def prova(req, sopra="", errore=""):
    return C.mostra(req, f"""{sopra or "<h1>Prova il codice</h1>"}{f"<p class='allarme' role='alert'>{t(errore)}</p>" if errore else ""}
{"" if sopra else "<p>Il disegno e la chiave si vedono una volta sola. Se l'app non li ha presi, <a href='/account'>ricomincia da capo</a>.</p>"}
<form method="post" action="/account/attiva" class="modulo"><input type="hidden" name="gettone" value="{req.scope["gettone"]}">
<label>Codice che vedi adesso nell'app<input name="codice" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]{{6,7}}" maxlength="7" required></label>
<button>Attiva</button></form><p><a href="/account">Lascia stare</a></p>""", 403 if errore else 200)


def attiva(req):
    s, scade, a = nuovi.get(req.scope["sessione"], (None, 0, None))
    if not s or scade < time.monotonic():
        return pagina(req, "Sono passati più di 10 minuti, o hai già finito. Ricomincia.", 409)
    if not all(C.tentativi.passa(*k) for k in req.scope["chi"]["freni"]) or not C.accesso.solo_codice(re.sub(r"\s", "", req.scope["modulo"].get("codice", ""))[:12], s):
        return prova(req, errore="Non è giusto. Aspetta il prossimo codice; se continua, controlla che l'ora del telefono sia automatica.")
    return fatto(req, a, "codice_attivato", "attivo", totp=s, senza_codice=None)


async def togli(req):
    if req.scope["modulo"].get("sicuro") != "si":
        return pagina(req, "Prima leggi l'avviso e spunta la casella.", 409)
    a, no = await conferma(req)
    if not a or "senza_codice" in a:
        return pagina(req, no or "Il codice non è attivo.", 403 if no else 409)
    return fatto(req, a, "codice_tolto", "tolto", totp=None, senza_codice=True)


async def password(req):
    m = req.scope["modulo"]
    n, a = m.get("nuova", ""), leggi_accesso() or {"utente": ""}
    if n != m.get("ancora", ""):
        return pagina(req, "Le due password nuove non coincidono.", 409)
    if not MINIMO <= len(n) <= 200 or len(set(n)) < 6 or a["utente"].lower() in n.lower():
        return pagina(req, f"Password nuova: almeno {MINIMO} caratteri, non ripetitiva e senza il nome utente.", 409)
    a, no = await conferma(req)
    if not a:
        return pagina(req, no, 403)
    sale = secrets.token_bytes(16)
    with C.accesso.scrypt:
        h = hashlib.scrypt(n.encode("utf-8", "replace"), salt=sale, n=2 ** 15, r=8, p=3, maxmem=2 ** 27, dklen=32)
    return fatto(req, a, "password_cambiata", "password", sale=sale.hex(), impronta=h.hex(), n=2 ** 15, r=8, p=3)


def fuori(req):
    a = leggi_accesso()
    if not a or not C.accesso.cambia(a):
        return pagina(req, "L'accesso è cambiato nel frattempo. Riprova.", 409)
    evento("accesso_cambiato", req.scope["chi"], cosa="esci_da_tutti")
    return RedirectResponse("/", 303)


BENE = {"attivo": "Codice attivo. Tutti gli altri accessi sono chiusi.", "tolto": "Codice tolto: da ora basta la password. Tutti gli altri accessi sono chiusi.",
        "password": "Password cambiata. Tutti gli altri accessi sono chiusi."}


def rotte(**k):
    C.__dict__.update(k)
    p = lambda via, f: Route(f"/account/{via}", f, methods=["POST"])
    return [Route("/account", pagina), Route("/account/codice", codice), *(Route(f"/account/{x}", lambda req, x=x: pagina(req, bene=BENE[x])) for x in BENE if x != "password"),
            Route("/account/password", lambda req: pagina(req, bene=BENE["password"]), methods=["GET"]), p("prepara", prepara), p("attiva", attiva), p("togli", togli), p("password", password), p("fuori", fuori)]
