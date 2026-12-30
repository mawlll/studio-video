"""«Fai tutto»: voce, immagini, montaggio, caricamento privato, uno dopo l'altro, poi basta. La pubblicazione resta sempre un gesto tuo.
Non lancia niente da se': mette in fila le stesse richieste che farebbe la pagina, una per volta, e ne guarda l'esito. Quindi valgono tutti i controlli
dell'operaio: niente due volte, esito incerto = fermi, prima si scrive e poi si parte.
Parte solo da un salvataggio nuovo o dal bottone. Alla riaccensione quello che era a meta' risulta fermo: riparte solo col bottone.
esiti/catene.json, che la pagina legge soltanto: {progetto: {stato: attiva | ferma, passo, richiesta, fatti, perche, ora}}. Finita = tolta."""
import secrets, time
from avvisi import log
from comune import DA_SOLO, ESITI, RICHIESTE, catene, elementi, prossimo, scrivi_json, ultimo_incerto

COSA = {"voce": "La voce", "immagini": "La ricerca delle immagini", "monta": "Il montaggio", "carica": "Il caricamento"}
RIAVVIO = "Il programma si è spento a metà lavoro. Quello che era già fatto resta."
DUBBIO = "Non si sa se l'ultimo caricamento è riuscito. Guarda in YouTube Studio se il video c'è già: da solo non lo rifaccio, per non averne due copie."


class Catena:
    def __init__(self, togli):
        self.togli, self.tutte, self.fermati = togli, catene(), set()
        for nome, c in list(self.tutte.items()):
            if c.get("stato") == "attiva":
                self._via(c.get("richiesta"))
                self._ferma(nome, RIAVVIO)

    def _scrivi(self, nome, c):
        """Prima sul disco, poi in memoria: se non si scrive, niente e' cambiato."""
        nuove = {k: x for k, x in self.tutte.items() if k != nome} | ({nome: c | {"ora": time.time()}} if c else {})
        scrivi_json(ESITI / "catene.json", {"catene": nuove}, 5)
        self.tutte = nuove

    def _ferma(self, nome, perche):
        self._scrivi(nome, self.tutte[nome] | {"stato": "ferma", "perche": perche[:600]})

    def _via(self, i):
        """La richiesta di un passo non ancora partito esce dalla fila; se il file adesso non si toglie, il segno la fa rifiutare."""
        if i and (RICHIESTE / f"{i}.json").exists():
            segno = ESITI / "presi" / i
            segno.parent.mkdir(exist_ok=True)
            segno.touch()
            self.togli(RICHIESTE / f"{i}.json")

    def attiva(self, nome):
        return self.tutte.get(nome, {}).get("stato") == "attiva"

    def sua(self, nome, i):
        """Questa richiesta e' il passo che la catena ha messo in fila?"""
        return self.attiva(nome) and self.tutte[nome].get("richiesta") == i

    def avvia(self, nome, quando):
        """None se parte, senno' perche' no. Un bottone vecchio, premuto prima dell'ultima fermata, non la fa ripartire."""
        c = self.tutte.get(nome, {})
        if c.get("stato") == "attiva":
            return "Sto già facendo tutto da solo."
        if quando <= c.get("ora", 0):
            return "Richiesta di prima della fermata: non è partita."
        self._scrivi(nome, {"stato": "attiva", "passo": None, "richiesta": None, "fatti": [], "perche": ""})
        return None

    def ferma(self, nome, reg):
        """None se si e' fermata, senno' perche' no."""
        if not self.attiva(nome):
            return "Non c'era più niente da fermare: guarda com'è adesso il video."
        i = self.tutte[nome].get("richiesta")
        if any(v["id"] == i and v["azione"] == "carica" and v["stato"] == "in_corso" for v in reg.voci):
            return "Sto già caricando: fermarmi a metà lascerebbe il dubbio se il video c'è. Finisco, resta privato, e poi mi fermo da solo."
        self._ferma(nome, "L'hai fermato tu. Quello che era già fatto resta.")
        self.fermati.add(i)
        self._via(i)
        return None

    def dimentica(self, nome):
        """Il progetto e' nel cestino: se torna, riparte solo dal bottone."""
        if nome in self.tutte:
            self._scrivi(nome, None)

    def avanti(self, reg):
        """Un giro: guarda com'e' andato il passo messo in fila e mette il prossimo. Non aspetta mai."""
        for nome, c in list(self.tutte.items()):
            if c.get("stato") == "attiva":
                self._una(nome, c, reg)

    def _una(self, nome, c, reg):
        fatti = c["fatti"]
        if i := c["richiesta"]:
            v = next((v for v in reversed(reg.voci) if v["id"] == i), None)
            if not v:
                if not (RICHIESTE / f"{i}.json").exists():
                    self._ferma(nome, f"{COSA[c['passo']]}: la richiesta si è persa prima di partire.")
                return
            if v["stato"] == "in_corso":
                return
            if v["stato"] not in ("fatto", "avvisi"):
                return self._ferma(nome, v["testo"] or f"{COSA[c['passo']]} non è riuscito.")
            fatti = [*fatti, c["passo"]]
        e = elementi().get(nome)
        if not e or e["tipo"] != "progetto":
            return self._ferma(nome, "Il progetto non si trova più sul PC.")
        if e["problema"]:
            return self._ferma(nome, e["problema"])
        passo = prossimo(e)
        if not passo:
            return self._scrivi(nome, None)              # e' su YouTube, privato: qui la catena finisce, sempre
        if passo in fatti:                               # il copione e' cambiato sotto: mai in tondo, potrebbe costare
            return self._ferma(nome, "Il copione è cambiato mentre lavoravo.")
        if passo == "carica" and ultimo_incerto(reg.voci, passo, nome):
            return self._ferma(nome, DUBBIO)
        assert passo in DA_SOLO
        i = f"{time.time_ns():019d}-{secrets.token_hex(8)}"
        self._scrivi(nome, c | {"passo": passo, "richiesta": i, "fatti": fatti})
        scrivi_json(RICHIESTE / f"{i}.json", {"azione": passo, "oggetto": nome, "quando": time.time(), "guardato": False}, 5)


def chiedi(nome):
    """Dalla corsia dei testi, che e' un altro filo: dopo un salvataggio lascia «Fai tutto» nella fila di tutti. False se non si riesce."""
    try:
        scrivi_json(RICHIESTE / f"{time.time_ns():019d}-{secrets.token_hex(8)}.json", {"azione": "tutto", "oggetto": nome, "quando": time.time(), "guardato": False}, 5)
        return True
    except OSError:
        log.error("«Fai tutto» non messo in fila", exc_info=True)
        return False
