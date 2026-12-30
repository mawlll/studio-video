"""«Claude, abbonamento», «Gemini, abbonamento» e «ChatGPT, abbonamento»: il programma originale col piano dell'utente, ognuno in un contenitore suo. L'accesso si fa solo dal PC, col flusso
di Anthropic, di Google o di OpenAI: questa pagina non lo chiede, non lo riceve e non lo vede. Sa solo quello che dice esiti/collegamenti.json, alle voci «piano» e «piani»."""
from datetime import datetime
from html import escape as t
from pagine import ROMA, comando

FATTI = {"collegato": "Collegato", "no": "Non collegato", "scaduto": "Accesso scaduto", "limite": "Limite del piano raggiunto", "spento": "Collegato, ma spento", "altro": "Non è un abbonamento", "guasto": "Non risponde"}
ID, GEMINI, CHATGPT = "claude-piano", "gemini-piano", "codex-piano"
PIANI = {
    ID: {
        "servizio": "claude_piano", "accanto": "claude", "nome": "Claude, abbonamento", "voce": "Piano Claude", "di": "Claude", "programma": "Claude Code", "comando": "claude",
        "per": "Testi. Usa il piano Claude che hai già, con gli stessi limiti di Claude Code.",
        "limiti": "Consuma gli stessi limiti di Claude Code e delle chat: se li finisci qui, sono finiti anche lì.",
        "resta": "Quanto resta del piano non si sa: si vede in Claude Code e su claude.ai.",
        "extra": "Se nel tuo conto sono accesi i crediti d'uso extra, oltre il limite Anthropic può farti pagare: si spengono in claude.ai, Impostazioni, Utilizzo. Qui, al primo segno di crediti usati, ci si ferma fino alla ripresa: quella richiesta però può essere già pagata.",
        "scrivi": "", "avvisi": [],
        "serve": "Serve un abbonamento Claude tuo, di quelli che comprendono Claude Code. Ognuno collega il suo: non si presta e non si rivende.",
        "mai": "Non passa mai da solo a «Claude, a consumo», né il contrario.",
        "passi": ["La prima volta scarica Claude Code dal sito di Anthropic, circa 350 MB.",
                  "Compare un indirizzo di Anthropic: aprilo nel browser, entra col conto dell'abbonamento e autorizza.", "Se il sito ti dà un codice, incollalo nel terminale, mai qui."],
        "tiene": "Questa pagina non ti chiederà mai la password, il codice o il gettone di Claude. L'accesso lo conserva Claude Code in una cartella che la pagina non vede.",
        "revoca": "L'accesso sparisce dal PC. Si può anche revocare da claude.ai, nelle impostazioni del conto.",
        "chiave": 'Vuoi invece pagare a consumo con una chiave? <a href="/collegamenti/nuovo/claude">Claude, a consumo</a>.'},
    GEMINI: {
        "servizio": "gemini_piano", "accanto": "gemini", "nome": "Gemini, abbonamento", "voce": "Piano Gemini", "di": "Gemini", "programma": "Antigravity", "comando": "gemini",
        "per": "Testi. Usa il tuo conto Google, gratuito o con Google AI Pro o Ultra, con gli stessi limiti di Antigravity.",
        "limiti": "Consuma gli stessi limiti di Antigravity: se li finisci qui, sono finiti anche lì.",
        "resta": "Quanto resta è nella pagina dell'abbonamento, quando Google lo dice.",
        "extra": "I crediti a pagamento di Google qui sono tenuti spenti, e si ricontrolla a ogni avvio: a limite finito ci si ferma e si aspetta.",
        "scrivi": " Google può usare testi e risposte per migliorare i suoi prodotti, e delle persone possono leggerli.",
        "avvisi": ["<b>Google può usare testi e risposte per migliorare i suoi prodotti, e delle persone possono leggerli.</b> Niente dati personali o riservati. Si può chiedere di no nel tuo conto, da Antigravity: alla voce «Enable Telemetry» delle impostazioni.",
                   "L'abbonamento fa solo i testi: la voce dei video resta con le chiavi Gemini."],
        "serve": "Serve un conto Google personale tuo, da maggiorenne, non di lavoro o di scuola: gratuito, Google AI Pro o Ultra. Uno solo: non si presta, non si rivende e non se ne mettono insieme due.",
        "mai": "Non passa mai da solo a «Gemini, con chiave», né il contrario.",
        "passi": ["La prima volta scarica Antigravity CLI dal sito di Google, circa 130 MB.",
                  "Compare un indirizzo di Google: aprilo nel browser, entra col tuo conto e autorizza.", "Il sito ti dà un codice: incollalo nel terminale, mai qui. Se poi chiede quale piano, scrivi il suo numero."],
        "tiene": "Questa pagina non ti chiederà mai la password, il codice o il gettone di Google. L'accesso lo conserva Antigravity in una cartella che la pagina non vede.",
        "revoca": "L'accesso sparisce dal PC. Si può anche revocare da myaccount.google.com, alla voce delle app collegate.",
        "chiave": 'Vuoi invece usare una chiave, anche gratuita, o fare la voce? <a href="/collegamenti/nuovo/gemini">Gemini, con chiave</a>.'},
    CHATGPT: {
        "servizio": "codex_piano", "accanto": "openai", "nome": "ChatGPT, abbonamento", "voce": "Piano ChatGPT", "di": "ChatGPT", "programma": "Codex", "comando": "codex",
        "per": "Testi. Usa il piano ChatGPT che hai già, con gli stessi limiti di Codex.",
        "limiti": "Consuma gli stessi limiti di Codex: se li finisci qui, sono finiti anche lì.",
        "resta": "Quanto resta è nella pagina dell'abbonamento, quando OpenAI lo dice.",
        "extra": "Crediti: finito il piano, OpenAI può usare da sola i crediti che hai già sul conto e non c'è un'impostazione che lo impedisca. Qui, prima di ogni richiesta, si legge quanto resta: a piano finito (con crediti sul conto, già al 95%) non parte niente. Una richiesta lunga partita poco prima può usarne lo stesso: per stare sicuri, non tenere crediti sul conto e spegni la ricarica automatica.",
        "scrivi": " Vale quello che hai scelto in ChatGPT sull'uso dei tuoi dati.",
        "avvisi": ["OpenAI consiglia una chiave API per i lavori automatici. Il suo «app-server», che si usa qui, lo permette ai programmi installati da sé e a uso proprio, <b>mai per servizi commerciali o ospitati per altri</b>: non aprire questa dashboard ad altre persone col tuo piano.",
                   "L'abbonamento fa solo i testi: immagini e voce restano con le chiavi."],
        "serve": "Serve un conto ChatGPT tuo con un piano che comprende Codex, e nelle impostazioni di sicurezza di ChatGPT l'accesso «con codice del dispositivo» acceso. Ognuno collega il suo: non si presta e non si rivende.",
        "mai": "Non passa mai da solo a «OpenAI», con chiave e a consumo, né il contrario.",
        "passi": ["La prima volta scarica Codex CLI dalle versioni ufficiali di OpenAI su GitHub, circa 130 MB.",
                  "Compaiono un indirizzo di OpenAI e un codice: apri l'indirizzo nel browser, entra col tuo conto e scrivi lì il codice.", "Il codice vale pochi minuti e serve solo a questo: non darlo a nessuno."],
        "tiene": "Questa pagina non ti chiederà mai la password, il codice o il gettone di ChatGPT. L'accesso lo conserva Codex in una cartella che la pagina non vede.",
        "revoca": "L'accesso sparisce dal PC. Si può anche chiudere ogni accesso dalle impostazioni di sicurezza di ChatGPT.",
        "chiave": 'Vuoi invece pagare a consumo con una chiave? <a href="/collegamenti/nuovo/openai">OpenAI, con chiave</a>.'},
}
SERVIZI = {p["servizio"]: i for i, p in PIANI.items()}


def di(q, i):
    """A che punto e' quel piano, come l'ha letto l'operaio."""
    return q.get("piano") if i == ID else (q.get("piani") or {}).get(i)


def nome(i):
    return PIANI[i]["nome"] if i in PIANI else "Abbonamento"


def riparte(p):
    """«, riparte alle 15:45»; vuoto se il servizio non l'ha detto."""
    x = (p or {}).get("riprende")
    if not x or p.get("accesso") != "limite":
        return ""
    return ", riparte " + orario(x)


def orario(x):
    d = datetime.fromtimestamp(x, ROMA)
    return ("" if d.date() == datetime.now(ROMA).date() else f"il {d.day}/{d.month} ") + f"alle {d:%H:%M}"


def come(p):
    return FATTI.get((p or {}).get("accesso"), FATTI["no"]) + riparte(p)


def sano(p):
    return (p or {}).get("accesso") == "collegato"


def spunta(p):
    """Per «Quale servizio?»: verde solo se si puo' usare adesso; niente se non e' mai stato collegato."""
    return "" if not p or p["accesso"] == "no" else f'<em class="gia{"" if sano(p) else " rotta"}">{come(p)}</em>'


def scelta(q, i):
    """La riga di «Quale servizio?»."""
    x = PIANI[i]
    return f'<li><a href="/collegamenti/nuovo/{x["servizio"]}"><b>{x["nome"]}</b><span>{x["per"]}</span>{spunta(di(q, i))}</a></li>'


def frase(p, i=ID):
    """Che cosa fare, in una riga."""
    a, x = (p or {}).get("accesso"), PIANI[i]
    return {"collegato": "Pronto a scrivere.", "limite": f"Fino ad allora {x['di']} col piano non scrive. Se il limite si alza prima, basta riprovare." if riparte(p) else "Quando riparte non è stato detto: riprova più tardi.",
            "scaduto": "Va rifatto l'accesso dal PC.", "spento": "Il suo contenitore non risponde: si riaccende dal PC.", "guasto": f"{x['programma']} non risponde: si rimette a posto dal PC.",
            "altro": f"{x['programma']} è entrato con un conto a consumo, quindi da qui non parte niente. Esci e rientra scegliendo l'abbonamento."}.get(a, "Si collega dal PC, una volta sola.")


def quanto(p):
    """Quanto resta e quali modelli, se il programma li dice (Antigravity e Codex si', e senza consumare)."""
    if not p or p.get("accesso") not in ("collegato", "limite"):
        return ""
    r = "".join(f"<li>{ {'5 ore': 'Limite ogni 5 ore', 'settimana': 'Limite della settimana'}.get(x['nome'], 'Altro limite') }: resta il {int(x['resta'])}%{f', riparte {orario(x['riprende'])}' if x.get('riprende') else ''}</li>" for x in p.get("quota") or [])
    m = p.get("modelli") or []
    return (f"<section><h2>Quanto resta</h2><ul class='punti_'>{r}</ul></section>" if r else "") + (f"<section><h2>Modelli del tuo piano</h2><p>{', '.join(t(x) for x in m)}</p></section>" if m else "")


def note(i):
    """Sotto i conti."""
    return [PIANI[i]["limiti"] + " " + PIANI[i]["resta"], PIANI[i]["extra"], *PIANI[i]["avvisi"]] if i in PIANI else []


def comandi(cosa="", i=ID):
    c = PIANI[i]["comando"]
    return comando(f".\\avvia.ps1 {c}{cosa}") + "<p class='nota'>Su Linux e Mac:</p>" + comando(f"bash avvia.sh {c}{cosa}")


def guida(req, C, q, i=ID):
    """La pagina di un abbonamento: nessun campo da riempire, apposta."""
    p, g, x = di(q, i), req.scope["gettone"], PIANI[i]
    dentro = any(v["id"] == i for v in q["collegamenti"])
    prova = f'<form method="post" action="/collegamenti/azione"><input type="hidden" name="gettone" value="{g}"><input type="hidden" name="chi" value="{i}"><button name="cosa" value="prova">Prova</button></form><a class="bottone piano" href="/collegamenti/{i}">Conti e modelli</a>' if dentro else ""
    avvisi = "".join(f"<li>{y}</li>" for y in x["avvisi"])
    passi = "".join(f"<li>{y}</li>" for y in x["passi"]).replace("</li>", "</li>\n", 1)
    return C.mostra(req, f"""<p class="indietro"><a href="/collegamenti/nuovo">Scegli un altro servizio</a></p><h1>{x["nome"]}</h1>
<p class="segni"><span class="stato {'pronto' if sano(p) else 'controllare' if p and p['accesso'] != 'no' else ''}">{come(p)}</span></p><p>{frase(p, i)}</p><div class="fila bottoni">{prova}</div>{quanto(p)}
<div class="prima"><h2>Prima di cominciare</h2><ul class="punti_">{avvisi}<li>{x["serve"]}</li><li>{x["limiti"]}</li><li>{x["extra"]}</li>
<li>{x["mai"]}</li></ul></div>
<h2>Come si collega</h2><ol class="istruzioni"><li>Sul PC apri un terminale nella cartella di questo programma e lancia:{comandi(i=i)}</li>{passi}<li>Torna su questa pagina: entro un minuto dice «Collegato».</li></ol>
<p>{x["tiene"]}</p>
<h2>Come si scollega</h2><p>{x["revoca"]}</p>{comandi(" esci", i)}
<p class="nota">Aggiornato all'ultima lettura dell'operaio. <a href="/collegamenti/nuovo/{x["servizio"]}">Ricarica</a>. {x["chiave"]}</p>""")
