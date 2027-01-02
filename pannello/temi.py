"""I temi dei video: serie semplici, con «come trattarlo» per il modello, il piano della settimana e i temi dati a mano ai video di prima. Stanno in
esiti/temi.json, che scrive solo l'operaio (corsia.py); la pagina legge e mette in fila le modifiche. Il tema di un video nuovo sta nel suo video.json («tema»).
Qui niente numeri di YouTube: si contano i progetti sul PC."""
import re, secrets
from datetime import datetime
from zoneinfo import ZoneInfo
from comune import ESITI, PROGETTI, Rotto, elementi, leggi_json, pulisci

FILE = ESITI / "temi.json"
ID = re.compile(r"[a-z][a-z0-9_]{1,24}")                  # come app/progetto.py
CHIAVE = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}")          # il nome di un progetto
TETTO, NOME_MAX, COME_MAX = 40, 40, 200
FORMATI = ("short", "lungo")
GIORNI = ("Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica")
ESEMPIO = "Es.: di cosa parla il video e i fatti veri da dire."
PARTENZA = (      # id, nome, come trattarlo, esempio nel campo dei dettagli
    ("vero_falso", "Vero o falso", "Parti da una credenza diffusa, chiedi se è vera, poi spiega cosa è vero davvero.", "Es.: «Il pane in frigo dura di più». Scrivi cosa succede davvero e da dove lo sai."),
    ("errori", "Errori comuni", "Mostra un errore che fanno in tanti, perché è sbagliato e come si fa bene.", "Es.: lavare la moka col sapone. Che cosa va storto e come si fa invece."),
    ("trucchi", "Trucchi di casa", "Un problema di casa e un rimedio semplice, passo per passo, con cose che si hanno già.", "Es.: la cerniera che si blocca. Cosa serve e i passi, in ordine."),
    ("origine", "Da dove viene", "Racconta in ordine l'origine di un oggetto o di un'usanza, senza date inventate.", "Es.: la forchetta. Scrivi i fatti che conosci e la fonte."),
    ("cucina", "Cucina base", "Una tecnica di cucina per chi comincia: ingredienti, passi brevi, l'errore da evitare.", "Es.: il riso bianco. Dosi, tempi e l'errore più comune."),
    ("stagione", "Di stagione", "Lega l'argomento al periodo dell'anno: cosa fare, comprare o evitare adesso.", "Es.: a gennaio, le arance. Cosa dire e perché proprio adesso."),
    ("classifiche", "Classifiche", "Un elenco di tre o cinque voci, dall'ultima alla prima, con un motivo per ognuna.", "Es.: tre attrezzi da tenere in casa, e perché."),
    ("tecnologia", "Tecnologia di ogni giorno", "Spiega a parole semplici come funziona una cosa che si usa tutti i giorni.", "Es.: il telecomando. Cosa succede quando premi un tasto."))
PIANO = ("vero_falso", "errori", "trucchi", "cucina", "origine", "classifiche", "tecnologia")      # la proposta di serie, da lunedì


class No(Exception):
    """Perche' una modifica non si fa: parole per chi legge."""


def di_serie():
    return {"temi": [{"id": i, "nome": n, "come": c, "formato": "short", "acceso": True} for i, n, c, _ in PARTENZA], "piano": list(PIANO), "assegnati": {}, "tolti": {}}


def _id(x):
    return x if isinstance(x, str) and ID.fullmatch(x) else ""


def leggi(severo=False):
    """Controllato campo per campo. Senza file: quelli di partenza. File rovinato: lo stesso, ma chi scrive (severo) si ferma."""
    try:
        d = leggi_json(FILE, 1 << 20)
        if d is None:
            return di_serie()
        temi = [{"id": x["id"], "nome": pulisci(x["nome"], NOME_MAX), "come": pulisci(x["come"], COME_MAX), "formato": "lungo" if x["formato"] == "lungo" else "short", "acceso": x["acceso"] is True}
                for x in d["temi"][:TETTO] if _id(x["id"])]
        return {"temi": temi, "piano": [_id(x) for x in (list(d["piano"]) + [""] * 7)[:7]], "assegnati": {k: _id(v) for k, v in d["assegnati"].items() if CHIAVE.fullmatch(k)},
                "tolti": {k: pulisci(v, NOME_MAX) for k, v in d["tolti"].items() if _id(k)}}
    except (Rotto, KeyError, TypeError, ValueError, AttributeError):
        if severo:
            raise No("L'elenco dei temi sul PC non si legge: va guardato dal PC.") from None
        return di_serie()


def uno(d, i):
    return next((x for x in d["temi"] if x["id"] == i), None)


def accesi(d):
    return [x for x in d["temi"] if x["acceso"]]


def nome(d, i):
    x = uno(d, i)
    return x["nome"] if x else d["tolti"].get(i, "")


def oggi(d, adesso=None):
    """Il tema del piano per oggi (ora italiana), se e' ancora acceso; se no ""."""
    i = d["piano"][(adesso or datetime.now(ZoneInfo("Europe/Rome"))).weekday()]
    return i if (x := uno(d, i)) and x["acceso"] else ""


def esempio(i):
    return next((e for k, _, _, e in PARTENZA if k == i), ESEMPIO)


def taglio(x):
    """L'indicazione che va al modello: presa dall'elenco, mai dal modulo."""
    return f"{x['nome']}: {x['come']}" if x["come"] else x["nome"]


def cambia(d, m):
    """La modifica `m` fatta su `d` (e lo restituisce), o No. La usano la pagina, per dire subito cosa non va, e l'operaio, che scrive."""
    op = m.get("op")
    if op == "salva":
        i, n, c = m.get("id") or "", m.get("nome"), m.get("come")
        if not all(isinstance(x, str) for x in (i, n, c)) or m.get("formato") not in FORMATI or not isinstance(m.get("acceso"), bool):
            raise No("Richiesta non valida.")
        if len(n) > NOME_MAX or len(c) > COME_MAX:
            raise No(f"Nome al massimo {NOME_MAX} caratteri, «come trattarlo» al massimo {COME_MAX}.")
        n, c = pulisci(n, NOME_MAX), pulisci(c, COME_MAX)
        if not n:
            raise No("Serve il nome del tema.")
        if any(x["id"] != i and x["nome"].casefold() == n.casefold() for x in d["temi"]):
            raise No(f"C'è già un tema «{n}».")
        x = uno(d, i)
        if i and not x:
            raise No("Quel tema non c'è più.")
        if not x:
            if len(d["temi"]) >= TETTO:
                raise No(f"Sono già {TETTO} temi: toglierne uno prima.")
            x = {"id": "t" + secrets.token_hex(4)}
            d["temi"].append(x)
        x |= {"nome": n, "come": c, "formato": m["formato"], "acceso": m["acceso"]}
    elif op == "togli":
        x = uno(d, m.get("id"))
        if not x:
            raise No("Quel tema non c'è più.")
        d["temi"].remove(x)
        d["tolti"] = dict(list((d["tolti"] | {x["id"]: x["nome"]}).items())[-200:])      # i video gia' fatti tengono il nome
        d["piano"] = ["" if k == x["id"] else k for k in d["piano"]]
    elif op == "piano":
        g = m.get("giorni")
        if not isinstance(g, list) or len(g) != 7 or any(k != "" and not uno(d, k) for k in g):
            raise No("Nel piano c'è un tema che non c'è più: ricarica la pagina.")
        d["piano"] = g
    elif op == "assegna":
        v = m.get("voci")
        if not isinstance(v, dict) or not v or len(v) > 200 or any(not isinstance(k, str) or not CHIAVE.fullmatch(k) or i != "" and not uno(d, i) for k, i in v.items()):
            raise No("Non c'è niente da cambiare, o un tema non c'è più: ricarica la pagina.")
        d["assegnati"] |= v
    else:
        raise No("Richiesta non valida.")
    return d


def video(d):
    """I video fatti qui, col loro tema: quello dato a mano, se no quello del video.json. `ultimo` = quando e' andato su YouTube, None se e' ancora in preparazione."""
    r = []
    for e in elementi().values():
        if e["tipo"] != "progetto":
            continue
        try:
            suo = (leggi_json(PROGETTI / e["nome"] / "video.json") or {}).get("tema")
        except Rotto:
            suo = ""
        quando = e.get("pubblico_da")
        r.append({"chiave": e["nome"], "titolo": pulisci(e["titolo"], 150), "tema": d["assegnati"].get(e["nome"], _id(suo)), "ultimo": quando if e.get("id") and type(quando) in (int, float) and quando < 4e9 else None,
                  "fatto": bool(e.get("id"))})
    return r


def conta(vv):
    """{tema: (su YouTube, data dell'ultimo, in preparazione)}."""
    r = {}
    for v in vv:
        n, u, p = r.get(v["tema"], (0, None, 0))
        r[v["tema"]] = (n + v["fatto"], max(filter(None, (u, v["ultimo"])), default=None), p + (not v["fatto"]))
    return r
