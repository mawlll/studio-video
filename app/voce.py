"""voce <progetto> | --credito: testi delle scene -> progetti/<nome>/voce/<impronta>.wav con Gemini TTS.
Unico servizio che vede le chiavi. Un testo gia' letto non si rilegge: la quota gratuita e' di poche richieste al giorno."""
import array, base64, fcntl, hashlib, http.client, json, os, re, signal, struct, subprocess, sys, time, urllib.error, urllib.request, wave
from pathlib import Path
import chiavi as archivio, credito
from ai import RETE
from progetto import Errore, leggi

HZ = 48000
MODELLO, VOCE = "gemini-3.8-flash-tts", "Kore"
URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
# nessuna istruzione di stile: Gemini la legge ad alta voce
GIRI = 4
FERMA = []                                    # chiesto di smettere: finisce la richiesta in corso, che puo' essere gia' pagata, e non ne fa altre


def dormi(s):
    fine = time.monotonic() + s
    while not FERMA and (resta := fine - time.monotonic()) > 0:
        time.sleep(min(.5, resta))


class Finita(Exception):
    def __init__(self, attesa, giorno, rifiutata=False, muta=False, vuota=False):      # muta = 429 senza dire quanto aspettare; vuota = credito a zero
        self.attesa, self.giorno, self.rifiutata, self.muta, self.vuota = attesa, giorno, rifiutata, muta, vuota


class Tetto(Exception):
    pass


def pcm(sorgente):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(sorgente), "-ac", "1", "-ar", str(HZ),
                        "-f", "s16le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise Errore(f"audio illeggibile {Path(sorgente).name}: {r.stderr.decode(errors='replace')[-200:]}")
    return r.stdout


def solo_audio(b):
    """Gemini manda un WAV intero: intestazione, audio e in coda un blocco C2PA (firma). Suonati come audio
    danno uno scatto all'inizio e un breve fruscio alla fine."""
    if b[:4] != b"RIFF":
        return b[: len(b) // 2 * 2]        # PCM nudo 24 kHz
    i, dati = 12, None
    while i + 8 <= len(b):
        t, n = b[i:i + 4], struct.unpack("<I", b[i + 4:i + 8])[0]
        if t == b"fmt " and struct.unpack("<HHI", b[i + 8:i + 16]) + struct.unpack("<H", b[i + 22:i + 24]) != (1, 1, 24000, 16):
            raise Errore("Gemini: formato audio cambiato (atteso PCM 24 kHz mono 16 bit)")
        if t == b"data":
            dati = b[i + 8:i + 8 + n]
        i += 8 + n + (n & 1)
    if not dati:
        raise Errore("Gemini: WAV senza audio")
    return dati[: len(dati) // 2 * 2]


def sfuma(b, entra=0.012, esce=0.04):
    """Dissolvenze ai bordi: le giunzioni fra scene non scattano."""
    a = array.array("h", b)
    e, u = min(len(a), int(entra * HZ)), min(len(a), int(esce * HZ))
    for i in range(e):
        a[i] = int(a[i] * i / e)
    for i in range(u):
        a[-1 - i] = int(a[-1 - i] * i / u)
    return a.tobytes()


def file_di(base, d, testo):
    k = "|".join((MODELLO, d.get("voce") or VOCE, testo))
    return base / "voce" / (hashlib.sha256(k.encode()).hexdigest()[:20] + ".wav")


SALDO = re.compile(r"(?i)credits? (?:are|is|has been|have been)? ?(?:depleted|exhausted)|prepa(?:id|y)\w* (?:credits?|balance)|insufficient (?:credits?|balance|funds)|credit balance")
VUOTE = []                                    # chiavi col credito a zero


class Vuota(Exception):
    """Richiesta partita (e forse contata da Google) ma senza audio buono."""


def chiedi(testo, voce, chiave):
    corpo = json.dumps({"contents": [{"parts": [{"text": testo}]}], "generationConfig": {
        "responseModalities": ["AUDIO"],
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voce}}}}}).encode()
    r = urllib.request.Request(URL.format(m=MODELLO), data=corpo,
                               headers={"x-goog-api-key": chiave, "Content-Type": "application/json"})
    pre = None
    if chiave in credito.PAGA:
        pre = credito.prenota(chiave, len(testo) / 3 + 10, massimo(testo) * 25)
        if not pre:
            raise Tetto

    def persa():
        """Partita, risposta ignota: a pagamento resta contata la stima."""
        if not pre:
            credito.segna(chiave)
        raise Vuota
    try:
        with RETE.open(r, timeout=300) as f:           # niente rimandi: la chiave non va a un altro indirizzo
            d = json.loads(f.read())
    except urllib.error.HTTPError as e:
        credito.annulla(pre)
        try:
            t = e.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException):
            t = ""
        if e.code == 402 or chiave in credito.PAGA and e.code in (403, 429) and SALDO.search(t):      # la chiave va bene: il saldo e' finito
            credito.segna(chiave, rifiutata=402)
            raise Finita(0, True, True, vuota=True)
        if e.code == 429:
            m = re.search(r"retry in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s", t)
            s = int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + float(m[3]) if m else 60
            giorno = s > 600 or "PerDay" in t
            if giorno:      # quale limite: serve a capire, Google non lo mostra altrove
                credito.segna(chiave, esaurita=True, limite=f"{' '.join(re.findall(r'"quota(?:Id|Value)": *"([A-Za-z0-9_-]{1,90})"', t))} {s:.0f}s".strip())
            if chiave in credito.PAGA and "FreeTier" in t:
                print("ATTENZIONE: la chiave a pagamento ha i limiti gratuiti: il suo progetto Google non ha la fatturazione attiva")
            raise Finita(s, giorno, muta=not m)
        if e.code in (401, 402, 403) or (e.code == 400 and "api key" in t.lower()):
            credito.segna(chiave, rifiutata=e.code)
            raise Finita(0, True, True)
        if e.code >= 500:
            raise Finita(20, False)
        if e.code < 400:
            raise Errore("Gemini ha rimandato a un altro indirizzo: per sicurezza la chiave non ci va. Aggiornare il programma")
        raise Errore(f"Gemini: HTTP {e.code} (voce o testo non accettati)")
    except (TimeoutError, http.client.HTTPException, ValueError):
        persa()
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            persa()
        credito.annulla(pre)              # indirizzo o collegamento mancante: mai partita
        raise Finita(20, False)
    except OSError:
        persa()                           # caduta dopo l'invio
    a, uso, fine, blocco, guasto = b"", None, None, None, None
    try:
        uso = d.get("usageMetadata")
        blocco = (d.get("promptFeedback") or {}).get("blockReason")
        c = (d.get("candidates") or [{}])[0]
        fine = c.get("finishReason")
        a = b"".join([solo_audio(base64.b64decode(p["inlineData"].get("data") or ""))
                      for p in (c.get("content") or {}).get("parts") or [] if (p.get("inlineData") or {}).get("data")])
    except (AttributeError, TypeError, ValueError, KeyError, IndexError, struct.error):
        guasto = Vuota()
    except Errore as e:
        guasto = e
    # contata prima di giudicare l'audio; a pagamento senza numeri resta la stima
    uso = uso if isinstance(uso, dict) and isinstance(uso.get("candidatesTokenCount"), int) else None
    if uso or a or not pre:
        credito.segna(chiave, uso, len(a) / 48000, fine=pre)
    if guasto:
        raise guasto
    if blocco or fine not in (None, "STOP"):
        raise Errore(f"Gemini: testo rifiutato o troncato ({blocco or fine})")
    if len(a) < len(testo) / 40 * 48000:         # si parla a circa 14 caratteri al secondo
        raise Vuota
    return a


def _giri(testo, voce, vive, chiavi):
    """(audio, motivo). Dalla seconda risposta vuota escono le chiavi che ne hanno date; le altre gratuite si provano lo stesso,
    quelle a pagamento no. Le chiavi rifiutate escono per sempre da `chiavi`."""
    vuote, vuoto = [], "Gemini risponde senza audio buono: riprovare piu' tardi"
    muta = False
    for giro in range(GIRI):
        attese = {}
        for k in list(vive):
            if k not in vive:
                continue
            if FERMA:
                raise Errore("lettura fermata")
            try:
                return chiedi(testo, voce, k), ""
            except Tetto:
                vive.remove(k)
                print("ATTENZIONE: tetto di spesa di oggi raggiunto (o contatore non scrivibile), chiave a pagamento ferma")
            except Vuota:
                vuote.append(k)
                attese[k] = 5
                if len(vuote) > 1:
                    if k in credito.PAGA:
                        return None, vuoto
                    vive[:] = [x for x in vive if x not in vuote]
            except Finita as e:
                muta = e.muta and k in credito.PAGA
                if e.giorno:
                    vive.remove(k)
                    if e.rifiutata:
                        chiavi.remove(k)
                    if e.vuota and k not in VUOTE:
                        VUOTE.append(k)
                else:
                    attese[k] = e.attesa
        if not vive:
            return None, vuoto if len(vuote) > 1 else "Gemini: chiavi finite per oggi o rifiutate. Le scene gia' lette restano: rilanciare domani" + (". Chiave a pagamento: credito esaurito, ricaricarlo in AI Studio, Fatturazione" if VUOTE else "")
        if giro < GIRI - 1:
            dormi(min(attese[k] for k in vive) + 1)
    return None, "Gemini non risponde: riprovare piu' tardi" + (
        ". Chiave a pagamento: forse credito o tetto di Google finito, guardare AI Studio, Fatturazione" if muta else "")


def una(testo, voce, chiavi):
    """Prima le gratuite, con le loro attese; quella a pagamento solo se nessuna gratuita ce la fa.
    Le gratuite «finite» si riprovano a ogni frase: un rifiuto non costa e a volte tornano buone nello stesso giorno."""
    motivo = "Gemini: chiavi finite per oggi o rifiutate" + (". Chiave a pagamento: credito esaurito, ricaricarlo in AI Studio, Fatturazione" if VUOTE else "")
    for gruppo in ([k for k in chiavi if k not in credito.PAGA], [k for k in chiavi if k in credito.PAGA]):
        if gruppo:
            a, motivo = _giri(testo, voce, gruppo, chiavi)
            if a is not None:
                return a
    raise Errore(motivo + proposta())


FERME = []                                    # chiavi a pagamento della pagina senza il consenso per la voce


def proposta():
    return f". C'e' la chiave a pagamento «{FERME[0]}» in Collegamenti, non usata: per usarla anche per la voce spuntare la sua casella, da li'" if FERME else ""


def massimo(testo):
    """Secondi oltre i quali ha detto altro. Cifre, simboli e parole lunghissime (indirizzi) si leggono piano."""
    return (len(testo.split()) * 0.65 + 2.5 + 0.6 * len(re.findall(r"\d|[/\\:@#_=+*$%&|<>{}\[\]-]|\.(?=\S)", testo))
            + sum(max(0, len(p) - 14) for p in testo.split()) / 8)


def leggi_voce(testo, voce, chiavi):
    a = una(testo, voce, chiavi)
    if len(a) > massimo(testo) * 48000:
        try:
            a = min(a, una(testo, voce, chiavi), key=len)
        except Errore:
            pass                          # il primo audio c'e' gia': non si butta
        if len(a) > massimo(testo) * 48000:
            print(f"ATTENZIONE: audio lungo per il testo, ascoltarlo (se ha detto altro, toglierlo da voce/): {testo[:40]}")
    return a


def chiavi_da(testo):
    k = list(dict.fromkeys(x for x in re.split(r"[,\s]+", testo) if x))
    if not all(re.fullmatch(r"[A-Za-z0-9_.-]+", x) for x in k):
        raise Errore("GEMINI_API_KEY: caratteri non validi in .env")
    return k


def dalla_pagina():
    """[(chiave, voce)] Gemini messe in Collegamenti. Se l'archivio o una chiave non si apre lo si dice, e si va avanti con le altre."""
    r = []
    try:
        voci = [v for v in archivio.elenco() if v["servizio"] == "gemini" and v["origine"] == "pagina"]
        for v in voci:
            try:
                r.append((archivio.valore(v["id"]), v))
            except archivio.Errore as e:
                print(f"ATTENZIONE: chiave «{v['nome']}» di Collegamenti non usata: {e}")
    except (archivio.Errore, OSError) as e:
        print(f"ATTENZIONE: chiavi di Collegamenti non usate: {e if isinstance(e, archivio.Errore) else type(e).__name__}")
    return r


def da_ambiente(env):
    """Chiavi di .env e di Collegamenti, prima tutte le gratuite; tetti e chiavi a pagamento vanno in credito."""
    gratis, paga = chiavi_da(env.get("GEMINI_API_KEY", "")), chiavi_da(env.get("GEMINI_API_KEY_PAGAMENTO", ""))
    try:
        credito.TETTO = min(20.0, max(0.0, float(env.get("GEMINI_TETTO_GIORNO") or 0)))
    except ValueError:
        raise Errore("GEMINI_TETTO_GIORNO: serve un numero, per esempio 0.50")
    FERME.clear()
    for k, v in dalla_pagina():
        if k in gratis + paga:                # la stessa chiave anche in .env: vale .env
            continue
        if v["tipo"] == "gratuita" and not v["pagata"]:
            gratis.append(k)
        elif v["voce"]:                       # detta gratuita ma gia' stata a pagamento: si conta come a pagamento, coi tetti di serie
            paga.append(k)
            credito.LIMITI[k] = tuple(s if t is None else t for t, s in zip((v["tetto_giorno"], v["tetto_mese"]), (archivio.TETTO_GIORNO, archivio.TETTO_MESE)))
        else:                                 # scelta per i testi: per la voce serve un si' a parte
            FERME.append(v["nome"])
        credito.DELLA_PAGINA.add(credito.sigla(k))
    credito.PAGA.update(paga)
    return [k for k in gratis if k not in paga] + paga


def genera(nome, chiavi):
    base, d = leggi(nome)
    voce = d.get("voce") or VOCE
    if not re.fullmatch(r"[A-Za-z]{2,30}", voce):
        raise Errore("voce: nome di una voce Gemini, per esempio Kore")
    testi = [s["voce"].strip() for s in d["scene"] if s.get("voce", "").strip() and not s.get("audio")]
    da_fare = [t for t in dict.fromkeys(testi) if not file_di(base, d, t).is_file()]
    if da_fare and not chiavi:
        raise Errore("manca GEMINI_API_KEY in .env, o una chiave Gemini nella pagina Collegamenti" + proposta())
    (base / "voce").mkdir(exist_ok=True)
    with open(base / "voce" / ".blocco", "w") as bl:
        try:
            fcntl.flock(bl, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Errore("lettura gia' in corso su questo progetto")
        _genera(base, d, voce, chiavi, da_fare)
    print(f"voce pronta: {len(da_fare)} nuove, {len(set(testi)) - len(da_fare)} gia' lette")


def _genera(base, d, voce, chiavi, da_fare):
    for i, t in enumerate(da_fare, 1):
        f = file_di(base, d, t)
        if f.is_file():
            continue
        if FERMA:
            raise Errore("lettura fermata")
        a = leggi_voce(t, voce, chiavi)
        tmp = f.with_suffix(".part")
        try:
            with open(tmp, "wb") as h, wave.open(h, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(a)
            tmp.replace(f)
        except OSError as e:
            raise Errore(f"voce non salvata: {e.strerror}")
        print(f"voce {i}/{len(da_fare)}: {len(a) / 48000:.1f}s", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: FERMA.append(1))
    try:
        chiavi = da_ambiente(os.environ)
    except Errore as e:
        sys.exit(f"ERRORE: {e}")
    if sys.argv[1:] == ["--credito"]:
        credito.mostra(chiavi)
        sys.exit()
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    try:
        genera(sys.argv[1], list(chiavi))
    except Errore as e:
        sys.exit(f"ERRORE: {e}")
    finally:
        credito.mostra(chiavi)
        print(f"SPESA: {credito.spesa_mia():.6f} dollari")      # la legge l'operaio
