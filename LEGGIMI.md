# Studio Video
Shorts (1080x1920) e tutorial lunghi (1920x1080) da un file di testo. Tutto in Docker, nessuna porta aperta.
In breve, in inglese: [README.md](README.md). Scaricarlo, prima volta, dashboard e cartelle del PC: `avvia.ps1` (Windows) o `avvia.sh` (Linux e Mac), spiegati in [INSTALLA.md](INSTALLA.md). Qui sotto i comandi uno per uno.

    docker compose build
    docker compose run --rm studio nuovo mio_video short|lungo
    docker compose run --rm studio controlla mio_video
    docker compose run --rm voce mio_video | --credito
    docker compose run --rm studio monta mio_video [--muto]
    docker compose run --rm -p 127.0.0.1:28765:28765 youtube collega
    docker compose run --rm --entrypoint python youtube /app/tg.py canali
    docker compose run --rm youtube canale | elenco | carica mio_video | completa mio_video | stato mio_video
    docker compose run --rm youtube pubblica mio_video --si | privato mio_video --si | stati
    docker compose run --rm --entrypoint python youtube /app/tg.py pubblica <idvideo> --si | togli <idvideo> --si
    docker compose run --rm --entrypoint python studio ../tests/collaudo.py

Due esempi pronti in `progetti/`: `esempio_short` ha gia' la voce e si monta subito, senza chiavi (`docker compose run --rm studio monta esempio_short`); `esempio_lungo` e' senza voce: aggiungi `--muto`.
Su Linux, prima dei comandi a mano, lancia una volta `bash avvia.sh`: scrive in `.env` il tuo utente (`STUDIO_UID`), senza il quale i contenitori possono non riuscire a scrivere.

Si lanciano da questa cartella; da altrove `docker compose -f <cartella del progetto>/compose.yml ...`. Il collaudo dura circa 2 minuti.

In `uscite/<nome>/`: `video.mp4`, `miniatura.jpg`, `sottotitoli.srt`, `scheda.json`.
`carica` mette sempre **privato** e una volta sola (`caricato.json`); pubblico solo con `pubblica --si`, dopo il tuo si'.

## video.json
`formato`, `titolo`, `descrizione`, `tag`, `lingua`, `categoria` (28 = scienza e tecnologia), `colore`, `voce` (nome Gemini),
`musica` + `volume_musica`, `miniatura` {titolo, sotto} oppure {file} (copertina gia' fatta, png/jpg/webp), `stile` (un .css del progetto, sopra quello di serie), `movimento` (true: le schede si disegnano fotogramma per fotogramma, piu' lento), `sottotitoli_video` (di serie si' negli short, no nei lunghi), `logo` (solo short: di serie si', se c'e' `progetti/canale/logo_short.png`, un png quadrato, lato almeno qualche centinaio di pixel, meglio se con lo sfondo trasparente; il logo non e' compreso, ci metti il tuo; `false` lo toglie), `scene`.
Scene: `titolo` (titolo, sotto), `elenco` (titolo, punti), `codice` (titolo, codice),
`figura` = immagine a destra in titolo, elenco e codice (solo formato lungo). `quando` in elenco = parole della voce, una per punto: la riga si accende li' (momento stimato).
Nel CSS: `var(--t)` = secondi della scena, `var(--ora)` = 1 sulla riga accesa. Esempio: `li{color:rgb(255 255 255/calc(.4 + .6*var(--ora,0)))}` schiarisce la riga di cui si parla.
`clip` (file, scritta, da, a, velocita, copri), `immagine` (file, scritta, copri).
Doppiaggio: `sopra` = video gia' fatto, scene solo `battuta` (da = secondo d'inizio, voce). Immagini intatte, il suo audio si abbassa
mentre si parla (`volume_originale`, 0.7), `fermo` = secondo della miniatura. Frase troppo lunga per il suo posto: errore, si accorcia.
Con `sopra` valgono anche `audio` e `capitolo`; `musica` e `sottotitoli_video` no.
In ogni scena: `voce` = testo parlato, `audio` = voce registrata al posto di quella sintetica, `secondi` = durata minima, `capitolo`.
`copri`: rettangoli neri [x, y, larghezza, altezza] fra 0 e 1 sulla ripresa, per i dati personali. Valgono per tutta la clip.
I tempi dei sottotitoli sono stimati dalla lunghezza delle frasi, non misurati sulla voce.

## Voce
Gemini TTS (`voce`). Chiavi in `.env`: `GEMINI_API_KEY` (piu' chiavi gratuite, separate da virgola; circa
10 richieste al giorno l'una, contando ogni uso della stessa chiave). `GEMINI_API_KEY_PAGAMENTO` si usa solo quando nessuna gratuita ce la fa, dopo le loro attese,
fino a `GEMINI_TETTO_GIORNO` dollari al giorno (0.50; contati da noi: la stima si scrive prima della richiesta, quindi vale anche se la risposta si perde). Una richiesta per scena; l'audio
resta in `progetti/<nome>/voce/`, si rilegge solo il testo cambiato. `voce` in video.json: Kore (di serie), Charon, Aoede, Sulafat...
`--credito` (e la fine di ogni lettura) dice quante richieste restano oggi e quando si azzerano: contate da noi, Google non da' il
credito residuo. Valgono anche le chiavi Gemini messe nella pagina Collegamenti: prima tutte le gratuite, poi quelle a pagamento, ognuna col suo tetto. I testi vanno a Google. Senza voce il montaggio si ferma; `--muto` per provare (e non si carica).

## Riprese (fuori dal container, sul PC)
`strumenti/registra_telefono.ps1` (telefono Android, adb + scrcpy) e `strumenti/registra_pc.ps1` (ffmpeg); su Linux e Mac gli stessi nomi con `.sh`. Scrivono in `progetti/<nome>/`.

## Collegare il canale (una volta)
Finché non è collegato, le pagine Canale, Progetti sul PC e Numeri lo dicono e rimandano ai passi nella pagina **Aiuto**, e niente viene letto da YouTube.
Apri https://console.cloud.google.com/auth/overview/personal (modalita' **Personale**: solo l'account che la crea,
niente verifica, niente scadenza a 7 giorni; non si cambia dopo), «Crea un nuovo progetto», tipo «App desktop», scaricare il JSON in
`segreti/client.json`; nello stesso progetto abilitare YouTube Data API v3 e YouTube Analytics API. Poi `collega`, scegliendo
il canale giusto: `carica` e `pubblica` si rifiutano su un altro. Caricamento interrotto: resta `caricamento_in_corso`, guardare prima in Studio.
Canale Telegram: `TG_CANALE` in `.env` (`@nome` o il numero `-100...`) serve per i post: senza, i post non partono e non si tolgono. Il bot dev'essere amministratore con il permesso
di pubblicare. Il numero lo dice `tg.py canali` dopo un post qualsiasi nel canale (sola lettura, non manda niente).

Messaggio di benvenuto (`tg.py benvenuto --si`, facoltativo): testo in `progetti/canale/telegram_benvenuto.txt` (al massimo 1024 caratteri) e immagine accanto, `telegram_benvenuto.jpg`. Se ne manca uno non parte niente.

## Dashboard: accesso, contenitori, avvisi
Password e codice stanno in `segreti_pannello/pannello.json`, lontano dai segreti del canale. Quattro contenitori: `pannello` (la pagina), `operaio` (YouTube, Telegram e servizi AI), `montatore` (monta, senza rete ne' segreti), `avvisi`; `sposta_accesso` lavora un attimo a ogni accensione e si spegne.
Menu: Canale, Progetti sul PC, Numeri, Scrivi, Collegamenti, Account, Aiuto.
Avvisi degli errori gravi in privato su Telegram: in `.env` `AVVISI_ID` (il tuo numero, non un canale), `AVVISI_TOKEN` (un bot a cui hai scritto `/start`) e `AVVISI_CASA`
(il percorso intero di questa cartella, es. `C:/video/studio`: una copia altrove, `.env` compreso, resta muta da sola; se non combacia, il registro di `avvisi` lo dice), poi
rilancia `avvia`. Al massimo 10 messaggi l'ora, divisi fra i servizi. Senza, restano muti e gli errori sono nei file `errori_*.log` dentro `coda/`.

Per entrare basta la password; il codice a 6 cifre e' facoltativo e consigliato: si attiva dalla pagina Account o con `avvia codice`.
Telefono perso, dal PC: `docker compose -f compose.accesso.yml run --rm accesso /strumenti/codice_pannello.py togli`.
Accendendo senza `avvia` le cartelle vanno create prima (elenco in cima a `avvia.sh`).
Le cartelle del PC scelte con `avvia cartelle` le legge solo `studio` (`avvia esegui studio cartelle ...`), senza rete ne' segreti: la dashboard non le vede.

## Canale, togliere, annullare
Pagina **Canale** (`/`): tutti i video e le playlist, con ricerca e filtri. Di ogni video si cambiano titolo, descrizione, tag e lingua dell'audio: prima l'anteprima (1 punto), poi il si' (circa 52 punti). I testi di prima restano in `uscite/canale/storia/` e si rimettono con «Rimetti com'era».
Se in Studio la lingua dell'audio è «senza parole», per cambiare il video va scelta un'altra lingua: YouTube rifiuta quel valore dai programmi. L'elenco si rilegge da solo una volta al giorno dopo le 9 (pochi punti, secondo quanti video e playlist ha il canale) o con «Aggiorna il canale».
Pagina **Progetti sul PC** (`/progetti`): i video preparati qui, da montare, caricare, pubblicare e mandare su Telegram. «Metti privato», «Togli da Telegram» e «Togli da tutte e due» passano davanti a tutto e partono anche durante un montaggio,
un caricamento o la lettura del canale; aspettano solo una pubblicazione, un post o un cambio di testi gia' partiti. Niente viene cancellato da YouTube. «Annulla» ferma una pubblicazione o un post ancora in fila, non un montaggio ne' quello che e' gia' partito.
I testi del canale aspettano invece la fine del lavoro in corso, al massimo mezz'ora: poi non partono. I testi con l'AI non aspettano nessuno. Le regole intere sono in testa a `pannello/operaio.py`.

## Numeri del canale
Pagina **Numeri**: visite, tempo guardato, iscritti, uscite dei video e i dieci più visti, per 28 giorni, 12 mesi (52 settimane) o tutto; sotto, l'uso dell'AI. L'operaio legge YouTube Analytics una volta al giorno,
da solo e da fermo, e scrive `uscite/statistiche.json`: la pagina legge solo quel file. «Aggiorna i numeri» rilegge subito; a mano: `python /app/statistiche.py` nel contenitore `studio`. YouTube arriva due o tre giorni dopo.
Una lettura costa circa 3 punti più 2 ogni 50 video del canale; le richieste ad Analytics non tolgono punti. Se manca il permesso, la pagina lo dice: rifare «Collegare il canale» lasciando spuntata la voce di YouTube Analytics.
Gli stati dei video si rileggono ogni 15 minuti (1 punto ogni 50 video) o con «Aggiorna stati» (`python /app/youtube.py stati`).
Il nome in testata è `TITOLO` in `.env` (al massimo 40 caratteri); senza, «Il mio canale».
Con `FOTO=<cartella>` `collaudo_numeri.py` salva le pagine a 360 e 1280.

## Collegamenti e testi con l'AI
Pagina **Collegamenti**: Gemini, OpenAI, Claude, Grok, DeepSeek, un bot Telegram, e i modelli sul PC (Ollama e programmi compatibili con OpenAI). «Collega un servizio» guida passo per passo.
La chiave si chiude nella pagina in una busta che apre solo l'operaio e non si rivede piu'. Chiavi e bot di `.env` e `segreti/telegram.env` restano validi: la pagina li mostra ma non li cambia.
Se c'e' un bot messo dalla pagina, Telegram usa quello (l'ultimo messo). Spesa, token e quanto resta sono contati da qui: stime, la fattura vera e' sul sito del servizio.
Alzare un tetto, passare una chiave a «A pagamento» o usarla per la voce chiede il codice (o la password). Sopra tutto c'e' un massimo che si cambia solo sul PC: `TETTO_MASSIMO_GIORNO` (5) e `TETTO_MASSIMO_MESE` (20), dollari, per tutte
le chiavi a pagamento messe dalla pagina insieme. Un modello senza prezzo noto non parte con una chiave a pagamento. I registri delle spese stanno in `conti/`: non cancellarli, da li' si contano i tetti.
Come togliere un video, cambiare i testi e le cose da fare sul PC sono nella pagina **Aiuto** (`/aiuto`).
Pagina **Scrivi**: copione, titolo descrizione e tag, traduzione. Il risultato si corregge e si salva come progetto nuovo; sopra uno esistente solo spuntando la casella, e il testo di prima resta accanto (`video.json.prima_...`).
Un testo non passa mai da solo a un'altra chiave. Voce e testi con la stessa chiave Gemini consumano lo stesso tetto.
Tutte le voci di `.env` sono spiegate in [.env.example](.env.example). Per i modelli e i conti, tutte facoltative: `OLLAMA_URL` (di serie `http://host.docker.internal:11434`), `OLLAMA_MODELLO`, `LOCALI` (`Nome=http://indirizzo:porta`, piu' d'uno con la virgola),
`FUSO` (fuso dei conti; la pagina mostra le ore italiane).
Su Linux Ollama ascolta solo su 127.0.0.1: per farlo vedere all'operaio si usano i due file pronti in `strumenti/linux/` (le istruzioni sono in cima a `ollama-docker.socket`), che aprono la strada ai soli contenitori. Mai farlo ascoltare su internet.

## Aprirla da fuori casa (facoltativo)
Di serie la pagina si vede e si comanda solo da questo computer. Per usarla da un indirizzo tuo serve un tunnel https (pensato per Cloudflare Tunnel) che porti a `127.0.0.1:8790`, mai una porta aperta sul router.
In `.env` scrivi `ORIGINE=https://studio.example.com`: senza, da quell'indirizzo la pagina rifiuta l'accesso e ogni comando. L'indirizzo di chi si collega si legge solo da `cf-connecting-ip`, che scrive Cloudflare: con un altro tunnel i freni ai tentativi
valgono per tutti insieme e il registro non ha l'indirizzo. Prima attiva il codice a 6 cifre e leggi [SICUREZZA.md](SICUREZZA.md).

## Collaudi
Tutto finto: nessuna chiamata a YouTube, Telegram o servizi AI. `collaudo.py` gira nel contenitore (comando in alto), come `collaudo_ai.py`, `collaudo_tg.py`, `collaudo_punti.py`, `collaudo_canale.py` e `collaudo_cartelle.py`. Dal PC, con Docker: `python tests/collaudo_pannello.py`, `collaudo_pagina_canale.py`,
`collaudo_collegamenti.py`, `collaudo_numeri.py` e `collaudo_insieme.py` (chi gira insieme a chi). `STUDIO` e `PANNELLO_IMG` provano immagini diverse da `:latest`. Uno per volta quelli che accendono la dashboard: usano la stessa rete di prova.

## Due copie sullo stesso computer
La seconda copia spegnerebbe e rifarebbe i contenitori della prima: prima di lanciare `avvia` imposta nel terminale `COMPOSE_PROJECT_NAME`, `STUDIO_PORTA`, `STUDIO_RETE`, `STUDIO_IMMAGINE` e `STUDIO_IMMAGINE_PANNELLO` con valori diversi.

## Spostarlo
Copiare la cartella intera (con `.env`, `segreti/` se gia' collegato: e' l'accesso al canale, `segreti_pannello/` e `segreti_collegamenti/`: li' ci sono le chiavi AI e quella che le apre, `conti/`: le spese gia' fatte), aggiornare `AVVISI_CASA` in `.env` e rifare `docker compose build`.
Su Linux le cartelle devono essere scrivibili dall'utente del container: `STUDIO_UID` e `STUDIO_GID` in `.env` (di serie 1000).
`collega` si fa dal computer che ha il browser: su un server, farlo sul PC e copiare `segreti/`. Poi `chmod 700 segreti && chmod 600 .env segreti/*.json`.
