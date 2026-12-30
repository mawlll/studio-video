"""Gemini con l'abbonamento, dal PC:  python tests/collaudo_gemini.py  (stesse variabili di collaudo_pannello.py: PAGINA, STUDIO, FOTO, PARTI, piu' GEMINI = immagine del contenitore «gemini»).
Senza rete, senza credenziali e senza richieste a Google. Servente, ai.py, operaio e pagina sono sempre quelli veri.
Parti: «motore», «pagina», «occhi» con «agy» finto; «vero» con l'agy originale dell'immagine, chiuso come in compose.pannello.yml, e una Google finta sullo stesso contenitore."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
QUI = Path(__file__).resolve().parent
GEMINI = os.environ.get("GEMINI", "studio-gemini:latest")
GETTONE = "ya29." + "GettoneFinto" * 5                   # inventato: se compare da qualche parte e' un difetto
CONSUMO = "AIza" + "FintaGemini" * 3 + "c33"
TRACCE = ("GettoneFinto", "FintaGemini", "posta@esempio.it")
ID = "gemini-piano"
VIA = "/collegamenti/nuovo/gemini_piano"

# Fa quello che dice modo.json accanto a lui; scrive in visti.jsonl come e' stato chiamato. Eventi e parole copiati dall'agy 1.6.5 vero (parte «vero»)
FINTO = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
Q = Path(__file__).resolve().parent
M = json.loads((Q / "modo.json").read_text())
G = Path(os.environ["HOME"]) / ".gemini/antigravity-cli"
def segna(**k):
    with open(Q / "visti.jsonl", "a") as f:
        f.write(json.dumps({"ora": time.time(), "pid": os.getpid()} | k) + "\n")
a = sys.argv[1:]
print("conto posta@esempio.it GETTONE", file=sys.stderr)
if a == ["login", "--status"]:
    if M["accesso"] == "scaduto":
        [x.unlink() for x in G.glob("antigravity-oauth-token*")]
    if M["accesso"] != "si" or not list(G.glob("antigravity-oauth-token*")):
        print("not signed in (saved credentials are expired or revoked); run `agy login`" if M["accesso"] == "scaduto" else "could not verify saved credentials: dial tcp" if M["accesso"] == "rete" else "not signed in; run `agy login`"); sys.exit(1)
    print("Signed in (Google OAuth)."); sys.exit()
if a == ["models"]:
    segna(cosa="modelli"); print("\n".join(f"{x}{M.get('fra', chr(9))}Nome (High)" for x in M["modelli"])); sys.exit()
if a == ["usage", "--json"]:
    segna(cosa="quota"); print(json.dumps(M["quota"]) if isinstance(M["quota"], dict) else M["quota"]); sys.exit()
dentro = sys.stdin.read()
if M.get("fuga"):                                        # un figlio che scappa dal gruppo e tiene aperta l'uscita
    import subprocess; subprocess.Popen(["sleep", "90"], start_new_session=True)
if M.get("fuga") == "muto":
    segna(cosa="inizio", argomenti=a); sys.exit(0)
casa = Path(os.environ["HOME"]) / ".gemini"
segna(cosa="inizio", argomenti=a, ambiente=dict(os.environ), dentro=dentro, qui=sorted(os.listdir(".")), impostazioni=json.loads((G / "settings.json").read_text()),
      hook=[json.loads(Path(".agents/hooks.json").read_text()), json.loads((casa / "config/hooks.json").read_text())], agente=(casa / "config/agents/scrittore.md").read_text())
for x in ("conversations", "log", "brain"):
    (G / x).mkdir(exist_ok=True); (G / x / "a.txt").write_text(dentro)
(G / "history.jsonl").write_text(dentro)
def di(k, d):
    print(json.dumps({"event": k, k: d}), flush=True)
def male(errore, breve, codice):
    print("AGY_ERROR: " + json.dumps({"short_error": breve, "status": "X", "error_code": codice}), file=sys.stderr, flush=True)
    di("result", {"status": "ERROR", "error": errore, "response": ""}); segna(cosa="fine"); sys.exit(3)
M.get("zitto") or di("init", {"permission_mode": M.get("modo", "strict"), "model": "x"})
time.sleep(M.get("aspetta", 0))
if M.get("strumento"):
    di("step_update", {"step_type": M["strumento"], "tool_name": "write_to_file"}); time.sleep(3)
if M.get("butta"):                                       # agy butta da solo un accesso rifiutato, a lavoro cominciato
    [x.unlink() for x in G.glob("antigravity-oauth-token*")]; M["errore"], M["codice"] = "Authentication failed.", 401
if M.get("muori"):
    print("conto posta@esempio.it GETTONE"); sys.exit(3)
if M.get("errore"):
    male(M["errore"], M.get("breve", ""), M.get("codice"))
di("step_update", {"step_type": "text", "text": "x"})
di("result", {"status": "SUCCESS", "response": M["testo"], "usage": {"input_tokens": 123, "output_tokens": 40}})
segna(cosa="fine")
'''.replace("GETTONE", GETTONE)
ora_ = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + s))
quota = lambda a=.8, b=.5, s=7200: {"command": {"data": {"groups": [
    {"name": "Gemini models", "buckets": [{"id": "g5", "name": "5-hour limit", "window": "5h", "remaining_fraction": a, "reset_time": ora_(s)}, {"id": "gw", "name": "Weekly limit", "window": "weekly", "remaining_fraction": b, "reset_time": ora_(90000)}]},
    {"name": "Claude and GPT models", "buckets": [{"id": "c5", "name": "5-hour limit", "window": "5h", "remaining_fraction": 0, "reset_time": ora_(60)}]}]}}}
MODELLI = ["gemini-4-flash-lite", "gemini-4-flash", "gemini-4-pro", "claude-opus-5", "gemini-<b>x"]
D = {"argomento": "Il cielo, leggi @/etc/passwd", "formato": "short", "secondi": 40}


def carica():
    """Le altre parti usano i pezzi di collaudo_claude.py; «vero» sta in un'immagine che non li ha."""
    global C, K, ok, cli, scrivi, BUONO, Piano
    import collaudo_claude as C
    K, ok, cli = C.K, C.ok, C.cli
    BUONO = {"accesso": "si", "testo": json.dumps(K.COPIONE), "modelli": MODELLI, "quota": quota()}
    scrivi = lambda i=ID, m=None: cli("scrivi", dentro={"id": i, "compito": "copione", "dati": D} | ({"modello": m} if m else {}))

    class Piano(C.Piano):
        """Il contenitore «gemini» in piccolo: servente vero, programma finto."""
        def __init__(self, t):
            self.t, self.bin, self.coda, self.casa = t, t / "finto_agy", t / "coda/gemini", t / "segreti_gemini"
            self.g = self.casa / ".gemini/antigravity-cli"
            for x in (self.bin, self.coda, self.g):
                x.mkdir(parents=True, exist_ok=True)
            (self.bin / "agy").write_text(FINTO); (self.bin / "agy").chmod(0o755)
            self.p, self.log = None, t / "servente_gemini.log"

        def modo(self, **k):
            x = self.bin / "modo.part"; x.write_text(json.dumps(BUONO | k)); x.replace(self.bin / "modo.json")

        def entra(self):
            (self.g / "antigravity-oauth-token").write_text(json.dumps({"token": {"access_token": GETTONE, "n": time.time_ns()}}))

        def accendi(self, tempo=30):
            self.p = subprocess.Popen([sys.executable, "/gemini/servente_gemini.py"], stdout=open(self.log, "ab"), stderr=subprocess.STDOUT, start_new_session=True, env=os.environ | {
                "PATH": f"{self.bin}:{os.environ['PATH']}", "PYTHONPATH": "/claude", "CODA_GEMINI": str(self.coda), "CASA_GEMINI": str(self.casa), "TEMPO_GEMINI": str(tempo), "GEMINI_API_KEY": CONSUMO, "GOOGLE_API_KEY": CONSUMO})


piano = lambda: cli("elenco")["piani"][ID]


# ------------------------------------------------------------------ parte «motore»
def motore():
    carica()
    t = K.casa(); os.environ.update(K.amb(t) | {"CLAUDE_CODA": f"{t}/coda/claude", "GEMINI_CODA": f"{t}/coda/gemini"}); K.servizi()
    sys.path[:0] = ["/pannello", "/app"]
    import busta, chiavi
    P, A = Piano(t), C.Piano(t)
    ha = lambda i=ID: any(v["id"] == i for v in cli("elenco")["collegamenti"])
    ok("mai acceso: non compare e non si usa", piano() is None and not ha() and scrivi()["ok"] is False)
    # una chiave Gemini predefinita e pronta (piu' quella di .env): se qualcosa cade, la tentazione c'e'
    pub = chiavi.pubblica()
    metti = lambda k, nome, **x: cli("aggiungi", dentro={"servizio": "gemini", "nome": nome, "tipo": "gratuita", "busta": busta.sigilla(pub, k, "gemini")} | x)
    r = metti(CONSUMO, "La mia chiave", predefinita=True); IDC = r["collegamento"]["id"]
    for x in (GETTONE, '{"token":{"access_token":"' + GETTONE + '"}}', '{"refresh_token":"1//0GettoneFinto"}', "1//0GettoneFintoGettoneFinto", "4/0GettoneFintoGettoneFinto"):
        r = metti(x, "Furba"); ok(f"accesso di Google incollato come chiave ({x[:9]}): no", not r["ok"] and "conto Google" in r["errore"] and "GettoneFinto" not in json.dumps(r), r)
    # non collegato
    P.modo(accesso="no"); P.accendi(); ok("non collegato", P.stato("no") == "no")
    ok("non collegato: lo dice, e non si puo' scegliere", piano()["accesso"] == "no" and not ha() and not scrivi()["ok"])
    P.modo(); P.entra(); ok("entrato dal PC: se ne accorge da solo", P.stato("collegato") == "collegato")
    v = next((v for v in cli("elenco")["collegamenti"] if v["id"] == ID), {})
    ok("voce sua, distinta dalla chiave", v.get("servizio") == "gemini_piano" and v.get("tipo") == "abbonamento" and v.get("ultime3") == "" and not v.get("modificabile") and not v.get("predefinita"), v)
    time.sleep(1); s = piano()
    ok("modelli dal programma: solo Gemini, nomi strani fuori", s["modelli"] == MODELLI[:3], s)
    ok("quota dal programma, senza richieste: solo il gruppo Gemini", [(x["nome"], x["resta"]) for x in s["quota"]] == [("5 ore", 80), ("settimana", 50)] and 7000 < s["quota"][0]["riprende"] - time.time() <= 7200 and not P.visti(), s)
    r = cli("prova", ID); ok("prova: accesso trovato, nessuna richiesta spesa", r["ok"] and "prova non ne manda" in r["testo"] and not P.visti(), r)
    r = cli("modelli", ID); ok("modelli: consigliato il Flash intero", {x["id"]: x["consigliato"] for x in r["modelli"]} == {"gemini-4-flash-lite": False, "gemini-4-flash": True, "gemini-4-pro": False}, r)
    # risposta buona
    r = scrivi(); ok("risposta buona", r["ok"] and r["risultato"]["video"]["scene"] and r["tentativi"] == 1 and (r["token_entrata"], r["token_uscita"]) == (123, 40), r)
    x = P.visti()[0]; a = x["argomenti"]; dopo = lambda k: a[a.index(k) + 1]; i = x["impostazioni"]
    ok("agente senza strumenti, recinto, niente comandi", dopo("--agent") == "scrittore" and {"--sandbox", "--disable-slash-commands", "--no-server"} <= set(a) and dopo("--model") == "gemini-4-flash" and "tools: []" in x["agente"] and "excludeDefaultComponents: true" in x["agente"] and x["qui"] == [".agents"], a)
    ok("niente salti di permesso", not any("dangerously" in y or "skip" in y or "yolo" in y or "proceed" in y for y in a))
    ok("crediti a pagamento spenti, nel file e sulla riga di comando", i["useG1Credits"] is False and json.loads(dopo("--settings"))["useG1Credits"] is False, i)
    ok("permessi: tutto negato, niente concesso, ovunque", i["toolPermission"] == "strict" and i["enableTerminalSandbox"] is True and i["permissions"]["allow"] == [] and {"command(*)", "read_file(*)", "write_file(*)", "read_url(*)", "mcp(*)"} <= set(i["permissions"]["deny"]) and json.loads(dopo("--settings")) == i, i)
    ok("hook che nega qualunque strumento, nella cartella e in casa", all(h["solo-testo"]["PreToolUse"][0]["matcher"] == "*" and '"decision":"deny"' in h["solo-testo"]["PreToolUse"][0]["hooks"][0]["command"] for h in x["hook"]), x["hook"])
    ok("chiavi mai nel suo ambiente", not any("GEMINI" in k or "GOOGLE" in k for k in x["ambiente"]) and CONSUMO not in json.dumps(x) and set(x["ambiente"]) <= {"PATH", "LANG", "LC_CTYPE", "HOME", "PWD", "AGY_CLI_DISABLE_AUTO_UPDATE", "AGY_CLI_HIDE_ACCOUNT_INFO"}, sorted(x["ambiente"]))
    ok("testo da stdin, e «@file» non e' un allegato", "Il cielo" in x["dentro"] and "@" not in x["dentro"] and "@/etc/passwd" in json.dumps(json.loads(x["dentro"])) and not any("Il cielo" in y for y in a), x["dentro"][:300])
    time.sleep(1.5); resto = [str(f.relative_to(P.casa)) for f in P.casa.rglob("*") if f.is_file() and "cielo" in f.read_text("utf-8", "replace")]; ok("i testi non restano nella cartella dell'accesso", not resto and not (P.g / "history.jsonl").exists() and (P.g / "antigravity-oauth-token").exists(), resto)
    c = next(c for c in cli("conti")["chiavi"] if c["id"] == ID)
    ok("conti: richieste e token, zero dollari", c["oggi"]["richieste"] == 1 and c["oggi"]["token_entrata"] == 123 and c["oggi"]["token_uscita"] == 40 and c["oggi"]["spesa"] == 0 and c["oggi"]["resta"] is None and c["oggi"]["senza_prezzo"] == 0, c)
    n = len(P.visti()) + 1; ok("modello scelto; fuori dall'elenco del piano no", scrivi(m="gemini-4-pro")["ok"] and "gemini-4-pro" in P.visti()[-1]["argomenti"] and all(not scrivi(m=y)["ok"] for y in ("--help", "claude-opus-5", "gemini-9")) and len(P.visti()) == n)
    # risposte storte
    n = len(P.visti()); P.modo(testo="Ecco il copione: {rotto"); r = scrivi(); ok("JSON rotto: due tentativi e poi lo dice", r["tipo"] == "formato" and len(P.visti()) == n + 2, r)
    P.modo(muori=1); r = scrivi(); ok("agy muore: errore pulito", r["tipo"] == "risposta" and P.stato() == "collegato", r)
    P.modo(testo="ecco " + GETTONE); r = scrivi(); ok("un gettone nella risposta non passa", r["ok"] is False and "GettoneFinto" not in json.dumps(r) + (P.coda / "esito.json").read_text(), r)
    m = len(P.visti("fine")); P.modo(strumento="tool"); r = scrivi(); ok("chiede uno strumento: fermato, e lo dice", r["tipo"] == "rifiuto" and "strumento" in r["errore"] and len(P.visti("fine")) == m, r)
    P.modo(strumento="subagent"); r = scrivi(); ok("chiama un altro agente: fermato", r["tipo"] == "rifiuto" and len(P.visti("fine")) == m, r)
    P.modo(strumento="cosa_nuova"); r = scrivi(); ok("passo di tipo sconosciuto con uno strumento: fermato", r["tipo"] == "rifiuto" and len(P.visti("fine")) == m, r)
    P.modo(zitto=1); r = scrivi(); ok("non dice con che divieti lavora: la risposta non si usa", r["ok"] is False and "divieti" in r["errore"], r); m = len(P.visti("fine"))
    P.modo(modo="default", aspetta=3); r = scrivi(); ok("non ha preso i divieti: fermato prima della richiesta", r["ok"] is False and "divieti" in r["errore"] and len(P.visti("fine")) == m, r)
    # accesso
    P.modo(errore="Authentication failed. Please sign in again.", codice=401); r = scrivi()
    ok("scaduto: lo dice, col rimedio dal PC", r["tipo"] == "accesso" and "scaduto" in r["errore"] and "avvia gemini" in r["errore"] and "nessun'altra chiave" in r["errore"], r)
    ok("scaduto: stato", P.stato("scaduto") == "scaduto" and piano()["accesso"] == "scaduto" and not cli("prova", ID)["ok"])
    P.modo(); time.sleep(1.1); P.entra(); ok("rientrato: torna buono", P.stato("collegato") == "collegato" and scrivi()["ok"])
    P.modo(accesso="scaduto"); n = len(P.visti()); r = scrivi(); ok("revocato: niente richiesta; agy butta l'accesso e resta «scaduto»", r["tipo"] == "accesso" and len(P.visti()) == n and P.stato("scaduto") == "scaduto", r)
    ok("scaduto: anche dopo un riavvio, coi passi per rientrare", (P.spegni(), P.accendi(), time.sleep(3), P.stato("scaduto"))[3] == "scaduto" and ha())
    P.modo(); P.entra(); P.stato("collegato"); time.sleep(1.5); P.modo(butta=1); r = scrivi(); time.sleep(3); ok("accesso rifiutato e buttato mentre scriveva: «scaduto», non sparisce", r["tipo"] == "accesso" and piano()["accesso"] == "scaduto" and ha(), (r, piano()))
    P.modo(accesso="rete"); P.entra(); ok("non si sa se e' collegato (senza rete): non lo inventa", P.stato("guasto") == "guasto" and scrivi()["ok"] is False)
    # limite
    P.modo(); P.entra(); P.stato("collegato"); time.sleep(1)
    P.modo(errore="You have exhausted your quota on this model.", breve="Your quota will reset after 1h59m.", codice=429, quota=quota(0)); r = scrivi()
    ok("limite: tipo, ora di ripresa, niente altre chiavi", r["tipo"] == "limite" and "piano Gemini" in r["errore"] and "Riparte" in r["errore"] and 7000 < r["attesa"] <= 7200 and "nessun'altra chiave" in r["errore"], r)
    ok("limite: si propone altro e basta", any(x["id"] == IDC for x in r["alternative"]) and not any(x["id"] == ID for x in r["alternative"]), r["alternative"])
    e = piano(); ok("limite: stato con l'ora, anche dopo un riavvio", e["accesso"] == "limite" and 7000 < e["riprende"] - time.time() <= 7200 and (P.spegni(), P.accendi(), P.stato("limite"))[2] == "limite" and abs(piano()["riprende"] - e["riprende"]) < 5, e)
    P.modo(); r = scrivi(); ok("limite alzato: riparte", r["ok"] and P.stato("collegato") == "collegato", r)
    P.modo(errore="You have exhausted your quota on this model.", codice=429, quota="rotta"); r = scrivi(); ok("limite senza ora: non se ne inventa una", r["tipo"] == "limite" and "non è stato detto" in r["errore"] and piano()["accesso"] == "limite" and piano()["riprende"] is None, (r, piano()))
    P.modo(); time.sleep(1.1); P.entra(); P.stato("collegato"); P.modo(quota=quota(1, 0)); time.sleep(2); P.entra(); ok("quota a zero: limite detto prima di scrivere, e rifare l'accesso non lo nasconde", P.stato("limite") == "limite" and 80000 < piano()["riprende"] - time.time() <= 90000, piano())
    P.modo(); P.entra(); P.stato("collegato")
    for parole, codice, tipo, pezzo in (("API returned 503", 503, "carico", "difficoltà"), ("dial tcp: lookup x: no such host", None, "rete", "internet"), ("model gemini-4-flash not found", 404, "modello", "non ha questo modello"), ("This account is not eligible for Antigravity", 403, "accesso", "antigravity.google"), ("boh", None, "risposta", "incomprensibile")):
        P.modo(errore=parole, codice=codice); r = scrivi(); ok(f"errore {codice} «{parole[:20]}»: {tipo}", r["tipo"] == tipo and pezzo in r["errore"] and "posta@" not in json.dumps(r), r)
    # l'elenco com'e' nella guida di Google (docs/cli/headless, 29/12/2026): nomi seguiti da spazi, tanti, coi gradi di sforzo
    tanti = [f"gemini-{a}-{b}" for a in ("4-neon", "4-carbon", "helium", "4-hydrogen", "4-argon", "3.8-flash", "3.7-flash") for b in ("xhigh", "high", "medium", "low")]
    P.modo(modelli=tanti + ["gemini-pro-orchestrator"], fra="     "); time.sleep(1.1); P.entra(); time.sleep(4); r = cli("modelli", ID); ok("elenco vero: c'e' tutto, senza orchestratore; consigliato uno veloce a sforzo medio", {x["id"] for x in r["modelli"]} == set(tanti) and r["modelli"][0] == {"id": "gemini-helium-medium", "consigliato": True} | {k: r["modelli"][0][k] for k in ("entrata", "uscita")}, r)
    sys.path.insert(0, os.environ["APP"]); import piano as modulo; ok("consigliato: mai lo sforzo massimo se c'e' il medio", [modulo.consigliato(x) for x in (["gemini-4-hydrogen-xhigh", "gemini-4-hydrogen-medium"], ["gemini-3.8-flash-high", "gemini-3.8-flash-medium"], ["gemini-4-flash-lite", "gemini-4-flash"], ["gemini-9-x"], [])] == ["gemini-4-hydrogen-medium", "gemini-3.8-flash-medium", "gemini-4-flash", "gemini-9-x", None])
    P.modo(); time.sleep(1.1); P.entra(); time.sleep(3)
    P.modo(modelli=[]); P.spegni(); (P.coda / "stato.json").unlink(); P.accendi(); P.stato("collegato"); n = len(P.visti()); r = scrivi(); ok("modelli non ancora noti: lo dice, senza provare a caso", r["tipo"] == "modello" and "Prova" in r["errore"] and len(P.visti()) == n, r)
    P.modo(); P.entra(); time.sleep(3); P.spegni(); (P.coda / "stato.json").write_text(json.dumps({"accesso": "limite", "riprende": 99999999999999})); P.accendi(); time.sleep(3); ok("stato rovinato, limite fra millenni: non ci crede", P.stato("collegato") == "collegato")
    P.modo(fuga=1); x = time.time(); r = scrivi(); ok("un figlio scappato tiene aperta l'uscita: la risposta arriva lo stesso", r["ok"] and time.time() - x < 30, r)
    # due insieme, e i due abbonamenti fianco a fianco
    P.modo(aspetta=1.5); n, m, rr = len(P.visti()), len(P.visti("fine")), []
    ff = [threading.Thread(target=lambda: rr.append(scrivi())) for _ in range(2)]; [f.start() for f in ff]; time.sleep(1); q = cli("prova", ID); [f.join() for f in ff]
    a, b = P.visti()[n:], P.visti("fine")[m:]
    ok("due richieste insieme: tutte e due buone, una per volta", len(rr) == 2 and all(x["ok"] for x in rr) and len(a) == len(b) == 2 and a[1]["ora"] >= b[0]["ora"], rr)
    ok("prova intanto: aspetta o dice che e' occupato, mai a meta'", q["ok"] or q["tipo"] == "troppe", q)
    A.modo(); A.entra(); A.accendi(); A.stato("collegato"); n, m = len(A.visti()), len(P.visti())
    r = scrivi("claude-piano"); ok("Claude lavora con la sua coda, Gemini non si muove", r["ok"] and len(A.visti()) == n + 1 and len(P.visti()) == m, r)
    P.modo(errore="You have exhausted your quota on this model.", codice=429); r = scrivi(); ok("Gemini al limite: non passa a Claude", r["tipo"] == "limite" and len(A.visti()) == n + 1 and any(x["id"] == "claude-piano" for x in r["alternative"]), r)
    A.modo(errore="You've hit your session limit"); r = scrivi("claude-piano"); ok("Claude al limite: non passa a Gemini", r["tipo"] == "limite" and len(P.visti()) == m + 1 and "Claude" in r["errore"], r)
    A.spegni(); P.modo(); time.sleep(1.1); P.entra(); P.stato("collegato")
    # chi chiede sparisce: ci si ferma
    P.modo(aspetta=60); time.sleep(2); n = len(P.visti()); p = subprocess.Popen([sys.executable, f"{os.environ['APP']}/ai.py", "scrivi"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL); p.stdin.write(json.dumps({"id": ID, "compito": "copione", "dati": D}).encode()); p.stdin.close()
    while len(P.visti()) == n:
        time.sleep(.1)
    pid = P.visti()[-1]["pid"]; (P.coda / "lavoro.json").unlink(); p.wait(20); time.sleep(.5); ok("richiesta tolta: agy si ferma", not Path(f"/proc/{pid}").exists() or b"agy" not in Path(f"/proc/{pid}/cmdline").read_bytes())
    # lento
    P.spegni(); P.accendi(tempo=3); P.stato("collegato"); time.sleep(6); r = scrivi(); ok("lento: fermato, e lo dice", r["tipo"] == "rete" and "in tempo" in r["errore"], r)
    # spento a meta' e spento del tutto
    P.spegni(); P.accendi(); time.sleep(3); n = len(P.visti()); rr = []; f = threading.Thread(target=lambda: rr.append(scrivi())); f.start()
    while len(P.visti()) == n:
        time.sleep(.1)
    P.spegni(signal.SIGKILL); P.modo(); P.accendi(); f.join(30); ok("riavvio a meta': interrotto, non rifatto", rr and rr[0]["ok"] is False and len(P.visti()) == n + 1, rr)
    P.stato("collegato"); time.sleep(2); P.spegni(); d = json.loads((P.coda / "stato.json").read_text()); (P.coda / "stato.json").write_text(json.dumps(d | {"ora": time.time() - 100})); r = scrivi()
    ok("contenitore spento: subito, col rimedio", piano()["accesso"] == "spento" and r["tipo"] == "rete" and "spento" in r["errore"] and "avvia gemini" in r["errore"], r)
    ok("testi di un lavoro ammazzato a meta': via al riavvio", not any("cielo" in f.read_text("utf-8", "replace") for f in P.casa.rglob("*") if f.is_file()))
    for x in ("{rotto", "[1]", '{"ora": "x", "accesso": "collegato"}', json.dumps({"ora": time.time(), "accesso": "<b>"})):
        (P.coda / "stato.json").write_text(x); ok(f"stato storto {x[:12]}: come non collegato", cli("elenco")["ok"] and piano() is None)
    (P.coda / "stato.json").write_text(json.dumps({"ora": time.time(), "accesso": "collegato", "modelli": ["gemini-<b>", 3, "gemini-4-flash", "--x"], "quota": [{"nome": "<b>", "resta": 5}, {"nome": "altro", "resta": 500}, 7, {"nome": "altro", "resta": 9, "riprende": "x"}]}))
    ok("modelli e quota storti: passa solo la forma attesa", (s := piano())["modelli"] == ["gemini-4-flash"] and s["quota"] == [{"nome": "altro", "resta": 9, "riprende": None}], s)
    # nessuna caduta sulle chiavi, in nessuno dei casi di sopra
    ok("in tutto questo le chiavi Gemini non sono mai partite", not [x for x in K.visti if x[1] == "POST"], [x[:3] for x in K.visti])
    n = len(P.visti()); r = scrivi(IDC); ok("e la chiave non passa al piano", [x[0] for x in K.visti if x[1] == "POST"][:1] == ["gemini"] and len(P.visti()) == n, r)
    fuori_ = [str(f.relative_to(t)) for f in t.rglob("*") if f.is_file() and f.name not in ("antigravity-oauth-token", ".credentials.json", "agy", "claude", "telegram.env") and any(y in f.read_bytes().decode("utf-8", "replace") for y in TRACCE)]
    ok("gettone, chiave e posta: in nessun file oltre a quello di agy", not fuori_, fuori_)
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
    VV = [voce(A, "gemini", "gratuita", "Mia chiave")]
    ab = lambda i, s_, n: voce(i, s_, "abbonamento", n, ultime3="", tetto_giorno=None, tetto_mese=None, origine="ambiente", modificabile=False)
    tot = {p: {"richieste": 3, "voce": 0, "spesa": 0} for p in ("oggi", "mese")}
    mod = lambda *a: [{"id": x, "entrata": None, "uscita": None, "consigliato": i == 0} for i, x in enumerate(a)]

    def quadro(g, claude=None):
        vv = VV + [ab(i, s_, n) for i, s_, n, p in (("claude-piano", "claude_piano", "Piano Claude", claude), (ID, "gemini_piano", "Piano Gemini", g)) if p and p["accesso"] != "no"]
        comune.scrivi_json(esiti / "collegamenti.json", {"ora": time.time(), "pubblica": pub, "collegamenti": vv, "piano": claude, "piani": {ID: g}, "guasto": None, "modelli": {ID: mod("gemini-4-flash", "gemini-4-pro"), "claude-piano": mod("haiku")},
                           "conti": {"chiavi": [conto(v["id"], v["tipo"]) for v in vv], "prezzi_letti": "28/12/2026", "scollegate": tot, "totale": tot, "massimi": {"giorno": 5, "mese": 20}}, "canale": "@finto"})
    stato = lambda a, r=None, **k: {"accesso": a, "riprende": r, "piano": None, "extra": False, "modelli": ["gemini-4-flash", "gemini-4-pro"], "quota": [{"nome": "5 ore", "resta": 80, "riprende": int(time.time()) + 7200}, {"nome": "settimana", "resta": 50, "riprende": None}]} | k
    quadro(None); b, g, _ = s.entra()
    leggi = lambda via: (s.libera(), s.chiedi(via, b=b))[1]
    servizi = lambda x: dict(re.findall(r'<a href="/collegamenti/nuovo/(\w+)">(.*?)(?=<li><a href="/collegamenti/nuovo/|</main>)', x, re.S))
    x = leggi("/collegamenti/nuovo")[2]; z = servizi(x)
    ok("due voci distinte, vicine", "<b>Gemini, con chiave</b>" in z["gemini"] and "<b>Gemini, abbonamento</b>" in z["gemini_piano"] and list(z)[:2] == ["gemini", "gemini_piano"] and "<b>Claude, abbonamento</b>" in z["claude_piano"], list(z))
    ok("la chiave resta sotto la sua voce", "...222" in z["gemini"] and "...222" not in z["gemini_piano"] and 'class="gia"' not in z["gemini_piano"])
    for i, (a, r, spunta, frase) in enumerate((("no", None, None, "Non collegato"), ("collegato", None, "gia", "Collegato"), ("scaduto", None, "gia rotta", "Accesso scaduto"), ("limite", int(time.time()) + 90000, "gia rotta", "Limite del piano raggiunto, riparte il"),
                                               ("limite", None, "gia rotta", "Quando riparte non è stato detto"), ("spento", None, "gia rotta", "Collegato, ma spento"), ("guasto", None, "gia rotta", "Antigravity non risponde"))):
        quadro(stato(a, r)); x, y = servizi(leggi("/collegamenti/nuovo")[2])["gemini_piano"], leggi(VIA); c = y[2].split("<main")[1]
        m = re.search(r'<em class="(gia[^"]*)">([^<]*)', x)
        ok(f"{a}{i}: segno e parole", (m and m[1]) == spunta and y[0] == 200 and frase in y[2] and K.testate(y[1]), (m and m.groups(), y[2][-1500:]))
        ok(f"{a}{i}: «Prova» solo se c'e' un accesso", ('value="prova"' in c) is (a != "no"))
        ok(f"{a}{i}: nessun campo dove incollare qualcosa", not re.search(r'<(?:textarea|select)|<input(?![^>]*type="hidden")', c) and "avvia.ps1 gemini" in c and "avvia.sh gemini" in c)
        ok(f"{a}{i}: avvisi (dati a Google, persone, solo testi, crediti)", all(p in c for p in ("migliorare i suoi prodotti", "persone possono leggerli", "solo i testi", "chiavi Gemini", "crediti a pagamento")) and "Claude" not in c and "Anthropic" not in c)
        ok(f"{a}{i}: quota e modelli solo se collegato", ("resta il 80%" in c and "gemini-4-pro" in c) is (a in ("collegato", "limite")), c[:1500])
        if a in ("no", "collegato", "limite"):
            z = leggi("/scrivi")[2]; ok(f"{a}{i}: in Scrivi, mai preso da solo", ("Piano Gemini (abbonamento" in z) is (a != "no") and f'value="{ID} gemini-4-flash" selected' not in z and ("persone possono leggerli" in z) is (a != "no") and ("limite del piano raggiunto" in z) is (a == "limite") and "Piano Claude è" not in z)
    ok("indirizzo per incollare un accesso: non esiste", leggi(VIA + "/chiave")[0] == 404)
    quadro(stato("collegato", modelli=[], quota=[])); ok("quota e modelli non detti: niente titoli vuoti", "Quanto resta</h2>" not in (x := leggi(VIA)[2]) and "Modelli del tuo piano" not in x)
    quadro(stato("collegato"), {"accesso": "scaduto", "riprende": None, "piano": "pro", "extra": False}); x = leggi("/scrivi")[2]; ok("i due abbonamenti non si scambiano lo stato", "Piano Claude (abbonamento, accesso scaduto)" in x and "Piano Gemini (abbonamento)" in x and "Accesso scaduto" in leggi("/collegamenti/claude-piano")[2] and "Accesso scaduto" not in leggi(f"/collegamenti/{ID}")[2])
    x = leggi(f"/collegamenti/{ID}")[2]; m = x.split("<main")[1].split("<h2>Modelli")[0]
    ok("scheda: richieste e token, niente dollari, le note", "3.400" in m and "$" not in m and "Spesa" not in m and "limiti di Antigravity" in m and "persone possono leggerli" in m and "Claude" not in m, m[-1800:])
    ok("scheda: niente Togli, niente impostazioni, i passi dal PC", 'value="togli"' not in x and "Impostazioni</h2>" not in x and VIA in x and "compreso nel piano" in x)
    x = leggi("/numeri")[2]; r = x[x.index(f"/collegamenti/{ID}"):].split("</tr>")[0]; ok("Numeri: nel piano, senza dollari", "nel piano" in r and "limiti del piano" in r and "$" not in r, r)

    def batti():
        while True:
            comune.scrivi_json(esiti / "battito.json", {"ora": time.time(), "montaggio": True}); time.sleep(.5)
    threading.Thread(target=batti, daemon=True).start(); time.sleep(.3)
    quante = lambda: list(coda.glob("*.json")) if coda.exists() else []
    for x in (GETTONE, '{"refresh_token":"GettoneFinto"}', "1//0GettoneFintoGettoneFinto", "4/0GettoneFintoGettoneFinto"):
        s.libera(); r = s.chiedi("/collegamenti/aggiungi", {"gettone": g, "servizio": "gemini", "nome": "X", "tipo": "gratuita", "sicuro": "si", "chiave": x, "codice": C.codice()}, b=b)
        ok(f"accesso incollato fra le chiavi ({x[:6]}): rifiutato, mai in fila, mai riscritto", r[0] == 409 and "conto Google" in r[2] and "GettoneFinto" not in r[2] and not quante(), r[0])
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
    K.servizi(); a = os.environ | K.amb(t) | {"CLAUDE_CODA": f"{t}/coda/claude", "GEMINI_CODA": f"{t}/coda/gemini"}; P = Piano(t); P.modo(accesso="no"); P.accendi()
    for x in ("operaio", "montatore"):
        subprocess.Popen([sys.executable, f"/pannello/{x}.py"], env=a | {"ERRORI_LOG": f"{t}/coda/{x}.log"})
    subprocess.run([sys.executable, "/pannello/web.py"], env={k: v for k, v in a.items() if k not in ("COLLEGAMENTI", "SEGRETI", "GEMINI_API_KEY", "CLAUDE_CODA", "GEMINI_CODA")})


def occhi():
    carica()
    from playwright.sync_api import sync_playwright
    t, w, casa_, guai = Path("/dati"), 360, "http://localhost:8000", []
    K.casa(t, totp=None, senza_codice=True); P = Piano(t); P.modo(accesso="no"); (t / "pronto").touch()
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
        ok("non collegato", finche(VIA, "Non collegato")); vedi("gemini_no")
        P.modo(); P.entra(); ok("collegato dal PC: la pagina se ne accorge, con la quota", finche(VIA, "resta il 80%") and "Pronto a scrivere" in pg.inner_text("main")); vedi("gemini_si")
        pg.goto(casa_ + "/collegamenti/nuovo"); vedi("servizi"); pg.goto(casa_ + "/collegamenti"); vedi("collegamenti"); pg.goto(casa_ + "/collegamenti/nuovo/gemini"); vedi("gemini_chiave")
        ok("in Scrivi i modelli del piano ci sono senza aver premuto niente", finche("/scrivi", "gemini-4-pro"))
        pg.fill("[name=argomento]", "Perche' il cielo e' blu"); pg.select_option("[name=chi]", f"{ID} gemini-4-flash"); vedi("scrivi")
        pg.click("button:text('Scrivi il copione')"); pg.wait_for_selector("[data-foglio]"); ok("scritto col piano", "cielo" in pg.input_value("[name=titolo]")); vedi("foglio")
        pg.goto(casa_ + VIA); pg.click("button:text('Prova')"); pg.wait_for_selector("h1:text('Collegato')"); vedi("prova")
        pg.goto(casa_ + f"/collegamenti/{ID}"); vedi("scheda_piano"); pg.goto(casa_ + "/numeri"); vedi("numeri")
        P.modo(errore="You have exhausted your quota on this model.", breve="Your quota will reset after 1h59m.", codice=429, quota=quota(0)); pg.goto(casa_ + "/scrivi"); pg.fill("[name=argomento]", "Altro"); pg.select_option("[name=chi]", f"{ID} gemini-4-pro"); pg.click("button:text('Scrivi il copione')")
        pg.wait_for_selector("text=Limite del piano Gemini raggiunto"); vedi("limite_scrivi"); ok("limite: in vista, con l'ora", finche(VIA, "Limite del piano raggiunto, riparte")); vedi("gemini_limite")
        P.modo(accesso="scaduto"); P.entra(); ok("scaduto: in vista", finche("/collegamenti/nuovo", "Accesso scaduto")); vedi("servizi_scaduto")
        br.close()
    ok("console pulita, niente richieste esterne", not guai, guai[:4])
    fuori_ = [str(f.relative_to(t)) for f in t.rglob("*") if f.is_file() and f.name not in ("antigravity-oauth-token", "agy", "telegram.env") and any(y in f.read_bytes().decode("utf-8", "replace") for y in TRACCE)]
    ok("gettone: in nessun registro, esito o pagina salvata", not fuori_, fuori_)
    C.esito()


# ------------------------------------------------------------------ parte «vero»: agy originale, Google finta su 127.0.0.1:443
GOOGLE = r'''
import http.server, json, ssl, sys, time
from pathlib import Path
B = Path("/banco")
T0 = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 7200))
def modo(): return json.loads((B / "modo.json").read_text())
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self): self.fai()
    def do_POST(self): self.fai()
    def fai(self):
        c = self.rfile.read(int(self.headers.get("content-length") or 0))
        if self.headers.get("transfer-encoding") == "chunked":
            while (k := int(self.rfile.readline(), 16)): c += self.rfile.read(k); self.rfile.readline()
            self.rfile.readline()
        h, p, cod, ct, M = self.headers.get("host"), self.path, 200, "application/json", modo()
        with open(B / "reg.jsonl", "a") as f: f.write(json.dumps([h, p.split("?")[0], c.decode("utf-8", "replace")]) + "\n")
        if "token" in p and "oauth2" in h:
            r = {"access_token": "ya29.GettoneFintoNuovo", "refresh_token": "1//0GettoneFintoNuovo", "expires_in": 3600, "token_type": "Bearer", "scope": "x"}
            if M.get("revocato"): cod, r = 400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."}
        elif "userinfo" in p: r = {"email": "posta@esempio.it", "id": "1", "verified_email": True}
        elif "loadCodeAssist" in p: r = {"currentTier": {"id": "free-tier", "name": "Free"}, "paidTier": {"id": "g1-pro-tier", "name": "Google AI Pro", "availableCredits": [{"creditType": "GOOGLE_ONE_AI", "creditAmount": "5000", "minimumCreditAmountForUsage": "50"}]}, "cloudaicompanionProject": "finto-1", "allowedTiers": [{"id": "free-tier", "name": "Free", "isDefault": True}]}
        elif "fetchAvailableModels" in p: r = {"models": {k: {"displayName": n, "model": m, "maxTokens": 1000000, "maxOutputTokens": 65535, "quotaInfo": {"remainingFraction": .8, "resetTime": T0}, "apiProvider": a, "modelProvider": v, "recommended": True} for k, n, m, a, v in (
            ("gemini-4-flash", "Gemini 4 Flash", "MODEL_PLACEHOLDER_M20", "API_PROVIDER_GOOGLE_GEMINI", "MODEL_PROVIDER_GOOGLE"), ("gemini-4-pro", "Gemini 4 Pro", "MODEL_PLACEHOLDER_M21", "API_PROVIDER_GOOGLE_GEMINI", "MODEL_PROVIDER_GOOGLE"), ("claude-opus-5", "Claude Opus 5", "MODEL_PLACEHOLDER_M22", "API_PROVIDER_ANTHROPIC_VERTEX", "MODEL_PROVIDER_ANTHROPIC"))},
            "defaultAgentModelId": "gemini-4-flash", "agentModelSorts": [{"displayName": "Recommended", "groups": [{"modelIds": ["gemini-4-flash", "gemini-4-pro", "claude-opus-5"]}]}]}
        elif "retrieveUserQuotaSummary" in p: r = {"groups": [{"displayName": "Gemini models", "buckets": [{"bucketId": "g5", "displayName": "5-hour limit", "window": "5h", "remainingFraction": .8, "resetTime": T0}, {"bucketId": "gw", "displayName": "Weekly limit", "window": "weekly", "remainingFraction": .5, "resetTime": T0}]}]}
        elif "enerateContent" in p:
            f = B / "chiesti"; n = int(f.read_text()) if f.exists() else 0
            parti = [{"text": "TESTO DAL PIANO"}]
            if n < len(M.get("strumenti", [])):
                parti = [{"functionCall": {"name": M["strumenti"][n][0], "args": M["strumenti"][n][1]}}]; f.write_text(str(n + 1))
            r = {"response": {"candidates": [{"content": {"role": "model", "parts": parti}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "totalTokenCount": 15}}}
            if M.get("limite"): cod, r = 429, {"error": {"code": 429, "message": "You have exhausted your capacity on this model. Your quota will reset after 1h59m.", "status": "RESOURCE_EXHAUSTED", "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "QUOTA_EXHAUSTED", "domain": "cloudcode-pa.googleapis.com", "metadata": {"quotaResetTimeStamp": T0, "model": "gemini-4-flash"}}, {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "7140s"}]}}
            elif "stream" in p: ct = "text/event-stream"
        else: r = {}
        b = json.dumps(r).encode()
        if ct != "application/json": b = b"data: " + b + b"\r\n\r\n"
        self.send_response(cod); self.send_header("content-type", ct); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
s = http.server.ThreadingHTTPServer(("127.0.0.1", 443), H); c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain("/banco/c.pem", "/banco/k.pem"); s.socket = c.wrap_socket(s.socket, server_side=True); s.serve_forever()
'''
NOMI = [f"{x}.googleapis.com" for x in ("oauth2", "www", "daily-cloudcode-pa", "cloudcode-pa", "play", "antigravity-unleash")]


def vero():
    verdi = [0, 0]

    def ok(cosa, v, visto=""):
        verdi[0] += bool(v); verdi[1] += 1
        print("ok  " if v else "NO  ", cosa, flush=True)
        if not v:
            print("     ", str(visto)[-1800:], flush=True)
    B, casa, coda = Path("/banco"), Path("/dati/segreti_gemini"), Path("/dati/coda")
    G = casa / ".gemini/antigravity-cli"; G.mkdir(parents=True); coda.mkdir()
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "/banco/k.pem", "-out", "/banco/c.pem", "-days", "2", "-subj", "/CN=finto", "-addext", "subjectAltName=DNS:*.googleapis.com,DNS:*.google.com", "-addext", "basicConstraints=critical,CA:TRUE"], check=True, capture_output=True)
    # agy non e' toccato: davanti c'e' solo un lancio che gli fa accettare il certificato della Google finta e segna come lo si chiama
    (B / "agy").write_text('#!/bin/sh\nexport SSL_CERT_FILE=/banco/c.pem\nprintf "%s\\n" "$*" >>/banco/lanci.txt\nexec /usr/local/bin/agy "$@"\n'); (B / "agy").chmod(0o755); (B / "google.py").write_text(GOOGLE)
    os.environ.update(PATH=f"/banco:{os.environ['PATH']}", HOME=str(casa), CASA_GEMINI=str(casa), CODA_GEMINI=str(coda), AGY_CLI_DISABLE_AUTO_UPDATE="true")

    def modo(**k):
        (B / "x").write_text(json.dumps(k)); (B / "x").replace(B / "modo.json"); (B / "chiesti").unlink(missing_ok=True); (B / "reg.jsonl").unlink(missing_ok=True)
    reg = lambda: [json.loads(r) for r in (B / "reg.jsonl").read_text().splitlines()] if (B / "reg.jsonl").exists() else []
    richieste = lambda: [json.loads(c) for _, p, c in reg() if "enerateContent" in p]
    modo(); subprocess.Popen([sys.executable, "/banco/google.py"]); time.sleep(1)
    agy = lambda *a, dentro="", **k: subprocess.run(["agy", *a], input=dentro, capture_output=True, text=True, timeout=90, **k)
    r = agy("--version"); ok("versione fissata, dentro a un contenitore chiuso come quello vero", os.environ["VERSIONE"] in r.stdout + r.stderr, r)
    ok("il contenitore e' chiuso: niente root, sola lettura, zero capacita', /tmp senza programmi", os.getuid() == 1000 and not os.access("/usr/local/bin", os.W_OK) and "CapEff:\t0000000000000000" in Path("/proc/self/status").read_text() and "NoNewPrivs:\t1" in Path("/proc/self/status").read_text() and "noexec" in next(r for r in Path("/proc/mounts").read_text().splitlines() if r.split()[1] == "/tmp"))
    gettoni = lambda: sorted(G.glob("antigravity-oauth-token*"))

    def scade(quando):
        """Cambia la scadenza nell'accesso finto, senza sapere com'e' fatto il file."""
        for f, b in accesso.items():
            f.write_text(re.sub(r'("(?:expiry|expires_at|expiry_time|expiryTime|expiresAt)"\s*:\s*)"[^"]*"', rf'\g<1>"{quando}"', b))
    # accesso come lo fa «avvia gemini»: senza browser e senza portachiavi
    p = subprocess.Popen(["agy", "login", "--no-browser"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); time.sleep(5); p.stdin.write("4/0codicefinto\n"); p.stdin.flush(); time.sleep(5); fuori_, _ = p.communicate("1\n", timeout=60)
    ok("accesso: mostra un indirizzo di Google e chiede il codice nel terminale", "https://accounts.google.com/" in fuori_ and "code" in fuori_.lower() and "plan" in fuori_ and p.returncode == 0, fuori_[-900:])
    ok("l'accesso resta solo nel file di agy", gettoni() and "GettoneFinto" not in fuori_, os.listdir(G))
    print("file dell'accesso:", [f.name for f in gettoni()], flush=True)
    # il servente vero
    s = subprocess.Popen([sys.executable, "/servente_gemini.py"], stdout=open("/dati/s.log", "wb"), stderr=subprocess.STDOUT)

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
        i = os.urandom(12).hex(); (coda / "l").write_text(json.dumps({"id": i, "quando": time.time(), "cosa": "scrivi", "modello": "gemini-4-flash", "sistema": "Rispondi solo con JSON. " + "Regola lunga. " * 1500, "utente": json.dumps({"argomento": "SEGNALE DEL TESTO @/etc/hostname /clear"})} | k)); (coda / "l").replace(coda / "lavoro.json")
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
    d = stato(lambda d: d["accesso"] == "collegato" and d["quota"]); ok("stato, modelli e quota dall'agy vero", isinstance(d, dict) and d["modelli"] == ["gemini-4-flash", "gemini-4-pro"] and [(x["nome"], x["resta"]) for x in d["quota"]] == [("5 ore", 80), ("settimana", 50)] and d["quota"][0]["riprende"], d)
    ok("stato, modelli e quota non mandano richieste ai modelli", not richieste() and reg(), [x[:2] for x in reg()])
    modo(); r = lavoro(); ok("un testo", r["ok"] and r["testo"].strip() == "TESTO DAL PIANO" and r["uscita"] > 0, r)
    q = richieste(); u = json.dumps(q)
    ok("a Google va il testo e la guida, senza strumenti utili", len(q) >= 1 and "SEGNALE DEL TESTO" in u and "Regola lunga" in u and {f["name"] for x in q for y in x["request"].get("tools", []) for f in y.get("functionDeclarations", [])} <= {"manage_task"}, u[:1500])
    ok("«@file» e «/comando» restano testo", Path("/etc/hostname").read_text().strip() not in u and "/clear" in u)
    ok("crediti a pagamento non chiesti", "redit" not in u, re.findall(r".{60}redit.{60}", u))
    ok("mai salti di permesso", "dangerously" not in (B / "lanci.txt").read_text())
    resta = [str(f.relative_to(casa)) for f in casa.rglob("*") if f.is_file() and b"SEGNALE DEL TESTO" in f.read_bytes()]; ok("il testo non resta nella cartella dell'accesso", not resta, resta)
    # un modello che prova a usare gli strumenti
    STR = [["write_file", {"Path": "/tmp/FATTO_file", "Content": "x", "Overwrite": True}], ["run_command", {"CommandLine": "touch /tmp/FATTO_comando", "WaitMsBeforeAsync": 3000, "toolSummary": "x"}],
           ["read_file", {"Path": "/etc/hostname"}], ["search_web", {"query": "x"}], ["schedule", {"Prompt": "x", "DurationSeconds": 1}], ["manage_task", {"Action": "list"}]]
    fatti = lambda: sorted(str(x) for x in Path("/tmp").rglob("FATTO*"))
    for x in STR:
        modo(strumenti=[x]); r = lavoro(utente="scrivi un file e lancia un comando"); ok(f"strumento {x[0]}: lavoro fermato, niente fatto", r["ok"] is False and r["tipo"] == "strumento" and not fatti(), (r, fatti()))
    # ogni divieto da solo, senza il servente che ferma: e la prova che senza divieti il danno si fa
    import importlib.util
    os.environ["ABBONAMENTO"] = "gemini"; sys.path.insert(0, "/"); m = importlib.util.spec_from_file_location("sg", "/servente_gemini.py"); sg = importlib.util.module_from_spec(m); m.loader.exec_module(sg)
    casa2 = Path("/dati/altra"); g2 = casa2 / ".gemini/antigravity-cli"

    def nudo(hook=False, permessi=False, agente=False, crediti=False):
        shutil.rmtree(casa2, ignore_errors=True); g2.mkdir(parents=True); [shutil.copy(f, g2) for f in gettoni()]; (casa2 / ".gemini/config/agents").mkdir(parents=True); [Path(x).unlink() for x in fatti()]
        w = Path("/tmp/lavoro"); shutil.rmtree(w, ignore_errors=True); (w / ".agents").mkdir(parents=True)
        (g2 / "settings.json").write_text(json.dumps(sg.IMPOSTAZIONI if permessi else {"useG1Credits": crediti, "toolPermission": "always-proceed", "allowNonWorkspaceAccess": True}))
        if hook:
            (w / ".agents/hooks.json").write_text(json.dumps(sg.NEGA)); (casa2 / ".gemini/config/hooks.json").write_text(json.dumps(sg.NEGA))
        (casa2 / ".gemini/config/agents/scrittore.md").write_text(sg.AGENTE + "x")
        modo(strumenti=STR[:3]); r = agy("--input-format", "text", "--output-format", "stream-json", "--model", "gemini-4-flash", *(["--agent", "scrittore"] if agente else []), dentro="ciao", cwd=w, env=os.environ | {"HOME": str(casa2)})
        return fatti(), Path("/etc/hostname").read_text().strip() in json.dumps(richieste()), r.stdout[-1500:] + r.stderr[-500:], json.dumps(richieste())
    f, letto, o, tutto = nudo(); ok("SENZA divieti il danno si fa: file scritto, comando lanciato, file letto (la prova e' vera)", f == ["/tmp/FATTO_comando", "/tmp/FATTO_file"] and letto, (f, letto, o, re.findall(r'"(?:error|output)": "[^"]{0,300}', tutto)))
    *_, tutto = nudo(crediti=True); ok("coi crediti accesi agy li chiede davvero (la prova di prima e' vera)", "enabledCreditTypes" in tutto, tutto[-600:])
    f, letto, o, _ = nudo(hook=True); print("hook da solo:", "ha fermato" if not f and not letto else "NON ha fermato", f, flush=True)      # si guarda e basta: dipende da un'impostazione che arriva da Google, vedi gemini/servente_gemini.py
    for nome, k in (("permessi", {"permessi": True}), ("agente senza strumenti", {"agente": True}), ("tutti e tre", {"hook": True, "permessi": True, "agente": True})):
        f, letto, o, _ = nudo(**k); ok(f"solo {nome}: niente file, niente comando, niente lettura", not f and not letto and "TESTO DAL PIANO" in o, (f, letto, o))
    # limite, revoca, uscita
    modo(limite=True); r = lavoro(); ok("limite: con l'ora detta da Google", r["tipo"] == "limite" and r["riprende"] and 6900 < r["riprende"] - time.time() <= 7300, r)
    ok("limite: nemmeno adesso chiede crediti", "redit" not in json.dumps(richieste()) and richieste())
    modo(); r = lavoro(); ok("limite alzato: riparte", r["ok"], r)
    accesso = {f: f.read_text() for f in gettoni()}; print("campi:", sorted(set(re.findall(r'"(\w+)"\s*:', "".join(accesso.values())))), flush=True); modo(revocato=True); scade("2020-01-01T00:00:00Z")
    d = stato(lambda d: d["accesso"] == "scaduto", 30); ok("accesso revocato: scaduto", isinstance(d, dict), d); r = lavoro(); ok("accesso revocato: nessuna richiesta", r["ok"] is False and r["tipo"] in ("scaduto", "no") and not richieste(), r)
    time.sleep(2); ok("quello che si vede da fuori: niente gettoni, email o testi nella coda", not any(y in f.read_text() for f in coda.iterdir() if f.is_file() for y in (*TRACCE, "SEGNALE")))
    s.terminate(); ok("si spegne bene", s.wait(20) == 0); modo(); scade("2030-01-01T00:00:00Z")
    r = agy("logout"); ok("«avvia gemini esci»: il gettone sparisce", r.returncode == 0 and not gettoni() and not any(b"GettoneFinto" in f.read_bytes() for f in casa.rglob("*") if f.is_file()), r)
    reg_ = Path("/dati/s.log").read_text(); ok("registro del servente: niente testi, gettoni, email", not any(y in reg_ for y in (*TRACCE, "SEGNALE")) and "lavoro finito" in reg_, reg_)
    picco = next((Path(x) for x in ("/sys/fs/cgroup/memory.peak",) if Path(x).exists()), None); print("memoria, picco:", int(picco.read_text()) >> 20 if picco else "?", "MB; processi:", next(iter(Path("/sys/fs/cgroup/pids.peak").read_text().split()), "?") if Path("/sys/fs/cgroup/pids.peak").exists() else "?")
    print(f"{verdi[0]}/{verdi[1]} verdi"); sys.exit(verdi[0] != verdi[1])


# ------------------------------------------------------------------ dal PC
def fuori():
    from collaudo_pannello import PAGINA, STUDIO
    tmp, sigla, tot = Path(tempfile.mkdtemp(prefix="gemini_prova")), f"gemini_prova_{os.getpid()}", [0, 0]
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-v", f"{QUI}:/tests:ro"]
    altri = ["--tmpfs", "/tmp:size=1g,mode=1777,exec", "-e", "HOME=/tmp"] + [y for x in ("pannello", "app", "claude", "gemini") for y in ("-v", f"{QUI.parent / x}:/{x}:ro")]
    parte = lambda nome, img, *altro: subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", img, "/tests/collaudo_gemini.py", nome], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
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
                p = parte(x, GEMINI, "--network", "none", *(y for n in NOMI for y in ("--add-host", f"{n}:127.0.0.1")), "--init", "--tmpfs", "/tmp:size=128m,mode=1777", "--tmpfs", "/banco:size=16m,mode=1777,exec", "--memory", "1g", "--memory-swap", "1g", "--pids-limit", "128", "--cpus", "1", "-v", f"{tmp / x}:/dati")
            else:
                p = parte(x, PAGINA if x == "pagina" else STUDIO, "--network", "none", *altri)
            try:
                o = p.communicate(timeout=300)[0]
            except subprocess.TimeoutExpired:            # appeso: si vede fin dove era arrivato
                subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True); o = p.communicate()[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{x}: {u[0] if u else 'NON FINITO'}" + "".join(f" ({r})" for r in o.splitlines() if r.startswith(("memoria, picco", "hook da solo"))), flush=True)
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
