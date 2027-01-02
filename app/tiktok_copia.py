"""tiktok_copia.py <progetto>: prepara la copia per TikTok di uno Short gia' montato: niente logo, niente «iscriviti». Senza rete ne' segreti: la fa il montatore.
Se il video e' gia' pulito non si rimonta niente e si usa quello. Se no si rifa' il montaggio con le stesse voci e le stesse immagini, in uscite/<progetto>/tiktok.mp4:
video.mp4 e gli altri file di YouTube non si toccano. Misure e testi vanno in tiktok_copia.json, cosi' chi manda (app/tiktok.py, che ha le chiavi) non apre mai il video."""
import json, os, sys, tempfile
from pathlib import Path
import sfondi, studio, tiktok_testo, youtube
from progetto import PROGETTI, USCITE, Errore, leggi, sonda
from tiktok_testo import INVITO, invita

COPIA = "tiktok_copia.json"


def inviti(scene):
    try:
        return tiktok_testo.inviti(scene)
    except tiktok_testo.Storto as e:
        raise Errore(str(e)) from None


def tenute(out, dopo):
    """Il proprietario ha detto che online resta il video di prima e qui quello cambiato (pannello/comune.py, stessa regola)."""
    try:
        d = json.loads((out / "versioni.json").read_text("utf-8"))
        return type(d.get("fino")) in (int, float) and dopo <= d["fino"]
    except (OSError, ValueError, AttributeError):
        return False


def senza_logo(d, video):
    """Il video gia' montato e' di sicuro senza logo? Se il file del logo e' stato tolto dopo il montaggio, no."""
    if d.get("logo", True) is False:
        return True
    c = PROGETTI / "canale"
    return not (c / "logo_short.png").exists() and (not c.exists() or c.stat().st_mtime <= video.stat().st_mtime)


def rimonta(nome, base, d, tieni, tolte, out):
    """studio.monta com'e', con un altro progetto in mano e un'altra cartella d'uscita. Torna la sua scheda."""
    prima = studio.USCITE, studio.leggi, sfondi.leggi, sfondi.chiave
    vecchi = [i for i in range(1, len(d["scene"]) + 1) if i not in tolte]      # le immagini scelte sono per numero di scena, e per parole contate su tutto il testo

    def scelte(b, _leggi=sfondi.leggi):
        s = _leggi(b)
        return {n: s[v] for n, v in enumerate(vecchi, 1) if v in s}
    with tempfile.TemporaryDirectory(dir=out, prefix=".tiktok_") as t:
        try:
            studio.USCITE, studio.leggi = Path(t), lambda n: (base, d | {"scene": tieni, "logo": False})
            sfondi.leggi, sfondi.chiave = scelte, lambda _, s: prima[3](d, s)
            studio.monta(nome)
        finally:
            studio.USCITE, studio.leggi, sfondi.leggi, sfondi.chiave = prima
        s = json.loads((Path(t) / nome / "scheda.json").read_text("utf-8"))
        (Path(t) / nome / "video.mp4").replace(out / "tiktok.mp4")
    return s


def misura(f):
    m = sfondi.misure(f)
    if not m:
        raise Errore(f"{f.name}: non si legge")
    s = sonda(f, ["-show_entries", "stream=codec_type,codec_name,avg_frame_rate"]).get("streams") or []
    di = lambda t: next((x for x in s if x.get("codec_type") == t), {})
    a, _, b = str(di("video").get("avg_frame_rate") or "0/1").partition("/")
    return {"larghezza": m[0], "altezza": m[1], "secondi": round(m[2], 2), "video_codec": di("video").get("codec_name"), "audio_codec": di("audio").get("codec_name"),
            "fps": round(int(a) / (int(b or 1) or 1), 2), "peso": f.stat().st_size}


def pronta(out, vero, dopo):
    """La copia di prima vale ancora: stesso video, nessuna modifica dopo, file intatto."""
    try:
        s = youtube.leggi(out / COPIA)
        f = out / {"video.mp4": "video.mp4", "tiktok.mp4": "tiktok.mp4"}[s["file"]]
        return (out / COPIA).stat().st_mtime >= max(vero.stat().st_mtime, dopo) and s["da"] == youtube.hash_di(vero) and s["sha"] == youtube.hash_di(f)
    except (Errore, OSError, ValueError, KeyError, TypeError):
        return False


def prepara(nome, riusa=False):
    base, d = leggi(nome)
    if d["formato"] != "short":
        raise Errore("su TikTok vanno solo i video verticali (Short)")
    if INVITO.search(d["titolo"]):
        raise Errore("nel titolo c'e' un invito a iscriversi: per TikTok va tolto, poi va rimontato")
    tieni, tolte = inviti(d["scene"])
    out = USCITE / nome
    vero = out / "video.mp4"
    try:
        s = youtube.leggi(out / "scheda.json")
        quando = vero.stat().st_mtime
    except FileNotFoundError:
        raise Errore("prima va montato") from None
    if s.get("muto"):
        raise Errore("e' un montaggio di prova senza voce: prima va montato davvero")
    dopo = max((f.stat().st_mtime for f in (base / "video.json", base / "immagini/fonti.json") if f.is_file()), default=0)
    if dopo > quando and not tenute(out, dopo):
        raise Errore("testo o immagini cambiati dopo il montaggio: prima va rimontato")
    cambiato = dopo > quando
    if (riusa or os.path.lexists(out / "instagram_mandato.json")) and pronta(out, vero, dopo):      # gia' fatta: TikTok e Instagram mandano la stessa
        return print("copia pulita pronta: e' quella di prima")
    (out / COPIA).unlink(missing_ok=True)
    da = youtube.hash_di(vero)
    if not cambiato and not tolte and senza_logo(d, vero):
        file = "video.mp4"
        (out / "tiktok.mp4").unlink(missing_ok=True)
    else:
        file, s = "tiktok.mp4", rimonta(nome, base, d, tieni, tolte, out)
        vecchi = [i for i in range(1, len(d["scene"]) + 1) if i not in tolte]
        scelte = sfondi.leggi(base) if cambiato else {}
        if rotte := [vecchi[n - 1] for n in s.get("vuote") or [] if scelte.get(vecchi[n - 1], {}).get("tipo") in ("foto", "clip")]:      # scelta, ma nel video non c'e': non si manda
            (out / file).unlink(missing_ok=True)
            raise Errore(f"scena {rotte[0]}: la foto o la clip nuova non si apre, la copia avrebbe una scena vuota. Cambiala")
    f = out / file
    youtube.scrivi(out / COPIA, json.dumps({"da": da, "file": file, "sha": da if f == vero else youtube.hash_di(f), "tolte": tolte} | misura(f) |
                                           {k: s.get(k) for k in ("titolo", "descrizione", "tag", "lingua")}, ensure_ascii=False))
    if tolte:
        print("ATTENZIONE: nella copia per TikTok non ci sono le scene con l'invito a iscriversi:", ", ".join(map(str, tolte)))
    if restano := [i for i, x in enumerate(d["scene"], 1) if i not in tolte and invita(x)]:
        print("ATTENZIONE: nella copia per TikTok resta l'invito a iscriversi, insieme ad altro, nelle scene:", ", ".join(map(str, restano)))
    print("copia per TikTok pronta:", "il video e' gia' senza logo, si usa quello" if f == vero else f"uscite/{nome}/{file}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--riusa"]):
        sys.exit(__doc__)
    try:
        prepara(sys.argv[1], len(sys.argv) == 3)
    except Errore as e:
        sys.exit(f"ERRORE: {e}")
