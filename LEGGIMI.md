# Studio Video
Shorts (1080x1920) e tutorial lunghi (1920x1080) da un file di testo. Tutto in Docker, nessuna porta aperta.
In breve, in inglese: [README.md](README.md). Scaricarlo, prima volta, dashboard e cartelle del PC: `avvia.ps1` (Windows) o `avvia.sh` (Linux e Mac), spiegati in [INSTALLA.md](INSTALLA.md). Qui sotto i comandi uno per uno.

    docker compose build
    docker compose run --rm studio nuovo mio_video short|lungo
    docker compose run --rm studio controlla mio_video
    docker compose run --rm voce mio_video | --credito
    docker compose run --rm immagini mio_video [--cambia N | --rifai | --elenco]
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

`cerca` in una scena = cosa cercare come foto o clip di sfondo, in inglese (2-4 parole, cose che si vedono); `cerca_it` = lo stesso in italiano. Li propone **Scrivi**. `immagini`: vedi sotto.

## Immagini e clip
`immagini <nome>`, fra `voce` e `monta`: per ogni scena cerca, sceglie e scarica una foto o una clip in `progetti/<nome>/immagini/`, con `fonti.json` (fonte, autore, pagina, licenza, data). Si interrompe e si rilancia: riprende. Mai due volte la stessa nel video.
`--cambia N` ne prende un'altra per la scena N; `--elenco` dice cosa e' stato scelto. **Guardarle sempre prima di pubblicare**: loghi e persone dentro una foto si evitano solo se il titolo, le etichette o le categorie lo dicono.
Il montaggio la mette dietro la scritta e la muove piano (clip mute, tagliate sulla scena). Foto piccola: riquadro sul suo fondo sfocato. Niente trovato: vedi «Nessuna scena vuota», qui sotto. Una fonte che non risponde si salta e si riprova con calma.
Quando vale: se una scena ha `cerca`, se `immagini` e' `true`, o se `fonti.json` c'e' gia'. `"immagini": false` = schede di sempre; di serie spento anche con `sopra` e con uno `stile` proprio. Senza `cerca` le parole si prendono dal testo della scena: viene peggio.
Fonti senza chiave, gia' accese: Wikimedia Commons, Openverse (10 ricerche al giorno), The Met, Cleveland Museum of Art, Art Institute of Chicago, NASA Images; solo CC0, pubblico dominio e CC BY. Musei e NASA si cercano solo in inglese. Con chiave, dalla pagina Collegamenti: Pixabay, Coverr, Pexels, e Cloudflare Workers AI, che genera un'immagine (indicata in descrizione) solo per le scene senza una foto vera. I crediti dovuti finiscono da soli in fondo alla descrizione: non toglierli.
In `.env`, facoltativo: `WIKIMEDIA_CONTATTO` (una pagina o un indirizzo tuo). Wikimedia lo chiede ai programmi e va solo a loro; senza, rifiuta spesso le clip («HTTP 429») e si ripiega su una foto. Regole di ogni fonte in `guide_servizi/`.
Dalla pagina del video, sezione Immagini: miniatura, fonte, licenza, «Cerca le immagini» e «Cambia» per una scena sola. Dopo un cambio il video va rimontato: la pagina lo dice. La miniatura di una clip e' un fotogramma solo.
Controllo con l'AI (`app/occhio.py`, acceso di serie, si spegne in Collegamenti): prima di scegliere, Gemini guarda le miniature, sei per richiesta, al massimo cinque richieste a scena (due, due e una in tre ricerche con parole sempre piu' larghe), piu' una se manca la miniatura; se la risposta arriva rotta o rifiutata il gruppo si divide a meta', sei volte al massimo in tutto il giro. Entra solo un'immagine con voto da 7 in su (mostra la scena, o l'oggetto del video); una che non si riesce a far guardare non entra. Le scelte fatte con le prime versioni si riguardano al giro dopo. Il titolo del video sta piccolo in alto mentre la voce spiega: `"titolo_video": false` lo toglie. Via marchi leggibili, volti riconoscibili, fuori tema; il taglio segue il soggetto. Solo chiavi Gemini gratuite, contate con le altre. Spento o senza chiave: si va avanti coi filtri sulle parole e la pagina dice «Non controllata dall'AI». Quota finita o risposta rotta: si riprova con calma, poi si riusa un'immagine gia' buona.
Tetti: 25 MB a foto, 60 a clip, 400 in tutto, 15 minuti, 40 scene cercate a giro (le altre riusano un'immagine dello stesso video, e il giro dopo le cerca). Quelle caricate a mano non contano nei 400.

## Da solo
In **Scrivi** «Salva e fai tutto» salva il copione e poi, senza altro da fare: voce, immagini, montaggio, caricamento **privato**. Li' si ferma: pubblico, Telegram e TikTok restano una conferma a mano.
Un progetto gia' scritto parte col bottone «Fai tutto» nella sua pagina, dal primo passo che manca. Mai da solo a un riavvio: quello che era a meta' risulta fermo e riparte con «Riprendi».
Se un passo non riesce si ferma e dice perche'; un caricamento dall'esito incerto non si ripete mai da solo. Lo stato e' in `coda/esiti/catene.json`, il codice in `pannello/catena.py`. I comandi `voce`, `immagini`, `monta` e `carica` qui sopra restano, per chi vuole fare dal PC.
Nessuna scena vuota. Per ogni scena: le sue parole, parole nuove e piu' larghe, l'oggetto del video, un secondo giro con calma se le fonti non rispondevano, e alla fine un'immagine o un altro tratto di clip gia' controllati dello stesso video, presi dalla scena piu' vicina e tagliati diversi (la pagina lo dice, e i crediti non si ripetono). Se nessuna immagine del video va bene per quella scena, «Fai tutto» si ferma prima del montaggio con «Attenzione, scena vuota»: in cima alla pagina ci sono «Riempi automaticamente» (`python app/immagini.py <progetto> --vuote`) e «Riempi manualmente» (foto jpg, png, webp; video mp4, mov, webm; fino a 90 MB). Appena sono piene riparte da solo. Lo stesso se un'immagine scelta non si apre al montaggio: `scheda.json` tiene i numeri delle scene uscite vuote, la pagina le mostra e «Fai tutto» si ferma prima del caricamento. Un file che non si apre e' scartato gia' alla ricerca, se il montatore e' acceso. Una foto tua resta se cambi il testo della scena, e la pagina chiede di confermarla. Caricare o pubblicare con scene vuote si puo' solo a mano, con una casella da spuntare; montare a mano resta libero. Niente HEIC: l'ffmpeg di qui, delle foto dell'iPhone, legge un pezzetto solo. Il file caricato passa da `coda/materiale` (la crea `avvia`) e lo apre solo il montatore, che non ha rete ne' chiavi e lo riscrive senza posizione ne' altri dati (`pannello/fotografo.py`).

Immagini: ci si ferma anche se il disco o il copione non vanno. Con `"immagini": false`, o con immagini o stile propri, il passo e' saltato e la pagina dice perche'. Un video gia' montato ma senza immagini le cerca, si rimonta e si carica, senza rifare la voce.
Copioni senza `cerca`: `immagini.py` chiede le parole con **una** richiesta al servizio scelto per i testi se non costa, se no a una Gemini gratuita, e le scrive in `video.json` (la copia di prima resta accanto, `video.json.prima_...`). Nessuna chiave gratuita, o risposta storta: si ricavano dal testo. Mai a pagamento.
Cambiate le immagini o il copione dopo il montaggio, `carica` dalla pagina e' bloccato finche' non si rimonta. Immagini non guardate dall'AI: la pagina lo dice accanto a «Pubblica».
La barra in cima alla pagina conta cose vere: letture fatte, percentuali di `immagini.py` e `youtube.py`, righe «scena x/y» di `studio.py`. Quattro tratti, tre se le immagini non servono. Dove il numero manca resta senza percentuale; mai una stima sul tempo.
«Elimina» (solo per chi non e' mai stato pubblico) sposta `progetti/<nome>` e `uscite/<nome>` in un `.cestino/` dentro ciascuna delle due, come `<nome>.<ora>`: «Rimetti» li riporta, dopo 30 giorni si cancellano da soli. YouTube e i registri delle spese non si toccano. Codice in `pannello/cestino.py`.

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
Password e codice stanno in `segreti_pannello/pannello.json`, lontano dai segreti del canale. Quattro contenitori: `pannello` (la pagina), `operaio` (YouTube, Telegram, TikTok e servizi AI), `montatore` (monta, senza rete ne' segreti), `avvisi`, piu' `claude`, `gemini` e `codex` se si collegano gli abbonamenti; `sposta_accesso` lavora un attimo a ogni accensione e si spegne.
Menu: Canale, Progetti sul PC, Numeri, Scrivi, Collegamenti, Account, Aiuto.
Avvisi degli errori gravi in privato su Telegram: in `.env` `AVVISI_ID` (il tuo numero, non un canale), `AVVISI_TOKEN` (un bot a cui hai scritto `/start`) e `AVVISI_CASA`
(il percorso intero di questa cartella, es. `C:/video/studio`: una copia altrove, `.env` compreso, resta muta da sola; se non combacia, il registro di `avvisi` lo dice), poi
rilancia `avvia`. Al massimo 10 messaggi l'ora, divisi fra i servizi. Senza, restano muti e gli errori sono nei file `errori_*.log` dentro `coda/`.

Per entrare basta la password; il codice a 6 cifre e' facoltativo e consigliato: si attiva dalla pagina Account o con `avvia codice`.
Telefono perso, dal PC: `docker compose -f compose.accesso.yml run --rm accesso /strumenti/codice_pannello.py togli`.
Accendendo senza `avvia` le cartelle vanno create prima (elenco in cima a `avvia.sh`).
Le cartelle del PC scelte con `avvia cartelle` le legge solo `studio` (`avvia esegui studio cartelle ...`), senza rete ne' segreti: la dashboard non le vede.

## Segnala un problema
Facoltativo. Con `SEGNALAZIONI_URL=https://.../segnala` in `.env` compaiono la pagina e le voci in Aiuto e in fondo a ogni pagina; senza, niente. Si scrive, si guarda l'anteprima
(il testo ripulito da email, IP, percorsi, chiavi; data e sezione di provenienza) e si invia; la richiesta la manda `operaio`. Il raccoglitore per chi mantiene il programma e' in `segnalazioni/`.

## Canale, togliere, annullare
Pagina **Canale** (`/`): tutti i video e le playlist, con ricerca e filtri. Di ogni video si cambiano titolo, descrizione, tag e lingua dell'audio: prima l'anteprima (1 punto), poi il si' (circa 52 punti). I testi di prima restano in `uscite/canale/storia/` e si rimettono con «Rimetti com'era».
Se in Studio la lingua dell'audio è «senza parole», per cambiare il video va scelta un'altra lingua: YouTube rifiuta quel valore dai programmi. L'elenco si rilegge da solo una volta al giorno dopo le 9 (pochi punti, secondo quanti video e playlist ha il canale) o con «Aggiorna il canale».
Pagina **Progetti sul PC** (`/progetti`): i video preparati qui, da montare, caricare, pubblicare e mandare su Telegram. «Metti privato», «Togli da Telegram» e «Togli da tutte e due» passano davanti a tutto e partono anche durante un montaggio,
un caricamento o la lettura del canale; aspettano solo una pubblicazione, un post o un cambio di testi gia' partiti. Niente viene cancellato da YouTube, tranne con «Sostituisci» e solo se si sceglie «Cancellalo per sempre». «Annulla» ferma una pubblicazione o un post ancora in fila, non un montaggio ne' quello che e' gia' partito.
**Programmare l'uscita**: nella pagina di un video privato e mai uscito si scelgono giorno e ora (italiana). YouTube lo pubblica da solo, anche a PC spento; la data si cambia o si annulla. Il post Telegram non parte da solo, a meno che TikTok sia collegato e la spunta resti accesa (vedi sotto). Dal terminale: `youtube.py programma NOME --data=2027-01-31T08:00:00Z --si` (ora di Greenwich; `--data=` vuoto la toglie).

**TikTok** (facoltativo): si collega da Collegamenti, «TikTok, con Buffer», con le istruzioni li', tutte dal browser del PC. Studio manda a Buffer, Buffer pubblica. Solo Short verticali fino a 3 minuti; al video si tolgono la scena «Iscriviti» e il logo, al testo gli inviti al canale, e si mette l'etichetta «generato con AI». Se l'invito sta nella stessa scena di altro, la scena va com'è (la pagina lo dice).
Da allora «Pubblica» e «Programma» chiedono dove va il video: YouTube, Telegram, TikTok, spunte accese. TikTok esce all'ora scelta anche a PC spento; il post Telegram parte da qui, quindi a quell'ora serve il PC acceso. Un video gia' pubblico si manda anche dopo, dalla sua pagina.

Nella pagina del video «A che punto è» chiude con tre passi, «Invia a YouTube», «Invia a Telegram», «Invia a TikTok», ognuno col suo stato e, quando si puo', il suo bottone (sempre con conferma). In «Progetti sul PC», col collegamento a TikTok, si vede quali pubblici mancano su TikTok e quali hanno la copia gia' pronta (la copia si rifa' comunque al momento dell'invio).
«Annulla TikTok» finche' e' in coda; anche «Metti privato» e togliere la data lo tolgono da li', pure se non si sapeva che ci fosse: se Buffer non risponde la dashboard insiste da sola, finche' conferma o arriva l'ora (allora avvisa). Se YouTube rifiuta una data nuova vale ancora quella vecchia, col suo post Telegram. A Buffer servono 5 minuti prima dell'uscita: se manca meno, TikTok parte da qui appena il video e' pubblico, col PC acceso. Una data cambiata a mano in YouTube Studio non sposta TikTok. Quello uscito si toglie solo dal sito di TikTok. Se non si sa se e' uscito, da solo non riparte: lo dici tu, coi due bottoni.
**Numeri di TikTok**: in «Numeri», sotto quelli di YouTube, visite, reazioni, commenti, condivisioni e tempo guardato dei video mandati da qui (solo quelli). Vengono da Buffer (`tiktok.py numeri`): una lettura al giorno e il bottone, una richiesta ogni cento post. Arrivano circa un giorno dopo l'uscita, dopo 30 giorni restano fermi, il piano gratuito li da' per 31 giorni: qui restano salvati (`uscite/tiktok_numeri.json`). Uno 0 puo' voler dire «non dato». Serve il permesso `insightsRead` della chiave. Follower: Buffer non li da'.
«Fai tutto» non manda niente a TikTok. Codice: `app/tiktok.py` (Buffer), `app/tiktok_copia.py` (copia pulita), `pannello/seguito.py` (cosa parte dopo), `pannello/tiktok_pagina.py`; `tiktok_testo.py` e' uguale in `app/` e `pannello/`. Stato in `uscite/tiktok_fatti.json` e `coda/esiti/seguiti.json`.

**Instagram** (facoltativo): stessa chiave di Buffer, in Buffer si aggiunge il canale Instagram (account professionale: quelli personali escono solo con la notifica, e Studio li rifiuta). Finche' quel canale non c'e' la dashboard resta com'era. Poi tutto va come per TikTok: «Invia a Instagram» (Reel, anche nel feed, con l'etichetta AI), spunta in «Pubblica»/«Programma», «Annulla Instagram», dubbio da sciogliere a mano, mai due invii. La copia pulita e' la stessa: se c'e' gia' non si rimonta. Didascalia come per TikTok (2200 caratteri, 5 hashtag); i link li' non si aprono. Massimo 300 MB e 3 minuti. 10 in coda per canale; le richieste a Buffer sono in comune con TikTok. I numeri di Instagram qui non si leggono. Codice: `app/instagram.py` (e' `tiktok.py` con un'altra rete), `pannello/instagram_pagina.py`; stato in `uscite/instagram_fatti.json`; `tests/collaudo_instagram.py`.

**Colore della barretta** accanto al titolo: lo sceglie l'argomento (`app/tinte.py`: caffè marrone, prati verde, costruzioni grigio cemento, giallo se non riconosce niente). `colore` in `video.json` vince.

**Sostituire un video**: YouTube non cambia il file di un video gia' caricato. «Rifare questo video» lo apre in «Scrivi», che salva una versione nuova (`nome_2`; con riprese, musica o immagini proprie si copia invece la cartella a mano); caricata quella, nella sua pagina «Sostituisci» la rende pubblica e toglie la vecchia
(privata, o cancellata per sempre dopo una casella da spuntare). La vecchia si tocca solo dopo aver riletto da YouTube che la nuova e' pubblica ed elaborata. Circa 110 punti. Al massimo 3 video cancellati al giorno (`coda/esiti/cancellati.json`). Il collegamento cambia; visite, commenti, playlist e post Telegram della vecchia non passano. Dal PC:
`docker compose run --rm youtube sostituisci NOME_2 --vecchio=ID --modo privato --si`
I testi del canale aspettano invece la fine del lavoro in corso, al massimo mezz'ora: poi non partono. I testi con l'AI non aspettano nessuno. Le regole intere sono in testa a `pannello/operaio.py`.

## Descrizioni: affiliazioni e sponsor

Pagina «Descrizioni»: fino a 8 blocchi di testo, prima o dopo la descrizione, per YouTube (di serie), Telegram e TikTok (di serie no: i link non si aprono). Riga di trasparenza e «promozione a pagamento» (`paidProductPlacementDetails.hasPaidProductPlacement`).
Le impostazioni stanno in `coda/richieste/descrizioni/`; cosa è stato messo in ogni video in `uscite/canale/descrizioni/`. I video già caricati cambiano solo con «Aggiorna i video già caricati» (51 punti a video, al massimo 150 per volta).
Nella descrizione non c'è nessun segno nascosto: si tolgono solo paragrafi identici a quelli messi; se sono stati ritoccati a mano il video viene saltato. I crediti delle immagini restano in fondo.
Short e video lunghi: «Collega il video lungo» / «Collega gli Short» mettono il link nelle due descrizioni (stesso meccanismo; i video senza durata nota o non sul PC si riconoscono per durata, fino a 3 minuti = Short). Il «Video correlato» degli Short non si imposta con la Data API: la pagina apre YouTube Studio e si sceglie a mano.

## Numeri del canale
Pagina **Musica**: si caricano i brani (mp3, wav, m4a, aac, flac, ogg, opus; 90 MB e un'ora l'uno), poi in «Scrivi» si sceglie quello del video e il volume, con un cursore da 0.05 a 0.8 (nel copione vale da 0 a 2: se sta fuori dal cursore la pagina lo dice, e resta così finché non si toglie la spunta o non si muove il cursore). «Ascolta voce e musica» fa sentire l'equilibrio con la voce del progetto o, se manca, con quella di un altro progetto fatto sul PC: non chiama nessun servizio AI. I file stanno in `musica/`. Li apre solo il montatore, che non ha rete né segreti: li rifà in AAC a volume pari, senza copertine né etichette. Nel montaggio la musica entra e esce piano, ricomincia se è corta e si abbassa sotto la voce. Un brano usato da un video non ancora su YouTube non si elimina.
**Brano predefinito**, nella pagina Musica: «Usa per tutti i prossimi video» fa partire ogni copione nuovo con quel brano e quel volume già scelti in «Scrivi», dove si cambiano o si tolgono per quel video. I progetti che ci sono già non cambiano, e nemmeno le versioni nuove e le traduzioni fatte da un progetto: tengono la sua scelta. Vale per i video scritti dalla dashboard, non per i `video.json` scritti a mano. Lo scrive il montatore in `musica/predefinito.json`; se il brano viene eliminato, o il file è rovinato, i video nuovi partono senza musica. Una bozza ripresa in «Scrivi» tiene la sua scelta, anche «Nessuna»; se il suo brano non c'è più riparte da «Nessuna», e lo dice.

Pagina **Numeri**: visite, tempo guardato, iscritti, uscite dei video e i dieci più visti, per 28 giorni, 12 mesi (52 settimane) o tutto; sotto, l'uso dell'AI. L'operaio legge YouTube circa ogni ora,
da solo e da fermo (dietro un lavoro lungo aspetta, e lascia il posto a ogni richiesta), e scrive `uscite/statistiche.json`: la pagina legge solo quel file. «Aggiorna i numeri» rilegge subito; a mano: `python /app/statistiche.py` nel contenitore `studio`.
Il giorno per giorno è di YouTube Analytics, che arriva due o tre giorni dopo: tempo guardato e iscritti si fermano lì, e la pagina scrive il giorno. Le visite arrivano invece a ora: ai giorni contati si aggiungono quelle dopo, prese dai contatori. Dei video usciti da meno di 28 giorni: contatore meno quello che Analytics ha già contato. Dei più vecchi: quanto è cresciuto il contatore da allora, guardando le letture tenute nel file (una al giorno, dodici al massimo; fra due letture si va in proporzione, quindi è una stima). Nel grafico sono tratteggiate, con scritto «stima»: una colonna per ogni giorno di YouTube (da mezzanotte a mezzanotte in California, qui verso le 9 di mattina), divise guardando la prima e l'ultima lettura di ogni giorno (24 al massimo nel file). Due giorni si separano solo se le letture attorno a quella mezzanotte distano al massimo 12 ore: altrimenti, per esempio a PC spento, restano in una colonna sola («30-31 dic»). Prima della sua ora di uscita un video valeva zero: lì non serve una lettura. La somma è sempre quella dei contatori, e quando YouTube conta un giorno la sua stima lascia il posto al numero vero. In 12 mesi e Tutto la stima sta dentro la sua settimana o il suo mese, come parte tratteggiata. Nei primi tre o quattro giorni dopo l'installazione quelle letture mancano ancora: la pagina lo dice, i 28 giorni e i 12 mesi si contano fino all'ultimo giorno contato, più la stima dei giorni dopo, e il confronto col periodo prima si fa solo fra giorni contati; poi finiscono a oggi. Un video cancellato da poco tiene le visite dell'ultima lettura finché Analytics non ci arriva.
Una lettura costa 2 punti più 2 ogni 50 video del canale: 4 fino a 50 video, 96 al giorno. Oltre 450 video (contando anche i privati) si legge più di rado, anche dopo un guasto, per restare sotto 500 punti al giorno. Le richieste ad Analytics non tolgono punti. Se manca il permesso, la pagina lo dice: rifare «Collegare il canale» lasciando spuntata la voce di YouTube Analytics.
Pagina **Consigli**: «Nuovo report» fa scrivere all'AI che scegli un report sui dati che il programma ha già sul PC (password, chiavi, indirizzi e percorsi non partono); i report restano 30 giorni. In fondo ci sono i **Temi**: le tue serie, con «come trattarlo» per il modello e il piano della settimana; in «Scrivi» se ne sceglie uno e si scrivono solo i dettagli.
**Idee**, nella stessa pagina: una volta alla settimana (o con «Aggiorna i consigli», al massimo ogni ora) l'operaio legge gli ultimi 12 video pubblici e cerca su YouTube, in Italia e negli ultimi 60 giorni, sugli argomenti dei tre più visti, brani musicali esclusi. Costa di solito 5 punti e al massimo 3 ricerche, che hanno un tetto a parte. Le idee le scrive l'AI solo con una chiave che non costa; senza, restano i numeri. «Scrivi il copione» porta l'idea in «Scrivi».
Le regole dell'API di YouTube vietano medie, percentuali e punteggi ricavati dai suoi dati e di tenere più di 30 giorni i numeri dei video altrui: la pagina non lo fa. A mano: `python /app/consigli.py`; il file è `uscite/consigli.json`.
Gli stati dei video si rileggono ogni 15 minuti (1 punto ogni 50 video) o con «Aggiorna stati» (`python /app/youtube.py stati`).
Il nome in testata è `TITOLO` in `.env` (al massimo 40 caratteri); senza, «Il mio canale».
Con `FOTO=<cartella>` `collaudo_numeri.py` salva le pagine a 360, 390 e 1280.

## Collegamenti e testi con l'AI
Pagina **Collegamenti**, in tre gruppi (Servizi AI; Immagini e video; Pubblicazione): Gemini (con chiave, o col proprio conto Google), OpenAI (con chiave, o col proprio piano ChatGPT), Claude (a consumo, o col proprio abbonamento), Grok, DeepSeek, un bot Telegram, TikTok (con Buffer, di cui si vede la scadenza della chiave, con avviso da 30 giorni prima), e i modelli sul PC (Ollama e programmi compatibili con OpenAI). «Collega un servizio» guida passo per passo.
La chiave si chiude nella pagina in una busta che apre solo l'operaio e non si rivede piu'. Chiavi e bot di `.env` e `segreti/telegram.env` restano validi: la pagina li mostra ma non li cambia.
Di ogni chiave si vedono nome, tipo e ultime 3 lettere; «Togli» la cancella davvero dal deposito, dopo una conferma.
**Abbonamenti Claude, Gemini e ChatGPT: mai provati con un conto vero**, solo contro servizi finti.
**Claude, abbonamento** (facoltativo): `avvia claude` dal PC prepara un contenitore a parte, `claude`, con Claude Code originale, e fa entrare col proprio conto; `avvia claude esci` scollega.
L'accesso sta in `segreti_claude/`: la pagina e l'operaio non lo vedono. Usa gli stessi limiti di Claude Code, si contano richieste e token. Non passa mai da solo a «Claude, a consumo», ne' il contrario. Collaudo: `python tests/collaudo_claude.py`.

**Gemini, abbonamento** (facoltativo): `avvia gemini` dal PC prepara il contenitore `gemini` con Antigravity CLI (`agy`) originale di Google, non modificato, e fa entrare col proprio conto personale: gratuito, Google AI Pro o Ultra. `avvia gemini esci` scollega.
Fa solo i testi, uno per volta; la voce resta con le chiavi Gemini. L'accesso sta in `segreti_gemini/`: la pagina e l'operaio non lo vedono. Modelli e quota li dice il programma. I crediti a pagamento sono tenuti spenti. Non passa mai da solo alla chiave, ne' il contrario.
**Con l'abbonamento Google puo' usare testi e risposte per migliorare i suoi prodotti, e delle persone possono leggerli.** Coda e servente sono quelli di `claude/servente.py`; quello che cambia sta in `gemini/servente_gemini.py`. Collaudo: `python tests/collaudo_gemini.py` (la parte «vero» usa l'agy originale contro una Google finta, senza rete; vuole `GEMINI=` con l'immagine gia' costruita).

**ChatGPT, abbonamento** (facoltativo): `avvia codex` dal PC prepara il contenitore `codex` con Codex CLI originale di OpenAI (`@openai/codex`), non modificato, e fa entrare col proprio piano ChatGPT col codice del dispositivo (un indirizzo da aprire nel browser e un codice da scriverci; il codice va prima abilitato nelle impostazioni di sicurezza di ChatGPT). `avvia codex esci` scollega.
Fa solo i testi, uno per volta. L'accesso sta in `segreti_codex/`: la pagina e l'operaio non lo vedono. Modelli e quanto resta li dice il programma. Un accesso con chiave API non viene usato. Non passa mai da solo a «OpenAI» con chiave, ne' il contrario.
**Crediti:** finito il piano, OpenAI puo' usare i crediti che hai gia' sul conto e non c'e' un'impostazione che lo vieti. Per questo il limite si legge prima di ogni richiesta: se e' raggiunto, o non si riesce a leggerlo, la richiesta non parte; coi crediti sul conto ci si ferma gia' al 95% del piano. Una richiesta partita poco sotto la soglia puo' comunque superarla.
OpenAI consiglia la chiave API per le automazioni, e l'accesso di `app-server` non e' permesso per servizi commerciali o ospitati per altri: solo uso tuo, sul tuo PC. Il servente e' `codex/servente_codex.py`. Collaudo: `python tests/collaudo_codex.py` (la parte «vero» usa il codex originale contro una OpenAI finta, senza rete; vuole `CODEX=` con l'immagine gia' costruita).
Se c'e' un bot messo dalla pagina, Telegram usa quello (l'ultimo messo). Spesa, token e quanto resta sono contati da qui: stime, la fattura vera e' sul sito del servizio.
Alzare un tetto, passare una chiave a «A pagamento» o usarla per la voce chiede il codice (o la password). Sopra tutto c'e' un massimo che si cambia solo sul PC: `TETTO_MASSIMO_GIORNO` (5) e `TETTO_MASSIMO_MESE` (20), dollari, per tutte
le chiavi a pagamento messe dalla pagina insieme. Un modello senza prezzo noto non parte con una chiave a pagamento. I registri delle spese stanno in `conti/`: non cancellarli, da li' si contano i tetti.
Come togliere un video, cambiare i testi e le cose da fare sul PC sono nella pagina **Aiuto** (`/aiuto`).
Pagina **Scrivi**: copione, titolo descrizione e tag, traduzione. Il risultato si corregge e si salva come progetto nuovo; sopra uno esistente solo spuntando la casella, e il testo di prima resta accanto (`video.json.prima_...`).
In «Di cosa parla il video» e nelle note si possono mettere anche richieste: tono, inizio, chiusura, numero di scene, cosa dire o non dire, una scena in piu'. Battono lo stile di serie, che da solo non saluta.
**Invito finale**: ogni copione nuovo finisce con una scena di pochi secondi che invita a iscriversi e a mettere mi piace, a voce e scritta, dentro la durata e il numero di scene chiesti. Parla di quel video: riga sotto o voce ne nominano l'argomento, l'immagine ne mostra l'oggetto; un invito generico, o che promette date e premi, si fa rifare. Vale lo stesso per un invito in un'altra lingua. Se l'AI non ce la fa la mette il programma, col titolo del video fra virgolette (i tag solo se il titolo non si puo' dire) e l'immagine della scena piu' attinente (`INVITI` in `app/ai.py`: it, en, es, fr, de, pt, pt-BR; nelle altre lingue lo dice e basta). «Niente invito finale», «solo un like» o «solo all'inizio» nelle note valgono di piu'. Nel foglio c'e' la casella «Invito finale», accesa: salvando aggiunge la scena se manca, mai doppia, e se il testo del programma cita il titolo di prima lo aggiorna; spenta, toglie l'ultima scena solo se dice l'invito e basta (se c'e' altro la lascia e lo scrive) e lo si ricorda (`"invito": false` in `video.json`). I progetti gia' fatti cambiano solo se si salvano da li'. Video con l'audio suo o senza voce: niente aggiunto.
Quelle non seguite si leggono in cima al foglio, prima di salvare: «Richiesta non seguita: ...». Invito e numero di scene li controlla il programma, quando sono scritti come ordini («alla fine invita a iscriversi», «fai 6 scene»); per le altre vale quello che dice il modello: rileggere.
Un testo di altri si incolla fra virgolette dopo «questo articolo:»: cosi' i suoi «iscriviti» non valgono come richieste.
Un testo non passa mai da solo a un'altra chiave. Voce e testi con la stessa chiave Gemini consumano lo stesso tetto.
Tutte le voci di `.env` sono spiegate in [.env.example](.env.example). Per i modelli e i conti, tutte facoltative: `OLLAMA_URL` (di serie `http://host.docker.internal:11434`), `OLLAMA_MODELLO`, `LOCALI` (`Nome=http://indirizzo:porta`, piu' d'uno con la virgola),
`FUSO` (fuso dei conti; la pagina mostra le ore italiane).
Su Linux Ollama ascolta solo su 127.0.0.1: per farlo vedere all'operaio si usano i due file pronti in `strumenti/linux/` (le istruzioni sono in cima a `ollama-docker.socket`), che aprono la strada ai soli contenitori. Mai farlo ascoltare su internet.

## Aprirla da fuori casa (facoltativo)
Di serie la pagina si vede e si comanda solo da questo computer. Per usarla da un indirizzo tuo serve un tunnel https (pensato per Cloudflare Tunnel) che porti a `127.0.0.1:8790`, mai una porta aperta sul router.
In `.env` scrivi `ORIGINE=https://studio.example.com`: senza, da quell'indirizzo la pagina rifiuta l'accesso e ogni comando. L'indirizzo di chi si collega si legge solo da `cf-connecting-ip`, che scrive Cloudflare: con un altro tunnel i freni ai tentativi
valgono per tutti insieme e il registro non ha l'indirizzo. Prima attiva il codice a 6 cifre e leggi [SICUREZZA.md](SICUREZZA.md).

## Collaudi
Tutto finto: nessuna chiamata a YouTube, Telegram, Buffer o servizi AI. `collaudo.py` gira nel contenitore (comando in alto), come `collaudo_ai.py`, `collaudo_tg.py`, `collaudo_punti.py`, `collaudo_canale.py`, `collaudo_cartelle.py`, `collaudo_tiktok.py`, `collaudo_instagram.py` e `collaudo_immagini.py` (`svelto` salta i montaggi). Dal PC, con Docker: `python tests/collaudo_pannello.py`, `collaudo_pagina_canale.py`,
`collaudo_collegamenti.py`, `collaudo_immagini_pagina.py`, `collaudo_numeri.py`, `collaudo_insieme.py` (chi gira insieme a chi), `collaudo_da_solo.py` («Fai tutto») e `collaudo_vuote.py` (scene vuote, foto e video caricati a mano). Le prove di TikTok nella dashboard stanno in `prove_tiktok.py`, che `collaudo_pannello.py` lancia da solo (`PARTI="tiktok tiktok_no browser_tiktok"` solo quelle). `STUDIO` e `PANNELLO_IMG` provano immagini diverse da `:latest`. Uno per volta quelli che accendono la dashboard: usano la stessa rete di prova.

## Due copie sullo stesso computer
La seconda copia spegnerebbe e rifarebbe i contenitori della prima: prima di lanciare `avvia` imposta nel terminale `COMPOSE_PROJECT_NAME`, `STUDIO_PORTA`, `STUDIO_RETE`, `STUDIO_IMMAGINE` e `STUDIO_IMMAGINE_PANNELLO` con valori diversi.

## Spostarlo
Copiare la cartella intera (con `.env`, `segreti/` se gia' collegato: e' l'accesso al canale, `segreti_pannello/` e `segreti_collegamenti/`: li' ci sono le chiavi AI e quella che le apre, `segreti_claude/`, `segreti_gemini/` e `segreti_codex/`: gli accessi agli abbonamenti, `conti/`: le spese gia' fatte), aggiornare `AVVISI_CASA` in `.env` e rifare `docker compose build`.
Su Linux le cartelle devono essere scrivibili dall'utente del container: `STUDIO_UID` e `STUDIO_GID` in `.env` (di serie 1000).
`collega` si fa dal computer che ha il browser: su un server, farlo sul PC e copiare `segreti/`. Poi `chmod 700 segreti && chmod 600 .env segreti/*.json`.
