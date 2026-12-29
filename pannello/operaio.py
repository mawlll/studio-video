"""Operaio della dashboard: una richiesta per volta, da un elenco chiuso. Nessuna porta. Parla con YouTube e Telegram; il montaggio lo fa fare
al montatore, che non ha rete ne' segreti, e aspetta che finisca.
Non si fida della pagina: ricontrolla tutto sui file. Prima di partire scrive «in corso»: quello che era in corso
a un riavvio diventa «incerto» e non riparte mai da solo.

CHI PUO' GIRARE INSIEME A CHI. Quattro gruppi e due lucchetti, che tiene anche il comando partito: «una_sola» in coda/montaggio/, comune col montatore;
«fuori» in coda/esiti/, dove scrive solo l'operaio, cosi' il montatore non puo' tenere fermo chi toglie un video:
  urgenti   via, privato, togli, annulla         lucchetto «fuori»
  corte     pubblica, telegram, canale_modifica, canale_ripristina      tutti e due i lucchetti
  lunghe    monta, carica, completa, canale_aggiorna, e le letture stati e statistiche      lucchetto «una_sola»
  a parte   anteprime dei testi (filo loro, canale_operaio.py) e testi con l'AI (corsia.py)      nessun lucchetto
1. Chi ha un lucchetto in comune non gira insieme: la fila e' una sola, e gli urgenti passano davanti a tutti.
2. Un urgente gira ACCANTO alle lunghe: durante l'attesa ognuna chiama `davanti` una volta al secondo. Aspetta solo una corta gia' partita
   (al massimo 5 minuti: toccano lo stesso video e in due si pesterebbero i piedi) o un altro urgente.
3. Le letture stati e statistiche si fermano se arriva un urgente, e si rifanno dopo: cosi' il permesso di YouTube non si rinnova in due.
   Quelle partite da sole lasciano il posto a qualunque richiesta.
4. Un'anteprima parte solo da ferma, o accanto a un montaggio o a un invio gia' avviato, che il permesso non lo toccano piu'. Gli altri comandi
   aspettano che finisca (un minuto al massimo); se fra chi aspetta c'e' un urgente, si interrompe subito e si rifa' dopo.
5. I testi con l'AI non usano ne' YouTube ne' i lucchetti: non aspettano e non fanno aspettare nessuno."""
import fcntl, logging, os, re, signal, sys, threading, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).parent))
import canale_operaio
from avvisi import log, prepara
from canale_comune import AZIONI_CANALE
from comando import lancia, occupa
from corsia import Corsia
from comune import (AZIONI, ESITI, FERMABILI, LETTURE, MONTAGGIO, NOME, OGNI, RICHIESTA, RICHIESTE, SCADE, URGENTI, USCITE, Rotto, battito, blocco,
                    elementi, leggi_json, presto, pulisci, scrivi_json, ultimo_incerto)

TEMPO = {"monta": 5460, "carica": 4 * 3600, "completa": 1800, "pubblica": 300, "telegram": 180, "privato": 90, "togli": 60, "stati": 60, "statistiche": 120}
CORTE = {"pubblica", "telegram", "canale_modifica", "canale_ripristina"}
TUTTE = AZIONI | LETTURE
COMANDO = {
    "carica": lambda e: ["youtube.py", "carica", e["nome"]],
    "completa": lambda e: ["youtube.py", "completa", e["nome"]],
    "pubblica": lambda e: ["youtube.py", "pubblica", e["chiave"], "--si"],
    "privato": lambda e: ["youtube.py", "privato", e["chiave"], "--si"],
    "togli": lambda e: ["tg.py", "togli", e["id"], "--si"],
    "telegram": lambda e: ["tg.py", "pubblica", e["id"], "--si"],
    "stati": lambda e: ["youtube.py", "stati"],
    "statistiche": lambda e: ["statistiche.py"],
}
CONTRO = {"annulla": FERMABILI, "via": FERMABILI, "privato": FERMABILI, "togli": ("telegram",)}      # chi toglie ferma cio' che in fila lo rimetterebbe fuori
ANNULLATA = ("Annullata: dopo averla chiesta hai chiesto di togliere il video.", "Annullata: l'hai fermata prima che partisse.")
PERMESSO = os.path.join(os.environ.get("SEGRETI", "/segreti"), "permesso.json")      # lo scrive «collega»: senza, il canale non e' mai stato collegato
TIENI, ATTESA = 300, int(os.environ.get("ATTESA_MONTATORE", 20))
PAROLE = [      # pezzo del messaggio dei comandi -> spiegazione
    ("message can't be deleted", "Telegram non lascia togliere questo post: di solito succede quando ha più di 48 ore, o se al bot manca il permesso di eliminare."),
    ("rifiuta deleteMessage: 429", "Telegram chiede di aspettare: riprova fra un minuto."),
    ("rifiuta deleteMessage: 403", "Il bot non è più nel canale, o non è più amministratore."),
    ("not enough rights", "Al bot manca il permesso di eliminare messaggi nel canale: si dà dalle impostazioni del canale, fra gli amministratori."),
    ("CHAT_ADMIN_REQUIRED", "Il bot non è amministratore del canale: si sistema dalle impostazioni del canale."),
    ("chat not found", "Telegram non trova il canale."),
    ("e' rovinato", "Il file che ricorda i post non torna: va guardato dal PC."),
    ("non si raggiunge", "YouTube non risponde."),
    ("non e' di questo canale", "Il video non è del canale collegato: non si tocca."),
    ("non trovato sul canale", "YouTube non trova più questo video sul canale."),
    ("voce mancante", "Manca la voce. Si crea dal PC, nella cartella del progetto: docker compose run --rm voce NOME"),
    ("permesso delle statistiche", "Il collegamento non ha il permesso delle statistiche. Il canale va ricollegato dal PC: i passi sono nella pagina Aiuto."),
    ("Analytics API non abilitata", "Nel progetto Google manca YouTube Analytics API: si abilita dal suo sito."),
    ("quota", "Punti di oggi finiti. Si riprova domani dopo le 9."),
    ("non collegato", "Il canale non è collegato. Si collega dal PC: i passi sono nella pagina Aiuto."),
    ("permesso scaduto", "Il permesso di YouTube è scaduto. Il canale va ricollegato dal PC: i passi sono nella pagina Aiuto."),
    ("canale diverso", "Il canale collegato non è quello giusto. Va ricollegato dal PC."),
    ("youtube.com/verify", "YouTube chiede di verificare il canale su youtube.com/verify, poi «Copertina e sottotitoli»."),
    ("non e' pubblico", "Il video non è pubblico su YouTube: niente post."),
    ("rimontato dopo", "Il video è stato rimontato dopo il caricamento: su YouTube c'è la versione vecchia."),
    ("Prima «completa»", "Copertina o sottotitoli sono cambiati: prima «Copertina e sottotitoli»."),
    ("un altro comando", "Su Telegram sta già lavorando un altro comando: riprova fra poco."),
    ("del canale collegato", "Il video non è del canale collegato: niente post."),
    ("TELEGRAM_TOKEN", "Manca il bot di Telegram: si collega dalla pagina Collegamenti."),
    ("TG_CANALE", "Manca il canale Telegram, o è scritto male. Si sceglie sul PC: i passi sono nella pagina Aiuto."),
    ("c'e' un collegamento", "Fra i file di questo video c'è un collegamento: va guardato dal PC."),
]
DUBBIO = re.compile(r"guardare|non risponde|a meta'|ERRORE: (?!HttpError 4)[A-Z]\w*(Error|Exception|Timeout|NotFound)\b|Telegram rifiuta \w+: 5|Traceback")
CERTO = re.compile(r"^(ERRORE: |Telegram rifiuta |gia' pubblicato|il video non e' |id del video|questo video non ha |\S+ e' rovinato|un altro comando Telegram|manca TELEGRAM_TOKEN|manca TG_CANALE|TG_CANALE in|usage:)")
LAVORO, SPENTO = MONTAGGIO / "lavoro.json", "Il montaggio è spento: va riacceso dal PC."
fine = threading.Event()
_guasti, _ferma, FERMA = {}, {"da": None, "detto": False}, int(os.environ.get("ATTESA_LUCCHETTO", 360))


def guasto(cosa):
    """Un file tenuto aperto un attimo da Windows non e' un errore: lo diventa se dura piu' di un minuto. Una riga al minuto."""
    ora = time.monotonic()
    g = _guasti.setdefault(cosa, [ora, 0])
    if not g[1] or ora - g[1] >= 60:
        g[1] = ora
        log.log(logging.ERROR if ora - g[0] >= 60 else logging.WARNING, cosa, exc_info=True)


class Registro:
    """L'unico che scrive in esiti/ e' l'operaio: la pagina lo legge soltanto."""
    def __init__(self):
        self.f = ESITI / "registro.json"
        d = leggi_json(self.f, 8 << 20)                  # se e' rotto ci si ferma: non si sa cosa e' gia' stato fatto
        self.voci = d["voci"] if d else []
        self.indietro = False                            # un esito non ancora scritto su disco

    def salva(self, insisti=0):
        self.voci = self.voci[-TIENI:]
        scrivi_json(self.f, {"voci": self.voci}, insisti)
        self.indietro = False

    def nuova(self, **k):
        v = {"id": "", "azione": "", "oggetto": "", "titolo": "", "stato": "in_corso", "avanzamento": None, "testo": "", "righe": [],
             "inizio": time.time(), "fine": None, "punti": 0, "caricamenti": 0,
             "giorno": datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()} | k
        if v["stato"] != "in_corso":
            v["fine"] = time.time()
        self.voci.append(v)
        try:
            self.salva(5)
        except OSError:                                  # non scritta = mai esistita: la richiesta si riprende dopo
            self.voci = [x for x in self.voci if x is not v]
            raise
        return v

    def chiudi(self, v, stato, testo):
        if stato == "incerto":                           # chi ha dato il comando puo' non essere piu' davanti alla pagina
            log.error("%s: esito incerto", v["azione"], extra={"tipo": "EsitoIncerto_" + v["azione"]})
        v |= {"stato": stato, "testo": testo, "fine": time.time(), "avanzamento": None}
        self.indietro = True
        self.recupera()

    def recupera(self):
        """Scrive l'esito rimasto indietro. Finche' non ci riesce non si prende altro lavoro."""
        try:
            if self.indietro:
                self.salva(10)
                _guasti.pop("esito non ancora scritto", None)
        except OSError:
            guasto("esito non ancora scritto")
        return not self.indietro


def interrotto(azione):
    if azione in URGENTI:
        return "incerto", "Interrotto a metà. Guarda qui sotto cosa risulta ancora fuori: rifarlo non fa danni."
    if azione in AZIONI_CANALE:
        return canale_operaio.interrotto(azione)
    if azione in LETTURE:
        return "errore", "Lettura interrotta: restano i dati di prima. Si può ripetere."
    return ("errore", "Interrotto a metà. Si può rimontare.") if azione == "monta" else (
        "incerto", "Interrotto a metà: guardare il canale Telegram prima di riprovare." if azione == "telegram" else
        "Interrotto a metà: guardare YouTube prima di riprovare.")


def certo(codice, righe):
    """La riga di un rifiuto sicuro: niente e' cambiato. Vuota se non si sa."""
    ultima = next((r for r in reversed(righe) if CERTO.search(r)), "")
    return ultima if codice in (1, 2) and not DUBBIO.search("\n".join(righe)) else ""


def com_e(chiave):
    try:
        return elementi().get(chiave)
    except OSError:
        return None


def esito_privato(e, codice, righe):
    a_mano = "mettilo privato a mano in YouTube Studio. Poi la pagina si mette a posto da sola alla prossima lettura, o premendo di nuovo «Metti privato»"
    if e and e["stato"] == "sparito":
        return "fatto", "Su YouTube questo video non c'è più."
    if e and e["id"] and e["stato"] == "privato":
        if any("programmato" in r for r in righe):
            return "avvisi", "Era già privato, ma su YouTube ha una data di uscita: quel giorno torna pubblico. Si toglie in YouTube Studio."
        return ("avvisi", "Privato, ma il controllo finale non è riuscito: dai un'occhiata in YouTube Studio.") if codice or any(
            r.startswith("ATTENZIONE") for r in righe) else ("fatto", "Era già privato." if "era gia' privato" in righe else "Privato.")
    if u := certo(codice, righe):
        if "non e' di questo canale" in u:
            return "errore", spiega([u], "")             # in YouTube Studio di questo canale non c'e': niente consigli
        return "errore", f"{'Punti di oggi finiti.' if 'quota' in u.lower() else spiega([u], 'YouTube ha detto no.')} Il video risulta ancora pubblico: {a_mano}."
    return "incerto", ("YouTube lo dà ancora pubblico" if any("lo da' ancora" in r for r in righe) else "Non si sa se è diventato privato") + f": riprova, o {a_mano}."


def esito_togli(e, codice, righe):
    if e and e["telegram"] is False:
        if any(r.startswith(("post non c'era", "questo video non ha un post")) for r in righe):
            return "fatto", "Il post non c'era già più."
        return ("avvisi", "Post tolto, ma la storia non si è scritta.") if codice or any(r.startswith("ATTENZIONE") for r in righe) else ("fatto", "Post tolto.")
    if u := certo(codice, righe):
        return "errore", spiega([u], "Telegram ha detto no.") + ("" if "altro comando" in u or "429" in u else
                                                                " Il post c'è ancora: toglilo a mano dal canale, poi premi di nuovo «Togli da Telegram» e la pagina si mette a posto.")
    return "incerto", "Telegram non ha confermato: non si sa se il post è stato tolto. Riprova: rifarlo non fa danni."


def esito_via(e, a, b):
    """Due parti indipendenti: si dice com'e' andata ognuna, e «fatto» solo se lo sono tutte e due."""
    y, g = esito_privato(e, *a), esito_togli(e, *b) if b else (
        ("fatto", "Nessun post da togliere.") if e and e["telegram"] is False else ("incerto", "Non si sa se c'è un post: guarda il canale."))
    bene = [x[0] in ("fatto", "avvisi") for x in (y, g)]
    stato = ("avvisi" if "avvisi" in (y[0], g[0]) else "fatto") if all(bene) else "meta" if any(bene) else "incerto" if "incerto" in (y[0], g[0]) else "errore"
    return stato, f"YouTube: {y[1]} Telegram: {g[1]}"


def giudica(azione, chiave, codice, righe):
    """L'esito si legge dai file scritti dai comandi, non solo dalla loro parola. Nel dubbio: incerto."""
    if azione in LETTURE:
        return ("fatto", "Letti da YouTube.") if codice == 0 else ("errore", spiega(righe, "YouTube non ha risposto: restano i dati di prima."))
    e = com_e(chiave)
    if azione in URGENTI:
        return {"privato": esito_privato, "togli": esito_togli}[azione](e, codice, righe)
    fatto = bool(e) and {"monta": codice == 0 and bool(e["video"]), "carica": bool(e["id"]), "completa": codice == 0,
                         "pubblica": e["stato"] == "pubblico", "telegram": bool(e["telegram"])}[azione]
    if fatto:
        avvisi = [r for r in righe if r.startswith("ATTENZIONE")]
        if codice or avvisi:
            return "avvisi", spiega(avvisi or righe, "Fatto, ma con qualcosa da guardare.")
        return "fatto", {"monta": "Montato.", "carica": "Caricato, privato.", "completa": "Copertina e sottotitoli a posto.",
                         "pubblica": "Pubblico.", "telegram": "Mandato su Telegram."}[azione]
    niente = azione == "carica" and not os.path.lexists(USCITE / chiave / "caricamento_in_corso")     # l'invio non e' mai partito
    if azione in ("monta", "completa") or niente or certo(codice, righe):
        ultima = next((r for r in reversed(righe) if CERTO.search(r)), "")
        return "errore", spiega([ultima] if ultima else righe, "Non riuscito.").replace("NOME", chiave)
    return interrotto(azione)[0], ("Non si sa se il post è uscito: guardare il canale Telegram prima di riprovare." if azione == "telegram"
                                   else "Non si sa com'è finita: guardare YouTube prima di riprovare.")


def spiega(righe, base):
    t = "\n".join(righe)
    return next((s for p, s in PAROLE if p.lower() in t.lower()), base)


def esegui(v, e, reg, uno):
    a = v["azione"]
    if a == "via":                                       # prima YouTube: il collegamento smette di funzionare. Poi il post, comunque sia andata
        parti = []
        for x in ("privato", "togli"):
            try:
                parti.append(comanda(v, x, e, reg, uno)[:2] if x == "privato" or e["telegram"] else None)
            except Exception:
                log.error("errore dell'operaio in «%s»", x, exc_info=True)
                parti.append((None, []))
        v["righe"] = [r for p in parti if p for r in p[1][-6:]]
        return reg.chiudi(v, *esito_via(com_e(v["oggetto"]), *parti))
    if a == "monta":
        uno.close()                                      # adesso lo prende il montatore
        codice, righe, fermato = fai_montare(v, e, segui(v, reg, True))
    else:
        codice, righe, fermato = comanda(v, a, e, reg, uno)
    v["righe"] = righe[-12:]
    # chi toglie si giudica sempre dai file: rifarlo non fa danni, e spesso e' riuscito anche se poi si e' fermato
    reg.chiudi(v, *(interrotto(a) if fermato and a not in URGENTI else giudica(a, v["oggetto"], codice, righe)))


def segui(v, reg, accanto):
    """Quello che si fa ogni secondo mentre un comando lavora: dirsi vivi, scrivere la barra, far passare gli urgenti."""
    visto = None

    def giro(avanzamento):
        nonlocal visto
        batti()
        if avanzamento != visto:
            v["avanzamento"] = avanzamento
            try:
                reg.salva()
                visto = avanzamento
            except OSError:                              # e' solo la barra: si riprova al giro dopo
                pass
        if accanto:
            davanti(reg)
    return giro


def comanda(v, azione, e, reg, uno):
    """(codice, righe, fermato); codice None se si e' fermato noi. Una lettura chiesta a mano lascia il posto a chi toglie un video, poi ricomincia."""
    for giri in range(3):
        giro = segui(v, reg, azione not in CORTE and azione not in URGENTI and azione not in LETTURE)
        codice, righe, fermato = lancia(COMANDO[azione](e), TEMPO[azione], (lambda x: (giro(x), not urgenti())[1]) if azione in LETTURE else giro, uno)
        if not (fermato and azione in LETTURE and urgenti()):
            break
        davanti(reg)
    return None if fermato else codice, righe, fermato


def davanti(reg):
    """Mentre gira un'azione lunga: se qualcuno vuole togliere un video, si fa subito, accanto. Non deve mai fermare quella lunga."""
    try:
        if reg.recupera():
            prendi(reg, soli=True)
    except Exception:
        guasto("urgente rimandata")


def fai_montare(v, e, giro):
    """(codice, righe, fermato) dal contenitore senza rete. Quello che scrive non e' fidato: si controlla e si ripulisce."""
    limite = time.monotonic() + TEMPO["monta"]
    try:
        scrivi_json(LAVORO, {"id": v["id"], "nome": e["nome"]}, 5)
        while battito(MONTAGGIO / "battito.json") and time.monotonic() < limite:
            try:
                d = leggi_json(MONTAGGIO / "esito.json", 1 << 16) or {}
            except Rotto:
                d = {}
            if d.get("id") == v["id"] and d.get("finito") is True:
                righe, codice = d.get("righe"), d.get("codice")
                righe = [pulisci(r, 300) for r in righe[-40:] if isinstance(r, str)] if isinstance(righe, list) else []
                return codice, righe, type(codice) is not int
            giro(None)
            time.sleep(1)
        return None, [], True
    finally:
        togli(LAVORO)                                    # senza ordine il montatore si ferma


def batti():
    """Dice alla pagina che l'operaio e' vivo. Se non riesce, pazienza: non deve fermare niente."""
    try:
        scrivi_json(ESITI / "battito.json", {"ora": time.time(), "montaggio": bool(battito(MONTAGGIO / "battito.json")), "ferma": _ferma["detto"], "collegato": os.path.exists(PERMESSO)})
    except OSError:
        pass


def togli(f):
    """Una richiesta gia' segnata in presi/ non riparte: se adesso non si cancella, si riprova al giro dopo."""
    try:
        f.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def collegamenti(chiave):
    """In uscite/ scrive anche il montatore: un collegamento farebbe mandare fuori un file che non e' del video. Qui si dice prima; la difesa
    vera e' in app/youtube.py, che apre ogni file senza seguirli, anche se arrivano a meta' dell'invio."""
    cartella = USCITE / chiave
    try:
        return cartella.is_symlink() or any(x.is_symlink() for x in os.scandir(cartella))
    except FileNotFoundError:
        return False


def montatore_pronto(reg):
    """Dopo un riavvio puo' arrivare qualche secondo dopo di noi. Intanto chi toglie un video passa."""
    limite = time.monotonic() + ATTESA
    while not (v := battito(MONTAGGIO / "battito.json")) and time.monotonic() < limite and not fine.wait(1):
        batti()
        davanti(reg)
    return bool(v)


def fila():
    """[(id, richiesta)] in ordine di arrivo, ognuna letta una volta sola. {} se non si legge: chi la prende la rifiuta."""
    r = []
    for n in sorted(x.name[:-5] for x in os.scandir(RICHIESTE) if x.name.endswith(".json") and x.is_file(follow_symlinks=False)):
        if RICHIESTA.fullmatch(n):
            try:
                r.append((n, leggi_json(RICHIESTE / f"{n}.json", 2048) or {}))
            except Rotto:
                r.append((n, {}))
    return r


def azione_di(d):
    return d["azione"] if isinstance(d.get("azione"), str) else ""


def urgenti(tutti=False):
    """C'e' qualcuno che aspetta di togliere un video (`tutti`: o qualunque altra cosa)? Nel dubbio no: chi chiede si ferma per questo."""
    try:
        return any(tutti or azione_di(d) in URGENTI for _, d in fila())
    except OSError:
        return False


def ferma(reg, azione, e, i):
    """Toglie dalla fila, senza farle partire, le richieste piu' vecchie di `i` che rimetterebbero fuori il video."""
    fatte = {v["id"] for v in reg.voci}
    for n, d in fila():
        if n < i and n not in fatte and d.get("oggetto") == e["chiave"] and azione_di(d) in CONTRO[azione]:
            reg.nuova(id=n, azione=d["azione"], oggetto=e["chiave"], titolo=e["titolo"][:200], stato="rifiutata", testo=ANNULLATA[azione == "annulla"])
            togli(RICHIESTE / f"{n}.json")


def libera(preso):
    """La fila non dovrebbe aspettare un lucchetto piu' di cinque minuti (regola 2). Oltre: qualcosa lo tiene stretto, si dice in pagina e per avviso."""
    ora = time.monotonic()
    if preso:
        _ferma.update(da=None, detto=False)
        return
    _ferma["da"] = _ferma["da"] or ora
    if ora - _ferma["da"] > FERMA and not _ferma["detto"]:
        _ferma["detto"] = True
        log.error("fila ferma: un lucchetto resta occupato", extra={"tipo": "FilaFerma"})


def prendi(reg, soli=False):
    """La prima richiesta in ordine di arrivo, ma chi toglie un video passa davanti (`soli`: solo quelle). Torna True se ha fatto qualcosa."""
    tutte = fila()
    prima = [x for x in tutte if azione_di(x[1]) in URGENTI]
    for i, d in (prima or tutte)[:1] if prima or not soli else ():
        a = azione_di(d)
        uno = occupa(*(["fuori"] if a in URGENTI else ["una_sola", "fuori"] if a in CORTE else ["una_sola"]))
        soli or libera(uno)
        if uno:                                          # preso: un comando di prima non e' ancora morto. Si aspetta, niente due insieme
            with uno:
                return una(reg, i, d, uno)
    if not soli and not tutte:
        libera(True)                                     # niente in fila: nessuno aspetta quel lucchetto
    return False


def una(reg, i, d, uno):
    f = RICHIESTE / f"{i}.json"
    if any(v["id"] == i for v in reg.voci):
        return togli(f)
    if azione_di(d) in AZIONI_CANALE:
        return reg.canale.prendi(f, i, d, reg, uno)
    azione, chiave, quando = d.get("azione"), d.get("oggetto"), d.get("quando")
    forma = set(d) == {"azione", "oggetto", "quando", "guardato"} and isinstance(azione, str) and isinstance(chiave, str) and type(quando) in (int, float)
    lettura = forma and azione in LETTURE and chiave == ""
    giusta = lettura or forma and azione in AZIONI and bool(NOME.fullmatch(chiave))
    spento = False
    if giusta and azione == "monta" and (e := elementi().get(chiave)) and not blocco(azione, e):
        spento = not montatore_pronto(reg)
    e, esito = {"titolo": "", "nome": "", "chiave": ""} if lettura else elementi().get(chiave) if giusta else None, None
    segno = ESITI / "presi" / i
    segno.parent.mkdir(exist_ok=True)
    try:                                                 # una sola volta per richiesta, chiunque la legga
        os.close(os.open(segno, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        nuova = True
    except FileExistsError:                              # presa ma mai scritta nel registro: nessun comando e' partito
        nuova = False
    fresca = giusta and time.time() - SCADE <= quando <= time.time() + 60       # confronto diretto: regge anche numeri enormi
    if not e:
        perche = "Richiesta non valida."
        azione, chiave = (azione, chiave) if giusta else ("", "")
    elif not nuova:
        perche = "Interrotta prima di partire: ripetila."
    elif not fresca:
        perche = "Richiesta troppo vecchia: non è partita."
    elif lettura:
        perche = presto(azione, reg.voci)
    else:
        perche = blocco(azione, e) or (SPENTO if spento else "Fra i file di questo video c'è un collegamento: va guardato dal PC."
                                       if azione in ("carica", "completa", "pubblica") and collegamenti(chiave) else None)
        if any(azione in CONTRO.get(v["azione"], ()) and v["oggetto"] == chiave and v["id"] > i and v["stato"] != "rifiutata" for v in reg.voci):
            perche = ANNULLATA[0]                        # senno' lo rimetterebbe fuori
        if not perche and AZIONI[azione][3] and ultimo_incerto(reg.voci, azione, chiave) and d["guardato"] is not True:
            perche = "L'ultima volta non si sa com'è finita: prima va guardato, poi confermato."
    try:
        if e and nuova and fresca and azione in CONTRO:
            ferma(reg, azione, e, i)
            if azione == "annulla":                      # si guarda il registro: vale anche se al giro prima ci si e' fermati a meta'
                u = next((v for v in reversed(reg.voci) if v["oggetto"] == chiave and v["azione"] in FERMABILI and v["id"] < i), None)
                gia = u and any(v["azione"] == "annulla" and v["oggetto"] == chiave and v["stato"] == "fatto" and v["id"] > u["id"] for v in reg.voci)
                if u and u["testo"] == ANNULLATA[1] and not gia:
                    esito = "fatto", f"«{AZIONI[u['azione']][0]}» era in fila: fermata, non è partita."
                else:
                    perche = "Non c'era più niente in fila da fermare: era già partita o finita. Guarda com'è adesso il video."
        v = reg.nuova(id=i, azione=azione, oggetto=chiave, titolo=e["titolo"][:200] if e else "",
                      **({"stato": "rifiutata", "testo": perche} if perche else {"stato": esito[0], "testo": esito[1]} if esito else
                         {"punti": TUTTE[azione][1], "caricamenti": TUTTE[azione][2]}))
    except OSError:
        nuova and togli(segno)                           # niente e' partito: si riprende al giro dopo
        raise
    if not perche and not esito:
        togli(f)
        try:
            with reg.canale.posto(v, azione in URGENTI):
                esegui(v, e, reg, uno)
        except Exception:                                # partito o no non si sa
            log.error("errore dell'operaio", exc_info=True)
            reg.chiudi(v, *interrotto(azione))
    return togli(f)


class Letture:
    """Quelle che partono da sole, solo da fermo e col lucchetto (regola 3 in testa al file): gli stati ogni quarto d'ora, i numeri una volta al giorno. Se una non riesce
    resta la lettura di prima, e la pagina dice di quando e'."""
    def __init__(self, canale):
        self.canale = canale
        self.stati, self.numeri, self.zitte = 0, 0, set()

    def presto(self):
        """Qualcosa e' cambiato: si rilegge fra poco."""
        self.stati = min(self.stati, time.monotonic() + 5)

    def forse(self):
        ora = time.monotonic()
        if ora >= self.stati:
            if self.fai("stati"):
                self.stati = ora + OGNI
        elif ora >= self.numeri:
            try:
                d = leggi_json(USCITE / "statistiche.json", 8 << 20) or {}
            except Rotto:
                d = {}
            p = d.get("provato")
            aspetta = p + (3 * 3600 if d.get("guasto") else 86400) - time.time() if type(p) in (int, float) and p <= time.time() else 0
            if aspetta > 0:                              # letti da poco, anche a mano
                self.numeri = ora + min(aspetta, 3600)
            elif self.fai("statistiche"):
                self.numeri = ora + 3 * 3600

    def fai(self, cosa):
        """False se il lucchetto e' preso o se qualcuno aspetta: si riprova al giro dopo."""
        uno = None if urgenti(True) else occupa()
        if not uno:
            return False

        def giro(_):
            batti()
            return not fine.is_set() and not urgenti(True)
        with uno, self.canale.posto({"azione": cosa}):
            codice, _, fermato = lancia(COMANDO[cosa](None), TEMPO[cosa], giro, uno)
        if fermato and urgenti(True):
            return False
        if codice or fermato:
            cosa in self.zitte or fine.is_set() or log.warning("%s: lettura da YouTube non riuscita", cosa)
            self.zitte.add(cosa)
        else:
            self.zitte.discard(cosa)
        return True


def pota():
    vecchi = time.time() - 7 * 86400
    for x in os.scandir(ESITI / "presi") if (ESITI / "presi").is_dir() else []:
        if x.stat(follow_symlinks=False).st_mtime < vecchi:
            togli(Path(x.path))


def main():
    prepara("operaio")
    lucchetto = open(ESITI / "lucchetto", "w")
    try:
        fcntl.flock(lucchetto, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("c'è già un altro operaio acceso")
    try:
        reg = Registro()
    except Rotto:
        log.error("coda/esiti/registro.json non si legge: guardarlo prima di riaccendere, dice cosa è già stato fatto", extra={"tipo": "RegistroRotto"})
        sys.exit(1)
    togli(LAVORO)                                        # un montaggio ordinato da un operaio che non c'e' piu'
    for v in reg.voci:
        if v["stato"] == "in_corso":
            reg.chiudi(v, *interrotto(v["azione"]))
    for s in (signal.SIGTERM, signal.SIGINT):            # finisce quello che sta facendo, poi esce
        signal.signal(s, lambda *_: fine.set())
    pota()
    canale = reg.canale = canale_operaio.Canale(batti, togli, fine, davanti, urgenti)
    canale.avvia()
    # collegamenti e testi con l'AI: fila loro, in fondo a un altro filo. Se la cartella non si puo' preparare i video vanno avanti lo stesso
    try:
        Corsia(fine, lambda nome: any(v["stato"] == "in_corso" and v["oggetto"] == nome for v in reg.voci)).avvia()
    except OSError:
        log.error("corsia dei testi non partita", exc_info=True)
    log.info("operaio pronto")
    letture = Letture(canale)
    while not fine.is_set():
        batti()
        try:
            if LAVORO.exists() and not togli(LAVORO):
                raise PermissionError
            if reg.recupera() and prendi(reg):
                letture.presto()
                continue
            if os.path.exists(PERMESSO):                        # senza canale collegato non c'e' niente da leggere: la pagina lo dice gia'
                letture.forse()
                if not reg.indietro and canale.forse_aggiorna(reg):
                    continue
            _guasti.pop("coda non leggibile", None)
        except OSError:
            guasto("coda non leggibile")
        fine.wait(2)
    reg.recupera()


if __name__ == "__main__":
    main()
