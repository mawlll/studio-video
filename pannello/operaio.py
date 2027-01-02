"""Operaio della dashboard: una richiesta per volta, da un elenco chiuso. Nessuna porta. Parla con YouTube e Telegram; il montaggio lo fa fare
al montatore, che non ha rete ne' segreti, e aspetta che finisca.
Non si fida della pagina: ricontrolla tutto sui file. Prima di partire scrive «in corso»: quello che era in corso
a un riavvio diventa «incerto» e non riparte mai da solo.

CHI PUO' GIRARE INSIEME A CHI. Quattro gruppi e due lucchetti, che tiene anche il comando partito: «una_sola» in coda/montaggio/, comune col montatore;
«fuori» in coda/esiti/, dove scrive solo l'operaio, cosi' il montatore non puo' tenere fermo chi toglie un video:
  urgenti   via, privato, togli, annulla, ferma, tiktok_annulla, tiktok_sblocca      lucchetto «fuori»
  corte     pubblica, telegram, canale_modifica, canale_ripristina, elimina, rimetti, svuota      tutti e due i lucchetti
  lunghe    voce, immagini, monta, carica, completa, tiktok, canale_aggiorna, e le letture stati, tiktok_stati, tiktok_numeri, statistiche e consigli      lucchetto «una_sola»
  a parte   anteprime dei testi (filo loro, canale_operaio.py) e testi con l'AI (corsia.py)      nessun lucchetto
1. Chi ha un lucchetto in comune non gira insieme: la fila e' una sola, e gli urgenti passano davanti a tutti.
2. Un urgente gira ACCANTO alle lunghe: durante l'attesa ognuna chiama `davanti` una volta al secondo. Aspetta solo una corta gia' partita
   (al massimo 5 minuti: toccano lo stesso video e in due si pesterebbero i piedi) o un altro urgente.
3. Le letture si fermano se arriva un urgente, e si rifanno dopo: cosi' il permesso di YouTube non si rinnova in due.
   Quelle partite da sole lasciano il posto a qualunque richiesta.
4. Un'anteprima parte solo da ferma, o accanto alla voce, a un montaggio o a un invio gia' avviato, che il permesso non lo toccano piu'. Gli altri comandi
   aspettano che finisca (un minuto al massimo); se fra chi aspetta c'e' un urgente, si interrompe subito e si rifa' dopo.
5. «Fai tutto» (catena.py) non e' un lavoro: e' un segno. Mette in fila voce, immagini, montaggio e caricamento uno per volta, con le regole di tutti gli altri. «Ferma» e'
   un urgente: toglie il passo dalla fila o interrompe voce, immagini e montaggio; un caricamento partito no, si lascia finire.
6. I testi con l'AI non usano ne' YouTube ne' i lucchetti: non aspettano e non fanno aspettare nessuno.
7. «Pubblica» e «Programma» toccano solo YouTube. Telegram e TikTok, se spuntati, sono richieste a parte che seguito.py mette in fila dopo: ognuna col suo esito.
8. «Manda su TikTok» e' in due tempi: la copia la fa il montatore, l'invio il comando app/tiktok.py. Com'e' finita lo dice il registro di quello, che si guarda da soli
   finche' non c'e' l'ultima parola. Chi toglie il video da YouTube ferma anche un invio non ancora arrivato in fondo e toglie da Buffer quello in coda: seguito.py
   si ricorda quel no, e insiste finche' Buffer non conferma."""
import fcntl, json, logging, os, re, signal, sys, threading, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).parent))
import canale_comune, canale_operaio, cestino, comune
from avvisi import log, prepara
from canale_comune import AZIONI_CANALE
from catena import Catena, chiedi
from comando import lancia, occupa, parti
from corsia import Corsia
from seguito import Seguito
from comune import (ANCHE, AZIONI, CANALE_TIKTOK, RETI, SU, SU_BUFFER, CON_VUOTE, DAL_CESTINO, DA_SOLO, ESITI, FERMABILI, IN_BALLO, LETTURE, MONTAGGIO, NOME, OGNI, IDVIDEO, MODI, PUBBLICATO, RICHIESTA, RICHIESTE, SCADE, URGENTI, USCITE, Rotto, accenti, battito, blocco,
                    elementi, immagini, istante, leggi_json, presto, pubblicato, pulisci, quali, scene_da_cambiare, scrivi_json, serve_si, tiktok_dubbio, tiktok_fatti, tiktok_usciti, ultimo_incerto, SENZA_MOTIVO, perche)

TEMPO = {"voce": 5400, "immagini": 2400, "monta": 5460, "carica": 4 * 3600, "completa": 1800, "pubblica": 300, "programma": 300, "telegram": 180, "privato": 90, "sostituisci": 300, "togli": 60, "stati": 60, "statistiche": 120, "consigli": 900,
         "tiktok": 3600, "tiktok_annulla": 200, "tiktok_sblocca": 200, "tiktok_stati": 300, "tiktok_numeri": 300,
         "instagram": 3600, "instagram_annulla": 200, "instagram_sblocca": 200, "instagram_stati": 300}
CORTE = {"pubblica", "programma", "sostituisci", "telegram", "canale_modifica", "canale_ripristina", *cestino.FA}
TUTTE = AZIONI | LETTURE
COMANDO = {
    "immagini": lambda e: ["immagini.py", e["nome"], *(["--metti", str(e["scena"]), e["materiale"]] if e.get("materiale") else ["--cambia", str(e["scena"])] if e.get("scena") else ["--vuote"] if e.get("solo_vuote") else [])],
    "voce": lambda e: ["voce.py", e["nome"]],
    "carica": lambda e: ["youtube.py", "carica", e["nome"]],
    "completa": lambda e: ["youtube.py", "completa", e["nome"]],
    "pubblica": lambda e: ["youtube.py", "pubblica", e["chiave"], "--si"],
    "privato": lambda e: ["youtube.py", "privato", e["chiave"], "--si"],
    "programma": lambda e: ["youtube.py", "programma", e["chiave"], f"--data={e['data']}", "--si"],
    "sostituisci": lambda e: ["youtube.py", "sostituisci", e["chiave"], f"--vecchio={e['vecchio']}", "--modo", e["modo"], "--si", f"--giro={e['giro']}"],
    "togli": lambda e: ["tg.py", "togli", e["id"], "--si"],
    "telegram": lambda e: ["tg.py", "pubblica", e["id"], "--si"],
    "stati": lambda e: ["youtube.py", "stati"],
    "statistiche": lambda e: ["statistiche.py"],
    "consigli": lambda e: ["consigli.py"],
    "tiktok_numeri": lambda e: ["tiktok.py", "numeri"],
}
for r, campo in (("tiktok", "canale"), ("instagram", "canale_ig")):      # app/tiktok.py e app/instagram.py: stessi comandi
    COMANDO |= {r: lambda e, r=r, campo=campo: [f"{r}.py", "pubblica", e["nome"], *([f"--data={e['data']}"] if e.get("data") else []), f"--canale={e[campo]}", *(["--guardato"] if e.get("guardato") else []), "--si"],
                f"{r}_annulla": lambda e, r=r: [f"{r}.py", "annulla", e["nome"], "--si"],
                f"{r}_sblocca": lambda e, r=r: [f"{r}.py", "sblocca", e["nome"], e["come"], "--si"],
                f"{r}_stati": lambda e, r=r: [f"{r}.py", "stati"]}
DATA = re.compile(r"(20\d\d-\d\d-\d\dT\d\d:\d\d:00Z)?")     # «programma»: vuota toglie la data
CONTRO = {"annulla": FERMABILI, "via": FERMABILI, "privato": FERMABILI, "togli": ("telegram",), "ferma": ("tutto",), "tiktok_annulla": ("tiktok",), "instagram_annulla": ("instagram",)}      # chi toglie ferma cio' che in fila lo rimetterebbe fuori
ANNULLATA = ("Annullata: dopo averla chiesta hai chiesto di togliere il video.", "Annullata: l'hai fermata prima che partisse.")
PERMESSO = os.path.join(os.environ.get("SEGRETI", "/segreti"), "permesso.json")      # lo scrive «collega»: senza, il canale non e' mai stato collegato
FERMATO = "Fermato da te. Quello che era già fatto resta."
OCCUPATO = "Sto già facendo tutto da solo: aspetta che finisca, o tocca «Ferma»."
ACCESO = time.time()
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
    ("voce mancante", "Manca la voce di una scena: tocca «Fai tutto»."),
    ("permesso delle statistiche", "Il collegamento non ha il permesso delle statistiche. Il canale va ricollegato dal PC: i passi sono nella pagina Aiuto."),
    ("Analytics API non abilitata", "Nel progetto Google manca YouTube Analytics API: si abilita dal suo sito."),
    ("quota", "Punti di oggi finiti. Si riprova domani dopo le 9."),
    ("non collegato", "Il canale non è collegato. Si collega una volta sola, dal PC: i passi sono nella pagina Aiuto."),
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
VOCE = [        # lo stesso per app/voce.py; vale la prima che si trova
    ("rovinato: chiavi a pagamento ferme", "Le letture gratuite sono finite e il registro delle spese è rovinato: per prudenza non spendo. Va guardato dal PC."),
    ("Chiave a pagamento: credito esaurito", "Credito esaurito: la chiave Gemini a pagamento va bene, ma non ha più saldo, e quelle gratuite per oggi sono finite. Ricarica il credito sul sito di Google (AI Studio, Fatturazione), oppure aspetta domani dopo le 9."),
    ("forse credito o tetto", "Gemini non accetta la chiave a pagamento e non dice perché: può essere il credito esaurito, o il tetto messo su Google. Guarda in AI Studio, Fatturazione."),
    ("tetto di spesa di oggi raggiunto", "Le letture gratuite di oggi sono finite, e il tetto di spesa non ne permette altre a pagamento. Domani dopo le 9 tornano quelle gratuite."),
    ("manca GEMINI_API_KEY", "Per fare la voce serve una chiave Gemini."),
    ("chiavi finite per oggi", "Le letture gratuite di oggi sono finite. Tornano domani dopo le 9."),
    ("gia' in corso", "La voce di questo video la sta già facendo un altro comando, dal PC."),
    ("rifiutato o troncato", "Gemini non ha voluto leggere il testo di una scena: correggilo in Scrivi."),
    ("non accettati", "Gemini non ha accettato il testo di una scena: correggilo in Scrivi."),
    ("voce non salvata", "Non riesco a scrivere sul disco del PC."),
    ("ERRORE: Gemini", "Gemini in questo momento non risponde bene. Riprova fra qualche minuto."),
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
        v |= {"stato": stato, "testo": testo, "fine": time.time(), "avanzamento": None, "arrivato": v["avanzamento"]}      # la barra di chi si ferma resta dov'era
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


def interrotto(azione, chiave=""):
    if azione in RETI:                                   # quello che conta l'ha scritto app/tiktok.py prima di ogni passo
        return esito_tiktok(com_e(chiave), [], f"Interrotto prima di partire: su {RETI[azione]} non è uscito niente. Si può rifare.", azione)
    if azione == "voce":
        return "errore", "Interrotta a metà. Le letture già fatte restano."
    if azione in cestino.FA:
        return "errore", "Interrotto a metà. Non si è perso niente: guarda se il video è fra i progetti o nel cestino."
    if azione in URGENTI:
        return "incerto", "Interrotto a metà. Guarda qui sotto cosa risulta ancora fuori: rifarlo non fa danni."
    if azione in AZIONI_CANALE:
        return canale_operaio.interrotto(azione)
    if azione in LETTURE:
        return "errore", "Lettura interrotta: restano i dati di prima. Si può ripetere."
    if azione == "immagini":
        return "errore", "Interrotta a metà: le immagini già scelte restano. Si può riprendere."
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
        return "errore", f"{'Punti di oggi finiti.' if 'quota' in u.lower() else motivo('privato', [u])} Il video risulta ancora pubblico: {a_mano}."
    return "incerto", ("YouTube lo dà ancora pubblico" if any("lo da' ancora" in r for r in righe) else "Non si sa se è diventato privato") + f": riprova, o {a_mano}."


def esito_programma(codice, righe):
    if codice == 0 and any(r.startswith("PROGRAMMATO:") for r in righe):
        return "fatto", "Programmato: resta privato, e quel giorno YouTube lo pubblica."
    if codice == 0 and any(r.startswith("PROGRAMMAZIONE TOLTA") for r in righe):
        return "fatto", "Data tolta: resta privato."
    if u := certo(codice, righe):
        return "errore", ("Punti di oggi finiti." if "quota" in u.lower() else motivo("programma", [u]))
    return "incerto", "Non si sa se la data è cambiata: guarda in YouTube Studio."


def esito_togli(e, codice, righe):
    if e and e["telegram"] is False:
        if any(r.startswith(("post non c'era", "questo video non ha un post")) for r in righe):
            return "fatto", "Il post non c'era già più."
        return ("avvisi", "Post tolto, ma la storia non si è scritta.") if codice or any(r.startswith("ATTENZIONE") for r in righe) else ("fatto", "Post tolto.")
    if u := certo(codice, righe):
        return "errore", motivo("togli", [u]) + ("" if "altro comando" in u or "429" in u else
                                                                " Il post c'è ancora: toglilo a mano dal canale, poi premi di nuovo «Togli da Telegram» e la pagina si mette a posto.")
    return "incerto", "Telegram non ha confermato: non si sa se il post è stato tolto. Riprova: rifarlo non fa danni."


def esito_sostituisci(e, giro, codice, righe):
    """Conta il segno scritto dal comando nel file del nuovo, e solo quello di questa richiesta: «fatto» solo se il vecchio e' stato riletto tolto."""
    s = e["sostituisce"] if e and giro and e["sostituisce"].get("giro") == giro else {}
    attenti = [r for r in righe if r.startswith("ATTENZIONE")]
    if s.get("fatto") is True:
        testo = "Sostituito: il nuovo è pubblico, il vecchio è " + ("cancellato." if s.get("modo") == "cancella" else "privato.")
        if s.get("sparito") is True and s.get("modo") != "cancella":
            return "avvisi", "Il nuovo è pubblico. Il vecchio non è più su YouTube: non si può rimettere."
        if any("programmato" in r for r in righe):
            return "avvisi", testo + " Ma il vecchio ha una data di uscita su YouTube: quel giorno torna pubblico. Si toglie in YouTube Studio."
        if codice or any("mai messi su YouTube" not in r for r in attenti):
            return "avvisi", testo + " Dai un'occhiata in YouTube Studio: un controllo non è riuscito."
        return ("avvisi", testo + " Al nuovo manca la copertina o i sottotitoli: tocca «Copertina e sottotitoli».") if attenti else ("fatto", testo)
    u, t = certo(codice, righe), "\n".join(righe)
    if "il nuovo non risulta ancora pubblico" in t:
        return "meta", "YouTube non dà ancora il nuovo per pubblico: il vecchio non è stato toccato. Ripeti «Sostituisci» fra qualche minuto."
    if s and u:
        return "meta", f"Il nuovo è pubblico, ma il vecchio c'è ancora: {spiega([u], 'YouTube ha detto no.')} Poi ripeti «Sostituisci» con lo stesso video: riprende da qui."
    if s:
        return "meta", "Il nuovo è su YouTube, ma non so se il vecchio è stato tolto. Guarda in YouTube Studio, o ripeti «Sostituisci» con lo stesso video: riprende da qui."
    if u:
        return "errore", next((d for p, d in (
            ("sta ancora elaborando", "YouTube sta ancora elaborando il video nuovo: riprova fra qualche minuto."), ("il video vecchio non c'e'", "Il video vecchio non è più sul canale."),
            ("il video nuovo non e' sul canale", "Il video nuovo non è più sul canale."), ("non e' di questo canale", "Quel video non è del canale collegato: non lo tocco."),
            ("YouTube non si raggiunge", "YouTube non si raggiunge.")) if p in t), spiega([u], "YouTube ha detto no.")) + " Stavolta il vecchio non è stato toccato."
    return "incerto", "Non si sa com'è finita: il vecchio si tocca solo dopo che il nuovo è pubblico. Guarda in YouTube Studio, poi si può ripetere."


def esito_via(e, a, b):
    """Due parti indipendenti: si dice com'e' andata ognuna, e «fatto» solo se lo sono tutte e due."""
    y, g = esito_privato(e, *a), esito_togli(e, *b) if b else (
        ("fatto", "Nessun post da togliere.") if e and e["telegram"] is False else ("incerto", "Non si sa se c'è un post: guarda il canale."))
    bene = [x[0] in ("fatto", "avvisi") for x in (y, g)]
    stato = ("avvisi" if "avvisi" in (y[0], g[0]) else "fatto") if all(bene) else "meta" if any(bene) else "incerto" if "incerto" in (y[0], g[0]) else "errore"
    return stato, f"YouTube: {y[1]} Telegram: {g[1]}" + "".join(resta_tiktok(e, f" {n}: ", x) for x, n in RETI.items())


def resta_tiktok(e, prima=" ", rete="tiktok"):
    """Chi toglie da YouTube deve sapere che cosa resta su TikTok (o Instagram)."""
    s, n = ((e or {}).get(rete) or {}).get("stato"), RETI[rete]
    testo = {"pubblicato": f"su {n} il video resta, si toglie solo dal sito di {n}.", "in_corso": f"Buffer lo sta mandando su {n}: lì si toglie solo dal sito di {n}.",
             "programmato": f"è in coda per {n}, lo tolgo anche da lì.", "invio": f"non si sa se è anche su {n}: guarda sul tuo profilo."}.get(s)
    return f"{prima}{testo if prima.endswith(': ') else testo[:1].upper() + testo[1:]}" if testo else ""


def detto(ultima):
    """Il motivo con le parole del programma, quando non ce n'e' uno piu' semplice."""
    return f" Il programma dice: «{ultima[8:].strip()[:200]}»." if ultima.startswith("ERRORE: ") else ""


def esito_voce(e, codice, righe):
    t, manca = "\n".join(righe), e["senza_voce"] if e else 1
    if codice == 0 and not manca:
        return ("avvisi", "Voce pronta, ma una lettura è più lunga del previsto: ascoltala nel video prima di pubblicare.") if "audio lungo" in t else ("fatto", "Voce pronta.")
    ultima = next((r for r in reversed(righe) if r.startswith("ERRORE")), "")
    perche = next((s for p, s in VOCE if p in (t if "chiavi finite" in ultima else ultima)), "La voce non è riuscita." + detto(ultima))
    if "chiave a pagamento «" in ultima:                 # c'e', ma scelta solo per i testi: per spendere serve un si' suo
        perche += " Hai anche una chiave a pagamento, che per la voce non uso: si accende in Collegamenti."
    elif "chiavi finite" in ultima and re.search(r"ATTENZIONE: chiave .*rifiutata", t):
        perche += " Una chiave è stata rifiutata da Google: guarda in Collegamenti."
    return "errore", perche


def parola(righe, base):
    """Il motivo di app/tiktok.py: e' gia' scritto per chi legge, mancano solo gli accenti."""
    u = next((r[8:].removeprefix("esito ignoto: ").strip() for r in reversed(righe) if r.startswith("ERRORE: ")), "")
    if not u or re.fullmatch(r"\w+", u):                 # solo il nome di un guasto non previsto
        return base
    u = accenti(pulisci(u, 300)).rstrip(".")
    return u[:1].upper() + u[1:] + "."


def esito_tiktok(e, righe, base=None, rete="tiktok"):
    """Si legge dal registro di app/tiktok.py (o instagram.py)."""
    n = RETI[rete]
    v, base = e and e[rete] or {"stato": None if e else "rotto"}, base or f"L'invio a {n} non è riuscito."
    if v["stato"] == "programmato":
        return "fatto", f"In coda per {n}: esce da solo all'ora scelta, anche a PC spento."
    if v["stato"] == "in_corso":
        return "fatto", f"Buffer lo sta mandando su {n}. Com'è finita lo guardo da solo."
    if v["stato"] == "pubblicato":
        return "fatto", f"È su {n}."
    if v["stato"] in ("invio", "perso", "rotto"):
        return "incerto", f"Non si sa se è uscito su {n}. Da solo non lo rimando: guarda sul tuo profilo, poi dillo nella pagina del video, alla voce {n}."
    return "errore", parola(righe, v.get("testo") if v["stato"] == "errore" and v.get("testo") else base)


def esito_negato(e, righe, base, rete="tiktok"):
    """Il proprietario ha tolto il video mentre l'invio era gia' da Buffer."""
    s, n = (e and e[rete] or {}).get("stato"), RETI[rete]
    return {"programmato": ("avvisi", "Era già partito, ed è in coda da Buffer: adesso lo tolgo."), "annullato": ("avvisi", f"Era già partito: l'ho tolto dalla coda. Su {n} non esce."),
            "in_corso": ("avvisi", f"Era già partito: su {n} esce lo stesso. Si toglie solo dal sito di {n}, dal tuo profilo."),
            "invio": ("incerto", "Non si sa se è arrivato in coda. Lo cerco in Buffer, e se c'è lo tolgo." if e and e[rete] and e[rete]["quando"] else esito_tiktok(e, righe, None, rete)[1])}.get(s) or esito_tiktok(e, righe, base, rete)


def esito_dopo_tiktok(azione, e, codice, righe):
    rete = azione.split("_")[0]
    v, n = e and e[rete] or {"stato": None if e else "rotto"}, RETI[rete]
    if azione.endswith("_annulla"):
        if v["stato"] == "annullato":
            return "fatto", f"Tolto dalla coda: su {n} non esce."
        return "incerto" if v["stato"] == "programmato" and any("esito ignoto" in r for r in righe) else "errore", parola(righe, "Non sono riuscito a toglierlo dalla coda. Riprova: rifarlo non fa danni.")
    if codice == 0:
        return "fatto", {None: f"Segnato: su {n} non c'è. Si può mandare di nuovo.", "pubblicato": f"Segnato: su {n} c'è.", "programmato": "L'ho ritrovato: è nella coda di Buffer, esce da solo.",
                         "in_corso": "L'ho ritrovato: Buffer lo sta mandando.", "errore": "L'ho ritrovato in Buffer: non è uscito."}.get(v["stato"], "Segnato.")
    return "errore", parola(righe, "Buffer non risponde: riprova fra poco.")


def giudica(azione, chiave, codice, righe):
    """L'esito si legge dai file scritti dai comandi, non solo dalla loro parola. Nel dubbio: incerto."""
    if azione in RETI:
        return esito_tiktok(com_e(chiave), righe, None, azione)
    if azione in SU_BUFFER:
        return esito_dopo_tiktok(azione, com_e(chiave), codice, righe)
    if azione in LETTURE:
        da = "Buffer" if azione == "tiktok_numeri" else "YouTube"
        return ("fatto", f"Letti da {da}.") if codice == 0 else ("errore", spiega(righe, f"{da} non ha risposto: restano i dati di prima."))
    e = com_e(chiave)
    if azione == "voce":
        return esito_voce(e, codice, righe)
    if azione == "immagini" and codice == 0:
        avvisi, scelte = [r for r in righe if r.startswith("ATTENZIONE")], immagini(chiave)
        n, cieche = sum(v.get("tipo") in ("foto", "clip") for v in scelte.values()), sum(v.get("controllata") is False for v in scelte.values())
        doppie = sorted(i for i, v in scelte.items() if v.get("ripetuta"))
        if vuote := e["vuote"] if e else []:
            testo = f"Attenzione, scena vuota: {quali(vuote)}. Scene con foto o clip: {n} su {len(scelte)}."
        elif e and n < len(e["scene_foto"]):             # le altre non sono ancora state cercate
            testo = f"Scene con foto o clip: {n} su {len(e['scene_foto'])}."
        else:
            testo = "Tutte le scene hanno una foto o una clip."
        testo += f" {'La scena' if len(doppie) == 1 else 'Le scene'} {', '.join(map(str, doppie))}: immagine ripetuta da un'altra, tagliata diversa. La puoi cambiare." if doppie else ""
        testo += f" Non controllate dall'AI: {cieche}." if cieche else ""
        testo += " Una foto o un video tuoi non hanno più la loro scena nel copione nuovo: non li uso, il file resta sul PC." if any("non hanno più la loro scena" in r for r in avvisi) else ""
        testo += f" Hai cambiato il testo dove c'è una cosa tua (scena {', '.join(map(str, e['da_confermare']))}): controlla che vada ancora bene." if e and e["da_confermare"] else ""
        if any("resta l'immagine di prima" in r for r in avvisi):
            testo = "I siti delle immagini non rispondono: resta quella di prima. Riprova fra poco." if any("le fonti non rispondono" in r for r in avvisi) else "Non trovo altro di adatto: resta l'immagine di prima. Puoi metterne una tua."
        return "avvisi" if avvisi else "fatto", testo
    if azione in URGENTI:
        stato, testo = {"privato": esito_privato, "togli": esito_togli}[azione](e, codice, righe)
        return stato, testo + ("".join(resta_tiktok(e, rete=x) for x in RETI) if azione == "privato" and stato in ("fatto", "avvisi") else "")
    if azione == "programma":
        return esito_programma(codice, righe)
    fatto = bool(e) and {"immagini": False, "monta": codice == 0 and bool(e["video"]), "carica": bool(e["id"]), "completa": codice == 0,
                         "pubblica": e["stato"] == "pubblico", "telegram": bool(e["telegram"])}[azione]
    if fatto:
        avvisi = [r for r in righe if r.startswith("ATTENZIONE")]
        if azione == "monta" and not codice:
            if e["vuote"]:
                return "avvisi", f"Montato, ma attenzione, scena vuota: {quali(e['vuote'])}. Riempila prima di caricarlo." if len(e["vuote"]) == 1 else f"Montato, ma attenzione, scene vuote: {quali(e['vuote'])}. Riempile prima di caricarlo."
            if cambi := re.findall(r"^ATTENZIONE: scena (\d{1,3}): .*, uso quella della scena (\d{1,3})\.", "\n".join(avvisi), re.M):
                return "avvisi", "Montato. " + " ".join(f"La scena {a} aveva un'immagine che non si apre: ho usato quella della scena {b}." for a, b in cambi[:4]) + " Guardala prima di pubblicare."
        if codice or avvisi:
            return "avvisi", spiega(avvisi or righe, "Fatto, ma con qualcosa da guardare.")
        return "fatto", {"monta": "Montato.", "carica": "Caricato, privato.", "completa": "Copertina e sottotitoli a posto.",
                         "pubblica": "Pubblico.", "telegram": "Mandato su Telegram."}[azione]
    niente = azione == "carica" and not os.path.lexists(USCITE / chiave / "caricamento_in_corso")     # l'invio non e' mai partito
    if azione in ("immagini", "monta", "completa") or niente or certo(codice, righe):
        ultima = next((r for r in reversed(righe) if CERTO.search(r)), "")
        if ultima.startswith("ERRORE: materiale: "):     # la foto o il video caricati a mano: il motivo e' gia' scritto per chi legge
            return "errore", pulisci(ultima[19:], 300)
        scelte_ = [ultima] if ultima else righe
        if azione in ("monta", "immagini"):
            return "errore", spiega(scelte_, ("Il montaggio non è riuscito." if azione == "monta" else "La ricerca delle immagini non è riuscita.") + detto(ultima))
        return "errore", motivo(azione, scelte_, "Il caricamento non è riuscito: riprova fra poco." if azione == "carica" else SENZA_MOTIVO)
    return interrotto(azione)[0], ("Non si sa se il post è uscito: guardare il canale Telegram prima di riprovare." if azione == "telegram"
                                   else "Non si sa com'è finita: guardare YouTube prima di riprovare.")


def spiega(righe, base):
    t = "\n".join(righe)
    return next((s for p, s in PAROLE if p.lower() in t.lower()), base)


def motivo(azione, righe, base=SENZA_MOTIVO):
    """Il perche' di un no. Prima cio' che Telegram ha risposto, poi le frasi di PAROLE, poi il resto."""
    return (perche(azione, righe) if azione != "togli" and any(r.startswith("Telegram rifiuta ") for r in righe) else "") or spiega(righe, "") or perche(azione, righe) or base


def esegui(v, e, reg, uno):
    a = v["azione"]
    if a == "voce":
        v["totale"], v["letture"] = e["senza_voce"], e["letture"]      # per dire «3 di 4» anche quando due c'erano gia'
    if a in cestino.FA:
        return reg.chiudi(v, *sposta(reg, a, e))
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
    if a == "sostituisci":
        codice, righe, _ = comanda(v, a, e, reg, uno)
        v["righe"] = righe[-12:]
        esito = esito_sostituisci(com_e(v["oggetto"]), v["id"], codice, righe)
        if esito[0] == "errore":
            rendi_posto(e["vecchio"], v["id"])
        if esito[0] in ("fatto", "avvisi"):              # il vecchio non si vede piu': nemmeno su TikTok deve uscire
            for x in elementi().values():
                for rete in RETI if x["id"] == e["vecchio"] else ():
                    if (x.get(rete) or {}).get("stato") in ("programmato", "invio"):
                        reg.seguito.di_no(x["nome"], rete=rete)
        return reg.chiudi(v, *esito)
    if a == "monta":
        uno.close()                                      # adesso lo prende il montatore
        codice, righe, fermato = fai_montare(v, e, segui(v, reg, True))
    elif a in RETI:
        return manda_tiktok(v, e, reg, uno)
    else:
        codice, righe, fermato = comanda(v, a, e, reg, uno)
    v["righe"] = righe[-12:]
    if a == "voce" and (m := next((m for r in reversed(righe) if (m := re.fullmatch(r"SPESA: (\d{1,6}\.\d{1,9}) dollari", r))), None)):
        v["speso"] = float(m[1])                         # senza: ucciso a meta', la stima resta nei registri delle spese
    if fermato and v["id"] in reg.catena.fermati:
        return reg.chiudi(v, "errore", FERMATO)
    if a.endswith("_annulla") and (rete := a.removesuffix("_annulla")) in RETI:
        stato, testo = giudica(a, v["oggetto"], codice, righe)
        ancora = stato != "fatto" and v["oggetto"] in reg.seguito.no[rete] and ((com_e(v["oggetto"]) or {}).get(rete) or {}).get("stato") in ("programmato", "invio")
        return reg.chiudi(v, stato, testo + (" Ci riprovo da solo." if ancora else ""))
    # chi toglie si giudica sempre dai file: rifarlo non fa danni, e spesso e' riuscito anche se poi si e' fermato
    reg.chiudi(v, *(interrotto(a, v["oggetto"]) if fermato and a not in URGENTI else giudica(a, v["oggetto"], codice, righe)))


def manda_tiktok(v, e, reg, uno):
    """Prima la copia pulita, dal montatore; poi l'invio. In mezzo il lucchetto passa a lui e torna qui."""
    rete = v["azione"]
    n, campo = RETI[rete], "canale_ig" if rete == "instagram" else "canale"
    fermo, tolto = f"Fermato: hai chiesto di togliere il video. Su {n} non è uscito niente.", ""
    tardi = lambda: bool(e.get("data")) and (istante(e["data"]) or 0) < time.time() + 330

    def dopo():
        reg.seguito.dopo(e["nome"], e["data"], e[campo], rete)
        reg.chiudi(v, "avvisi", "Manca troppo poco all'ora scelta: a Buffer servono almeno 5 minuti. Lo mando io appena il video è pubblico e quell'ora è passata: serve il PC acceso.")
    if e.get("sposta"):                                  # e' gia' in coda per un'altra ora: prima si toglie quello
        _, righe, _ = comanda(v, f"{rete}_annulla", e, reg, uno)
        esito = esito_dopo_tiktok(f"{rete}_annulla", com_e(v["oggetto"]), None, righe)
        if esito[0] != "fatto":
            v["righe"] = righe[-12:]
            ancora = ((com_e(v["oggetto"]) or {}).get(rete) or {}).get("stato") == "programmato"
            if ancora:                                   # all'ora di prima non deve uscire: potrebbe arrivare prima di YouTube
                reg.seguito.di_no(e["nome"], rete=rete)
            return reg.chiudi(v, esito[0], f"L'ora di {n} non è cambiata. " + esito[1] + (" Ci riprovo da solo, perché all'ora di prima non esca; poi rimandalo tu da qui." if ancora else ""))
        tolto = f" Dalla coda di prima l'ho già tolto: adesso su {n} non esce, finché non lo rimandi."
    if tardi():
        return dopo()
    uno.close()
    v["fase"] = "copia"
    codice, righe, fermato = fai_montare(v, e, segui(v, reg, True), rete)
    if fermato or codice:
        v["righe"] = righe[-12:]
        return reg.chiudi(v, "errore", fermo if v["id"] in reg.catena.fermati else parola(righe, f"La copia per {n} non è riuscita. Su {n} non è uscito niente: si può rifare.") + tolto)
    limite, uno = time.monotonic() + FERMA, None
    while not (uno := occupa()) and time.monotonic() < limite and v["id"] not in reg.catena.fermati and not fine.wait(1):      # il montatore lo lascia un attimo dopo
        batti()
        davanti(reg)
    if not uno:
        return reg.chiudi(v, "errore", fermo if v["id"] in reg.catena.fermati else f"Non ho potuto mandarlo adesso: su {n} non è uscito niente. Si può rifare." + tolto)
    with uno:
        v |= {"fase": "invio", "avanzamento": None}
        v.pop("parti", None)
        codice, righe, fermato = comanda(v, rete, e, reg, uno)
    v["righe"] = righe[-12:]
    x, base = com_e(v["oggetto"]), fermo if v["id"] in reg.catena.fermati else f"L'invio a {n} non è riuscito."
    if e["nome"] in reg.seguito.no[rete]:
        return reg.chiudi(v, *esito_negato(x, righe, base, rete))
    if tardi() and ((x or {}).get(rete) or {"stato": None})["stato"] in (None, "annullato", "carico") and any("troppo vicina" in r or "l'ora scelta e' passata" in r for r in righe):
        return dopo()
    stato, testo = esito_tiktok(x, righe, base, rete)
    reg.chiudi(v, stato, testo + (tolto if stato == "errore" and v["id"] not in reg.catena.fermati else ""))


def sposta(reg, a, e):
    """Il cestino. Mai mentre si salva un testo nello stesso posto (corsia.py)."""
    if not reg.scrive.acquire(timeout=20):
        return "errore", "Sto salvando dei testi: riprova fra un minuto."
    try:
        esito = cestino.FA[a](e)
        if a == "elimina":
            reg.catena.dimentica(e["nome"])
        return esito
    except cestino.Fermo as x:
        return "errore", str(x)
    except OSError:
        log.error("cestino: %s non riuscito", a, exc_info=True)
        return "errore", "Non riesco a spostare i file sul disco del PC. Riprova; se non passa, va guardato dal PC."
    finally:
        reg.scrive.release()


def segui(v, reg, accanto):
    """Quello che si fa ogni secondo mentre un comando lavora: dirsi vivi, scrivere la barra, far passare gli urgenti."""
    visto = None

    def giro(avanzamento):
        nonlocal visto
        batti()
        # [fatte, in tutto]: per il montaggio in fondo c'e' ancora da unire le scene, che vale come una in piu'. Mai indietro
        n = avanzamento[0] * 100 // (avanzamento[1] + (v["azione"] == "monta")) if isinstance(avanzamento, list) else avanzamento
        if avanzamento != visto and n is not None and n >= (v["avanzamento"] or 0):
            v["avanzamento"] = n
            if isinstance(avanzamento, list):
                v["parti"] = avanzamento
            try:
                reg.salva()
                visto = avanzamento
            except OSError:                              # e' solo la barra: si riprova al giro dopo
                pass
        if accanto:
            davanti(reg)
        return not (v["id"] in reg.catena.fermati or v["azione"] in ("voce", "immagini") and fine.is_set())      # False: ci si ferma. Voce e immagini anche allo spegnimento: quello che e' gia' fatto resta
    return giro


def comanda(v, azione, e, reg, uno):
    """(codice, righe, fermato); codice None se si e' fermato noi. Una lettura chiesta a mano lascia il posto a chi toglie un video, poi ricomincia."""
    for giri in range(3):
        giro = segui(v, reg, azione not in CORTE and azione not in URGENTI and azione not in LETTURE)
        codice, righe, fermato = lancia(COMANDO[azione](e), TEMPO[azione], (lambda x: (giro(x), not urgenti() and not fine.is_set())[1]) if azione in LETTURE else giro, uno)
        if fine.is_set() or not (fermato and azione in LETTURE and urgenti()):
            break
        davanti(reg)
    return None if fermato else codice, righe, fermato


def davanti(reg):
    """Mentre gira un'azione lunga: se qualcuno vuole togliere un video, si fa subito, accanto. Non deve mai fermare quella lunga."""
    try:
        if reg.recupera():
            reg.seguito.togli(reg)
            prendi(reg, soli=True)
    except Exception:
        guasto("urgente rimandata")


def fai_montare(v, e, giro, cosa="monta"):
    """(codice, righe, fermato) dal contenitore senza rete. Quello che scrive non e' fidato: si controlla e si ripulisce."""
    limite = time.monotonic() + TEMPO["monta"]
    try:
        scrivi_json(LAVORO, {"id": v["id"], "nome": e["nome"], "cosa": cosa}, 5)
        while battito(MONTAGGIO / "battito.json") and time.monotonic() < limite:
            try:
                d = leggi_json(MONTAGGIO / "esito.json", 1 << 16) or {}
            except Rotto:
                d = {}
            if d.get("id") == v["id"] and d.get("finito") is True:
                giro(parti(d.get("avanzamento")))        # l'ultimo conto: chi si ferma subito dopo una scena resta li'
                righe, codice = d.get("righe"), d.get("codice")
                righe = [pulisci(r, 300) for r in righe[-40:] if isinstance(r, str)] if isinstance(righe, list) else []
                return codice, righe, type(codice) is not int
            if giro(parti(d.get("avanzamento")) if d.get("id") == v["id"] else None) is False:
                break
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
    cartella = USCITE / chiave.split(".")[0]             # nel cestino la chiave e' «nome.ora»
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


def ferma(reg, azione, e, i, quale=None):
    """Toglie dalla fila, senza farle partire, le richieste piu' vecchie di `i` che rimetterebbero fuori il video. `quale`: solo quella, per «Annulla»."""
    fatte, tolte = {v["id"] for v in reg.voci}, 0
    for n, d in fila():
        if n < i and n not in fatte and d.get("oggetto") == e["chiave"] and azione_di(d) in CONTRO[azione] and quale in (None, azione_di(d)):
            reg.nuova(id=n, azione=d["azione"], oggetto=e["chiave"], titolo=e["titolo"][:200], stato="rifiutata", testo=ANNULLATA[azione in ("annulla", "ferma")])
            togli(RICHIESTE / f"{n}.json")
            tolte += 1
    return tolte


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


CANCELLA_GIORNO = 3


def conosciuto(e, v):
    """Il vecchio da togliere: nell'elenco del canale, fra i progetti, o in una sostituzione di questo video rimasta a meta'. La pagina da sola non basta."""
    try:
        if v in (canale_comune.canale() or {"video": {}})["video"]:
            return True
    except Rotto:
        pass
    return (e.get("sostituisce") or {}).get("id") == v or any(x["id"] == v for x in elementi().values())


_posto = {"di": None}                                    # la richiesta che ha preso l'ultimo posto nuovo


def posto_per_cancellare(v, i):
    """Tetto alle cancellazioni per sempre, su un file che la pagina non puo' scrivere: se la bucassero, il danno resta piccolo. Se non si legge: no.
    Rifare quella rimasta a meta' non conta due volte."""
    f = ESITI / "cancellati.json"
    try:
        d = leggi_json(f) or {"video": {}}
        x = {k: t for k, t in d["video"].items() if time.time() - t < 86400}
        if v not in x and len(x) >= CANCELLA_GIORNO:
            return False
        scrivi_json(f, {"video": {v: time.time()} | x}, 5)
        _posto["di"] = i if v not in x else None
        return True
    except (Rotto, OSError, KeyError, TypeError, AttributeError):
        log.error("tetto delle cancellazioni illeggibile", exc_info=True)
        return False


def rendi_posto(v, i):
    """Finita con un no sicuro, il vecchio non toccato: non conta fra le cancellazioni di oggi. Solo se il posto l'ha preso questa richiesta."""
    if _posto["di"] != i:
        return
    _posto["di"], f = None, ESITI / "cancellati.json"
    try:
        x = (leggi_json(f) or {"video": {}})["video"]
        scrivi_json(f, {"video": {k: t for k, t in x.items() if k != v}}, 5)
    except (Rotto, OSError, KeyError, TypeError, AttributeError):
        log.warning("posto non reso", exc_info=True)     # resta contato: dalla parte prudente


def una(reg, i, d, uno):
    f = RICHIESTE / f"{i}.json"
    if any(v["id"] == i for v in reg.voci):
        return togli(f)
    if azione_di(d) in AZIONI_CANALE:
        return reg.canale.prendi(f, i, d, reg, uno)
    azione, chiave, quando = d.get("azione"), d.get("oggetto"), d.get("quando")
    scena, cambio, materiale, vuote = d.get("scena"), {k: d[k] for k in ("vecchio", "modo", "data") if k in d}, d.get("materiale"), d.get("vuote")
    altro = {k: d[k] for k in ("anche", "sposta", "come", "canale", "canale_ig", "quale") if k in d}
    if azione == "sostituisci":
        buono = set(cambio) == {"vecchio", "modo"} and isinstance(cambio["vecchio"], str) and IDVIDEO.fullmatch(cambio["vecchio"]) and cambio["modo"] in MODI
    elif azione == "programma":
        buono = set(cambio) == {"data"} and isinstance(cambio["data"], str) and DATA.fullmatch(cambio["data"])
    elif azione in RETI:
        buono = not cambio or set(cambio) == {"data"} and isinstance(cambio["data"], str) and cambio["data"] and DATA.fullmatch(cambio["data"])
    else:
        buono = not cambio
    buono = buono and set(altro) <= {"pubblica": {"anche", "canale", "canale_ig"}, "programma": {"anche", "canale", "canale_ig"}, "tiktok": {"sposta", "canale"}, "instagram": {"sposta", "canale_ig"},
                                "tiktok_sblocca": {"come"}, "instagram_sblocca": {"come"}, "annulla": {"quale"}}.get(azione if isinstance(azione, str) else "", set()) and (
        "anche" not in altro or isinstance(altro["anche"], list) and all(x in ANCHE for x in altro["anche"] if isinstance(x, str)) and all(isinstance(x, str) for x in altro["anche"])) and (
        altro.get("sposta", True) is True) and altro.get("quale", "pubblica") in FERMABILI and (azione not in ("tiktok_sblocca", "instagram_sblocca") or altro.get("come") in ("presente", "assente"))
    # il canale (TikTok, Instagram) che ha visto chi ha confermato: senza, non si manda
    for rete, campo in (("tiktok", "canale"), ("instagram", "canale_ig")):
        buono = buono and (campo in altro) == (azione == rete or rete in altro.get("anche", ())) and (campo not in altro or isinstance(altro[campo], str) and bool(CANALE_TIKTOK.fullmatch(altro[campo])))
    buono = buono and ("vuote" not in d or vuote is True and azione in ("immagini", *CON_VUOTE) and not (azione == "immagini" and scena)) and (
        "materiale" not in d or azione == "immagini" and scena and isinstance(materiale, str) and RICHIESTA.fullmatch(materiale))
    if not buono:
        azione = None                                    # richiesta di forma sbagliata
    forma = set(d) - {"scena", "vecchio", "modo", "data", "materiale", "vuote", *altro} == {"azione", "oggetto", "quando", "guardato"} and ("scena" not in d or azione == "immagini" and type(scena) is int and 1 <= scena <= 999) and isinstance(azione, str) and isinstance(chiave, str) and type(quando) in (int, float)
    lettura = forma and azione in LETTURE and chiave == ""
    giusta = lettura or forma and azione in AZIONI and all(NOME.fullmatch(x) for x in chiave.split(".")) and chiave.count(".") <= 1
    spento = False
    if giusta and (azione == "monta" and (e := elementi().get(chiave)) and not blocco(azione, e) or azione in RETI):
        spento = not montatore_pronto(reg)
    e, esito = {"titolo": "", "nome": "", "chiave": ""} if lettura else (comune.cestino() if azione in DAL_CESTINO else elementi()).get(chiave) if giusta else None, None
    if e and scena:
        e = e | {"scena": scena, "materiale": materiale} if scena in scene_da_cambiare(e) else None
    elif e and azione == "immagini" and (vuote or e["id"]):
        e = e | {"solo_vuote": True}
    if e and azione == "sostituisci":
        e = e | cambio | {"giro": i} if e["id"] != cambio["vecchio"] and conosciuto(e, cambio["vecchio"]) else None
    elif e and cambio:
        e = e | cambio
    if e and altro:
        e = e | {k: x for k, x in altro.items() if k != "anche"}
    if e and azione in RETI:
        e |= {"guardato": d["guardato"] is True}
        if e.get("sposta") and (e[azione] or {}).get("stato") == "programmato":
            e |= {azione: None}
        else:
            e.pop("sposta", None)
    segno = ESITI / "presi" / i
    segno.parent.mkdir(exist_ok=True)
    try:                                                 # una sola volta per richiesta, chiunque la legga
        os.close(os.open(segno, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        nuova = True
    except FileExistsError:                              # presa ma mai scritta nel registro: nessun comando e' partito
        nuova = False
    # dietro un lavoro lungo si puo' aspettare ore: «Fai tutto» e i suoi passi non scadono, se chiesti a questo operaio e non prima di una riaccensione
    aspettata = giusta and quando >= ACCESO and (azione == "tutto" or azione in DA_SOLO and reg.catena.sua(chiave, i))
    fresca = giusta and quando <= time.time() + 60 and (aspettata or time.time() - (86400 if materiale and quando >= ACCESO or reg.seguito.suo(chiave, i) else SCADE) <= quando)       # confronto diretto: regge anche numeri enormi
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
        perche = blocco(azione, e, cambio.get("data") if azione in RETI else None) or (SPENTO if spento else "Fra i file di questo video c'è un collegamento: va guardato dal PC."
                                       if azione in ("carica", "completa", "pubblica", "programma", "sostituisci", "tiktok", "instagram", "tieni") and collegamenti(chiave) else None)
        if not perche and serve_si(azione, e, cambio) and vuote is not True:
            perche = f"Attenzione, scena vuota: {quali(e['vuote'])}. Riempila, o conferma che va bene così." if e["vuote"] else "Su YouTube c'è ancora la versione con la scena vuota: conferma che va bene così."
        if any(azione in CONTRO.get(v["azione"], ()) and v.get("quale") in (None, azione) and v["oggetto"] == chiave and v["id"] > i and v["stato"] != "rifiutata" for v in reg.voci):
            perche = ANNULLATA[azione == "tutto"]        # senno' lo rimetterebbe fuori
        if azione == "sostituisci" and cambio["modo"] == "cancella" and not perche and not posto_per_cancellare(cambio["vecchio"], i):
            perche = f"Per prudenza da qui si cancellano al massimo {CANCELLA_GIORNO} video in un giorno. Riprova domani, o mettilo privato."
        if azione in RETI and not perche:
            perche = (f"L'ultima volta su {RETI[azione]} non è andata bene: prima guarda sul tuo profilo se c'è, poi conferma." if tiktok_dubbio(e, azione) and not e["guardato"]
                      else "Prima va reso pubblico." if not cambio and e.get("vero", e["stato"]) != "pubblico" else None)
        if azione in DA_SOLO and reg.catena.attiva(chiave) and not reg.catena.sua(chiave, i):
            perche = OCCUPATO
        if azione == "elimina" and not perche:
            perche = "Su questo video sto lavorando: prima tocca «Ferma»." if reg.catena.attiva(chiave) else PUBBLICATO if pubblicato(reg.voci, chiave) else None
        if not perche and AZIONI[azione][3] and ultimo_incerto(reg.voci, azione, chiave) and d["guardato"] is not True:
            perche = "L'ultima volta non si sa com'è finita: prima va guardato, poi confermato."
    try:
        if e and nuova and fresca and azione in CONTRO:
            quale = altro.get("quale")
            tolte = ferma(reg, azione, e, i, quale)
            if azione == "ferma":
                no = reg.catena.ferma(chiave, reg)
                perche, esito = (no, None) if no and not tolte else (None, ("fatto", FERMATO))
            if azione == "annulla":                      # si guarda il registro: vale anche se al giro prima ci si e' fermati a meta'
                gia = lambda u: any(v["azione"] == "annulla" and v["oggetto"] == chiave and v["stato"] == "fatto" and v["id"] > u["id"] and v.get("quale") in (None, u["azione"]) for v in reg.voci)
                u = [v for v in reg.voci if v["oggetto"] == chiave and v["azione"] in FERMABILI and quale in (None, v["azione"]) and v["id"] < i and v["testo"] == ANNULLATA[1] and not gia(v)]
                if u:
                    nomi = list(dict.fromkeys(f"«{AZIONI[x['azione']][0]}»" for x in u))
                    esito = "fatto", f"{nomi[0]} era in fila: fermata, non è partita." if len(nomi) == 1 else f"{' e '.join(nomi)} erano in fila: fermate, non sono partite."
                else:
                    perche = "Non c'era più niente in fila da fermare: era già partita o finita. Guarda com'è adesso il video."
        if e and nuova and fresca and not perche and azione in ("via", "privato", "togli", "elimina"):
            via_anche(reg, azione, e)
        if not perche and azione in ("pubblica", "programma"):      # prima si scrive dove altro va, poi si parte
            anche = [x for x in ANCHE if x in altro.get("anche", ())]
            for rete in RETI:
                x = e[rete] or {}
                if (x.get("stato") == "programmato" or x.get("stato") == "invio" and x["quando"]) and rete not in anche:
                    anche.append(f"{rete}_annulla")      # e' in coda con l'ora di prima, o puo' esserci
            reg.seguito.segna(chiave, i, anche, cambio.get("data"), altro.get("canale"), altro.get("canale_ig"))
        if e and azione in RETI:                         # richiesto di nuovo: il no di prima non vale piu'. Se pero' non parte, all'ora di prima non deve uscire
            if not perche:
                reg.seguito.di_si(chiave, azione)
            elif e.get("sposta"):
                reg.seguito.di_no(chiave, rete=azione)
        for rete in RETI:
            if azione == f"{rete}_annulla" and not perche and chiave not in reg.seguito.no[rete]:
                reg.seguito.di_no(chiave, 1, rete)
        if e and azione == "tieni" and not perche:
            f_ = comune.USCITE / e["nome"] / "versioni.json"
            f_.with_suffix(".tmp").write_text(json.dumps({"fino": comune.cambiato_il(e["nome"])}), "utf-8")
            f_.with_suffix(".tmp").replace(f_)
            esito = "fatto", "Va bene: online resta il video di prima, qui quello cambiato."
        if azione == "tutto" and not perche:
            perche = reg.catena.avvia(chiave, quando)
            esito = "fatto", "Partito: voce, immagini, montaggio e caricamento privato."
        v = reg.nuova(id=i, azione=azione, oggetto=chiave, titolo=e["titolo"][:200] if e else "", **({"scena": scena} if e and scena else {}), **({"materiale": True} if e and materiale else {}), **(cambio if e else {}), **({"anche": altro["anche"]} if e and altro.get("anche") else {}), **({"quale": altro["quale"]} if e and "quale" in altro else {}),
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
            reg.chiudi(v, *interrotto(azione, chiave))
    return togli(f)


def via_anche(reg, azione, e):
    """Chi toglie un video lo toglie anche da dove deve ancora andare: niente esce dopo che si e' detto di no."""
    reg.seguito.dimentica(e["nome"] if e["tipo"] == "progetto" else e["chiave"], "telegram" if azione == "togli" else None)
    if azione not in ("via", "privato"):
        return
    for rete in RETI:
        s = (e.get(rete) or {}).get("stato")
        corre = [v["id"] for v in reg.voci if v["stato"] == "in_corso" and v["azione"] == rete and v["oggetto"] == e["chiave"]]
        if corre or s in ("programmato", "invio"):       # anche se la richiesta e' gia' partita e non si sa com'e' finita: appena risulta in coda si toglie
            reg.seguito.di_no(e["nome"], rete=rete)
        if s != "invio":                                 # il file sta ancora viaggiando: si ferma. Dopo no: si lascia finire e si dice
            reg.catena.fermati.update(corre)


def da_guardare(rete="tiktok"):
    """C'e' un video di cui TikTok (o Instagram) non ha ancora detto l'ultima parola, ed e' ora di chiedere? Le attese le decide app/tiktok.py."""
    ora = time.time()
    n = lambda x: x if type(x) in (int, float) else 0
    return any(v["stato"] in IN_BALLO and ora >= n(v.get("dopo", n(v.get("ora")) + 60)) and (v["stato"] != "programmato" or ora >= (istante(v.get("quando")) or 0) + 60) for v in (tiktok_fatti(rete) or {}).values())


class Letture:
    """Quelle che partono da sole, solo da fermo e col lucchetto (regola 3 in testa al file): gli stati ogni quarto d'ora, TikTok finche' un invio non e' finito, i suoi numeri una volta al giorno, quelli di YouTube ogni ora, i consigli una volta alla settimana. Se una non riesce
    resta la lettura di prima, e la pagina dice di quando e'."""
    def __init__(self, canale):
        self.canale = canale
        self.stati, self.numeri, self.consigli, self.cesto, self.zitte, self.reti = 0, 0, 0, 0, set(), dict.fromkeys(RETI, 0)
        self.visite_tiktok = 0

    def presto(self):
        """Qualcosa e' cambiato: si rilegge fra poco."""
        self.stati = min(self.stati, time.monotonic() + 5)

    def pulisci_cestino(self, reg):
        """Una volta l'ora, da fermo: scaduti via, e cio' che era rimasto a meta'."""
        if time.monotonic() >= self.cesto and reg.scrive.acquire(blocking=False):
            try:
                self.cesto = time.monotonic() + 3600
                cestino.sistema()
            except (OSError, cestino.Fermo):
                log.warning("cestino non riordinato", exc_info=True)
            finally:
                reg.scrive.release()

    def forse(self):
        ora = time.monotonic()
        if ora >= self.stati:
            if self.fai("stati"):
                self.stati = ora + OGNI
        elif rete := next((x for x in RETI if ora >= self.reti[x] and da_guardare(x)), None):
            prima = {k for k, v in (tiktok_fatti(rete) or {}).items() if v["stato"] == "errore"}
            if self.fai(f"{rete}_stati"):
                self.reti[rete] = ora + (900 if f"{rete}_stati" in self.zitte else 30)
                if {k for k, v in (tiktok_fatti(rete) or {}).items() if v["stato"] == "errore"} - prima:
                    log.error("%s: un video mandato non è uscito", RETI[rete], extra={"tipo": RETI[rete] + "NonUscito"})
        elif ora >= self.numeri:
            self.numeri = ora + self.lettura("statistiche", 3600)
        elif ora >= self.consigli:
            self.consigli = ora + self.lettura("consigli", 7 * 86400)
        elif ora >= self.visite_tiktok and tiktok_usciti(tiktok_fatti(), 31):      # senza video usciti a Buffer non si chiede niente
            self.visite_tiktok = ora + self.lettura("tiktok_numeri", 86400)

    def lettura(self, cosa, ogni):
        """Rifa' una lettura quando e' vecchia. Fra quanto riguardare. Vale anche quella chiesta a mano."""
        try:
            d = leggi_json(USCITE / f"{cosa}.json", 8 << 20) or {}
        except Rotto:
            d = {}
        dopo_guasto = 3 * 3600 if cosa == "statistiche" else min(ogni, 86400)
        if cosa == "statistiche":                        # 2 punti piu' 2 ogni 50 video: 96 al giorno fino a 50 video. Un canale grande si legge piu' di rado, mai oltre 500
            a = d["adesso"] if isinstance(d.get("adesso"), dict) else {}
            n = max(x if type(x := a.get("letti")) is int else 0, len(x) if isinstance(x := a.get("video"), dict) else 0)       # letti: anche i privati, che in «video» non ci sono ma si pagano
            passo = (2 + 2 * -(-n // 50)) * 86400 / 500
            ogni, dopo_guasto = max(ogni, passo), max(dopo_guasto, passo)
        p = d.get("provato")
        aspetta = p + (dopo_guasto if d.get("guasto") or d.get("senza") in ("risposta", "meta") else ogni) - time.time() if type(p) in (int, float) and p <= time.time() else 0
        return min(aspetta, 3600) if aspetta > 0 else min(ogni, 3 * 3600) if self.fai(cosa) else 0

    def fai(self, cosa):
        """False se il lucchetto e' preso o se qualcuno aspetta: si riprova al giro dopo."""
        uno = None if urgenti(True) else occupa()
        if not uno:
            return False

        v = {"azione": cosa}

        def giro(avanzamento):
            batti()
            v["avanzamento"] = avanzamento
            return not fine.is_set() and not urgenti(True)
        with uno, self.canale.posto(v):
            codice, _, fermato = lancia(COMANDO[cosa](None), TEMPO[cosa], giro, uno)
        if fermato and urgenti(True):
            return False
        if codice or fermato:
            cosa in self.zitte or fine.is_set() or log.warning("%s: lettura non riuscita", cosa)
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
    reg.seguito = Seguito()
    for v in reg.voci:
        if v["stato"] == "in_corso":
            rete = v["azione"] if v["azione"] in RETI else None
            esito, x = interrotto(v["azione"], v["oggetto"]), (com_e(v["oggetto"]) or {}).get(rete) if rete else None
            if x and v["oggetto"] in reg.seguito.no[rete]:
                esito = esito_negato(com_e(v["oggetto"]), [], f"Interrotto prima di partire: su {RETI[rete]} non è uscito niente.", rete)
            elif x and x["stato"] == "programmato" and x["quando"] != istante(v.get("data")):      # spento prima di togliere quello all'ora di prima
                reg.seguito.di_no(v["oggetto"], rete=rete)
                esito = "errore", f"Interrotto a metà: l'ora di {RETI[rete]} non è cambiata. Lo tolgo dalla coda, perché all'ora di prima non esca; poi rimandalo tu da qui."
            reg.chiudi(v, *esito)
    reg.scrive = threading.Lock()                        # chi cambia le cartelle dei progetti: cestino e salvataggio dei testi
    reg.catena = Catena(togli)                           # dopo: quello che era a meta' ha gia' il suo esito, e nessuna catena riparte da sola
    for s in (signal.SIGTERM, signal.SIGINT):            # finisce quello che sta facendo, poi esce
        signal.signal(s, lambda *_: fine.set())
    pota()
    canale = reg.canale = canale_operaio.Canale(batti, togli, fine, davanti, urgenti)
    letture = Letture(canale)
    letture.pulisci_cestino(reg)                         # prima di tutto il resto: niente si carica con le cartelle a meta'
    canale.avvia()
    # collegamenti e testi con l'AI: fila loro, in fondo a un altro filo. Se la cartella non si puo' preparare i video vanno avanti lo stesso
    try:
        Corsia(fine, lambda nome: reg.catena.attiva(nome) or any(v["stato"] == "in_corso" and v["oggetto"] == nome for v in reg.voci), chiedi, reg.scrive).avvia()
    except OSError:
        log.error("corsia dei testi non partita", exc_info=True)
    log.info("operaio pronto")
    while not fine.is_set():
        batti()
        try:
            if LAVORO.exists() and not togli(LAVORO):
                raise PermissionError
            if reg.recupera():
                reg.catena.avanti(reg)
                reg.seguito.avanti(reg)
                reg.seguito.togli(reg)
            if not reg.indietro and prendi(reg):
                letture.presto()
                continue
            letture.pulisci_cestino(reg)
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
