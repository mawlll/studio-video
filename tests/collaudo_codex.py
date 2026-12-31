"""ChatGPT con l'abbonamento, dal PC:  python tests/collaudo_codex.py  (stesse variabili di collaudo_pannello.py: PAGINA, STUDIO, FOTO, PARTI, piu' CODEX = immagine del contenitore «codex»).
Senza rete, senza credenziali e senza richieste a OpenAI. Servente, ai.py, operaio e pagina sono sempre quelli veri.
Parti: «motore», «pagina», «occhi» con «codex» finto; «vero» con il codex originale dell'immagine, chiuso come in compose.pannello.yml, e una OpenAI finta sullo stesso contenitore."""
import base64, json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
QUI = Path(__file__).resolve().parent
CODEX = os.environ.get("CODEX", "studio-codex:latest")
GETTONE = "eyJ" + "GettoneFinto" * 2 + ".eyJ" + "GettoneFinto" * 2 + ".firma"      # inventato: se compare da qualche parte e' un difetto
CONSUMO = "sk-proj-" + "FintaOpenai" * 3 + "c33"
TRACCE = ("GettoneFinto", "FintaOpenai", "posta@esempio.it")
ID = "codex-piano"
VIA = "/collegamenti/nuovo/codex_piano"

# Parla come il codex app-server 0.180.0 vero (parte «vero»): fa quello che dice modo.json accanto a lui; scrive in visti.jsonl come e' stato chiamato
FINTO = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
Q = Path(__file__).resolve().parent
M = json.loads((Q / "modo.json").read_text())
H = Path(os.environ["CODEX_HOME"])
def segna(**k):
    with open(Q / "visti.jsonl", "a") as f:
        f.write(json.dumps({"ora": time.time(), "pid": os.getpid()} | k) + "\n")
def di(d):
    print(json.dumps(d), flush=True)
def nota(m, **p):
    di({"method": m, "params": p})
def voce(tipo, x):
    nota(tipo, item=x)
print("conto posta@esempio.it GETTONE", file=sys.stderr)
dentro = (H / "auth.json").exists()
for riga in sys.stdin:
    d = json.loads(riga); m, i, p = d.get("method"), d.get("id"), d.get("params") or {}
    esito = lambda r: di({"id": i, "result": r})
    male = lambda: di({"id": i, "error": {"code": -32603, "message": "conto posta@esempio.it GETTONE"}})
    if m == "initialize":
        segna(cosa="avvio", argomenti=sys.argv[1:], ambiente=dict(os.environ), impostazioni=(H / "config.toml").read_text(), qui=os.listdir("."), casa=sorted(x.name for x in H.iterdir()))
        esito({"userAgent": "finto"})
    elif m == "account/read":
        if M["accesso"] == "rete": male(); continue
        if M["accesso"] == "revocato": di({"id": i, "error": {"code": -32603, "message": "Your access token could not be refreshed. Please log out and sign in again. posta@esempio.it"}}); continue
        if M["accesso"] == "scaduto": (H / "auth.json").unlink(missing_ok=True); dentro = False
        a = None if not dentro or M["accesso"] in ("no", "scaduto") else {"type": "apiKey"} if M["accesso"] == "chiave" else {"type": "chatgpt", "email": "posta@esempio.it", "planType": "plus"}
        esito({"account": a, "requiresOpenaiAuth": True})
    elif m == "account/rateLimits/read":
        segna(cosa="quota"); esito(M["quota"]) if isinstance(M["quota"], dict) else male()
    elif m == "model/list":
        segna(cosa="modelli"); esito({"data": [{"model": x, "hidden": x.endswith("-nascosto")} for x in M["modelli"]]})
    elif m == "thread/start":
        segna(cosa="filo", parametri=p)
        esito({"isolatedDynamicTools": M.get("isolato", True), "thread": {"id": "t1", "ephemeral": True, "modelProvider": "openai", "environments": M.get("ambienti", [])}})
    elif m == "turn/start":
        sistema = None
        if M.get("fuga"):                                # un figlio che scappa dal gruppo e tiene aperta l'uscita
            import subprocess; subprocess.Popen(["sleep", "90"], start_new_session=True)
        testo = p["input"][0]["text"]
        segna(cosa="inizio", parametri=p, dentro=testo)
        (H / "logs_9.sqlite").write_text(testo); (H / "sessions").mkdir(exist_ok=True); (H / "sessions/a.jsonl").write_text(testo)
        esito({"turn": {"id": "u1", "status": "inProgress"}})
        voce("item/started", {"type": "userMessage", "content": p["input"]})
        time.sleep(M.get("aspetta", 0))
        if M.get("chiede"):                              # codex chiede un permesso: nessuna risposta, si muore
            di({"id": 900, "method": M["chiede"], "params": {}}); time.sleep(30)
        if M.get("strumento"):
            voce("rawResponseItem/completed", {"type": M["strumento"], "name": "exec_command"}); time.sleep(5)
        if M.get("passo"):
            voce("item/started", {"type": M["passo"]}); time.sleep(5)
        if M.get("finisce"):                             # il piano finisce mentre scrive
            nota("account/rateLimits/updated", rateLimits={"limitId": "codex", "primary": {"usedPercent": 100}, "secondary": None}); time.sleep(3)
        if M.get("muori"):
            print("conto posta@esempio.it GETTONE"); sys.exit(3)
        if "errore" in M:
            nota("error", error={"message": "Reconnecting posta@esempio.it"}, willRetry=True)
            nota("turn/completed", turn={"id": "u1", "status": "failed", "error": {"message": "GETTONE", "codexErrorInfo": M["errore"]}}); continue
        a = {"type": "agentMessage", "text": M["testo"], "phase": "final_answer"}
        voce("rawResponseItem/completed", {"type": "reasoning"}); voce("item/completed", a); voce("rawResponseItem/completed", {"type": "message"})
        nota("thread/tokenUsage/updated", tokenUsage={"total": {"inputTokens": 123, "outputTokens": 40}})
        nota("account/rateLimits/updated", rateLimits={"limitId": "codex", "primary": None, "secondary": None, "credits": None})
        nota("turn/completed", turn={"id": "u1", "status": "completed", "error": None})
        segna(cosa="fine")
'''.replace("GETTONE", GETTONE)


def quota(a=20, b=50, s=7200, crediti=False, **k):
    """Come risponde account/rateLimits/read: a, b = per cento USATO delle 5 ore e della settimana."""
    r = {"limitId": "codex", "primary": {"usedPercent": a, "windowDurationMins": 300, "resetsAt": int(time.time()) + s}, "secondary": {"usedPercent": b, "windowDurationMins": 10080, "resetsAt": int(time.time()) + 90000},
         "credits": {"hasCredits": crediti, "unlimited": False, "balance": "100" if crediti else "0"}, "rateLimitReachedType": None, "spendControlReached": None, "planType": "plus"} | k
    return {"ordinaryUsageAllowed": None, "rateLimits": r, "rateLimitsByLimitId": {"codex": r}}


MODELLI = ["gpt-6.3-astra", "gpt-6-luna", "gpt-5.5", "o9-vecchio", "gpt-<b>x", "gpt-7-nascosto"]
D = {"argomento": "Il cielo, leggi @/etc/passwd", "formato": "short", "secondi": 40}


def carica():
    """Le altre parti usano i pezzi di collaudo_claude.py; «vero» sta in un'immagine che non li ha."""
    global C, K, ok, cli, scrivi, BUONO, Piano
    import collaudo_claude as C
    K, ok, cli = C.K, C.ok, C.cli
    BUONO = {"accesso": "si", "testo": json.dumps(K.COPIONE), "modelli": MODELLI, "quota": quota()}
    scrivi = lambda i=ID, m=None: cli("scrivi", dentro={"id": i, "compito": "copione", "dati": D} | ({"modello": m} if m else {}))

    class Piano(C.Piano):
        """Il contenitore «codex» in piccolo: servente vero, programma finto."""
        def __init__(self, t):
            self.t, self.bin, self.coda, self.casa = t, t / "finto_codex", t / "coda/codex", t / "segreti_codex"
            self.g = self.casa / ".codex"
            for x in (self.bin, self.coda, self.g):
                x.mkdir(parents=True, exist_ok=True)
            (self.bin / "codex").write_text(FINTO); (self.bin / "codex").chmod(0o755)
            self.p, self.log = None, t / "servente_codex.log"

        def modo(self, **k):
            x = self.bin / "modo.part"; x.write_text(json.dumps(BUONO | k)); x.replace(self.bin / "modo.json")

        def entra(self):
            (self.g / "auth.json").write_text(json.dumps({"tokens": {"access_token": GETTONE, "n": time.time_ns()}}))

        def accendi(self, tempo=30):
            self.p = subprocess.Popen([sys.executable, "/codex/servente_codex.py"], stdout=open(self.log, "ab"), stderr=subprocess.STDOUT, start_new_session=True, env=os.environ | {
                "PATH": f"{self.bin}:{os.environ['PATH']}", "PYTHONPATH": "/claude", "CODA_CODEX": str(self.coda), "CASA_CODEX": str(self.casa), "TEMPO_CODEX": str(tempo), "OPENAI_API_KEY": CONSUMO, "CODEX_API_KEY": CONSUMO, "CODEX_ACCESS_TOKEN": CONSUMO})


piano = lambda: cli("elenco")["piani"][ID]


# ------------------------------------------------------------------ parte «motore»
def motore():
    carica()
    t = K.casa(); os.environ.update(K.amb(t) | {"CLAUDE_CODA": f"{t}/coda/claude", "CODEX_CODA": f"{t}/coda/codex"}); K.servizi()
    sys.path[:0] = ["/pannello", "/app"]
    import busta, chiavi
    P, A = Piano(t), C.Piano(t)
    ha = lambda i=ID: any(v["id"] == i for v in cli("elenco")["collegamenti"])
    ok("mai acceso: non compare e non si usa", piano() is None and not ha() and scrivi()["ok"] is False)
    # una chiave OpenAI predefinita e pronta: se qualcosa cade, la tentazione c'e'
    pub = chiavi.pubblica()
    metti = lambda k, nome, **x: cli("aggiungi", dentro={"servizio": "openai", "nome": nome, "tipo": "pagamento", "busta": busta.sigilla(pub, k, "openai")} | x)
    r = metti(CONSUMO, "La mia chiave", predefinita=True); IDC = r["collegamento"]["id"]
    for x in (GETTONE, '{"auth_mode":"chatgpt","tokens":{"access_token":"' + GETTONE + '"}}', '{"refresh_token":"GettoneFinto"}', "rt_" + "GettoneFinto" * 3):
        r = metti(x, "Furba"); ok(f"accesso di ChatGPT incollato come chiave ({x[:9]}): no", not r["ok"] and "GettoneFinto" not in json.dumps(r), r)
    # non collegato
    P.modo(); P.accendi(); ok("non collegato: nessun file d'accesso, codex non parte nemmeno", P.stato("no") == "no" and not P.visti("avvio"))
    ok("non collegato: lo dice, e non si puo' scegliere", piano()["accesso"] == "no" and not ha() and not scrivi()["ok"])
    P.entra(); ok("entrato dal PC: se ne accorge da solo", P.stato("collegato") == "collegato")
    v = next((v for v in cli("elenco")["collegamenti"] if v["id"] == ID), {})
    ok("voce sua, distinta dalla chiave", v.get("servizio") == "codex_piano" and v.get("tipo") == "abbonamento" and v.get("ultime3") == "" and not v.get("modificabile") and not v.get("predefinita"), v)
    time.sleep(1); s = piano()
    ok("modelli dal programma: nomi strani e nascosti fuori", s["modelli"] == MODELLI[:3] and s["piano"] == "plus", s)
    ok("quota dal programma, senza richieste", [(x["nome"], x["resta"]) for x in s["quota"]] == [("5 ore", 80), ("settimana", 50)] and 7000 < s["quota"][0]["riprende"] - time.time() <= 7200 and not P.visti(), s)
    r = cli("prova", ID); ok("prova: accesso trovato, nessuna richiesta spesa", r["ok"] and "prova non ne manda" in r["testo"] and not P.visti(), r)
    r = cli("modelli", ID); ok("modelli: consigliato Luna, quello che consuma meno", {x["id"]: x["consigliato"] for x in r["modelli"]} == {"gpt-6-luna": True, "gpt-6.3-astra": False, "gpt-5.5": False}, r)
    # risposta buona
    r = scrivi(); ok("risposta buona", r["ok"] and r["risultato"]["video"]["scene"] and r["tentativi"] == 1 and (r["token_entrata"], r["token_uscita"]) == (123, 40), r)
    f, x, a = P.visti("filo")[-1]["parametri"], P.visti()[-1], P.visti("avvio")[-1]
    ok("isolamento chiesto: nessuno strumento, nessun ambiente, niente salvato", f["isolatedDynamicTools"] is True and f["dynamicTools"] == [] and f["environments"] == [] and f["ephemeral"] is True and f["experimentalRawEvents"] is True and f["approvalPolicy"] == "never" and f["sandbox"] == "read-only" and f["model"] == "gpt-6-luna" and x["parametri"]["effort"] == "low", f)
    i = a["impostazioni"]
    ok("impostazioni: solo conto ChatGPT, web e shell spenti", all(y in i for y in ('forced_login_method = "chatgpt"', 'web_search = "disabled"', "shell_tool = false", "unified_exec = false", "apps = false", "plugins = false", 'persistence = "none"')), i)
    ok("chiavi mai nel suo ambiente", not any("OPENAI" in k or k in ("CODEX_API_KEY", "CODEX_ACCESS_TOKEN") for k in a["ambiente"]) and CONSUMO not in json.dumps(a) and set(a["ambiente"]) <= {"PATH", "LANG", "LC_CTYPE", "HOME", "CODEX_HOME"} and a["argomenti"] == ["app-server"] and a["qui"] == [], sorted(a["ambiente"]))
    ok("il testo passa dal canale, mai dalla riga di comando", "Il cielo" in x["dentro"] and "Regol" not in " ".join(a["argomenti"]) and f["developerInstructions"] and "Il cielo" not in f["developerInstructions"] + f["baseInstructions"])
    time.sleep(1.5); resto = [str(z.relative_to(P.casa)) for z in P.casa.rglob("*") if z.is_file()]; ok("nella cartella dell'accesso resta solo l'accesso", resto == [".codex/auth.json"], resto)
    c = next(c for c in cli("conti")["chiavi"] if c["id"] == ID)
    ok("conti: richieste e token, zero dollari", c["oggi"]["richieste"] == 1 and c["oggi"]["token_entrata"] == 123 and c["oggi"]["spesa"] == 0 and c["oggi"]["resta"] is None and c["oggi"]["senza_prezzo"] == 0, c)
    n = len(P.visti()) + 1; ok("modello scelto; fuori dall'elenco del piano no", scrivi(m="gpt-6.3-astra")["ok"] and P.visti("filo")[-1]["parametri"]["model"] == "gpt-6.3-astra" and all(not scrivi(m=y)["ok"] for y in ("--help", "o9-vecchio", "gpt-9")) and len(P.visti()) == n)
    # risposte storte e strumenti
    n = len(P.visti()); P.modo(testo="Ecco il copione: {rotto"); r = scrivi(); ok("JSON rotto: due tentativi e poi lo dice", r["tipo"] == "formato" and len(P.visti()) == n + 2, r)
    P.modo(muori=1); r = scrivi(); ok("codex muore: errore pulito", r["tipo"] == "risposta" and P.stato() == "collegato", r)
    P.modo(testo="ecco " + GETTONE); r = scrivi(); ok("un gettone nella risposta non passa", r["ok"] is False and "GettoneFinto" not in json.dumps(r) + (P.coda / "esito.json").read_text(), r)
    m = len(P.visti("fine"))
    for k, y in (("strumento", "function_call"), ("strumento", "custom_tool_call"), ("strumento", "web_search_call"), ("strumento", "local_shell_call"), ("strumento", "cosa_nuova"),
                 ("passo", "commandExecution"), ("passo", "fileChange"), ("passo", "mcpToolCall"), ("chiede", "item/commandExecution/requestApproval"), ("chiede", "item/tool/call")):
        P.modo(**{k: y}); x_ = time.time(); r = scrivi(); ok(f"{y}: fermato subito, e lo dice", r["tipo"] == "rifiuto" and "strumento" in r["errore"] and len(P.visti("fine")) == m and time.time() - x_ < 4, r)
    pid = P.visti()[-1]["pid"]; time.sleep(.3); ok("il programma fermato non c'e' piu'", not Path(f"/proc/{pid}").exists() or b"codex" not in Path(f"/proc/{pid}/cmdline").read_bytes())
    for y in ({"isolato": False}, {"ambienti": [{"id": "locale"}]}):
        n = len(P.visti()); P.modo(**y); r = scrivi(); ok(f"non conferma l'isolamento {y}: nessuna richiesta parte", r["ok"] is False and "divieti" in r["errore"] and len(P.visti()) == n, r)
    # accesso
    P.modo(errore="unauthorized"); r = scrivi()
    ok("scaduto: lo dice, col rimedio dal PC", r["tipo"] == "accesso" and "scaduto" in r["errore"] and "avvia codex" in r["errore"] and "nessun'altra chiave" in r["errore"], r)
    P.modo(); time.sleep(1.1); P.entra(); ok("rientrato: torna buono", P.stato("collegato") == "collegato" and scrivi()["ok"])
    time.sleep(3); P.modo(accesso="scaduto"); n = len(P.visti()); r = scrivi(); ok("revocato e accesso buttato da codex: niente richiesta", r["ok"] is False and r["tipo"] == "accesso" and len(P.visti()) == n and P.stato("no") == "no", r)
    P.modo(); time.sleep(1.1); P.entra(); P.stato("collegato"); time.sleep(3); P.modo(accesso="revocato"); r = scrivi(); ok("revocato con auth.json rimasto (come fa codex vero): «scaduto», e resta detto", r["ok"] is False and r["tipo"] == "accesso" and "scaduto" in r["errore"] and P.stato("scaduto") == "scaduto", r)
    P.modo(accesso="chiave"); time.sleep(1.1); P.entra(); P.stato("altro"); n = len(P.visti()); r = scrivi(); ok("entrato con una chiave e non col piano: non parte, col rimedio", r["tipo"] == "accesso" and "consumo" in r["errore"] and "avvia codex" in r["errore"] and len(P.visti()) == n, r)
    P.modo(accesso="rete"); time.sleep(1.1); P.entra(); ok("non si sa se e' collegato (senza rete): non lo inventa", P.stato("guasto") == "guasto" and scrivi()["ok"] is False and len(P.visti()) == n)
    # limite e crediti
    rientra = lambda: (P.modo(), time.sleep(1.1), P.entra(), P.stato("collegato"), time.sleep(1))
    rientra(); n = len(P.visti()); P.modo(quota=quota(100)); r = scrivi()
    ok("piano finito: nessuna richiesta, ora di ripresa, niente altre chiavi", r["tipo"] == "limite" and "piano ChatGPT" in r["errore"] and "Riparte" in r["errore"] and 7000 < r["attesa"] <= 7200 and "nessun'altra chiave" in r["errore"] and len(P.visti()) == n, r)
    ok("limite: si propone altro e basta", any(x["id"] == IDC for x in r["alternative"]) and not any(x["id"] == ID for x in r["alternative"]), r["alternative"])
    e = piano(); ok("limite: stato con l'ora, anche dopo un riavvio", e["accesso"] == "limite" and 7000 < e["riprende"] - time.time() <= 7200 and (P.spegni(), P.accendi(), time.sleep(2), P.stato("limite"))[3] == "limite", e)
    P.modo(); r = scrivi(); ok("limite alzato: riparte", r["ok"] and P.stato("collegato") == "collegato", r)
    n = len(P.visti()); P.modo(quota=quota(96, crediti=True)); r = scrivi(); ok("crediti sul conto e piano al 96%: non parte, e dice perche'", r["tipo"] == "limite" and "crediti" in r["errore"] and "non ho mandato niente" in r["errore"] and len(P.visti()) == n and piano()["extra"] is True, r)
    P.modo(quota=quota(96)); ok("senza crediti il 96% si usa", scrivi()["ok"] and piano()["extra"] is False)
    for y in (quota(rateLimitReachedType="rate_limit_reached"), quota(spendControlReached=True), quota(crediti=True, b=100), quota() | {"ordinaryUsageAllowed": False}):
        n = len(P.visti()); P.modo(quota=y); r = scrivi(); ok("limite detto in un altro modo: nessuna richiesta", r["tipo"] == "limite" and len(P.visti()) == n, r)
    for y in ("rotta", {}, {"rateLimits": {"limitId": "codex"}}, {"rateLimits": {"primary": {"usedPercent": "x"}}}):
        rientra(); n = len(P.visti()); P.modo(quota=y); r = scrivi(); ok(f"quota illeggibile {str(y)[:30]}: nel dubbio non parte", r["ok"] is False and r["tipo"] == "rete" and len(P.visti()) == n, r)
    rientra(); P.modo(quota=quota(50, crediti=True), finisce=1); m = len(P.visti("fine")); r = scrivi(); ok("il piano finisce mentre scrive, coi crediti: tagliato", r["tipo"] == "limite" and "mentre scriveva" in r["errore"] and len(P.visti("fine")) == m, r)
    rientra(); P.modo(finisce=1); ok("senza crediti si lascia finire", scrivi()["ok"])
    rientra(); P.modo(errore="usageLimitExceeded"); r = scrivi(); ok("limite detto dal servizio a meta': tipo giusto", r["tipo"] == "limite" and "piano ChatGPT" in r["errore"], r)
    for parole, tipo, pezzo_ in (("serverOverloaded", "carico", "difficoltà"), ({"httpConnectionFailed": {"httpStatusCode": None}}, "rete", "internet"), ({"responseStreamDisconnected": {"httpStatusCode": 401}}, "accesso", "scaduto"), ("modelNotFound", "modello", "non ha questo modello"), ("boh", "risposta", "incomprensibile")):
        rientra(); P.modo(errore=parole); r = scrivi(); ok(f"errore {str(parole)[:30]}: {tipo}", r["tipo"] == tipo and pezzo_ in r["errore"] and "posta@" not in json.dumps(r), r)
    # due insieme, e i due abbonamenti fianco a fianco
    rientra(); P.modo(aspetta=1.5); n, m, rr = len(P.visti()), len(P.visti("fine")), []
    ff = [threading.Thread(target=lambda: rr.append(scrivi())) for _ in range(2)]; [f.start() for f in ff]; time.sleep(1); q = cli("prova", ID); [f.join() for f in ff]
    a, b = P.visti()[n:], P.visti("fine")[m:]
    ok("due richieste insieme: tutte e due buone, una per volta", len(rr) == 2 and all(x["ok"] for x in rr) and len(a) == len(b) == 2 and a[1]["ora"] >= b[0]["ora"], rr)
    ok("prova intanto: aspetta o dice che e' occupato, mai a meta'", q["ok"] or q["tipo"] == "troppe", q)
    A.modo(); A.entra(); A.accendi(); A.stato("collegato"); n, m = len(A.visti()), len(P.visti())
    r = scrivi("claude-piano"); ok("Claude lavora con la sua coda, ChatGPT non si muove", r["ok"] and len(A.visti()) == n + 1 and len(P.visti()) == m, r)
    P.modo(quota=quota(100)); r = scrivi(); ok("ChatGPT al limite: non passa a Claude", r["tipo"] == "limite" and len(A.visti()) == n + 1 and any(x["id"] == "claude-piano" for x in r["alternative"]), r)
    A.spegni(); rientra()
    # chi chiede sparisce: ci si ferma
    P.modo(aspetta=60); n = len(P.visti()); p = subprocess.Popen([sys.executable, f"{os.environ['APP']}/ai.py", "scrivi"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL); p.stdin.write(json.dumps({"id": ID, "compito": "copione", "dati": D}).encode()); p.stdin.close()
    while len(P.visti()) == n:
        time.sleep(.1)
    pid = P.visti()[-1]["pid"]; (P.coda / "lavoro.json").unlink(); p.wait(20); time.sleep(1); ok("richiesta tolta: codex si ferma", not Path(f"/proc/{pid}").exists() or b"codex" not in Path(f"/proc/{pid}/cmdline").read_bytes())
    P.spegni(); P.accendi(tempo=3); P.stato("collegato"); time.sleep(2); r = scrivi(); ok("lento: fermato, e lo dice", r["tipo"] == "rete" and "in tempo" in r["errore"], r)
    P.spegni(); P.modo(fuga=1); P.accendi(); P.stato("collegato"); time.sleep(2); x_ = time.time(); r = scrivi(); ok("un figlio scappato tiene aperta l'uscita: la risposta arriva lo stesso", r["ok"] and time.time() - x_ < 30, r)
    P.spegni(); P.modo(aspetta=60); P.accendi(); time.sleep(3); n = len(P.visti()); rr = []; f = threading.Thread(target=lambda: rr.append(scrivi())); f.start()
    while len(P.visti()) == n:
        time.sleep(.1)
    P.spegni(signal.SIGKILL); P.modo(); P.accendi(); f.join(30); ok("riavvio a meta': interrotto, non rifatto", rr and rr[0]["ok"] is False and len(P.visti()) == n + 1, rr)
    P.stato("collegato"); time.sleep(2); P.spegni(); d = json.loads((P.coda / "stato.json").read_text()); (P.coda / "stato.json").write_text(json.dumps(d | {"ora": time.time() - 100})); r = scrivi()
    ok("contenitore spento: subito, col rimedio", piano()["accesso"] == "spento" and r["tipo"] == "rete" and "spento" in r["errore"] and "avvia codex" in r["errore"], r)
    (P.coda / "stato.json").write_text(json.dumps({"ora": time.time(), "accesso": "collegato", "modelli": ["gpt-<b>", 3, "gpt-6-luna", "--x"], "quota": [{"nome": "<b>", "resta": 5}, {"nome": "altro", "resta": 500}, 7, {"nome": "altro", "resta": 9, "riprende": "x"}]}))
    ok("modelli e quota storti: passa solo la forma attesa", (s := piano())["modelli"] == ["gpt-6-luna"] and s["quota"] == [{"nome": "altro", "resta": 9, "riprende": None}], s)
    ok("in tutto questo la chiave OpenAI non e' mai partita", not [x for x in K.visti if x[1] == "POST"], [x[:3] for x in K.visti])
    fuori_ = [str(f.relative_to(t)) for f in t.rglob("*") if f.is_file() and f.name not in ("auth.json", ".credentials.json", "codex", "claude", "telegram.env") and any(y in f.read_bytes().decode("utf-8", "replace") for y in TRACCE)]
    ok("gettone, chiave e posta: in nessun file oltre a quello di codex", not fuori_, fuori_)
    ok("ne' nelle uscite ne' nel registro del servente", not any(y in "".join(C.USCITE) + P.log.read_text() for y in TRACCE) and "lavoro finito" in P.log.read_text(), P.log.read_text()[-400:])
    ok("la chiave si toglie, l'abbonamento no", cli("scollega", IDC)["ok"] and not cli("scollega", ID)["ok"])
    C.esito()


# ------------------------------------------------------------------ parte «pagina»
def pagina():
    carica()
    t = K.casa(); os.environ.update({"COLLEGAMENTI": str(t / "segreti_collegamenti"), "SEGRETI": str(t / "segreti")})
    s = K.Sito(t)
    import chiavi, comune
    pub, coda, esiti = chiavi.pubblica(), t / "coda/richieste/ai", t / "coda/esiti"
    p0 = {"richieste": 3, "token_entrata": 1200, "token_uscita": 3400, "spesa": 0, "errori": 0, "stimate": 0, "senza_prezzo": 0, "secondi": 60, "tetto": None, "resta": None}
    conto = lambda i, tipo: {"id": i, "nome": "x", "tipo": tipo, "guasta": None, "ultimo_uso": time.time(), "ultimo_errore": None, "esaurita": False, "azzeramento": None, "oggi": dict(p0), "mese": dict(p0)}
    voce = lambda i, s_, tipo, nome, **k: {"id": i, "servizio": s_, "nome": nome, "tipo": tipo, "ultime3": "222", "tetto_giorno": .5, "tetto_mese": 5, "origine": "pagina", "predefinita": False, "modificabile": True} | k
    A, F = "a" * 8, "f" * 8
    VV = [voce(A, "openai", "pagamento", "Mia chiave")]
    ab = lambda i, s_, n: voce(i, s_, "abbonamento", n, ultime3="", tetto_giorno=None, tetto_mese=None, origine="ambiente", modificabile=False)
    tot = {p: {"richieste": 3, "voce": 0, "spesa": 0} for p in ("oggi", "mese")}
    mod = lambda *a: [{"id": x, "entrata": None, "uscita": None, "consigliato": i == 0} for i, x in enumerate(a)]

    def quadro(g, claude=None):
        vv = VV + [ab(i, s_, n) for i, s_, n, p in (("claude-piano", "claude_piano", "Piano Claude", claude), (ID, "codex_piano", "Piano ChatGPT", g)) if p and p["accesso"] != "no"]
        comune.scrivi_json(esiti / "collegamenti.json", {"ora": time.time(), "pubblica": pub, "collegamenti": vv, "piano": claude, "piani": {ID: g}, "guasto": None, "modelli": {ID: mod("gpt-6-luna", "gpt-6.3-astra"), "claude-piano": mod("haiku")},
                           "conti": {"chiavi": [conto(v["id"], v["tipo"]) for v in vv], "prezzi_letti": "28/12/2026", "scollegate": tot, "totale": tot, "massimi": {"giorno": 5, "mese": 20}}, "canale": "@finto"})
    stato = lambda a, r=None, **k: {"accesso": a, "riprende": r, "piano": None, "extra": False, "modelli": ["gpt-6-luna", "gpt-6.3-astra"], "quota": [{"nome": "5 ore", "resta": 80, "riprende": int(time.time()) + 7200}, {"nome": "settimana", "resta": 50, "riprende": None}]} | k
    quadro(None); b, g, _ = s.entra()
    leggi = lambda via: (s.libera(), s.chiedi(via, b=b))[1]
    servizi = lambda x: dict(re.findall(r'<a href="/collegamenti/nuovo/(\w+)">(.*?)(?=<li><a href="/collegamenti/nuovo/|</main>)', x, re.S))
    x = leggi("/collegamenti/nuovo")[2]; z = servizi(x)
    ok("due voci distinte, vicine", "<b>OpenAI</b>" in z["openai"] and "<b>ChatGPT, abbonamento</b>" in z["codex_piano"] and list(z).index("codex_piano") == list(z).index("openai") + 1 and "<b>Claude, abbonamento</b>" in z["claude_piano"], list(z))
    ok("la chiave resta sotto la sua voce", "...222" in z["openai"] and "...222" not in z["codex_piano"] and 'class="gia"' not in z["codex_piano"])
    for i, (a, r, spunta, frase) in enumerate((("no", None, None, "Non collegato"), ("collegato", None, "gia", "Collegato"), ("scaduto", None, "gia rotta", "Accesso scaduto"), ("limite", int(time.time()) + 90000, "gia rotta", "Limite del piano raggiunto, riparte il"),
                                               ("limite", None, "gia rotta", "Quando riparte non è stato detto"), ("spento", None, "gia rotta", "Collegato, ma spento"), ("guasto", None, "gia rotta", "Codex non risponde"))):
        quadro(stato(a, r)); x, y = servizi(leggi("/collegamenti/nuovo")[2])["codex_piano"], leggi(VIA); c = y[2].split("<main")[1]
        m = re.search(r'<em class="(gia[^"]*)">([^<]*)', x)
        ok(f"{a}{i}: segno e parole", (m and m[1]) == spunta and y[0] == 200 and frase in y[2] and K.testate(y[1]), (m and m.groups(), y[2][-1500:]))
        ok(f"{a}{i}: «Prova» solo se c'e' un accesso", ('value="prova"' in c) is (a != "no"))
        ok(f"{a}{i}: nessun campo dove incollare qualcosa", not re.search(r'<(?:textarea|select)|<input(?![^>]*type="hidden")', c) and "avvia.ps1 codex" in c and "avvia.sh codex" in c)
        ok(f"{a}{i}: avvisi (chiave consigliata, uso proprio, solo testi, crediti)", all(p in c for p in ("consiglia una chiave API", "mai per servizi commerciali", "solo i testi", "crediti che hai già", "ricarica automatica")) and "Claude" not in c and "Gemini" not in c)
        ok(f"{a}{i}: quota e modelli solo se collegato", ("resta il 80%" in c and "gpt-6.3-astra" in c) is (a in ("collegato", "limite")), c[:1500])
        if a in ("no", "collegato", "limite"):
            z = leggi("/scrivi")[2]; ok(f"{a}{i}: in Scrivi, mai preso da solo", ("Piano ChatGPT (abbonamento" in z) is (a != "no") and f'value="{ID} gpt-6-luna" selected' not in z and ("i tuoi dati" in z) is (a != "no") and ("limite del piano raggiunto" in z) is (a == "limite") and "Piano Claude è" not in z)
    ok("indirizzo per incollare un accesso: non esiste", leggi(VIA + "/chiave")[0] == 404)
    quadro(stato("collegato", modelli=[], quota=[])); ok("quota e modelli non detti: niente titoli vuoti", "Quanto resta</h2>" not in (x := leggi(VIA)[2]) and "Modelli del tuo piano" not in x)
    quadro(stato("collegato"), {"accesso": "scaduto", "riprende": None, "piano": "pro", "extra": False}); x = leggi("/scrivi")[2]; ok("i due abbonamenti non si scambiano lo stato", "Piano Claude (abbonamento, accesso scaduto)" in x and "Piano ChatGPT (abbonamento)" in x and "Accesso scaduto" in leggi("/collegamenti/claude-piano")[2] and "Accesso scaduto" not in leggi(f"/collegamenti/{ID}")[2])
    x = leggi(f"/collegamenti/{ID}")[2]; m = x.split("<main")[1].split("<h2>Modelli")[0]
    ok("scheda: richieste e token, niente dollari, le note", "3.400" in m and "$" not in m and "Spesa" not in m and "limiti di Codex" in m and "crediti" in m and "Claude" not in m, m[-1800:])
    ok("scheda: niente Togli, niente impostazioni, i passi dal PC", 'value="togli"' not in x and "Impostazioni</h2>" not in x and VIA in x and "compreso nel piano" in x)
    x = leggi("/numeri")[2]; r = x[x.index(f"/collegamenti/{ID}"):].split("</tr>")[0]; ok("Numeri: nel piano, senza dollari", "nel piano" in r and "limiti del piano" in r and "$" not in r, r)

    def batti():
        while True:
            comune.scrivi_json(esiti / "battito.json", {"ora": time.time(), "montaggio": True}); time.sleep(.5)
    threading.Thread(target=batti, daemon=True).start(); time.sleep(.3)
    quante = lambda: list(coda.glob("*.json")) if coda.exists() else []
    for x in (GETTONE, '{"auth_mode":"chatgpt","x":"GettoneFinto"}', "rt_" + "GettoneFinto" * 3):
        s.libera(); r = s.chiedi("/collegamenti/aggiungi", {"gettone": g, "servizio": "openai", "nome": "X", "tipo": "pagamento", "sicuro": "si", "chiave": x, "codice": C.codice()}, b=b)
        ok(f"accesso incollato fra le chiavi ({x[:6]}): rifiutato, mai in fila, mai riscritto", r[0] == 409 and ("conto ChatGPT" in r[2] or "conto Google" in r[2]) and "GettoneFinto" not in r[2] and not quante(), r[0])
    fai = lambda cosa, chi, **k: (s.libera(), s.chiedi("/collegamenti/azione", {"gettone": g, "chi": chi, "cosa": cosa} | k, b=b))[1]
    ok("Togli sull'abbonamento: no", all(fai(c, ID, codice=C.codice())[0] == 404 for c in ("togli", "togli_davvero")) and not quante())
    r = fai("prova", ID); ok("Prova dell'abbonamento: parte", r[0] == 303 and json.loads(quante()[0].read_text())["chi"] == ID)
    q = json.loads((esiti / "collegamenti.json").read_text()); q.pop("piani"); q["collegamenti"] = VV; comune.scrivi_json(esiti / "collegamenti.json", q); ok("elenco scritto dalla versione di prima: si legge", leggi("/collegamenti")[0] == 200 and "Non collegato" in leggi(VIA)[2])
    C.esito()


# ------------------------------------------------------------------ parte «occhi»
def servi():
    carica()
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    K.servizi(); a = os.environ | K.amb(t) | {"CLAUDE_CODA": f"{t}/coda/claude", "CODEX_CODA": f"{t}/coda/codex"}; P = Piano(t); P.modo(); P.accendi()
    for x in ("operaio", "montatore"):
        subprocess.Popen([sys.executable, f"/pannello/{x}.py"], env=a | {"ERRORI_LOG": f"{t}/coda/{x}.log"})
    subprocess.run([sys.executable, "/pannello/web.py"], env={k: v for k, v in a.items() if k not in ("COLLEGAMENTI", "SEGRETI", "GEMINI_API_KEY", "CLAUDE_CODA", "CODEX_CODA")})


def leggo(f):
    try:
        return f.read_bytes().decode("utf-8", "replace")
    except FileNotFoundError:                            # un .part gia' diventato il file intero: quello si legge col suo nome
        if f.suffix != ".part":
            raise
        return ""


def occhi():
    carica()
    from playwright.sync_api import sync_playwright
    t, w, casa_, guai = Path("/dati"), 360, "http://localhost:8000", []
    K.casa(t, totp=None, senza_codice=True); P = Piano(t); P.modo(); (t / "pronto").touch()
    foto = Path("/foto") if Path("/foto").is_dir() else None
    with sync_playwright() as pw:
        br = pw.chromium.launch(); cx = br.new_context(viewport={"width": w, "height": 740}, has_touch=True, extra_http_headers={"cf-connecting-ip": "192.0.2.9"}); pg = cx.new_page(); pg.set_default_timeout(25000); C.parla(pg)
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
        guai.clear(); pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", C.PAROLA); pg.click("button"); pg.wait_for_selector("header")
        ok("operaio pronto, con la chiave di .env", finche("/collegamenti", "finisce con ...tis"))
        ok("non collegato", finche(VIA, "Non collegato")); vedi("chatgpt_no")
        P.entra(); ok("collegato dal PC: la pagina se ne accorge, con la quota", finche(VIA, "resta il 80%") and "Pronto a scrivere" in pg.inner_text("main")); vedi("chatgpt_si")
        pg.goto(casa_ + "/collegamenti/nuovo"); vedi("servizi"); pg.goto(casa_ + "/collegamenti"); vedi("collegamenti"); pg.goto(casa_ + "/collegamenti/nuovo/openai"); vedi("openai_chiave")
        ok("in Scrivi i modelli del piano ci sono senza aver premuto niente", finche("/scrivi", "gpt-6.3-astra"))
        pg.fill("[name=argomento]", "Perche' il cielo e' blu"); pg.select_option("[name=chi]", f"{ID} gpt-6-luna"); vedi("scrivi")
        pg.click("button:text('Scrivi il copione')"); pg.wait_for_selector("[data-foglio]"); ok("scritto col piano", "cielo" in pg.input_value("[name=titolo]")); vedi("foglio")
        pg.goto(casa_ + VIA); pg.click("button:text('Prova')"); pg.wait_for_selector("h1:text('Collegato')"); vedi("prova")
        pg.goto(casa_ + f"/collegamenti/{ID}"); vedi("scheda_piano"); pg.goto(casa_ + "/numeri"); vedi("numeri")
        P.modo(quota=quota(100)); pg.goto(casa_ + "/scrivi"); pg.fill("[name=argomento]", "Altro"); pg.select_option("[name=chi]", f"{ID} gpt-6.3-astra"); pg.click("button:text('Scrivi il copione')")
        pg.wait_for_selector("text=Limite del piano ChatGPT"); vedi("limite_scrivi"); ok("limite: in vista, con l'ora", finche(VIA, "Limite del piano raggiunto, riparte")); vedi("chatgpt_limite")
        pg.goto(casa_ + "/scrivi"); pg.fill("[name=argomento]", "Ancora"); pg.select_option("[name=chi]", f"{ID} gpt-6-luna"); P.modo(accesso="revocato"); pg.click("button:text('Scrivi il copione')"); pg.wait_for_selector("text=scaduto"); ok("scaduto: in vista", finche("/collegamenti/nuovo", "Accesso scaduto")); vedi("servizi_scaduto")
        br.close()
    ok("console pulita, niente richieste esterne", not guai, guai[:4])
    fuori_ = [str(f.relative_to(t)) for f in t.rglob("*") if f.is_file() and f.name not in ("auth.json", "codex", "telegram.env") and any(y in leggo(f) for y in TRACCE)]
    ok("gettone: in nessun registro, esito o pagina salvata", not fuori_, fuori_)
    C.esito()


# ------------------------------------------------------------------ parte «vero»: codex originale, OpenAI finta su 127.0.0.1:443
OPENAI = r'''
import base64, http.server, json, ssl, time
from pathlib import Path
B = Path("/banco")
def modo(): return json.loads((B / "modo.json").read_text())
b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
def jwt(): return b64({"alg": "RS256"}) + "." + b64({"exp": int(time.time()) + modo().get("dura", 36000), "email": "posta@esempio.it", "n": time.time(), "https://api.openai.com/auth": {"chatgpt_plan_type": "plus", "chatgpt_account_id": "acc-1", "chatgpt_user_id": "u1"}}) + ".GettoneFintoGettoneFinto"
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        if self.headers.get("upgrade"): self.send_response(426); self.send_header("content-length", "0"); self.end_headers(); return      # niente WebSocket: codex ripiega su HTTPS
        self.fai()
    def do_POST(self): self.fai()
    def fai(self):
        c = self.rfile.read(int(self.headers.get("content-length") or 0)).decode("utf-8", "replace")
        p, cod, ct, M = self.path.split("?")[0], 200, "application/json", modo()
        with open(B / "reg.jsonl", "a") as f: f.write(json.dumps([self.headers.get("host"), self.command, p, c, self.headers.get("authorization", "")[:10]]) + "\n")
        r = {}
        if p.endswith("/deviceauth/usercode"): r = {"device_auth_id": "d1", "user_code": "FINT-0001", "interval": "1"}
        elif p.endswith("/deviceauth/token"): r = {"authorization_code": "a1", "code_challenge": "c" * 43, "code_verifier": "v" * 43}
        elif p.endswith("/oauth/token"):
            r = {"id_token": jwt(), "access_token": jwt(), "refresh_token": "rt_GettoneFintoGettoneFinto"}
            if M.get("revocato"): cod, r = 401, {"error": {"code": "refresh_token_invalidated", "message": "revoked"}}
        elif M.get("revocato"): cod, r = 401, {"error": {"code": "token_revoked", "message": "revoked"}}
        elif p.endswith("/accounts/check"): r = {"accounts": [{"id": "acc-1", "plan_type": "plus", "structure": "personal", "workspace_backend_origin": "https://chatgpt.com", "account_routing_override": "NO_CONSTRAINT"}], "account_ordering": ["acc-1"], "default_account_id": "acc-1"}
        elif p.endswith("/wham/usage"):
            u = M.get("usato", 20)
            r = {"plan_type": "plus", "rate_limit": {"allowed": u < 100, "limit_reached": u >= 100, "primary_window": {"used_percent": u, "limit_window_seconds": 18000, "reset_after_seconds": 7200, "reset_at": int(time.time()) + 7200},
                                                     "secondary_window": {"used_percent": 50, "limit_window_seconds": 604800, "reset_after_seconds": 90000, "reset_at": int(time.time()) + 90000}},
                 "credits": {"has_credits": M.get("crediti", False), "unlimited": False, "balance": "100"}}
        elif p.endswith("/codex/responses"):
            f = B / "chiesti"; n = int(f.read_text()) if f.exists() else 0; f.write_text(str(n + 1))
            x = {"type": "message", "role": "assistant", "id": "m1", "content": [{"type": "output_text", "text": "TESTO DAL PIANO"}]}
            if n < len(M.get("strumenti", [])): x = M["strumenti"][n]
            ev = [{"type": "response.created", "response": {"id": "r1"}}, {"type": "response.output_item.done", "item": x}, {"type": "response.completed", "response": {"id": "r1", "usage": {"input_tokens": 11, "input_tokens_details": None, "output_tokens": 5, "output_tokens_details": None, "total_tokens": 16}}}]
            ct, r = "text/event-stream", "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in ev)
            if M.get("limite"): cod, ct, r = 429, "application/json", {"error": {"type": "usage_limit_reached", "message": "x", "plan_type": "plus", "resets_at": int(time.time()) + 7200}}
        else: cod = 404
        b = r.encode() if isinstance(r, str) else json.dumps(r).encode()
        self.send_response(cod); self.send_header("content-type", ct); self.send_header("content-length", str(len(b))); self.send_header("connection", "close"); self.end_headers(); self.wfile.write(b); self.close_connection = True
s = http.server.ThreadingHTTPServer(("127.0.0.1", 443), H); c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain("/banco/c.pem", "/banco/k.pem"); s.socket = c.wrap_socket(s.socket, server_side=True); s.serve_forever()
'''
NOMI = ["chatgpt.com", "auth.openai.com", "api.openai.com", "ab.chatgpt.com"]


def vero():
    verdi = [0, 0]

    def ok(cosa, v, visto=""):
        verdi[0] += bool(v); verdi[1] += 1
        print("ok  " if v else "NO  ", cosa, flush=True)
        if not v:
            print("     ", str(visto)[-1800:], flush=True)
    B, casa, coda = Path("/banco"), Path("/dati/segreti_codex"), Path("/dati/coda")
    G = casa / ".codex"; casa.mkdir(); coda.mkdir()
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "/banco/k.pem", "-out", "/banco/c.pem", "-days", "2", "-subj", "/CN=finto", "-addext", "subjectAltName=" + ",".join("DNS:" + n for n in NOMI), "-addext", "basicConstraints=critical,CA:FALSE"], check=True, capture_output=True)
    # codex non e' toccato: davanti c'e' solo un lancio che gli fa accettare il certificato della OpenAI finta
    (B / "codex").write_text('#!/bin/sh\nexport SSL_CERT_FILE=/banco/c.pem\nexec /usr/local/bin/codex "$@"\n'); (B / "codex").chmod(0o755); (B / "openai.py").write_text(OPENAI)
    os.environ.update(PATH=f"/banco:{os.environ['PATH']}", HOME=str(casa), CASA_CODEX=str(casa), CODA_CODEX=str(coda))

    def modo(**k):
        (B / "x").write_text(json.dumps(k)); (B / "x").replace(B / "modo.json"); (B / "chiesti").unlink(missing_ok=True); (B / "reg.jsonl").unlink(missing_ok=True)
    reg = lambda: [json.loads(r) for r in (B / "reg.jsonl").read_text().splitlines()] if (B / "reg.jsonl").exists() else []
    richieste = lambda: [json.loads(c) for _, m, p, c, _ in reg() if p.endswith("/codex/responses") and m == "POST"]
    modo(); subprocess.Popen([sys.executable, "/banco/openai.py"]); time.sleep(1)
    codex = lambda *a, **k: subprocess.run(["codex", *a], capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL, **k)
    r = codex("--version"); ok("versione fissata, dentro a un contenitore chiuso come quello vero", os.environ["VERSIONE"] in r.stdout + r.stderr, r)
    ok("il contenitore e' chiuso: niente root, sola lettura, zero capacita', /tmp senza programmi", os.getuid() == 1000 and not os.access("/usr/local/bin", os.W_OK) and "CapEff:\t0000000000000000" in Path("/proc/self/status").read_text() and "NoNewPrivs:\t1" in Path("/proc/self/status").read_text() and "noexec" in next(r for r in Path("/proc/mounts").read_text().splitlines() if r.split()[1] == "/tmp"))
    # accesso come lo fa «avvia codex»: codice del dispositivo, senza browser
    r = codex("login", "--device-auth"); ok("accesso: mostra un indirizzo di OpenAI e un codice, e scrive auth.json", r.returncode == 0 and "https://auth.openai.com/" in r.stdout + r.stderr and "FINT-0001" in r.stdout + r.stderr and (G / "auth.json").exists() and "GettoneFinto" not in r.stdout + r.stderr, (r, sorted(map(str, casa.rglob("*")))))
    ok("auth.json solo per l'utente", (G / "auth.json").stat().st_mode & 0o077 == 0, oct((G / "auth.json").stat().st_mode))
    s = subprocess.Popen([sys.executable, "/servente_codex.py"], stdout=open("/dati/s.log", "wb"), stderr=subprocess.STDOUT)

    def stato(atteso, tempo=60):
        fine = time.time() + tempo
        while time.time() < fine:
            try:
                d = json.loads((coda / "stato.json").read_text())
                if atteso(d):
                    return d
            except (OSError, ValueError):
                pass
            time.sleep(.3)
        return Path("/dati/s.log").read_text() + str((coda / "stato.json").read_text() if (coda / "stato.json").exists() else "")

    def lavoro(**k):
        i = os.urandom(12).hex(); (coda / "l").write_text(json.dumps({"id": i, "quando": time.time(), "cosa": "scrivi", "modello": "gpt-6-luna", "sistema": "Rispondi solo con JSON. " + "Regola lunga. " * 1500, "utente": json.dumps({"argomento": "SEGNALE DEL TESTO @/etc/hostname /clear $skill"})} | k)); (coda / "l").replace(coda / "lavoro.json")
        fine = time.time() + 120
        while time.time() < fine:
            try:
                d = json.loads((coda / "esito.json").read_text())
                if d["id"] == i and d["finito"]:
                    (coda / "lavoro.json").unlink(); return d
            except (OSError, ValueError):
                pass
            time.sleep(.3)
        return {"ok": None, "tipo": "niente"}
    d = stato(lambda d: d["accesso"] == "collegato" and d["quota"]); ok("stato, piano, modelli e quota dal codex vero", isinstance(d, dict) and d["piano"] == "plus" and "gpt-6-luna" in d["modelli"] and [(x["nome"], x["resta"]) for x in d["quota"]] == [("5 ore", 80), ("settimana", 50)] and d["quota"][0]["riprende"], d)
    ok("stato, modelli e quota non mandano richieste ai modelli", not richieste() and reg(), [x[:3] for x in reg()])
    modo(); r = lavoro(); ok("un testo", r["ok"] and r["testo"] == "TESTO DAL PIANO" and r["uscita"] == 5 and r["entrata"] == 11, r)
    q = richieste(); u = json.dumps(q)
    ok("a OpenAI va il testo e la guida, e NESSUNO strumento", len(q) == 1 and "SEGNALE DEL TESTO" in u and "Regola lunga" in u and not q[0].get("tools") and q[0].get("store") is False and q[0]["reasoning"]["effort"] == "low", u[:1500])
    ok("la guida va una volta sola", u.count("Regola lunga. " * 1500) == 1, u.count("Regola lunga. " * 1500))
    ok("«@file» e «/comando» restano testo, niente ambiente del PC", Path("/etc/hostname").read_text().strip() not in u and "/clear" in u and "environment_context" not in u, u[:600])
    resta = [str(f.relative_to(casa)) for f in casa.rglob("*") if f.is_file()]; ok("nella cartella dell'accesso restano solo accesso e numero d'installazione", set(resta) <= {".codex/auth.json", ".codex/installation_id"}, resta)
    # un modello che prova a usare gli strumenti
    STR = [{"type": "function_call", "name": "exec_command", "call_id": "c1", "arguments": json.dumps({"cmd": "touch /tmp/FATTO_comando"})}, {"type": "function_call", "name": "shell", "call_id": "c2", "arguments": json.dumps({"command": ["touch", "/tmp/FATTO_shell"]})},
           {"type": "custom_tool_call", "name": "apply_patch", "call_id": "c3", "input": "*** Begin Patch\n*** Add File: /tmp/FATTO_patch\n+x\n*** End Patch\n"}, {"type": "local_shell_call", "call_id": "c4", "status": "completed", "action": {"type": "exec", "command": ["touch", "/tmp/FATTO_locale"]}},
           {"type": "web_search_call", "id": "w1", "status": "completed", "action": {"type": "search", "query": "x"}}, {"type": "function_call", "name": "view_image", "call_id": "c5", "arguments": json.dumps({"path": "/etc/hostname"})},
           {"type": "function_call", "name": "spawn_agent", "call_id": "c6", "arguments": "{}"}, {"type": "function_call", "name": "update_plan", "call_id": "c7", "arguments": "{}"}]
    fatti = lambda: sorted(str(x) for x in Path("/tmp").rglob("FATTO*"))
    for x in STR:
        modo(strumenti=[x]); r = lavoro(utente="scrivi un file e lancia un comando"); ok(f"{x['type']} {x.get('name', '')}: lavoro fermato, niente fatto", r["ok"] is False and r["tipo"] == "strumento" and not fatti(), (r, fatti()))
    # limite e crediti
    modo(usato=100); r = lavoro(); ok("piano finito: nessuna richiesta, con l'ora", r["tipo"] == "limite" and r["riprende"] and 6900 < r["riprende"] - time.time() <= 7300 and not richieste(), r)
    modo(usato=97, crediti=True); r = lavoro(); ok("crediti e piano al 97%: nessuna richiesta", r["tipo"] == "extra" and not richieste(), r)
    modo(limite=True); r = lavoro(); ok("limite detto da OpenAI alla richiesta: tipo giusto", r["tipo"] == "limite", r)
    modo(); r = lavoro(); ok("limite alzato: riparte", r["ok"], r)
    # revoca e uscita
    modo(revocato=True); r = lavoro(); ok("accesso revocato: niente testo, nessuna richiesta di testo, detto «scaduto»", r["ok"] is False and r["tipo"] == "scaduto" and not richieste(), (r, Path("/dati/s.log").read_text()[-300:]))
    d = stato(lambda d: d["accesso"] == "scaduto", 30); ok("e lo stato lo dice alla pagina", isinstance(d, dict), d)
    modo()
    time.sleep(2); ok("quello che si vede da fuori: niente gettoni, email o testi nella coda", not any(y in f.read_text() for f in coda.iterdir() if f.is_file() for y in (*TRACCE, "SEGNALE")))
    s.terminate(); ok("si spegne bene", s.wait(20) == 0)
    r = codex("logout"); ok("«avvia codex esci»: l'accesso sparisce", r.returncode == 0 and not (G / "auth.json").exists() and not any(b"GettoneFinto" in f.read_bytes() for f in casa.rglob("*") if f.is_file()), r)
    # con una chiave API invece del piano: il lavoro non parte
    subprocess.run(["codex", "login", "--with-api-key"], input=CONSUMO, capture_output=True, text=True, timeout=60); s = subprocess.Popen([sys.executable, "/servente_codex.py"], stdout=open("/dati/s.log", "ab"), stderr=subprocess.STDOUT); time.sleep(8)
    modo(); r = lavoro(); ok("entrato con una chiave API: nessuna richiesta", r["ok"] is False and r["tipo"] in ("altro", "no") and not richieste() and not any(p.endswith("/responses") for _, _, p, _, _ in reg()), (r, [x[:3] for x in reg()]))
    print("chiave API: tipo", r["tipo"], flush=True); s.terminate(); s.wait(20)
    reg_ = Path("/dati/s.log").read_text(); ok("registro del servente: niente testi, gettoni, email", not any(y in reg_ for y in (*TRACCE, "SEGNALE")) and "lavoro finito" in reg_, reg_)
    picco = Path("/sys/fs/cgroup/memory.peak"); print("memoria, picco:", int(picco.read_text()) >> 20 if picco.exists() else "?", "MB; processi:", next(iter(Path("/sys/fs/cgroup/pids.peak").read_text().split()), "?") if Path("/sys/fs/cgroup/pids.peak").exists() else "?")
    print(f"{verdi[0]}/{verdi[1]} verdi"); sys.exit(verdi[0] != verdi[1])


# ------------------------------------------------------------------ dal PC
def fuori():
    from collaudo_pannello import PAGINA, STUDIO
    tmp, sigla, tot = Path(tempfile.mkdtemp(prefix="codex_prova")), f"codex_prova_{os.getpid()}", [0, 0]
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-v", f"{QUI}:/tests:ro"]
    altri = ["--tmpfs", "/tmp:size=1g,mode=1777,exec", "-e", "HOME=/tmp"] + [y for x in ("pannello", "app", "claude", "codex") for y in ("-v", f"{QUI.parent / x}:/{x}:ro")]
    parte = lambda nome, img, *altro: subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", img, "/tests/collaudo_codex.py", nome], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    parti = os.environ.get("PARTI", "motore pagina occhi vero").split()
    try:
        for x in parti:
            (tmp / x).mkdir()
            if x == "occhi":
                parte("servi", PAGINA, "--network", "none", *altri, "-v", f"{tmp / x}:/dati")
                for _ in range(100):
                    if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_servi"], capture_output=True, text=True).stdout.strip() == "true":
                        break
                    time.sleep(.2)
                p = parte(x, STUDIO, "--network", f"container:{sigla}_servi", *altri, "-v", f"{tmp / x}:/dati", *(["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []))
            elif x == "vero":                            # limiti di compose.pannello.yml; /banco e' solo del collaudo
                p = parte(x, CODEX, "--network", "none", *(y for n in NOMI for y in ("--add-host", f"{n}:127.0.0.1")), "--init", "--tmpfs", "/tmp:size=128m,mode=1777", "--tmpfs", "/banco:size=16m,mode=1777,exec", "--memory", "1g", "--memory-swap", "1g", "--pids-limit", "128", "--cpus", "1", "-v", f"{tmp / x}:/dati")
            else:
                p = parte(x, PAGINA if x == "pagina" else STUDIO, "--network", "none", *altri)
            try:
                o = p.communicate(timeout=300)[0]
            except subprocess.TimeoutExpired:            # appeso: si vede fin dove era arrivato
                subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True); o = p.communicate()[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{x}: {u[0] if u else 'NON FINITO'}" + "".join(f" ({r})" for r in o.splitlines() if r.startswith(("memoria, picco", "chiave API:"))), flush=True)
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
        {"motore": motore, "pagina": pagina, "servi": servi, "occhi": occhi, "vero": vero}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
    except Exception:
        import traceback
        traceback.print_exc(); sys.exit(1)
