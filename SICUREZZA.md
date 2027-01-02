# Sicurezza: regole e stato
Prove: [T] = collaudo automatico (`tests/`), [P] = visto a mano su una copia usa e getta, [C] = solo letto nel codice.
P = pagina (`pannello`, 8790), O = `operaio`, M = `montatore`, A = `avvisi`.

## In breve
- Di serie la pagina si raggiunge solo da questo computer. Non pubblicare mai la porta su `0.0.0.0` e non aprirla sul router.
- Da fuori solo con un tunnel https e `ORIGINE` in `.env`. Attiva prima il codice a 6 cifre: la pagina comanda un canale vero.
- `.env`, `segreti/`, `segreti_pannello/`, `segreti_collegamenti/` e `conti/` sono tuoi: mai in un repository, in una chat o in uno screenshot.
- Hai trovato un difetto di sicurezza? Segnalalo in privato dalla scheda «Security» del repository, se attiva, senza pubblicare chiavi o dati veri.

## Chi vede cosa
| | Rete | Segreti | Scrive in |
|---|---|---|---|
| P | sua, solo IPv6, porta su 127.0.0.1 | solo `segreti_pannello/` | `segreti_pannello` (pagina Account), `coda/richieste`, `coda/sicurezza`, `coda/avvisi/pannello` |
| O | rete di base, nessuna porta; raggiunge il PC (`host.docker.internal`) per Ollama | `segreti/` (YouTube, Telegram), `segreti_collegamenti/` (chiavi AI, bot, Buffer, e chiave che le apre), chiavi Gemini di `.env` | `uscite`, `progetti` (solo `app/bozza.py` e `app/voce.py`), `segreti`, `segreti_collegamenti`, `coda/*` tranne `sicurezza` e, di `avvisi`, solo `avvisi/operaio`; `conti` (spese) |
| M | nessuna | nessuno | `uscite`, `coda/montaggio`, `coda/avvisi/montatore` |
| A | rete di base, nessuna porta | `AVVISI_ID` e `AVVISI_TOKEN`, da `.env` | `coda/avvisi` |
| C = `claude`, facoltativo | rete di base, nessuna porta | solo `segreti_claude/` (l'accesso all'abbonamento Claude). Nessun altro lo monta | `segreti_claude`, `coda/claude` |
| G = `gemini`, facoltativo | rete di base, nessuna porta | solo `segreti_gemini/` (l'accesso al conto Google). Nessun altro lo monta | `segreti_gemini`, `coda/gemini` |
| X = `codex`, facoltativo | rete di base, nessuna porta | solo `segreti_codex/` (l'accesso al piano ChatGPT). Nessun altro lo monta | `segreti_codex`, `coda/codex` |
| `sposta_accesso` | nessuna | `segreti/` e `segreti_pannello/`, un attimo a ogni accensione | le stesse due |

Tutto [T]: la parte «vicini» accende il compose vero su una copia finta e guarda montaggi, reti, porte e tetti.
`compose.accesso.yml` (solo `avvia password` e `avvia codice`): nessuna rete, `segreti/` e `segreti_pannello/`, più `pannello/` in sola lettura per il disegno del codice.
Cartelle del PC (`avvia cartelle`): in sola lettura e solo in `studio`, senza rete né segreti; nessun servizio della dashboard le monta [P].
A mano (`compose.yml`): `voce`, `youtube` e `immagini` vedono `segreti_collegamenti/` in sola lettura. `conti/` lo vedono solo O, `voce` e `immagini`: M no [T].
Chi gira insieme a chi: O ha una fila sola e due lucchetti, `una_sola` in `coda/montaggio/` (comune con M) e `fuori` in `coda/esiti/` (solo O: M non può tenere fermo chi toglie un video [T]), tenuti anche dal comando partito: se O o M cadono, il lavoro dopo aspetta [T]. Le azioni lunghe (montaggio, caricamento, lettura del canale) tengono `una_sola`;
metti privato, togli e annulla tengono `fuori` e passano accanto alle lunghe; pubblica, post e cambio dei testi li prendono tutti e due, quindi mai insieme a chi toglie [T] `collaudo_insieme.py`, `collaudo_pannello.py`.
Se la fila aspetta un lucchetto da più di 6 minuti, O lo scrive nel registro, manda un avviso e la pagina lo dice [T].
O non si fida di M: esito controllato e ripulito, video con un collegamento fra i suoi file mai caricato [T].

## Superficie e accesso
| Regola | Stato | Prova o motivo |
|---|---|---|
| Porte solo su 127.0.0.1 | c'è | [T] solo P |
| Comandi solo dagli indirizzi noti | c'è | [T] `http://127.0.0.1`, `http://[::1]` e quelli scritti in `ORIGINE`; le voci scritte male non contano |
| Chi entra | c'è | Un utente solo: nome, password e, se attivato, codice a 6 cifre |
| Cancello unico, pagina di accesso identica | c'è | [T] 18 indirizzi uguali byte per byte. Eccezione voluta: `/robots.txt` |
| Freni 30/min fuori, 120 dentro, 10 accessi; blocco dopo 10 errori | c'è | [T] |
| IP solo da `cf-connecting-ip` | c'è | [T] mai `X-Forwarded-For`; gli altri container non raggiungono P |
| Tetti prima dei calcoli, controlli chiusi in caso di guasto | c'è | [T] |
| Codice a 6 cifre una volta sola, anche dopo riavvio | c'è | [T] |
| Cookie `__Host-`, Secure, HttpOnly, Strict; Origin e gettone | c'è | [T] solo in `http` da questo computer, senza segni di tunnel: nomi `casa-`, senza Secure (Safari li rifiuta). Fuori non valgono, nemmeno rinominati (firma diversa). Resta: i cookie non distinguono le porte, quindi un altro servizio su `127.0.0.1` aperto nello stesso browser li riceve (chi li ha è dentro) o ne pianta di falsi (e chiude fuori) |
| Conferma, doppio clic, mai due caricamenti | c'è | [T] conferma usa e getta, `presi/` con O_EXCL, O ricontrolla tutto |
| Accesso separato dai segreti del canale | c'è | [T] `segreti/pannello.json` si sposta da solo in `segreti_pannello/`, stessi password e codice. Se ce n'è già uno nuovo vale quello: O non può decidere chi entra |
| Codice facoltativo | c'è | [T] il file deve dirlo (`senza_codice`): se il codice manca e basta, non entra nessuno. Porta, rifiuti e tempi uguali con e senza |
| Pagina Numeri e letture | c'è | [T] P legge solo `uscite/statistiche.json`, `stati_canale.json` e `punti.jsonl`: tipi, date e id controllati, titoli innocui, file rotto o con un'ora assurda uguale a nessun dato, anche nei contatori di adesso. `/lettura` accetta solo `stati` e `statistiche`, con gettone e Origin, una per volta e non due nello stesso minuto; O ricontrolla |
| Pagina Canale | c'è | [T] legge solo `uscite/canale/`; testi mostrati come testo; ogni modifica vuole anteprima, conferma usa e getta, gettone e Origin; O rilegge i testi veri e si ferma se sono cambiati nel frattempo; testi mai negli argomenti dei comandi; copia dei testi di prima |
| Togliere e annullare | c'è | [T] una conferma sola, passa davanti alla fila; ferma le pubblicazioni e i post in attesa dello stesso video; se una delle due metà fallisce l'altra si fa lo stesso |
| Pagina Account | c'è | [T] ogni cambio vuole password e, se attivo, un codice nuovo; stessi freni; 5 errori chiudono la sessione; gli altri accessi e i dispositivi decadono; riga nel registro e avviso. «Esci da tutti» non chiede la password: può solo chiudere |

## Collegamenti e testi con l'AI
| Regola | Stato | Prova o motivo |
|---|---|---|
| Chiave solo in entrata | c'è | [T] P la chiude (X25519, ChaCha20-Poly1305), O l'apre. Mai in chiaro in coda, esiti, registri, errori, pagine: cercata su tutto il disco della copia. Si vedono le ultime 3 lettere |
| Aggiungere e togliere | c'è | [T] vuole il codice nuovo, o la password se il codice non è attivo; togliere ha una pagina di conferma |
| Corsia sua in O | c'è | [T] `coda/richieste/ai`, otto azioni e campi chiusi; richiesta tolta dalla fila prima di partire: se O cade non si ripaga |
| Spesa | c'è | [T] tetto al giorno e al mese per chiave, prenotato prima; voce e testi insieme; registro illeggibile, o con più di tre righe rovinate, = niente a pagamento; nessun passaggio da solo a un'altra chiave |
| Alzare la spesa | c'è | [T] tetto più alto, tipo «a pagamento» e uso per la voce vogliono codice o password; abbassare è libero. Tetto vuoto rifiutato. Massimo di tutte le chiavi messe dalla pagina in `.env` (5 al giorno, 20 al mese): dalla pagina non si tocca. Modello senza prezzo: rifiutato |
| «Fai tutto» e voce dalla pagina | c'è | [T] P chiede solo `tutto`, `voce`, `ferma`, senza parametri: O sceglie il passo e lancia `app/voce.py` con gli stessi tetti di sempre. Chi entra nella pagina ora può far leggere un copione a pagamento, ma non oltre i tetti, che dalla pagina si alzano solo con codice o password. Mai la pubblicazione. Dopo un riavvio non riparte niente da solo; esito incerto del caricamento = fermo. `collaudo_da_solo.py` |
| «Programma» | c'è | [T] conferma obbligatoria; P manda solo una data in formato fisso (O rifiuta il resto). Solo video privati e mai usciti; dopo la modifica si ricontrolla la data detta da YouTube. Finché c'è una data, «Elimina» è bloccato |
| «Elimina» e cestino | c'è | [T] P chiede `elimina`, `rimetti`, `svuota` e mostra la conferma; solo O sposta i file. Nomi con regole chiuse, niente percorsi, collegamenti simbolici mai seguiti. Rifiutata per un video pubblicato (anche se poi rimesso privato, quando da qui si è visto), per un caricamento dall'esito incerto e mentre si lavora. Chi entra nella pagina può mettere nel cestino i video mai pubblicati e cancellarli per sempre con una seconda conferma. Registri delle spese mai toccati. `collaudo_da_solo.py` |
| Chiave tolta o cambiata di tipo | c'è | [T] quello che ha speso resta nei conti |
| Chiave tolta | c'è | [T] sparisce da `collegamenti.json`, busta compresa. Quelle di `.env` e `telegram.env` si tolgono solo sul PC |
| Claude a consumo e abbonamento separati | c'è | [T] nessun passaggio da solo, in nessuna direzione. A Claude Code non arriva nessuna variabile `ANTHROPIC_*`; se dice che sta per usare una chiave, o se il conto non è un abbonamento, il lavoro si ferma |
| Accesso all'abbonamento | solo dal PC | [T] lo chiede e lo tiene Claude Code originale (`avvia claude`); la pagina non ha un campo per incollarlo e rifiuta `sk-ant-oat` e `sk-ant-ort`. Mai in coda, registri, esiti, pagine. O vede solo `coda/claude` |
| Claude Code | chiuso | [T] senza strumenti, MCP, impostazioni, memoria e sessioni; testo da stdin; uno per volta, con tempo massimo. Versione e impronta fissate in `claude/Dockerfile` |
| Gemini con chiave e abbonamento separati | c'è | [T] nessun passaggio da solo, in nessuna direzione, nemmeno fra i due abbonamenti. Ad Antigravity non arriva nessuna variabile `GEMINI_*` o `GOOGLE_*`. La pagina non ha un campo per l'accesso e rifiuta `ya29.`, `1//0`, `4/0`, `refresh_token` |
| Antigravity CLI | chiuso | [T] programma di Google non modificato, versione e impronta fissate in `gemini/Dockerfile`, aggiornamenti spenti. Contenitore senza root, sola lettura, zero capacità. Un agente senza strumenti e tutti i permessi negati: ognuno dei due ferma da solo scrittura, comandi e letture; se uno strumento parte lo stesso il lavoro si ferma. Mai `--dangerously-skip-permissions`. Testi e registri di agy cancellati dopo ogni lavoro |
| Hook che nega tutto | c'è, ma da solo non basta | [T] con un conto Google finto l'agy 1.6.5 lo carica e non lo chiama; il perché non è accertato e col conto vero non è provato. Anche `--sandbox` qui non ha effetto: il contenitore vieta gli spazi utente che gli servono |
| Crediti a pagamento di Google | spenti | [T] `useG1Credits: false` riscritto e riletto prima di ogni avvio e ripetuto sulla riga di comando; nelle richieste non compare nessun credito |
| ChatGPT con chiave e abbonamento separati | c'è | [T] nessun passaggio da solo, in nessuna direzione. A Codex arrivano solo `PATH`, `LANG`, `HOME` e `CODEX_HOME`: nessuna chiave API. Se l'accesso è a chiave e non a un piano ChatGPT, il lavoro non parte. La pagina non ha un campo per l'accesso e rifiuta i gettoni e il contenuto di `auth.json` |
| Accesso al piano ChatGPT | solo dal PC | [T] lo chiede e lo tiene Codex originale (`avvia codex`, codice del dispositivo); qui di `auth.json` si guarda solo la data. Mai in coda, registri, esiti. Provato con una OpenAI finta, non con un conto vero |
| Codex CLI | chiuso | [T] programma di OpenAI non modificato, versione e impronta fissate in `codex/Dockerfile`. Contenitore senza root, sola lettura, zero capacità. In modo `app-server` con la conversazione isolata al modello non arriva nessuno strumento; se l'isolamento non è confermato non parte nessuna richiesta, e se arriva qualcosa che non è testo il programma viene fermato. Della sua cartella restano solo l'accesso e il numero d'installazione |
| Crediti a consumo di OpenAI | non si possono spegnere | [T] quota letta prima di ogni richiesta: finita o illeggibile, non parte; coi crediti sul conto ci si ferma al 95%. Una richiesta partita poco sotto la soglia può consumarne. Sicuro è solo non avere crediti sul conto |
| Testi dell'AI | non fidati | [T] ripuliti da `ai.py`, mostrati come testo, salvati solo nei campi di testo di `video.json`: mai percorsi o stili |
| Indirizzi locali | c'è | solo da `.env`, mai dalla pagina, solo IP privati [T] |

Limiti: chi prende P mentre una chiave viene incollata la vede passare. La chiave che apre l'archivio sta nella stessa cartella dell'archivio: la busta protegge coda e copie del solo elenco, non da chi legge tutta `segreti_collegamenti/`.
Abbonamenti Claude, Gemini e ChatGPT: mai provati con un conto vero, solo contro servizi finti.

Abbonamento Claude: vale per uso personale, ognuno col suo; Anthropic non permette di prestarlo o di offrirlo ad altri attraverso un programma. L'accesso in `segreti_claude/` è in chiaro, protetto solo dai permessi della cartella. Coi crediti d'uso extra accesi nel conto, oltre il limite si paga: al primo segno (`isUsingOverage`) il lavoro si ferma e fino alla ripresa non ne partono altri, ma quella richiesta può essere già pagata. Sicuro è solo spegnerli in claude.ai.

Abbonamento Gemini: i termini di Antigravity (letti il 29/12/2026) permettono il programma non modificato in modo «headless», anche chiamato da un'altra interfaccia; vietano di usarne i gettoni altrove, di farne un motore per agenti altrui e di condividere o unire conti. Vietato anche usarlo come «raw model proxy» per un agente o un motore altrui: qui c'è un testo per volta chiesto da una persona, un conto solo, ma un agente senza strumenti che risponde a un altro programma ci somiglia, e Google può vederla diversamente (rischio: accesso ad Antigravity sospeso, non il conto Google). Solo maggiorenni e solo conti personali. È la nostra lettura, non un parere di Google. Google può usare testi e risposte per migliorare i suoi prodotti e delle persone possono leggerli: si spegne solo dal conto («Enable Telemetry»). L'accesso in `segreti_gemini/` è in chiaro, protetto solo dai permessi della cartella.

Abbonamento ChatGPT: la documentazione di Codex dice che chi ha costruito un'applicazione locale o aperta sull'accesso di `app-server` può continuare a usarlo, consiglia di passare a «Sign in with ChatGPT» e dice che quell'accesso non è mai stato permesso per servizi commerciali o ospitati; per le automazioni consiglia la chiave API. Qui: uso personale, un conto, sul proprio PC, ognuno col suo. «Sign in with ChatGPT» non è fatto. Non è documentato se questo uso preciso (una dashboard che chiede testi) sia compreso: è la nostra lettura, non un parere di OpenAI. L'interfaccia usata è segnata come sperimentale: cambiando versione va rifatto il collaudo. L'accesso in `segreti_codex/` è in chiaro, protetto solo dai permessi della cartella. Vale quello che hai scelto in ChatGPT sull'uso dei tuoi dati.
O può scrivere in `progetti/`. I testi mandati ai servizi li legge il servizio.

Il report della pagina «Consigli» manda al servizio AI scelto i dati raccolti sul PC (numeri di YouTube e TikTok, titoli, cosa è uscito e quando, progetti, problemi, consumi), ripuliti da segreti, indirizzi e percorsi prima di partire.

## Immagini e clip prese da internet
| Regola | Stato | Prova o motivo |
|---|---|---|
| Chi scarica non apre, chi apre non ha rete | c'è | `immagini.py` guarda solo i primi byte (tipo vero, misure); foto e clip le decodifica `studio`/M, senza rete né segreti |
| Foto e video caricati a mano (`/materiale/carica`) | c'è | [T] sessione, gettone, origine, tetto 90 MB prima di leggere, due alla volta e dieci in attesa, a pezzi su disco con nome nostro in `coda/materiale` (solo P e M). P guarda i primi 16 byte e basta, rifiuta subito se M è spento e toglie i file rimasti senza richiesta. Li apre solo M (`fotografo.py`): tipo dai byte, un decodificatore video per tipo, misure prima di decodificare (12000 per lato, 60 milioni di punti), tempo massimo, uscita riscritta da capo in jpg o mp4 senza dati nascosti. O riceve solo quella, ricontrolla byte e misure, e non apre l'originale. Niente svg, gif, heic |
| Miniatura che la fonte non dà | c'è | [T] O scarica il file con gli stessi controlli di sempre e chiede a M una miniatura in `coda/montaggio/foto`: O non decodifica niente |
| Scena vuota | c'è | [T] «Fai tutto» si ferma prima del montaggio, o del caricamento se un'immagine non si è aperta al montaggio (la dice M in `scheda.json`); caricare o pubblicare vuole la casella, ricontrollata da O (`serve_si`) |
| Host in elenco chiuso, solo https, ricontrollati a ogni rimando | c'è | [T] rimando verso altro host, http, porta diversa, IP privato: rifiutati |
| Solo IP pubblici, collegamento all'IP controllato | c'è | [T] nome che risolve in casa: rifiutato |
| Tetti: byte, pezzi, tempo, numero di scene | c'è | [T] file enorme fermato mentre arriva |
| Chiave mai dietro a un rimando, mai in errori o registri | c'è | [T] |
| Testi delle fonti (titolo, autore, licenza) | non fidati | [T] ripuliti; indirizzo della licenza scelto da noi, non preso da fuori |
| Miniature nella pagina | c'è | [T] file nostro da `progetti/`, nome di forma chiusa, mai un collegamento, 1 MB, tipo letto dai byte (jpg, png, webp); CSP invariata, la pagina non va in rete |
| Controllo delle miniature con Gemini | c'è | [T] solo chiavi gratuite; quella a pagamento passa al processo solo per riconoscerla. A Google vanno miniatura, titolo, voce della scena, parole cercate. Il testo nelle foto non è un'istruzione; risposta a forma chiusa, se è rotta non vale |
| Licenze | c'è | [T] solo CC0, pubblico dominio e CC BY da Commons e Openverse; BY-SA, NC, ND e licenza sconosciuta scartate. Met e Art Institute solo pubblico dominio, Cleveland solo CC0, NASA senza materiale di altri né loghi (filtro sulle parole) |
| Immagini generate (Cloudflare) | c'è | [T] solo con la chiave messa dall'utente, solo per scene senza foto vere; account e token nella stessa busta, token solo nell'intestazione, nessun rimando; tetto 100 al giorno e 12 a giro; descrizione e YouTube le dichiarano. A Cloudflare vanno le parole della scena. Mai provato col servizio vero |

Limiti: le parole cercate arrivano alla fonte. La licenza la dichiara chi pubblica: può sbagliare. Loghi e volti: li cercano i testi e, se acceso, Gemini su una miniatura (di una clip, un fotogramma solo): può sbagliare, guardare prima di pubblicare. Con Gemini vero il controllo è stato misurato solo su un campione piccolo. Se il programma va ad altre persone nell'UE, Google chiede una chiave a pagamento: lì il controllo va spento. Una foto malevola che bucasse ffmpeg o Chromium resta in M, vedi Limiti noti 1.

## Risposte
| Regola | Stato | Prova o motivo |
|---|---|---|
| 5 header ovunque | c'è | [T] su 200, 206, 404, 405, 416, 500 e sul 400 a richiesta HTTP malformata; [C] su 303, 401, 403, 429 |
| CSP con nonce, niente `unsafe-inline` né richieste esterne | c'è | [T] |
| 404, 405, 500 propri; niente `Server`, `/docs` | c'è | [T] |
| `/health`, noindex, CORP, COOP | c'è | [C][T] `/health` non esiste |
| Icona vera | in parte | [C] `/favicon.ico` senza sessione è la pagina di accesso, con sessione 404 |

## Segreti nei testi
| Regola | Stato | Prova o motivo |
|---|---|---|
| Un filtro solo, prima di ogni taglio | c'è | [T] `comune.pulisci`: Telegram, OpenAI, Claude, Grok, Gemini (`AIza`, `AQ.`), Google, Bearer, `utente:password@host`, IP di reti private (anche 100.64.0.0/10), nome del WiFi, campi `password=`; interi e tagliati |
| Dove passa | c'è | [T] registro attacchi, uvicorn, eccezioni non prese, righe dei comandi, esiti di M |
| Righe oltre 4096 byte | c'è | [T] lette fino in fondo e chiuse all'ultimo spazio |
| Errori di Google e Telegram | c'è | [T] solo sigle (`motivi`), mai il testo |
| Caratteri invisibili e a capo | c'è | [T] |

Limiti del filtro: è un elenco di forme. Un pezzo di gettone senza la sua sigla e più corto di 30 caratteri passa; un nome di WiFi si riconosce solo dopo «wifi» o «ssid». Copre anche parole innocue (id delle playlist).

## Segnalazioni dei problemi
| Regola | Stato | Prova o motivo |
|---|---|---|
| Spenta di serie | c'è | [T] senza `SEGNALAZIONI_URL` (solo https, senza credenziali né domande) nessuna voce e 404 |
| Parte solo ciò che si è visto | c'è | [T] anteprima; un testo diverso da quello ripulito torna in anteprima. Il filtro non riconosce nomi di persone, di video o di file senza cartella |
| Invio | c'è | [T] solo da O: niente redirect, tetto sulla risposta, 5 l'ora; testo in nessun registro né esito |
| Raccoglitore `segnalazioni/` | c'è | [T] tetti, 5 header, nessun IP. Limiti per tutti insieme: chi abusa può tener fuori gli altri |

## Registri e avvisi
| Regola | Stato | Prova o motivo |
|---|---|---|
| Errori anche su file | c'è | [T] `coda/sicurezza/errori_pannello.log`, `coda/esiti/errori_operaio.log`, `coda/montaggio/errori_montatore.log`, `coda/avvisi/errori_avvisi.log`: 1 MB x 4 l'uno, solo tipo e punto del codice |
| Avvisi in tempo reale | c'è, **muto** | [T] con Telegram finto. Servono in `.env` `AVVISI_ID` (numero di una persona) e `AVVISI_TOKEN`; l'invio vero non è mai stato provato |
| Cosa avvisa | c'è | errori interni, eccezioni non prese, registro rotto, azione dall'esito incerto, file bloccati da più di un minuto |
| Tetti | c'è | [T] stessa firma 1 ogni 6 ore, 10 l'ora: P 3, O 4, M 2, uno solo per «accesso cambiato». Nessun servizio può consumare il posto degli altri. Rete dal 25º in un'ora. Reggono i riavvii di A; il conto della rete riparte col servizio |
| Biglietto = punto, tipo | c'è | [T] mai testo. Chi l'ha scritto lo dice la cartella: ogni servizio vede solo la sua. Forma chiusa (file, funzione, riga, nome d'errore), senza punti né numeri lunghi: Telegram non ne fa un collegamento. Cartelle o file strani al posto dei biglietti si tolgono e non fermano gli altri; A risulta sano solo se il giro riesce |
| Copie di prova mute | c'è | [T] da sole: `AVVISI_CASA` deve combaciare con la cartella vera montata, se no muto. Anche `AVVISI_ERRORI=false`, o registro o coda in `/tmp` |
| Registro dei tentativi di attacco | c'è | [T] 2 MB x 6, al più 5 righe ogni 10 minuti per (ip, tipo) |
| VPN e datacenter | non serve | Un utente solo |

## Container
| Regola | Stato | Prova o motivo |
|---|---|---|
| Digest pinnati | c'è | [C] python `8ecf205d...` in entrambi i Dockerfile |
| Non root, sola lettura, cap_drop, no-new-privileges, `pids_limit` | c'è | [T] |
| `mem_limit` e processori | c'è | [T] presenti; misure sotto |
| Controllo di salute | c'è | [T] tutti e quattro: O e M dal battito, A dal suo giro |
| Scansione di immagini e codice | la fai tu | Consigliata prima di aprire la pagina a internet |

Misure indicative:

| Prova | Tempo | Memoria | Tetto messo |
|---|---|---|---|
| M, video animato di circa 4 minuti, 8 processori | circa 3 minuti e mezzo | circa 3,5 GB | 6 GB, 8 processori |
| M, short con la voce sopra un video | 6 s | 0,2 GB | |
| O, caricamento finto da 1 GB | 25 s | 55 MB il comando | 512 MB, 1 |
| P, tutta la parte «rete» dei collaudi | | 153 MB | 384 MB, 1 |
| A, a riposo | | 22 MB | 96 MB, 0,5 |

`cpu_quota` e non `cpus` per M: su un PC con meno processori `cpus` rifiuta di partire. M riduce da solo i processori visti da ffmpeg e Chromium.

## Limiti noti
1. M scrive in `uscite/`, dove stanno anche `caricato.json`, `telegram_fatti.json`, `tiktok_fatti.json`, `instagram_fatti.json` e la copia per TikTok: una ripresa malevola che bucasse ffmpeg potrebbe falsificarli o cambiare un video. Non potrebbe mandare fuori niente da sola.
   Code (FIFO), collegamenti e lucchetti tenuti presi al posto dei file di `uscite/` non fermano «Metti privato» [T]: gli stati si aspettano al massimo 15 secondi, i punti mezzo. Il registro di Telegram (`telegram.blocco`) invece resta comune: tenendolo preso M può far fallire «Togli da Telegram», e la pagina lo dice.
2. Collegamenti simbolici: i file da mandare si aprono senza seguirli e si legge quello aperto [T]. Provato in contenitori Linux, non su altri filesystem.
   Anche gli stati (`caricato.json`, `stati_canale.json`) e il loro blocco si aprono così [T]. Così anche `uscite/canale/` (elenco, storia, copertine, blocco), i registri di Telegram e dei punti e i numeri: un collegamento al loro posto dà errore e fuori non si scrive niente [T].
3. `docker inspect` mostra `AVVISI_TOKEN` a chi comanda Docker su questo PC.
4. `compose.yml` (comandi a mano) non ha tetti: `studio monta` da lì può usare molta più memoria.
5. `avvia.ps1` provato su Docker Desktop per Windows, `avvia.sh` su Docker Engine per Linux (dentro un contenitore, immagini già pronte) [P]. Mac: mai provato.
6. L'indirizzo di chi si collega viene da `cf-connecting-ip`: chi raggiunge la porta senza passare da Cloudflare può scriverlo a piacere, ma la porta è solo su questo computer. Con un tunnel diverso i freni valgono per tutti insieme.
7. TikTok passa da Buffer, un terzo: la sua chiave può pubblicare sul canale collegato. Sta cifrata come le altre, la apre solo O, dura al massimo un anno: la dashboard ne mostra la scadenza (l'API di Buffer non la dice: data in cui è stata incollata più un anno, correggibile) e avvisa da 30 giorni prima. O parla con `api.buffer.com` e `uploads.buffer.com`: nessuna rete e nessun permesso nuovo nel compose. P e M non hanno né la chiave né la rete.
   Niente parte senza la conferma nella pagina; «Fai tutto» non manda niente a TikTok [T]. Si manda solo sul canale visto nella conferma: se in Buffer e' cambiato, no [T]. Chi toglie il video lo toglie anche dalla coda di Buffer, riprovando finche' conferma [T]; se non ci riesce in tempo parte un avviso. Mai due invii: prima di chiedere si scrive «invio», e se la risposta si perde lo decide il proprietario [T]. Provato solo con un Buffer finto che controlla ogni richiesta sul riferimento pubblico: il servizio vero non è mai stato chiamato.
   Instagram usa la stessa chiave, gli stessi due indirizzi e le stesse regole (conferma, canale visto, mai due invii, coda tolta quando si toglie il video): nessun segreto, rete o permesso in più. Anche lì provato solo col Buffer finto [T].

