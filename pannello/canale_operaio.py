"""Il canale dentro l'operaio: esegue app/canale.py, l'unico che parla con YouTube. I testi gli arrivano dallo standard input, mai negli argomenti.
Aggiorna, modifica e ripristina stanno nella fila di tutti: una azione per volta. Le anteprime no: leggono e basta (un punto), quindi hanno un filo loro e non
aspettano un montaggio. Il permesso di YouTube si rinnova quando parte un comando: per questo un'anteprima non parte insieme a un altro comando di YouTube.
La regola intera, chi gira insieme a chi, e' in testa a operaio.py."""
import contextlib, json, os, re, secrets, signal, subprocess, sys, threading, time
import canale_comune as cc
from canale_comune import CHIESTE, LETTE, OGGETTO, PESO, TUTTO, Rotto, leggi_json
from avvisi import log
from comando import occupa
from comune import ESITI, RICHIESTA, SCADE, pulisci, scrivi_json

APP = os.environ.get("APP", "/app")
TEMPO = {"canale_aggiorna": 900, "canale_modifica": 300, "canale_ripristina": 300, "canale_blocchi": 300}
GRUPPO = 10                                    # video per comando: fra un gruppo e l'altro passa chi vuole togliere un video
PIANI = cc.RICHIESTE / "descrizioni" / "piani"      # l'elenco confermato nella pagina, col nome della richiesta
SENZA_YOUTUBE = ("voce", "monta", "elimina", "rimetti", "svuota", "tiktok", "tiktok_annulla", "tiktok_sblocca", "tiktok_stati", "tiktok_numeri", "instagram", "instagram_annulla", "instagram_sblocca", "instagram_stati")                     # non toccano il permesso: un'anteprima puo' stare accanto
TEMPO_ANTEPRIMA, TIENI = 60, 7 * 86400
DA_POTARE = re.compile(rf"{RICHIESTA.pattern}(\.json|\.part|\.json\.part)")
MUTO = {"ok": False, "tipo": "muto", "errore": "Il programma si è fermato senza rispondere."}


def interrotto(azione):
    if azione == "canale_blocchi":
        return "incerto", "Interrotto a metà: alcuni video possono essere già cambiati. Rifai l'aggiornamento: non duplica niente."
    return (("errore", "Interrotto a metà: resta l'elenco di prima.") if azione == "canale_aggiorna" else
            ("incerto", "Interrotto a metà: non si sa se la modifica è passata. Rifai l'anteprima: mostra i testi come sono adesso."))


def giudica(azione, r):
    """(stato, testo). Una modifica senza una risposta chiara e' incerta, mai «non riuscita»."""
    if azione == "canale_blocchi":
        n, no = r.get("cambiati") or 0, len(r.get("saltati") or [])
        fatto = f"Descrizioni cambiate in {n} video." + (f" {no} non toccati: il perché è nei dettagli." if no else "")
        if r["ok"]:
            return "avvisi" if no else "fatto", fatto
        if r["tipo"] in ("muto", "interno"):
            return interrotto(azione)
        return "incerto" if r["tipo"] == "incerta" else "errore", f"{r.get('errore') or 'Non riuscito.'} {fatto} Rifacendolo si riprende da qui, senza doppioni."
    if r["ok"]:
        if azione == "canale_aggiorna":
            n = r.get("conteggi") or {}
            fatto = f"Letti {n.get('video', '?')} video e {n.get('playlist', '?')} playlist."
        else:
            fatto = "Testi cambiati su YouTube." if r.get("scritto") else "Era già così: niente da cambiare."
        return ("avvisi", fatto + " C'è qualcosa da guardare.") if r.get("avvisi") else ("fatto", fatto)
    if r["tipo"] == "muto" or azione != "canale_aggiorna" and r["tipo"] == "interno":
        return interrotto(azione)
    return "incerto" if r["tipo"] == "incerta" else "errore", str(r.get("errore") or "Non riuscito.")


class Canale:
    def __init__(self, batti, togli, fine, davanti, urgenti):
        self.batti, self.togli, self.fine, self.davanti, self.urgenti = batti, togli, fine, davanti, urgenti
        self.uno, self.corrente, self.leggo, self.aspettano, self.fretta = threading.Lock(), None, False, 0, False
        LETTE.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(FileExistsError):       # c'e' gia' qualcosa che non e' una cartella: lo dice _pota, il resto lavora
            CHIESTE.mkdir(parents=True, exist_ok=True)

    # ---- chi puo' partire insieme a chi

    @contextlib.contextmanager
    def posto(self, v, fretta=False):
        """Attorno a ogni comando della fila. Voce e montaggio partono subito, gli altri aspettano l'anteprima in corso, una sola: al massimo un minuto.
        Chi toglie un video ha `fretta`: l'anteprima si interrompe e si rifa' dopo. Vale anche se arriva mentre un altro sta gia' aspettando qui. Puo' stare dentro un'azione lunga, che alla fine torna quella in corso."""
        with self.uno:
            self.aspettano, prima = self.aspettano + 1, self.corrente
            self.fretta = self.fretta or fretta
        giri = 0
        try:
            while True:
                with self.uno:
                    if v["azione"] in SENZA_YOUTUBE or not self.leggo:
                        self.corrente = v
                        break
                self.batti()
                giri += 1
                if not fretta and giri % 5 == 0 and self.urgenti():
                    self.fretta = fretta = True
                time.sleep(.2)
        finally:
            with self.uno:
                self.aspettano -= 1
                self.fretta = self.fretta and not fretta
        try:
            yield
        finally:
            with self.uno:
                self.corrente = prima

    def _libero(self):
        """Con la voce, un montaggio, un caricamento gia' avviato, o i consigli passati all'AI, l'anteprima puo' partire: il permesso non lo toccano piu'. Se un comando aspetta, tocca a lui."""
        with self.uno:
            c = self.corrente
            if self.aspettano or c and c["azione"] not in SENZA_YOUTUBE and not (c["azione"] in ("carica", "consigli") and c.get("avanzamento") is not None):
                return False
            self.leggo = True
            return True

    # ---- il comando

    def chiama(self, argomenti, dati, tempo, giro=lambda: None, smetti=lambda: False, uno=None):
        amb = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "USCITE", "SEGRETI", "FUSO", "PROGETTI", "CODA") if k in os.environ}
        p = subprocess.Popen([sys.executable, f"{APP}/canale.py", *argomenti], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             start_new_session=True, cwd=APP, env=amb | {"PUNTI_DA": "pagina", "PYTHONDONTWRITEBYTECODE": "1"}, pass_fds=uno.fd if uno else ())
        fuori = []
        t = threading.Thread(target=lambda: fuori.append(p.communicate(json.dumps(dati or {}).encode())[0]), daemon=True)
        t.start()
        limite = time.monotonic() + tempo
        try:
            while t.is_alive() and time.monotonic() < limite and not smetti():
                giro()
                t.join(.2)
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(p.pid, signal.SIGKILL)
            t.join(5)
        try:
            r = json.loads(fuori[0])
            if isinstance(r, dict) and type(r.get("ok")) is bool and (r["ok"] or isinstance(r.get("tipo"), str)):
                # finiscono nel registro e nella pagina: niente segreti ne' caratteri di controllo. I testi del video no, quelli restano com'erano
                r |= {k: pulisci(r[k], 500) for k in ("errore",) if isinstance(r.get(k), str)}
                return r | ({"avvisi": [pulisci(str(x), 500) for x in r["avvisi"]][:20]} if isinstance(r.get("avvisi"), list) else {})
        except (ValueError, IndexError, RecursionError):
            pass
        return dict(MUTO)

    # ---- fila di tutti: aggiorna, modifica, ripristina

    def prendi(self, f, i, d, reg, uno):
        """Una richiesta di coda/richieste/. Stesse regole delle altre: un segno, una volta sola, prima si scrive e poi si parte."""
        azione, oggetto, quando = d["azione"], d.get("oggetto"), d.get("quando")
        m = OGGETTO.fullmatch(oggetto) if isinstance(oggetto, str) else None
        giusta = set(d) == {"azione", "oggetto", "quando", "guardato"} and type(quando) in (int, float) and (oggetto == TUTTO if azione in ("canale_aggiorna", "canale_blocchi") else bool(m))
        p = cc.anteprima(m[1], m[2]) if giusta and m else None
        piano = self._piano(i) if giusta and azione == "canale_blocchi" else None
        segno = ESITI / "presi" / i
        segno.parent.mkdir(exist_ok=True)
        try:
            os.close(os.open(segno, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
            nuova = True
        except FileExistsError:
            nuova = False
        perche = ("Richiesta non valida." if not giusta or p and "canale_" + p["azione"] != azione else "L'anteprima non c'è più: rifalla." if m and not p else
                  "L'elenco confermato non c'è più: rifallo." if azione == "canale_blocchi" and giusta and not piano else
                  "Interrotta prima di partire: ripetila." if not nuova else
                  "Richiesta troppo vecchia: non è partita." if not time.time() - SCADE <= quando <= time.time() + 60 else
                  cc.blocco(p, reg.voci, quando) if p else None)
        if perche and not giusta:
            oggetto = ""
        try:
            v = reg.nuova(id=i, azione=azione, oggetto=oggetto, titolo=str(p["risposta"].get("titolo_ora") or "")[:200] if p else "",
                          **({"stato": "rifiutata", "testo": perche} if perche else {}))
        except OSError:
            nuova and self.togli(segno)
            raise
        if piano:
            self.togli(PIANI / f"{i}.json")
        if not perche:
            self.togli(f)
            if azione == "canale_blocchi":
                self._blocchi(v, piano, reg, uno)
            else:
                self._esegui(v, p, reg, uno)
        return self.togli(f)

    def _piano(self, i):
        try:
            d = leggi_json(PIANI / f"{i}.json", 64_000)
        except Rotto:
            return None
        return d if d and set(d) - {"solo"} == {"cfg", "video"} and d.get("solo") in (None, "collegamenti") and isinstance(d["video"], list) and 0 < len(d["video"]) <= 200 and all(isinstance(x, dict) for x in d["video"]) else None

    def _blocchi(self, v, piano, reg, uno):
        """A gruppi: ogni gruppo e' un comando a se'. Al primo guasto ci si ferma: rifarlo riprende, senza doppioni."""
        tutti, somma = piano["video"], {"ok": True, "cambiati": 0, "saltati": [], "punti": 0}
        try:
            for n in range(0, len(tutti), GRUPPO):
                with self.posto(v):
                    r = self.chiama(["blocchi", "--si"], piano | {"video": tutti[n:n + GRUPPO]}, TEMPO[v["azione"]], self.batti, uno=uno)
                for k in ("cambiati", "punti"):
                    somma[k] += r[k] if type(r.get(k)) is int else 0
                somma["saltati"] += [x for x in r.get("saltati") or [] if isinstance(x, list) and len(x) == 2]
                if not r["ok"]:
                    somma |= {"ok": False, "tipo": r["tipo"], "errore": r.get("errore")}
                    break
                v["avanzamento"] = min(99, (n + GRUPPO) * 100 // len(tutti))
                with contextlib.suppress(OSError):
                    reg.salva()
                self.davanti(reg)
            stato, testo = giudica(v["azione"], somma)
            v |= {"punti": somma["punti"], "righe": [pulisci(f"{i}: {perche}", 300) for i, perche in somma["saltati"]][:40]}
        except Exception:
            log.error("errore dell'operaio sulle descrizioni", exc_info=True)
            stato, testo = interrotto(v["azione"])
        reg.chiudi(v, stato, testo)

    def _esegui(self, v, p, reg, uno):
        a = v["azione"]
        try:
            with self.posto(v):
                if a == "canale_aggiorna":
                    r = self.chiama(["aggiorna"], None, TEMPO[a], self._accanto(reg), uno=uno)
                else:                                    # l'impronta e' quella letta dall'anteprima: se i testi sono cambiati dopo, si ferma
                    r = self.chiama([p["azione"], p["video"], *([p["copia"]] if "copia" in p else []), "--si"],
                                    p.get("modifica", {}) | {"impronta": p["risposta"]["impronta"]}, TEMPO[a], self.batti, uno=uno)
            stato, testo = giudica(a, r)
            v |= {"punti": r["punti"] if type(r.get("punti")) is int else 0, "avvisi": r.get("avvisi") or [],
                  "ritenta": r.get("tipo") in ("rete", "occupato", "muto"), "tipo": r.get("tipo")}
            if p and r.get("tipo") == "cambiato":        # i testi di adesso, per far vedere il conflitto accanto a quelli scritti
                with contextlib.suppress(OSError):
                    scrivi_json(LETTE / f"{p['id']}.json", p | {"adesso": r.get("adesso")}, 3)
        except Exception:                                # partito o no non si sa
            log.error("errore dell'operaio sul canale", exc_info=True)
            stato, testo = interrotto(a)
        reg.chiudi(v, stato, testo)

    def _accanto(self, reg):
        """La lettura del canale puo' durare minuti: chi toglie un video passa anche qui. Una modifica no: e' breve, e non si scrive in due."""
        ultimo = [0]

        def giro():
            self.batti()
            if time.monotonic() - ultimo[0] >= 1:
                ultimo[0] = time.monotonic()
                self.davanti(reg)
        return giro

    def forse_aggiorna(self, reg):
        """Solo da fermo: chi chiama ha gia' visto che la fila e' vuota."""
        try:
            e = cc.canale()
        except Rotto:
            e = None
        if cc.prossima(e and e["ora"], reg.voci, time.time()) > time.time():
            return False
        uno = occupa()
        if not uno:
            return False
        with uno:
            self._esegui(reg.nuova(id=f"{time.time_ns():019d}-{secrets.token_hex(8)}", azione="canale_aggiorna", oggetto=TUTTO, sola=True), None, reg, uno)
        return True

    # ---- anteprime, in un filo loro

    def avvia(self):
        threading.Thread(target=self._anteprime, daemon=True).start()

    def _anteprime(self):
        pulizia = 0
        while not self.fine.is_set():
            try:
                if time.monotonic() >= pulizia:
                    pulizia = time.monotonic() + 3600
                    self._pota()
                nomi = cc.in_attesa()
                if nomi and self._libero():
                    try:
                        self._una(nomi[0])
                    finally:
                        with self.uno:
                            self.leggo = False
                    continue
            except Exception:                            # il filo non deve morire: chi scrive resterebbe ad aspettare
                log.error("errore nelle anteprime", exc_info=True)
                self.fine.wait(2)
            self.fine.wait(.5)

    def _una(self, n):
        with cc.aperta(CHIESTE) as d:
            self._rispondi(d / f"{n}.json", n)

    def _rispondi(self, f, n):
        if (LETTE / f"{n}.json").exists():               # gia' risposta, la richiesta non si era potuta togliere
            return self.togli(f) or self.fine.wait(1)
        try:
            d = leggi_json(f, PESO)
        except Rotto:
            d = None
        if not cc.richiesta_buona(d):
            log.warning("anteprima non valida: tolta")
            return self.togli(f) or self.fine.wait(1)
        if not time.time() - SCADE <= d["quando"] <= time.time() + 60:
            r = {"ok": False, "tipo": "vecchia", "errore": "L'operaio era fermo e la richiesta è scaduta. Riprova."}
        else:
            a = ["anteprima", d["video"]] if d["azione"] == "modifica" else ["ripristina", d["video"], d["copia"]]
            r = self.chiama(a, d.get("modifica"), TEMPO_ANTEPRIMA, smetti=lambda: self.fine.is_set() or self.fretta)
            if r.get("tipo") == "muto" and (self.fine.is_set() or self.fretta):
                return                                   # spegnimento, o qualcuno toglie un video: legge soltanto, si rifa' dopo
            if r.get("tipo") == "muto":
                r["errore"] = "YouTube non ha risposto in tempo. Riprova fra poco."
        scrivi_json(LETTE / f"{n}.json", d | {"id": n, "letta": time.time(), "risposta": r}, 5)
        self.togli(f)

    def _pota(self):
        for c in (LETTE, CHIESTE):
            try:
                with cc.aperta(c) as d:
                    for x in os.scandir(d):
                        if DA_POTARE.fullmatch(x.name) and x.is_file(follow_symlinks=False) and x.stat(follow_symlinks=False).st_mtime < time.time() - TIENI:
                            self.togli(d / x.name)
            except FileNotFoundError:
                pass
            except OSError:                              # un collegamento: nessun uso onesto, va guardato
                log.error("%s/%s non e' una cartella vera: non la tocco", c.parent.name, c.name, exc_info=True)
