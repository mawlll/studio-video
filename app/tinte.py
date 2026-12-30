"""Il colore della barretta accanto al titolo, dall'argomento del video. Parole contate, niente AI: stesso copione, stesso colore."""
import re

GIALLO = "#ffb000"                                       # quando nessun argomento si riconosce
# colori abbastanza chiari da vedersi sul fondo scuro e sulle foto
TINTE = (
    ("#a8642c", r"caff[eè]|cioccolat\w*|cacao|moka|espresso|cappuccino|cannella|nocciol\w*|caramell\w*|coffee|chocolate"),
    ("#4caf50", r"prat[oi]|erba|giardin\w*|piant[ae]|foglie?|bosco|boschi|forest[ae]|ort[oi]|natura|alber[oi]|bonsai|basilico|menta|garden\w*|plants?|grass"),
    ("#a3a39c", r"cemento|calcestruzzo|costruzion\w*|costruire|muratur\w*|mur[oi]|cantier\w*|edil\w*|matton[ei]|intonaco|ristruttur\w*|concrete"),
    ("#2f9fe0", r"mare|oceano|acqua|piscin\w*|lag[oh]i?|fium[ei]|piogg\w*|pesc[ai]\w*|acquari\w*|water|ocean"),
    ("#e8553d", r"pomodor\w*|peperoncin\w*|fragol\w*|cilieg\w*|fuoco|camin[oi]|griglia|barbecue|brace|ragù|sugo"),
    ("#f2d230", r"limon[ei]|banan[ae]|camomilla|miele|uov[ao]|sole|estate|mais|zafferano|lemon"),
    ("#f58220", r"aranc\w*|carot\w*|zucc[ah]\w*|autunno|tramonto|albicocc\w*"),
    ("#9b6bd6", r"lavanda|uva|vino|melanzan\w*|viol[ae]|fior[ei]|wine"),
    ("#c99a5b", r"legno|falegnam\w*|pane|pizza|farina|impasto|biscott\w*|sabbia|wood"),
    ("#8fb3c9", r"neve|ghiaccio|inverno|freddo|frigo\w*|snow|ice"),
    ("#4f7df3", r"computer|pc|software|internet|telefon\w*|smartphone|windows|linux|android|programm\w*|tecnologi\w*"),
)
TINTE = tuple((c, re.compile(rf"(?<!\w)(?:{p})(?!\w)", re.I)) for c, p in TINTE)


def di(d):
    """`colore` scritto nel copione vince. Il titolo pesa dieci volte il resto: e' l'argomento."""
    if d.get("colore"):
        return d["colore"]
    scene = [s for s in d.get("scene") or [] if isinstance(s, dict)]
    testo = " ".join(str(x) for s in scene for k in ("titolo", "sotto", "voce", "punti") for x in (s[k] if isinstance(s.get(k), list) else [s.get(k) or ""]))
    titolo = str(d.get("titolo") or "")
    punti, colore = max(((10 * len(r.findall(titolo)) + len(r.findall(testo)), c) for c, r in TINTE), key=lambda x: x[0])      # pari: il primo dell'elenco
    return colore if punti else GIALLO
