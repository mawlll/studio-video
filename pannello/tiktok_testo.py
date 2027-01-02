"""Le parole per TikTok: quali scene restano nella copia e il testo che va sotto il video. Solo testo: niente file, niente rete, niente segreti.
Questo file sta UGUALE in app/ (chi prepara e chi manda) e in pannello/ (l'anteprima della pagina): cambiarne uno e' cambiare l'altro, e tests/collaudo_pannello.py lo controlla."""
import re

TESTO, HASHTAG = 2200, 5
SECONDI = 3, 180                                         # tre minuti vanno a ogni account TikTok; di piu' solo ad alcuni
SEGUIMI = {"it": "Seguimi per il prossimo video.", "en": "Follow for the next video.", "es": "Sígueme para el próximo vídeo.", "fr": "Suis-moi pour la prochaine vidéo.",
           "de": "Folge mir für das nächste Video.", "pt": "Segue-me para o próximo vídeo."}
# «iscriviti» da solo o al canale, non «iscriviti al corso»; «subscribe», non «subscribe to a topic» ne' «client.subscribe()»
INVITO = re.compile(r"(?i)\biscriv(?:iti|etevi|erti|ervi)\b(?!\W+(?:a|al|all|alla|alle|agli|ai)\b(?!\W+(?:\w+\W+)?(?:canal|youtube)))|\b(?:attiv|clicc|tocc|prem|accend)\w*\W+(?:\w+\W+){0,2}campanell|"
                    r"(?<![.\w])subscribe\b(?!\(| to (?!my\b|our\b|this\b|the channel))|\bsuscr[ií]b|\babonne(?:z-vous|-toi)\b|\babonnier(?:e|t|en)?\b|\binscreva|\bsubscrev[ea]\b")
FRASI = re.compile(r"(?<=[.!?…])\s+|\n+")

# nella scena d'invito finale, accanto all'invito: la frase sul prossimo («Così il prossimo faro sarà più semplice», il formato di app/ai.py), un saluto, il «mi piace».
# Sono frasi intere e corte: tutto il resto e' contenuto del video, e non si butta
SALUTO = re.compile(r"(?i)[\W_]*(?:"
                    r"(?:e )?(?:così|cosi'|that way|this way|así|comme ça|ainsi|assim|so (?=the next|your next|wird|klappt)|dann|damit)\b[^.!?…]{0,90}?\b(?:prossim[oa]|next|próxim[oa]|prochaine?|nächste[rns]?)\b(?!\s+(?:passo|step|paso|pas\b|schritt))[^.!?…]{0,90}|"
                    r"(?:grazie|ciao|a presto|alla prossima|al prossimo|ci vediamo|ci sentiamo|(?:ti|vi) aspetto|(?:ti|vi) è piaciuto|thanks|thank you|see you|bye|did you enjoy|gracias|hasta|nos vemos|te espero|te ha gustado|"
                    r"merci|à bientôt|danke|bis bald|bis zum|bis dann|tschüs|obrigad[oa]|até|gostaste|gostou)\b[^.!?…]{0,60}|"
                    r"(?:e )?(?:metti|mettete|lascia|lasciate|leave|drop|dale|dadle|deja|mettez|laissez|gib|lass|deixa|deixe)\b[^.!?…]{0,30}?(?:mi piace|\blike\b|me gusta|j['’]aime|daumen|\bgosto\b)[^.!?…]{0,25}"
                    r")[.!?…»”\"]*")


class Storto(Exception):
    """Perche' cosi' non si puo' mandare, da dire a chi legge."""


def _scritte(s):
    return [x for k in ("titolo", "sotto", "codice", "scritta") if isinstance(x := s.get(k), str)] + list(s.get("punti") or [])


def invita(s):
    """La scena ha un invito a iscriversi, scritto o detto."""
    return any(INVITO.search(x) for x in _scritte(s) + FRASI.split((s.get("voce") or "").strip()))


def inviti(scene):
    """(scene da tenere, numeri di quelle tolte). Si toglie una scena che invita e basta. Se l'invito sta dentro altro la scena va com'e' (scelta del proprietario): tagliare a meta' una frase letta non si puo'."""
    tieni, tolte = [], []
    for i, s in enumerate(scene, 1):
        frasi = [x for x in FRASI.split((s.get("voce") or "").strip()) if x]
        dice = [bool(INVITO.search(x)) for x in frasi]
        if not invita(s):
            tieni.append(s)
        elif all(dice) and (dice or not s.get("audio")) or i == len(scene) and _finale(s, frasi, dice):
            tolte.append(i)
        else:
            tieni.append(s)
    if not tieni:
        raise Storto("tolti gli inviti a iscriversi non resta nessuna scena")
    return tieni, tolte


def _finale(s, frasi, dice):
    """L'ultima scena e' quella «sua» dell'invito: l'invito e' scritto nel titolo o sotto, si sente a voce, e intorno ci sono solo saluti."""
    return (s.get("tipo") == "titolo" and not s.get("figura") and not s.get("punti") and not s.get("codice") and any(isinstance(x := s.get(k), str) and INVITO.search(x) for k in ("titolo", "sotto"))
            and any(dice) and all(d or len(f.split()) <= 18 and SALUTO.fullmatch(f.strip()) for f, d in zip(frasi, dice)))


def taglia(t, n):
    """Come app/tg.py: si conta in unita' UTF-16, un'emoji ne vale due."""
    return t.encode("utf-16-le")[:2 * n].decode("utf-16-le", "ignore")


def liscio(x, togli=False):
    """Senza hashtag in mezzo al testo: resta la parola. Gli indirizzi non si toccano: un # tolto li rompe. `togli`: «#shorts» e «#youtube» vanno via interi."""
    x = re.sub(r"(?i)[ \t]*(?<!\S)#(?:shorts?|youtube\w*)\b", "", x) if togli else x
    return re.sub(r"\S+", lambda m: m[0] if "://" in m[0] else re.sub(r"#(?=\w)", "", m[0]), x)


def testo(d):
    """Titolo, descrizione, «seguimi», hashtag, crediti delle immagini. I crediti li chiede la licenza: si accorcia la descrizione, mai loro.
    `blocchi`: (prima, dopo) di «Descrizioni» per TikTok; nemmeno quelli si tagliano."""
    lungo = lambda x: len(x.encode("utf-16-le")) // 2
    intero = lambda x: re.sub("[\ud800-\udfff]", "", x)      # mezzi caratteri: non si possono nemmeno mandare
    titolo, corpo, crediti = liscio(intero(d["titolo"]), True).strip(), intero(d["descrizione"]), ""
    if m := re.search(r"(?:^|\n\n)((?:Immagini|Images):\n[\s\S]+)$", corpo):
        corpo, crediti = corpo[:m.start()], m[1]
    etichette = list(dict.fromkeys(x.lower() for x in re.findall(r"(?<!\S)#(\w+)", corpo) + [re.sub(r"\W", "", t) for t in d["tag"]]
                                   if 1 < len(x) <= 30 and not re.search(r"(?i)youtube|shorts?$|^\d+$", x)))
    rete = d.get("rete") or "TikTok"                          # lo stesso testo va sotto i Reel di Instagram
    prima, dopo = d.get("blocchi") or ((), ())
    nei = []
    if rete == "Instagram":                                   # ne accetta 5 in tutto: contano anche quelli scritti nei blocchi
        nei = [h.lower() for x in (*prima, *dopo) for p in x.split() if "://" not in p for h in re.findall(r"(?<![\w&])#(\w+)", p) if not h.isdigit()]
        if len(nei) > HASHTAG:
            raise Storto(f"i blocchi di «Descrizioni» per Instagram hanno {len(nei)} hashtag: ne accetta al massimo {HASHTAG}. Toglierne qualcuno")
    etichette = [x for x in etichette if x not in nei][:HASHTAG - len(nei)]
    righe = [" ".join(x for x in FRASI.split(r) if not INVITO.search(x) and not re.search(r"(?i)youtu\.be|youtube\.com", x))
             for r in corpo.splitlines() if not re.match(r"\s*\d+:\d\d", r) and not re.fullmatch(r"\s*(?:#\w+\s*)+", r)]      # via capitoli e righe di soli hashtag
    corpo = re.sub(r"\n{3,}", "\n\n", liscio("\n".join(righe), True)).strip()
    fondo = "\n\n".join(x for x in (SEGUIMI.get((d["lingua"] or "it")[:2], SEGUIMI["en"]), " ".join("#" + x for x in etichette), liscio(crediti)) if x)
    posto = TESTO - lungo(titolo) - lungo(fondo) - sum(lungo(x) + 2 for x in (*prima, *dopo)) - 4
    if posto < 0:
        if prima or dopo:
            raise Storto(f"i blocchi di «Descrizioni» per {rete}, con titolo e crediti, non stanno nei 2200 caratteri: accorciarli")
        raise Storto(f"i crediti delle immagini non stanno nei 2200 caratteri di {rete}: togliere qualche immagine")
    if lungo(corpo) > posto:
        corpo = taglia(corpo, max(0, posto - 1)).rsplit(None, 1)[0].rstrip() + "…" if posto > 20 else ""
    return "\n\n".join(x for x in (*prima, titolo, corpo, *dopo, fondo) if x)
