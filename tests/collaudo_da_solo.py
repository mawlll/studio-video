"""«Fai tutto», dal PC:  python tests/collaudo_da_solo.py  (circa tre minuti; stesse variabili di collaudo_pannello.py: PANNELLO_IMG, STUDIO, FOTO, PARTI).
LENTO=.3 dà a ogni contenitore di «occhi» solo quella parte di un processore e fa guardare la pagina in ritardo: rifà un PC carico.
Operaio, montatore, corsia, bozza.py e voce.py sono veri; Gemini, montaggio, immagini e YouTube sono finti (nel caso della moka immagini.py e' vero, con siti e AI finti). Cinque parti:
  catena, fermate   l'operaio vero con richieste in fila (senza rete)
  cestino           eliminare, rimettere, scadenza, spento a meta' (senza rete)
  pagina            cosa dice la pagina in ogni stato, e cosa lascia chiedere (senza rete)
  occhi             il compose vero su una copia finta, usato con un browser vero a 360 e 1200 px"""
import http.client, json, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time, types
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_pannello as P
from collaudo_pannello import PAGINA, PAROLA, STUDIO, accesso, ambiente, dati, esito, ok, parla
QUI = Path(__file__).resolve().parent
LENTO = os.environ.get("LENTO", "")
PAZIENZA = 120000             # ms: tetto delle attese nel browser, largo apposta. Chi arriva prima non aspetta
GRATIS, PAGA = "AIzaGratisFinta" + "g" * 20, "AIzaPagaFinta" + "p" * 20

# app/voce.py vera, con Gemini finto: `gemini` in uscite/ dice come si comporta
VOCE = r'''
import base64, io, json, os, pathlib, sys, time, types, urllib.error
U = pathlib.Path(os.environ.get("USCITE", "/uscite")); sys.path.insert(0, "/app")
class Risposta(io.BytesIO): pass
def tieni(passo):                    # fermo qui finche' il collaudo non ha visto questo passo: cosi' non conta quanto e' veloce il PC
    for _ in range(3000):
        if not (U / f"tieni_{passo}").exists(): return
        time.sleep(.1)
class RETE:
    @staticmethod
    def open(r, timeout=0):
        modo = (U / "gemini").read_text() if (U / "gemini").exists() else ""
        k = r.get_header("X-goog-api-key"); testo = json.loads(r.data)["contents"][0]["parts"][0]["text"]; paga = "Paga" in k
        def no(codice, x): raise urllib.error.HTTPError(r.full_url, codice, "no", {}, io.BytesIO(x.encode()))
        with open(U / "gemini.log", "a") as f: f.write(json.dumps([testo, "paga" if paga else "gratis", modo]) + "\n")
        if "finite" in modo and not paga or "tutte" in modo: no(429, '{"quotaId": "PerDay"} retry in 9000s')
        if "saldo" in modo: no(429, '{"error": {"message": "Your prepayment credits are depleted. Please go to AI Studio."}}')
        if "storto" in modo: no(400, "bad text")
        if "lenta" in modo: time.sleep(6 if "molto" in modo else 1.5)
        if "Seconda" in testo: tieni("voce")
        with open(U / "lette.log", "a") as f: f.write(testo + "\n")
        a = b"\1\0" * int(24000 * max(1, len(testo) / 14))
        return Risposta(json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(a).decode()}}]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 100}}).encode())
sys.modules["finta"] = types.SimpleNamespace(RETE=RETE)
s = open("/app/voce.py", encoding="utf-8").read(); assert s.count("from ai import RETE") == 1
exec(compile(s.replace("from ai import RETE", "from finta import RETE"), "/app/voce.py", "exec"), {"__name__": "__main__"})
'''
LAVORI = r'''
import json, os, sys, time
from pathlib import Path
U, io, a = Path(os.environ.get("USCITE", "/uscite")), Path(__file__).stem, sys.argv[1:]
modo = (U / io).read_text() if (U / io).exists() else ""
def tieni(passo):                    # fermo qui finche' il collaudo non ha visto questo passo: cosi' non conta quanto e' veloce il PC
    for _ in range(3000):
        if not (U / f"tieni_{passo}").exists(): return
        time.sleep(.1)
if a != ["stati"] and io not in ("statistiche", "consigli", "canale"):
    with open(U / "fatte.log", "a") as f: f.write(json.dumps([io, a]) + "\n")
if io == "studio":
    if modo == "rotto": print("scena 1/2: 1.0s", flush=True); time.sleep(1.5); sys.exit("ERRORE: scena 2: figura mancante foto.png")
    tieni("inizio")
    n = max(4, len(json.loads((Path(os.environ.get("PROGETTI", "/progetti")) / a[1] / "video.json").read_text("utf-8"))["scene"]))      # quattro, piu' l'invito finale quando c'e'
    for s in range(n): time.sleep({"lento": 3.5}.get(modo, .05)); s == 2 and tieni("scena"); print(f"scena {s + 1}/{n}: 1.0s", flush=True)
    tieni("unisco")
    time.sleep({"lento": 5}.get(modo, 0))
    o = U / a[1]; o.mkdir(exist_ok=True); vero = U / "modello.mp4"
    (o / "video.mp4").write_bytes(vero.read_bytes() if vero.exists() else b"video"); (o / "scheda.json").write_text(json.dumps({"titolo": json.loads((Path(os.environ.get("PROGETTI", "/progetti")) / a[1] / "video.json").read_text("utf-8"))["titolo"], "descrizione": "", "muto": False} | ({"vuote": [2]} if modo == "vuota" else {})))
    if (U / "modello.jpg").exists(): (o / "miniatura.jpg").write_bytes((U / "modello.jpg").read_bytes())
elif io == "youtube" and a[0] == "carica":
    if modo == "scollegato": sys.exit("ERRORE: non collegato: lancia prima «collega»")
    if modo == "punti": sys.exit("ERRORE: HttpError 403 quotaExceeded")
    o = U / a[1]; (o / "caricamento_in_corso").touch()
    for p in ("10%", "50%", "90%"): print(p, flush=True); time.sleep({"lento": 2}.get(modo, .1))
    tieni("carica")
    if modo == "caduta": sys.exit("ERRORE: ConnectionResetError  ")
    print("caricato PRIVATO: https://youtu.be/BBBBBBBBBB1", flush=True)
    (o / "caricato.json").write_text(json.dumps({"id": "BBBBBBBBBB1", "stato": "private", "fatti": ["miniatura", "sottotitoli"]})); (o / "caricamento_in_corso").unlink(); tieni("copertina"); time.sleep({"lento": 6}.get(modo, 0))
elif io == "youtube" and a[0] == "pubblica":
    c = U / a[1] / "caricato.json"; c.write_text(json.dumps(json.loads(c.read_text()) | {"stato": "public", "stato_ora": time.time()}))
elif io == "youtube" and a[0] == "privato":
    c = U / a[1] / "caricato.json"; c.write_text(json.dumps(json.loads(c.read_text()) | {"stato": "private", "stato_ora": time.time(), "messo_privato_da_qui": True}))
elif io == "canale": print('{"ok": false, "tipo": "rete", "errore": "Finto."}')
'''
# le immagini: `immagini` in uscite/ dice come va. «vera» = app/immagini.py vero, con siti e AI finti
IMMAGINI = r'''
import json, os, sys, time
from pathlib import Path
U, P, a = Path(os.environ.get("USCITE", "/uscite")), Path(os.environ.get("PROGETTI", "/progetti")), sys.argv[1:]
modo = (U / "immagini").read_text() if (U / "immagini").exists() else ""
with open(U / "fatte.log", "a") as f: f.write(json.dumps(["immagini", ["immagini", *a]]) + "\n")
if "rotto" in modo: print("20%", flush=True); time.sleep(1.2); sys.exit("ERRORE: disco: non si scrive nella cartella del progetto o in conti (OSError)")
def tieni(passo):                    # fermo qui finche' il collaudo non ha visto questo passo: cosi' non conta quanto e' veloce il PC
    for _ in range(3000):
        if not (U / f"tieni_{passo}").exists(): return
        time.sleep(.1)
casa = P / a[0]; d = casa / "immagini"; FOTO = (U / "modello.jpg").read_bytes() if (U / "modello.jpg").exists() else b"\xff\xd8\xff" + b"x" * 90
if "vera" in modo:
    import hashlib; sys.path.insert(0, "/app"); import ai, immagini
    def chiama(v, strada, corpo=None):
        s = corpo["system_instruction"]["parts"][0]["text"]; cosa = "cerca" if "parole per cercare" in s else "occhio"
        with open(U / "chieste.log", "a") as f: f.write(json.dumps([cosa, v["id"], v["tipo"]]) + "\n")
        if "muta" in modo: raise ai.Guasto("quota", "finite")
        dico = lambda d: {"candidates": [{"content": {"parts": [{"text": json.dumps(d)}]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 9, "candidatesTokenCount": 9}}
        if cosa == "occhio": return dico({"oggetto": "moka", "oggetto_en": "moka pot", "scena": "moka", "immagini": [{"n": i + 1, "vede": "una moka", "sbagliato": "", "voto": 9, "marchi": "no", "volti": "no", "x": 50, "y": 50} for i in range(sum("inlineData" in p for p in corpo["contents"][0]["parts"]))]})
        n = [x["n"] for x in json.loads(corpo["contents"][0]["parts"][0]["text"])["scene"]]
        return {"candidates": [{"content": {"parts": [{"text": json.dumps({"scene": [{"n": i, "vista": f"moka pot {i}, coffee cup", "vista_it": "caffettiera"} for i in n]})}]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 9, "candidatesTokenCount": 9}}
    def prendi(c, casa, i):
        b = FOTO + str(i).encode(); h = hashlib.sha256(b).hexdigest(); nome = f"s{i}_commons_{h[:8]}.jpg"; (casa / nome).write_bytes(b)
        return {k: c[k] for k in ("tipo", "fonte", "id", "titolo", "autore", "pagina", "licenza", "licenza_url", "credito", "secondi")} | {"file": nome, "larghezza": 900, "altezza": 1200, "byte": len(b), "sha256": h, "data": "2026-12-29"}
    immagini.CALMA, immagini.SUBITO = (0, 0), 0
    ai._chiama, immagini.prendi, immagini.miniatura, immagini.accese = chiama, prendi, lambda c: (FOTO, "jpg"), lambda: [("commons", None)]; immagini.montatore = lambda d, tempo: ({"ok": True, "apre": True}, None)       # qui il montatore e' finto e non apre niente
    def candidate(self, s, tt=None):
        p = immagini.sfondi.termini(self.d, s)[0][0]
        with open(U / "cercate.log", "a") as f: f.write(p + "\n")
        return [(120, {"tipo": "foto", "fonte": "commons", "id": p, "titolo": p, "autore": "Ada", "pagina": "https://commons.wikimedia.org/?curid=" + p[-1], "licenza": "CC0", "licenza_url": "", "credito": "", "secondi": 0, "mini": "x", "url": "x"}, p)]
    immagini.Passo.candidate = candidate
    immagini.main(a); sys.exit()
d.mkdir(exist_ok=True); f = d / "fonti.json"; x = json.loads(f.read_text()) if f.exists() else {"scene": {}}; (d / ".blocco").touch(); prima = json.dumps(x)
scene = [i for i, s in enumerate(json.loads((casa / "video.json").read_text("utf-8"))["scene"], 1) if s["tipo"] in ("titolo", "elenco")]
if "vuote" in modo: print("ATTENZIONE: Wikimedia saltata: non risponde")
if "--metti" in a:
    m = f"m{a[2]}_{int(time.time() * 1000) % 2 ** 32:08x}.jpg"; (d / m).write_bytes(FOTO); x["scene"][a[2]] = {"tipo": "foto", "fonte": "mio", "id": "sua", "mini": m, "controllata": True}; scene = []; f.write_text(json.dumps(x))
if "--vuote" in a: x["scene"] = {k: v for k, v in x["scene"].items() if v["tipo"] != "grafica" and int(k) not in ((json.loads((U / a[0] / "scheda.json").read_text()).get("vuote") or []) if (U / a[0] / "scheda.json").exists() else [])}
for n, i in enumerate(scene, 1):
    if str(i) not in x["scene"]:
        time.sleep(1.3 if "lento" in modo else .05); m = f"m{i}_{int(time.time() * 1000) % 2 ** 32:08x}.jpg"; (d / m).write_bytes(FOTO)
        x["scene"][str(i)] = {"tipo": "grafica", "perche": "niente di adatto"} if "vuote" in modo or "manca" in modo and i == 3 else {"tipo": "foto", "fonte": "commons", "id": str(i), "titolo": f"Foto {i}", "autore": "Ada", "licenza": "CC0", "pagina": f"https://commons.wikimedia.org/?curid={i}", "mini": m} | (
            {"controllata": False, "perche_no": "chiave"} if "cieche" in modo else {"controllata": True})
    if json.dumps(x) != prima: t = d / ".f.part"; t.write_text(json.dumps(x)); t.replace(f)
    print(f"{100 * n // len(scene)}%", flush=True)
    if n == 2: tieni("immagini")
(d / ".blocco").touch()
'''
FRASI = ["Prima frase da leggere.", "Seconda frase da leggere.", "Terza frase da leggere.", "Quarta frase da leggere."]


def copione(titolo="Come usare la moka", frasi=FRASI):
    return {"formato": "short", "lingua": "it", "titolo": titolo, "descrizione": "Un breve tutorial.", "tag": ["moka"], "scene": [{"tipo": "titolo", "titolo": f"Scena {i}", "sotto": "", "voce": x} for i, x in enumerate(frasi, 1)]}


def scritto(t, nome, frasi=FRASI, titolo="Come usare la moka"):
    (t / "progetti" / nome).mkdir(); (t / f"progetti/{nome}/video.json").write_text(json.dumps(copione(titolo, frasi)), "utf-8")
    return nome


def finti(t):
    (t / "segreti").mkdir(exist_ok=True); (t / "segreti/permesso.json").write_text("{}")      # canale collegato (finto): senza, da qui non si carica
    (t / "app").mkdir(); (t / "app/voce.py").write_text(VOCE, "utf-8"); (t / "app/immagini.py").write_text(IMMAGINI, "utf-8")
    [(t / "app" / f"{x}.py").write_text(LAVORI, "utf-8") for x in ("studio", "youtube", "tg", "canale", "statistiche", "consigli")]
    for x in ("ai", "bozza"):
        (t / f"app/{x}.py").write_text(f"import sys; sys.path.insert(0, '/app'); import {x}; sys.exit({x}.main({'sys.argv[1:]' if x == 'ai' else ''}))")


class Casa:
    """Una copia finta con operaio e montatore veri."""
    def __init__(self, **k):
        self.t = t = Path(tempfile.mkdtemp()); dati(t); finti(t); self.n = 0
        [(t / x).mkdir() for x in ("conti", "segreti_collegamenti")]
        self.amb = os.environ | ambiente(t) | {"COLLEGAMENTI": f"{t}/segreti_collegamenti", "SEGRETI": f"{t}/segreti", "CONTI": f"{t}/conti", "GEMINI_API_KEY": GRATIS, "GEMINI_API_KEY_PAGAMENTO": PAGA, "GEMINI_TETTO_GIORNO": "0.50",
                                              "OLLAMA_URL": "http://127.0.0.1:9", "ATTESA_MONTATORE": "10"} | k
        self.p = self.m = None

    def accendi(self, scade=0, **k):
        """`scade`: secondi dopo cui una richiesta e' vecchia, al posto della mezz'ora vera."""
        self.amb |= k
        presto = ["-c", f"import sys, runpy; sys.path.insert(0, '/pannello'); import comune; comune.SCADE = {scade}; runpy.run_path('/pannello/operaio.py', run_name='__main__')"]
        avvia = lambda x: subprocess.Popen([sys.executable, *(presto if scade and x == "operaio" else [f"/pannello/{x}.py"])], stdout=open(self.t / f"{x}.log", "ab"), stderr=subprocess.STDOUT, env=self.amb | {"ERRORI_LOG": f"{self.t}/coda/{x}.log"}, start_new_session=True)
        self.p, self.m = avvia("operaio"), self.m if self.m and self.m.poll() is None else avvia("montatore")
        fine = time.time() + 15
        while "operaio pronto" not in (self.t / "operaio.log").read_text("utf-8")[getattr(self, "letto", 0):] and time.time() < fine:
            time.sleep(.1)
        self.letto = len((self.t / "operaio.log").read_text("utf-8"))

    def uccidi(self):
        """Come un contenitore spento di colpo: muoiono anche i comandi partiti."""
        self.p.kill(); self.p.wait()
        for x in Path("/proc").iterdir():
            if x.name.isdigit() and f"{self.t}/app/".encode() in P._riga(x):
                try:
                    os.kill(int(x.name), 9)
                except ProcessLookupError:
                    pass

    def modo(self, che, x=""):
        (self.t / "uscite" / che).write_text(x)

    def chiedi(self, azione, nome, ai=None, **k):
        self.n += 1
        i, q = f"{time.time_ns():019d}-{self.n:016x}", self.t / "coda/richieste" / ("ai" if ai else "")
        (q / f"{i}.part").write_text(json.dumps({"azione": azione, "quando": time.time(), "dati": ai} if ai else {"azione": azione, "oggetto": nome, "quando": time.time(), "guardato": False} | k)); (q / f"{i}.part").rename(q / f"{i}.json")
        return i

    def json(self, f):
        for _ in range(40):
            try:
                return json.loads((self.t / f).read_text("utf-8"))
            except (OSError, ValueError):
                time.sleep(.05)
        return {}

    voci = property(lambda s: s.json("coda/esiti/registro.json").get("voci", []))
    righe = lambda s, f: (s.t / "uscite" / f).read_text("utf-8").splitlines() if (s.t / "uscite" / f).exists() else []
    fatte = property(lambda s: [json.loads(x) for x in s.righe("fatte.log")])
    lette = property(lambda s: s.righe("lette.log"))
    catena = lambda s, n: s.json("coda/esiti/catene.json").get("catene", {}).get(n) if (s.t / "coda/esiti/catene.json").exists() else None
    privato = lambda s, n: (s.t / f"uscite/{n}/caricato.json").exists() and s.json(f"uscite/{n}/caricato.json")["stato"] == "private"

    def aspetta(self, f, tempo=30):
        fine = time.time() + tempo
        while time.time() < fine:
            if x := f():
                return x
            time.sleep(.1)
        return None

    def voce(self, i, finito=True, tempo=30):
        return self.aspetta(lambda: next((v for v in self.voci if v["id"] == i and (not finito or v["stato"] != "in_corso")), None), tempo) or {"stato": "MAI", "testo": ""}
    ferma = lambda s, n, tempo=30: s.aspetta(lambda: (c := s.catena(n)) and c["stato"] == "ferma" and c, tempo) or {"perche": "NON FERMA", "passo": None}
    corso = lambda s, a, n: s.aspetta(lambda: next((v for v in s.voci if v["azione"] == a and v["oggetto"] == n and v["stato"] == "in_corso"), None))

    def passi(self, n):
        """I comandi partiti per quel video, in ordine."""
        return [x[1][0] for x in self.fatte if x[1][1:2] == [n]]

    def quante(self, *a):
        return sum(x[1][:len(a)] == list(a) for x in self.fatte)


def catena():
    c = Casa(); t = c.t
    scritto(t, "vecchio"); c.accendi(); time.sleep(5)
    ok("un progetto che c'era gia' non parte da solo all'accensione", not c.fatte and not c.lette and not c.catena("vecchio"))
    # dal salvataggio in poi, tutto da solo
    i = c.chiedi("salva", None, ai={"nome": "moka", "video": copione(), "base": None, "sopra": False, "parti": True})
    ok("salvato il copione: voce, immagini, montaggio, caricamento privato, da solo", bool(c.aspetta(lambda: c.privato("moka"))))
    ok(f"in ordine, una volta ciascuno {c.fatte}", [x[1] for x in c.fatte] == [["immagini", "moka"], ["monta", "moka"], ["carica", "moka"]] and c.lette == FRASI)
    ok("la risposta del salvataggio dice che e' partito", c.json(f"coda/esiti/ai/{i}.json")["risposta"].get("partito") is True)
    ok("finita: la catena non c'e' piu'", c.aspetta(lambda: c.catena("moka") is None) is True)
    v = next(v for v in c.voci if v["azione"] == "voce"); ok(f"voce con la chiave gratuita: spesa zero, contata {v.get('speso')} {v['testo']}", v.get("speso") == 0 and v["totale"] == 4 and v["stato"] == "fatto")
    time.sleep(3); ok("si ferma prima di pubblicare", c.privato("moka") and not c.quante("pubblica") and not any(x[0] == "tg" for x in c.fatte))
    n = len(c.fatte); i = c.chiedi("tutto", "moka"); ok("finito: «Fai tutto» non ricarica", c.voce(i)["stato"] == "rifiutata" and len(c.fatte) == n)
    i = c.chiedi("salva", None, ai={"nome": "solo_testo", "video": copione(), "base": None, "sopra": False, "parti": False}); c.aspetta(lambda: (t / "progetti/solo_testo/video.json").exists()); time.sleep(3)
    ok("«Salva soltanto»: non parte niente", len(c.fatte) == n and not c.catena("solo_testo") and len(c.lette) == 4)
    # doppio clic, e un progetto scritto prima
    a, b = c.chiedi("tutto", "vecchio"), c.chiedi("tutto", "vecchio"); c.aspetta(lambda: c.privato("vecchio"))
    ok("bottone premuto due volte: una catena sola", sorted(c.voce(x)["stato"] for x in (a, b)) == ["fatto", "rifiutata"] and c.quante("monta", "vecchio") == c.quante("carica", "vecchio") == 1 and len(c.lette) == 8)
    # ferma durante la voce: la lettura gia' chiesta si tiene
    c.modo("gemini", "lenta"); n = len(c.lette); scritto(t, "ferma1"); c.chiedi("tutto", "ferma1"); c.corso("voce", "ferma1"); c.aspetta(lambda: len(c.righe("gemini.log")) > n)
    ok("mentre lavora da solo, un montaggio a mano non passa", (w := c.chiedi("ferma", "ferma1")) and c.voce(w)["stato"] == "fatto")
    f = c.ferma("ferma1"); v = c.aspetta(lambda: next((v for v in c.voci if v["azione"] == "voce" and v["oggetto"] == "ferma1" and v["stato"] != "in_corso"), None))
    wav = len(list((t / "progetti/ferma1/voce").glob("*.wav"))); lette = len(c.lette) - n
    ok(f"Ferma durante la voce: si ferma, e la lettura chiesta resta {wav} {lette} {v and v['testo']}", "fermato tu" in f["perche"] and 1 <= wav == lette < 4 and v and "Fermato da te" in v["testo"])
    time.sleep(3); ok("fermo: non riparte", len(c.lette) - n == lette and not c.quante("monta", "ferma1"))
    vecchia = c.chiedi("tutto", "ferma1", quando=f["ora"] - 5); ok("bottone vecchio, di prima della fermata: non riparte", c.voce(vecchia)["stato"] == "rifiutata" and c.catena("ferma1")["stato"] == "ferma")
    c.modo("gemini"); c.chiedi("tutto", "ferma1"); c.aspetta(lambda: c.privato("ferma1")); ok("Riprendi: legge solo quello che manca", c.privato("ferma1") and len(c.lette) - n == 4)
    # ferma durante il montaggio
    c.modo("studio", "lento"); scritto(t, "ferma2", FRASI[:1]); c.chiedi("tutto", "ferma2"); c.corso("monta", "ferma2")
    ok("mentre lavora da solo: un montaggio o un caricamento a mano non passano", c.voce(c.chiedi("ferma", "nuovo"))["stato"] == "rifiutata")
    i = c.chiedi("salva", None, ai={"nome": "ferma2", "video": copione("Altro"), "base": "ferma2", "sopra": True, "parti": True})
    ok("salvare mentre lavora: no, e lo dice", (r := c.aspetta(lambda: next((v for v in c.json("coda/esiti/ai.json").get("voci", []) if v["id"] == i and v["stato"] != "in_corso"), None))) and r["stato"] == "errore" and "sto già lavorando" in r["testo"])
    j = c.chiedi("carica", "ferma2"); c.chiedi("ferma", "ferma2"); f = c.ferma("ferma2")
    ok("Ferma durante il montaggio: niente video, niente caricamento", f["passo"] == "monta" and c.voce(j)["stato"] == "rifiutata" and not (t / "uscite/ferma2/video.mp4").exists() and not c.quante("carica", "ferma2"))
    c.modo("studio"); c.modo("youtube", "lento"); n = len(c.lette); c.chiedi("tutto", "ferma2"); c.corso("carica", "ferma2")
    w = c.voce(c.chiedi("ferma", "ferma2")); c.aspetta(lambda: c.privato("ferma2"))
    ok("Ferma durante il caricamento: si lascia finire, e lo dice", w["stato"] == "rifiutata" and "resta privato" in w["testo"] and c.privato("ferma2") and len(c.lette) == n)
    # copione cambiato dopo un montaggio: si rifa' solo quello che serve
    c.modo("youtube"); scritto(t, "cambio", FRASI[:2]); c.modo("youtube", "scollegato"); c.chiedi("tutto", "cambio"); c.ferma("cambio"); n = len(c.lette)
    f = t / "progetti/cambio/video.json"; time.sleep(2.5); f.write_text(json.dumps(copione(frasi=[FRASI[0], "Frase nuova da leggere."])))
    ok("copione cambiato dopo il montaggio: a mano non si carica quello vecchio", (v := c.voce(c.chiedi("carica", "cambio")))["stato"] == "rifiutata" and "Prima va rimontato" in v["testo"] and c.quante("carica", "cambio") == 1)
    c.modo("youtube"); c.chiedi("tutto", "cambio"); c.aspetta(lambda: c.privato("cambio")); ok(f"copione cambiato: una lettura sola, rimontato {c.lette[n:]}", c.lette[n:] == ["Frase nuova da leggere."] and c.quante("monta", "cambio") == 2 and c.quante("carica", "cambio") == 2)
    # ---- le immagini dentro la catena
    # il caso vero: voce fatta, montato con le schede nude, mai caricato, copione senza parole da cercare
    M = "come_si_prepara_il_caffe"

    def nuda(nome):
        sys.path[:0] = [x for x in ("/app",) if x not in sys.path]; import voce
        scritto(t, nome); p, u = t / "progetti" / nome, t / "uscite" / nome; u.mkdir(); (p / "voce").mkdir(); (p / "voce/.blocco").touch()
        for x in FRASI:
            voce.file_di(p, copione(), x).write_bytes(b"RIFF" + x.encode())
        (u / "video.mp4").write_bytes(b"nudo"); (u / "scheda.json").write_text(json.dumps({"titolo": "Come usare la moka", "descrizione": "", "muto": False})); (u / "miniatura.jpg").write_bytes(b"\xff\xd8\xff"); (u / "sottotitoli.srt").write_text("1\n")
        [os.utime(x, (time.time() - 3600,) * 2) for x in (p / "video.json", *(p / "voce").iterdir())]; [os.utime(x, (time.time() - 3000,) * 2) for x in u.iterdir()]
        return p, u
    p, u = nuda(M); wav = {x.name: x.read_bytes() for x in (p / "voce").glob("*.wav")}; n, g = len(c.lette), len(c.righe("gemini.log")); c.modo("immagini", "vera")
    c.chiedi("tutto", M); c.aspetta(lambda: c.privato(M), 60); v = json.loads((p / "video.json").read_text("utf-8")); chi = [json.loads(x) for x in c.righe("chieste.log")]
    ok(f"moka gia' montata senza immagini: le cerca, rimonta, carica {c.passi(M)} {(c.catena(M) or {}).get('perche')}", c.passi(M) == ["immagini", "monta", "carica"] and c.privato(M) and (u / "video.mp4").read_bytes() != b"nudo")
    ok("la voce non si rifa': nessuna lettura, nessuna richiesta, stessi file", len(c.lette) == n and len(c.righe("gemini.log")) == g and {x.name: x.read_bytes() for x in (p / "voce").glob("*.wav")} == wav and not any(x["azione"] == "voce" and x["oggetto"] == M for x in c.voci))
    ok(f"parole da cercare: una richiesta sola, alla chiave gratuita {chi}", [x[0] for x in chi].count("cerca") == 1 and all(x[2] == "gratuita" for x in chi))
    ok(f"scritte nel copione, il resto uguale, e si cerca con quelle {c.righe('cercate.log')}", [s.pop("cerca", "") for s in v["scene"]] == [f"moka pot {i}, coffee cup" for i in range(1, 5)] and [s.pop("cerca_it", "") for s in v["scene"]] == ["caffettiera"] * 4 and v == copione() and c.righe("cercate.log") == [f"moka pot {i}" for i in range(1, 5)])
    ok("il copione di prima resta accanto", [json.loads(x.read_text("utf-8")) for x in p.glob("video.json.prima_*")] == [copione()] and not list(p.glob("*.part")))
    x = c.json(f"progetti/{M}/immagini/fonti.json")["scene"]; ok("quattro foto, tutte guardate dall'AI", len(x) == 4 and all(y["tipo"] == "foto" and y["controllata"] is True and y["voto"] == 9 for y in x.values()))
    # l'AI non risponde: si va dal testo, sempre con una richiesta sola
    p, u = nuda("moka_muta"); (t / "uscite/chieste.log").unlink(); [x.unlink() for x in (t / "conti").glob("ai_uso*")]; c.modo("immagini", "vera muta"); c.chiedi("tutto", "moka_muta"); f_ = c.ferma("moka_muta", 60); chi = [json.loads(x)[0] for x in c.righe("chieste.log")]
    ok(f"l'AI finita: parole dal testo, scene vuote, fermo prima del montaggio {chi} {c.righe('cercate.log')[4:]} {f_}", f_.get("attende") == "vuote" and c.passi("moka_muta") == ["immagini"] and (u / "video.mp4").read_bytes() == b"nudo" and not c.privato("moka_muta") and chi.count("cerca") == 1 and all(y["tipo"] == "grafica" and "non ha potuto controllare" in y["perche"] for y in c.json("progetti/moka_muta/immagini/fonti.json")["scene"].values()) and json.loads((p / "video.json").read_text("utf-8")) == copione() and set(c.righe("cercate.log")[4:]) == {"moka scena"})
    [x.unlink() for x in (t / "conti").glob("ai_uso*")]; c.modo("immagini", "vera"); v_ = c.voce(c.chiedi("immagini", "moka_muta", vuote=True)); c.aspetta(lambda: c.privato("moka_muta"), 60); ok(f"torna l'AI, «Riempi automaticamente»: piene, e riparte da solo {v_['testo']} {c.passi('moka_muta')} {c.catena('moka_muta')} {[(y['azione'], y['stato'], y['testo']) for y in c.voci if y['oggetto'] == 'moka_muta']}", c.aspetta(lambda: c.privato("moka_muta"), 60) and c.passi("moka_muta")[:2] == ["immagini"] * 2 and c.passi("moka_muta")[-2:] == ["monta", "carica"] and len(c.passi("moka_muta")) < 6 and ["immagini", ["immagini", "moka_muta", "--vuote"]] in c.fatte)
    # scelta buona, ma al montaggio il file non si apre: il video e' uscito con una scena vuota, quindi niente caricamento
    c.modo("studio", "vuota"); scritto(t, "rovinata"); c.chiedi("tutto", "rovinata"); f_ = c.ferma("rovinata", 60); v = next(v for v in c.voci if v["azione"] == "monta" and v["oggetto"] == "rovinata")
    ok(f"immagine che non si apre al montaggio: fermo prima del caricamento, e detto {c.passi('rovinata')} {v['testo']} {f_['perche']}", c.passi("rovinata")[-1] == "monta" and not c.privato("rovinata") and f_.get("attende") == "vuote" and "la scena 2 è vuota" in f_["perche"] and "non si apriva" in f_["perche"] and v["stato"] == "avvisi" and "scena vuota" in v["testo"])
    x = c.voce(c.chiedi("carica", "rovinata")); ok(f"nemmeno a mano senza conferma {x['testo']}", x["stato"] == "rifiutata" and "vuota" in x["testo"] and not c.privato("rovinata"))
    c.modo("studio"); time.sleep(2.2); v = c.voce(c.chiedi("immagini", "rovinata", vuote=True)); ok(f"riempita: rimonta e carica da solo {v['testo']} {(c.catena('rovinata') or {}).get('perche')} {c.passi('rovinata')}", c.aspetta(lambda: c.privato("rovinata"), 60) and c.passi("rovinata")[-3:] == ["immagini", "monta", "carica"])
    # niente di adatto: mai montare ne' caricare con una scena vuota
    c.modo("immagini", "vuote"); scritto(t, "nessuna"); c.chiedi("tutto", "nessuna"); f_ = c.ferma("nessuna"); time.sleep(2); v = next(v for v in c.voci if v["azione"] == "immagini" and v["oggetto"] == "nessuna")
    ok(f"nessuna immagine trovata: fermo, e detto {v['testo']} {f_}", c.passi("nessuna") == ["immagini"] and v["stato"] == "avvisi" and "0 su 4" in v["testo"] and "Attenzione, scena vuota" in f_["perche"] and f_.get("attende") == "vuote")
    c.modo("immagini", "manca"); scritto(t, "una_no"); c.chiedi("tutto", "una_no"); f_ = c.ferma("una_no"); time.sleep(1.5); ok(f"ne manca una: fermo anche per una, senza cercare in tondo {f_['perche']}", c.passi("una_no") == ["immagini"] and "la scena 3 è vuota" in f_["perche"])
    c.chiedi("tutto", "una_no"); c.aspetta(lambda: c.quante("immagini", "una_no") == 2); time.sleep(1.5); ok("«Fai tutto» un'altra volta: la ricerca, e se resta vuota si riferma", c.ferma("una_no").get("attende") == "vuote" and c.passi("una_no") == ["immagini"] * 2)
    v = c.voce(c.chiedi("immagini", "una_no", scena=3, materiale="x")); ok(f"materiale con un nome strano: rifiutata {v['testo']}", v["stato"] == "rifiutata"); v = c.voce(c.chiedi("immagini", "una_no", materiale="1" * 19 + "-" + "a" * 16)); ok("materiale senza scena: rifiutata", v["stato"] == "rifiutata")
    c.chiedi("immagini", "una_no", scena=3, materiale="1" * 19 + "-" + "a" * 16); ok(f"messa a mano: riparte da sola, voce e altre scene restano {c.passi('una_no')}", c.aspetta(lambda: c.privato("una_no")) and c.passi("una_no") == ["immagini"] * 3 + ["monta", "carica"] and ["immagini", ["immagini", "una_no", "--metti", "3", "1" * 19 + "-" + "a" * 16]] in c.fatte)
    # montato a mano con una scena vuota: caricare solo se qualcuno lo dice apposta
    scritto(t, "a_mano"); c.modo("immagini", "manca"); c.chiedi("tutto", "a_mano"); c.ferma("a_mano"); c.voce(c.chiedi("monta", "a_mano")); v = c.voce(c.chiedi("carica", "a_mano")); ok(f"caricare a mano con una scena vuota: no {v['testo']}", v["stato"] == "rifiutata" and "scena 3 è vuota" in v["testo"] and not c.privato("a_mano"))
    v = c.voce(c.chiedi("carica", "a_mano", vuote="si")); ok("un si' scritto male non vale", v["stato"] == "rifiutata"); v = c.voce(c.chiedi("carica", "a_mano", vuote=True)); ok(f"con la casella: si' {v['testo']}", v["stato"] in ("fatto", "avvisi") and c.privato("a_mano"))
    v = c.voce(c.chiedi("pubblica", "a_mano", guardato=True)); ok(f"pubblicare: anche li' ci vuole la casella {v['testo']}", v["stato"] == "rifiutata" and "vuota" in v["testo"])
    c.modo("immagini"); v = c.voce(c.chiedi("immagini", "a_mano", vuote=True)); time.sleep(2); ok(f"gia' su YouTube: si riempie, e da solo non ricarica niente {v['testo']}", v["stato"] in ("fatto", "avvisi") and c.quante("carica", "a_mano") == 1 and c.quante("monta", "a_mano") == 1)
    v = c.voce(c.chiedi("pubblica", "a_mano", guardato=True)); ok(f"online c'e' ancora la versione vuota: pubblicare chiede la casella {v['testo']}", v["stato"] == "rifiutata" and "vuota" in v["testo"])
    # passo saltato: spente, stile suo, nessuna scena adatta
    c.modo("immagini")
    for nome, altro in (("spente", {"immagini": False}), ("stile", {"stile": "a.css"}), ("solo_codice", {"scene": [{"tipo": "codice", "titolo": "x", "codice": "ls", "voce": FRASI[0]}]})):
        scritto(t, nome, FRASI[:1]); (t / f"progetti/{nome}/video.json").write_text(json.dumps(copione(frasi=FRASI[:1]) | altro)); (t / f"progetti/{nome}/a.css").touch(); c.chiedi("tutto", nome); c.aspetta(lambda: c.privato(nome)); ok(f"{nome}: passo saltato {c.passi(nome)}", c.passi(nome) == ["monta", "carica"] and c.privato(nome))
    # guasto vero: fermo li', col motivo, e «Riprendi» riparte da li'
    c.modo("immagini", "rotto"); scritto(t, "disco_no"); c.chiedi("tutto", "disco_no"); f = c.ferma("disco_no"); n = len(c.lette); ok(f"guasto vero: fermo alle immagini {f['perche']}", f["passo"] == "immagini" and "disco" in f["perche"] and c.passi("disco_no") == ["immagini"])
    c.modo("immagini"); c.chiedi("tutto", "disco_no"); ok("Riprendi: dalle immagini, senza rifare la voce", c.aspetta(lambda: c.privato("disco_no")) and len(c.lette) == n and c.passi("disco_no") == ["immagini", "immagini", "monta", "carica"])
    # Ferma mentre cerca: quello che c'e' resta
    c.modo("immagini", "lento"); scritto(t, "ferma3"); c.chiedi("tutto", "ferma3"); c.corso("immagini", "ferma3"); F3 = "progetti/ferma3/immagini/fonti.json"; c.aspetta(lambda: (t / F3).exists() and len(c.json(F3)["scene"]) >= 1)
    c.chiedi("ferma", "ferma3"); f = c.ferma("ferma3"); time.sleep(2); quante = len(c.json(F3)["scene"])
    ok(f"Ferma mentre cerca: fermo subito, {quante} restano", f["passo"] == "immagini" and "fermato tu" in f["perche"] and 1 <= quante < 4 and not c.quante("monta", "ferma3"))
    tieni = c.json(F3)["scene"]; c.modo("immagini"); c.chiedi("tutto", "ferma3"); c.aspetta(lambda: c.privato("ferma3")); ok("Riprendi: solo quelle che mancano", c.privato("ferma3") and all(c.json(F3)["scene"][k] == x for k, x in tieni.items()) and len(c.json(F3)["scene"]) == 4)
    # immagini cambiate dopo il montaggio: caricare no, «Fai tutto» rimonta e basta
    c.modo("youtube", "scollegato"); scritto(t, "cambiate"); c.chiedi("tutto", "cambiate"); c.ferma("cambiate"); c.modo("youtube"); os.utime(t / "uscite/cambiate/video.mp4", (time.time() - 60,) * 2); os.utime(t / "progetti/cambiate/video.json", (time.time() - 90,) * 2)
    v = c.voce(c.chiedi("carica", "cambiate")); ok(f"immagini cambiate dopo il montaggio: caricamento a mano bloccato {v['testo']}", v["stato"] == "rifiutata" and "immagini sono cambiate" in v["testo"] and c.quante("carica", "cambiate") == 1)
    c.chiedi("tutto", "cambiate"); c.aspetta(lambda: c.privato("cambiate")); ok(f"«Fai tutto»: rimonta e carica {c.passi('cambiate')}", c.passi("cambiate") == ["immagini", "monta", "carica", "monta", "carica"] and c.privato("cambiate"))
    # TikTok collegato e pronto: «Fai tutto» carica privato e si ferma li'. A Buffer non arriva nessun file e nessun post
    import buffer_finto
    b = buffer_finto.Buffer(); [buffer_finto.nucleo(t / "app", b.base, x) for x in ("tiktok.py", "tiktok_copia.py")]
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, '/app'); import chiavi; chiavi.aggiungi('buffer', 'Buffer', 'gratuita', chiavi.sigilla(chiavi.pubblica(), sys.argv[1], 'buffer'))", buffer_finto.CHIAVE], env=c.amb, check=True)
    c.uccidi(); c.accendi(); pronto = c.aspetta(lambda: (c.json("coda/esiti/collegamenti.json").get("tiktok") or {}).get("canali"))
    scritto(t, "con_tiktok"); c.chiedi("tutto", "con_tiktok"); c.aspetta(lambda: c.privato("con_tiktok")); time.sleep(6)
    ok(f"«Fai tutto» con TikTok pronto: privato, e a TikTok niente {[x[0] for x in b.arrivi]}", pronto and c.privato("con_tiktok") and c.passi("con_tiktok") == ["immagini", "monta", "carica"] and not [x for x in b.arrivi if x[0] not in ("account", "channels")]
       and not (t / "uscite/tiktok_fatti.json").exists() and not any(v["azione"].startswith("tiktok") for v in c.voci) and not c.json("coda/esiti/seguiti.json").get("seguiti"))
    v = c.voce(c.chiedi("tiktok", "con_tiktok", canale="can_1")); ok(f"e a mano, da privato e senza ora: no | {v['testo']}", v["stato"] == "rifiutata" and not [x for x in b.arrivi if x[0] in ("createPost", "apre")])
    ok("in tutto il giro: mai pubblico, mai Telegram", not c.quante("pubblica") and not any(x[0] == "tg" for x in c.fatte))
    registri = "".join((t / "coda" / f"{x}.log").read_text("utf-8") for x in ("operaio", "montatore") if (t / "coda" / f"{x}.log").exists()) + (t / "operaio.log").read_text("utf-8")
    ok("nessuna traccia di errori, nessuna chiave nei registri", "Traceback" not in registri and not any(x in registri + json.dumps(c.voci) + json.dumps(c.json("coda/esiti/catene.json")) for x in (GRATIS, PAGA)))
    esito()


def fermate():
    c = Casa(); t = c.t; c.accendi()
    # quota gratuita finita: entra la chiave a pagamento, e si sa quanto ha speso
    c.modo("gemini", "finite"); scritto(t, "paga", FRASI[:2]); c.chiedi("tutto", "paga"); c.aspetta(lambda: c.privato("paga"))
    v = next((v for v in c.voci if v["azione"] == "voce"), {}); chi = [json.loads(x)[1] for x in c.righe("gemini.log")]
    ok(f"gratuite finite: prima loro, poi quella a pagamento, e la spesa si vede {v.get('speso')}", chi == ["gratis", "paga", "gratis", "paga"] and 0 < (v.get("speso") or 0) < .01 and c.privato("paga"))
    c.modo("gemini", "finite saldo"); scritto(t, "saldo"); c.chiedi("tutto", "saldo"); f = c.ferma("saldo"); chi = [json.loads(x)[1] for x in c.righe("gemini.log")[4:]]
    ok(f"saldo a zero: «credito esaurito», mai «non funziona», e una sola prova {f['perche']} {chi}", f["passo"] == "voce" and "Credito esaurito" in f["perche"] and "non funziona" not in f["perche"] and chi == ["gratis", "paga"]); c.modo("gemini", "finite")
    # tetto raggiunto
    c.uccidi(); c.accendi(GEMINI_TETTO_GIORNO="0.0001"); scritto(t, "tetto", ["Uno due tre quattro."]); n = len(c.lette); c.chiedi("tutto", "tetto"); f = c.ferma("tetto")
    ok(f"tetto di spesa: fermo alla voce, non si spende {f['perche']}", f["passo"] == "voce" and "tetto di spesa" in f["perche"] and len(c.lette) == n and not c.quante("monta", "tetto"))
    c.uccidi(); c.accendi(GEMINI_API_KEY_PAGAMENTO=""); scritto(t, "quota"); c.chiedi("tutto", "quota"); f = c.ferma("quota")
    ok(f"quota finita e niente a pagamento: detto in parole semplici {f['perche']}", f["passo"] == "voce" and "gratuite di oggi sono finite" in f["perche"] and "domani" in f["perche"])
    c.modo("gemini", "storto"); scritto(t, "storto"); c.chiedi("tutto", "storto"); f = c.ferma("storto"); ok(f"testo rifiutato: dove si corregge {f['perche']}", "correggilo in Scrivi" in f["perche"])
    c.modo("gemini"); n = len(c.lette); c.chiedi("tutto", "quota"); c.aspetta(lambda: c.privato("quota")); ok("Riprendi il giorno dopo: va fino in fondo", c.privato("quota") and len(c.lette) == n + 4)
    c.uccidi(); c.accendi(GEMINI_API_KEY=""); scritto(t, "chiave"); c.chiedi("tutto", "chiave"); f = c.ferma("chiave"); ok(f"nessuna chiave: detto {f['perche']}", "serve una chiave Gemini" in f["perche"] and not c.quante("monta", "chiave"))
    c.uccidi(); c.accendi(GEMINI_API_KEY=GRATIS)
    # montaggio rotto
    c.modo("studio", "rotto"); scritto(t, "rotto1", FRASI[:2]); c.chiedi("tutto", "rotto1"); f = c.ferma("rotto1"); n = len(c.lette)
    ok(f"montaggio rotto: fermo li', col motivo {f['perche']}", f["passo"] == "monta" and "foto.png" in f["perche"] and not c.quante("carica", "rotto1"))
    v = [v for v in c.voci if v["azione"] == "monta"][-1]; ok(f"la barra di chi si ferma resta dov'era {v.get('parti')} {v.get('arrivato')}", v.get("parti") == [1, 2] and v.get("arrivato") == 33)
    c.modo("studio"); c.chiedi("tutto", "rotto1"); c.aspetta(lambda: c.privato("rotto1")); ok("Riprendi: dal montaggio, senza rifare la voce", c.privato("rotto1") and len(c.lette) == n)
    # canale non collegato, punti finiti
    for modo, parola in (("scollegato", "non è collegato"), ("punti", "Punti di oggi finiti")):
        c.modo("youtube", modo); scritto(t, modo, FRASI[:1]); c.chiedi("tutto", modo); f = c.ferma(modo)
        ok(f"{modo}: arriva al montaggio e lo dice {f['perche']}", f["passo"] == "carica" and parola in f["perche"] and (t / f"uscite/{modo}/video.mp4").exists())
        c.modo("youtube"); n = len(c.lette); c.chiedi("tutto", modo); c.aspetta(lambda: c.privato(modo)); ok(f"{modo}, Riprendi: solo il caricamento", c.privato(modo) and c.quante("monta", modo) == 1 and len(c.lette) == n)
    # esito incerto del caricamento
    c.modo("youtube", "caduta"); scritto(t, "incerto", FRASI[:1]); c.chiedi("tutto", "incerto"); f = c.ferma("incerto"); c.modo("youtube")
    ok(f"caricamento dall'esito incerto: fermo {f['perche']}", f["passo"] == "carica" and "guardare YouTube" in f["perche"])
    c.chiedi("tutto", "incerto"); time.sleep(4); ok("nemmeno col bottone ricarica da solo", c.quante("carica", "incerto") == 1 and c.catena("incerto")["stato"] == "ferma")
    (t / "uscite/incerto/caricamento_in_corso").unlink(); w = c.chiedi("tutto", "incerto"); c.voce(w); time.sleep(3); f = c.catena("incerto")
    ok(f"tolto il segno a mano: resta il dubbio, e non ricarica {f}", c.quante("carica", "incerto") == 1 and f["stato"] == "ferma" and "due copie" in f["perche"])
    ok("a mano, avendo guardato: si'", c.voce(c.chiedi("carica", "incerto", guardato=True))["stato"] == "fatto" and c.quante("carica", "incerto") == 2)
    # spento di colpo in ogni passo
    c.modo("gemini", "lenta"); scritto(t, "giu1"); n = len(c.lette); c.chiedi("tutto", "giu1"); c.aspetta(lambda: len(c.lette) >= n + 2); c.uccidi(); fatte = len(list((t / "progetti/giu1/voce").glob("*.wav"))); lette = len(c.lette)
    c.modo("gemini"); c.accendi(); f = c.ferma("giu1"); time.sleep(4)
    ok(f"spento durante la voce: fermo, e non riparte da solo {f['perche']}", "spento a metà" in f["perche"] and len(c.lette) == lette and not c.quante("monta", "giu1") and not any(v["stato"] == "in_corso" for v in c.voci))
    c.chiedi("tutto", "giu1"); c.aspetta(lambda: c.privato("giu1")); ok(f"Riprendi: rilegge solo quello che manca {len(c.lette) - lette} {fatte}", c.privato("giu1") and len(c.lette) - lette == 4 - fatte)
    c.modo("immagini", "lento"); scritto(t, "giu0"); c.chiedi("tutto", "giu0"); c.corso("immagini", "giu0"); G0 = "progetti/giu0/immagini/fonti.json"; c.aspetta(lambda: (t / G0).exists()); c.uccidi(); n, l_ = len(c.fatte), len(c.lette); c.modo("immagini"); c.accendi(); f = c.ferma("giu0"); time.sleep(4)
    ok(f"spento di colpo mentre cerca le immagini: fermo, non riparte {f['perche']}", "spento a metà" in f["perche"] and f["passo"] == "immagini" and len(c.fatte) == n)
    c.chiedi("tutto", "giu0"); ok(f"e riprende da li' {c.passi('giu0')}", c.aspetta(lambda: c.privato("giu0")) and c.passi("giu0") == ["immagini", "immagini", "monta", "carica"] and len(c.lette) == l_)
    c.modo("immagini", "lento"); scritto(t, "calma0"); c.chiedi("tutto", "calma0"); c.corso("immagini", "calma0"); time.sleep(1); q = time.time(); c.p.send_signal(signal.SIGTERM); c.p.wait(20); q = time.time() - q; c.modo("immagini"); c.accendi(); f = c.ferma("calma0")
    ok(f"spento con calma mentre cerca: esce subito ({q:.1f} s) e resta fermo", q < 4 and f["passo"] == "immagini" and not c.quante("monta", "calma0"))
    c.modo("studio", "lento"); scritto(t, "giu2", FRASI[:1]); c.chiedi("tutto", "giu2"); c.corso("monta", "giu2"); c.uccidi(); c.modo("studio"); c.accendi(); c.ferma("giu2"); time.sleep(4)
    ok("spento durante il montaggio: fermo, niente caricamento", c.catena("giu2")["stato"] == "ferma" and not c.quante("carica", "giu2"))
    c.chiedi("tutto", "giu2"); c.aspetta(lambda: c.privato("giu2")); ok("e riprende", c.privato("giu2"))
    c.modo("youtube", "lento"); scritto(t, "giu3", FRASI[:1]); c.chiedi("tutto", "giu3"); c.corso("carica", "giu3"); time.sleep(1); c.uccidi(); c.modo("youtube"); c.accendi(); c.ferma("giu3"); c.chiedi("tutto", "giu3"); time.sleep(5)
    ok("spento durante il caricamento: mai due volte, nemmeno col bottone", c.quante("carica", "giu3") == 1 and c.catena("giu3")["stato"] == "ferma" and any(v["azione"] == "carica" and v["oggetto"] == "giu3" and v["stato"] == "incerto" for v in c.voci))
    # il passo era in fila dietro un altro lavoro: alla riaccensione non parte
    c.modo("studio", "lento"); scritto(t, "davanti", FRASI[:1]); scritto(t, "dietro", FRASI[:1]); c.chiedi("tutto", "davanti"); c.chiedi("tutto", "dietro"); c.aspetta(lambda: (x := c.catena("dietro")) and x["richiesta"] and c.corso("monta", "davanti") and c.quante("monta", "davanti"))
    c.uccidi(); n = len(c.fatte), len(c.lette); c.modo("studio"); c.accendi(); time.sleep(5); ok("passi in fila allo spegnimento: tolti, non ripartono", (len(c.fatte), len(c.lette)) == n and not list((t / "coda/richieste").glob("*.json")) and all(c.catena(x)["stato"] == "ferma" for x in ("davanti", "dietro")))
    # spento con calma durante la voce: finisce la lettura e basta
    c.modo("gemini", "lenta"); scritto(t, "calma"); n = len(c.lette); c.chiedi("tutto", "calma"); c.aspetta(lambda: len(c.righe("gemini.log")) and c.corso("voce", "calma")); time.sleep(1); c.p.send_signal(signal.SIGTERM); c.p.wait(20)
    wav = len(list((t / "progetti/calma/voce").glob("*.wav"))); ok(f"spento con calma: la lettura chiesta si salva {wav}", 1 <= wav == len(c.lette) - n < 4)
    (t / "coda/esiti/catene.json").write_text("{rotto"); c.modo("gemini"); c.accendi(); time.sleep(3); ok("stato rovinato: si riaccende, e non parte niente", c.p.poll() is None and len(c.lette) - n == wav)
    # due video insieme: il secondo aspetta dietro un lavoro che dura piu' della scadenza delle richieste
    c.uccidi(); c.modo("youtube"); c.modo("studio", "lento"); c.accendi(scade=4); time.sleep(5); [scritto(t, x, FRASI[:1]) for x in ("lungo", "aspetta1", "aspetta2")]
    c.chiedi("tutto", "lungo"); c.chiedi("tutto", "aspetta1"); c.corso("monta", "lungo"); c.chiedi("tutto", "aspetta2"); m = c.chiedi("monta", "pronto"); c.aspetta(lambda: c.privato("lungo") and c.privato("aspetta1") and c.privato("aspetta2"), 120)
    ok(f"in fila dietro un lavoro lungo: «Fai tutto» non scade, ne' il suo passo {[(v['oggetto'], v['azione'], v['testo']) for v in c.voci if v['stato'] == 'rifiutata'][-3:]}", all(c.privato(x) and c.quante("carica", x) == 1 for x in ("lungo", "aspetta1", "aspetta2")))
    ok("un'azione a mano invece scade come prima", c.voce(m)["stato"] == "rifiutata" and "troppo vecchia" in c.voce(m)["testo"])
    c.uccidi(); c.modo("studio"); scritto(t, "ieri", FRASI[:1]); i = c.chiedi("tutto", "ieri", quando=time.time() - 60); c.accendi(scade=4); ok("chiesto prima della riaccensione e ormai vecchio: non parte", "troppo vecchia" in c.voce(i)["testo"] and not c.catena("ieri"))
    # il motivo che da' voce.py quando il copione non va
    d = copione(); d["voce"] = "Kore 2"; scritto(t, "storta"); (t / "progetti/storta/video.json").write_text(json.dumps(d)); c.chiedi("tutto", "storta"); f = c.ferma("storta"); ok(f"voce non riuscita per il copione: si dice perche' {f['perche']}", "nome di una voce Gemini" in f["perche"])
    c.uccidi(); c.modo("gemini", "finite"); c.accendi(GEMINI_TETTO_GIORNO="0", GEMINI_API_KEY_PAGAMENTO=PAGA); scritto(t, "zero"); c.chiedi("tutto", "zero"); f = c.ferma("zero"); ok(f"tetto a zero, mai messo: non si dice raggiunto {f['perche']}", "tetto di spesa" in f["perche"] and "raggiunto" not in f["perche"])
    ok("mai pubblico", not c.quante("pubblica") and not any(x[0] == "tg" for x in c.fatte))
    esito()


def cestino():
    c = Casa(); t = c.t; pr, us = t / "progetti", t / "uscite"
    (t / "conti/gemini_uso.jsonl").write_text('{"ts": 1, "k": "x", "in": 1, "out": 1}\n'); (us / "punti.jsonl").write_text('{"ts": 1, "c": 1}\n')
    conti = lambda: [(t / "conti/gemini_uso.jsonl").read_text(), (us / "punti.jsonl").read_text().splitlines()[0]]; c0 = conti()
    c.accendi(); nel = lambda n: sorted(x.name for x in (pr / ".cestino").iterdir() if x.name.startswith(n + ".")) if (pr / ".cestino").is_dir() else []
    fa = lambda a, o, **k: c.voce(c.chiedi(a, o, **k))
    foto = lambda n: {str(f.relative_to(d)): f.read_bytes() for d in (pr / n, us / n) if d.is_dir() for f in sorted(d.rglob("*")) if f.is_file() and not f.is_symlink()}
    scritto(t, "moka", FRASI[:2]); c.chiedi("tutto", "moka"); c.aspetta(lambda: c.privato("moka")); c.aspetta(lambda: c.catena("moka") is None); spese = conti(); prima = foto("moka")
    a, b = c.chiedi("elimina", "moka"), c.chiedi("elimina", "moka"); r = [c.voce(x)["stato"] for x in (a, b)]; x = nel("moka")
    ok(f"elimina, premuto due volte: uno solo {r} {x}", r == ["fatto", "rifiutata"] and len(x) == 1 and not (pr / "moka").exists() and not (us / "moka").exists() and (us / ".cestino" / x[0] / "video.mp4").exists())
    ok("anche le immagini sono nel cestino", (pr / ".cestino" / x[0] / "immagini/fonti.json").exists() and len(list((pr / ".cestino" / x[0] / "immagini").glob("m*.jpg"))) == 2)
    ok("nel cestino resta scritto che e' su YouTube", json.loads((us / ".cestino" / x[0] / "caricato.json").read_text())["id"] == "BBBBBBBBBB1")
    ok("mai l'elenco dei comandi: YouTube non e' stato toccato", not c.quante("privato") and not c.quante("pubblica") and c.quante("carica") == 1)
    ok("tutto su uno nel cestino: no", fa("tutto", "moka")["stato"] == "rifiutata" and fa("monta", x[0])["stato"] == "rifiutata")
    ok("spese intatte", conti() == spese and spese[0].startswith(c0[0]))
    v = fa("rimetti", x[0]); ok(f"rimetti: com'era, byte per byte {v['testo']}", v["stato"] == "fatto" and foto("moka") == prima and not nel("moka") and len(prima) >= 5 and any("immagini" in k and k.endswith("fonti.json") for k in prima))
    v = fa("tutto", "moka"); w = fa("carica", "moka"); time.sleep(3); ok(f"rimesso: mai caricato due volte {v['testo']}", v["stato"] == w["stato"] == "rifiutata" and "già su YouTube" in v["testo"] and c.quante("carica") == 1)
    # quello che non si elimina
    for n in ("pubblico", "disco.1_brano", "rotto", "nulla", "../moka", "moka.1700000000"):
        ok(f"elimina {n}: no", fa("elimina", n)["stato"] == "rifiutata")
    ok("rimettere quello che non c'e': no", fa("rimetti", "moka.1700000000")["stato"] == fa("svuota", "moka")["stato"] == "rifiutata")
    fa("pubblica", "moka"); fa("privato", "moka"); v = fa("elimina", "moka"); ok(f"stato pubblico e poi rimesso privato: non si elimina {v['testo']}", v["stato"] == "rifiutata" and "pubblicato" in v["testo"] and (pr / "moka").exists() and c.privato("moka"))
    f = us / "moka/caricato.json"; f.write_text(json.dumps({"id": "BBBBBBBBBB1", "stato": "private", "fatti": []})); ok("nemmeno se il file non lo dice piu', ma il registro si'", fa("elimina", "moka")["stato"] == "rifiutata")
    scritto(t, "ucciso"); (us / "ucciso").mkdir(); (us / "ucciso/caricamento_in_corso").touch(); ok("caricamento a meta': no", fa("elimina", "ucciso")["stato"] == "rifiutata" and (pr / "ucciso").exists())
    scritto(t, "canale"); ok("la cartella del canale: no", fa("elimina", "canale")["stato"] == "rifiutata")
    v = fa("elimina", "portato"); ok(f"uscite e' un collegamento: fermo, niente mosso {v['testo']}", v["stato"] == "errore" and "collegamento" in v["testo"] and (pr / "portato/video.json").exists() and (t / "segreti/fuori.mp4").exists() and not nel("portato"))
    c.modo("studio", "lento"); scritto(t, "vivo", FRASI[:1]); c.chiedi("tutto", "vivo"); c.corso("monta", "vivo"); i = c.chiedi("elimina", "vivo"); v = c.voce(i); c.aspetta(lambda: c.privato("vivo"))
    ok(f"mentre lavora: no, e il lavoro arriva in fondo {v['testo']}", v["stato"] == "rifiutata" and c.privato("vivo")); c.modo("studio")
    # le immagini le sta cercando un comando dal PC
    import fcntl
    scritto(t, "occupato", FRASI[:1]); (pr / "occupato/immagini").mkdir()
    with open(pr / "occupato/immagini/.blocco", "a") as h:
        fcntl.flock(h, fcntl.LOCK_EX); v = fa("elimina", "occupato"); ok(f"un comando dal PC cerca le immagini: si aspetta {v['testo']}", v["stato"] == "errore" and "cercando le immagini" in v["testo"] and (pr / "occupato/video.json").exists())
    (pr / "occupato/immagini/s1_commons_0a1b2c3d.jpg").write_bytes(b"x"); fa("elimina", "occupato"); x = nel("occupato")[0]; c_e = (pr / ".cestino" / x / "immagini/s1_commons_0a1b2c3d.jpg").exists(); v = fa("svuota", x); ok("per sempre: via anche le immagini", c_e and v["stato"] == "fatto" and not (pr / ".cestino" / x).exists() and not (pr / "occupato").exists())
    # nome occupato, svuota
    scritto(t, "doppio", FRASI[:1]); fa("elimina", "doppio"); x = nel("doppio")[0]; scritto(t, "doppio", FRASI[1:2]); v = fa("rimetti", x)
    ok(f"nome occupato: detto, niente sovrascritto {v['testo']}", v["stato"] == "rifiutata" and "elimina quello" in v["testo"] and FRASI[1] in (pr / "doppio/video.json").read_text() and FRASI[0] in (pr / ".cestino" / x / "video.json").read_text())
    ok("solo voce e copione, senza uscite: si rimette lo stesso", fa("svuota", x)["stato"] == "fatto" and not nel("doppio") and (pr / "doppio").exists())
    fa("elimina", "collegato"); x = nel("collegato")[0]; v = fa("svuota", x); ok(f"per sempre: via da tutte e due, fuori niente toccato {v['testo']}", v["stato"] == "fatto" and not any((d / ".cestino" / x).exists() for d in (pr, us)) and not list((pr / ".cestino").glob("*.via")) and (t / "segreti/fuori.mp4").read_text() == "SEGRETISSIMO")
    # due volte lo stesso nome, e la seconda spento a meta': le uscite (col segno di YouTube) vanno al cassetto giusto
    c.uccidi(); ora_ = int(time.time()); vecchi = [f"gemello.{ora_ - k}" for k in range(900, 910)]
    ultimo = f"gemello.{ora_ - 5}"; (pr / ".cestino" / ultimo).mkdir()
    for v in vecchi:
        (pr / ".cestino" / v).mkdir(); (pr / ".cestino" / v / "video.json").write_text("{}")
    (us / "gemello").mkdir(); (us / "gemello/caricato.json").write_text("{}"); c.accendi(); c.aspetta(lambda: not (us / "gemello").exists())
    ok(f"spento a meta', con altri cassetti dello stesso nome: le uscite vanno all'ultimo {[x.name for x in (us / '.cestino').glob('gemello.*')]}", [x.name for x in (us / ".cestino").glob("gemello.*")] == [ultimo])
    [shutil.rmtree(x) for d in (pr, us) for x in (d / ".cestino").glob("gemello.*")]
    # scadenza e meta' lavoro, alla riaccensione
    for n in ("pronto", "muto", "privato"):
        fa("elimina", n)
    vecchio, x, y = nel("pronto")[0], nel("muto")[0], nel("privato")[0]; c.uccidi(); vec = f"pronto.{int(time.time()) - 31 * 86400}"; quasi = f"muto.{int(time.time()) - 29 * 86400}"
    for d in (pr, us):
        (d / ".cestino" / vecchio).rename(d / ".cestino" / vec); (d / ".cestino" / x).rename(d / ".cestino" / quasi)
    (us / ".cestino" / y).rename(us / "privato")          # spento fra i due spostamenti
    (pr / ".cestino" / "resto.1700000000.via").mkdir(); (us / ".cestino" / "resto.1700000000").mkdir(); (us / ".cestino" / "estraneo").mkdir()
    c.accendi(); c.aspetta(lambda: not (pr / ".cestino" / vec).exists() and not (pr / ".cestino" / "resto.1700000000.via").exists())
    ok("dopo 30 giorni si cancella da solo, prima no", not any((d / ".cestino" / vec).exists() for d in (pr, us)) and all((d / ".cestino" / quasi).exists() for d in (pr, us)))
    ok("spento a meta' dell'eliminare: finito alla riaccensione, col segno di YouTube", (us / ".cestino" / y / "caricato.json").exists() and not (us / "privato").exists())
    ok("spento a meta' del cancellare: finito", not (us / ".cestino/resto.1700000000").exists() and (us / ".cestino/estraneo").exists())
    ok("il resto non e' stato toccato", (pr / "pubblico/video.json").exists() and (us / "pubblico/caricato.json").exists() and conti()[1] == spese[1])
    ok("nessuna traccia di errori", "Traceback" not in (t / "operaio.log").read_text("utf-8")); esito()


class Cliente:
    """La pagina vera su una porta interna, con un cookie solo."""
    def __init__(self, web):
        import uvicorn
        self.web, self.b = web, ""
        s = uvicorn.Server(uvicorn.Config(web.app, host="127.0.0.1", port=8000, server_header=False, date_header=False, access_log=False, log_level="critical", proxy_headers=False, ws="none", http="h11"))
        threading.Thread(target=s.run, daemon=True).start()
        while not s.started:
            time.sleep(.05)

    def chiedi(self, metodo, via, corpo=None, headers={}):
        c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20)
        c.request(metodo, via, corpo, {"cf-connecting-ip": "192.0.2.9", "Origin": "http://localhost:8000", "Cookie": self.b, "Content-Type": "application/x-www-form-urlencoded"} | headers)
        r = c.getresponse(); x = r.read().decode("utf-8", "replace"); b = next((v.split(";")[0] for k, v in r.getheaders() if k.lower() == "set-cookie" and "__Host-pannello=" in v), None); self.b = b or self.b
        c.close(); return types.SimpleNamespace(status_code=r.status, text=x, headers={k.lower(): v for k, v in r.getheaders()}, json=lambda: json.loads(x))
    get = lambda s, via: s.chiedi("GET", via)
    post = lambda s, via, data, headers={}: s.chiedi("POST", via, urlencode(data).encode(), headers)


def pagina():
    t = Path(tempfile.mkdtemp()); dati(t); accesso(t / "segreti_pannello/pannello.json"); os.environ.update(ambiente(t)); sys.path[:0] = ["/pannello", "/app"]
    import comune, pagine, web, voce, credito
    for x in [*FRASI, "Vai su https://esempio.it/pagina?x=1, costa 12,50 € e supercalifragilistichespiralidoso!", "a"]:
        chiave = PAGA; credito.PAGA.add(chiave); righe = {"ts": int(time.time()), "in": int(len(x) / 3 + 10), "out": int(voce.massimo(x) * 25)}
        ok(f"stima come quella di voce.py: {x[:20]}", abs(comune.stima_voce([x]) - 4 * credito.dollari(righe)) < 1e-9 and abs(comune.stima_voce([x], 1798790401) - 4 * credito.dollari(righe | {"ts": 1798790401})) < 1e-9)
    scritto(t, "moka")
    for x in FRASI[:1]:
        f = voce.file_di(t / "progetti/moka", {}, x); f.parent.mkdir(exist_ok=True); f.touch()
    e = comune.elementi()["moka"]; ok("letture: quante e quali mancano", (e["letture"], e["senza_voce"]) == (4, 3) and comune.prossimo(e) == "voce")
    import collegamenti as co
    k = lambda **x: {"servizio": "gemini", "tipo": "pagamento", "origine": "pagina", "voce": True, "pagata": True, "tetto_giorno": .5} | x; pv = lambda *v: co.per_la_voce({"ora": 1, "guasto": None, "collegamenti": list(v)})
    ok("detta gratuita ma gia' stata a pagamento: la voce la conta a pagamento, e la pagina non promette «non spendo niente»", pv(k(tipo="gratuita", tetto_giorno=None)) == (False, True) and pv(k(tipo="gratuita", voce=False)) == (False, False) and pv(k(tipo="gratuita", pagata=False)) == (True, False))
    ok("a pagamento col tetto a zero: non si promette di usarla", pv(k(origine="file", tetto_giorno=0.0)) == (False, False) and pv(k()) == pv(k(origine="file", voce=False)) == (False, True))
    ok("«ferma» e «tutto» non chiedono conferma, «pubblica» si'", not {"ferma", "tutto", "voce"} & comune.CONFERMA and "pubblica" in comune.CONFERMA and "pubblica" not in comune.DA_SOLO)
    basta = [False]

    def batti():
        while not basta[0]:
            comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time(), "montaggio": True}, 1); time.sleep(.5)
    threading.Thread(target=batti, daemon=True).start(); time.sleep(.3)
    GE = {"id": "a" * 8, "servizio": "gemini", "nome": "G", "tipo": "gratuita", "origine": "file", "ultime4": "", "predefinita": True, "voce": False}
    quadro = lambda *v: comune.scrivi_json(t / "coda/esiti/collegamenti.json", {"ora": time.time(), "pubblica": "x", "collegamenti": list(v), "conti": None, "modelli": {}, "guasto": None, "canale": "@finto"})
    quadro(GE)
    cl = Cliente(web)
    cl.post("/accesso", {"utente": "admin", "password": PAROLA, "codice": P.codice()})
    g = re.search(r'name="gettone" value="(\w+)"', cl.get("/progetti").text)[1]
    coda = lambda: [json.loads(x.read_text()) for x in sorted((t / "coda/richieste").glob("*.json"))]
    svuota = lambda: [x.unlink() for x in (t / "coda/richieste").glob("*.json")]

    def vedi(nome="moka", catena=None, voci=()):
        comune.scrivi_json(t / "coda/esiti/catene.json", {"catene": {nome: catena} if catena else {}}); comune.scrivi_json(t / "coda/esiti/registro.json", {"voci": list(voci)})
        web._vista["ora"] = -99; [f.d.clear() for f in (web.dentro, web.file_)]
        q_ = cl.get(f"/v/{nome}"); x = q_.text; "class=\"ora" in x or print("PAGINA SENZA FRASE", q_.status_code, re.sub(r"<[^>]+>", " ", x)[-600:]); s = re.search(r'(?s)<section class="ora.*?</section>', x)[0]
        return x, re.sub(r"<[^>]+>", " ", s), re.findall(r'<button name="azione" value="(\w+)"', s)
    V = {"id": "", "azione": "voce", "oggetto": "moka", "titolo": "", "stato": "in_corso", "avanzamento": None, "testo": "", "righe": [], "inizio": time.time(), "fine": None, "punti": 0, "caricamenti": 0}
    x, s, b = vedi()
    ok(f"scritto e non finito: un bottone solo, «Fai tutto» {b}", b == ["tutto"] and "tocca «Fai tutto»" in s and "decidi tu se renderlo pubblico" in s)
    ok(f"quante letture e quanto costano, prima {s[-160:]}", "Mancano 3 letture" in s and "non spendo niente" in s)
    ok("via terminale, «Cosa fare» e «Prima va»", not any(y in x for y in ("docker", "terminale", "Cosa fare", "Prima va", "Prima serve")))
    ok("i bottoni di prima sono chiusi in «Fai a mano»", "<details class=\"mano\">" in x and 'value="voce"' in x[x.index('class="mano"'):] and 'value="monta"' not in x)
    quadro(GE, GE | {"id": "b" * 8, "tipo": "pagamento"}); ok("con una chiave a pagamento: il massimo stimato", re.search(r"al massimo circa 0,\d\d \$, sempre dentro il tuo tetto", vedi()[1]))
    quadro(); x, s, b = vedi(); ok("nessuna chiave Gemini: si collega prima", not b and "/collegamenti/nuovo/gemini" in x and "serve una chiave Gemini" in s); quadro(GE)
    # chi puo' chiederlo
    m = {"azione": "tutto", "oggetto": "moka", "gettone": g}; vedi()
    ok("senza gettone: no", cl.post("/azione", data=m | {"gettone": "x"}).status_code == 403 and cl.post("/azione", data=m, headers={"origin": "https://evil.test"}).status_code == 403 and not coda())
    r = []; fili = [threading.Thread(target=lambda: r.append(cl.post("/azione", data=m).status_code)) for _ in range(4)]; [f.start() for f in fili]; [f.join() for f in fili]
    ok(f"premuto quattro volte insieme: una richiesta {r}", len(coda()) == 1 and sorted(r) == [303, 409, 409, 409]); ok("nella richiesta solo cose dell'elenco", set(coda()[0]) == {"azione", "oggetto", "quando", "guardato"})
    ok("in fila: si puo' fermare", vedi()[2] == ["ferma"]); svuota()
    ok("niente da fermare: no", cl.post("/azione", data=m | {"azione": "ferma"}).status_code == 409)
    for k in ("privato", "rotto"):
        ok(f"«Fai tutto» su {k}: no", cl.post("/azione", data=m | {"oggetto": k}).status_code == 409 and not coda())
    # al lavoro
    A = {"stato": "attiva", "passo": "voce", "richiesta": "R", "fatti": [], "perche": "", "ora": time.time() - 9}
    x, s, b = vedi(catena=A, voci=[V | {"id": "R", "totale": 4, "letture": 4, "parti": [1, 4], "avanzamento": 25}])
    ok(f"voce: «2 di 4», non devi fare niente, Ferma {s[:90]}", "Sto facendo la voce: 2 di 4." in s and "Non devi fare niente" in s and b == ["ferma"] and "data-vivo" in x and 'class="mano"' not in x)
    j = cl.get("/stato.json").json()["lavori"][0]; ok("la frase viaggia anche senza ricaricare", j["detto"] == "Sto facendo la voce: 2 di 4." and j["avanzamento"] == 25)
    b_ = lambda: cl.get("/stato.json").json()["barre"]["moka"]
    ok(f"barra: gli stessi numeri nella pagina e senza ricaricare {b_()}", b_() == {"passi": [25, 0, 0, 0], "ora": 0, "tutto": 6, "testo": "Voce 2 di 4", "fermo": False} and 'aria-valuenow=6 aria-valuetext="Voce 2 di 4, in tutto 6%"' in x and 'role="progressbar"' in x)
    y = cl.get("/progetti").text; ok("barra piccola sulla scheda, fra quelli al lavoro", 'avanti piccola" data-barra="moka"' in y and y.count("data-barra") == 1 and y.index("<h2>Al lavoro") < y.index('data-barra="moka"'))
    vedi(catena=A, voci=[V | {"id": "R", "totale": 2, "letture": 4, "parti": [1, 2], "avanzamento": 50}]); ok(f"ripresa: conta anche quelle gia' lette {b_()['testo']}", b_()["testo"] == "Voce 4 di 4" and b_()["passi"][0] == 75)
    x = vedi(catena=A, voci=[V | {"id": "R"}])[0]; ok(f"appena partita, conto non ancora scritto: niente numeri a caso {b_()['testo']}", b_()["testo"] == "Voce" and b_()["tutto"] is None and "di 0" not in x)
    M = V | {"id": "R", "azione": "monta"}; giro = []
    for k, dice, num in ((V | {"id": "R", "azione": "immagini"}, "Immagini, comincio a cercare", None), (V | {"id": "R", "azione": "immagini", "avanzamento": 40}, "Immagini 40%", 35), (M, "Montaggio, preparo le scene", None), (M | {"parti": [2, 4], "avanzamento": 40}, "Montaggio, scena 3 di 4", 60), (M | {"parti": [4, 4], "avanzamento": 80}, "Montaggio, unisco le scene", None), (V | {"id": "R", "azione": "carica"}, "Caricamento", None),
                         (V | {"id": "R", "azione": "carica", "avanzamento": 60}, "Caricamento 60%", 90), (V | {"id": "R", "azione": "carica", "avanzamento": 100}, "Caricato, metto copertina e sottotitoli", None)):
        x = vedi(catena=A | {"passo": k["azione"]}, voci=[k])[0]; d = b_(); giro.append(sum(d["passi"])); s = re.search(r'(?s)<span class="avanti.*?class="dice"', x)[0]
        ok(f"barra: {dice} {d}", d["testo"] == dice and d["tutto"] == num and ("aria-valuenow" in s) == (num is not None) and ("class=mosso" in s) == (num is None))
    ok(f"mai indietro {giro}", giro == sorted(giro))
    vedi(catena=A | {"passo": "monta"}); d = b_(); ok(f"fra un passo e l'altro {d}", d["passi"][0] == 100)
    F = A | {"stato": "ferma", "passo": "voce", "perche": "Boh."}; x = vedi(catena=F, voci=[V | {"id": "R", "stato": "errore", "fine": time.time() - 99, "arrivato": 25}])[0]; ok("ferma: la barra lo dice, e dove", 'class="avanti fermo"' in x and "Fermo alla voce, 1 di 4 già fatte" in x)
    ok("ferma: anche sulla scheda", 'avanti fermo piccola' in cl.get("/progetti").text); ok("mai partito: nessuna barra", "data-barra" not in vedi()[0])
    ok("sottotitoli: Short", "scritti nel video e caricati</" not in x and re.search(r"Sottotitoli:</b> scritti nel video e caricati su YouTube\.", x))
    f = t / "progetti/moka/video.json"; g_ = f.read_text("utf-8"); f.write_text(json.dumps(json.loads(g_) | {"formato": "lungo"})); ok("sottotitoli: lungo", re.search(r"Sottotitoli:</b> caricati su YouTube\.", vedi()[0])); f.write_text(g_); vedi(catena=A, voci=[V | {"id": "R"}])
    for a in ("monta", "voce", "carica", "tutto"):
        ok(f"mentre lavora da solo «{a}» a mano: no", cl.post("/azione", data=m | {"azione": a}).status_code == 409)
    s = vedi(catena=A)[1]; ok("fra un passo e l'altro: non sembra fermo", "prossimo passo" in s)
    x, s, b = vedi(catena=A | {"passo": "carica"}, voci=[V | {"id": "R", "azione": "carica", "avanzamento": 40}]); ok(f"caricamento: non si ferma a meta' {s[:80]}", b == [] and "privato: 40%" in s and "<h3>Montaggio</h3><span>Fatto" in x)
    # fermo
    for perche, dove in (("Le letture gratuite di oggi sono finite. Tornano domani dopo le 9.", "Riprendi"), ("Il canale non è collegato. Si collega una volta sola, dal PC: i passi sono nella pagina Aiuto.", "/aiuto#youtube"), ("Gemini non ha accettato il testo di una scena: correggilo in Scrivi.", "/scrivi/progetto/moka"), ("<b>x</b>", "&lt;b&gt;")):
        x, s, b = vedi(catena=A | {"stato": "ferma", "perche": perche}); ok(f"fermo: motivo, Riprendi e dove si sistema: {perche[:30]} {b} {s[:300]}", b == ["tutto"] and ">Riprendi</button>" in x and "Fermo:" in s and dove in x and "riparto dalla voce" in s and "<b>x</b>" not in x)
    inc = V | {"id": "R", "azione": "carica", "stato": "incerto", "testo": "Boh.", "fine": time.time()}
    (t / "uscite/moka").mkdir(); (t / "uscite/moka/video.mp4").write_bytes(b"x"); (t / "uscite/moka/scheda.json").write_text('{"titolo": "Moka", "muto": false}')
    for y in FRASI:
        voce.file_di(t / "progetti/moka", {}, y).touch()
    x, s, b = vedi(); ok(f"montato con le schede nude: «Fai tutto» cerca, rimonta e carica {s[:240]}", b == ["tutto"] and "montato, ma senza immagini" in s and "cerco le immagini, monto il video e lo carico su YouTube, privato" in s and "Mancano" not in s and "C'è già, ma va rifatto" in x and 'value="carica"' in x and "Adesso è senza immagini" in x)
    im = t / "progetti/moka/immagini"; im.mkdir(); (im / ".blocco").touch(); foto_ = lambda *no: (im / "fonti.json").write_text(json.dumps({"scene": {str(i): {"tipo": "foto", "fonte": "commons", "titolo": "x", "licenza": "CC0", "controllata": i not in no} | ({"perche_no": "chiave"} if i in no else {}) for i in (1, 2, 3)} | {"4": {"tipo": "foto", "fonte": "mio", "controllata": True} if piena[0] else {"tipo": "grafica", "perche": "x"}}})); piena = [1]; foto_(2, 3)
    m4 = t / "uscite/moka/video.mp4"; os.utime(m4, (time.time() - 90,) * 2); os.utime(t / "progetti/moka/video.json", (time.time() - 99,) * 2); x, s, b = vedi()
    ok(f"immagini cambiate dopo il montaggio: «Fai tutto» rimonta, e «Carica privato» e' bloccato e spiegato {s[:200]}", b == ["tutto"] and "va rimontato" in s and "monto il video e lo carico" in s and 'value="carica"' not in x and "Carica privato: bloccato." in x and "su YouTube andrebbe il video di prima" in x and cl.post("/azione", data=m | {"azione": "carica"}).status_code == 409 and not coda())
    os.utime(im / "fonti.json", (time.time() - 200,) * 2); os.utime(m4, (time.time() - 100,) * 2); os.utime(t / "progetti/moka/video.json", (time.time() - 50,) * 2); os.utime(im / ".blocco"); x, s, b = vedi(); ok("copione cambiato dopo il montaggio: lo stesso", "Il copione è cambiato dopo il montaggio" in x and 'value="carica"' not in x and cl.post("/azione", data=m | {"azione": "carica"}).status_code == 409 and not coda())
    os.utime(t / "progetti/moka/video.json", (time.time() - 300,) * 2)
    x, s, b = vedi(catena=A | {"stato": "ferma", "passo": "carica", "perche": "x"}, voci=[inc]); ok(f"incerto: niente «Riprendi», si guarda e poi si conferma {b}", b == ["carica"] and "due copie" in s and cl.post("/azione", data=m).status_code == 409 and "/conferma/" in cl.post("/azione", data=m | {"azione": "carica"}).headers["location"])
    x, s, b = vedi(); ok("montato: «Fai tutto» carica e basta", b == ["tutto"] and "lo carico su YouTube, privato" in s and "Mancano" not in s)
    (t / "uscite/moka/caricato.json").write_text(json.dumps({"id": "CCCCCCCCCC1", "stato": "private", "fatti": ["miniatura", "sottotitoli"]}))
    x, s, b = vedi(voci=[V | {"id": "Q", "stato": "fatto", "fine": time.time(), "speso": .0123, "testo": "Voce pronta."}]); ok(f"caricato: pronto da guardare, «Pubblica» {s[:70]}", b == ["pubblica"] and "Pronto da guardare" in s and "4 letture, spesi circa 0,02 $" in x)
    ok(f"immagini non controllate dall'AI: detto accanto a «Pubblica», e nella conferma {s[-260:]}", "Guarda le immagini: marchi e volti" in s and "non ha controllato 2 foto o clip su 4" in s and 'href="#immagini"' in x and 'id="immagini"' in x and "Non controllata dall'AI" in x and 'value="immagini"' not in x
       and "Guarda le immagini: marchi e volti" in (y := cl.get(cl.post("/azione", data=m | {"azione": "pubblica"}).headers["location"]).text) and "/v/moka#immagini" in y)
    ok("riga Immagini in «A che punto è»", "<h3>Immagini</h3><span>Fatto</span><p>4 su 4 con foto o clip. Non controllate dall'AI: 2.</p>" in x)
    foto_(); x, s, b = vedi(); ok("tutte controllate: niente avviso", "marchi e volti" not in s and "<h3>Immagini</h3><span>Fatto" in x)
    vj = t / "progetti/moka/video.json"; g_ = vj.read_text("utf-8"); vj.write_text(json.dumps(json.loads(g_) | {"immagini": False})); x = vedi()[0]; ok("immagini spente: saltato, e detto", "<h3>Immagini</h3><span>Saltato</span><p>Le hai spente per questo video." in x and 'id="immagini"' not in x)
    (t / "uscite/moka/caricato.json").rename(t / "via.json"); vedi(catena=A, voci=[V | {"id": "R", "parti": [1, 4], "totale": 4, "letture": 4}]); ok(f"saltato: tre tratti {b_()['passi']}", len(b_()["passi"]) == 3); (t / "via.json").rename(t / "uscite/moka/caricato.json"); vj.write_text(g_); vedi()
    ok("Pubblica passa dalla conferma", "/conferma/" in cl.post("/azione", data=m | {"azione": "pubblica"}).headers["location"] and not coda())
    x, s, b = vedi("pubblico"); ok(f"pubblico: resta Telegram {b} {s[:200]}", not b and "È pubblico su YouTube" in s and "Collega il bot" in s)
    basta[0] = True; time.sleep(.6); comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": 1}); scritto(t, "altro"); x, s, b = vedi("altro"); ok("operaio spento: detto, nessun bottone che non funziona", not b and "programma è spento" in s)
    basta[0] = False; threading.Thread(target=batti, daemon=True).start(); time.sleep(.8)
    el = lambda k: 'value="elimina"' in vedi(k)[0]; ok("«Elimina» solo su chi non e' mai stato pubblico", el("altro") and el("pronto") and el("privato") and not el("pubblico") and not el("rotto"))
    ok("e non mentre lavora", 'value="elimina"' not in vedi(catena=A, voci=[V | {"id": "R"}])[0]); vedi(); m = m | {"oggetto": "privato", "azione": "elimina"}
    ok("elimina un pubblicato, o a pezzi strani: no", cl.post("/azione", m | {"oggetto": "pubblico"}).status_code == 409 and all(cl.post("/azione", m | {"oggetto": o}).status_code == 404 for o in ("../privato", "privato.1700000000", "")) and not coda())
    d = cl.post("/azione", m).headers["location"]; x = cl.get(d).text; ok("elimina: prima la conferma, e se e' su YouTube lo dice col collegamento", "/conferma/" in d and "È già su YouTube, privato, e lì resta" in x and "studio.youtube.com/video/AAAAAAAAAA1/edit" in x and "30 giorni" in x and not coda())
    z = {"gettone": g, "conferma": d.rsplit("/", 1)[1]}; ok("senza gettone o da fuori: no", cl.post("/conferma", z | {"gettone": "x"}).status_code == 403 and cl.post("/conferma", z, headers={"origin": "https://evil.test"}).status_code == 403 and not coda())
    r = [cl.post("/conferma", z) for _ in range(2)]; ok("una richiesta sola, poi ai progetti", [y.status_code for y in r] == [303, 409] and r[0].headers["location"] == "/progetti" and [(y["azione"], y["oggetto"]) for y in coda()] == [("elimina", "privato")]); svuota()
    x_ = f"privato.{int(time.time())}"
    for k in ("progetti", "uscite"):
        (t / k / ".cestino").mkdir(); (t / k / "privato").rename(t / k / ".cestino" / x_)
    vedi("altro"); x = cl.get("/progetti").text; ok("cestino: titolo, scadenza, YouTube, due bottoni", 'id="cestino"' in x and "Un video privato" in x and "Si cancella da solo il" in x and 'value="rimetti"' in x and 'value="svuota"' in x and x.count("studio.youtube.com/video/AAAAAAAAAA1") == 1)
    r = cl.get("/v/privato"); ok("l'indirizzo di prima: dice che e' nel cestino", r.status_code == 404 and "nel cestino" in r.text and "/progetti#cestino" in r.text); ok("il filmato nel cestino non si serve", cl.get("/f/privato/video").status_code == cl.get(f"/f/{x_}/video").status_code == 404)
    ok("dal cestino non si comanda altro", all(cl.post("/azione", m | {"oggetto": x_, "azione": a}).status_code == 404 for a in ("tutto", "carica", "pubblica", "elimina")) and not coda())
    d = cl.post("/azione", m | {"oggetto": x_, "azione": "svuota"}).headers["location"]; x = cl.get(d).text; ok("per sempre: conferma apposta", "/conferma/" in d and "Non si possono più rimettere" in x and not coda())
    ok("rimetti: subito", cl.post("/azione", m | {"oggetto": x_, "azione": "rimetti"}).headers["location"] == "/progetti" and coda()[0]["oggetto"] == x_); x = cl.get("/progetti").text; ok("in fila: col titolo, e i bottoni spariscono", "Un video privato" in x and 'value="rimetti"' not in x); svuota()
    # lo stesso cestino entrando da casa, in http: cookie senza Secure
    class DaCasa(Cliente):
        def __init__(self): self.b = ""
        def chiedi(self, metodo, via, corpo=None, headers={}):
            q = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20); q.request(metodo, via, corpo, {"Host": "localhost:8000", "Origin": "http://localhost:8000", "Cookie": self.b, "Content-Type": "application/x-www-form-urlencoded"} | headers)
            r = q.getresponse(); x = r.read().decode("utf-8", "replace"); b = next((v.split(";")[0] for k, v in r.getheaders() if k.lower() == "set-cookie" and "pannello=" in v), None); self.b = b or self.b; q.close()
            return types.SimpleNamespace(status_code=r.status, text=x, headers={k.lower(): v for k, v in r.getheaders()})
    qui = DaCasa(); qui.post("/accesso", {"utente": "admin", "password": PAROLA, "codice": P.codice(1)}); g2 = re.search(r'name="gettone" value="(\w+)"', qui.get("/progetti").text); g2 = g2 and g2[1]
    ok(f"da casa si entra col cookie di casa, dal pubblico con l'altro {qui.b[:15]} {cl.b[:15]}", qui.b.startswith("casa-pannello=") and cl.b.startswith("__Host-pannello=") and bool(g2))
    d = qui.post("/azione", {"gettone": g2, "oggetto": "altro", "azione": "elimina"}).headers.get("location", ""); r = qui.post("/conferma", {"gettone": g2, "conferma": d.rsplit("/", 1)[-1]}); ok("elimina da casa: conferma, poi una richiesta", r.status_code == 303 and [(y["azione"], y["oggetto"]) for y in coda()] == [("elimina", "altro")]); svuota()
    r = qui.post("/azione", {"gettone": g2, "oggetto": x_, "azione": "rimetti"}); ok("rimetti da casa", r.status_code == 303 and [(y["azione"], y["oggetto"]) for y in coda()] == [("rimetti", x_)]); svuota()
    d = qui.post("/azione", {"gettone": g2, "oggetto": x_, "azione": "svuota"}).headers.get("location", ""); r = qui.post("/conferma", {"gettone": g2, "conferma": d.rsplit("/", 1)[-1]}); ok("per sempre da casa", r.status_code == 303 and coda()[0]["azione"] == "svuota"); svuota()
    ok("il gettone dell'altra sessione non vale", qui.post("/azione", {"gettone": g, "oggetto": x_, "azione": "rimetti"}).status_code == 403 and cl.post("/azione", {"gettone": g2, "oggetto": x_, "azione": "rimetti"}).status_code == 403 and not coda())
    basta[0] = True
    x = cl.get("/aiuto").text; ok("Aiuto: da solo, niente comando della voce", "Cosa fa da solo" in x and "run --rm voce" not in x)
    x = cl.get("/scrivi/progetto/altro").text; i = x.index("Salva e fai tutto"); ok("Scrivi: prima di toccare si legge cosa parte e dove si ferma", "parto da solo" in x and "Poi mi fermo" in x and "Mancano 4 letture" in x and "docker" not in x)
    ok("Invio nel foglio salva soltanto", re.search(r'<button name="cosa" value="(\w+)"', x)[1] == "salva_solo")
    esito()


# ------------------------------------------------------------------ parte «occhi»
def occhi():
    from playwright.sync_api import sync_playwright
    t, casa, guai = Path("/dati"), "http://localhost:8000", []
    foto = Path("/foto") if Path("/foto").is_dir() else None
    modo = lambda che, x="": (t / "uscite" / che).write_text(x)
    tieni = lambda *passi: [(t / f"uscite/tieni_{x}").touch() for x in passi]           # i lavori finti si fermano qui...
    lascia = lambda x: (t / f"uscite/tieni_{x}").unlink()                                # ...finche' la pagina non ha mostrato il passo
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h) in enumerate(((360, 740), (1200, 800))):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"}); pg = cx.new_page(); parla(pg)
            pg.add_init_script("setInterval(() => { const b = document.querySelector('.ora [data-barra]'); if (!b) return; const r = JSON.parse(sessionStorage.barre || '[]'), x = [[...b.querySelectorAll('progress')].reduce((a, p) => a + p.value, 0), +(b.getAttribute('aria-valuenow') || -1), b.querySelector('.dice').innerText]; if (JSON.stringify(r.at(-1)) !== JSON.stringify(x)) { r.push(x); sessionStorage.barre = JSON.stringify(r); } }, 100)")
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") else None); pg.on("pageerror", lambda e: guai.append(str(e)))

            def vedi(nome):
                pg.wait_for_load_state("load"); largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{w} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                corti = pg.evaluate("[...document.querySelectorAll('main button,main summary,.bottone')].filter(b=>b.offsetParent&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,80))"); ok(f"{w} {nome}: tutto da dito {corti[:2]}", not corti)
                if pg.locator(".frase").count():
                    y = pg.evaluate("document.querySelector('.ora').getBoundingClientRect().bottom + scrollY"); ok(f"{w} {nome}: frase e bottone nella prima schermata ({y:.0f})", y <= h and pg.locator(".ora button, .ora .bottone").count() <= 1)
                foto and pg.screenshot(path=foto / f"{w}_{nome}.png", full_page=True)

            def frase(x):
                LENTO and pg.wait_for_timeout(12000)      # chi guarda arriva tardi
                try:
                    pg.wait_for_function("x => document.querySelector('.frase')?.innerText.includes(x)", arg=x, timeout=PAZIENZA)
                except Exception:
                    foto and pg.screenshot(path=foto / f"{w}_GUASTO.png", full_page=True); raise SystemExit(f"non arriva «{x}»: {pg.inner_text('main')[:300]} | {guai} {pg.evaluate("[document.hidden, document.querySelector('[data-firma]').outerHTML, performance.now(), typeof avanza, ...performance.getEntriesByType('resource').map(x => x.name + ' ' + Math.round(x.startTime) + ' ' + Math.round(x.duration))]")} | {pg.evaluate("fetch('/stato.json').then(r => r.text())")[:900]} | {(t / 'coda/esiti/catene.json').read_text()[-400:]} | {[(v['azione'], v['stato'], v['testo']) for v in json.loads((t / 'coda/esiti/registro.json').read_text())['voci'][-3:]]}")

            def fermata():
                try:
                    return "fermato tu" in (t / "coda/esiti/catene.json").read_text("utf-8")
                except OSError:                          # su Windows capita, se l'operaio lo sostituisce in quel momento: si rilegge
                    return False

            def nella_barra(x):
                """Il passo e' passato davvero nella barra della pagina."""
                pg.wait_for_function("x => JSON.parse(sessionStorage.barre || '[]').some(b => new RegExp(x).test(b[2]))", arg=x, timeout=PAZIENZA)
            for _ in range(80):
                try:
                    pg.goto(casa + "/"); break
                except Exception:
                    time.sleep(.25)
            pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.fill("[name=codice]", P.codice(giro)); pg.click("button"); pg.wait_for_selector("header"); guai.clear()
            # Scrivi: prima di toccare si capisce, poi parte
            modo("gemini", "molto lenta"); modo("immagini", "lento cieche"); modo("studio", "lento"); modo("youtube", "lento"); tieni("voce", "immagini", "scena", "unisco", "carica", "copertina")
            pg.goto(casa + "/scrivi/progetto/altro"); nome = f"moka_{w}"; pg.fill("[name=nome]", nome); pg.fill("[name=titolo]", f"Come si prepara il caffè {w}"); vedi("0_scrivi")
            pg.click("button:text('Salva e fai tutto')"); pg.wait_for_selector("h1:text('Salvato')"); vedi("1_salvato"); ok(f"{w} l'invito finale parte con «Salva e fai tutto», e si legge", f"«Se il video «Come si prepara il caffè {w}» ti è piaciuto, iscriviti al canale e metti mi piace.»" in pg.inner_text("main")); pg.click("text=Guarda a che punto sono")
            frase("Sto facendo la voce"); pg.evaluate("window.segno = 1"); vedi("2_voce"); frase("2 di 5"); nella_barra("Voce 2 di 5")      # le quattro scene del testo piu' l'invito finale, che da «Scrivi» si aggiunge di serie
            LENTO and pg.wait_for_function("() => performance.now() > 21500"); appese = []; pg.route("**/stato.json", lambda r: r.continue_() if appese else appese.append(r)); [appese or pg.wait_for_timeout(500) for _ in range(60)]; a = pg.inner_text(".frase"); lascia("voce"); ok(f"{w} una richiesta resta appesa", len(appese) == 1)
            pg.wait_for_function("x => document.querySelector('.frase').innerText !== x", arg=a, timeout=PAZIENZA); ok(f"{w} la frase va avanti senza toccare {a} {pg.inner_text('.frase')}", True)
            frase("Sto cercando le immagini: "); nella_barra(r"Immagini \d+%"); vedi("2b_immagini"); ok(f"{w} quattro tratti", pg.locator(".ora .tratti progress").count() == 4); lascia("immagini")
            frase("scena 3 di 5"); ok(f"{w} dalla voce al montaggio senza ricaricare la pagina", pg.evaluate("window.segno") == 1); pg.unroute("**/stato.json"); vedi("3_montaggio"); pg.goto(casa + "/progetti"); vedi("3b_progetti"); s = pg.locator(f'[data-barra="{nome}"]'); a = s.inner_text(); ok(f"{w} scheda al lavoro, con la barra {a!r}", "ontaggio" in a); pg.go_back(); pg.wait_for_load_state("load"); pg.evaluate("window.segno = 2"); nella_barra("scena 3 di 5"); lascia("scena"); nella_barra("unisco le scene"); lascia("unisco")
            frase("Sto caricando"); nella_barra(r"Caricamento \d+%"); vedi("4_caricamento"); lascia("carica"); nella_barra("copertina e sottotitoli"); lascia("copertina"); frase("Pronto da guardare"); ok(f"{w} fino alla fine senza ricaricare", pg.evaluate("window.segno") == 2); b = json.loads(pg.evaluate("sessionStorage.barre")); detti = " | ".join(x[2].replace("\n", " ") for x in b)
            ok(f"{w} barra: non torna mai indietro {[x[0] for x in b]}", len(b) > 6 and all(x[0] <= y[0] for x, y in zip(b, b[1:])) and (n_ := [x[1] for x in b if x[1] >= 0]) == sorted(n_))
            ok(f"{w} barra: i passi veri {detti}", all(re.search(x, detti) for x in ("Voce [2345] di 5", r"Immagini \d+%", r"scena [2345] di 5", "unisco le scene", r"Caricamento \d+%", "copertina e sottotitoli")))
            pg.evaluate("document.querySelectorAll('img').forEach(i=>i.loading='eager')"); pg.wait_for_timeout(500); ok(f"{w} non controllate: detto accanto a «Pubblica»", "Guarda le immagini: marchi e volti" in pg.inner_text(".ora") and pg.locator("#immagini img").count() == 5 and not pg.locator("#immagini button").count())
            vedi("5_pronto"); ok(f"{w} arrivato da solo: privato", json.loads((t / f"uscite/{nome}/caricato.json").read_text())["stato"] == "private" and pg.locator(".ora button").inner_text() == "Pubblica")
            pg.click(".mano summary"); pg.reload(); ok(f"{w} «Fai a mano» aperto resta aperto", pg.locator(".mano[open]").count() == 1 and pg.evaluate("getComputedStyle(document.querySelector('.mano li'),'::before').content") == "none"); vedi("5b_a_mano")
            # il video scritto da chi usa il programma: scritto prima, non finito
            modo("gemini", "tutte"); modo("immagini"); modo("studio"); modo("youtube"); vecchio = f"vecchio_{w}"
            pg.goto(casa + f"/v/{vecchio}"); vedi("6_vecchio"); ok(f"{w} progetto di prima: fermo, col bottone", pg.locator(".ora button").inner_text() == "Fai tutto")
            pg.click(".ora button"); frase("Fermo:"); vedi("7_fermo"); ok(f"{w} fermo: Riprendi", pg.locator(".ora button").inner_text() == "Riprendi")
            modo("gemini", "lenta"); tieni("voce"); pg.click(".ora button"); frase("Sto facendo la voce"); pg.click(".ora button:text('Ferma')"); [pg.wait_for_timeout(500) for _ in range(240) if not fermata()]; lascia("voce"); frase("fermato tu"); vedi("8_fermato")
            modo("gemini"); modo("youtube", "scollegato"); pg.click(".ora button"); frase("non è collegato"); vedi("9_scollegato")
            p = t / f"progetti/{vecchio}/video.json"; pg.wait_for_timeout(4000); p.write_text(p.read_text("utf-8") + "\n", "utf-8"); pg.wait_for_timeout(11000); pg.goto(casa + f"/v/{vecchio}"); pg.click(".mano summary"); vedi("9b_da_rimontare"); ok(f"{w} da rimontare: «Carica privato» bloccato e spiegato", "Carica privato: bloccato." in pg.inner_text(".mano") and not pg.locator("[value=carica]").count()); pg.click(".mano summary")
            modo("youtube"); pg.click(".ora button"); frase("Pronto da guardare"); pg.click(".ora button"); pg.wait_for_selector(".conferma"); vedi("10_conferma"); pg.click("button:text('Sì, pubblica')"); frase("È pubblico"); vedi("11_pubblico"); ok(f"{w} pubblico: niente «Elimina»", not pg.locator("[value=elimina]").count())
            # eliminare e rimettere quello su YouTube privato
            pg.goto(casa + f"/v/{nome}"); pg.click("[value=elimina]"); pg.wait_for_selector(".conferma"); vedi("12_elimina"); pg.click("button:text('Sì, elimina')"); pg.wait_for_selector("#cestino [value=rimetti]", timeout=PAZIENZA); vedi("13_cestino")
            ok(f"{w} nel cestino, non piu' fra i progetti", not (t / f"progetti/{nome}").exists() and not pg.locator(f'a[href="/v/{nome}"]').count())
            pg.click("#cestino [value=svuota]"); pg.wait_for_selector(".conferma"); vedi("14_per_sempre"); pg.click(".no"); pg.click("#cestino [value=rimetti]"); pg.wait_for_selector(f'a[href="/v/{nome}"]', timeout=PAZIENZA); pg.click(f'a[href="/v/{nome}"]'); frase("Pronto da guardare")
            ok(f"{w} rimesso: e' ancora «caricato», «Fai tutto» non c'e'", not pg.locator("[value=tutto],[value=carica]").count())
            if w < 500:
                pg.emulate_media(reduced_motion="reduce"); modo("gemini"); tieni("inizio"); scritto_ = copione("Moto ridotto"); (t / "progetti/calmo").mkdir(); (t / "progetti/calmo/video.json").write_text(json.dumps(scritto_)); pg.wait_for_timeout(11000)
                # quattro richieste senza risposta: la pagina resta a «Sto per partire» una quarantina di secondi
                ferme = []; pg.route("**/stato.json", lambda r: r.continue_() if len(ferme) == 4 else ferme.append(r)); pg.goto(casa + "/v/calmo"); pg.click(".ora button"); frase("Sto montando"); pg.unroute("**/stato.json"); ok("pagina rimasta indietro: si rimette al passo da sola", len(ferme) == 4); pg.wait_for_selector(".mosso"); ok("moto ridotto: la barra non si muove da sola", pg.evaluate("getComputedStyle(document.querySelector('.mosso')).animationName") == "none"); pg.click(".ora button:text('Ferma')"); frase("fermato tu"); vedi("15_fermo_al_montaggio"); lascia("inizio"); pg.emulate_media(reduced_motion="no-preference")
            cx.close()
        br.close()
    guai[:] = [g for g in guai if "Failed to load resource" not in g]
    ok(f"console pulita {guai[:3]}", not guai)
    esito()


def fuori():
    casa = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve(); app = Path(os.environ.get("APP_DI", QUI.parent / "app")).resolve()
    sigla, amb, tot = f"da_solo_prova_{os.getpid()}", os.environ | {"MSYS_NO_PATHCONV": "1"}, [0, 0]
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp", "-v", f"{QUI}:/tests:ro"]
    foto = ["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []
    tmp = Path(tempfile.mkdtemp(prefix="da_solo_prova")); dc, pezzi = None, {}

    def parte(nome, immagine, *altro):
        pezzi[nome] = subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, "/tests/collaudo_da_solo.py", nome], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=amb)
    parti = os.environ.get("PARTI", "catena fermate cestino pagina occhi").split()
    try:
        for x in parti:
            if x != "occhi":
                parte(x, PAGINA if x == "pagina" else STUDIO, "--network", "none", "-v", f"{casa}:/pannello:ro", "-v", f"{app}:/app:ro")
        if "occhi" in parti:                             # il compose vero; in piu' solo i servizi finti
            d = tmp / "casa"; d.mkdir(); dati(d); accesso(d / "segreti_pannello/pannello.json"); finti(d); [(d / x).mkdir(exist_ok=True) for x in ("conti", "segreti_collegamenti", "coda/richieste/ai")]
            [scritto(d, n) for n in ("altro", "vecchio_360", "vecchio_1200")]
            shutil.copytree(casa, d / "pannello"); shutil.copytree(QUI.parent / "strumenti", d / "strumenti"); shutil.copy(QUI.parent / "compose.pannello.yml", d)
            subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{d / 'uscite'}:/u", "--entrypoint", "sh", STUDIO, "-c", "ffmpeg -v error -f lavfi -i testsrc2=s=360x640:d=2 -pix_fmt yuv420p -y /u/modello.mp4 && ffmpeg -v error -f lavfi -i testsrc=s=360x640 -frames:v 1 -y /u/modello.jpg"], env=amb, check=True)
            for porta in range(18792, 18797):
                with socket.socket() as q:
                    if q.connect_ex(("127.0.0.1", porta)):
                        break
            piano = {"pannello": f", cpus: {LENTO}", "operaio": f", cpus: {LENTO}", "montatore": f", cpu_quota: {int(float(LENTO) * 100000)}"} if LENTO else {}
            (d / "finti.yml").write_text("services:\n  pannello: {environment: {ORIGINE: 'http://localhost:8000'}" + piano.get("pannello", "") + "}\n" + "".join(f"  {x}: {{environment: {{APP: /finti}}, volumes: ['./app:/finti:ro']{piano.get(x, '')}}}\n" for x in ("operaio", "montatore")))
            (d / ".env").write_text(f"STUDIO_PORTA={porta}\nSTUDIO_RETE={os.environ.get('STUDIO_RETE', 'fd5a:7c1e:90b1:7::/64')}\nSTUDIO_IMMAGINE={STUDIO}\nSTUDIO_IMMAGINE_PANNELLO={PAGINA}\nAVVISI_ERRORI=false\nOLLAMA_URL=http://127.0.0.1:9\nGEMINI_API_KEY={GRATIS}\n")
            dc = ["docker", "compose", "-p", f"{sigla}_casa", "-f", str(d / "compose.pannello.yml"), "-f", str(d / "finti.yml")]
            r = subprocess.run([*dc, "up", "-d", "--no-build"], capture_output=True, text=True, encoding="utf-8", errors="replace", env={k: v for k, v in amb.items() if not k.startswith(("STUDIO", "COMPOSE", "GEMINI", "APP"))})
            ok(f"compose acceso {r.stderr[-300:] if r.returncode else ''}", r.returncode == 0)
            parte("occhi", STUDIO, "--network", f"container:{sigla}_casa-pannello-1", "-v", f"{d}:/dati", *(["--cpus", LENTO] if LENTO else []), *foto)
        for nome, p in pezzi.items():
            o = p.communicate(timeout=1500)[0]; u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{nome}: {u[0] if u else 'NON FINITO'}")
            if p.returncode or not u:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-5000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
        if dc:
            o = "".join(subprocess.run(["docker", "logs", f"{sigla}_casa-{x}-1"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr for x in ("pannello", "operaio", "montatore")); ok(f"compose: nessun errore nei registri {o[o.find("Traceback"):][-2500:]}", "Traceback" not in o)
    finally:
        dc and subprocess.run([*dc, "down", "-t", "1"], capture_output=True)
        [subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True) for x in pezzi]
        shutil.rmtree(tmp, ignore_errors=True)
    v, n = tot[0] + P.n - P.ko, tot[1] + P.n
    print(f"{v}/{n} verdi"); sys.exit(v != n)


if __name__ == "__main__":
    try:
        {"catena": catena, "fermate": fermate, "cestino": cestino, "pagina": pagina, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
    except Exception:
        import traceback
        traceback.print_exc(); sys.exit(1)
