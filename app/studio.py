"""studio nuovo|controlla|monta <progetto> [--muto]"""
import argparse, base64, json, os, math, re, subprocess, sys, tempfile, threading, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sfondi, tinte, voce
from sfondi import ATTESA, scatta
from progetto import FORMATI, LIBRERIA, USCITE, Errore, brano, cartella, durata, durata_video, interno, leggi, sonda

FPS, HZ = 30, voce.HZ
CAMP = HZ // FPS
COLORE = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
DA_JPG = "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p"
# riquadro per clip e immagini: x, y, larghezza, altezza
RIQ = {"short": (80, 360, 870, 1080), "lungo": (120, 50, 1680, 870)}
RIQ_SUB = {"short": (80, 360, 870, 760), "lungo": (120, 150, 1680, 760)}      # sotto passano i sottotitoli
SUB_SHORT = 590                         # fondo dei sottotitoli a 1330 su 1920: sul telefono da 1440 in giu' YouTube mette nome del canale, titolo e bottoni
RIGA = {"short": 30, "lungo": 70}       # due righe al massimo
LARGA = {"short": 18, "lungo": 60}      # parola piu' lunga che entra in una riga
LOGO = (955, 850, 84, 0.85)             # x, y, lato e opacita' su 1080x1920: a destra di testi e riprese, sopra i bottoni di YouTube


def ff(*a, **k):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], capture_output=True, **k)
    if r.returncode:
        raise Errore("ffmpeg: " + r.stderr.decode(errors="replace")[-600:])


def orario(t, sep=","):
    ms = round(t * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}{sep}{ms%1000:03}"


def spezza(testo, massimo):
    righe, r = [], ""
    for p in testo.split():
        if r and len(r) + 1 + len(p) > massimo:
            righe.append(r); r = p
        else:
            r = f"{r} {p}".strip()
        if re.search(r"[.!?]$", r):
            righe.append(r); r = ""
    return righe + ([r] if r else [])


def scena_animata(pagina, n, uscita, fine):
    """Fotografa solo fino a «fine» secondi, poi ripete l'ultimo fotogramma."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                          "-i", "-", "-vf", DA_JPG, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                          *COLORE, str(uscita)], stdin=subprocess.PIPE)
    foto = None
    try:
        for k in range(n):
            if foto is None or k / FPS <= fine + 1 / FPS:
                pagina.evaluate("t=>disegna(t)", k / FPS)
                foto = scatta(pagina, type="jpeg", quality=95)
            p.stdin.write(foto)
        p.stdin.close()
    except BrokenPipeError:
        p.wait()
        raise Errore("ffmpeg fermo durante una scena")
    except BaseException:
        p.kill(); p.wait()
        raise
    if p.wait():
        raise Errore("ffmpeg fermo durante una scena")


def scrivi_srt(p, srt):
    # < > sono comandi di stile per chi legge l'SRT
    p.write_text("".join(f"{k}\n{orario(a)} --> {orario(b)}\n{r.translate({60: 0x2039, 62: 0x203a})}\n\n"
                         for k, (a, b, r) in enumerate(srt, 1)), "utf-8")


def scrivi_ass(p, srt, formato):
    W, H = FORMATI[formato]
    mis, marg = (73, SUB_SHORT) if formato == "short" else (56, 40)

    def parola(m):       # indirizzi: a capo dopo / . - oppure dove capita, se no escono dallo schermo
        x, pezzi = m[0], []
        while len(x) > LARGA[formato]:
            q = max(x.rfind(c, 1, LARGA[formato]) for c in "/.-_?&=")
            q = q + 1 if q > 5 else LARGA[formato]
            pezzi.append(x[:q]); x = x[q:]
        return "\n".join(pezzi + [x])

    def pulito(r):
        r = re.sub(r"\S+", parola, r)
        return r.replace("\\", "\\\u2060").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")

    def t(x):
        c = round(x * 100)
        return f"{c // 360000}:{c // 6000 % 60:02}:{c // 100 % 60:02}.{c % 100:02}"
    p.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: S,Inter,{mis},&H00FFFFFF,&H00000000,&H00000000,1,1,6,0,2,{80 if formato == "short" else 60},{130 if formato == "short" else 60},{marg}

[Events]
Format: Layer, Start, End, Style, Text
""" + "".join(f"Dialogue: 0,{t(a)},{t(b)},S,{pulito(r)}\n" for a, b, r in srt), "utf-8")


def consegna(tmp, out, d, desc, sec, muto, vuote=None, sintetico=False):
    """Uscite tutte nuove o tutte vecchie: scheda.json via per prima e rimessa per ultima (senza, non si carica)."""
    if (out / "caricamento_in_corso").exists():
        raise Errore("caricamento su YouTube in corso o rimasto a meta' (caricamento_in_corso): non si rimonta adesso")
    (out / "scheda.json").unlink(missing_ok=True)
    for n in ("video.mp4", "miniatura.jpg", "sottotitoli.srt"):
        Path(tmp, n).replace(out / n)
    scheda(out, d, desc, sec, muto, vuote, sintetico)
    if (out / "caricato.json").exists():
        print("ATTENZIONE: su YouTube c'e' ancora la versione di prima")


def apri(pw, d, base):
    """Browser con la pagina delle scene e lo stile del progetto."""
    W, H = FORMATI[d["formato"]]
    br = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
    pg = br.new_page(viewport={"width": W, "height": H})
    pg.goto("file:///app/scena.html", timeout=ATTESA)
    if d.get("stile"):
        pg.add_style_tag(content=interno(base, d["stile"]).read_text("utf-8"))
    return br, pg


def in_movimento(d, base, lavori, fatta=lambda uscita: None):
    """Scene disegnate fotogramma per fotogramma: piu' browser insieme, ognuno col suo mucchio."""
    from playwright.sync_api import sync_playwright
    mucchi = [[] for _ in range(max(1, min(8, (os.process_cpu_count() or 2) // 2, len(lavori))))]
    for x in sorted(lavori, key=lambda x: -x[1]):
        min(mucchi, key=lambda m: sum(y[1] for y in m)).append(x)

    def fai(mucchio):
        with sync_playwright() as pw:
            br, pg = apri(pw, d, base)
            for dati, n, uscita in mucchio:
                pg.evaluate("d=>prepara(d)", dati)
                scena_animata(pg, n, uscita, n / FPS)
                fatta(uscita)
            br.close()
    with ThreadPoolExecutor(len(mucchi)) as ex:
        list(ex.map(fai, mucchi))


def scena_file(fondo, s, base, formato, n, uscita, brucia):
    """Ripresa o immagine sopra il fondo: una foto (png) o un video lungo come la scena."""
    W, H = FORMATI[formato]
    x, y, w, h = (RIQ_SUB if brucia else RIQ)[formato]
    f = interno(base, s["file"])
    sec = n / FPS
    coperte = "".join(f"drawbox=x=iw*{a}:y=ih*{b}:w=iw*{c}:h=ih*{d}:color=black:t=fill:replace=1," for a, b, c, d in s.get("copri", []))
    dopo = ""
    if s["tipo"] == "immagine":
        ent, taglio = ["-f", "image2", "-pattern_type", "none", "-loop", "1", "-framerate", FPS, "-t", sec, "-i", f], f"fps={FPS},"
        if (sonda(f, ["-show_entries", "stream=pix_fmt"]).get("streams") or [{}])[0].get("pix_fmt", "").startswith(("pal8", "rgba", "argb", "bgra", "ya", "yuva")):
            # rgba: dalla tavolozza la conversione diretta perde la trasparenza. Colore moltiplicato per la
            # trasparenza prima di ridurre e diviso dopo: se no quello nascosto (nero) fa un alone sul bordo
            coperte, dopo = f"format=rgba,{coperte}format=gbrap,premultiply=inplace=1,", "unpremultiply=inplace=1,"
    else:
        ent = ["-i", f]
        # prima fps fissi da 0 (le riprese dello schermo hanno buchi), poi il taglio: mai un fotogramma oltre «a»
        fine = f":end={float(s['a'])}" if s.get("a") is not None else ""
        taglio = (f"fps={FPS}:start_time=0,tpad=stop_mode=clone:stop=-1,trim=start={float(s.get('da', 0))}{fine},"
                  f"setpts=(PTS-STARTPTS)/{float(s.get('velocita', 1))},fps={FPS},")
        tr = (sonda(f, ["-select_streams", "v:0", "-show_entries", "stream=color_transfer"]).get("streams") or [{}])[0].get("color_transfer")
        if tr in ("arib-std-b67", "smpte2084"):   # HDR del telefono
            taglio += ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.7:desat=0,"
                       "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")
    grafo = (f"[1:v]{coperte}{taglio}scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,{dopo}"
             f"setsar=1,tpad=stop_mode=clone:stop=-1,scale=out_color_matrix=bt709:out_range=tv,format={'yuva420p' if s['tipo'] == 'immagine' else 'yuv420p'}[c];"
             f"[0:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[f];[f][c]overlay=x={x}+({w}-w)/2:y={y}+({h}-h)/2:shortest=0,format=yuv420p[v]")
    ff(*(["-loop", "1", "-framerate", FPS] if fondo.endswith(".png") else []), "-i", fondo, *ent, "-filter_complex", grafo, "-map", "[v]",
       "-frames:v", n, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", *COLORE, uscita)


def tempi_righe(testo, formato, da, dura):
    righe = spezza(testo, RIGA[formato])
    car, t, srt = sum(map(len, righe)), da, []
    for r in righe:
        q = dura * len(r) / car
        srt.append((t, t + q, r)); t += q
    return srt


def coi_capitoli(d, capitoli, tot, avvisi):
    """YouTube: almeno 3 capitoli, il primo a 0:00, ognuno di 10 s o piu'."""
    desc = (d.get("descrizione") or "").strip()
    tempi = [int(t) for t, _ in capitoli] + [tot]
    if capitoli:
        if len(capitoli) >= 3 and tempi[0] == 0 and all(b - a >= 10 for a, b in zip(tempi, tempi[1:])):
            desc += "\n\n" + "\n".join(f"{t//60}:{t%60:02} {c}" if t < 3600 else f"{t//3600}:{t//60%60:02}:{t%60:02} {c}"
                                      for t, (_, c) in zip(tempi, capitoli))
        else:
            avvisi.append("capitoli non messi: ne servono 3, il primo a 0:00, da 10 s l'uno")
    if len(desc.encode()) > 5000 or re.search("[<>]", desc):
        raise Errore("descrizione coi capitoli: oltre 5000 byte, oppure < >")
    return desc


def copertina(d, tmp, *ent, intera=False):
    """Riempie il riquadro, il resto si taglia. YouTube: 2 MB al massimo. `intera`: prima prova a misura piena, senza tagli."""
    w, h = (1080, 1920) if d["formato"] == "short" else (1280, 720)
    riempi = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"
    for vf, q in [("null", 2)] * intera + [(riempi, q) for q in (2, 4, 7)]:
        ff(*ent, "-frames:v", 1, "-vf", vf, "-q:v", q, f"{tmp}/miniatura.jpg")
        if Path(tmp, "miniatura.jpg").stat().st_size < 2_000_000:
            return
    raise Errore("miniatura oltre 2 MB")


def doppia(nome, base, d):
    """Voce sopra un video gia' fatto: immagini copiate intatte, il suo audio si abbassa mentre si parla."""
    f = interno(base, d["sopra"])
    tot = durata(f)
    voci, srt, fuori, capitoli, avvisi = bytearray(int(tot * HZ) * 2), [], [], [], []
    for i, s in enumerate(d["scene"]):
        testo, da = s["voce"].strip(), float(s["da"])
        fine = float(d["scene"][i + 1]["da"]) if i + 1 < len(d["scene"]) else tot
        w = interno(base, s["audio"]) if s.get("audio") else voce.file_di(base, d, testo)
        if s.get("capitolo"):
            capitoli.append((da, s["capitolo"]))
        a = voce.sfuma(voce.pcm(w))
        dura = len(a) / 2 / HZ
        r = dura / max(0.1, fine - da - 0.15)
        if r > 1:
            if r > 1.15:
                fuori.append(f"«{testo[:40]}» dura {dura:.1f}s, posto {fine - da:.1f}s")
                continue
            p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(w), "-af", f"atempo={r:.4f}", "-ac", "1", "-ar", str(HZ), "-f", "s16le", "-"],
                               capture_output=True, check=True)
            a = voce.sfuma(p.stdout)
            dura = len(a) / 2 / HZ
        k = int(da * HZ) * 2
        a = a[: len(voci) - k]
        voci[k:k + len(a)] = a
        srt += tempi_righe(testo, d["formato"], da, dura)
        print(f"battuta {i + 1}: {da:.1f}-{da + dura:.1f}s" + (f" (accelerata {r:.2f})" if r > 1 else ""), flush=True)
    if fuori:
        raise Errore("frasi troppo lunghe, accorciarle: " + "; ".join(fuori))
    out = USCITE / nome
    out.mkdir(parents=True, exist_ok=True)
    muto = "audio" not in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(f)],
                                         capture_output=True, text=True).stdout
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        with wave.open(f"{tmp}/a.wav", "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(HZ); w.writeframes(voci)
        fine = f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample={HZ}[a]"
        g = f"[1:a]{fine}" if muto else (
            f"[1:a]loudnorm=I=-16:TP=-2,aresample={HZ},asplit[v][k];[0:a]aresample={HZ},apad=whole_dur={tot},volume={float(d.get('volume_originale', 0.7))}[m];"
            f"[m][k]sidechaincompress=threshold=0.02:ratio=8:attack=80:release=500[b];[b][v]amix=inputs=2:duration=first:normalize=0,{fine}")
        marchio = logo(d)
        if marchio:         # sopra le immagini: qui non si possono copiare intatte
            v = (sonda(f, ["-select_streams", "v:0", "-show_entries", "stream=width,height,color_transfer:stream_side_data=rotation"]).get("streams") or [{}])[0]
            W, H = v["width"], v["height"]
            if any(round(float(x.get("rotation") or 0)) % 180 == 90 for x in v.get("side_data_list", [])):
                W, H = H, W
            if v.get("color_transfer") in ("arib-std-b67", "smpte2084"):
                avvisi.append("ripresa HDR: logo non messo, per non rovinarne i colori")
                marchio = None
            else:
                g += ";" + col_logo(2, "[0:v:0]", W, H)
        ff("-i", f, "-i", f"{tmp}/a.wav", *(["-i", marchio] if marchio else []), "-filter_complex", g, "-map", "[v]" if marchio else "0:v:0", "-map", "[a]",
           *(["-c:v", "libx264", "-preset", "medium", "-crf", "17", *COLORE] if marchio else ["-c:v", "copy"]),
           "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-t", tot, "-movflags", "+faststart", f"{tmp}/video.mp4")
        if (d.get("miniatura") or {}).get("file"):
            copertina(d, tmp, "-i", interno(base, d["miniatura"]["file"]))
        else:
            copertina(d, tmp, "-ss", min(float(d.get("fermo", 0)), max(0, durata_video(f) - 0.2)), "-i", f, "-map", "0:v:0", intera=True)
        scrivi_srt(Path(tmp, "sottotitoli.srt"), srt)
        consegna(tmp, out, d, coi_capitoli(d, capitoli, tot, avvisi), tot, False)
    for a in avvisi:
        print("ATTENZIONE:", a)
    print(f"fatto: uscite/{nome}/video.mp4  {tot:.1f}s")


def logo(d):
    """Il logo del canale, solo negli Short: progetti/canale/logo_short.png. Senza il file, o con "logo": false nel progetto, niente."""
    f = cartella("canale") / "logo_short.png"
    if d["formato"] != "short" or not d.get("logo", True) or not f.exists():
        return None
    v = (sonda(f, ["-select_streams", "v:0", "-show_entries", "stream=codec_name,width,height"]).get("streams") or [{}])[0]
    if v.get("codec_name") != "png" or v.get("width") != v.get("height"):
        raise Errore("progetti/canale/logo_short.png: serve un png quadrato")
    return f


def col_logo(n, sotto, W, H):
    """Pezzo di grafo: ingresso n (il png) sopra «sotto», uscita [v]. Misure in proporzione alla larghezza del video."""
    x, y, lato, forza = LOGO
    lato = round(lato * W / 1080)
    return (f"[{n}:v]format=gbrap,premultiply=inplace=1,scale={lato}:{lato}:flags=lanczos,unpremultiply=inplace=1,colorchannelmixer=aa={forza},"
            f"scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[l];"
            f"{sotto}scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[f];[f][l]overlay=x={round(x * W / 1080)}:y={round(y * H / 1920)},format=yuv420p[v]")


def scheda(out, d, desc, sec, muto, vuote=None, sintetico=False):
    """vuote: le scene senza immagine cosi' come sono nel video; None = questo video non ha foto dietro le scene."""
    (out / "scheda.json").write_text(json.dumps({
        "titolo": d["titolo"], "descrizione": desc, "tag": d.get("tag", []), "categoria": str(d.get("categoria", "28")),
        "lingua": d.get("lingua", "it"), "per_bambini": bool(d.get("per_bambini", False)),
        "secondi": sec, "muto": muto} | ({} if vuote is None else {"vuote": vuote}) | ({"sintetico": True} if sintetico else {}), ensure_ascii=False, indent=1), "utf-8")


def ripete(musica, totale, tmp):
    """Gli ingressi di ffmpeg per la musica. Piu' corta del video: le ripetizioni si fondono una nell'altra (4 secondi), senza lo stacco secco alla ripartenza."""
    lunga = durata(musica)
    sfuma = min(4.0, lunga / 4)
    volte = math.ceil((totale - sfuma) / (lunga - sfuma)) if lunga >= 8 else 1
    if totale <= lunga or not 1 < volte <= 40:      # ci sta tutta, o e' un pezzetto di pochi secondi: si ripete com'e'
        return ["-stream_loop", "-1", "-i", musica]
    catena, prima = [], "[0:a]"
    for i in range(1, volte):
        catena.append(f"{prima}[{i}:a]acrossfade=d={sfuma:.2f}:c1=qsin:c2=qsin[g{i}]")
        prima = f"[g{i}]"
    unita = f"{tmp}/musica.flac"
    ff(*[x for _ in range(volte) for x in ("-i", musica)], "-filter_complex", ";".join(catena), "-map", prima, "-t", totale + 1, unita)
    return ["-i", unita]


def monta(nome, muto=False):
    from playwright.sync_api import sync_playwright
    base, d = leggi(nome)
    formato = d["formato"]
    W, H = FORMATI[formato]
    if not muto and any(s.get("voce", "").strip() and not s.get("audio") and
                        not voce.file_di(base, d, s["voce"].strip()).is_file() for s in d["scene"]):
        raise Errore(f"voce mancante: prima «voce {nome}», oppure --muto")
    musica = brano(base, d) if d.get("musica") and not d.get("sopra") else None      # manca? si dice subito, non a montaggio finito
    if d.get("sopra"):
        if muto:
            raise Errore("con «sopra» --muto non serve")
        return doppia(nome, base, d)
    out = USCITE / nome
    out.mkdir(parents=True, exist_ok=True)
    brucia = d.get("sottotitoli_video", formato == "short") and any(s.get("voce", "").strip() for s in d["scene"])
    alto = bool(brucia and formato == "lungo")      # sottotitoli in basso: la scritta va sopra la ripresa
    avvisi, srt, capitoli, pcm, pezzi, tot = [], [], [], bytearray(), [], 0
    with tempfile.TemporaryDirectory(dir=out) as tmp, sync_playwright() as pw:
        br, pg = apri(pw, d, base)
        lavori, sopra = [], []
        vivo = sfondi.Sfondi(base, d, tmp, ff, COLORE) if sfondi.attivo(base, d) else None      # foto e clip scelte da immagini.py
        fatte, una = [], threading.Lock()

        def fatta(n):
            """Una riga per ogni scena finita davvero, contate: l'operaio ne fa la barra."""
            with una:
                fatte.append(n)
                print(f"scena {len(fatte)}/{len(d['scene'])}: {n/FPS:.1f}s", flush=True)

        def in_alto(s):
            """Il titolo del video, piccolo e fermo in alto, finche' la voce spiega. Non dove la scena dice gia' la stessa cosa. I progetti con uno stile loro lo chiedono."""
            nudo = lambda x: " ".join(sfondi.parole(x or "")) or x
            si = d.get("titolo_video", not d.get("stile")) and (s.get("voce", "").strip() or s.get("audio"))
            return {"titolo_video": d["titolo"].strip()} if si and nudo(s.get("titolo") or s.get("scritta")) != nudo(d["titolo"]) else {}

        def prepara(dati):
            if dati.get("figura"):
                f = interno(base, dati["figura"])
                tipo = {".png": "png", ".webp": "webp"}.get(f.suffix.lower(), "jpeg")
                dati = dati | {"figura": f"data:image/{tipo};base64,{base64.b64encode(f.read_bytes()).decode()}"}
            dati = dati | {"formato": formato, "colore": tinte.di(d), "alto": alto, "sub": bool(brucia)}
            if not pg.evaluate("d=>prepara(d)", dati):
                avvisi.append(f"testo troppo lungo, esce dallo schermo: {(dati.get('titolo') or dati['tipo'])[:50]}")
            return dati

        for i, s in enumerate(d["scene"], 1):
            testo = s.get("voce", "").strip()
            if s.get("audio"):
                a = voce.sfuma(voce.pcm(interno(base, s["audio"])))
            elif testo and not muto:
                a = voce.sfuma(voce.pcm(voce.file_di(base, d, testo)))
            else:
                a = b"\0\0" * int(HZ * len(testo) / 14)
            parlato = len(a) / 2 / HZ
            sec = max(parlato + 0.5 if a else 0, float(s.get("secondi", 0)))
            if s["tipo"] == "clip":
                fine = float(s["a"] if s.get("a") is not None else durata(interno(base, s["file"])))
                sec = max(sec, (fine - float(s.get("da", 0))) / float(s.get("velocita", 1)))
            if s.get("quando"):      # posizione nel testo = momento stimato, come per i sottotitoli
                s = s | {"tempi": [testo.index(x) / len(testo) * parlato for x in s["quando"]] + [parlato]}
            mosso = bool(vivo) and s["tipo"] in sfondi.TIPI
            dati = prepara((s | {"vivo": True} if mosso else s) | in_alto(s))
            if s["tipo"] in ("titolo", "elenco", "codice"):
                sec = max(sec or 3, pg.evaluate("fine()") + 0.3)      # tutte le righe entrate
            n = math.ceil((sec or 3) * FPS)
            if s.get("capitolo"):
                capitoli.append((tot / FPS, s["capitolo"]))
            if testo:
                srt += tempi_righe(testo, formato, tot / FPS, parlato)
            v = f"{tmp}/{i:03}.mp4"
            if mosso:
                v = vivo.scena(br, pg, i, s, n, n if s.get("quando") or d.get("movimento") else math.ceil(pg.evaluate("fine()") * FPS) + 1, W, H)
            elif s["tipo"] in ("clip", "immagine"):
                if d.get("movimento"):
                    lavori.append((dati, n, f"{tmp}/f{i}.mp4"))
                    sopra.append((f"{tmp}/f{i}.mp4", s, base, formato, n, v, brucia))
                else:
                    scatta(pg, path=f"{tmp}/fondo.png")
                    scena_file(f"{tmp}/fondo.png", s, base, formato, n, v, brucia)
                    fatta(n)
            elif d.get("movimento"):
                lavori.append((dati, n, v))
            else:
                scena_animata(pg, n, v, n / FPS if s.get("quando") else pg.evaluate("fine()"))      # «quando»: la riga accesa cambia fino in fondo
                fatta(n)
            pcm += a[: n * CAMP * 2].ljust(n * CAMP * 2, b"\0")
            pezzi.append(v); tot += n
        if lavori:
            lunghe = {x[2]: x[1] for x in lavori if x[2] in pezzi}      # le altre sono solo il fondo: finiscono con la ripresa sopra
            in_movimento(d, base, lavori, lambda v: v in lunghe and fatta(lunghe[v]))
            with ThreadPoolExecutor(3) as ex:
                list(ex.map(lambda x: (scena_file(*x), fatta(x[4])), sopra))
        if vivo:
            with ThreadPoolExecutor(3) as ex:
                vivo.monta(ex)
            avvisi += vivo.avvisi

        desc = coi_capitoli(d, capitoli, tot / FPS, avvisi)
        if vivo:
            desc = sfondi.con_crediti(desc, [vivo.usate[k] for k in sorted(vivo.usate)], d.get("lingua"), avvisi)
        if formato == "short" and tot / FPS > 180:
            avvisi.append("oltre 3 minuti: YouTube non lo tratta come Short")

        # negli Short la miniatura e' verticale
        if (d.get("miniatura") or {}).get("file"):
            copertina(d, tmp, "-i", interno(base, d["miniatura"]["file"]))
        else:
            mw, mh = (1080, 1920) if formato == "short" else (1280, 720)
            pg.set_viewport_size({"width": mw, "height": mh})
            if not pg.evaluate("d=>prepara(d)", {"tipo": "miniatura", "formato": formato, "colore": tinte.di(d), "vivo": bool(vivo),
                                                 **(d.get("miniatura") or {"titolo": d["titolo"]})}):
                avvisi.append("miniatura: testo troppo lungo")
            if vivo:
                vivo.miniatura(br, pg, mw, mh, f"{tmp}/miniatura.jpg")
            else:
                scatta(pg, path=f"{tmp}/miniatura.jpg", type="jpeg", quality=92)
        br.close()

        Path(f"{tmp}/l.txt").write_text("".join(f"file '{p}'\n" for p in pezzi))
        with wave.open(f"{tmp}/a.wav", "wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(HZ); f.writeframes(pcm)
        scrivi_srt(Path(tmp, "sottotitoli.srt"), srt)
        scrivi_ass(Path(tmp, "s.ass"), srt, formato)
        ent = ["-f", "concat", "-safe", "0", "-i", f"{tmp}/l.txt", "-i", f"{tmp}/a.wav"]
        suono = any(pcm)
        norm = "loudnorm=I=-14:TP=-1.5:LRA=11," if suono or d.get("musica") else ""
        if d.get("musica"):
            ent += ripete(musica, tot / FPS, tmp)
            g = float(d.get("volume_musica", 0.12 if suono else 0.6))
            au = f"[2:a]aresample={HZ},volume={g}[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,{norm}aresample={HZ}[a]"
            if LIBRERIA.fullmatch(d["musica"]):      # quella della libreria entra e esce piano, e si abbassa mentre la voce parla
                piano = f"[2:a]aresample={HZ},volume={g},afade=t=in:d=0.8,afade=t=out:st={max(0, tot / FPS - 2.5):.2f}:d=2.5"
                au = (f"{piano}[m0];[1:a]asplit[v0][k];[m0][k]sidechaincompress=threshold=0.02:ratio=4:attack=60:release=600[m];[v0][m]amix=inputs=2:duration=first:normalize=0,{norm}aresample={HZ}[a]"
                      if suono else f"{piano}[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,{norm}aresample={HZ}[a]")
        else:
            au = f"[1:a]{norm}aresample={HZ}[a]"
        marchio = logo(d)
        if brucia:
            au += f";[0:v]subtitles={tmp}/s.ass[{'s' if marchio else 'v'}]"
        if marchio:
            ent += ["-i", marchio]
            au += ";" + col_logo(3 if d.get("musica") else 2, "[s]" if brucia else "[0:v]", W, H)
        ff(*ent, "-filter_complex", au, "-map", "[v]" if brucia or marchio else "0:v", "-map", "[a]",
           *(["-c:v", "libx264", "-preset", "medium", "-crf", "19", *COLORE] if brucia or marchio else ["-c:v", "copy"]),
           "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-t", tot / FPS, "-movflags", "+faststart", f"{tmp}/video.mp4")
        consegna(tmp, out, d, desc, tot / FPS, muto, vivo.vuote() if vivo else None, bool(vivo) and any(v.get("fonte") == "cloudflare" for v in vivo.usate.values()))
    for a in avvisi:
        print("ATTENZIONE:", a)
    print(f"fatto: uscite/{nome}/video.mp4  {W}x{H}  {tot/FPS:.1f}s")


def nuovo(nome, formato):
    c = cartella(nome)
    if c.exists():
        raise Errore(f"esiste gia': {nome}")
    c.mkdir(parents=True)
    (c / "video.json").write_text(json.dumps({
        "formato": formato, "lingua": "it", "titolo": nome, "descrizione": "", "tag": [],
        "scene": [{"tipo": "titolo", "titolo": nome, "voce": "Scrivi qui cosa dire."}]}, ensure_ascii=False, indent=1), "utf-8")
    print(f"creato progetti/{nome}/video.json")


if __name__ == "__main__":
    if sys.argv[1:2] == ["cartelle"]:                    # cartelle del PC in sola lettura: elenco, cerca, copia
        import cartelle
        del sys.argv[1]
        cartelle.main()
    p = argparse.ArgumentParser(prog="studio")
    q = p.add_subparsers(dest="c", required=True)
    x = q.add_parser("nuovo"); x.add_argument("nome"); x.add_argument("formato", choices=FORMATI)
    x = q.add_parser("controlla"); x.add_argument("nome")
    x = q.add_parser("monta"); x.add_argument("nome"); x.add_argument("--muto", action="store_true", help="prova senza voce")
    a = p.parse_args()
    try:
        if a.c == "nuovo":
            nuovo(a.nome, a.formato)
        elif a.c == "controlla":
            leggi(a.nome); print("video.json a posto")
        else:
            monta(a.nome, a.muto)
    except Errore as e:
        sys.exit(f"ERRORE: {e}")
