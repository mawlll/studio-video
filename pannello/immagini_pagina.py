"""«Immagini e clip» in Collegamenti: i servizi con chiave e le fonti senza chiave, gia' accese, ognuna col suo interruttore. Le regole d'uso di ogni fonte stanno in guide_servizi/."""
import asyncio
from starlette.exceptions import HTTPException

# servizio con chiave: cosa da', se chiede di citare
CON_CHIAVE = {"pixabay": "Foto e clip. Il nome di Pixabay va in descrizione da solo.", "coverr": "Clip, anche verticali. Vuole essere citato: la riga va in descrizione da sola.",
              "pexels": "Foto e clip. Chiavi nuove sospese da Pexels: solo se ne hai già una."}
LIBERE = {"commons": ("Wikimedia Commons", "Foto e clip. L'autore va citato quando la licenza lo chiede: la riga va in descrizione da sola."),
          "openverse": ("Openverse", "Solo foto, al massimo 10 ricerche al giorno. L'autore va citato quando la licenza lo chiede: la riga va in descrizione da sola. "
                                     "La licenza la dichiara chi pubblica la foto. Queste ricerche usano Openverse, che non approva né controlla questo programma.")}
MUTI = {"telegram", *CON_CHIAVE}                         # come app/chiavi.py: non scrivono testi


def gruppo(q, gettone, righe):
    """`righe` = le chiavi di immagini gia' messe, HTML pronto."""
    accese, r = q.get("fonti") if isinstance(q.get("fonti"), dict) else {}, ""
    for k, (nome, cosa) in LIBERE.items() if accese else ():          # senza il quadro dell'operaio non si sa se sono accese: non si dice
        si = accese.get(k, True) is True
        r += (f'<li><h3>{nome}</h3><p class="segni"><span class="stato{" pronto" if si else ""}">{"Già attivo, senza chiave" if si else "Spento"}</span></p><p>{cosa}</p>'
              f'<form method="post" action="/collegamenti/fonte"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="fonte" value="{k}">'
              f'<button name="accesa" value="{"no" if si else "si"}" class="piano">{"Spegni" if si else "Accendi"} {nome}</button></form></li>')
    if accese:
        si, chiave = accese.get("controllo", True) is True, any(v["servizio"] == "gemini" and v["tipo"] == "gratuita" for v in q["collegamenti"])
        r += (f'<li id="controllo"><h3>Controllo con l\'AI</h3><p class="segni"><span class="stato{" pronto" if si and chiave else ""}">{"Spento" if not si else "Acceso" if chiave else "Acceso, ma manca una chiave Gemini gratuita"}</span></p>'
              '<p>Prima di scegliere un\'immagine, Gemini ne guarda la miniatura: dice cosa ci vede e dà un voto. Entra solo se mostra quello che dice la scena, o almeno l\'oggetto del video, senza marchi leggibili né volti riconoscibili. Se no cerco ancora con altre parole; al peggio riuso un\'immagine già buona dello stesso video, tagliata diversa, e la pagina lo dice. '
              'La miniatura, il titolo del video e le parole della scena vanno a Google. Si usano solo le tue chiavi Gemini gratuite, mai quelle a pagamento, con una richiesta per più immagini. '
              'Serve solo a controllare: niente addestramento, niente immagini generate. Se le richieste di oggi sono finite, e nel video non c\'è ancora nessuna immagine buona, mi fermo prima di montare e ti avviso: riprovi quando tornano, o metti una foto tua. Se è spento o manca la chiave si va avanti senza, e la pagina del video lo dice.</p>'
              f'<form method="post" action="/collegamenti/fonte"><input type="hidden" name="gettone" value="{gettone}"><input type="hidden" name="fonte" value="controllo">'
              f'<button name="accesa" value="{"no" if si else "si"}" class="piano">{"Spegni" if si else "Accendi"} il controllo</button></form></li>')
    return (f'<section id="immagini"><h2>Immagini e clip</h2><p>Foto e riprese gratuite da mettere dietro le scene. Si cerca in tutte quelle accese e vince la più adatta; una che non risponde si salta.</p>'
            f'<ul class="chiavi">{righe}{r}</ul><p><a href="/collegamenti/nuovo#immagini">Aggiungi un servizio con chiave</a>: più scelta, soprattutto di clip verticali.</p></section>')


def scelte(servizi, gia, chiavette):
    return ('<h2 id="immagini">Per le immagini e le clip</h2><ul class="scelte">' + "".join(f'<li><a href="/collegamenti/nuovo/{k}"><b>{servizi[k]["nome"]}</b><span>{x}</span>{gia(k)}</a>{chiavette(k)}</li>' for k, x in CON_CHIAVE.items())
            + "</ul><p class='nota'>Senza chiave funzionano già Wikimedia Commons e Openverse: <a href='/collegamenti#immagini'>eccoli</a>.</p>")


def rotta(manda):
    async def fonte(req):
        m = req.scope["modulo"]
        if m.get("fonte") not in (*LIBERE, "controllo") or m.get("accesa") not in ("si", "no"):
            raise HTTPException(404)
        return await asyncio.to_thread(manda, req, "fonte", {"fonte": m["fonte"], "accesa": m["accesa"] == "si"})
    return fonte
