"""Pagina «Numeri»: visite del canale, video piu' visti, uso dell'AI. Le visite arrivano a oggi: giorni di Analytics piu' la «coda» dei contatori (vedi
app/statistiche.py), sempre mostrata a parte: tratteggiata, divisa per giorno dove le letture bastano («stime»). Il confronto col periodo prima e' sempre fra giorni contati allo stesso modo. Minuti e iscritti si fermano all'ultimo giorno contato. Legge file scritti dall'operaio, senza fidarsi della forma. I grafici sono SVG
disegnati qui: nessuna libreria, nessuno stile dentro la pagina (la CSP lo vieta), ognuno con la sua tabella. Dove un numero non si sa lo si dice."""
import re, time
from datetime import date, datetime, timedelta
from html import escape as t
from urllib.parse import urlencode
from types import SimpleNamespace
from starlette.routing import Route
import collegamenti, tiktok_pagina
from comune import IDVIDEO, STRANI, USCITE, Rotto, istante, leggi_json, presto
from pagine import ROMA, SCOLLEGATO, fascia, in_cima, quando

C = SimpleNamespace()
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
PERIODI = {"28": ("28 giorni", 28), "12": ("12 mesi", 364), "tutto": ("Tutto", None)}
POCHI = 100                                              # sotto, le percentuali e le tendenze non vogliono dire niente
GUASTI = {"permesso": "Il collegamento con YouTube non ha il permesso delle statistiche. Va rifatto dal PC, lasciando spuntata la voce di YouTube Analytics: <a href='/aiuto#youtube'>ecco i passi</a>.",
          "spento": "Nel progetto Google non è abilitata «YouTube Analytics API». Si abilita dal suo sito, poi si riprova: <a href='/aiuto#youtube'>ecco i passi</a>.",
          "collegare": "Il canale non è collegato, o il permesso è scaduto. Si collega dal PC: <a href='/aiuto#youtube'>ecco i passi</a>.",
          "quota": "YouTube ha detto che le letture di oggi sono finite. Si riprova domani.", "rete": "YouTube non ha risposto. Si riprova da solo fra qualche ora."}
mila = collegamenti.migliaia
forse = lambda n: "?" if n is None else mila(n)              # nascosto da chi pubblica: non e' zero


# ---- dati ----
def leggi():
    """I numeri del canale controllati uno per uno. None se il file manca o non si legge."""
    try:
        d = leggi_json(USCITE / "statistiche.json", 8 << 20)
    except Rotto:
        return None
    if not d:
        return None
    intero = lambda x: type(x) in (int, float) and abs(x) < 1e12
    momento = lambda x: intero(x) and 0 <= x <= time.time() + 86400       # fuori di qui quando() cade, o mente
    r = SimpleNamespace(ora=d.get("ora") if momento(d.get("ora")) else None, guasto=d.get("guasto"), giorni={}, uscite=[], video={}, canale={}, inizio=None, fino=None, adesso=None)
    try:
        r.inizio, r.fino = (date.fromisoformat(d[k]) if d.get(k) else None for k in ("inizio", "fino"))
        r.giorni = {date.fromisoformat(g): (v, m, s) for g, v, m, s in d.get("giorni", []) if intero(v) and intero(m) and intero(s)}
        titoli = d.get("titoli") or {}
        r.uscite = [(date.fromisoformat(g), str(titoli.get(i) or i)) for g, i in d.get("uscite", [])]
        r.video = {k: [(x["id"], x.get("titolo"), x["visite"]) for x in v if IDVIDEO.fullmatch(x["id"]) and intero(x["visite"])][:10] for k, v in (d.get("video") or {}).items()}
        r.canale = {k: v for k, v in (d.get("canale") or {}).items() if intero(v)}
        if x := d.get("adesso"):                             # manca nei file scritti prima: la pagina si ferma all'ultimo giorno contato
            visti = [v for i, v in x["video"].items() if IDVIDEO.fullmatch(i)]
            r.adesso = SimpleNamespace(ora=x["ora"], oggi=date.fromisoformat(x["oggi"]), soglia=date.fromisoformat(x["soglia"]), coda=x["coda"], vecchi=x["vecchi"] is True, interi=x.get("interi") is True,
                                       somma=sum(v for v in visti if v is not None), senza=visti.count(None))
            if not momento(r.adesso.ora) or not all(intero(v) and v >= 0 for v in (r.adesso.coda, *(v for v in visti if v is not None))) or not date(2005, 1, 2) <= max(r.fino or r.adesso.oggi, r.inizio or r.adesso.oggi) <= r.adesso.oggi <= date(2100, 1, 1):
                return None
            r.adesso.stime = stime(x.get("stime"), dal(r) or r.adesso.oggi, r.adesso)
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    if r.inizio and r.fino and not date(2005, 1, 1) <= r.inizio <= r.fino <= date(2100, 1, 1):
        return None
    return r


def stime(x, primo, a):
    """La coda giorno per giorno: [(dal, al, visite)], in fila da `primo` a oggi, somma uguale alla coda. Se manca (file di prima) o non torna: tutti i giorni insieme."""
    try:
        r = [(date.fromisoformat(i), date.fromisoformat(f), n) for i, f, n in x]
        if (r[0][0], r[-1][1], sum(n for *_, n in r)) == (primo, a.oggi, a.coda) and all(type(n) is int and n >= 0 and i <= f for i, f, n in r) and all(p[1] + timedelta(days=1) == q[0] for p, q in zip(r, r[1:])):
            return r
    except (ValueError, TypeError, IndexError, OverflowError):       # l'ultima: un giorno dopo il 9999
        pass
    return [(primo, a.oggi, a.coda)]


def somma(giorni, da, a):
    x = [v for g, v in giorni.items() if da <= g <= a]
    return [sum(c) for c in zip(*x)] if x else [0, 0, 0]


def finestra(d, periodo, a):
    """(da, precedente o None) del periodo che finisce il giorno `a`. Il periodo prima vale solo se il canale c'era gia' tutto e se e' gia' contato tutto."""
    n = PERIODI[periodo][1]
    da = max(d.inizio, a - timedelta(days=n - 1)) if n else d.inizio
    prima = (a - timedelta(days=2 * n - 1), a - timedelta(days=n)) if n and d.fino else None
    return da, prima if prima and prima[0] >= d.inizio and prima[1] <= d.fino else None


def coda(d):
    """Visite dopo l'ultimo giorno contato. 0 = non si sa, mai scriverlo come zero; se pero' ci sono tutti i contatori (interi) e' uno zero vero."""
    return d.adesso.coda if d.adesso else 0


def ultimo(d):
    """Dove finisce la finestra dei giorni: oggi se la coda c'e' di tutti i video, senno' l'ultimo giorno contato. Mai a seconda di quanto vale la coda. Come in statistiche.py."""
    return d.adesso.oggi if d.adesso and (d.adesso.interi or not d.fino or d.fino < d.adesso.soglia) else d.fino


def adesso(d):
    """«a ora» se i numeri sono freschi, senno' il momento della lettura."""
    q = quando(d.adesso.ora)
    return "a ora" if 0 <= time.time() - d.adesso.ora < 2 * 3600 else f"al {q}" if q[0].isdigit() else f"a {q}"


def dal(d):
    return min(d.fino + timedelta(days=1), d.adesso.oggi) if d.fino else d.inizio


def gg(g, anno=False):
    return f"{g.day} {MESI[g.month - 1][:3]}" + (f" {g.year}" if anno else "")


def tratto(i, f, anno=False):
    """«31 dic», «30-31 dic», «31 dic-1 gen»."""
    return gg(f, anno) if i == f else f"{i.day if mese(i) == mese(f) else gg(i)}-{gg(f, anno)}"


def mese(g):
    return date(g.year, g.month, 1)


def dopo(g, mesi):
    n = g.year * 12 + g.month - 1 + mesi
    return date(n // 12, n % 12 + 1, 1)


def gruppi(da, a, periodo):
    """Colonne: giorni, settimane o mesi interi. [(inizio, fine, nome lungo, scritta sotto o None)]. Mai piu' di 60: si allarga il passo."""
    r = []
    if periodo == "28":
        g = da
        while g <= a:
            r.append((g, g, gg(g, True), gg(g) if (a - g).days % 7 == 0 else None))
            g += timedelta(days=1)
    elif periodo == "12":
        fine = a
        while fine >= da:
            i = max(da, fine - timedelta(days=6))
            nuovo = next((g for g in (i + timedelta(days=k) for k in range((fine - i).days + 1)) if g.day == 1), None)
            r.insert(0, (i, fine, f"dal {gg(i)} al {gg(fine, True)}", MESI[nuovo.month - 1][:3] if nuovo else None))
            fine = i - timedelta(days=1)
    else:
        tutti = (a.year - da.year) * 12 + a.month - da.month + 1
        passo = next((p for p in (1, 3, 12) if tutti <= 60 * p), 60)
        i = date(da.year, 1 + (da.month - 1) // passo * passo, 1) if passo < 60 else date(da.year, 1, 1)
        while i <= a:
            f = dopo(i, passo) - timedelta(days=1)
            nome = f"{MESI[i.month - 1]} {i.year}" if passo == 1 else f"da {gg(i)} a {gg(f, True)}"
            r.append((max(i, da), min(f, a), nome + (f", fino al {a.day}" if f > a and passo == 1 else ""), str(i.year) if i.month <= passo or not r else None))
            i = dopo(i, passo)
    return r


def pezzi(da, a, periodo, stimati):
    """Colonne da `da` a `a` coi giorni stimati dentro: [(inizio, fine, nome, scritta sotto, stimati di quella colonna)]. Giorni stimati insieme che non stanno in una colonna sola (due giorni, o due mesi)
    ne hanno una loro, e le altre si fermano prima o cominciano dopo: nessun giorno sta in due colonne."""
    if da > a:
        return []
    r = gruppi(da, a, periodo)
    for k, (i, f, _) in enumerate(stimati):
        if not any(x[0] <= i and f <= x[1] for x in r):
            dopo_ = pezzi(f + timedelta(days=1), a, periodo, stimati[k + 1:])
            if periodo == "tutto" and dopo_ and dopo_[0][0].day > 1:
                x, y, nome, *z = dopo_[0]
                dopo_[0] = (x, y, tratto(x, y, True) if ", fino al " in nome else f"{nome}, dal {x.day}", *z)
            return pezzi(da, i - timedelta(days=1), periodo, stimati[:k]) + [(i, f, tratto(i, f, True), tratto(i, f) if periodo == "28" else None, [stimati[k]])] + dopo_
    return [(*x, [s for s in stimati if x[0] <= s[0] and s[1] <= x[1]]) for x in r]


# ---- grafico ----
def a_stima(voci):
    """Le posizioni delle colonne stimate. Nessuna se la stima e' tutta zero (niente di tratteggiato) o se non si sa."""
    r = [i for i, v in enumerate(voci) if v[5:] and not v[7:]]
    return r if any(voci[i][5] for i in r) else []


def scala(massimo):
    """Una cima tonda e tacche intere: 1, 2 o 5 per una potenza di dieci."""
    if massimo <= 4:
        return list(range(0, max(1, int(massimo)) + 1))
    p = 10 ** (len(str(int(massimo))) - 1)
    passo = next(x for x in (p // 10 * 2, p // 2, p, 2 * p, 5 * p) if x >= 1 and massimo / x <= 4) if p >= 10 else (2 if massimo <= 8 else 5)
    return [passo * k for k in range(-(-int(massimo) // passo) + 1)]


def colonne(voci, w, h=220):
    """Un SVG largo `w`. voci = [(nome, valore, scritta sotto, [uscite], altro, eventuale parte stimata)]. La colonna piu' alta porta il suo numero.
    La parte stimata, tutta la colonna o la sua cima, e' tratteggiata; sotto a quelle colonne, le ultime, c'e' scritto «stima». La scritta sotto dell'ultima vince su quelle vicine:
    se prima ci sono giorni uniti («30-31 dic») il nome non ci sta, e si dice accanto a «stima»."""
    tacche = scala(max(v[1] for v in voci))
    cima, sx = tacche[-1], 12 + 8 * len(mila(tacche[-1]))
    stimate, in_coda = a_stima(voci), any(v[5:] for v in voci)
    fondo = h - 6 - (22 if stimate else 0)               # dove stanno le date
    alto, base = 24, fondo - (38 if any(v[3] for v in voci) else 22)
    passo = (w - sx - 4) / len(voci)
    largo = max(2, min(24, passo - 2))
    y = lambda v: base - (base - alto) * v / cima
    mezza = lambda s: 3.6 * len(s)                       # mezza larghezza di una scritta, circa
    tanta = lambda s: 4.5 * len(s)                       # mezza larghezza al massimo («mag», «2027» sono piu' larghe della media): per il bordo destro
    x = "".join(f'<line x1="{sx}" x2="{w}" y1="{y(k):.1f}" y2="{y(k):.1f}" class="{"asse" if not k else "riga"}"/><text x="{sx - 8}" y="{y(k) + 4:.1f}" class="tacca">{mila(k)}</text>' for k in tacche)
    primo, ultima, fine = max(range(len(voci)), key=lambda i: voci[i][1]), -99, 9e9
    if in_coda and voci[-1][2]:
        fine = min(sx + passo * (len(voci) - .5) - mezza(voci[-1][2]) - 12, w - 2 * tanta(voci[-1][2]) - 6)   # a filo del bordo bastano 6: tanta() e' gia' larga
    if stimate:
        detta = "stima" if all(voci[i][1] == voci[i][5] for i in stimate) else "in parte stima"
        if uniti := [voci[i][2] for i in stimate if i < len(voci) - 1 and "-" in (voci[i][2] or "")]:
            detta = next(x for x in (f"{detta}, {', '.join(uniti)} insieme", f"{detta}, alcuni giorni insieme") if 2 * mezza(x) <= w - 8)
        a, b = sx + passo * stimate[0] + 1, sx + passo * (stimate[-1] + 1) - 1
        for i in (i for i in stimate if i - 1 not in stimate):      # un giorno che non si sa, fra due stimati, resta fuori
            j = next(j for j in range(i, len(voci)) if j + 1 not in stimate)
            x += f'<path class="graffa" d="M{sx + passo * i + 1:.1f} {fondo + 5}v3H{sx + passo * (j + 1) - 1:.1f}v-3"/>'
        x += f'<text x="{min((a + b) / 2, w - mezza(detta)):.1f}" y="{h - 3}" class="sotto">{detta}</text>'
    for i, (nome, v, sotto, uscite, altro, *stima) in enumerate(voci):
        c = sx + passo * (i + .5)
        pezzo = ""
        if v > 0:
            su, a = min(y(v), base - 2), c - largo / 2       # poche visite accanto a migliaia: due pixel, che non sembri zero
            r = min(4, largo / 2, base - su)
            giu = base if not stima or stima[0] == v else min(base, max(su + r, y(v - stima[0])))       # da qui in giu' le visite contate
            sopra = f"V{su + r:.1f}q0 -{r:.1f} {r:.1f} -{r:.1f}h{largo - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}V"
            if stima and stima[0]:
                pezzo += f'<path class="colonna conto" d="M{a:.1f} {giu:.4g}{sopra}{giu:.4g}z"/>' + (f'<path class="colonna" d="M{a:.1f} {base}V{giu:.1f}h{largo:.1f}V{base}z"/>' if giu < base else "")
            else:
                pezzo += f'<path class="colonna" d="M{a:.1f} {base}{sopra}{base}z"/>'
            if i == primo:
                pezzo += f'<text x="{min(max(c, sx + 14), w - 5 * len(mila(v))):.1f}" y="{su - 7:.1f}" class="cima">{mila(v)}</text>'
        if uscite:
            pezzo += f'<circle cx="{c:.1f}" cy="{base + 11}" r="4" class="uscita"/>'
        if sotto and c - 16 >= 0 and (i == len(voci) - 1 and in_coda or c - ultima >= 52 and c + mezza(sotto) <= fine):
            ultima = c
            al_bordo = c + tanta(sotto) > w              # li' la scritta finisce sul bordo, quale che sia la sua larghezza vera
            x += f'<text x="{w if al_bordo else round(c, 1)}" y="{fondo}" class="sotto{" bordo" if al_bordo else ""}">{t(sotto)}</text>'
        detto = "\n".join([altro, *(f"Uscito: {u}" for u in uscite[:3]), *([f"e altri {len(uscite) - 3}"] if len(uscite) > 3 else [])])
        x += f'<g class="voce" data-nome="{t(nome)}" data-valore="{t(detto)}"><rect x="{sx + passo * i:.1f}" y="{alto - 20}" width="{passo:.1f}" height="{base - alto + 40}" class="tocca"/>{pezzo}</g>'
    return x


def grafico(voci, titolo, testa, riga, uscite=False, conto=""):
    """Tre misure dello stesso disegno (telefono, tablet, computer): le scritte restano della stessa grandezza. Sotto, la tabella."""
    piu, h = max(voci, key=lambda v: v[1]), 242 if a_stima(voci) else 220
    stima = "" if not piu[5:] or piu[7:] or not piu[5] else ", stima" if piu[5] == piu[1] else ", in parte stima"
    detto = f"{titolo}. Il valore più alto è {mila(piu[1])}, {piu[0]}{stima}. {conto}{' ' if conto else ''}I valori sono nella tabella sotto."
    legenda = '<p class="legenda"><span class="punto"></span>Uscita di un video</p>' if uscite and any(v[3] for v in voci) else ""
    legenda += f'<p class="legenda"><span class="tratto"></span><span>{conto}</span></p>' if conto else ""
    svg = "".join(f'<svg class="{c}" viewBox="0 0 {w} {h}" role="img" aria-label="{t(detto)}" tabindex="0">{colonne(voci, w, h)}</svg>' for c, w in (("stretto", 328), ("medio", 640), ("largo", 1088)))
    return (f'<div class="grafico">{svg}<div class="fumetto" hidden></div></div>{legenda}<details class="tabella"><summary>Vedi la tabella</summary><div class="scorri"><table class="conti"><tr>'
            + "".join(f'<th scope="col">{x}</th>' for x in testa) + "</tr>" + "".join(riga(v) for v in reversed(voci)) + "</table></div></details>")


# ---- pagina ----
def durata(minuti):
    m = round(minuti)
    return f"{mila(m // 60)} h {m % 60} min" if m >= 60 else f"{m} min"


def segno(n):
    return f"+{mila(n)}" if n > 0 else f"−{mila(-n)}" if n < 0 else "0"


def cifre(d, periodo):
    """Le visite arrivano a oggi, minuti e iscritti all'ultimo giorno contato: ognuno si confronta coi suoi giorni prima, tanti quanti i suoi."""
    da, prima = finestra(d, periodo, ultimo(d))
    contate, poi = somma(d.giorni, da, ultimo(d))[0], somma(d.giorni, *prima)[0] if prima else None
    visite, meta = contate + coda(d), coda(d) and not d.adesso.interi       # a meta': la coda di qualche video manca, e il periodo prima si confronta coi soli giorni contati
    nome = PERIODI[periodo][0].lower()
    if not PERIODI[periodo][1]:
        accanto = [f"dal {gg(d.inizio, True)}"]
    elif poi is None:
        accanto = [f"il canale non ha ancora {'56 giorni' if periodo == '28' else 'due anni'}: niente confronto"] if ultimo(d) - timedelta(days=2 * PERIODI[periodo][1] - 1) < d.inizio else [""]
    else:
        accanto, pari = [(f"{mila(contate)} fino al {gg(d.fino)}, " if meta else "") + f"{mila(poi)} nei {nome} prima"], contate if meta else visite
        if min(pari, poi) >= POCHI and (piu := round((pari / poi - 1) * 100)):
            accanto[0] += f", {segno(piu)}%"
    ora = ["?"] * 2
    if d.fino:
        da, prima = finestra(d, periodo, d.fino)
        x, y = somma(d.giorni, da, d.fino)[1:], somma(d.giorni, *prima)[1:] if prima else None
        ora = [durata(x[0]), segno(x[1])]
        accanto += [f"fino al {gg(d.fino)}" + (f"; {f(v)} nei {nome} prima" if y else "") for f, v in zip((durata, segno), y or x)]
    else:
        accanto += ["YouTube non lo ha ancora contato", "YouTube non li ha ancora contati"]
    r = "".join(f'<div{" class=prima_cifra" if not i else ""}><dt>{n}</dt><dd><b>{v}</b>{f"<span>{x}</span>" if x else ""}</dd></div>'
                for i, (n, v, x) in enumerate(zip(("Visite", "Tempo guardato", "Iscritti"), (mila(visite), *ora), accanto)))
    return f'<dl class="cifre">{r}</dl>', visite


def spiega(d, periodo):
    """Da dove viene la coda e cosa manca."""
    n = coda(d)
    if not d.fino:
        r = "YouTube non ha ancora diviso le visite per giorno: lo fa due o tre giorni dopo. " if n else ""
    elif n:
        r = ("1 visita è arrivata" if n == 1 else f"{mila(n)} visite sono arrivate") + f" dal {gg(dal(d))} {adesso(d)}: YouTube non {"l'ha ancora divisa" if n == 1 else 'le ha ancora divise'} per giorno, nel grafico {'è' if n == 1 else 'sono'} una stima. "
    else:
        r = f"Visite contate fino al {gg(d.fino, True)}. " + (f"Dal {gg(dal(d))} {adesso(d)} i contatori dei video non sono saliti. " if d.adesso and d.adesso.interi else "")
    if not d.adesso:
        return r.strip()
    if d.adesso.vecchi:
        r += f"Dei video usciti prima del {gg(d.adesso.soglia)} mancano quelle " + (f"dopo il {gg(d.fino)}: " if d.fino else "ancora da contare: ") + ("il totale vero può essere un po' più alto. " if periodo == "tutto" or ultimo(d) != d.fino else f"nel totale ci sono i {PERIODI[periodo][0]} fino a lì{' e la stima dei giorni dopo' if n else ''}. ")
    if n := d.adesso.senza:
        r += f"Di {'un video' if n == 1 else f'{n} video'} YouTube non dice il contatore."
    return r.strip()


def voce(d, colonna, periodo, usciti):
    """Una colonna delle visite, per grafico() e la sua tabella: (nome, visite, scritta sotto, uscite, fumetto) e, se dentro c'e' una stima, (quanto, come dirlo, True se non si sa)."""
    i, f, nome, sotto, stimati = colonna
    v = somma(d.giorni, i, min(f, d.fino))
    n = sum(x or 0 for *_, x in stimati)
    tot, contati, x = v[0] + n, i <= d.fino, []
    if stimati and f == d.adesso.oggi and nome == tratto(i, f, True):      # oggi non e' finito; di notte in Italia e' gia' domani
        viva = adesso(d) == "a ora"
        oggi = viva and i == f == datetime.now(ROMA).date()
        nome += ", oggi, finora" if oggi else ", finora" if viva else f", fino {adesso(d)}"
        sotto = sotto if periodo != "28" else "oggi" if oggi else tratto(i, f)
    visite = lambda n: f"{mila(n)} {'visita' if n == 1 else 'visite'}"
    di_cui = f"di cui {mila(n)} {'stimata' if n == 1 else 'stimate'}"
    detto = f"{visite(tot)}, " + (durata(v[1]) if contati else "stima")
    if stimati:
        ignote = not n and not d.adesso.interi and not contati         # zero sui video che si sanno: degli altri non si sa
        detto = "Visite non ancora contate" if ignote else f"{visite(tot)}, {di_cui}" if contati else detto
        x = [n, "non ancora contate" if ignote else f"{di_cui}, dal {gg(stimati[0][0])} {adesso(d) if stimati[-1][1] == d.adesso.oggi else f'al {gg(stimati[-1][1])}'}" if contati else "stima", *([True] if ignote else [])]
    return nome, tot, sotto, [u for g, u in usciti if i <= g <= f], detto, *x


def in_tutto(d, periodo, visite):
    """I contatori dei video, uno per uno: quello del canale intero (viewCount di channels.list) resta indietro di giorni."""
    if "visite" not in d.canale:
        return ""
    quanti = f'{mila(d.canale.get("video"))} video' + (f' e {mila(d.canale["iscritti"])} iscritti' if "iscritti" in d.canale else "")
    if not d.adesso:
        return f'<p class="nota">Sul canale ci sono {quanti}. Il suo contatore, che resta indietro di qualche giorno, dice {mila(d.canale["visite"])} visite.</p>'
    r = f'Sul canale ci sono {quanti}. I contatori dei video, sommati, dicono {"almeno " if d.adesso.senza else ""}{mila(d.adesso.somma)} visite.'
    if periodo == "tutto" and visite > d.adesso.somma:
        r += " Il totale qui sopra è più alto perché conta anche i video cancellati e le visite che YouTube ha poi tolto."
    return f'<p class="nota">{r}</p>'


def canale(d, periodo, gettone, ferma, collegato=True):
    if not collegato and not (d and d.ora and d.inizio):
        return f"<p>{SCOLLEGATO}</p>"
    bottone = (f'<p class="nota">{SCOLLEGATO}</p>' if not collegato else f'<p class="nota">{t(ferma)}</p>' if ferma else f'<form method="post" action="/lettura"><input type="hidden" name="gettone" value="{gettone}"><button class="piano" name="cosa" value="statistiche">Aggiorna i numeri</button></form>')
    guasto = ""
    if d and d.guasto and collegato:
        guasto = f"<p class='allarme'>{GUASTI.get(d.guasto if isinstance(d.guasto, str) else '', 'La lettura dei numeri non è riuscita. Si riprova da solo fra qualche ora.')}" + (f" Qui sotto ci sono i numeri letti {quando(d.ora)}." if d.ora else "") + "</p>"
    if not d or not d.ora or not d.inizio:
        return f"""{guasto or "<p>I numeri del canale non sono ancora stati letti. L'operaio li chiede a YouTube da solo, circa ogni ora.</p>"}<div class="lancio">{bottone}</div>"""
    scelta = '<nav class="periodi" aria-label="Periodo">' + "".join(f'<a href="/numeri?periodo={k}"{" aria-current=true" if k == periodo else ""}>{n}</a>' for k, (n, _) in PERIODI.items()) + "</nav>"
    piede = f'<div class="piede"><p class="nota">Letti da YouTube {quando(d.ora)}. ' + (f"Giorno per giorno si arriva al {gg(d.fino, True)}: YouTube ci mette due o tre giorni. I suoi giorni cominciano verso le 9 di mattina, ora italiana." if d.fino else "") + f"</p>{bottone}</div>"
    if not d.fino and not coda(d):
        return f"{guasto}<p>YouTube non ha ancora nessun numero per questo canale: arrivano due o tre giorni dopo le prime visite.</p>{in_tutto(d, periodo, 0)}{piede}"
    da, _ = finestra(d, periodo, ultimo(d))
    testa, visite = cifre(d, periodo)
    dentro = [(g, n) for g, n in d.uscite if g >= da]
    r = f'{guasto}{scelta}{testa}<p class="nota">{spiega(d, periodo)}</p>'
    if visite < POCHI and periodo != "tutto":
        r += '<p class="nota">Sono numeri piccoli: qualche visita in più o in meno è un caso, non una tendenza.</p>'
    come = {"28": "Visite per giorno", "12": "Visite per settimana"}.get(periodo, "Visite nel tempo")
    if d.fino:
        r += f'<section><h2>{come}</h2>'
    if d.fino and visite:
        nuovi = [n for g, n in dentro if g > d.fino]
        sa, conto, a = d.adesso and (coda(d) or d.adesso.interi), "", d.adesso.oggi if d.adesso else d.fino
        stimati = [(max(i, da), f, n) for i, f, n in d.adesso.stime] if sa else [(dal(d), a, None)] if d.adesso and nuovi else []
        colonne_ = pezzi(da, a, periodo, stimati) if sa else pezzi(da, d.fino, periodo, []) + [(i, f, tratto(i, f, True), None, [(i, f, n)]) for i, f, n in stimati]
        if sa and coda(d):
            conto = f"Tratteggio: stima dai contatori dei video, dal {gg(dal(d))} {adesso(d)}." + "".join(f" {tratto(i, f).capitalize()} insieme: le letture non bastano a separarli." for i, f, *_, s in colonne_ if i < f and s and s[0][:2] == (i, f))
        elif stimati and not sa:
            conto = f"Dal {gg(dal(d))} {adesso(d)}: visite non ancora contate."
        r += grafico([voce(d, x, periodo, dentro) for x in colonne_],
                     f"{come}, dal {gg(da, True)} " + (adesso(d) if stimati else f"al {gg(d.fino, True)}"), ("Quando", "Visite", "Video usciti"),
                     lambda v: f'<tr><th scope="row">{t(v[0])}{f"<br><small>{v[6]}</small>" if v[5:] else ""}</th><td>{"?" if v[7:] else mila(v[1])}</td><td>{len(v[3]) or ""}</td></tr>', True, conto)
    elif d.fino:
        r += f"<p>Nessuna visita dal {gg(da)} al {gg(d.fino, True)}.</p>"
    r += "</section>" if d.fino else ""
    primi = d.video.get(periodo) or []
    if primi:
        massimo = max(v for _, _, v in primi)
        r += '<section><h2>I più visti</h2><ol class="primi">' + "".join(
            f'<li><a href="https://youtu.be/{i}" rel="noreferrer noopener" target="_blank">{t(str(n)) if n else "Video non più sul canale"}</a><b>{mila(v)}</b><progress max="{massimo}" value="{v}" aria-hidden="true"></progress></li>'
            for i, n, v in primi) + "</ol>" + (f'<p class="nota">Dei video usciti dal {gg(d.adesso.soglia)} si contano le visite fino {adesso(d)}, degli altri fino al {gg(d.fino)}.</p>' if d.adesso and d.adesso.vecchi and d.fino else "") + "</section>"
    return r + in_tutto(d, periodo, visite) + piede


def intelligenza(q):
    """Uso dell'AI contato da questo programma: 28 giorni, poi chiave per chiave."""
    c = q["conti"]
    if not c:
        return "<p>I conti non sono ancora pronti: ricarica fra qualche secondo.</p>"
    r, storia = "", c.get("storia") or {}
    fatti = storia.get("giorni") or {}
    if fatti:
        fine = date.fromisoformat(storia["fino"])
        voci = []
        for k in range(storia["quanti"] - 1, -1, -1):
            g = fine - timedelta(days=k)
            x = fatti.get(g.isoformat()) or {"testi": 0, "voce": 0, "token": 0, "usd": 0}
            voci.append((gg(g, True), x["testi"] + x["voce"], gg(g) if k % 7 == 0 else None, [], f"{mila(x['testi'])} {'testo' if x['testi'] == 1 else 'testi'}, {mila(x['voce'])} {'lettura' if x['voce'] == 1 else 'letture'} della voce\n{collegamenti.soldi(x['usd'])}", x))
        r += "<h3>Richieste per giorno</h3>" + grafico([v[:5] for v in voci], "Richieste all'AI negli ultimi 28 giorni", ("Quando", "Richieste", "Spesa stimata"),
                                                       lambda v, s={v[0]: v[5]["usd"] for v in voci}: f'<tr><th scope="row">{t(v[0])}</th><td>{mila(v[1])}</td><td>{collegamenti.soldi(s[v[0]])}</td></tr>')
    else:
        r += "<p>Nessuna richiesta all'AI negli ultimi 28 giorni.</p>"
    di = {x["id"]: x for x in q["collegamenti"]}
    chi = lambda v: collegamenti.TIPI.get(v["tipo"], "").lower().replace(" pc", " PC") + (f", {t('...' + di[v['id']]['ultime3'])}" if di.get(v["id"], {}).get("ultime3") else "") + (f", <b>{collegamenti.guasto(v['guasta'])}</b>" if v.get("guasta") else "")
    voce = lambda v, p: mila((v.get("voce") or {}).get(f"richieste_{p}", 0))
    chiavi = "".join(
        f'<tr><th scope="row"><a href="/collegamenti/{t(v["id"])}">{t(v["nome"])}</a> <small>{chi(v)}</small></th><td>{mila(v["oggi"]["richieste"])}</td><td>{mila(v["mese"]["richieste"])}</td><td>{voce(v, "mese")}</td><td>{"nel piano" if v["tipo"] == "abbonamento" else collegamenti.soldi(v["mese"]["spesa"])}</td>'
        f'<td>{collegamenti.soldi(v["mese"]["resta"]) if v["mese"]["resta"] is not None else "senza tetto" if v["tipo"] == "pagamento" else "limiti del piano" if v["tipo"] == "abbonamento" else "gratis"}</td></tr>' for v in c["chiavi"])
    riga = lambda nome, o, m, forte="": f'<tr{forte}><th scope="row">{nome}</th><td>{mila(o["richieste"])}</td><td>{mila(m["richieste"])}</td><td>{mila(m["voce"])}</td><td>{collegamenti.soldi(m["spesa"])}</td><td></td></tr>'
    via, tot = c.get("scollegate"), c.get("totale")
    if via and any(via["mese"].values()):
        chiavi += riga("Chiavi tolte", via["oggi"], via["mese"])
    if chiavi and tot:
        chiavi += riga("Totale", tot["oggi"], tot["mese"], ' class="totale"')
    if chiavi:
        r += f'<h3>Chiave per chiave</h3><div class="scorri"><table class="conti larga"><tr><th scope="col"></th><th scope="col">Testi oggi</th><th scope="col">Nel mese</th><th scope="col">Voce nel mese</th><th scope="col">Spesa del mese</th><th scope="col">Resta</th></tr>{chiavi}</table></div>'
    return r + f'<p class="nota">{collegamenti.STIMA}</p>'


def leggi_consigli():
    """Quello che ha scritto app/consigli.py, controllato. None se manca, non si legge o ha piu' di 30 giorni: oltre, i numeri altrui non si possono tenere."""
    try:
        d = leggi_json(USCITE / "consigli.json", 1 << 20)
    except Rotto:
        return None
    if not d:
        return None
    r = SimpleNamespace(ora=None, guasto=d.get("guasto"), miei=[], argomenti=[], andamento=[], idee=[], chi="", scritti=None, senza=d.get("senza"))
    numero = lambda x: x if type(x) is int and 0 <= x < 10 ** 12 else None
    testo = lambda x, n: STRANI.sub("", x)[:n] if isinstance(x, str) else ""

    def video(x):
        if not IDVIDEO.fullmatch(x["id"]) or not testo(x["titolo"], 200):
            raise ValueError
        return SimpleNamespace(id=x["id"], titolo=testo(x["titolo"], 200), canale=testo(x.get("canale"), 100), uscito=date.fromisoformat(x["uscito"]), quando=istante(x.get("quando")), secondi=numero(x.get("secondi")),
                               visite=numero(x.get("visite")), mi_piace=numero(x.get("mi_piace")), commenti=numero(x.get("commenti")))
    ora = d.get("ora")
    if type(ora) not in (int, float) or not 0 <= time.time() - ora < 30 * 86400:
        return r
    try:
        r.miei = [video(x) for x in d["miei"][:12]]
        r.argomenti = [(testo(a["q"], 100), [video(x) for x in a["video"][:6]]) for a in d["argomenti"][:3]]
        s = d.get("scritti")
        if (c := d.get("consigli")) and type(s) in (int, float) and 0 <= time.time() - s < 30 * 86400:
            r.scritti = s
            altri = {x.id: x for _, v in r.argomenti for x in v}
            r.andamento, r.chi = [y for x in c["andamento"][:3] if (y := testo(x, 400))], testo(d.get("chi"), 80)
            r.idee = [SimpleNamespace(titolo=testo(x["titolo"], 100), lungo=x["formato"] == "lungo", argomento=testo(x["argomento"], 600), perche=testo(x["perche"], 400), simile=altri.get(x["simile"]))
                      for x in c["idee"][:5]]
    except (ValueError, TypeError, KeyError, AttributeError):
        return SimpleNamespace(ora=None, guasto=d.get("guasto"))
    r.ora = ora
    return r


def lungo(s):
    if not s:
        return "?"
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


SENZA = {"meta": "Le idee non sono ancora pronte. Intanto ecco i numeri.",
         "chiave": "Le idee le scrive l'AI solo con una chiave che non costa, e adesso non ce n'è una pronta: <a href='/collegamenti'>Collegamenti</a>. Intanto ecco i numeri.",
         "risposta": "Questa volta l'AI non ha scritto le idee. Ecco i numeri: riprova più tardi.", "vuoto": "Sul canale non c'è ancora nessun video pubblico: i consigli partono da lì."}


def consigli(d, gettone, ferma):
    bottone = f'<p class="nota">{t(ferma)}</p>' if ferma else f'<form method="post" action="/lettura"><input type="hidden" name="gettone" value="{gettone}"><button class="piano" name="cosa" value="consigli">Aggiorna i consigli</button></form>'
    guasto = ""
    if d and d.guasto:
        g = d.guasto if d.guasto in ("collegare", "quota", "rete") else ""
        guasto = f"<p class='allarme'>{"YouTube non ha risposto. Si riprova da solo domani." if g == "rete" else GUASTI[g] if g else 'La lettura per i consigli non è riuscita. Si riprova da solo domani.'}" + (f" Qui sotto ci sono quelli di prima, {quando(d.ora)}." if d.ora else "") + "</p>"
    if not d or not d.ora:
        return f"""{guasto or "<p>Non sono ancora pronti. L'operaio li prepara da solo una volta alla settimana.</p>"}<div class="lancio">{bottone}</div>"""
    link = lambda x: f'<a href="https://youtu.be/{x.id}" rel="noreferrer noopener" target="_blank">{t(x.titolo)}</a>'
    r = guasto
    if d.idee:
        r += '<p class="nota">Questa volta l\'AI non ha scritto idee nuove: restano quelle di prima.</p>' if d.senza in ("risposta", "chiave") else ""
        r += "".join(f"<p>{t(x)}</p>" for x in d.andamento) + '<h3>Idee per i prossimi video</h3><ul class="idee">' + "".join(
            f'<li><h4>{t(x.titolo)}</h4><p>{t(x.argomento)}</p>' + (f'<p class="nota">{t(x.perche)}</p>' if x.perche else "") + (f'<p class="nota">Un video simile: {link(x.simile)}</p>' if x.simile else "")
            + f'<a class="bottone piano" href="/scrivi?{t(urlencode({"argomento": f"{x.titolo}. {x.argomento}", "formato": "lungo" if x.lungo else "short"}))}">Scrivi il copione{" lungo" if x.lungo else " dello Short"}</a></li>' for x in d.idee) + "</ul>"
        r += f'<p class="nota">Scritte da {t(d.chi)} {quando(d.scritti)}, guardando i numeri di quel momento. Sono idee, non promesse di visite: i fatti vanno controllati da te.</p>'
    else:
        r += f"<p>{SENZA.get(d.senza if isinstance(d.senza, str) else '', SENZA['risposta'])}</p>"
    if d.miei:
        r += '<h3>I tuoi ultimi video</h3><div class="scorri"><table class="conti larga"><tr><th scope="col">Video</th><th scope="col">Uscito</th><th scope="col">Durata</th><th scope="col">Visite</th><th scope="col">Mi piace</th><th scope="col">Commenti</th></tr>' + "".join(
            f'<tr><th scope="row">{link(x)}</th><td>{gg(x.uscito, True)}</td><td>{lungo(x.secondi)}</td><td>{forse(x.visite)}</td><td>{forse(x.mi_piace)}</td><td>{forse(x.commenti)}</td></tr>' for x in d.miei) + "</table></div>"
    pieni = [(q, v) for q, v in d.argomenti if v]
    if pieni:
        r += "<h3>Cosa esce su YouTube sui tuoi argomenti</h3>" + "".join(
            f'<h4>Ricerca: {t(q)}</h4><ul class="usciti">' + "".join(f'<li>{link(x)}<span><bdi>{t(x.canale)}</bdi>, {gg(x.uscito, True)}, {lungo(x.secondi)}, {forse(x.visite)} visite</span></li>' for x in v) + "</ul>" for q, v in pieni)
        r += '<p class="nota">Cercati in italiano fra gli usciti nei 60 giorni prima della lettura, nell\'ordine scelto da YouTube: se la lingua non è dichiarata può capitarne uno straniero. Le tendenze generali YouTube non le dà ai programmi, tranne musica, film e giochi.</p>'
    elif d.miei and not d.argomenti:
        r += '<p class="nota">I tuoi ultimi video sono brani musicali: per quelli non cerco video simili.</p>'
    elif d.miei:
        r += '<p class="nota">Sui tuoi argomenti YouTube non ha dato video recenti in italiano.</p>'
    return r + f'<div class="piede"><p class="nota">Letti da YouTube {quando(d.ora)}. «?» vuol dire che YouTube non dà il numero.</p>{bottone}</div>'


def pagina(req):
    periodo = req.query_params.get("periodo", "12")
    periodo = periodo if periodo in PERIODI else "12"
    q, ai = C.quadro(), collegamenti.quadro()
    ferma = C.ferma("statistiche", q)
    return C.mostra(req, f"""{in_cima(q, req.scope["gettone"])}<h1>Numeri</h1>{fascia(q, ai)}<section class="visite">{canale(leggi(), periodo, req.scope["gettone"], ferma, q["collegato"])}</section>{tiktok_pagina.numeri(ai, req.scope["gettone"], C.ferma("tiktok_numeri", q))}
<section id="consigli"><h2>Consigli</h2><p>Il report, le idee per i prossimi video e cosa esce sui tuoi argomenti stanno nella sezione <a href="/consigli">Consigli</a>.</p></section>
<section id="ai"><h2>Uso dell'AI</h2>{intelligenza(ai)}</section>""")


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/numeri", pagina)]
