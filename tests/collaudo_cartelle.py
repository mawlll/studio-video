"""Collaudo di app/cartelle.py su cartelle finte, nel container: nessuna rete, nessuna cartella vera.
  docker compose run --rm --entrypoint python studio ../tests/collaudo_cartelle.py"""
import json, os, subprocess, sys, tempfile, time, unicodedata
from pathlib import Path

QUI = Path(__file__).resolve().parent.parent
T = Path(tempfile.mkdtemp()).resolve()
ko = n = 0


def ok(cosa, v, extra=""):
    global ko, n
    n += 1
    if not v:
        ko += 1
        print("ROSSO", cosa, ascii(extra)[:400])


def lettura():
    sys.path.insert(0, str(QUI / "app") if (QUI / "app").is_dir() else "/app")
    import cartelle, progetto
    from progetto import Errore
    R = T / "cartelle"
    cartelle.RADICE, progetto.PROGETTI, cartelle.LIBERI = R, T / "p", 0

    def no(cosa, f, parte=""):
        try:
            x = f()
        except Errore as e:
            ok(f"{cosa}: {e}", parte in str(e), e)
        except Exception as e:
            ok(f"{cosa}: {type(e).__name__}", False, e)
        else:
            ok(cosa, False, x)
    ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)
    nomi = lambda r: [x["percorso"].split("/", 1)[-1] for x in r["voci"]]
    ok("nome maiuscolo come lo da' avvia", cartelle.CARTELLA.fullmatch("Vacanze_2026") and not cartelle.CARTELLA.fullmatch("a" * 41))
    ok("nessuna cartella scelta", cartelle.elenco()["voci"] == [])
    m = R / "musica"
    (m / "Sotto cartella/ancora").mkdir(parents=True); (T / "p/prova").mkdir(parents=True); (T / "fuori").mkdir()
    ff("-f", "lavfi", "-i", "sine=d=1", m / "tono.mp3"); mp3 = (m / "tono.mp3").read_bytes()
    ff("-f", "lavfi", "-i", "testsrc=d=1:s=64x64", "-pix_fmt", "yuv420p", T / "fuori/v.mp4"); mp4 = (T / "fuori/v.mp4").read_bytes()
    ff("-f", "lavfi", "-i", "testsrc=d=1:s=64x64", "-frames:v", "1", m / "Foto.PNG"); png = (m / "Foto.PNG").read_bytes()
    nfd, nfc = "Perche\u0301 no\u0300.mp3", "Città è già.mp4"
    (m / "Sotto cartella" / nfd).write_bytes(mp3); (m / nfc).write_bytes(mp4)
    (m / "Sotto cartella/ancora/日本 \U0001F3B5 $x'\"&.mp3").write_bytes(mp3)
    for x in ("nota.txt", "chiave.pem", "programma.exe", "pagina.svg", ".nascosto.mp3", "._tono.mp3", "senza"):
        (m / x).write_bytes(mp3)

    # --- elenco
    ok("scelte", cartelle.elenco()["voci"][0]["percorso"] == "musica")
    r = cartelle.elenco("musica")
    ok("solo cartelle e file multimediali, cartelle prima", nomi(r) == ["Sotto cartella", nfc, "Foto.PNG", "tono.mp3"], r)
    ok("generi", [x["genere"] for x in r["voci"]] == ["cartella", "video", "foto", "audio"])
    ok("percorso restituito = percorso accettato", cartelle.elenco("musica/Sotto cartella")["totale"] == 2)
    (m / "a\nb.mp3").write_bytes(mp3); (m / "x\x1b[31m.mp3").write_bytes(mp3); (m / "gira\u202e3pm.mp3").write_bytes(mp3)
    with open(os.fsencode(m) + b"/rotto\xff.mp3", "wb") as f:
        f.write(mp3)
    r = cartelle.elenco("musica")
    ok("nomi impossibili: saltati e contati", r["saltati"] == 3 and not any("\n" in x or "\x1b" in x for x in nomi(r)), r)
    ok("segno che gira il testo: tolto da quello che si legge", any(x["nome"] == "gira 3pm.mp3" for x in r["voci"]), r)
    ok("si scrive in JSON", json.dumps(r, ensure_ascii=False).encode())
    for x in list(m.iterdir()):
        if any(c in str(x) for c in "\n\x1b\u202e\udcff"):
            x.unlink()

    # --- uscire dalla cartella
    (T / "fuori/segreto.mp4").write_bytes(mp4)
    (m / "porta").symlink_to(T / "fuori"); (m / "porta.mp4").symlink_to(T / "fuori/segreto.mp4"); (m / "su").symlink_to("..")
    os.mkfifo(m / "tubo.mp3")
    r = cartelle.elenco("musica")
    ok("collegamenti e tubi: mai in elenco", not {"porta", "porta.mp4", "su", "tubo.mp3"} & set(nomi(r)), r)
    for x in ("..", "../musica", "musica/..", "musica/../musica", "/musica", "/etc", "musica//tono.mp3", "musica/./tono.mp3", "", "Mu.sica", "-musica", "musica/a\0b", "musica/a\nb",
              "musica/" + "x" * 300, "musica/\udcff.mp3", None, 7, "musica" + "/x" * 5000):
        no(f"copia {ascii(x)[:40]}", lambda: cartelle.copia("prova", [x]), "")
    for x in ("..", "musica/..", "musica/porta", "musica/porta/v.mp4", "musica/su/musica", "assente", "musica/non ci sono", "musica/tono.mp3"):
        no(f"elenco {x}", lambda: cartelle.elenco(x))
    for x in ("musica/porta.mp4", "musica/porta/segreto.mp4", "musica/su/musica/tono.mp3", "musica/tubo.mp3", "musica/nota.txt", "musica/chiave.pem", "musica", "musica/Sotto cartella"):
        t = time.monotonic(); r = cartelle.copia("prova", [x])
        ok(f"non copia {x}", not r["copiati"] and len(r["errori"]) == 1 and time.monotonic() - t < 3, r)
    ok("progetto ancora vuoto", [x.name for x in (T / "p/prova").iterdir()] == [".copia.blocco"])

    # --- cerca
    ok("cerca senza accenti ne' maiuscole", nomi(cartelle.cerca("PERCHE no")) == ["Sotto cartella/" + nfd], cartelle.cerca("PERCHE no"))
    ok("cerca con accento unito trova quello staccato", cartelle.cerca("perché")["totale"] == 1)
    ok("cerca in una cartella", cartelle.cerca("mp3", "musica/Sotto cartella")["totale"] == 2)
    ok("cerca: niente collegamenti", cartelle.cerca("segreto")["totale"] == 0)
    for x in ("", "   ", None, "a" * 201):
        no(f"cerca {ascii(x)[:9]}", lambda: cartelle.cerca(x))

    # --- copia
    r = cartelle.copia("prova", ["musica/tono.mp3", "musica/Sotto cartella/" + nfd, "musica/" + nfc, "musica/Foto.PNG", "musica/Sotto cartella/ancora/日本 \U0001F3B5 $x'\"&.mp3"])
    ok("copia cinque", [x["file"] for x in r["copiati"]] == ["tono.mp3", "perche_no.mp3", "citta_e_gia.mp4", "foto.png", "x.mp3"] and not r["errori"], r)
    ok("byte uguali", (T / "p/prova/citta_e_gia.mp4").read_bytes() == mp4)
    ok("originali intatti", (m / "tono.mp3").read_bytes() == mp3)
    ok("chiesto in NFC, sul disco NFD", cartelle.copia("prova", ["musica/Sotto cartella/" + unicodedata.normalize("NFC", nfd)])["copiati"][0]["nuovo"] is False)
    ok("chiesto in NFD, sul disco NFC", cartelle.copia("prova", ["musica/" + unicodedata.normalize("NFD", nfc)])["copiati"][0]["nuovo"] is False)
    (m / "Sotto cartella/tono.mp3").write_bytes(mp3 + b"\0" * 10)
    r = cartelle.copia("prova", ["musica/Sotto cartella/tono.mp3"])
    ok("stesso nome, altro contenuto: tono_2, il primo resta", r["copiati"][0]["file"] == "tono_2.mp3" and (T / "p/prova/tono.mp3").read_bytes() == mp3, r)
    (T / "p/prova/foto_2.png").symlink_to(T / "fuori/bersaglio"); (m / "Sotto cartella/foto.png").write_bytes(png + b"1")
    r = cartelle.copia("prova", ["musica/Sotto cartella/foto.png"])
    ok("mai attraverso un collegamento nel progetto", r["copiati"][0]["file"] == "foto_3.png" and not (T / "fuori/bersaglio").exists(), r)
    (m / "elenco.mp4").write_text(f"#EXTM3U\n#EXTINF:1,\n{T}/fuori/v.mp4\n#EXT-X-ENDLIST\n"); (m / "concat.mp4").write_text(f"ffconcat version 1.0\nfile {T}/fuori/v.mp4\n")
    (m / "finta.jpg").write_text("ciao ciao ciao"); (m / "vuoto.mp3").touch(); (m / "solo_audio.mp4").write_bytes(mp3); (m / "chiaro.mp3").write_text("password=1234\n" * 99)
    r = cartelle.copia("prova", ["musica/" + x for x in ("elenco.mp4", "concat.mp4", "finta.jpg", "vuoto.mp3", "solo_audio.mp4", "chiaro.mp3", "tono.mp3")])
    ok("contenuto falso: rifiutato, gli altri vanno", len(r["errori"]) == 6 and len(r["copiati"]) == 1, r)
    (m / "chiuso.mp3").write_bytes(mp3); (m / "chiuso.mp3").chmod(0); (m / "chiusa").mkdir(); (m / "chiusa").chmod(0)
    r = cartelle.copia("prova", ["musica/chiuso.mp3"])
    ok("file illeggibile: detto", "non lascia leggere" in str(r["errori"]), r)
    no("cartella illeggibile", lambda: cartelle.elenco("musica/chiusa"), "non lascia leggere")
    ok("cerca non si ferma su una cartella chiusa", cartelle.cerca("tono")["totale"] == 2 and cartelle.cerca("tono")["saltati"] >= 1)
    no("progetto assente", lambda: cartelle.copia("nessuno", ["musica/tono.mp3"]), "mancante")
    for x in ("../p", "a/b", "", "Prova"):
        no(f"progetto {x!r}", lambda: cartelle.copia(x, ["musica/tono.mp3"]))
    (T / "p/legato").symlink_to(T / "fuori")
    no("progetto che e' un collegamento", lambda: cartelle.copia("legato", ["musica/tono.mp3"]))
    for x in ([], ["musica/tono.mp3"] * 51, "musica/tono.mp3", None):
        no("quanti file", lambda: cartelle.copia("prova", x))

    # --- tetti
    def tetto(nome, v, f):
        prima = getattr(cartelle, nome); setattr(cartelle, nome, v)
        try:
            return f()
        finally:
            setattr(cartelle, nome, prima)
    una = lambda: cartelle.copia("prova", ["musica/Sotto cartella/ancora/nuovo.mp3"])
    (m / "Sotto cartella/ancora/nuovo.mp3").write_bytes(mp3)
    ok("tetto byte del file", "troppo grande" in str(tetto("FILE_MAX", 100, una)["errori"]))
    ok("tetto byte del progetto", "supererebbe" in str(tetto("PROGETTO_MAX", 100, una)["errori"]))
    ok("disco quasi pieno", "quasi pieno" in str(tetto("LIBERI", 1 << 60, una)["errori"]))
    ok("tetto voci", tetto("VOCI", 3, lambda: cartelle.elenco("musica"))["troncato"] and tetto("VOCI", 3, lambda: cartelle.cerca("mp3"))["troncato"])
    ok("tetto tempo", tetto("SECONDI", -1, lambda: cartelle.cerca("mp3"))["troncato"])
    ok("pagine", tetto("PAGINA", 2, lambda: len(cartelle.elenco("musica", 2)["voci"])) == 2)
    f = m
    for i in range(12):
        f = f / f"d{i}"
    f.mkdir(parents=True); (f / "fondo.mp3").write_bytes(mp3)
    r = cartelle.cerca("fondo"); ok("tetto profondita', e lo dice", r["totale"] == 0 and r["troncato"], r)
    no("percorso troppo profondo", lambda: cartelle.elenco("musica/" + "/".join(f"d{i}" for i in range(12))), "profondita")

    def cresce(quanti):
        with open(m / "Sotto cartella/ancora/nuovo.mp3", "ab") as x:
            x.write(b"\0" * 5)
    r = cartelle.copia("prova", ["musica/Sotto cartella/ancora/nuovo.mp3"], cresce)
    ok("cambiato durante la copia", "cambiato" in str(r["errori"]), r)
    ok("nessun resto", not list((T / "p/prova").glob(".copia-*")))
    (T / "p/prova/.copia-abc.part").touch(); una()
    ok("resti di una copia uccisa: tolti", not list((T / "p/prova").glob(".copia-*")))

    # --- da riga di comando
    def cli(*a, dentro=None):
        r = subprocess.run([sys.executable, cartelle.__file__, *a], input=dentro, capture_output=True, text=True, env=os.environ | {"CARTELLE": str(R), "PYTHONDONTWRITEBYTECODE": "1"})
        return r.returncode, r.stdout, r.stderr
    c, o, e = cli("--json", "--dentro", dentro=json.dumps(["elenco", "musica/Sotto cartella"]))
    ok("stdin e JSON", c == 0 and json.loads(o)["ok"] and json.loads(o)["voci"], o + e)
    c, o, e = cli("--json", "elenco", "musica/../..")
    ok("errore in JSON", c == 1 and json.loads(o) == {"ok": False, "errore": "percorso non valido"}, o + e)
    c, o, e = cli("elenco", "musica")
    ok("leggibile", c == 0 and "tono.mp3" in o and "Traceback" not in e, o + e)
    c, o, e = cli("--json", "copia", "assente", "musica/tono.mp3")
    ok("copia senza progetto", c == 1 and "mancante" in json.loads(o)["errore"], o + e)
    (m / "chiusa").chmod(0o700)
    m.rename(R / "via"); (R / "via").rename(T / "staccata")
    no("cartella sparita (disco staccato)", lambda: cartelle.elenco("musica"), "disco staccato")
    ok("copia con disco staccato", "staccato" in str(cartelle.copia("prova", ["musica/tono.mp3"])["errori"]))


lettura()
print(f"{n - ko}/{n} verdi")
sys.exit(ko > 0)
