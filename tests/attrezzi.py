"""Attrezzi comuni ai collaudi: cartelle usa-e-getta, senza rete."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "/app")
import progetto, studio, youtube
T = Path(tempfile.mkdtemp())
for m in (progetto, studio, youtube):
    m.USCITE = T / "u"
progetto.PROGETTI = T / "p"
(T / "u").mkdir()
ko = n = 0
PARTE = sys.argv[1] if len(sys.argv) > 1 else ""


def ok(cosa, v):
    global ko, n
    n += 1
    if not v:
        ko += 1
        print("ROSSO", cosa)


def rifiuta(cosa, f, parte=""):
    try:
        f()
    except progetto.Errore as e:
        ok(f"{cosa}: {e}", parte in str(e))
    else:
        ok(cosa, False)


def scrivi(nome, **d):
    b = T / "p" / nome
    b.mkdir(parents=True, exist_ok=True)
    (b / "video.json").write_text(json.dumps({"formato": "short", "titolo": "Prova", "scene": [{"tipo": "titolo", "titolo": "A"}]} | d))
    return b


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


def info(f):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)],
                                  capture_output=True).stdout)
    return {s["codec_type"]: s for s in j["streams"]}, float(j["format"].get("duration", 0))


def colore(f, t, x, y):
    return tuple(subprocess.run(["ffmpeg", "-v", "error", *(["-ss", str(t)] if t else []), "-i", str(f), "-frames:v", "1", "-vf",
                                 f"crop=2:2:{x}:{y},scale=1:1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout)


def lancia(*parti):
    """Ogni parte (file, nome) e' un processo suo, con le sue cartelle: girano insieme, 4 processori l'una.
    Con tutti i processori a ognuna i thread di ffmpeg si pestano e il tempo cresce."""
    c = sorted(os.sched_getaffinity(0))
    return [subprocess.Popen([sys.executable, str(f), p], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             preexec_fn=lambda i=i: os.sched_setaffinity(0, {c[(i * 4 + j) % len(c)] for j in range(4)}))
            for i, (f, p) in enumerate(parti)]


def chiudi(altri=()):
    """Somma le parti lanciate insieme: ognuna finisce con «verdi/tutti». Parte senza prove (nome sbagliato) = rossa."""
    v, t = n - ko, n
    for p in altri:
        o = p.communicate()[0]
        q = o.strip().splitlines()[-1].split()[0].split("/") if o.strip() else []
        if p.returncode or len(q) != 2 or q[1] == "0":
            print(f"--- {p.args[1:]}\n{o[-3000:]}")
        a, b = (int(q[0]), int(q[1])) if len(q) == 2 and all(x.isdigit() for x in q) and q[1] != "0" else (0, 1)
        v, t = v + a, t + b
    print(f"{v}/{t} verdi")
    sys.exit(v != t)
