"""Parte del collaudo: montaggio e doppiaggio. Le parti le lancia collaudo.py."""
import contextlib, io, subprocess, sys
from pathlib import Path
sys.path[:0] = ["/app", str(Path(__file__).parent)]
import progetto, studio
from attrezzi import PARTE, T, chiudi, colore, ff, info, ok, rifiuta, scrivi

# montaggio: misure sui fotogrammi e sull'audio
def chiari(f, t, area, sopra=200):      # pixel chiari in un riquadro x, y, larghezza, altezza
    x, y, w, h = area
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(f), "-frames:v", "1", "-vf", f"crop={w}:{h}:{x}:{y},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    return sum(c > sopra for c in b)
def livello(f, t, d=0.8):
    r = subprocess.run(["ffmpeg", "-ss", str(t), "-t", str(d), "-i", str(f), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(r.split("mean_volume: ")[1].split()[0])
def giallo(f, t):   # righe accese: quota di giallo nella colonna sinistra, sopra e sotto
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(f), "-frames:v", "1", "-vf", "crop=2:1080:900:0", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    y = [i for i in range(1080) if p[i * 6] > 200 and p[i * 6 + 1] > 200 and p[i * 6 + 2] < 90]
    return sum(y) / len(y) if y else 0

if PARTE == "scritte":          # scritte e sottotitoli bruciati
    b = scrivi("m"); ff("-f", "lavfi", "-i", "sine=440:d=4", b / "v.wav")
    lungo = "Mamma mamma, come comandiamo mamma quando mamma comanda la mamma e poi la mamma ancora"
    scrivi("m", scene=[{"tipo": "elenco", "titolo": "Titolo", "punti": ["punto abbastanza lungo da andare su due righe " + str(i) for i in range(4)], "audio": "v.wav", "voce": lungo}])
    studio.monta("m"); f = T / "u/m/video.mp4"
    ok("scritte visibili", chiari(f, 3, (80, 200, 870, 900)) > 3000)
    ok("sottotitoli bruciati", chiari(f, 3, (80, 1150, 870, 190)) > 2000)
    ok("niente sotto i pulsanti ne' in fondo", chiari(f, 3, (960, 300, 120, 1300)) + chiari(f, 3, (0, 1345, 1080, 575)) == 0)
    scrivi("m", scene=[{"tipo": "titolo", "titolo": "A", "audio": "v.wav", "voce": "Vai su https://www.indirizzomoltolungo.example/pagina/prova adesso"}]); studio.monta("m")
    ok("indirizzo lungo dentro lo schermo", max(chiari(f, t, (0, 1000, 60, 520)) + chiari(f, t, (970, 1000, 110, 520)) for t in (1, 2, 3)) == 0)
    scrivi("m", scene=[{"tipo": "elenco", "titolo": "T", "punti": ["x"] * 9, "secondi": 1}]); studio.monta("m"); ok("elenco: tutte le righe entrano", info(f)[1] > 1.8)

    # titolo del video: piccolo in alto, solo finche' la voce spiega
    su = lambda t=1, area=(80, 100, 870, 90): chiari(f, t, area, 150)
    voce_ = {"tipo": "titolo", "titolo": "Altro", "audio": "v.wav", "voce": "Due parole."}
    scrivi("m", titolo="Come usare la moka", scene=[voce_, {"tipo": "titolo", "titolo": "Muta", "secondi": 3}]); studio.monta("m"); ok(f"titolo del video mentre la voce spiega, non nella scena muta {su(), su(6)}", su() > 500 and su(6) == 0)
    scrivi("m", titolo="Come usare la moka", titolo_video=False, scene=[voce_]); studio.monta("m"); ok("titolo_video: false, non c'e'", su() == 0)
    scrivi("m", titolo="Come usare la moka", scene=[voce_ | {"titolo": "Come usare la moka!"}]); studio.monta("m"); ok("la scena dice gia' il titolo del video: non si ripete", su() == 0)
    (b / "s.css").write_text("body{}"); scrivi("m", titolo="Come usare la moka", stile="s.css", scene=[voce_]); studio.monta("m"); ok("progetto con lo stile suo: resta com'era", su() == 0)
    scrivi("m", titolo_video="si", scene=[voce_]); rifiuta("titolo_video strano", lambda: progetto.leggi("m"), "true oppure false")

if PARTE == "riprese":          # clip e immagini
    b, f = scrivi("m"), T / "u/m/video.mp4"
    ff("-f", "lavfi", "-i", "color=red:s=360x640:r=30:d=2", "-f", "lavfi", "-i", "sine=200:d=6", "-pix_fmt", "yuv420p", b / "c.mp4")
    scrivi("m", scene=[{"tipo": "clip", "file": "c.mp4", "da": 3, "a": 5}]); studio.monta("m"); q = colore(f, 1, 514, 900); ok(f"oltre l'ultimo fotogramma: tenuto {q}", q[0] > 200)
    ff("-f", "lavfi", "-i", "color=0x00ff00:s=360x640:r=30:d=2", "-f", "lavfi", "-i", "color=red:s=360x640:r=30:d=2", "-filter_complex", "concat", "-pix_fmt", "yuv420p", b / "v2.mp4")
    scrivi("m", scene=[{"tipo": "clip", "file": "v2.mp4", "velocita": 2}]); studio.monta("m"); ok("velocita' 2: meta' tempo", abs(info(f)[1] - 2) < 0.1)
    ff("-f", "lavfi", "-i", "color=white:s=360x640:r=30:d=1", "-vf", "format=gbrpf32le,zscale=tin=linear:pin=bt709:min=gbr:t=arib-std-b67:p=bt2020:m=bt2020nc:r=tv:npl=203,format=yuv420p10le",
       "-c:v", "libx265", "-x265-params", "log-level=error", "-color_trc", "arib-std-b67", "-color_primaries", "bt2020", "-colorspace", "bt2020nc", b / "h.mp4")
    scrivi("m", scene=[{"tipo": "clip", "file": "h.mp4"}]); studio.monta("m"); q = colore(f, 0.5, 514, 900); ok(f"HDR: bianco resta bianco {q}", min(q) >= 230 and max(q) - min(q) < 8)
    (b / "i.gif").write_bytes(b"GIF89a"); scrivi("m", scene=[{"tipo": "immagine", "file": "i.gif"}]); rifiuta("gif", lambda: progetto.leggi("m"), "png")
    # trasparenza: si vede il fondo, non il colore nascosto; «copri» resta nero pieno
    ff("-f", "lavfi", "-i", "color=red:s=800x400,format=rgba,geq=r=255:g=0:b=0:a='if(lt(X,400),0,255)'", "-frames:v", 1, b / "t.png"); ff("-i", b / "t.png", "-vf", "split[a][c];[a]palettegen=reserve_transparent=1[p];[c][p]paletteuse", b / "t8.png")
    for x in ("t.png", "t8.png"):
        scrivi("m", formato="lungo", scene=[{"tipo": "immagine", "file": x, "secondi": 0.5, "copri": [[0, 0, 1, 0.2]]}]); studio.monta("m")
        q, w, z, k = colore(f, 0, 30, 1000), colore(f, 0, 400, 480), colore(f, 0, 1500, 480), colore(f, 0, 400, 110)
        ok(f"{x} trasparente {q} {w} {z} {k}", max(abs(i - j) for i, j in zip(q, w)) < 8 and z[0] > 240 and z[1] < 20 and max(k) < 8)
    # bianco con nero nascosto su fondo bianco: il bordo non deve scurirsi
    A = {"rgba.png": "rgba", "grigio.png": "ya8", "senza.webp": "bgra"}; (b / "b.css").write_text("body{background:#fff !important}")
    for x, p in A.items():
        ff("-f", "lavfi", "-i", "color=white:s=400x200,format=rgba,geq=r='255*gte(X,200)':g='255*gte(X,200)':b='255*gte(X,200)':a='255*gte(X,200)'", "-pix_fmt", p, *(["-lossless", 1] if p == "bgra" else []), "-frames:v", 1, b / x)
    scrivi("m", formato="lungo", stile="b.css", scene=[{"tipo": "immagine", "file": x, "secondi": 1} for x in A]); studio.monta("m")
    for i, x in enumerate(A):
        q = min(min(colore(f, i + 0.5, c, 480)) for c in range(930, 990, 4)); ok(f"{x}: niente alone sul bordo {q}", q > 245)

if PARTE == "copertina":          # copertina, musica, voci di testa
    b, f = scrivi("m"), T / "u/m/video.mp4"; ff("-f", "lavfi", "-i", "sine=440:d=4", b / "v.wav")
    ff("-f", "lavfi", "-i", "color=0x00ff00:s=1920x1080", "-frames:v", 1, b / "cop.png")
    scrivi("m", formato="lungo", miniatura={"file": "cop.png"}, musica="v.wav", scene=[{"tipo": "titolo", "titolo": "A", "secondi": 5, "capitolo": f"C{i}"} for i in range(3)])
    q = io.StringIO()
    with contextlib.redirect_stdout(q): studio.monta("m")
    s, _ = info(T / "u/m/miniatura.jpg"); ok("copertina nostra", (s["video"]["width"], s["video"]["height"]) == (1280, 720) and colore(T / "u/m/miniatura.jpg", 0, 600, 300)[1] > 200)
    ok("sola musica: si sente", livello(f, 2) > -40); ok("capitoli da 5 s: non messi", "capitoli non messi" in q.getvalue() and "0:05" not in (T / "u/m/scheda.json").read_text())
    for k, v in {"lingua": "italiano", "categoria": "scienza", "tag": ["<b>"]}.items():
        scrivi("m", **{k: v}); rifiuta(f"{k} {v}", lambda: progetto.leggi("m"), k)
    scrivi("m", categoria=28, lingua="pt-BR"); ok("categoria numero", bool(progetto.leggi("m")))

if PARTE in ("stile", "fondo", "quando"):          # stile del progetto, figura, movimento, riga accesa
    b = scrivi("mv"); ff("-f", "lavfi", "-i", "color=0x00ff00:s=400x400", "-frames:v", 1, b / "fig.png")
    (b / "s.css").write_text("body{background:rgb(calc(var(--t,0)*120) 0 200)}li{background:rgb(255 255 0/var(--ora,0))}")
    MV = {"formato": "lungo", "stile": "s.css", "movimento": True, "miniatura": {"file": "fig.png"}, "scene": [
        {"tipo": "titolo", "titolo": "A", "secondi": 2}, {"tipo": "elenco", "titolo": "B", "punti": ["x", "y"], "voce": "Prima cosa da dire qui. Seconda cosa da dire qui.", "quando": ["Prima", "Seconda"], "figura": "fig.png"}]}
    f2 = T / "u/mv/video.mp4"

if PARTE == "stile":          # tutto insieme
    scrivi("mv", **MV); studio.monta("mv", muto=True)
    q, w = colore(f2, 0.25, 20, 20), colore(f2, 1.75, 20, 20); ok(f"stile e movimento {q} {w}", q[2] > 150 and w[0] > q[0] + 100)
    q = colore(f2, 4, 1440, 540); ok(f"figura a destra {q}", q[1] > 200 and q[0] < 60)
    q, w = giallo(f2, 3), giallo(f2, 4.8); ok(f"riga accesa scende {q} {w}", 0 < q < w)
    for k, v in {"stile": {"stile": "fig.png"}, "movimento": {"movimento": 1}, "quando": {"scene": [MV["scene"][1] | {"quando": ["Seconda", "Prima"]}]}, "una per punto": {"scene": [MV["scene"][1] | {"quando": ["Prima"]}]}, "solo nel formato lungo": {"formato": "short"}}.items():
        scrivi("mv", **(MV | v)); rifiuta(f"rifiuto {k}", lambda: progetto.leggi("mv"), k)
    scrivi("mv", **(MV | {"stile": "../altro.css"})); rifiuta("stile fuori cartella", lambda: progetto.leggi("mv"), "fuori")

if PARTE == "fondo":          # sotto una clip si muove anche il fondo
    scrivi("mv", **(MV | {"scene": [{"tipo": "immagine", "file": "fig.png", "secondi": 2}]})); studio.monta("mv"); q, w = colore(f2, 0.25, 20, 20), colore(f2, 1.75, 20, 20)
    ok(f"fondo mosso {q} {w}", w[0] > q[0] + 100); q = colore(f2, 1.75, 960, 480); ok(f"immagine sopra il fondo {q}", q[1] > 200 and q[0] < 60)

if PARTE == "quando":          # senza movimento
    scrivi("mv", **(MV | {"movimento": False, "scene": MV["scene"][1:]})); studio.monta("mv", muto=True)
    q, w = giallo(f2, 1), giallo(f2, 2.8); ok(f"«quando» anche senza movimento {q} {w}", 0 < q < w)

if PARTE == "doppiaggio":          # audio del video piu' corto, voce registrata, capitoli
    b = scrivi("dop2"); ff("-f", "lavfi", "-i", "sine=440:d=2", b / "v.wav")
    ff("-f", "lavfi", "-i", "color=0x00ff00:s=360x640:r=30:d=15", "-f", "lavfi", "-i", "color=red:s=360x640:r=30:d=15", "-f", "lavfi", "-i", "sine=200:d=4", "-filter_complex", "[0][1]concat[v]", "-map", "[v]", "-map", "2:a", "-pix_fmt", "yuv420p", b / "o.mp4")
    base2 = {"sopra": "o.mp4", "fermo": 20, "scene": [{"tipo": "battuta", "da": t, "voce": "Una.\n\nDue.", "audio": "v.wav", "capitolo": f"C{t}"} for t in (0, 10, 20)]}
    scrivi("dop2", **base2); studio.monta("dop2"); f = T / "u/dop2/video.mp4"
    ok(f"voce anche dopo la fine dell'audio originale {livello(f, 20.5)}", livello(f, 20.5) > -30 and abs(float(info(f)[0]["audio"]["duration"]) - 30) < 0.1)
    ok("capitoli nel doppiaggio", "0:10 C10" in (T / "u/dop2/scheda.json").read_text()); ok("srt pulito", "\n\n\n" not in (T / "u/dop2/sottotitoli.srt").read_text() and (T / "u/dop2/sottotitoli.srt").read_text().count("-->") == 6)
    ok("fermo giusto", colore(T / "u/dop2/miniatura.jpg", 0, 100, 100)[0] > 200)
    scrivi("dop2", **base2 | {"musica": "v.wav"}); rifiuta("musica col doppiaggio", lambda: progetto.leggi("dop2"), "musica")
    scrivi("dop2", **base2 | {"formato": "lungo"}); rifiuta("verso sbagliato", lambda: progetto.leggi("dop2"), "verticale")
    s, _ = info(T / "u/dop2/miniatura.jpg"); ok("miniatura leggera: misura piena, come prima", (s["video"]["width"], s["video"]["height"]) == (360, 640))
    # accelerata fino a 1,15, oltre si rifiuta
    def due(t): scrivi("dop2", **base2 | {"scene": [{"tipo": "battuta", "da": x, "voce": "Una.", "audio": "v.wav"} for x in (1, t)]}); studio.monta("dop2")
    due(3); q = (T / "u/dop2/sottotitoli.srt").read_text().split(" --> ")[1][:12]; ok(f"frase stretta: accelerata nel suo posto {q}", "00:00:02,800" <= q <= "00:00:02,900")
    rifiuta("frase del 38% piu' lunga", lambda: due(2.6), "troppo lunghe")
    # telefono in verticale: 1920x1080 e rotazione nei metadati
    V = {"scene": [{"tipo": "battuta", "da": 0, "voce": "Una.", "audio": "v.wav"}]}
    ff("-f", "lavfi", "-i", "testsrc=s=640x360:r=30:d=3", "-pix_fmt", "yuv420p", b / "p.mp4")
    for g, giusto, no in ((90, "short", "lungo"), (-90, "short", "lungo"), (180, "lungo", "short")):
        ff("-display_rotation", g, "-i", b / "p.mp4", "-c", "copy", b / "g.mp4")
        scrivi("dop2", **V | {"sopra": "g.mp4", "formato": no}); rifiuta(f"girato {g}: {no} no", lambda: progetto.leggi("dop2"), "verticale")
        scrivi("dop2", **V | {"sopra": "g.mp4", "formato": giusto})
        try: ok(f"girato {g}: {giusto}", bool(progetto.leggi("dop2")))
        except progetto.Errore as e: ok(f"girato {g}: {giusto}: {e}", False)
    # miniatura presa da un 4K ricco: sotto i 2 MB di YouTube
    ff("-f", "lavfi", "-i", "testsrc2=s=3840x2160:r=5:d=3,noise=alls=40:allf=t", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-crf", 12, b / "k.mp4")
    scrivi("dop2", **V | {"sopra": "k.mp4", "formato": "lungo"}); studio.monta("dop2"); s, _ = info(T / "u/dop2/miniatura.jpg"); q = (T / "u/dop2/miniatura.jpg").stat().st_size
    ok(f"miniatura dal 4K: {q} byte", q < 2_000_000 and (s["video"]["width"], s["video"]["height"]) == (1280, 720))

chiudi()
