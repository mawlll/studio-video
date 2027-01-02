"""La chiave di Buffer scade (al massimo dopo un anno) e la sua API non dice quando. La data: quella scritta nella scheda del collegamento;
se non c'e', il giorno in cui la chiave e' stata incollata piu' un anno. Si legge solo il quadro dell'operaio: mai la chiave."""
from datetime import date, datetime
from zoneinfo import ZoneInfo
from comune import ESITI, Rotto, chiave_buffer, leggi_json

ROMA, PREAVVISO = ZoneInfo("Europe/Rome"), 30


def di(v, oggi=None):
    """(data, giorni che restano, True se stimata) per un collegamento a Buffer, o None."""
    stimata = False
    try:
        d = date.fromisoformat(v["scade"])
    except (KeyError, TypeError, ValueError):
        try:
            d, stimata = datetime.fromtimestamp(v["creata"], ROMA).date(), True
            d = d.replace(year=d.year + 1, day=28 if (d.month, d.day) == (2, 29) else d.day)
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            return None
    return d, (d - (oggi or datetime.now(ROMA).date())).days, stimata


def data(d):
    return f"{d.day}/{d.month}/{d.year}"


def frase(v, oggi=None):
    """HTML per la riga e la scheda in Collegamenti: la data, e da 30 giorni prima un avviso."""
    x = di(v, oggi)
    if not x:
        return ""
    d, restano, stimata = x
    circa = " (circa: un anno da quando l'hai incollata)" if stimata else ""
    if restano > PREAVVISO:
        return f"La chiave scade il {data(d)}{circa}."
    if restano < 0:
        return f'<span class="stato controllare">Scaduta</span> La chiave è scaduta il {data(d)}{circa}: fanne una nuova in Buffer e collegala.'
    quando = "oggi" if not restano else "domani" if restano == 1 else f"fra {restano} giorni"
    return f'<span class="stato controllare">Scade presto</span> La chiave scade {quando}, il {data(d)}{circa}: fanne una nuova in Buffer e collegala.'


def allarme(oggi=None):
    """Nella testa delle pagine, dove gia' si dice cosa c'e' da guardare. Solo negli ultimi 30 giorni, e dopo."""
    try:
        voci = (leggi_json(ESITI / "collegamenti.json", 4 << 20) or {}).get("collegamenti") or []
        i = chiave_buffer(voci)
        v = next((v for v in voci if v["id"] == i), None)
    except (Rotto, AttributeError, KeyError, TypeError):
        return ""
    x = v and di(v, oggi)
    if not x or x[1] > PREAVVISO:
        return ""
    d, restano, stimata = x
    cosa = f"è scaduta il {data(d)}: gli Short non vanno più su TikTok né su Instagram" if restano < 0 else f"scade {'oggi' if not restano else 'domani' if restano == 1 else f'fra {restano} giorni'}, il {data(d)}"
    return f"<p class='allarme'><b>TikTok:</b> la chiave di Buffer {cosa}{' (data stimata)' if stimata else ''}. <a href='/collegamenti/{i}'>Rinnovala</a>.</p>"
