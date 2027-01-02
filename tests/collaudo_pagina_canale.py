"""Pagina del canale, dal PC:  python tests/collaudo_pagina_canale.py  (circa due minuti; servono le immagini youtube-pannello e youtube-studio).
Tre parti in container senza segreti e senza rete: «pagina» (gli indirizzi), «operaio» (operaio e app/canale.py veri), «occhi» (Chromium, tutta la strada).
YouTube e' finto: un file con dentro i video. FOTO=<cartella> fotografa ogni passo.
PAGINA e STUDIO: altre immagini, come in collaudo_pannello.py. PARTI="pagina operaio" solo quelle."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collaudo_pannello as cp
from collaudo_pannello import PAROLA, accesso, ambiente, codice, dati, ok
QUI = Path(__file__).resolve().parent
OSTILE = "Faro <script>alert(1)</script> \"&' perché"

# app/canale.py vero, con al posto del servizio di Google un file: {video: {id: risorsa}, liste: {id: [id...]}, modo}
FINTO = r'''
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, "/app")
import progetto, youtube
T = Path(__file__).parent.parent; Y = T / "yt.json"
progetto.USCITE = Path(os.environ["USCITE"]); youtube.SEGRETI = T / "segreti"
def leggi():
    for n in range(20):                                  # su un disco Windows un file appena sostituito a volte non si apre
        try: return json.loads(Y.read_text("utf-8"))
        except (OSError, ValueError): time.sleep(.1)
    raise SystemExit("yt.json non si legge")
def nota(che):
    with open(T / "chiamate.log", "a") as f: f.write(json.dumps([time.time(), os.getpid(), che, sys.argv[1:], sorted(os.environ)]) + "\n")
def no(st, sigla):
    import httplib2
    from googleapiclient.errors import HttpError
    raise HttpError(httplib2.Response({"status": st}), json.dumps({"error": {"code": st, "message": "SEGRETO-DI-GOOGLE", "errors": [{"reason": sigla}]}}).encode())
class R:
    def __init__(self, f): self.f = f
    def execute(self): return self.f()
class Video:
    def list(self, part, id):
        def f():
            y = leggi()
            if y["modo"].startswith("lento"): time.sleep(float(y["modo"][5:] or 3))
            if y["modo"] == "muto" and (T / "scritto").exists(): raise ConnectionError("x")
            return {"items": [y["video"][i] for i in id.split(",") if i in y["video"]]}
        return R(f)
    def update(self, part, body):
        def f():
            y = leggi(); nota("scrive")
            if y["modo"] == "quota": no(403, "quotaExceeded")
            s = y["video"][body["id"]]["snippet"]; s |= body["snippet"]; s["tags"] = sorted(s.get("tags", [])); s.setdefault("defaultAudioLanguage", "en-US")
            Y.with_name("yt.nuovo").write_text(json.dumps(y), "utf-8"); Y.with_name("yt.nuovo").replace(Y)
            if y["modo"] == "muto": (T / "scritto").touch(); raise ConnectionError("x")
            if y["modo"] == "appeso": time.sleep(60)
            return {"id": body["id"]}
        return R(f)
class Voci:
    def list(self, part, playlistId, maxResults):
        y = leggi(); v = list(y["video"]) if playlistId == "UU" else y["liste"][playlistId]
        return R(lambda: {"items": [{"contentDetails": {"videoId": i}, "snippet": {"title": "Video di un altro"} | ({"videoOwnerChannelId": "UCfinto" if i in y["video"] else "UCaltro"} if not i.startswith("sparito") else {})} for i in v], "pageInfo": {"totalResults": len(v)}})
    def list_next(self, r, x): return None
class Liste(Voci):
    def list(self, part, maxResults=50, mine=None, id=None):
        y = leggi()
        return R(lambda: {"items": [{"id": k, "snippet": {"title": y["nomi"].get(k, k), "description": ""}, "status": {"privacyStatus": "public"}, "contentDetails": {"itemCount": len(v)}} for k, v in y["liste"].items()], "pageInfo": {"totalResults": len(y["liste"])}})
class Canali:
    def list(self, **k):
        return R(lambda: {"items": [{"id": "UCfinto", "snippet": {"title": "Canale di prova"}, "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}, "statistics": {"videoCount": str(len(leggi()["video"]))}}]})
class Yt:
    def videos(self): return Video()
    def playlistItems(self): return Voci()
    def playlists(self): return Liste()
    def channels(self): return Canali()
def servizio(*a):
    nota("permesso")
    if leggi()["modo"] == "rete": raise TimeoutError()
    return Yt()
youtube.servizio = servizio
import canale
canale.dormi = lambda s: None
nota("parte"); r = canale.main(sys.argv[1:]); nota("fine"); sys.exit(r)
'''
# operaio vero; la lettura da sola e' accesa solo dove la si prova, a qualunque ora
OPERAIO = r'''
import os, runpy, sys
sys.path.insert(0, "/pannello")
import canale_comune, comune
if os.environ.get("SOLA"): canale_comune.ORA_LETTURA = 0
else: canale_comune.prossima = lambda *a: 9e12
comune.OGNI = 3600
sys.argv = ["/pannello/operaio.py"]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def vid(n):
    return f"vid{n:08d}"


def risorsa(i, titolo, descrizione="Una riga.\nUn'altra.", tag=("faro", "due parole"), stato="public", secondi=100, audio="it", visite=5, data="2026-03-01T10:00:00Z", **altro):
    return {"id": i, "snippet": {"title": titolo, "description": descrizione, "tags": sorted(tag), "categoryId": "26", "channelId": "UCfinto", "publishedAt": data, "defaultLanguage": "it"} | ({"defaultAudioLanguage": audio} if audio else {}),
            "status": {"privacyStatus": stato, "uploadStatus": "processed"}, "statistics": {"viewCount": str(visite), "likeCount": "2", "commentCount": "0"}, "contentDetails": {"duration": f"PT{secondi}S"}} | altro


def mondo(t, foto=None):
    """70 video finti su YouTube, playlist, e l'elenco gia' letto."""
    dati(t, foto=foto)
    v = {vid(n): risorsa(vid(n), f"Prova {n}", stato="private" if n in (1, 2, 3) else "public", secondi=30 + n * 5, visite=n, data=f"2026-{n % 12 + 1:02d}-{n % 28 + 1:02d}T10:00:00Z") for n in range(68)}
    v[vid(0)]["snippet"]["title"] = OSTILE
    v[vid(5)]["snippet"]["defaultAudioLanguage"] = "zxx"
    v["AAAAAAAAAA1"] = risorsa("AAAAAAAAAA1", "Un video privato", stato="private")
    v["-AAAAAAAAA2"] = risorsa("-AAAAAAAAA2", "Un video pubblico")
    (t / "yt.json").write_text(json.dumps({"video": v, "liste": {"PLuno": [vid(9), vid(3), "altrui00000", vid(7), "sparito0000"], "PLvuota": []}, "nomi": {"PLuno": "La mia <i>lista</i>", "PLvuota": "Vuota"}, "modo": ""}), "utf-8")
    (t / "segreti/canale.json").write_text('{"id": "UCfinto"}')
    (t / "app").mkdir()
    (t / "app/canale.py").write_text(FINTO, "utf-8")
    for x, secondi in (("studio", 7), ("youtube", 4)):
        (t / f"app/{x}.py").write_text(f"import sys, time, os, json\nif sys.argv[1] != 'stati':\n open('{t}/chiamate.log', 'a').write(json.dumps([time.time(), 0, '{x} parte', sys.argv[1:], []]) + '\\n')\n time.sleep({secondi})\n"
                                       f" open('{t}/chiamate.log', 'a').write(json.dumps([time.time(), 0, '{x} fine', sys.argv[1:], []]) + '\\n')\n", "utf-8")


def yt(t, **k):
    f = t / "yt.json"
    for n in range(20):                                  # su un disco Windows un file appena sostituito a volte non si apre
        try:
            y = json.loads(f.read_text("utf-8")) | k
            break
        except (OSError, ValueError):
            time.sleep(.1)
    if k:                                                # tutto o niente: intanto il YouTube finto legge e scrive
        f.with_name("yt.tmp").write_text(json.dumps(y), "utf-8"); f.with_name("yt.tmp").replace(f)
    return y


# ------------------------------------------------------------------ parte «operaio»: canale.py vero, YouTube finto
def operaio():
    t = Path(tempfile.mkdtemp())
    mondo(t)
    os.environ.update(ambiente(t) | {"SEGRETO_FINTO": "x"})
    sys.path[:0] = ["/pannello"]
    import canale_comune as cc, comune
    coda, esiti, conto = t / "coda/richieste", t / "coda/esiti", [0]
    subprocess.Popen([sys.executable, "/pannello/montatore.py"], env=os.environ | {"ERRORI_LOG": f"{t}/coda/montaggio/errori.log"}, stdout=subprocess.DEVNULL)
    acceso = lambda uscita=None, **k: subprocess.Popen([sys.executable, "-c", OPERAIO], env=os.environ | k, stdout=uscita, stderr=uscita)
    log = lambda: [json.loads(r) for r in (t / "chiamate.log").read_text().splitlines()] if (t / "chiamate.log").exists() else []
    scritture = lambda: sum(x[2] == "scrive" for x in log())
    testo = lambda i, c="title": yt(t)["video"][i]["snippet"][c]
    voci = lambda: json.loads((esiti / "registro.json").read_text())["voci"] if (esiti / "registro.json").exists() else []

    def numero():
        conto[0] += 1
        return f"{time.time_ns():019d}-{conto[0]:016x}"

    def metti(d, x, n=None):
        n = n or numero()
        (d / f"{n}.part").write_text(x if isinstance(x, str) else json.dumps(x), "utf-8"); (d / f"{n}.part").rename(d / f"{n}.json")
        return n

    def aspetta(f, secondi=20):
        fine = time.time() + secondi
        while time.time() < fine:
            if x := f():
                return x
            time.sleep(.05)

    def prova(i, secondi=20, quando=None, **m):
        """Un'anteprima; torna il numero e la risposta."""
        d = {"azione": "ripristina", "video": i, "quando": quando or time.time(), "copia": m["copia"]} if "copia" in m else {"azione": "modifica", "video": i, "quando": quando or time.time(), "modifica": m}
        n = metti(coda / "anteprime", d)
        return n, aspetta(lambda: cc.anteprima(i, n), secondi) if secondi else None

    def chiedi(azione, oggetto, **k):
        return metti(coda, {"azione": azione, "oggetto": oggetto, "quando": time.time(), "guardato": False} | k)

    def voce(n, secondi=25, finito=True):
        return aspetta(lambda: next((v for v in voci() if v["id"] == n and (not finito or v["stato"] != "in_corso")), None), secondi) or {"stato": "MAI", "testo": "", "tipo": None, "inizio": 0}

    # la pagina bucata mette un collegamento, o altro, al posto di anteprime/: l'operaio non legge e non cancella fuori
    A, vecchio = coda / "anteprime", time.time() - 30 * 86400
    fuori_ = [t / "segreti/canale.json", t / "segreti/pannello.json", t / f"segreti/{numero()}.json"]
    for f in fuori_:
        f.exists() or f.write_text(json.dumps({"azione": "modifica", "video": vid(1), "quando": time.time(), "modifica": {"impronta": "x", "titolo": "y"}}))
        os.utime(f, (vecchio, vecchio))
    A.symlink_to(t / "segreti")
    with open(t / "op.log", "w") as giu:
        p = acceso(uscita=giu); time.sleep(4)
    ok(f"anteprime e' un collegamento: fuori niente toccato {[f.name for f in fuori_ if not f.exists()]}", all(f.exists() for f in fuori_) and p.poll() is None)
    ok("e lo scrive nel log", "richieste/anteprime non e' una cartella vera" in (t / "op.log").read_text())
    ok("dal collegamento non si legge", cc.in_attesa() == [] and not list((esiti / "anteprime").glob("*")))
    p.kill(); p.wait(); fuori_[2].unlink(missing_ok=True); (t / "segreti/canale.json").write_text('{"id": "UCfinto"}')
    for nome, fai in (("un file", lambda: A.write_text("x")), ("un collegamento rotto", lambda: A.symlink_to("/nulla/di/che"))):
        A.unlink(); fai(); p = acceso(); time.sleep(2); ok(f"anteprime e' {nome}: l'operaio resta acceso", p.poll() is None); p.kill(); p.wait()
    A.unlink(); A.mkdir(); (esiti / "anteprime").mkdir(exist_ok=True)
    pota = {x: d / f"{numero()}{x}" for d, x in ((A, ".json"), (A, ".part"), (A, ".json.part"), (A, ".altro"), (esiti / "anteprime", ".json"))}
    pota["dentro"] = A / f"{numero()}.json"; pota["dentro"].symlink_to(t / "segreti/canale.json"); pota["nuovo"] = esiti / "anteprime" / f"{numero()}.json"
    for x, f in pota.items():
        if x != "dentro":
            f.write_text("{}"); x == "nuovo" or os.utime(f, (vecchio, vecchio))
    p = acceso(); time.sleep(3); resta = [x for x, f in pota.items() if os.path.lexists(f)]
    ok(f"potati solo i vecchi col nome giusto {resta}", resta == [".altro", "dentro", "nuovo"] and (t / "segreti/canale.json").exists())
    pota["dentro"].unlink()
    v = voce(chiedi("canale_aggiorna", "canale/tutto"))
    e = cc.canale()
    ok(f"aggiorna: {v['stato']} {v['testo']}", v["stato"] == "avvisi" and v["avvisi"] == ["70 copertine non scaricate: resta quella di prima, dove c'era."] and len(e["video"]) == 70 and e["playlist"]["PLuno"]["video"][:2] == [vid(9), vid(3)] and v["punti"] > 3)
    ok("aggiorna: altrui e sparito divisi", list(e["playlist"]["PLuno"]["altrui"]) == ["altrui00000"] and list(e["playlist"]["PLuno"]["spariti"]) == ["sparito0000"])
    imp = lambda i: cc.canale()["video"][i]["impronta"]

    # richieste storte
    cattive = [chiedi("canale_modifica", x) for x in ("", "canale/tutto", vid(1), f"{vid(1)}/../../x", f"{vid(1)}/{numero()}", ["x"])] + [chiedi("canale_aggiorna", vid(1)), chiedi("canale_aggiorna", "canale/tutto", altro=1),
               chiedi("canale_aggiorna", "canale/tutto", quando=time.time() - 3600), chiedi("canale_aggiorna", "canale/tutto", quando=float("nan")), chiedi("canale_anteprima", "canale/tutto"), chiedi("canale_modifica", f"{vid(1)}/{numero()}", testo="x")]
    ok("richieste storte rifiutate", all(voce(i)["stato"] == "rifiutata" for i in cattive) and scritture() == 0)
    (coda / "anteprime/.gia").touch()
    m = {"azione": "modifica", "video": vid(1), "quando": time.time(), "modifica": {"impronta": "x", "titolo": "y"}}
    storte = [metti(coda / "anteprime", x) for x in ("{rotta", "[]", m | {"altro": 1}, m | {"video": "../x"}, m | {"azione": "cancella"}, m | {"modifica": {"impronta": "x"}}, m | {"modifica": {"impronta": "x", "titolo": 3}}, m | {"modifica": {"impronta": "x", "tag": "a"}},
              m | {"modifica": {"impronta": "x", "categoria": "1"}}, m | {"modifica": {"impronta": "x", "titolo": "x" * 500_000}}, {k: v for k, v in m.items() if k != "modifica"} | {"azione": "ripristina", "copia": "../../x"})]
    aspetta(lambda: not cc.in_attesa())
    ok("anteprime storte tolte, nessuna risposta", not cc.in_attesa() and not any(cc.anteprima(vid(1), n) for n in storte) and p.poll() is None)

    # anteprima, conferma
    segreto = "Titolo nuovo con «parole» mai viste"
    n, r = prova(vid(1), impronta=imp(vid(1)), titolo=segreto, descrizione="Una riga.\nCambiata.")
    ok("anteprima: differenze e costo", r and r["risposta"]["ok"] and [d["campo"] for d in r["risposta"]["differenze"]] == ["titolo", "descrizione"] and r["risposta"]["costo"] == 52 and scritture() == 0 and testo(vid(1)) == "Prova 1")
    q = chiedi("canale_modifica", f"{vid(1)}/{n}"); v = voce(q)
    ok(f"modifica: {v['stato']} {v['testo']}", v["stato"] == "fatto" and testo(vid(1)) == segreto and scritture() == 1 and v["titolo"] == "Prova 1")
    ok("l'elenco ha gia' il titolo nuovo, la copia c'e'", cc.canale()["video"][vid(1)]["titolo"] == segreto and cc.storia(vid(1))[0]["titolo"] == "Prova 1" and cc.storia(vid(1))[0]["campi"] == ["titolo", "descrizione"])
    ok("testi mai negli argomenti", all("mai viste" not in json.dumps(x, ensure_ascii=False) for x in log()) and any(x[3][:1] == ["modifica"] for x in log()))
    ok("al comando non arriva altro ambiente", all("SEGRETO_FINTO" not in x[4] and "PANNELLO_FILE" not in x[4] for x in log()))
    ok("stessa anteprima: una volta sola", voce(chiedi("canale_modifica", f"{vid(1)}/{n}"))["stato"] == "rifiutata" and scritture() == 1)
    ok("anteprima di un'altra azione: no", voce(chiedi("canale_ripristina", f"{vid(1)}/{n}"))["stato"] == "rifiutata")
    metti(coda, {"azione": "canale_modifica", "oggetto": f"{vid(1)}/{n}", "quando": time.time(), "guardato": False}, q); time.sleep(3)
    ok("stessa richiesta rimessa in fila: niente", scritture() == 1 and not (coda / f"{q}.json").exists())

    # cambiati nel frattempo: all'anteprima e alla conferma
    vecchia = imp(vid(4)); y = yt(t); y["video"][vid(4)]["snippet"]["title"] = "Cambiato in Studio"; yt(t, video=y["video"])
    n, r = prova(vid(4), impronta=vecchia, titolo="Il mio")
    ok("cambiato all'anteprima: si ferma e dice com'e'", r["risposta"]["tipo"] == "cambiato" and cc.adesso_di(r)["titolo"] == "Cambiato in Studio" and r["modifica"]["titolo"] == "Il mio")
    n, r = prova(vid(4), impronta=cc.adesso_di(r)["impronta"], titolo="Il mio")
    y = yt(t); y["video"][vid(4)]["snippet"]["title"] = "Cambiato ancora"; yt(t, video=y["video"])
    v = voce(chiedi("canale_modifica", f"{vid(4)}/{n}"))
    ok("cambiato alla conferma: niente scritto, testo tenuto", v["stato"] == "errore" and v["tipo"] == "cambiato" and testo(vid(4)) == "Cambiato ancora" and scritture() == 1 and cc.adesso_di(cc.anteprima(vid(4), n))["titolo"] == "Cambiato ancora"
       and cc.anteprima(vid(4), n)["modifica"]["titolo"] == "Il mio")

    # rimetti com'era, limiti, senza parole, quota
    n, r = prova(vid(1), copia=cc.storia(vid(1))[0]["ora"])
    v = voce(chiedi("canale_ripristina", f"{vid(1)}/{n}"))
    ok(f"rimesso com'era: {v['stato']}", v["stato"] == "fatto" and testo(vid(1)) == "Prova 1" and testo(vid(1), "description") == "Una riga.\nUn'altra.")
    ok("limite spiegato", (r := prova(vid(6), impronta=imp(vid(6)), titolo="a <b>")[1]["risposta"])["tipo"] == "limiti" and "< e >" in r["errore"])
    ok("senza parole: fermo prima di scrivere", prova(vid(5), impronta=imp(vid(5)), titolo="x")[1]["risposta"]["tipo"] == "limiti")
    ok("senza parole con un'altra lingua: si puo'", prova(vid(5), impronta=imp(vid(5)), titolo="x", lingua_audio="en")[1]["risposta"]["ok"])
    ok("uguale a prima: nessuna differenza", prova(vid(6), impronta=imp(vid(6)), titolo="Prova 6")[1]["risposta"]["differenze"] == [])
    n, _ = prova(vid(6), impronta=imp(vid(6)), titolo="Sei"); yt(t, modo="quota"); v = voce(chiedi("canale_modifica", f"{vid(6)}/{n}")); yt(t, modo="")
    ok(f"punti finiti: errore chiaro, senza le parole di Google {v['testo'][:60]}", v["stato"] == "errore" and "Punti YouTube di oggi finiti" in v["testo"] and "SEGRETO" not in json.dumps(voci()))

    # esito dubbio: incerto, mai ripetuto, e serve un'anteprima nuova
    n, _ = prova(vid(7), impronta=imp(vid(7)), titolo="Sette"); n2, _ = prova(vid(7), impronta=imp(vid(7)), titolo="Sette bis")
    yt(t, modo="muto"); prima = scritture(); v = voce(chiedi("canale_modifica", f"{vid(7)}/{n}")); time.sleep(3); yt(t, modo=""); (t / "scritto").unlink()
    ok(f"risposta persa: incerto {v['stato']}", v["stato"] == "incerto" and scritture() == prima + 1)
    ok("dopo un incerto le anteprime vecchie non valgono", voce(chiedi("canale_modifica", f"{vid(7)}/{n2}"))["stato"] == "rifiutata" and scritture() == prima + 1)
    n, r = prova(vid(7), impronta=imp(vid(7)), titolo="Sette")
    ok("l'anteprima nuova dice che i testi sono cambiati", r["risposta"]["tipo"] == "cambiato")
    ok("e quella rifatta che e' gia' cosi'", prova(vid(7), impronta=cc.adesso_di(r)["impronta"], titolo="Sette")[1]["risposta"]["differenze"] == [])

    # un montaggio lungo: l'anteprima passa, la modifica aspetta il suo turno
    n, _ = prova(vid(8), impronta=imp(vid(8)), titolo="Otto")
    m = chiedi("monta", "pronto"); voce(m, finito=False); q = chiedi("canale_modifica", f"{vid(8)}/{n}")
    a = time.time(); _, r = prova(vid(9), impronta=imp(vid(9)), titolo="Nove"); a = time.time() - a
    ok(f"anteprima durante un montaggio in {a:.1f} s", r and r["risposta"]["ok"] and a < 5 and voce(m, finito=False)["stato"] == "in_corso" and testo(vid(8)) == "Prova 8")
    v, w = voce(q), voce(m)
    ok("la modifica parte solo dopo il montaggio", v["stato"] == "fatto" and v["inizio"] >= w["fine"] and testo(vid(8)) == "Otto")
    # un altro comando di YouTube: mai insieme al rinnovo del permesso
    prima = len(log()); m = chiedi("completa", "privato"); aspetta(lambda: any(x[2] == "youtube parte" for x in log()[prima:])); prova(vid(9), impronta=imp(vid(9)), titolo="Nove")
    nomi = [x[2] for x in log()[prima:]]
    ok(f"anteprima e comando di YouTube uno dopo l'altro {nomi}", nomi.index("youtube fine") < nomi.index("parte"))
    yt(t, modo="lento2"); prima = len(log()); prova(vid(9), 0, impronta=imp(vid(9)), titolo="Nove"); aspetta(lambda: any(x[2] == "permesso" for x in log()[prima:])); m = chiedi("completa", "privato"); voce(m); yt(t, modo="")
    nomi = [x[2] for x in log()[prima:]]
    ok(f"e al contrario {nomi}", nomi.index("fine") < nomi.index("youtube parte"))

    # cinque anteprime in attesa: chi ha confermato passa dopo quella in corso, non dopo tutte
    n, _ = prova(vid(13), impronta=imp(vid(13)), titolo="Tredici"); yt(t, modo="lento2"); prima = len(log())
    altre = [prova(vid(14 + k), 0, impronta=imp(vid(14 + k)), titolo="x")[0] for k in range(5)]
    aspetta(lambda: any(x[2] == "parte" for x in log()[prima:])); q = chiedi("canale_modifica", f"{vid(13)}/{n}")
    aspetta(lambda: any(x[2] == "scrive" for x in log()[prima:]), 40); nomi = [x[2] for x in log()[prima:]]; yt(t, modo="")
    ok(f"il comando aspetta una anteprima sola {nomi}", nomi.count("parte") == 2 and voce(q)["stato"] == "fatto")
    ok("le altre anteprime arrivano dopo", aspetta(lambda: all(cc.anteprima(vid(14 + k), x) for k, x in enumerate(altre)), 30))

    # togliere un video ha fretta: interrompe l'anteprima (che poi si rifa'), passa anche durante la lettura del canale, e non libera il posto di chi la ospita
    yt(t, modo="lento9"); prima = len(log()); n, _ = prova(vid(20), 0, impronta=imp(vid(20)), titolo="Venti")
    aspetta(lambda: any(x[2] == "parte" for x in log()[prima:])); a = time.time(); q = chiedi("privato", "pubblico"); aspetta(lambda: any(x[2] == "youtube parte" for x in log()[prima:])); a = time.time() - a
    ok(f"mettere privato non aspetta l'anteprima: parte in {a:.1f} s", a < 5 and cc.anteprima(vid(20), n) is None); voce(q); yt(t, modo="")
    ok("l'anteprima interrotta si rifa' da sola", (r := aspetta(lambda: cc.anteprima(vid(20), n), 30)) and r["risposta"]["ok"])
    yt(t, modo="lento3"); m = chiedi("canale_aggiorna", "canale/tutto"); voce(m, finito=False); q = chiedi("privato", "pubblico"); v, w = voce(q, 40), voce(m, 60); yt(t, modo="")
    ok(f"mettere privato passa durante la lettura del canale, che finisce {w['stato']}", 0 < v["inizio"] < w["fine"] and w["stato"] == "avvisi")
    # l'anteprima fa aspettare un altro comando, e intanto arriva chi toglie: si interrompe subito anche allora
    yt(t, modo="lento9"); prima = len(log()); n, _ = prova(vid(21), 0, impronta=imp(vid(21)), titolo="Ventuno")
    aspetta(lambda: any(x[2] == "parte" for x in log()[prima:])); m = chiedi("completa", "privato"); voce(m, finito=False); time.sleep(1); a = time.time(); q = chiedi("privato", "pubblico"); aspetta(lambda: any(x[3][:1] == ["privato"] for x in log()[prima:])); a = time.time() - a
    ok(f"arriva mentre un altro aspetta l'anteprima: parte in {a:.1f} s", a < 6 and cc.anteprima(vid(21), n) is None); voce(q); voce(m); yt(t, modo=""); ok("e l'anteprima si rifa'", (r := aspetta(lambda: cc.anteprima(vid(21), n), 30)) and r["risposta"]["ok"])
    import canale_operaio
    # quello che il comando dice non e' fidato: niente segreti ne' caratteri invisibili nel registro e nella pagina. I testi del video restano com'erano
    (t / "finta").mkdir(); (t / "finta/canale.py").write_text("import json; k = 'ya29.' + 'a' * 30; print(json.dumps({'ok': False, 'tipo': 'rete', 'errore': 'x \u202e ' + k, 'avvisi': ['123456789:' + 'B' * 35, 5], 'adesso': {'titolo': 'a\u200fb ' + k}}))")
    vera_, canale_operaio.APP = canale_operaio.APP, str(t / "finta"); r = canale_operaio.Canale(lambda: None, None, threading.Event(), None, lambda: False).chiama([], None, 10); canale_operaio.APP = vera_
    ok(f"errori e avvisi ripuliti {r['errore']!r} {r['avvisi']}", "ya29" not in r["errore"] and "\u202e" not in r["errore"] and "B" * 9 not in r["avvisi"][0] and r["avvisi"][1] == "5" and r["adesso"]["titolo"].startswith("a\u200fb ya29"))
    c = canale_operaio.Canale(lambda: None, None, threading.Event(), None, lambda: False)
    with c.posto({"azione": "completa", "avanzamento": None}):
        with c.posto({"azione": "privato"}, True):
            dentro = c._libero()
        ok("finita l'urgente il posto resta a chi c'era", not dentro and not c._libero() and not c.fretta)
    ok("e alla fine si libera", c._libero())
    st = t / "uscite/stati_canale.json"; com_era = st.read_text() if st.exists() else None; stato_ = lambda: cc.canale()["video"][vid(9)]["stato"]
    st.write_text(json.dumps({"ora": time.time() + 5, "video": {vid(9): "private"}})); dopo_ = stato_(); st.write_text(json.dumps({"ora": 1e9, "video": {vid(9): "private"}}))
    ok("stato riletto dopo l'elenco: vale quello; prima: no", dopo_ == "privato" and stato_() == "pubblico"); st.write_text(com_era) if com_era else st.unlink()

    # morto a meta' di una modifica: incerto, mai ripetuto
    n, _ = prova(vid(10), impronta=imp(vid(10)), titolo="Dieci"); yt(t, modo="appeso"); prima = scritture(); q = chiedi("canale_modifica", f"{vid(10)}/{n}")
    aspetta(lambda: scritture() == prima + 1); p.kill(); p.wait(); [os.kill(int(x.name), 9) for x in Path("/proc").iterdir() if x.name.isdigit() and f"{t}/app/canale.py".encode() in cp._riga(x)]
    yt(t, modo="")
    vecchia, _ = prova(vid(11), 0, quando=time.time() - 3600, impronta="x", titolo="Undici")
    p = acceso(); v = voce(q); time.sleep(3)
    ok(f"ucciso a meta': incerto, non riparte {v['stato']}", v["stato"] == "incerto" and scritture() == prima + 1)
    r = aspetta(lambda: cc.anteprima(vid(11), vecchia))
    ok("anteprima scaduta: lo dice e tiene il testo", r["risposta"]["tipo"] == "vecchia" and r["modifica"]["titolo"] == "Undici")
    # spento durante un'anteprima: si rifa' da sola
    yt(t, modo="lento9"); n, _ = prova(vid(12), 0, impronta=imp(vid(12)), titolo="Dodici"); time.sleep(2); a = time.time(); p.send_signal(signal.SIGTERM); p.wait(20); a = time.time() - a; yt(t, modo="")
    ok(f"spento durante un'anteprima in {a:.1f} s, richiesta tenuta", a < 5 and cc.in_attesa() == [n])

    # la lettura di ogni giorno: solo da fermo, una volta
    f = t / "uscite/canale/elenco.json"; x = json.loads(f.read_text("utf-8")); x["ora"] = "2026-01-01T10:00:00+00:00"; f.write_text(json.dumps(x), "utf-8")
    m = chiedi("monta", "pronto"); da = time.time(); p = acceso(SOLA="1")
    v = aspetta(lambda: next((v for v in voci() if v["azione"] == "canale_aggiorna" and v.get("sola") and v["stato"] != "in_corso"), None), 30)
    ok("si rilegge da sola, dopo il montaggio", v and v["stato"] == "avvisi" and v["inizio"] >= voce(m)["fine"] > da and cc.canale()["ora"] > da)
    ok("l'anteprima rimasta e' arrivata", aspetta(lambda: cc.anteprima(vid(12), n))["risposta"]["ok"])
    time.sleep(5)
    ok("una volta sola", sum(bool(v.get("sola")) for v in voci()) == 1)
    p.kill(); p.wait(); x["ora"] = "2026-01-01T10:00:00+00:00"; f.write_text(json.dumps(x), "utf-8"); (esiti / "registro.json").write_text('{"voci": []}'); yt(t, modo="rete"); p = acceso(SOLA="1"); time.sleep(8)
    v = [v for v in voci() if v.get("sola")]
    cc.ORA_LETTURA, tenuta = 0, cc.ORA_LETTURA      # come l'operaio di prova: se no fra l'una e le nove di notte il conto e' un altro
    dopo, notte = cc.prossima(1, v, time.time()), cc.prossima(time.time(), [], time.time()); cc.ORA_LETTURA = tenuta       # notte: la mezzanotte che viene
    ok("senza rete: non insiste, riprova dopo un'ora", len(v) == 1 and v[0]["stato"] == "errore" and v[0]["ritenta"] and abs(dopo - min(v[0]["fine"] + 3600, notte)) < 5)
    p.kill(); p.wait()
    cp.esito()


# ------------------------------------------------------------------ parte «pagina»: gli indirizzi, dalla parte di chi attacca e di chi scrive
def pagina():
    import http.client
    t = Path(tempfile.mkdtemp())
    dati(t); accesso(t / "segreti_pannello/pannello.json")
    C = t / "uscite/canale"; (C / "copertine").mkdir(parents=True); (C / "storia" / vid(0)).mkdir(parents=True)
    os.environ.update(ambiente(t)); sys.path.insert(0, "/pannello")
    import uvicorn, canale_comune as cc, canale_pagine as cg, canale_web as cw, comune, sicurezza as sic, web
    sic.apri_registro()

    def v(n, **k):
        return {"id": vid(n), "titolo": f"Prova {n}", "descrizione": "Una riga.", "tag": ["faro", "due parole"], "lingua_audio": "it", "traduzioni": {}, "categoria": "26", "lingua": "it", "impronta": f"{n:032x}", "stato": "pubblico", "programmato": None,
                "caricamento": "processed", "data": f"2026-{n % 12 + 1:02d}-{n % 28 + 1:02d}T10:00:00Z", "secondi": 30 + n * 5, "visite": n, "mi_piace": 1, "commenti": 0, "playlist": [], "copertina": {"file": "x", "v": "1"}} | k
    video = [v(n) for n in range(68)] + [v(0) | {"id": "AAAAAAAAAA1", "titolo": "Un video privato", "stato": "privato"}, v(0) | {"id": "-AAAAAAAAA2", "secondi": None, "mi_piace": None, "copertina": None}]
    video[0] |= {"titolo": OSTILE, "descrizione": OSTILE + "\n</textarea><b>x", "tag": ["<b>tag"], "playlist": ["PLuno"]}
    video[5] |= {"lingua_audio": "zxx"}; video[3] |= {"playlist": ["PLuno"], "titolo": "Città È bella"}
    e = {"ora": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()), "canale": {"id": "UC", "titolo": "Canale <i>"}, "conteggi": {}, "punti": 40, "avvisi": ["Puo' <b>"], "video": video,
         "playlist": [{"id": "PLuno", "titolo": "La mia <i>lista", "descrizione": "<u>", "stato": "pubblico", "video": [vid(3), "altrui00000", vid(0), "sparito0000"], "altrui": {"altrui00000": "<b>altri"}, "non_disponibili": {"sparito0000": ""}, "mancanti": 2}]}
    scrivi = lambda x: ((C / "e.part").write_text(x if isinstance(x, str) else json.dumps(x), "utf-8"), (C / "e.part").replace(C / "elenco.json"))
    for n in range(6):
        (C / f"copertine/{vid(n)}.jpg").write_bytes(b"\xff\xd8finta")
    (t / "segreti/x.jpg").write_bytes(b"\xff\xd8SEGRETISSIMO"); (C / f"copertine/{vid(6)}.jpg").symlink_to(t / "segreti/x.jpg"); (C / f"copertine/{vid(7)}.jpg").write_text("<svg>")
    copia = "20260110-101112-123456"
    (C / "storia" / vid(0) / f"{copia}.json").write_text(json.dumps({"id": vid(0), "ora": copia, "esito": "fatta", "cambi": [{"campo": "titolo", "lingua": None, "dopo": "x"}], "prima": {"snippet": {"title": "<b>Prima", "description": ""}}}))
    (C / "storia" / vid(0) / "20260110-101113-123456.json").write_text("{rotta")
    srv = uvicorn.Server(uvicorn.Config(web.app, host="127.0.0.1", port=8000, server_header=False, date_header=False, access_log=False, log_level="critical", proxy_headers=False, ws="none", http="h11"))
    threading.Thread(target=srv.run, daemon=True).start()
    while not srv.started:
        time.sleep(.05)

    tetti = []                                           # pieno: valgono anche i tetti alle anteprime

    def chiedi(via="/", modulo=None, b=None, origine="http://localhost:8000", metodo=None):
        c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20)
        h = {"cf-connecting-ip": "198.51.100.9"} | ({"Cookie": b} if b else {}) | ({"Content-Type": "application/x-www-form-urlencoded", "Origin": origine} if modulo is not None else {})
        c.request(metodo or ("GET" if modulo is None else "POST"), via, None if modulo is None else modulo if isinstance(modulo, bytes) else urlencode(modulo), h)
        r = c.getresponse(); x = r.status, {k.lower(): v for k, v in r.getheaders()}, r.read(); c.close()
        for f in (web.dentro, web.file_, web.anonimi, *([] if tetti else [cw.anteprime, cw.anteprime_ora])):
            f.d.clear()
        return x
    porta = chiedi()
    for via in ("/progetti", "/playlist", "/playlist/PLuno", f"/canale/{vid(0)}", f"/c/{vid(0)}", "/?cerca=faro", f"/canale/{vid(0)}/anteprima"):
        ok(f"fuori {via}: solo la porta", chiedi(via)[::2] == porta[::2])
    ok("fuori col modulo: solo la porta", chiedi("/aggiorna", {}, metodo="POST")[2] == porta[2] and chiedi(f"/canale/{vid(0)}/anteprima", {"titolo": "x" * 50})[2] == porta[2])
    b = chiedi("/accesso", {"utente": "admin", "password": PAROLA, "codice": codice()})[1]["set-cookie"].split(";")[0]
    s, h, x = chiedi(b=b); x = x.decode()
    g = re.search(r'name="gettone" value="(\w+)"', x)[1]
    ok("mai letto: lo dice e offre il bottone", s == 200 and "non è ancora stato letto" in x and 'action="/aggiorna"' in x)
    scrivi("{rotto"); ok("elenco rotto: pagina intera", (r := chiedi(b=b))[0] == 200 and "non si legge" in r[2].decode())
    scrivi(json.dumps(e | {"video": [{"id": "../x"}, {}, 3, *video]})); ok("video storti saltati, gli altri restano", "3 video non si leggono" in (x := chiedi(b=b)[2].decode()) and "<b>70 video</b>" in x)
    scrivi(e)

    # elenco, filtri, pagine
    s, h, x = chiedi(b=b); x = x.decode(); schede = lambda x: re.findall(r'<li><a href="/canale/([^"]+)"><span', x)
    csp = h["content-security-policy"]
    ok("CSP come prima", re.sub("nonce-[^']+", "N", csp) == "default-src 'none'; script-src 'N'; style-src 'self'; img-src 'self'; media-src 'self'; font-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
    ok("si apre su Canale, coi totali", 'href="/" aria-current=page>Canale' in x and "<b>70 video</b> (69 pubblici, 1 privato)" in x and len(schede(x)) == 24 and "Pagina 1 di 3" in x)
    ok("ultima lettura, prossima, costo", "Letto da YouTube oggi alle" in x and re.search(r"la prossima volta (oggi|domani) alle 09:00", x) and "circa 40 punti" in x)
    ok("niente HTML dai dati", "<script>alert" not in x and "Canale <i>" not in x and "lista</option" not in x.replace("&lt;i&gt;lista", "") and "Può &lt;b&gt;" in x)
    tutti = sum((schede(chiedi(f"/?pagina={n}", b=b)[2].decode()) for n in (1, 2, 3)), [])
    ok("tre pagine, tutti i 70 una volta", len(tutti) == 70 == len(set(tutti)))
    conta = lambda q: int(re.search(r'id="lista">(\d+) ', chiedi("/?" + q, b=b)[2].decode())[1])
    ok("filtri", (conta("stato=privato"), conta("durata=corti"), conta("durata=lunghi"), conta("playlist=PLuno"), conta("playlist=nessuna")) == (1, 32, 37, 2, 68))
    ok("ricerca senza accenti e maiuscole", (conta("cerca=citta+BELLA"), conta("cerca=due+parole&stato=privato"), conta("cerca=nientecosi")) == (1, 1, 0))
    ok("ordine per visite", schede(chiedi("/?ordine=visite", b=b)[2].decode())[0] == vid(67))
    for q in ("stato=<script>", "pagina=0", "pagina=-1", "pagina=999", "pagina=" + "9" * 400, "ordine=x&durata=y&playlist=../..", "a=b&a=c", "cerca=%00%ff%e2%80%ae", "cerca=" + "x" * 5000, "cerca=%22%3E%3Cb%3Eqq"):
        s, _, x = chiedi("/?" + q, b=b)
        ok(f"parametro storto {q[:24]}", s == 200 and b'"><b>qq' not in x and b"x" * 81 not in x and b"\xe2\x80\xae" not in x)
    x = chiedi("/?cerca=prova&durata=corti", b=b)[2].decode()
    ok("il link alla pagina dopo tiene i filtri", re.search(r'href="/\?cerca=prova&amp;durata=corti&amp;pagina=2#lista"', x))
    ok("la ricerca porta ai risultati, non in cima", 'method="get" action="/#lista"' in x and 'id="lista"' in x)
    import canale_pagine as cp_
    k_ = {"chiave": "serie", "id": "AAAAAAAAAA4", "stato": "privato", "telegram": False, "problema": "", "vero": "privato"}
    y = [cp_.legame({"id": k_["id"]}, [k_ | z_], False) for z_ in ({}, {"stato": "pubblico", "vero": "pubblico", "telegram": True})]
    ok("video legato a un progetto: dice dove si pubblica e cosa si toglie", "Si pubblica da lì" in y[0] and "Da lì si toglie" not in y[0] and "Da lì si toglie il video e il post" in y[1] and "#togli" in y[1] and all(z_.count("<p>") + z_.count('<p class') == z_.count("</p>") for z_ in y))
    ok("non chiama Short un video corto", "non è per forza uno Short" in x)

    # playlist, copertine
    x = chiedi("/playlist/PLuno", b=b)[2].decode()
    ok("playlist in ordine, con gli altrui", [x.index(q) for q in ("1. Città", "2. &lt;b&gt;altri", "3. Faro", "4. Senza titolo")] == sorted(x.index(q) for q in ("1. Città", "2. &lt;b&gt;altri", "3. Faro", "4. Senza titolo")) and "altri 2" in x)
    ok("playlist inventata: 404", chiedi("/playlist/PLnulla", b=b)[0] == 404 and chiedi("/playlist", b=b)[0] == 200)
    s, h, x = chiedi(f"/c/{vid(0)}", b=b)
    ok("copertina servita qui", s == 200 and h["content-type"] == "image/jpeg" and h["cache-control"] == "no-store" and x == b"\xff\xd8finta")
    for i in (vid(6), vid(7), vid(8), "nulla", "..%2felenco.json", "zzzzzzzzzzz"):
        s, _, x = chiedi(f"/c/{i}", b=b); ok(f"copertina {i}: 404", s == 404 and b"SEGRETISSIMO" not in x)

    # scheda
    s, _, x = chiedi(f"/canale/{vid(0)}", b=b); x = x.decode()
    ok("scheda: testi innocui, YouTube e Studio", s == 200 and "</textarea><b>" not in x and "<script>alert" not in x and f"https://youtu.be/{vid(0)}" in x and f"studio.youtube.com/video/{vid(0)}/edit" in x)
    ok("scheda: conteggi e storia", f"{len(OSTILE)} di 100 caratteri" in x and "Rimetti com'era" in x and "&lt;b&gt;Prima" in x)
    ok("scheda: progetto sul PC", 'href="/v/privato"' in chiedi("/canale/AAAAAAAAAA1", b=b)[2].decode() and "/v/" not in x)
    # da qui si cambiano solo i testi: chi vuole pubblicare o togliere trova subito dove
    fatti_ = t / "uscite/telegram_fatti.json"; com_era = fatti_.read_text() if fatti_.exists() else None; sch = lambda i: web._vista.update(ora=-99) or chiedi(f"/canale/{i}", b=b)[2].decode()
    fatti_.write_text(json.dumps({"benvenuto": 2, "AAAAAAAAAA1": 5, vid(9): 7}))
    y, z = sch("AAAAAAAAAA1"), sch(vid(9))
    ok("privato col post: rimando a dove si toglie", '<a class="bottone piano" href="/v/privato#togli">Togli il post</a>' in y and 'id="togli"' in chiedi("/v/privato", b=b)[2].decode())
    ok("post di un video senza progetto: il comando per il PC, niente bottone", f"/app/tg.py togli {vid(9)} --si" in z and "/v/" not in z)
    fatti_.write_text(json.dumps({"benvenuto": 2, vid(9): "7"})); ok("numero del post storto: non dice che c'e'", "tg.py togli" not in sch(vid(9)))
    fatti_.write_text("{rotto"); ok("telegram_fatti rovinato: la scheda si apre", chiedi(f"/canale/{vid(9)}", b=b)[0] == 200); fatti_.write_text(com_era) if com_era else fatti_.unlink()
    ok("senza parole: spiegato", "«senza parole»" in chiedi(f"/canale/{vid(5)}", b=b)[2].decode())
    ok("scheda inventata: 404", [chiedi(f"/canale/{i}", b=b)[0] for i in ("nulla", "zzzzzzzzzzz", "..%2f..", "9" * 3000)] == [404] * 4)

    # chiedere un'anteprima
    A, L = t / "coda/richieste/anteprime", t / "coda/esiti/anteprime"; L.mkdir()
    in_fila = lambda: sorted(A.glob("*.json")) if A.is_dir() else []
    via = f"/canale/{vid(9)}/anteprima"
    m = {"gettone": g, "impronta": f"{9:032x}", "da": "", "titolo": "Titolo mio", "descrizione": "Una riga.", "tag": "due parole, faro", "lingua_audio": ""}
    s, _, x = chiedi(via, m, b)
    ok("operaio spento: no, col testo nel modulo", s == 409 and "Titolo mio</textarea>" in x.decode() and "spento" in x.decode() and not in_fila())
    vivo = threading.Event(); vivo.set()
    threading.Thread(target=lambda: [(vivo.wait(), comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time()}), time.sleep(5)) for _ in range(99)], daemon=True).start(); time.sleep(.3)
    ok("senza gettone, da un altro sito: no", chiedi(via, m | {"gettone": ""}, b)[0] == 403 and chiedi(via, m, b, "https://evil.test")[0] == 403 and not in_fila())
    ok("modulo enorme: 413", chiedi(via, m | {"descrizione": "x" * 300_000}, b)[0] == 413 and chiedi("/aggiorna", {"gettone": g, "x": "x" * 5000}, b)[0] == 413 and chiedi("/azione", {"gettone": g, "x": "x" * 5000}, b)[0] == 413)
    ok("niente cambiato: lo dice", "Non hai cambiato niente" in chiedi(via, m | {"titolo": "Prova 9"}, b)[2].decode() and not in_fila())
    s, _, x = chiedi(via, m | {"titolo": "y" * 101, "descrizione": "z" * 5003}, b)
    ok("troppo lungo: quanto togliere, testo tenuto", s == 409 and "Togline 1." in x.decode() and "y" * 101 in x.decode() and "z" * 5003 in x.decode() and not in_fila())
    ok("tag troppi: testo tenuto", (r := chiedi(via, m | {"tag": ",".join(f"parola {n}" for n in range(60))}, b))[0] == 409 and "parola 59" in r[2].decode())
    s, _, x = chiedi(via, m | {"impronta": "f" * 32}, b); x = x.decode()
    ok("pagina vecchia: conflitto, testo mio e testo di adesso", s == 409 and "Titolo mio</textarea>" in x and "Adesso su YouTube" in x and "Prova 9</div>" in x and f'name="impronta" value="{9:032x}"' in x)
    faccine = "\U0001F600" * 5000
    s, h, _ = chiedi(via, m | {"descrizione": faccine + "\r\n"}, b)
    n = h["location"].rsplit("/", 1)[1]; d = json.loads(in_fila()[0].read_text("utf-8"))
    ok("5000 faccine passano, solo i campi cambiati", s == 303 and h["location"] == f"/canale/{vid(9)}/{n}" and d["modifica"] == {"titolo": "Titolo mio", "descrizione": faccine, "impronta": f"{9:032x}"} and cc.richiesta_buona(d))
    via = h["location"]
    s, h, x = chiedi(via, b=b); ok("attesa: si ricarica da sola", s == 200 and h.get("refresh") == "2" and "pochi secondi" in x.decode())
    ok("numero di un altro video, inventato: 404", chiedi(f"/canale/{vid(8)}/{n}", b=b)[0] in (200, 404) and chiedi(f"/canale/{vid(9)}/{'1' * 19}-{'a' * 16}", b=b)[0] == 404 and chiedi(f"/canale/{vid(9)}/..%2f..", b=b)[0] == 404)

    def risponde(n, i=vid(9), d=d, **r):
        [f.unlink() for f in in_fila()]
        comune.scrivi_json(L / f"{n}.json", d | {"id": n, "letta": time.time(), "risposta": {"ok": True, "id": i, "titolo_ora": "Prova 9", "impronta": f"{9:032x}", "avvisi": ["Al video manca la lingua: YouTube mettera' da solo «en-US»."], "costo": 52, "scritto": False, "differenze": [
            {"campo": "titolo", "lingua": None, "prima": "Prova 9", "dopo": "Titolo <b>mio"}, {"campo": "tag", "lingua": None, "prima": ["a", "<i>"], "dopo": ["a", "nuovo"], "aggiunti": ["nuovo"], "tolti": ["<i>"]}]} | r})
    risponde(n)
    s, h, x = chiedi(via, b=b); x = x.decode()
    ok("anteprima: prima e dopo, avvisi, costo", s == 200 and "refresh" not in h and "<del>Prova 9</del>" in x and "&lt;b&gt;" in x and "Titolo <b>" not in x and "<ins>nuovo</ins>" in x and "<del>&lt;i&gt;</del>" in x and "metterà" in x and "52 punti" in x)
    pj = t / "uscite/punti.jsonl"; c0 = pj.read_text() if pj.exists() else None; pj.write_text(json.dumps({"ts": int(time.time()), "m": "videos.list", "c": 0, "da": "pagina", "finiti": 1}) + "\n"); x = chiedi(via, b=b)[2].decode()
    ok("anteprima a punti finiti: lo dice, senza il conto che lo smentisce", "i punti sono finiti" in x and "Usati finora" not in x); pj.write_text(c0) if c0 is not None else pj.unlink()
    ok("anteprima di un altro video: 404", chiedi(f"/canale/{vid(8)}/{n}", b=b)[0] == 404 and chiedi(f"/canale/{vid(8)}/{n}", {"gettone": g}, b)[0] == 404)
    ok("torna a modificare: col testo", "Titolo mio</textarea>" in chiedi(f"/canale/{vid(9)}?testo={n}", b=b)[2].decode() and "Titolo mio" not in chiedi(f"/canale/{vid(9)}?testo=../{n}", b=b)[2].decode())
    coda = lambda: [json.loads(f.read_text()) for f in (t / "coda/richieste").glob("*.json")]
    stati = []
    fili = [threading.Thread(target=lambda: stati.append(chiedi(via, {"gettone": g, "titolo": "altro"}, b)[0])) for _ in range(5)]
    [q.start() for q in fili]; [q.join() for q in fili]
    ok(f"cinque conferme insieme: una richiesta, senza testi {stati}", stati == [303] * 5 and [set(q) for q in coda()] == [{"azione", "oggetto", "quando", "guardato"}] and coda()[0]["oggetto"] == f"{vid(9)}/{n}")
    ok("in fila: si ricarica da sola", chiedi(via, b=b)[1].get("refresh") == "3" and f'<a href="/canale/{vid(9)}/{n}">Prova 9</a>' in chiedi(f"/canale/{vid(9)}", b=b)[2].decode())
    [f.unlink() for f in (t / "coda/richieste").glob("*.json")]
    voce = {"id": "1" * 19 + "-" + "a" * 16, "azione": "canale_modifica", "oggetto": f"{vid(9)}/{n}", "titolo": "<i>x", "stato": "fatto", "avanzamento": None, "testo": "Testi cambiati su YouTube.", "righe": [], "inizio": time.time(), "fine": time.time(), "punti": 53, "caricamenti": 0, "giorno": ""}
    reg = lambda **k: comune.scrivi_json(t / "coda/esiti/registro.json", {"voci": [voce | k]})
    reg(); ok("fatto", "data-fatto" in chiedi(via, b=b)[2].decode() and chiedi(via, {"gettone": g}, b)[0] == 303 and not coda())
    ok("fra le azioni del PC si vede, innocua", "Modifica dei testi" in (x := chiedi("/progetti", b=b)[2].decode()) and "<i>x" not in x)
    reg(stato="errore", testo="Punti finiti."); ok("non riuscita: col testo", "Titolo mio</textarea>" in (x := chiedi(via, b=b)[2].decode()) and "Punti finiti." in x)
    reg(stato="incerto", testo="Boh."); x = chiedi(via, b=b)[2].decode(); ok("incerta: niente bottone per ripetere", "Non si sa com’è finita" in x and f'action="{via}"' not in x and f"?testo={n}" in x)
    (t / "coda/esiti/registro.json").unlink()
    comune.scrivi_json(L / f"{n}.json", json.loads((L / f"{n}.json").read_text("utf-8")) | {"letta": time.time() - 1900}); ok("anteprima vecchia: non si conferma", "è vecchia" in chiedi(via, b=b)[2].decode() and chiedi(via, {"gettone": g}, b)[0] == 409 and not coda())
    risponde(n, ok=False, tipo="cambiato", errore="x", adesso=v(9, titolo="Da Studio", impronta="e" * 32)); x = chiedi(via, b=b)[2].decode()
    ok("cambiato: i due testi, impronta nuova", "Titolo mio</textarea>" in x and "Da Studio</div>" in x and f'value="{"e" * 32}"' in x and f'name="da" value="{n}"' in x and 'autocapitalize="none">\ndue parole' not in x)
    s, h, _ = chiedi(f"/canale/{vid(9)}/anteprima", m | {"impronta": "e" * 32, "da": n}, b)
    d2 = json.loads(in_fila()[0].read_text("utf-8")); ok("e si riparte da quelli", s == 303 and d2["modifica"] == {"titolo": "Titolo mio", "impronta": "e" * 32} and d2["da"] == n and cc.richiesta_buona(d2))
    n2 = h["location"].rsplit("/", 1)[1]; risponde(n2, d=d2, ok=False, tipo="limiti", errore="No."); ok("poi un errore: resta quella partenza", f'value="{"e" * 32}"' in chiedi(h["location"], b=b)[2].decode())

    # l'operaio prende la richiesta mentre la pagina legge: non deve sparire ne' dalla fila ne' dal registro
    risponde(n); vero = web.registro; q_ = f"{time.time_ns():019d}-{'b' * 16}"
    for z, atteso in (("/", (f"{n}&quot;: &quot;coda", f"{n}&quot;: &quot;in_corso")), (via, ("In fila", "Sto cambiando"))):
        comune.scrivi_json(t / "coda/esiti/registro.json", {"voci": []}); comune.scrivi_json(t / f"coda/richieste/{q_}.json", {"azione": "canale_modifica", "oggetto": f"{vid(9)}/{n}", "quando": time.time(), "guardato": False})

        def passaggio():
            x = vero(); web.registro = vero
            reg(id=q_, stato="in_corso", fine=None); (t / f"coda/richieste/{q_}.json").unlink()
            return x
        web.registro = passaggio; x = chiedi(z, b=b)[2].decode(); ok(f"presa mentre si guarda {z[:8]}: si vede", any(y in x for y in atteso))
    (t / "coda/esiti/registro.json").unlink()

    # conferma rifiutata: si torna al testo
    risponde(n); vivo.clear(); comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": 1}, 1)
    s, _, x = chiedi(via, {"gettone": g}, b); x = x.decode(); vivo.set(); comune.scrivi_json(t / "coda/esiti/battito.json", {"ora": time.time()}, 1)
    ok("conferma rifiutata: link all'anteprima e al testo", s == 409 and "spento" in x and f'href="{via}"' in x and f'href="/canale/{vid(9)}?testo={n}#testi"' in x and not coda())

    # l'elenco manca o si rompe mentre si scrive: il testo resta nella pagina
    lungo = m | {"titolo": "TESTO MIO <b>LUNGO", "descrizione": "Riga mia.\nAltra.", "tag": "mio, tuo", "base": cc.segni(video[9])}
    for nome, rompi in (("assente", lambda: (C / "elenco.json").unlink()), ("rotto", lambda: scrivi("{rotto"))):
        rompi(); risponde(n)
        s, _, x = chiedi(f"/canale/{vid(9)}/anteprima", lungo, b); x = x.decode()
        ok(f"elenco {nome}, invio: testo nel modulo, da rimandare", s == 503 and "TESTO MIO &lt;b&gt;LUNGO</textarea>" in x and "Riga mia.\nAltra.</textarea>" in x and "mio, tuo</textarea>" in x and f'name="impronta" value="{9:032x}"' in x and "Riprova" in x and "LUNGO" not in re.sub(r"<textarea.*?</textarea>", "", x, flags=re.S))
        s, _, x = chiedi(via, b=b); ok(f"elenco {nome}: l'anteprima si vede e si conferma", s == 200 and "<del>Prova 9</del>" in x.decode() and "Sì, cambia" in x.decode())
        ok(f"elenco {nome}: conferma", chiedi(via, {"gettone": g}, b)[0] == 303 and len(coda()) == 1); [f.unlink() for f in (t / "coda/richieste").glob("*.json")]
        reg(); ok(f"elenco {nome}: esito", "data-fatto" in chiedi(via, b=b)[2].decode()); reg(stato="errore", testo="Punti finiti.")
        x = chiedi(via, b=b)[2].decode(); ok(f"elenco {nome}: non riuscita, testo da copiare", "Punti finiti." in x and "Titolo mio</textarea>" in x and "Riprova l" not in x); (t / "coda/esiti/registro.json").unlink()
        risponde(n, ok=False, tipo="limiti", errore="No."); x = chiedi(via, b=b)[2].decode(); ok(f"elenco {nome}: anteprima non riuscita, testo da copiare", "Titolo mio</textarea>" in x and "No." in x)
        ok(f"elenco {nome}: scheda e playlist lo dicono", all((r := chiedi(z, b=b))[0] == 503 and "non si legge" in r[2].decode() for z in (f"/canale/{vid(9)}", "/playlist", "/playlist/PLuno")) and "Titolo mio</textarea>" in chiedi(f"/canale/{vid(9)}?testo={n}", b=b)[2].decode())
        ok(f"elenco {nome}: niente richieste, indirizzi storti e copertine 404", not in_fila() and chiedi("/canale/nulla", b=b)[0] == 404 and chiedi(f"/c/{vid(0)}", b=b)[0] == 404 and chiedi("/canale/nulla/anteprima", lungo, b)[0] == 404)
    scrivi(e); s, _, x = chiedi(f"/canale/{vid(9)}/anteprima", lungo, b); ok("tornato l'elenco, lo stesso modulo passa", s == 303); [f.unlink() for f in in_fila()]
    scrivi(e | {"video": [z for z in video if z["id"] != vid(9)]}); s, _, x = chiedi(f"/canale/{vid(9)}/anteprima", lungo, b); ok("video sparito dall'elenco: lo dice, col testo", s == 404 and "TESTO MIO &lt;b&gt;LUNGO</textarea>" in x.decode() and "non è più nell&#x27;elenco" in x.decode())

    # testi cambiati a pagina aperta: i campi mai toccati prendono quelli nuovi
    scrivi(e | {"video": [z | ({"titolo": "Corretto in Studio", "impronta": "d" * 32} if z["id"] == vid(9) else {}) for z in video]})
    s, _, x = chiedi(f"/canale/{vid(9)}/anteprima", m | {"titolo": "Prova 9", "tag": "due parole, faro, mio", "base": cc.segni(video[9])}, b); x = x.decode()
    ok("conflitto: il titolo mai toccato non torna vecchio", s == 409 and "Corretto in Studio</textarea>" in x and "Prova 9</textarea>" not in x and "due parole, faro, mio</textarea>" in x and 'data-partenza="faro, due parole"' in x and x.count("Adesso su YouTube") == 1)
    risponde(n); x = chiedi(f"/canale/{vid(9)}?testo={n}", b=b)[2].decode(); ok("testi di partenza accanto a quelli scritti", 'data-partenza="Corretto in Studio"' in x and "Titolo mio</textarea>" in x)

    # valori strani: mai un 500
    pl = e["playlist"][0]; storto = "a\ud83dz"
    for nome, x in {"stato della playlist": e | {"playlist": [pl | {"stato": ["x"]}]}, "stato mappa": e | {"playlist": [pl | {"stato": {}}]}, "data 9999": e | {"video": [v(9, data="9999-12-31T23:59:59Z", programmato="9999-12-31T23:59:59Z")]}, "data 0001": e | {"video": [v(9, data="0001-01-01T00:00:00Z")]},
                    "mezza faccina": e | {"canale": {"id": "UC", "titolo": storto}, "avvisi": [storto], "video": [v(9, titolo=storto, descrizione=storto, tag=[storto], stato=storto, categoria=storto, lingua=storto, lingua_audio=storto, traduzioni={storto: {}}, playlist=["PLuno"])], "playlist": [pl | {"titolo": storto, "descrizione": storto, "altrui": {"altrui00000": storto}}]},
                    "ora 9999": e | {"ora": "9999-12-31T23:59:59Z"}}.items():
        scrivi(x); c = {z: chiedi(z, b=b)[0] for z in ("/", "/?cerca=a&playlist=PLuno", "/playlist", "/playlist/PLuno", f"/canale/{vid(9)}")}; ok(f"{nome}: nessun 500 {c}", all(q == (200 if nome != "ora 9999" or z[:2] in ("/", "/?") else 503) for z, q in c.items()))
    scrivi(e); ok("giorno fuori dal mondo", cg.giorno("9999-12-31T23:59:59Z") == "data ignota")

    # filtro Playlist: il numero e' quello dei video che si vedono
    x = chiedi("/?playlist=PLuno", b=b)[2].decode()
    ok("playlist: numero giusto, e dice degli altri", re.search(r'<option value="PLuno" selected>[^<]*\((\d+)\)', x)[1] == str(conta("playlist=PLuno")) == "2" and "ci sono anche 2 video" in x and 'href=\'/playlist/PLuno\'' in x)

    # rimetti com'era, aggiorna, tetti
    s, h, _ = chiedi(f"/canale/{vid(0)}/anteprima", {"gettone": g, "copia": copia}, b)
    ok("rimetti com'era: chiede l'anteprima", s == 303 and json.loads(in_fila()[0].read_text())["copia"] == copia)
    ok("copia inventata: 404", chiedi(f"/canale/{vid(0)}/anteprima", {"gettone": g, "copia": "20260110-101112-999999"}, b)[0] == 404 and chiedi(f"/canale/{vid(1)}/anteprima", {"gettone": g, "copia": copia}, b)[0] == 404)
    [f.unlink() for f in in_fila()]
    ok("aggiorna due volte: una richiesta", [chiedi("/aggiorna", {"gettone": g}, b)[0] for _ in range(2)] == [303, 303] and len(coda()) == 1 and coda()[0]["azione"] == "canale_aggiorna")
    ok("in fila: la pagina lo dice", "data-attesa" in chiedi(b=b)[2].decode())
    c = []
    for _ in range(8):
        [f.unlink() for f in (t / "coda/richieste").glob("*.json")]; c.append(chiedi("/aggiorna", {"gettone": g}, b)[0])
    ok(f"tetto alle letture {c}", c.count(303) == 5 and c[-1] == 409)
    tetti.append(1); c = [chiedi(f"/canale/{vid(9)}/anteprima", m, b) for _ in range(6)]
    ok("al massimo cinque anteprime in attesa", [q[0] for q in c] == [303] * 5 + [429] and "Titolo mio</textarea>" in c[-1][2].decode())
    c = []
    for _ in range(14):
        [f.unlink() for f in in_fila()]; c.append(chiedi(f"/canale/{vid(9)}/anteprima", m, b)[0])
    ok(f"tetto alle anteprime al minuto {c}", c[-1] == 429)

    # conti
    from datetime import datetime
    ora = lambda *a: datetime(*a, tzinfo=cc.ROMA).timestamp()
    P, d9, d10 = cc.prossima, ora(2026, 3, 10, 9), ora(2026, 3, 11, 9)
    p = lambda **k: {"azione": "canale_aggiorna", "sola": True, "inizio": d9 + 60, "fine": d9 + 90, "ritenta": True} | k
    ok("prossima lettura", (P(d9 - 9e4, [], d9 - 60), P(d9 + 5, [], d9 + 60), P(d9 - 60, [], d9 + 60), P(None, [], d9 + 60)) == (d9, d10, d9 + 60, d9 + 60))
    ok("prossima dopo un guasto", (P(1, [p()], d9 + 100), P(1, [p()] * 3, d9 + 100), P(1, [p(ritenta=False)], d9 + 100), P(1, [p(inizio=d9 - 9e4)], d9 + 100)) == (d9 + 3690, d10, d10, d9 + 100))
    ok("cambio d'ora", P(ora(2026, 10, 24, 10), [], ora(2026, 10, 24, 12)) == ora(2026, 10, 25, 9))
    a, z = cg.confronto("uno\ndue\ntre\nquattro\ncinque\nsei vecchio", "uno\ndue\ntre\nquattro\ncinque\nsei nuovo")
    ok("confronto: parole segnate, righe uguali raccolte", a.endswith("sei <del>vecchio</del>") and z.endswith("sei <ins>nuovo</ins>") and "righe uguali" in a)
    peggio = time.time(); cg.confronto("a ! " * 1250, "! b " * 1250); cg.confronto("\n".join("ab" * 1250), "\n".join("ba" * 1250)); cg.confronto("ab " * 1600, "ba " * 1600); peggio = time.time() - peggio
    ok(f"confronto: al peggio {peggio:.1f} s", peggio < 6)
    righe = Path(os.environ["SICUREZZA_LOG"]).read_text("utf-8"); ok("registro attacchi: niente testi ne' ricerche", "Titolo mio" not in righe and "citta" not in righe)
    cp.esito()


# ------------------------------------------------------------------ parte «occhi»: Chromium, web e operaio in due container come dal vero
def servi():
    t = Path("/dati")
    while not (t / "pronto").exists():
        time.sleep(.1)
    os.execvpe(sys.executable, [sys.executable, "/pannello/web.py"], os.environ | ambiente(t))


def occhi():
    from playwright.sync_api import sync_playwright
    t = Path("/dati")
    foto_ = Path("/foto") if Path("/foto").is_dir() else None
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180", "-frames:v", "1", "/tmp/m.jpg"], check=True)
    mondo(t, Path("/tmp/m.jpg").read_bytes()); accesso(t / "segreti_pannello/pannello.json")
    C = t / "uscite/canale"; (C / "copertine").mkdir(parents=True)
    os.environ.update(ambiente(t)); sys.path.insert(0, "/pannello")
    x = subprocess.run([sys.executable, f"{t}/app/canale.py", "aggiorna"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    e = json.loads((C / "elenco.json").read_text("utf-8"))
    for q in e["video"]:
        q["copertina"] = {"file": "x", "v": "1"}; shutil.copy("/tmp/m.jpg", C / f"copertine/{q['id']}.jpg")
    (C / "elenco.json").write_text(json.dumps(e), "utf-8")
    A, B, parola, lista = "AAAAAAAAAA1", vid(20), "privato", "PLuno"
    (t / "pronto").touch()
    op = op_ = subprocess.Popen([sys.executable, "-c", OPERAIO], env=os.environ)
    guai, bianco, usati = [], "http://localhost:8000", []
    titolo = lambda i: yt(t)["video"][i]["snippet"]["title"]
    f_e = C / "elenco.json"

    def bozze_(pg, i, chi, giro, vedi):
        """La bozza: solo i campi toccati, i vuoti compresi, e niente avvisi per quello che e' gia' passato."""
        bozza = lambda: json.loads(pg.evaluate(f"localStorage.getItem('bozza:{i}')") or "{}")
        val, D = lambda c: pg.input_value(f"[name={c}]"), "Descrizione di prima.\nSeconda riga."

        def parti(tit):
            y = yt(t); s = y["video"][i]["snippet"]; s |= {"title": tit, "description": D, "tags": ["faro", "uno"], "defaultAudioLanguage": "it"}; yt(t, video=y["video"], modo="")
            subprocess.run([sys.executable, f"{t}/app/canale.py", "aggiorna"], capture_output=True, stdin=subprocess.DEVNULL)
            pg.evaluate("localStorage.clear()"); pg.goto(bianco + f"/canale/{i}")

        def anteprima():
            pg.click("button:text('Vedi l')"); pg.wait_for_selector("text=Così cambia", timeout=30000)

        def cambia_elenco(**k):
            e = json.loads(f_e.read_text("utf-8")); next(x for x in e["video"] if x["id"] == i).update(k); f_e.write_text(json.dumps(e), "utf-8")
        # solo un tag, poi il titolo cambia in Studio
        salvo = f_e.read_text("utf-8"); parti("Primo titolo"); pg.fill("[name=tag]", "faro, uno, due"); anteprima(); pg.click("text=No, torna a modificare"); pg.wait_for_selector("form[data-rimesso]")
        ok(f"{chi} bozza: solo il campo toccato {list(bozza().get('testi', {}))}", list(bozza().get("testi", {})) == ["tag"])
        cambia_elenco(titolo="Corretto in Studio", impronta="9" * 32); pg.goto(bianco + f"/canale/{i}"); pg.wait_for_selector(".bozza:not([hidden])")
        ok(f"{chi} bozza: il titolo nuovo resta, il tag torna", val("titolo") == "Corretto in Studio" and "due" in val("tag") and "già come adesso" in pg.inner_text(".bozza:not([hidden])") and pg.locator(".adesso_yt").count() == 0)
        cambia_elenco(tag=["altro"], impronta="8" * 32); pg.reload(); pg.wait_for_selector(".bozza:not([hidden])")
        ok(f"{chi} bozza: dice quale campo e mostra adesso", "i tag" in pg.inner_text(".bozza:not([hidden])") and pg.inner_text(".adesso_yt .foglio") == "altro" and "due" in val("tag")); vedi("bozza_cambiata")
        pg.fill("[name=titolo]", "Anche il titolo"); time.sleep(.5); pg.reload(); pg.wait_for_selector(".bozza:not([hidden])"); ok(f"{chi} bozza: l'avviso resta dopo altre modifiche", pg.inner_text(".adesso_yt .foglio") == "altro" and val("titolo") == "Anche il titolo")
        pg.click("button:text('Butta')"); ok(f"{chi} bozza: buttata, via anche i testi di adesso", pg.locator(".adesso_yt").count() == 0 and val("tag") == "altro" and not bozza())
        # svuotare e' una modifica
        parti("Secondo titolo"); pg.fill("[name=descrizione]", ""); pg.fill("[name=tag]", ""); pg.fill("[name=titolo]", "Titolo e basta"); anteprima(); pg.click("text=No, torna a modificare"); pg.wait_for_selector("form[data-rimesso]"); pg.goto(bianco + f"/canale/{i}"); pg.wait_for_selector(".bozza:not([hidden])")
        ok(f"{chi} bozza: i campi svuotati restano vuoti", val("descrizione") == "" and val("tag") == "" and val("titolo") == "Titolo e basta")
        # rimesso a mano com'era
        parti("Terzo titolo"); pg.fill("[name=tag]", "faro, uno, tre"); anteprima(); pg.click("text=No, torna a modificare"); pg.wait_for_selector("form[data-rimesso]"); pg.fill("[name=tag]", "uno, faro"); pg.goto(bianco)
        ok(f"{chi} bozza: rimesso com'era, nessun avviso", pg.locator("#bozze a").count() == 0 and not bozza())
        # confermata e pagina chiusa subito
        parti("Quarto titolo"); pg.fill("[name=titolo]", mio := f"Confermato e chiuso {giro}"); anteprima(); yt(t, modo="lento3"); pg.click("button:text('Sì, cambia')"); pg.wait_for_selector("h1:text-matches('In fila|Sto cambiando')"); pg.goto(bianco)
        ok(f"{chi} bozza: confermata e in corso, non e' «non finita» {pg.locator('#bozze').inner_text()} {bozza()} {titolo(i)} {pg.locator('#bozze').get_attribute('data-esiti')[-120:]}", pg.locator("#bozze a").count() == 0 and bozza().get("mandata"))
        pg.goto(bianco + f"/canale/{i}"); ok(f"{chi} bozza: in corso, la scheda non la rimette", pg.locator(".bozza:not([hidden])").count() == 0)
        fine = time.time() + 30
        while titolo(i) != mio and time.time() < fine: time.sleep(.2)
        yt(t, modo=""); time.sleep(4); pg.goto(bianco); ok(f"{chi} bozza: passata, tolta da sola", titolo(i) == mio and pg.locator("#bozze a").count() == 0 and not bozza())
        # confermata ma non riuscita
        parti("Quinto titolo"); pg.fill("[name=titolo]", "Senza punti"); anteprima(); yt(t, modo="quota")
        with pg.expect_navigation(): pg.click("button:text('Sì, cambia')")
        pg.goto(bianco); time.sleep(6); yt(t, modo=""); pg.reload()
        ok(f"{chi} bozza: non riuscita, lo dice", "Modifica non riuscita" in pg.inner_text("#bozze")); vedi("bozza_non_riuscita", False); pg.click("#bozze a"); pg.wait_for_selector("form[data-rimesso]"); ok(f"{chi} bozza: e c'e' il testo", val("titolo") == "Senza punti")
        # una anteprima vecchia confermata non porta via un testo piu' nuovo
        parti("Sesto titolo"); pg.fill("[name=titolo]", "Quello vecchio"); anteprima(); vecchia = pg.url; pg.goto(bianco + f"/canale/{i}"); pg.fill("[name=titolo]", "Quello nuovo"); time.sleep(.5); pg.goto(vecchia); pg.click("button:text('Sì, cambia')"); pg.wait_for_selector("h1:text('Fatto')", timeout=40000)
        ok(f"{chi} bozza: il testo piu' nuovo resta", bozza().get("testi", {}).get("titolo") == "Quello nuovo")
        # elenco rotto mentre si scrive
        parti("Settimo titolo"); pg.fill("[name=titolo]", "Testo da non perdere"); buono = f_e.read_text("utf-8"); f_e.write_text("{rotto"); pg.click("button:text('Vedi l')"); pg.wait_for_selector("text=non si legge")
        ok(f"{chi}: elenco rotto, testo nella pagina", val("titolo") == "Testo da non perdere"); vedi("elenco_rotto"); f_e.write_text(buono, "utf-8"); pg.click("button:text('Riprova')"); pg.wait_for_selector("text=Così cambia", timeout=30000)
        # conferma con l'operaio spento
        op_.send_signal(signal.SIGSTOP); b_ = t / "coda/esiti/battito.json"; b_.write_text('{"ora": 1}'); pg.click("button:text('Sì, cambia')"); pg.wait_for_selector("text=Non si può fare adesso"); vedi("conferma_rifiutata", False); op_.send_signal(signal.SIGCONT)
        fine = time.time() + 20
        while (not b_.exists() or json.loads(b_.read_bytes() or b'{"ora": 1}')["ora"] == 1) and time.time() < fine: time.sleep(.2)       # prima che il battito torni, il resto troverebbe l'operaio spento
        ok(f"{chi}: conferma rifiutata, la bozza resta non finita", bozza().get("testi", {}).get("titolo") == "Testo da non perdere" and not bozza().get("mandata")); pg.click("text=Torna all'anteprima"); pg.wait_for_selector("text=Così cambia")
        pg.evaluate("localStorage.clear()"); guai[:] = [x for x in guai if "503" not in x]; f_e.write_text(salvo, "utf-8"); e = json.loads(salvo); l = next(p for p in e["playlist"] if p.get("altrui")); mie = sum(l["id"] in v["playlist"] for v in e["video"])
        pg.goto(bianco + f"/?playlist={l['id']}#lista"); ok(f"{chi}: filtro playlist, numero del menu = video trovati ({mie})", pg.locator("select[name=playlist] option:checked").inner_text().endswith(f"({mie})") and pg.inner_text("#lista").startswith(f"{mie} ")); vedi("filtro_playlist", False)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for giro, (w, h, js) in enumerate([(393, 852, True), (1280, 800, True), (393, 852, False)]):
            cx = br.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, java_script_enabled=js, extra_http_headers={"cf-connecting-ip": f"192.0.2.{giro + 1}"})
            pg = cx.new_page(); chi = f"{w}{'' if js else ' senza JavaScript'}"
            pg.on("console", lambda m: guai.append(m.text) if m.type in ("error", "warning") and "409" not in m.text else None); pg.on("pageerror", lambda x: guai.append(str(x)))
            passo, vera = [0], pg.wait_for_selector

            def attendi(x, **k):                         # se non arriva, si vede dove si era
                try:
                    return vera(x, **k)
                except Exception:
                    print("PAGINA", pg.url, pg.inner_text("main")[:500], "..", [x.inner_text() for x in pg.locator(".allarme, h1, .lavori, .bozza").all()], flush=True)
                    raise
            pg.wait_for_selector = attendi

            def vedi(nome, intera=True):
                pg.wait_for_load_state("load")           # senza, a PC carico si misura prima dei fogli di stile
                largo = pg.evaluate("document.documentElement.scrollWidth"); ok(f"{chi} {nome}: niente fuori dallo schermo ({largo})", largo <= w)
                if w < 500:
                    corti = pg.evaluate("[...document.querySelectorAll('button,select,textarea,input:not([type=hidden],[type=checkbox]),nav a')].filter(b=>b.offsetParent&&b.offsetHeight<44).map(b=>b.outerHTML.slice(0,80))")
                    ok(f"{chi} {nome}: da dito {corti}", not corti)
                if foto_ and js:
                    passo[0] += 1
                    pg.evaluate("(async()=>{document.querySelectorAll('img[loading]').forEach(i=>i.loading='eager');await Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))})()")
                    pg.screenshot(path=foto_ / f"{w}_{passo[0]:02d}_{nome}.png", full_page=intera)

            def entra():
                fine = time.time() + 65
                while True:
                    c = codice()
                    if c in usati:                       # un codice vale una volta sola: si aspetta il prossimo
                        time.sleep(1); ok("codice nuovo in tempo", time.time() < fine) if time.time() > fine else None
                        continue
                    break
                usati.append(c); pg.fill("[name=utente]", "admin"); pg.fill("[name=password]", PAROLA); pg.fill("[name=codice]", c); pg.click("button"); pg.wait_for_selector("header")
            for k in range(80):
                try:
                    pg.goto(bianco); break
                except Exception:
                    time.sleep(.25)
            guai.clear(); entra()
            ok(f"{chi}: si apre su Canale, 70 video", "70 video" in pg.inner_text(".totali") and pg.locator(".menu nav a[aria-current]").text_content() == "Canale")
            if w < 720:                                  # il menu si apre anche senza JavaScript
                pg.click(".menu summary"); ok(f"{chi}: menu aperto, dieci voci", pg.locator(".menu nav a:visible").count() == 10 and pg.locator(".barra").is_hidden()); vedi("menu", False); pg.click(".menu summary")
            rotte = pg.evaluate("Promise.all([...document.images].map(i=>(i.loading='eager',i.decode().then(()=>0,()=>1)))).then(x=>x.reduce((a,b)=>a+b,0))")
            ok(f"{chi}: copertine tutte aperte, da qui", rotte == 0 and pg.evaluate("[...document.images].every(i=>i.src.startsWith(location.origin))"))
            vedi("canale", False); vedi("canale_intera")
            pg.fill("[name=cerca]", parola); pg.click("summary:text('Filtri')"); pg.select_option("[name=ordine]", "visite"); pg.click("button:text('Mostra')"); pg.wait_for_selector("text=Togli i filtri")
            ok(f"{chi}: cerca", 0 < pg.locator(".lista .video li").count() <= 24); vedi("ricerca", False)
            pg.goto(bianco + "/?pagina=2"); ok(f"{chi}: seconda pagina", pg.locator(".lista .video li").count() == 24)
            pg.goto(bianco + "/playlist"); vedi("playlist_tutte", False); pg.goto(bianco + f"/playlist/{lista}"); vedi("playlist", False)
            pg.goto(bianco + f"/canale/{A}"); ok(f"{chi}: collegamento al progetto", pg.locator(".legame a").first.get_attribute("href") == "/v/privato"); vedi("video")
            nuovo = f"Titolo di prova {giro} {'dal telefono' if w < 500 else 'dal PC'}"
            prima, i = titolo(A), A
            if js:                                       # sessione finita mentre si scrive: il testo torna
                pg.fill("[name=titolo]", nuovo)
                ok(f"{chi}: conto dal vivo", pg.inner_text("[data-conto=titolo]") == f"{len(nuovo)} di 100 caratteri")
                pg.fill("[name=titolo]", "x" * 103); ok(f"{chi}: troppo lungo, si vede", "3 di troppo" in pg.inner_text(".conto.troppo")); pg.fill("[name=titolo]", nuovo)
                pg.fill("[name=descrizione]", "Prima riga nuova.\n" + pg.input_value("[name=descrizione]")); cx.clear_cookies(); pg.click("button:text('Vedi l')")
                ok(f"{chi}: sessione finita, si vede la porta", pg.locator("[name=codice]").count() == 1); entra(); pg.wait_for_selector("#bozze a")
                ok(f"{chi}: dentro, avvisa del testo", "Hai un testo non finito" in pg.inner_text("#bozze")); vedi("sessione_scaduta", False)
                pg.click("#bozze a"); pg.wait_for_selector(".bozza:not([hidden]) button"); ok(f"{chi}: testo rimesso", pg.input_value("[name=titolo]") == nuovo and pg.input_value("[name=descrizione]").startswith("Prima riga nuova.")); vedi("testo_rimesso", False)
                pg.fill("[name=tag]", pg.input_value("[name=tag]") + ", prova pagina")
                yt(t, modo="lento3"); pg.click("button:text('Vedi l')"); pg.wait_for_selector("text=Leggo i testi"); vedi("attesa", False); yt(t, modo="")
            else:
                pg.fill("[name=titolo]", nuovo); pg.click("button:text('Vedi l')")
            pg.wait_for_selector("text=Così cambia", timeout=30000)
            ok(f"{chi}: anteprima col prima e dopo", pg.locator("del").count() > 0 and nuovo in pg.inner_text(".cambio >> nth=0") and titolo(i) == prima); vedi("anteprima")
            if js and not giro:
                pg.click("text=No, torna a modificare"); ok(f"{chi}: torna col testo", pg.input_value("[name=titolo]") == nuovo and pg.locator(".bozza:not([hidden])").count() == 0)
                pg.click("button:text('Vedi l')"); pg.wait_for_selector("text=Così cambia", timeout=30000)
            if js:
                yt(t, modo="lento3")
            pg.click("button:text('Sì, cambia')")
            if js:
                pg.wait_for_selector("h1:text-matches('In fila|Sto cambiando')"); vedi("in_corso", False); yt(t, modo="")
            pg.wait_for_selector("h1:text('Fatto')", timeout=40000); vedi("fatto", False)
            ok(f"{chi}: cambiato su YouTube", titolo(A) == nuovo)
            pg.click("text=Torna al video"); ok(f"{chi}: la scheda ha il titolo nuovo, la bozza non c'e' piu'", pg.inner_text("h1") == nuovo and pg.locator(".bozza:not([hidden])").count() == 0); vedi("video_dopo")
            pg.click("button:text('Rimetti com') >> nth=0"); pg.wait_for_selector("text=Rimettere com", timeout=30000); vedi("rimetti", False)
            pg.click("button:text('Sì, rimetti')"); pg.wait_for_selector("h1:text('Fatto')", timeout=40000); ok(f"{chi}: rimesso com'era", titolo(A) == prima)
            if js:                                       # cambiato da un'altra parte mentre si scriveva
                y = yt(t); y["video"][B]["snippet"]["title"] = f"Cambiato in YouTube Studio {giro}"; yt(t, video=y["video"])
                pg.goto(bianco + f"/canale/{B}"); pg.fill("[name=titolo]", mio := f"Il titolo che stavo scrivendo, {giro + 1}"); pg.click("button:text('Vedi l')"); pg.wait_for_selector("text=non è riuscita", timeout=30000)
                ok(f"{chi}: conflitto, testo tenuto e testo di adesso", pg.input_value("[name=titolo]") == mio and "Cambiato in YouTube Studio" in pg.inner_text(".adesso_yt")); vedi("conflitto")
                pg.click("button:text('Vedi l')"); pg.wait_for_selector("text=Così cambia", timeout=30000); ok(f"{chi}: dopo il conflitto si riparte", "Cambiato in YouTube Studio" in pg.inner_text(".cambio"))
                yt(t, modo="muto"); pg.click("button:text('Sì, cambia')"); pg.wait_for_selector("h1:text('Non si sa')", timeout=40000); vedi("incerto", False); yt(t, modo=""); (t / "scritto").unlink(missing_ok=True)
                f = C / "elenco.json"; salvo = f.read_text("utf-8"); z = json.loads(salvo); q = next(x for x in z["video"] if x["id"] == B); q["lingua_audio"] = "zxx"; f.write_text(json.dumps(z), "utf-8")
                pg.goto(bianco + f"/canale/{B}"); pg.click("button:text('Butta')"); ok(f"{chi}: bozza buttata", pg.input_value("[name=titolo]") == q["titolo"]); pg.reload(); ok(f"{chi}: e non torna", pg.locator(".bozza:not([hidden])").count() == 0); vedi("senza_parole"); f.write_text(salvo, "utf-8")
                pg.goto(bianco + "/progetti"); vedi("progetti", False)
                pg.goto(bianco)
                yt(t, modo="lento3"); pg.click("button:text('Aggiorna il canale')"); pg.wait_for_selector("[data-attesa]"); vedi("aggiorna", False); pg.wait_for_selector("[data-attesa]", state="detached", timeout=30000); yt(t, modo="")
                ok(f"{chi}: riletto, la pagina si rifa' da sola", "Cambiato in YouTube Studio" in (C / "elenco.json").read_text("utf-8") or "Il titolo che stavo" in (C / "elenco.json").read_text("utf-8"))
                bozze_(pg, B, chi, giro, vedi)
            if js:                                       # un testo a meta', e si esce subito: nel browser non resta
                pg.goto(bianco + f"/canale/{B}"); pg.fill("[name=titolo]", "Da non lasciare in giro")
            pg.click("button:text('Esci')"); pg.wait_for_selector("[name=codice]"); js and ok(f"{chi}: «Esci» non lascia testi nel browser", pg.evaluate("Object.keys(localStorage).filter(k=>/^(bozza|foglio):/.test(k)).length") == 0); cx.close()
        br.close()
    op.kill()
    ok(f"console pulita {guai[:4]}", not guai)
    cp.esito()


# ------------------------------------------------------------------ dal PC
def fuori():
    casa = Path(os.environ.get("PANNELLO", QUI.parent / "pannello")).resolve()
    tmp, sigla = Path(tempfile.mkdtemp(prefix="pagina_canale")), f"pagina_canale_{os.getpid()}"
    chiuso = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:size=1g,mode=1777", "--user", "1000:1000", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
              "-v", f"{casa}:/pannello:ro", "-v", f"{QUI}:/tests:ro", "-v", f"{QUI.parent / 'app'}:/app:ro"]
    web_, studio = cp.PAGINA, cp.STUDIO

    def parte(nome, immagine, *altro):
        return subprocess.Popen(["docker", "run", "--rm", "--name", f"{sigla}_{nome}", *chiuso, *altro, "--entrypoint", "python", immagine, "/tests/collaudo_pagina_canale.py", nome],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ | {"MSYS_NO_PATHCONV": "1"})
    parti, pezzi, tot = os.environ.get("PARTI", "pagina operaio occhi").split(), {}, [0, 0]
    try:
        if "pagina" in parti:
            pezzi["pagina"] = parte("pagina", web_, "--network", "none")
        if "operaio" in parti:
            pezzi["operaio"] = parte("operaio", studio, "--network", "none")
        if "occhi" in parti:
            tmp.chmod(0o777)
            servo = parte("servi", web_, "--network", "none", "-v", f"{tmp}:/dati")
            for _ in range(100):
                if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", f"{sigla}_servi"], capture_output=True, text=True).stdout.strip() == "true":
                    break
                time.sleep(.2)
            mostra = ["-v", f"{Path(os.environ['FOTO']).resolve()}:/foto"] if os.environ.get("FOTO") else []
            pezzi["occhi"] = parte("occhi", studio, "--network", f"container:{sigla}_servi", "-v", f"{tmp}:/dati", *mostra)
        for nome, p in pezzi.items():
            try:
                o = p.communicate(timeout=600)[0]
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "rm", "-f", f"{sigla}_{nome}"], capture_output=True); o = p.communicate()[0]
            u = re.fullmatch(r"(\d+)/(\d+) verdi", o.strip().splitlines()[-1] if o.strip() else "")
            print(f"{nome}: {u[0] if u else 'NON FINITO'}", flush=True)
            if p.returncode or not u:
                print("\n".join(r for r in o.splitlines() if "SICUREZZA {" not in r)[-4000:])
            tot = [tot[0] + (int(u[1]) if u else 0), tot[1] + (int(u[2]) if u else 1)]
    finally:
        for x in ("pagina", "operaio", "occhi", "servi"):
            subprocess.run(["docker", "rm", "-f", f"{sigla}_{x}"], capture_output=True)
        if "occhi" in parti:
            print("\n".join(r for r in servo.communicate()[0].splitlines() if "SICUREZZA {" not in r)[-1500:])
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{tot[0]}/{tot[1]} verdi")
    sys.exit(tot[0] != tot[1])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"pagina": pagina, "operaio": operaio, "servi": servi, "occhi": occhi}.get(sys.argv[1] if len(sys.argv) > 1 else "", fuori)()
