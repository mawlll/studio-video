"""Seconda corsia dell'operaio: collegamenti e testi con l'AI. Non aspetta montaggi e caricamenti, e non li ferma.
Ogni richiesta e' un file in coda/richieste/ai/ da un elenco chiuso; il lavoro lo fanno app/ai.py e app/bozza.py, un processo per volta che poi muore:
la chiave privata non resta nella memoria dell'operaio. Due fili: «gestione» (collega, prova, togli, salva) e «testi», che puo' durare a lungo.
La pagina legge esiti/collegamenti.json (elenco e conti, mai una chiave), esiti/ai.json (a che punto siamo), esiti/ai/<id>.json (i testi)."""
import json, os, re, threading, time
from pathlib import Path
import canale_comune as cc
import segnala
import temi
from avvisi import log
from comando import domanda
from comune import AZIONI_AI, ESITI, ESITI_AI, IDCHIAVE, NOME, PESO_AI, RAPPORTI, RAPPORTI_TENUTI, RAPPORTO_DURA, RICHIESTA, RICHIESTE_AI, SCADE, USCITE, Rotto, accenti, chiave_buffer, leggi_json, pulisci, scrivi_json

AMBIENTE = ("SEGRETI", "COLLEGAMENTI", "TG_FILE", "OLLAMA_URL", "OLLAMA_MODELLO", "LOCALI", "FUSO", "TG_CANALE", "TETTO_MASSIMO_GIORNO", "TETTO_MASSIMO_MESE",
            "GEMINI_API_KEY", "GEMINI_API_KEY_PAGAMENTO", "GEMINI_TETTO_GIORNO", "CLAUDE_CODA", "GEMINI_CODA", "CODEX_CODA")
CAMPI = {"aggiungi": {"servizio", "nome", "tipo", "busta", "tetto_giorno", "tetto_mese", "predefinita", "voce"}, "modifica": {"nome", "tipo", "tetto_giorno", "tetto_mese", "predefinita", "voce", "scade"},
         "scollega": set(), "prova": set(), "modelli": set(), "scrivi": {"id", "modello", "compito", "dati"}, "salva": {"nome", "video", "base", "sopra", "invito", "parti", "da", "impronta"}, "fonte": {"fonte", "accesa"}, "canale_tiktok": {"canale"}, "canale_instagram": {"canale"}, "butta": {"report"}, "temi": {"op", "id", "nome", "come", "formato", "acceso", "giorni", "voci"}, "segnala": {"testo"}}
TEMPO, TEMPO_TESTI = 120, 3000                           # testi: due richieste lente, fino a 15 minuti l'una
TIENI, TIENI_TESTI, OGNI = 300, 40, 300
QUADRO = ESITI / "collegamenti.json"
CONTI = Path(os.environ.get("CONTI") or USCITE)          # i registri delle spese: fuori da uscite/, dove scrive il montatore


def canale():
    """Il canale Telegram scelto in .env, per farlo vedere. Le regole sono quelle di app/chiavi.py; None = non scelto, "" = scritto male."""
    x = os.environ.get("TG_CANALE", "").strip()
    return None if not x else x if re.fullmatch(r"@[A-Za-z]\w{3,31}|-\d{5,20}", x, re.A) else ""


def comando(argomenti, dati=None, tempo=TEMPO):
    """La risposta di ai.py o bozza.py. Se muore o parla male: un errore pronto da mostrare."""
    codice, fuori = domanda(argomenti, b"" if dati is None else json.dumps(dati).encode(), tempo, lambda r: None, AMBIENTE)
    try:
        r = json.loads(fuori)
        if isinstance(r, dict) and type(r.get("ok")) is bool:
            return r
    except (ValueError, RecursionError):
        pass
    log.warning("%s %s: nessuna risposta (codice %s)", argomenti[0], argomenti[1] if len(argomenti) > 1 else "", codice)
    return {"ok": False, "tipo": "tempo" if codice is None else "interno",
            "errore": "Ci ha messo troppo ed è stato fermato. Se era già partita, la richiesta resta contata." if codice is None else "Il programma si è fermato senza rispondere. Riprova."}


def tiktok(argomenti, rete="tiktok"):
    """(riuscito, uscita o motivo) di app/tiktok.py (o instagram.py): il motivo e' gia' scritto per chi legge, mancano gli accenti."""
    righe = []
    codice, fuori = domanda([f"{rete}.py", *argomenti], b"", TEMPO, righe.append, AMBIENTE)
    if codice == 0:
        return True, pulisci(fuori.decode("utf-8", "replace"), 1 << 16).strip()
    u = next((r[8:].removeprefix("esito ignoto: ") for r in reversed(righe) if r.startswith("ERRORE: ")), "")
    u = accenti(pulisci(u, 300)).rstrip(".")
    return False, u[:1].upper() + u[1:] + "." if " " in u else "Buffer non risponde: riprova fra poco."


def piano(quale):
    """A che punto e' un abbonamento, solo per accorgersi che e' cambiato: a leggerlo davvero e' app/piano.py."""
    if not os.environ.get(quale):
        return None
    try:
        d = leggi_json(Path(os.environ[quale]) / "stato.json", 16384) or {}
        return d.get("accesso"), d.get("riprende"), d.get("extra"), d.get("modelli"), d.get("quota"), time.time() - d["ora"] < 40
    except (Rotto, KeyError, TypeError):
        return None


def pota_rapporti():
    """Via i report scaduti o oltre il numero tenuto. Il nome comincia con l'ora in nanosecondi: l'ordine e' quello del tempo."""
    try:
        RAPPORTI.mkdir(exist_ok=True)
        nomi = sorted(x.name for x in os.scandir(RAPPORTI) if x.name.endswith(".json") and RICHIESTA.fullmatch(x.name[:-5]))
        vecchio = time.time() - RAPPORTO_DURA
        for k, n in enumerate(reversed(nomi)):
            if k >= RAPPORTI_TENUTI or int(n[:19]) / 1e9 < vecchio:
                (RAPPORTI / n).unlink(missing_ok=True)
    except OSError:
        log.warning("report dei consigli non riordinati", exc_info=True)


class Corsia:
    def __init__(self, fine, occupato, tutto=lambda nome: False, scrive=None):
        """`occupato(nome)` dice se l'altra corsia sta lavorando su quel progetto; `tutto(nome)` le chiede «Fai tutto», dopo un salvataggio che lo vuole (`parti`);
        `scrive`: il lucchetto di chi cambia progetti/, comune col cestino."""
        self.tutto, self.scrive = tutto, scrive or threading.Lock()
        self.fine, self.occupato, self.uno, self.voci = fine, occupato, threading.RLock(), []
        self.quadro, self.letto, self.segni, self.indietro = {"ora": 0, "pubblica": None, "collegamenti": [], "conti": None, "modelli": {}, "guasto": None}, -9e9, None, True
        self.muta = 0
        self.rimetti(); ESITI_AI.mkdir(exist_ok=True); pota_rapporti()
        try:
            self.voci = (leggi_json(ESITI / "ai.json", 4 << 20) or {"voci": []})["voci"]
            m = (leggi_json(QUADRO, 4 << 20) or {}).get("modelli")
            self.quadro["modelli"] = m if isinstance(m, dict) else {}
            vecchio = leggi_json(QUADRO, 4 << 20) or {}
            self.quadro |= {k: vecchio[k] for k in ("tiktok", "instagram") if isinstance(vecchio.get(k), dict)}
        except (Rotto, KeyError):                        # solo storia: si riparte da vuoto, niente puo' ripartire due volte (vedi `prendi`)
            log.warning("esiti/ai.json non si legge: storia dei testi ricominciata")
        for v in self.voci:
            if v["stato"] == "in_corso":
                v |= {"stato": "errore", "testo": "Interrotta da un riavvio. Se era già partita resta contata: si può riprovare.", "fine": time.time()}
        self.salva()

    def avvia(self):
        for f, mie in (("gestione", lambda a: a != "scrivi"), ("testi", lambda a: a == "scrivi")):
            threading.Thread(target=self.gira, args=(f == "gestione", mie), name=f, daemon=True).start()

    def gira(self, gestione, mie):
        while not self.fine.is_set():
            try:
                if self.indietro:
                    self.salva()
                if self.prendi(mie):
                    continue
                if gestione:
                    self.guarda()
            except Exception:                            # la corsia non deve morire: domani serve ancora
                log.error("errore della corsia dei testi", exc_info=True)
                self.fine.wait(10)
            self.fine.wait(1)

    # ---- fila ----
    def salva(self):
        with self.uno:
            self.voci = self.voci[-TIENI:]
            try:
                scrivi_json(ESITI / "ai.json", {"voci": self.voci}, 3)
                self.indietro = False
            except OSError:
                self.indietro = True
                return
            tieni = {f"{v['id']}.json" for v in [v for v in self.voci if v["azione"] in ("scrivi", "salva")][-TIENI_TESTI:]}
            for x in os.scandir(ESITI_AI):
                if x.name not in tieni:
                    Path(x.path).unlink(missing_ok=True)

    def prendi(self, mie):
        if x := self.prossima(mie):
            self.fai(*x)
        return bool(x)

    def prossima(self, mie):
        """(id, richiesta), gia' tolta dalla fila. La cartella sta dove scrive la pagina: si apre lei, mai quello a cui potrebbe rimandare (cc.aperta)."""
        try:
            with cc.aperta(RICHIESTE_AI) as qui:
                for n in sorted(x.name for x in os.scandir(qui) if x.name.endswith(".json") and RICHIESTA.fullmatch(x.name[:-5]) and x.is_file(follow_symlinks=False)):
                    try:
                        d = leggi_json(qui / n, PESO_AI) or {}
                    except Rotto:
                        d = {}
                    a = d.get("azione")
                    if not mie(a if isinstance(a, str) else ""):
                        continue
                    try:                                 # prima si toglie, poi si lavora: una richiesta non puo' costare due volte
                        (qui / n).unlink()
                    except FileNotFoundError:
                        continue
                    if not any(v["id"] == n[:-5] for v in self.voci):
                        return n[:-5], d
            self.muta = 0
        except OSError:
            if time.monotonic() > self.muta:             # una riga ogni dieci minuti, non una al secondo
                self.muta = time.monotonic() + 600
                log.error("fila dei testi non leggibile", exc_info=True)
            self.rimetti()
        return None

    @staticmethod
    def rimetti():
        """La cartella della fila, se manca o se al suo posto c'e' altro."""
        try:
            if RICHIESTE_AI.is_symlink() or RICHIESTE_AI.is_file():
                RICHIESTE_AI.unlink()
            RICHIESTE_AI.mkdir(exist_ok=True)
        except OSError:
            pass

    @staticmethod
    def storta(d):
        a, q = d.get("azione"), d.get("quando")
        if set(d) - {"azione", "quando", "chi", "dati", "foglio"} or not isinstance(a, str) or a not in AZIONI_AI or not isinstance(d.get("dati"), dict) or set(d["dati"]) - CAMPI[a]:
            return "Richiesta non valida."
        if AZIONI_AI[a][1] and not (isinstance(d.get("chi"), str) and IDCHIAVE.fullmatch(d["chi"])):
            return "Collegamento non valido."
        if type(q) not in (int, float) or not time.time() - SCADE <= q <= time.time() + 60:
            return "Richiesta troppo vecchia: non è partita."
        return None

    def fai(self, i, d):
        no = self.storta(d)
        a, dati = (d["azione"], d["dati"]) if not no else ("", {})
        chi = d.get("chi") if AZIONI_AI.get(a, ("", False))[1] else dati.get("id") if a == "scrivi" else None
        nome = next((x["nome"] for x in self.quadro["collegamenti"] if x["id"] == chi), "")
        if a in ("aggiungi", "salva"):
            nome = pulisci(dati.get("nome") if isinstance(dati.get("nome"), str) else "", 60)
        v = {"id": i, "azione": a, "chi": chi if isinstance(chi, str) else None, "nome": nome, "stato": "errore" if no else "in_corso", "testo": no or "",
             "compito": dati["compito"] if a == "scrivi" and isinstance(dati.get("compito"), str) and len(dati["compito"]) < 40 else "", "inizio": time.time(), "fine": time.time() if no else None}
        with self.uno:
            self.voci.append(v)
        self.salva()
        if no:
            return
        try:
            r = self.lavora(a, d.get("chi"), dati, v)
        except Exception as e:
            log.error("errore nei testi", exc_info=True)
            r = {"ok": False, "tipo": "interno", "errore": f"Errore del programma ({type(e).__name__})."}
        testo = r.get("avviso") or r.get("testo") or ""
        if a in ("scrivi", "salva"):                     # mai per «aggiungi»: li' dentro c'e' la busta
            try:
                scrivi_json(ESITI_AI / f"{i}.json", {"dati": dati, "foglio": d.get("foglio"), "risposta": r}, 5)
                if a == "scrivi" and dati.get("compito") == "rapporto" and r["ok"]:      # il report resta, anche quando la richiesta e' dimenticata
                    pota_rapporti()
                    scrivi_json(RAPPORTI / f"{i}.json", {"ora": time.time(), "nome": r.get("nome"), "modello": r.get("modello"), "report": r["risultato"], "avvisi": r.get("avvisi") or [],
                                                         "guardato": (d.get("foglio") or {}).get("guardato") or []}, 5)
            except OSError:
                r, testo = {"ok": False}, "Il risultato non si è potuto scrivere sul disco."
        with self.uno:
            v |= {"stato": "fatto" if r["ok"] else "errore", "testo": pulisci(testo if r["ok"] else r.get("errore") or testo, 500), "fine": time.time(),
                  "tipo": pulisci(r.get("tipo") or "", 20), "nuovo": (r.get("collegamento") or {}).get("id") if a == "aggiungi" and r["ok"] else None}
        # prima i conti, poi «fatto»: chi guarda l'esito trova gia' l'elenco aggiornato
        if a not in ("salva", "butta", "temi", "segnala"):
            self.rileggi(chi=d.get("chi") if a in ("prova", "modelli") and r["ok"] else None, modelli=r.get("modelli"), tiktok=a in ("aggiungi", "prova", "scollega", "canale_tiktok", "canale_instagram"))
        self.salva()

    def lavora(self, a, chi, dati, v):
        if a == "segnala":                               # il testo non finisce ne' negli esiti ne' nei registri
            return segnala.dal_modulo(dati.get("testo"))
        if a == "salva":
            with self.scrive:
                if isinstance(dati.get("nome"), str) and self.occupato(dati["nome"]):
                    return {"ok": False, "tipo": "occupato", "errore": "Su questo progetto sto già lavorando: aspetta che finisca, o fermalo dalla sua pagina."}
                r = comando(["bozza.py"], {k: x for k, x in dati.items() if k != "parti"})
            if r["ok"] and isinstance(dati.get("video"), dict) and "tema" in dati["video"]:      # il tema scelto nel foglio vale piu' di uno dato a mano prima
                try:
                    d = temi.leggi(severo=True)
                    if d["assegnati"].pop(r["nome"], None) is not None:
                        scrivi_json(temi.FILE, d, 5)
                except (temi.No, OSError):
                    log.warning("temi non aggiornati dopo un salvataggio")
            return r | {"partito": self.tutto(r["nome"])} if r["ok"] and dati.get("parti") is True else r
        if a == "temi":
            try:
                scrivi_json(temi.FILE, temi.cambia(temi.leggi(severo=True), dati), 5)
            except temi.No as e:
                return {"ok": False, "tipo": "richiesta", "errore": str(e)}
            except OSError:
                return {"ok": False, "tipo": "disco", "errore": "I temi non si sono potuti scrivere sul disco."}
            return {"ok": True, "testo": "Salvato."}
        if a == "butta":
            x = dati.get("report")
            if not isinstance(x, str) or not RICHIESTA.fullmatch(x):
                return {"ok": False, "tipo": "richiesta", "errore": "Report non valido."}
            try:
                (RAPPORTI / f"{x}.json").unlink(missing_ok=True)
            except OSError:
                return {"ok": False, "tipo": "disco", "errore": "Il report non si è potuto cancellare."}
            return {"ok": True, "testo": "Report eliminato."}
        if a == "scrivi":
            return comando(["ai.py", "scrivi"], dati, TEMPO_TESTI)
        if a in ("canale_tiktok", "canale_instagram"):
            c = dati.get("canale")
            if not isinstance(c, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,79}", c):
                return {"ok": False, "tipo": "richiesta", "errore": "Canale non valido."}
            bene, x = tiktok(["scegli", c], a.removeprefix("canale_"))
            return {"ok": True, "testo": accenti(x)} if bene else {"ok": False, "tipo": "servizio", "errore": x}
        r = comando(["ai.py", a, *([chi] if chi else [])], dati if a in ("aggiungi", "modifica", "fonte") else None)
        if a == "prova" and not r["ok"] and any(x["id"] == chi and x["servizio"] == "buffer" for x in self.quadro["collegamenti"]):
            r["errore"] = accenti(r.get("errore") or "")      # le parole di app/tiktok.py, scritte per il terminale
        return r

    # ---- quello che la pagina mostra ----
    def guarda(self):
        """Rilegge ogni 5 minuti, o quando un comando dal PC ha scritto nei registri delle spese."""
        s = []
        for f in (CONTI / "ai_uso.jsonl", CONTI / "gemini_uso.jsonl"):
            try:
                s.append(f.stat().st_mtime_ns)
            except OSError:
                s.append(0)
        s += [piano("CLAUDE_CODA"), piano("GEMINI_CODA"), piano("CODEX_CODA")]
        passati = time.monotonic() - self.letto
        if passati > OGNI:
            pota_rapporti()
        if passati > OGNI or s != self.segni and passati > 15:
            self.segni = s
            self.rileggi(chi="ollama" if not self.quadro["ora"] else None)

    def canali_tiktok(self, voci, adesso, rete="tiktok"):
        """I canali TikTok visti da Buffer, per farli vedere e scegliere. Due richieste sulle 1000 al mese del piano gratuito: si rileggono quando cambia qualcosa, se no una volta al giorno."""
        k, x = chiave_buffer(voci.values()), self.quadro.get(rete) or {}
        if not k:
            return None
        if x.get("chiave") == k and not adesso and time.time() - x["ora"] < (6 * 3600 if x.get("guasto") else 86400):
            return x
        bene, r = tiktok(["canali"], rete)
        try:
            c = [{"id": y["id"], "nome": pulisci(y["nome"], 60), "scelto": y["scelto"] is True, "intoppo": accenti(pulisci(y["intoppo"], 300)) if y["intoppo"] else None} for y in json.loads(r)] if bene else None
        except (ValueError, KeyError, TypeError):
            bene, r = False, "Buffer ha risposto in modo strano: riprova fra poco."
        if not bene:                                     # resta l'elenco di prima, se e' della stessa chiave: un guasto passeggero non cambia canale
            return {"chiave": k, "ora": time.time(), "canali": x["canali"] if x.get("chiave") == k else [], "guasto": r}
        return {"chiave": k, "ora": time.time(), "canali": c, "guasto": None}

    def rileggi(self, chi=None, modelli=None, tiktok=False):
        """Elenco, conti e, se chiesto, i modelli di un collegamento."""
        self.letto = time.monotonic()
        q = {"ora": time.time(), "guasto": None, "pubblica": self.quadro["pubblica"], "canale": canale()}
        if not q["pubblica"]:
            r = comando(["ai.py", "pubblica"])
            q["pubblica"], q["guasto"] = r.get("pubblica"), None if r["ok"] else r["errore"]
        e = comando(["ai.py", "elenco"])
        c = comando(["ai.py", "conti"]) if e["ok"] else e
        q["guasto"] = q["guasto"] or (None if e["ok"] and c["ok"] else pulisci((c if e["ok"] else e)["errore"], 300))
        q["collegamenti"], q["piano"], q["piani"] = (e["collegamenti"], e.get("piano"), e.get("piani")) if e["ok"] else ([], None, None)
        q["fonti"] = e.get("fonti") or self.quadro.get("fonti")
        voci = {x["id"]: x for x in q["collegamenti"]}
        for rete in ("tiktok", "instagram"):
            if x := self.canali_tiktok(voci, tiktok, rete) if e["ok"] else self.quadro.get(rete):
                q[rete] = x
        q["conti"] = {k: x for k, x in c.items() if k != "ok"} if c["ok"] else None
        presi = {chi: modelli}
        for x in {chi, "gemini-piano", "codex-piano"} & set(voci):      # quelli dei piani Gemini e ChatGPT li dice il loro servente: si rileggono sempre, non partono richieste
            if voci[x]["servizio"] not in ("telegram", "buffer", "pixabay", "coverr", "pexels", "cloudflare") and presi.get(x) is None:
                r = comando(["ai.py", "modelli", x])
                presi[x] = r["modelli"] if r["ok"] else None
        with self.uno:
            m = {k: x for k, x in self.quadro["modelli"].items() if k in voci or not e["ok"]}
            for x, y in presi.items():
                if x in voci and y is not None:
                    m[x] = y[:40]                        # il consigliato e quelli col prezzo sono i primi
            self.quadro = q | {"modelli": m}
            try:
                scrivi_json(QUADRO, self.quadro, 5)
            except OSError:
                self.letto = -9e9
