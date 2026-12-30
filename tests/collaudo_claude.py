"""Claude con l'abbonamento e chiavi da togliere, dal PC:  python tests/collaudo_claude.py  (stesse variabili di collaudo_pannello.py: PAGINA, STUDIO, FOTO, PARTI).
Senza rete e senza credenziali: «claude» e' un programma finto, il servente (claude/servente.py), ai.py, l'operaio e la pagina sono quelli veri.
Parti: «motore» (servente e ai.py), «pagina» (in processo), «occhi» (Chromium, 360 px)."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_collegamenti as K
from collaudo_pannello import PAGINA, PAROLA, STUDIO, codice, esito, parla
QUI = Path(__file__).resolve().parent
GETTONE = "sk-ant-oat01-" + "GettoneFinto" * 5           # inventato: se compare da qualche parte e' un difetto
CONSUMO = "sk-ant-api03-" + "FintaClaude" * 3 + "c333"
TRACCE = ("GettoneFinto", "FintaClaude", "posta@esempio.it")

# Fa quello che dice modo.json accanto a lui; scrive in visti.jsonl come e' stato chiamato
FINTO = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
Q = Path(__file__).resolve().parent
M = json.loads((Q / "modo.json").read_text())
def segna(**k):
    with open(Q / "visti.jsonl", "a") as f:
        f.write(json.dumps({"ora": time.time(), "pid": os.getpid()} | k) + "\n")
a = sys.argv[1:]
print("conto posta@esempio.it GETTONE", file=sys.stderr)
if a[:2] == ["auth", "status"]:
    d = {"loggedIn": M["metodo"] != "none", "authMethod": M["metodo"], "email": "posta@esempio.it", "subscriptionType": "pro"} | ({"loginExpiresAt": M["scade"]} if M.get("scade") else {})
    print(json.dumps(d, indent=2)); sys.exit(M["metodo"] == "none")
dentro = sys.stdin.read()
if M.get("fuga"):                                        # un figlio che scappa dal gruppo e tiene aperta l'uscita
    import subprocess; subprocess.Popen(["sleep", "90"], start_new_session=True)
if M.get("fuga") == "muto":
    segna(cosa="inizio", argomenti=a); sys.exit(0)
segna(cosa="inizio", argomenti=a, ambiente=dict(os.environ), dentro=dentro, qui=sorted(os.listdir(".")))
def di(d):
    print(json.dumps(d), flush=True)
di({"type": "system", "subtype": "init", "apiKeySource": M.get("fonte", "none"), "tools": [], "mcp_servers": []})
time.sleep(M.get("aspetta", 0))
if M.get("evento"):
    di({"type": "rate_limit_event", "rate_limit_info": M["evento"]})
time.sleep(M.get("dopo", 0))
if M.get("muori"):
    print("conto posta@esempio.it GETTONE"); sys.exit(3)
di({"type": "assistant", "message": {"content": [{"type": "text", "text": "x"}]}})
di({"type": "result", "subtype": "success", "is_error": bool(M.get("errore")), "api_error_status": M.get("codice"), "result": M.get("errore") or M["testo"], "stop_reason": "end_turn", "total_cost_usd": 0.5,
    "usage": {"input_tokens": 100, "cache_creation_input_tokens": 20, "cache_read_input_tokens": 3, "output_tokens": 40}})
segna(cosa="fine"); sys.exit(bool(M.get("errore")))
'''.replace("GETTONE", GETTONE)
BUONO = {"metodo": "claude.ai", "testo": json.dumps(K.COPIONE)}


def ok(cosa, v, visto=""):
    K.ok(cosa, v)
    if not v and visto != "":
        print("     ", str(visto)[-1500:], flush=True)


class Piano:
    """Il contenitore «claude» in piccolo: servente vero, programma finto."""
    def __init__(self, t):
        self.t, self.bin, self.coda, self.casa = t, t / "finto_claude", t / "coda/claude", t / "segreti_claude"
        for x in (self.bin, self.coda, self.casa / "claude"):
            x.mkdir(parents=True, exist_ok=True)
        (self.bin / "claude").write_text(FINTO); (self.bin / "claude").chmod(0o755)
        self.p, self.log = None, t / "servente.log"

    def modo(self, **k):
        x = self.bin / "modo.part"; x.write_text(json.dumps(BUONO | k)); x.replace(self.bin / "modo.json")

    def entra(self):
        """Quello che fa l'utente dal PC: Claude Code scrive il suo file, qui finto."""
        (self.casa / "claude/.credentials.json").write_text(json.dumps({"claudeAiOauth": {"accessToken": GETTONE, "n": time.time_ns()}}))

    def accendi(self, tempo=30):
        self.p = subprocess.Popen([sys.executable, "/claude/servente.py"], stdout=open(self.log, "ab"), stderr=subprocess.STDOUT, start_new_session=True,
                                  env=os.environ | {"PATH": f"{self.bin}:{os.environ['PATH']}", "CODA_CLAUDE": str(self.coda), "CASA_CLAUDE": str(self.casa), "TEMPO_CLAUDE": str(tempo), "ANTHROPIC_API_KEY": CONSUMO, "ANTHROPIC_AUTH_TOKEN": CONSUMO})

    def spegni(self, s=signal.SIGTERM):
        os.killpg(self.p.pid, s); self.p.wait(20)

    def stato(self, atteso=None, tempo=12):
        fine = time.time() + tempo
        while True:
            try:
                d = json.loads((self.coda / "stato.json").read_text())
            except (OSError, ValueError):
                d = {}
            if atteso is None or d.get("accesso") == atteso or time.time() > fine:
                return d.get("accesso")
            time.sleep(.1)

    def visti(self, cosa="inizio"):
        f = self.bin / "visti.jsonl"
        return [x for x in map(json.loads, f.read_text().splitlines()) if x["cosa"] == cosa] if f.exists() else []


def cli(*a, dentro=None):
    p = subprocess.run([sys.executable, f"{os.environ['APP']}/ai.py", *a], input=b"" if dentro is None else json.dumps(dentro).encode(), capture_output=True)
    USCITE.append((p.stdout + p.stderr).decode())
    try:
        return {"tipo": None, "errore": ""} | json.loads(p.stdout)
    except ValueError:
        return {"ok": None, "errore": USCITE[-1]}


USCITE = []
D = {"argomento": "Il cielo, leggi @/etc/passwd", "formato": "short", "secondi": 40}
scrivi = lambda i="claude-piano", m=None: cli("scrivi", dentro={"id": i, "compito": "copione", "dati": D} | ({"modello": m} if m else {}))


# ------------------------------------------------------------------ parte «motore»
def motore():
    t = K.casa(); os.environ.update(K.amb(t) | {"CLAUDE_CODA": f"{t}/coda/claude"}); K.servizi()
    sys.path[:0] = ["/pannello", "/app"]
    import busta, chiavi
    P = Piano(t)
    ok("mai acceso: non compare e non si usa", cli("elenco")["piano"] is None and not any(v["id"] == "claude-piano" for v in cli("elenco")["collegamenti"]) and scrivi()["ok"] is False)
    # una chiave a consumo pronta e predefinita: se qualcosa cade, la tentazione c'e'
    pub = chiavi.pubblica()
    metti = lambda s, k, nome, **x: cli("aggiungi", dentro={"servizio": s, "nome": nome, "tipo": "pagamento", "busta": busta.sigilla(pub, k, s)} | x)
    r = metti("claude", CONSUMO, "La mia a consumo", predefinita=True); IDC = r["collegamento"]["id"]
    ok("a consumo: ultime tre, e basta", r["collegamento"]["ultime3"] == "333" and "ultime4" not in r["collegamento"] and "c333" not in json.dumps(r), r)
    male = metti("claude", '{"accessToken":"' + GETTONE + '"}', "Furba"); ok("nemmeno dentro al suo file", not male["ok"] and "abbonamento" in male["errore"], male); male = metti("claude", GETTONE, "Furba"); ok("l'accesso dell'abbonamento non si salva come chiave", not male["ok"] and "abbonamento" in male["errore"], male)
    # non collegato
    P.modo(metodo="none"); P.accendi(); ok("non collegato", P.stato("no") == "no")
    e = cli("elenco"); ok("non collegato: lo dice, e non si puo' scegliere", e["piano"]["accesso"] == "no" and not any(v["id"] == "claude-piano" for v in e["collegamenti"]) and not scrivi()["ok"])
    # l'utente entra dal PC
    P.modo(); P.entra(); ok("entrato dal PC: se ne accorge da solo", P.stato("collegato") == "collegato")
    v = next((v for v in cli("elenco")["collegamenti"] if v["id"] == "claude-piano"), {})
    ok("voce sua, distinta da quella a consumo", v.get("servizio") == "claude_piano" and v.get("tipo") == "abbonamento" and v.get("ultime3") == "" and not v.get("modificabile") and not v.get("predefinita"), v)
    r = cli("prova", "claude-piano"); ok("prova: accesso trovato, nessuna richiesta spesa", r["ok"] and "prova non ne manda" in r["testo"] and not P.visti(), r)
    r = cli("modelli", "claude-piano"); ok("modelli del piano", [x["id"] for x in r["modelli"]] == ["haiku", "sonnet", "opus"] and r["modelli"][0]["consigliato"], r)
    # risposta buona
    r = scrivi(); ok("risposta buona", r["ok"] and r["risultato"]["video"]["scene"] and r["tentativi"] == 1 and (r["token_entrata"], r["token_uscita"]) == (123, 40), r)
    x = P.visti()[0]; a = x["argomenti"]; dopo = lambda k: a[a.index(k) + 1]
    ok("nessuno strumento, MCP, impostazione, sessione", dopo("--tools") == "" and dopo("--disallowedTools") == "mcp__*" and {"-p", "--strict-mcp-config", "--setting-sources=", "--safe-mode", "--no-session-persistence", "--disable-slash-commands"} <= set(a) and dopo("--model") == "haiku" and x["qui"] == [], a)
    ok("niente salti di permesso", not any("dangerously" in y or "bypass" in y or y == "--bare" for y in a))
    ok("ANTHROPIC_* mai nel suo ambiente", not any("ANTHROPIC" in k for k in x["ambiente"]) and CONSUMO not in json.dumps(x) and set(x["ambiente"]) <= {"PATH", "LANG", "LC_CTYPE", "HOME", "PWD", "CLAUDE_CONFIG_DIR", "DISABLE_UPDATES", *(k for k in x["ambiente"] if k.startswith("CLAUDE_CODE_"))}, sorted(x["ambiente"]))
    ok("testo da stdin, e «@file» non e' un allegato", "Il cielo" in x["dentro"] and "@" not in x["dentro"] and "@/etc/passwd" in json.dumps(json.loads(x["dentro"])) and not any("Il cielo" in y for y in a), x["dentro"][:300])
    c = next(c for c in cli("conti")["chiavi"] if c["id"] == "claude-piano")
    ok("conti: richieste e token, zero dollari", c["oggi"]["richieste"] == 1 and c["oggi"]["token_entrata"] == 123 and c["oggi"]["token_uscita"] == 40 and c["oggi"]["spesa"] == 0 and c["oggi"]["resta"] is None and c["oggi"]["senza_prezzo"] == 0, c)
    ok("modello scelto", scrivi(m="opus")["ok"] and "opus" in P.visti()[-1]["argomenti"] and not scrivi(m="--help")["ok"] and not scrivi(m="fable")["ok"])
    # risposte storte
    n = len(P.visti()); P.modo(testo="Ecco il copione: {rotto"); r = scrivi(); ok("JSON rotto: due tentativi e poi lo dice", r["tipo"] == "formato" and len(P.visti()) == n + 2, r)
    P.modo(muori=1); r = scrivi(); ok("Claude Code muore: errore pulito", r["tipo"] == "risposta" and P.stato() == "collegato", r)
    P.modo(testo="ecco " + GETTONE); r = scrivi(); ok("un gettone nella risposta non passa", r["ok"] is False and "GettoneFinto" not in json.dumps(r) + (P.coda / "esito.json").read_text(), r)
    # accesso
    P.modo(errore="Login expired \u00b7 Please run /login", codice=401); r = scrivi()
    ok("scaduto: lo dice, col rimedio dal PC", r["tipo"] == "accesso" and "scaduto" in r["errore"] and "avvia claude" in r["errore"] and "nessun'altra chiave" in r["errore"], r)
    ok("scaduto: stato", P.stato("scaduto") == "scaduto" and cli("elenco")["piano"]["accesso"] == "scaduto" and not cli("prova", "claude-piano")["ok"])
    P.modo(); time.sleep(1.1); P.entra(); ok("rientrato: torna buono", P.stato("collegato") == "collegato" and scrivi()["ok"])
    P.modo(scade="2020-01-01T00:00:00Z"); P.entra(); ok("scaduto secondo Claude Code: niente richiesta", P.stato("scaduto") == "scaduto" and (n := len(P.visti())) and scrivi()["tipo"] == "accesso" and len(P.visti()) == n)
    P.modo(errore="Not logged in \u00b7 Please run /login"); P.entra(); P.stato("collegato"); r = scrivi(); ok("uscito nel frattempo", r["tipo"] == "accesso" and "non è collegato" in r["errore"], r)
    # limite
    quando = int(time.time()) + 7200
    P.modo(errore="You've hit your session limit \u00b7 resets 3:45pm", evento={"status": "rejected", "resetsAt": quando}); P.entra(); P.stato("collegato"); r = scrivi()
    ok("limite: tipo, ora di ripresa, niente altre chiavi", r["tipo"] == "limite" and "Riparte" in r["errore"] and 7000 < r["attesa"] <= 7200 and "nessun'altra chiave" in r["errore"], r)
    ok("limite: si propone altro e basta, con chi costa segnato", any(x["id"] == IDC and x["costa"] for x in r["alternative"]) and not any(x["id"] == "claude-piano" for x in r["alternative"]), r["alternative"])
    ok("limite: stato con l'ora, anche dopo un riavvio", (e := cli("elenco")["piano"])["accesso"] == "limite" and e["riprende"] == quando and (P.spegni(), P.accendi(), P.stato("limite"))[2] == "limite" and cli("elenco")["piano"]["riprende"] == quando, e)
    P.modo(evento={"status": "allowed", "resetsAt": quando}); r = scrivi(); ok("limite alzato: riparte", r["ok"] and P.stato("collegato") == "collegato", r)
    P.modo(errore="You've hit your weekly limit \u00b7 resets Mon 12:00am"); r = scrivi(); ok("limite detto solo a parole: ora capita", r["tipo"] == "limite" and "Riparte il " in r["errore"] or "Riparte alle" in r["errore"], r)
    P.modo(errore="You've hit your Opus limit"); r = scrivi(m="opus"); ok("limite di un modello solo", r["tipo"] == "limite" and "questo modello" in r["errore"], r)
    P.modo(errore="API Error: 529 overloaded", codice=529); P.entra(); r = scrivi(); ok("Anthropic in difficolta'", r["tipo"] == "carico", r)
    P.modo(errore="API Error: Can't reach the API server \u2014 check your internet or DNS (EAI_AGAIN)"); r = scrivi(); ok("senza rete, con le parole vere della 2.1.352: detto chiaro", r["tipo"] == "rete" and "internet" in r["errore"], r)
    # crediti extra: oltre il limite non rifiutano, fanno pagare
    P.modo(); P.entra(); P.stato("collegato"); m = len(P.visti("fine")); P.modo(evento={"status": "allowed", "isUsingOverage": True, "resetsAt": quando}, dopo=3); r = scrivi()
    ok("crediti extra in uso: fermato, lo dice, con l'ora", r["tipo"] == "limite" and "crediti extra" in r["errore"] and "Riparte" in r["errore"] and len(P.visti("fine")) == m, r)
    n = len(P.visti()); r = scrivi(); ok("crediti extra: fino alla ripresa non parte piu' niente", r["tipo"] == "limite" and "crediti extra" in r["errore"] and len(P.visti()) == n, r)
    P.spegni(); P.accendi(); P.stato("limite"); r = scrivi(); ok("crediti extra: anche dopo un riavvio", r["tipo"] == "limite" and len(P.visti()) == n, r)
    P.modo(); time.sleep(1.1); P.entra(); P.stato("collegato"); ok("crediti extra: rientrando si riparte", scrivi()["ok"])
    P.modo(fuga=1); x = time.time(); r = scrivi(); ok("un figlio scappato tiene aperta l'uscita: la risposta arriva lo stesso", r["ok"] and time.time() - x < 30, r)
    # mai a consumo
    n = len(P.visti("fine")); P.modo(fonte="ANTHROPIC_API_KEY", aspetta=3); r = scrivi(); ok("sta per usare una chiave a consumo: fermato prima", r["tipo"] == "accesso" and "a consumo" in r["errore"] and len(P.visti("fine")) == n, r)
    P.modo(metodo="api_key"); P.entra(); ok("conto a consumo: non e' un abbonamento", P.stato("altro") == "altro"); n = len(P.visti()); r = scrivi(); ok("conto a consumo: non parte", r["ok"] is False and len(P.visti()) == n, r)
    # due insieme
    P.modo(aspetta=1.5); P.entra(); P.stato("collegato"); n, m, rr = len(P.visti()), len(P.visti("fine")), []
    ff = [threading.Thread(target=lambda: rr.append(scrivi())) for _ in range(2)]; [f.start() for f in ff]; time.sleep(1); q = cli("prova", "claude-piano"); [f.join() for f in ff]
    a, b = P.visti()[n:], P.visti("fine")[m:]
    ok("due richieste insieme: tutte e due buone, una per volta", len(rr) == 2 and all(x["ok"] for x in rr) and len(a) == len(b) == 2 and a[1]["ora"] >= b[0]["ora"], rr)
    ok("prova intanto: aspetta o dice che e' occupato, mai a meta'", q["ok"] or q["tipo"] == "troppe", q)
    # chi chiede sparisce: ci si ferma
    P.modo(aspetta=60); n = len(P.visti()); p = subprocess.Popen([sys.executable, f"{os.environ['APP']}/ai.py", "scrivi"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL); p.stdin.write(json.dumps({"id": "claude-piano", "compito": "copione", "dati": D}).encode()); p.stdin.close()
    while len(P.visti()) == n:
        time.sleep(.1)
    pid = P.visti()[-1]["pid"]; (P.coda / "lavoro.json").unlink(); p.wait(20); time.sleep(.5); ok("richiesta tolta: Claude Code si ferma", not Path(f"/proc/{pid}").exists() or b"claude" not in Path(f"/proc/{pid}/cmdline").read_bytes())
    # lento
    P.spegni(); P.accendi(tempo=3); P.stato("collegato"); time.sleep(6); r = scrivi(); ok("lento: fermato, e lo dice", r["tipo"] == "rete" and "in tempo" in r["errore"], r)
    P.spegni(); P.modo(fuga="muto"); P.accendi(tempo=2); P.stato("collegato"); time.sleep(6); rr = []; f = threading.Thread(target=lambda: rr.append(scrivi())); f.start()
    try:
        P.p.wait(60)
    except subprocess.TimeoutExpired:
        pass
    ok("lavoro bloccato per davvero: il servente esce, cosi' Docker lo riaccende", P.p.poll() == 1, P.p.poll())
    P.modo(aspetta=60); P.accendi(); f.join(30); ok("... e chi aspettava lo sa", rr and rr[0]["tipo"] == "rete" and "interrotto" in rr[0]["errore"], rr); P.stato("collegato")
    # spento a meta' e spento del tutto
    P.spegni(); P.accendi(); time.sleep(1); n = len(P.visti()); rr = []; f = threading.Thread(target=lambda: rr.append(scrivi())); f.start()
    while len(P.visti()) == n:
        time.sleep(.1)
    P.spegni(signal.SIGKILL); P.modo(); P.accendi(); f.join(30); ok("riavvio a meta': interrotto, non rifatto", rr and rr[0]["ok"] is False and len(P.visti()) == n + 1, rr)
    P.spegni(); d = json.loads((P.coda / "stato.json").read_text()); (P.coda / "stato.json").write_text(json.dumps(d | {"ora": time.time() - 100})); r = scrivi()
    ok("contenitore spento: subito, col rimedio", cli("elenco")["piano"]["accesso"] == "spento" and r["tipo"] == "rete" and "spento" in r["errore"], r)
    for x in ("{rotto", "[1]", '{"ora": "x", "accesso": "collegato"}', json.dumps({"ora": time.time(), "accesso": "<b>"})):
        (P.coda / "stato.json").write_text(x); ok(f"stato storto {x[:12]}: come non collegato", (e := cli("elenco"))["ok"] and e["piano"] is None)
    # nessuna caduta sulla chiave a consumo, in nessuno dei casi di sopra
    ok("in tutto questo la chiave a consumo non e' mai partita", not [x for x in K.visti if x[1] == "POST"], [x[:3] for x in K.visti])
    r = scrivi(IDC); n = len(P.visti()); ok("e quella a consumo, fallendo, non passa al piano", r["ok"] is False and [x[0] for x in K.visti if x[1] == "POST"][:1] == ["claude"] and len(P.visti()) == n, r)
    # gettone mai in giro
    fuori = [str(f.relative_to(t)) for f in t.rglob("*") if f.is_file() and f.name not in (".credentials.json", "claude", "telegram.env") and any(y in f.read_bytes().decode("utf-8", "replace") for y in TRACCE)]
    ok("gettone, chiave e posta: in nessun file oltre a quello di Claude Code", not fuori, fuori)
    ok("ne' nelle uscite ne' nel registro del servente", not any(y in "".join(USCITE) + P.log.read_text() for y in TRACCE) and "lavoro finito" in P.log.read_text(), P.log.read_text()[-400:])
    ok("la coda non ha email ne' conto", not any("esempio" in f.read_text() for f in P.coda.iterdir()))
    # tolta mentre un lavoro la sta usando: la richiesta partita finisce, la seconda non parte
    r = metti("openai", "sk-proj-" + "FintaClaude" * 3, "In corso"); ID2 = r["collegamento"]["id"]; n = len(K.visti); rr = []
    f = threading.Thread(target=lambda: rr.append(cli("scrivi", dentro={"id": ID2, "compito": "copione", "dati": D | {"argomento": "LENTO ROTTO"}}))); f.start()
    while not any(x[0] == "openai" and x[1] == "POST" for x in K.visti[n:]) and f.is_alive():
        time.sleep(.05)
    x = cli("scollega", ID2)["ok"]; f.join(60); ok("chiave tolta con un lavoro in corso: una richiesta sola, e poi basta", x and rr and not rr[0]["ok"] and sum(y[0] == "openai" and y[1] == "POST" for y in K.visti[n:]) == 1 and "non c'è più" in rr[0]["errore"], rr)
    # togliere davvero
    f = t / "segreti_collegamenti/collegamenti.json"; prima = json.loads(f.read_text()); b = next(c["busta"] for c in prima["chiavi"] if c["id"] == IDC)
    ok("togli: riuscito", cli("scollega", IDC)["ok"])
    tutto = "".join(x.read_text("utf-8", "replace") for x in f.parent.rglob("*") if x.is_file())
    ok("togli: dal deposito sparisce davvero, busta compresa", b not in tutto and b[:40] not in tutto and "La mia a consumo" not in tutto and not any(c["id"] == IDC for c in json.loads(f.read_text())["chiavi"]))
    ok("togli: non si usa piu', e non torna", not scrivi(IDC)["ok"] and not cli("scollega", IDC)["ok"] and not any(v["id"] == IDC for v in cli("elenco")["collegamenti"]))
    ok("quella di .env e l'abbonamento non si tolgono da qui", not cli("scollega", next(v["id"] for v in cli("elenco")["collegamenti"] if v["origine"] == "file"))["ok"] and not cli("scollega", "claude-piano")["ok"])
    f.write_text(json.dumps(prima | {"chiavi": [c | {"ultime4": "abcd"} for c in prima["chiavi"]]})); ok("archivio di prima, con quattro lettere: se ne vedono tre", [v["ultime3"] for v in cli("elenco")["collegamenti"] if v["id"] == IDC] == ["bcd"])
    esito()


# ------------------------------------------------------------------ parte «pagina»
def pagina():
    t = K.casa(); os.environ.update({"COLLEGAMENTI": str(t / "segreti_collegamenti"), "SEGRETI": str(t / "segreti")})
    s = K.Sito(t)
    import chiavi, comune
    pub, coda, esiti = chiavi.pubblica(), t / "coda/richieste/ai", t / "coda/esiti"
    p0 = {"richieste": 3, "token_entrata": 1200, "token_uscita": 3400, "spesa": 0, "errori": 0, "stimate": 0, "senza_prezzo": 0, "secondi": 60, "tetto": None, "resta": None}
    conto = lambda i, tipo: {"id": i, "nome": "x", "tipo": tipo, "guasta": None, "ultimo_uso": time.time(), "ultimo_errore": None, "esaurita": False, "azzeramento": None, "oggi": dict(p0), "mese": dict(p0)}
    voce = lambda i, s_, tipo, nome, **k: {"id": i, "servizio": s_, "nome": nome, "tipo": tipo, "ultime3": "222", "tetto_giorno": .5, "tetto_mese": 5, "origine": "pagina", "predefinita": False, "modificabile": True} | k
    A, F = "a" * 8, "f" * 8
    VV = [voce(A, "claude", "pagamento", "Consumo"), voce(F, "gemini", "gratuita", "Da file", ultime3="777", origine="file", modificabile=False), voce("c" * 8, "telegram", "gratuita", "Bot", origine="file", modificabile=False)]
    PP = voce("claude-piano", "claude_piano", "abbonamento", "Piano Claude", ultime3="", tetto_giorno=None, tetto_mese=None, origine="ambiente", modificabile=False)
    tot = {p: {"richieste": 3, "voce": 0, "spesa": 0} for p in ("oggi", "mese")}

    def quadro(piano, vv=None):
        vv = VV + ([PP] if piano and piano["accesso"] != "no" else []) if vv is None else vv
        comune.scrivi_json(esiti / "collegamenti.json", {"ora": time.time(), "pubblica": pub, "collegamenti": vv, "piano": piano, "guasto": None, "modelli": {"claude-piano": [{"id": "haiku", "entrata": None, "uscita": None, "consigliato": True}, {"id": "sonnet", "entrata": None, "uscita": None, "consigliato": False}]},
                           "conti": {"chiavi": [conto(v["id"], v["tipo"]) for v in vv], "prezzi_letti": "28/12/2026", "scollegate": tot, "totale": tot, "massimi": {"giorno": 5, "mese": 20}}, "canale": "@finto"})
    stato = lambda a, r=None: {"accesso": a, "riprende": r, "piano": "pro", "extra": False}
    quadro(None); b, g, _ = s.entra()
    leggi = lambda via: (s.libera(), s.chiedi(via, b=b))[1]
    servizi = lambda x: dict(re.findall(r'<a href="/collegamenti/nuovo/(\w+)">(.*?)(?=<li><a href="/collegamenti/nuovo/|</main>)', x, re.S))
    x = leggi("/collegamenti/nuovo")[2]; z = servizi(x)
    ok("due voci distinte", "<b>Claude, a consumo</b>" in z["claude"] and "<b>Claude, abbonamento</b>" in z["claude_piano"] and x.index("nuovo/claude\"") < x.index("nuovo/claude_piano"))
    ok("sotto il servizio: nome, tipo, ultime tre, Togli", all(y in z["claude"] for y in ("<b>Consumo</b>", "A pagamento", "finisce con <b>...222</b>", 'value="togli"', ">Togli</button>", A)), z["claude"])
    ok("quella di .env: niente Togli, e si dice dov'e'", "...777" in z["gemini"] and "file .env" in z["gemini"] and "/aiuto#env" in z["gemini"] and "togli\"" not in z["gemini"] and "telegram.env" in z["telegram"] and "togli\"" not in z["telegram"])
    ok("la spunta di Claude a consumo non finisce sull'abbonamento", 'class="gia"' in z["claude"] and "gia" not in re.sub("Già|già", "", z["claude_piano"]).split("<li>")[0])
    quadro(None, VV + [voce("9" * 8, "pixabay", "gratuita", "Foto", ultime3="c0d")]); z = servizi(leggi("/collegamenti/nuovo")[2]); x = leggi("/collegamenti")[2]; x = x[x.index('id="immagini"'):]
    ok("chiave di immagini: ultime tre e Togli, sotto il servizio e nell'elenco", all("...c0d" in y and 'value="togli"' in y and "9" * 8 in y for y in (z["pixabay"], x)) and "c0d" not in z["coverr"] + z["pexels"], z["pixabay"])
    quadro(None)
    x = leggi("/collegamenti")[2]; ok("Togli anche nell'elenco Collegamenti, solo dove si puo'", x.count('value="togli"') == 1 and "...222" in x and "Sta nel file .env" in x, x[-1500:])
    for i, (a, r, spunta, frase) in enumerate((("no", None, None, "Non collegato"), ("collegato", None, "gia", "Collegato"), ("scaduto", None, "gia rotta", "Accesso scaduto"), ("limite", int(time.time()) + 90000, "gia rotta", "Limite del piano raggiunto, riparte il"),
                                               ("limite", None, "gia rotta", "Quando riparte non è stato detto"), ("spento", None, "gia rotta", "Collegato, ma spento"), ("altro", None, "gia rotta", "Non è un abbonamento"), ("guasto", None, "gia rotta", "Non risponde"))):
        quadro(stato(a, r)); x, y = servizi(leggi("/collegamenti/nuovo")[2])["claude_piano"], leggi("/collegamenti/nuovo/claude_piano")
        m = re.search(r'<em class="(gia[^"]*)">([^<]*)', x)
        ok(f"{a}{i}: segno e parole", (m and m[1]) == spunta and y[0] == 200 and frase in y[2] and K.testate(y[1]), (m and m.groups(), y[2][-1500:]))
        ok(f"{a}{i}: «Prova» solo se c'e' un accesso", ('value="prova"' in y[2]) is (a != "no"))
        ok(f"{a}{i}: nessun campo dove incollare qualcosa", not re.search(r'<(?:textarea|select)|<input(?![^>]*type="hidden")', y[2].split("<main")[1]) and "avvia.ps1 claude" in y[2] and "avvia.sh claude" in y[2] and "stessi limiti di Claude Code" in y[2])
        if a in ("no", "collegato", "limite"):
            z = leggi("/scrivi")[2]; ok(f"{a}{i}: in Scrivi", ("Piano Claude (abbonamento" in z) is (a != "no") and 'value="claude-piano haiku" selected' not in z and ("stessi limiti di Claude Code" in z) is (a != "no") and ("limite del piano raggiunto" in z) is (a == "limite"))
    ok("indirizzo per incollare un accesso: non esiste", leggi("/collegamenti/nuovo/claude_piano/chiave")[0] == 404)
    quadro(stato("collegato"))
    x = leggi("/collegamenti/claude-piano")[2]; m = x.split("<main")[1].split("<h2>Modelli")[0]
    ok("scheda dell'abbonamento: richieste e token, niente dollari, la nota", x.startswith("<!") and "3.400" in m and "$" not in m and "Spesa" not in m and "stessi limiti di Claude Code" in m and "crediti d&#x27;uso extra" in m or "crediti d'uso extra" in m, m[-1800:])
    ok("scheda: niente Togli, niente impostazioni, i passi dal PC", 'value="togli"' not in x and "Impostazioni</h2>" not in x and "/collegamenti/nuovo/claude_piano" in x and "compreso nel piano" in x)
    r = leggi("/collegamenti")[2]; r = r[r.index("/collegamenti/claude-piano"):]; ok("elenco: compresi nel piano", "4.600 token: compresi nel piano" in r.split("</li>")[0] and "$" not in r.split("</li>")[0], r[:700])
    x = leggi("/numeri")[2]; r = x[x.index("/collegamenti/claude-piano"):].split("</tr>")[0]; ok("Numeri: nel piano, senza dollari", "nel piano" in r and "limiti del piano" in r and "$" not in r, r)
    # un accesso incollato per sbaglio fra le chiavi
    def batti():
        while True:
            comune.scrivi_json(esiti / "battito.json", {"ora": time.time(), "montaggio": True}); time.sleep(.5)
    threading.Thread(target=batti, daemon=True).start(); time.sleep(.3)
    quante = lambda: list(coda.glob("*.json")) if coda.exists() else []
    for tipo in ("oat01", "ort01"):
        s.libera(); r = s.chiedi("/collegamenti/aggiungi", {"gettone": g, "servizio": "claude", "nome": "X", "tetto_giorno": ".5", "tetto_mese": "5", "sicuro": "si", "chiave": GETTONE.replace("oat01", tipo), "codice": codice()}, b=b)
        ok(f"accesso incollato fra le chiavi ({tipo}): rifiutato, mai in fila, mai riscritto", r[0] == 409 and "abbonamento" in r[2] and "GettoneFinto" not in r[2] and not quante())
    fai = lambda cosa, chi, **k: (s.libera(), s.chiedi("/collegamenti/azione", {"gettone": g, "chi": chi, "cosa": cosa} | k, b=b))[1]
    r = fai("togli", A); ok("Togli: prima chiede conferma, con le ultime tre", r[0] == 200 and "Togliere questa chiave?" in r[2] and "...222" in r[2] and not quante())
    ok("Togli: senza codice no", fai("togli_davvero", A)[0] == 403 and not quante())
    ok("Togli su .env, sul bot del file e sull'abbonamento: no", all(fai(c, i, codice=codice())[0] == 404 for c in ("togli", "togli_davvero") for i in (F, "c" * 8, "claude-piano")) and not quante())
    ok("Togli senza gettone: no", s.chiedi("/collegamenti/azione", {"chi": A, "cosa": "togli_davvero", "codice": codice()}, b=b)[0] == 403 and not quante())
    r = fai("togli_davvero", A, codice=codice()); d = json.loads(quante()[0].read_text()) if quante() else {}; ok("Togli col codice: parte", r[0] == 303 and d.get("azione") == "scollega" and d.get("chi") == A); [x.unlink() for x in quante()]
    r = fai("prova", "claude-piano"); ok("Prova dell'abbonamento: parte", r[0] == 303 and json.loads(quante()[0].read_text())["chi"] == "claude-piano")
    quadro(None, vv=[{k: x for k, x in VV[0].items() if k != "ultime3"} | {"ultime4": "o222"}]); r = leggi("/collegamenti"); ok("elenco scritto dalla versione di prima: si legge, senza quattro lettere", r[0] == 200 and "o222" not in r[2])
    esito()


# ------------------------------------------------------------------ parte «occhi»
def servi():
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    K.servizi(); a = os.environ | K.amb(t) | {"CLAUDE_CODA": f"{t}/coda/claude"}; P = Piano(t); P.modo(metodo="none"); P.accendi()
    for x in ("operaio", "montatore"):
        subprocess.Popen([sys.executable, f"/pannello/{x}.py"], env=a | {"ERRORI_LOG": f"{t}/coda/{x}.log"})
    subprocess.run([sys.executable, "/pannello/web.py"], env={k: v for k, v in a.items() if k not in ("COLLEGAMENTI", "SEGRETI", "GEMINI_API_KEY", "CLAUDE_CODA")})


def occhi():
    from playwright.sync_api import sync_playwright
    t, w, casa_, guai = Path("/dati"), 360, "http://localhost:8000", []
    K.casa(t, totp=None, senza_codice=True); P = Piano(t); P.modo(metodo="none"); (t / "pronto").touch()
    foto = Path("/foto") if Path("/foto").is_dir() else None
    with sync_playwright() as pw:
        br = pw.chromium.launch(); cx = br.new_context(viewport={"width": w, "height": 740}, has_touch=True, extra_http_headers={"cf-connecting-ip": "192.0.2.9"}); pg = cx.new_page(); pg.set_default_timeout(25000); parla(pg)
        pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e))); pg.on("request", lambda r: None if r.url.startswith(casa_) else guai.append("fuori: " + r.url))

        def vedi(nome):
            pg.wait_for_load_state("load"); largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{nome}: niente fuori dallo schermo ({largo})", largo <= w)
            corti = pg.evaluate("[...document.querySelectorAll('button,.bottone,select')].filter(b=>b.offsetParent&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,80))"); ok(f"{nome}: tutto da dito", not corti, corti)
            foto and pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)

        def finche(via, testo, tempo=60):
            fine = time.time() + tempo
            while time.time() < fine:
                pg.goto(casa_ + via)
                if testo in pg.inner_text("main"):
                    return True
                time.sleep(1)
            return False
        for _ in range(80):
            try:
                pg.goto(casa_ + "/"); break
            except Exception:
                time.sleep(.25)
        guai.clear(); pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.click("button"); pg.wait_for_selector("header")
        ok("operaio pronto, con la chiave di .env", finche("/collegamenti", "finisce con ...tis"))
        for servizio, chiave in (("claude", CONSUMO), ("openai", K.CH["openai"])):
            pg.goto(casa_ + f"/collegamenti/nuovo/{servizio}/chiave"); pg.fill("[name=chiave]", chiave); pg.fill("[name=nome]", f"Mia {servizio}"); pg.fill("[name=password]", PAROLA); pg.click("button:text('Collega')"); pg.wait_for_selector("h1:text('Collegata')")
        ok("abbonamento non collegato", finche("/collegamenti/nuovo/claude_piano", "Non collegato")); vedi("abbonamento_no")
        P.modo(); P.entra(); ok("collegato dal PC: la pagina se ne accorge", finche("/collegamenti/nuovo/claude_piano", "Pronto a scrivere")); vedi("abbonamento_si")
        pg.goto(casa_ + "/collegamenti/nuovo"); vedi("servizi"); pg.goto(casa_ + "/collegamenti"); vedi("collegamenti")
        pg.goto(casa_ + "/collegamenti/nuovo/claude_piano"); pg.click("button:text('Prova')"); pg.wait_for_selector("h1:text('Collegato')"); vedi("prova")
        pg.goto(casa_ + "/scrivi"); pg.fill("[name=argomento]", "Perche' il cielo e' blu"); pg.select_option("[name=chi]", "claude-piano haiku"); vedi("scrivi")
        pg.click("button:text('Scrivi il copione')"); pg.wait_for_selector("[data-foglio]"); ok("scritto col piano", "cielo" in pg.input_value("[name=titolo]")); vedi("foglio")
        pg.goto(casa_ + "/collegamenti/claude-piano"); vedi("scheda_piano"); pg.goto(casa_ + "/numeri"); vedi("numeri")
        P.modo(errore="You've hit your session limit \u00b7 resets 3:45pm", evento={"status": "rejected", "resetsAt": int(time.time()) + 7200}); pg.goto(casa_ + "/scrivi"); pg.fill("[name=argomento]", "Altro"); pg.select_option("[name=chi]", "claude-piano sonnet"); pg.click("button:text('Scrivi il copione')")
        pg.wait_for_selector("text=Limite del piano Claude raggiunto"); vedi("limite_scrivi"); ok("limite: in vista fra i servizi", finche("/collegamenti/nuovo/claude_piano", "Limite del piano raggiunto, riparte")); vedi("abbonamento_limite")
        P.modo(scade="2020-01-01T00:00:00Z"); P.entra(); ok("scaduto: in vista", finche("/collegamenti/nuovo", "Accesso scaduto")); vedi("servizi_scaduto")
        pg.locator(".chiavette li:has-text('Mia openai') button").click(); vedi("togli"); pg.fill("[name=password]", PAROLA); pg.click("button:text('Sì, togli')"); pg.wait_for_selector("h1:text('Chiave tolta')"); vedi("tolta")
        pg.goto(casa_ + "/collegamenti/nuovo"); ok("tolta: sparita dalla pagina, l'altra resta", "Mia openai" not in pg.inner_text("main") and "Mia claude" in pg.inner_text("main"))
        ok("tolta: sparita dal deposito", "Mia openai" not in (t / "segreti_collegamenti/collegamenti.json").read_text())
        br.close()
    ok("console pulita, niente richieste esterne", not guai, guai[:4])
    fuori_ = [str(f.relative_to(t)) for f in t.rglob("*") if f.is_file() and f.name not in (".credentials.json", "claude", "telegram.env") and any(y in f.read_bytes().decode("utf-8", "replace") for y in TRACCE)]
    ok("gettone e chiave: in nessun registro, esito o pagina salvata", not fuori_, fuori_)
    esito()


# ------------------------------------------------------------------ dal PC
def fuori():
    tmp, sigla, tot = Path(tempfile.mkdtemp(prefix="claude_prova")), f"claude_prova_{os.getpid()}", [0, 0]
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777,exec", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp"]
    for x in ("pannello", "tests", "app", "claude"):
        chiuso += ["-v", f"{QUI.parent / x}:/{x}:ro"]
    parte = lambda nome, img, *altro: subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", img, "/tests/collaudo_claude.py", nome], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    parti = os.environ.get("PARTI", "motore pagina occhi").split()
    try:
        for x in parti:
            if x == "occhi":
                parte("servi", PAGINA, "--network", "none", "-v", f"{tmp}:/dati")
                for _ in range(100):
                    if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_servi"], capture_output=True, text=True).stdout.strip() == "true":
                        break
                    time.sleep(.2)
                p = parte(x, STUDIO, "--network", f"container:{sigla}_servi", "-v", f"{tmp}:/dati", *(["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []))
            else:
                p = parte(x, PAGINA if x == "pagina" else STUDIO, "--network", "none")
            o = p.communicate(timeout=400)[0]; u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{x}: {u[0] if u else 'NON FINITO'}")
            if p.returncode or not u:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-6000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
    finally:
        for x in (*parti, "servi"):
            subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{tot[0]}/{tot[1]} verdi"); sys.exit(tot[0] != tot[1])


if __name__ == "__main__":
    try:
        {"motore": motore, "pagina": pagina, "servi": servi, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
    except Exception:
        import traceback
        traceback.print_exc(); sys.exit(1)
