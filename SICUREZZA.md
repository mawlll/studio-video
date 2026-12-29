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
| O | rete di base, nessuna porta; raggiunge il PC (`host.docker.internal`) per Ollama | `segreti/` (YouTube, Telegram), `segreti_collegamenti/` (chiavi AI e chiave che le apre), chiavi Gemini di `.env` | `uscite`, `progetti` (solo `app/bozza.py`), `segreti`, `segreti_collegamenti`, `coda/*` tranne `sicurezza` e, di `avvisi`, solo `avvisi/operaio`; `conti` (spese) |
| M | nessuna | nessuno | `uscite`, `coda/montaggio`, `coda/avvisi/montatore` |
| A | rete di base, nessuna porta | `AVVISI_ID` e `AVVISI_TOKEN`, da `.env` | `coda/avvisi` |
| `sposta_accesso` | nessuna | `segreti/` e `segreti_pannello/`, un attimo a ogni accensione | le stesse due |

Tutto [T]: la parte «vicini» accende il compose vero su una copia finta e guarda montaggi, reti, porte e tetti.
`compose.accesso.yml` (solo `avvia password` e `avvia codice`): nessuna rete, `segreti/` e `segreti_pannello/`, più `pannello/` in sola lettura per il disegno del codice.
Cartelle del PC (`avvia cartelle`): in sola lettura e solo in `studio`, senza rete né segreti; nessun servizio della dashboard le monta [P].
A mano (`compose.yml`): `voce` e `youtube` vedono `segreti_collegamenti/` in sola lettura. `conti/` lo vedono solo O e `voce`: M no [T].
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
| Pagina Numeri e letture | c'è | [T] P legge solo `uscite/statistiche.json`, `stati_canale.json` e `punti.jsonl`: tipi, date e id controllati, titoli innocui, file rotto uguale a nessun dato. `/lettura` accetta solo `stati` e `statistiche`, con gettone e Origin, una per volta e non due nello stesso minuto; O ricontrolla |
| Pagina Canale | c'è | [T] legge solo `uscite/canale/`; testi mostrati come testo; ogni modifica vuole anteprima, conferma usa e getta, gettone e Origin; O rilegge i testi veri e si ferma se sono cambiati nel frattempo; testi mai negli argomenti dei comandi; copia dei testi di prima |
| Togliere e annullare | c'è | [T] una conferma sola, passa davanti alla fila; ferma le pubblicazioni e i post in attesa dello stesso video; se una delle due metà fallisce l'altra si fa lo stesso |
| Pagina Account | c'è | [T] ogni cambio vuole password e, se attivo, un codice nuovo; stessi freni; 5 errori chiudono la sessione; gli altri accessi e i dispositivi decadono; riga nel registro e avviso. «Esci da tutti» non chiede la password: può solo chiudere |

## Collegamenti e testi con l'AI
| Regola | Stato | Prova o motivo |
|---|---|---|
| Chiave solo in entrata | c'è | [T] P la chiude (X25519, ChaCha20-Poly1305), O l'apre. Mai in chiaro in coda, esiti, registri, errori, pagine: cercata su tutto il disco della copia. Si vedono le ultime 4 cifre |
| Aggiungere e togliere | c'è | [T] vuole il codice nuovo, o la password se il codice non è attivo; togliere ha una pagina di conferma |
| Corsia sua in O | c'è | [T] `coda/richieste/ai`, sette azioni e campi chiusi; richiesta tolta dalla fila prima di partire: se O cade non si ripaga |
| Spesa | c'è | [T] tetto al giorno e al mese per chiave, prenotato prima; voce e testi insieme; registro illeggibile, o con più di tre righe rovinate, = niente a pagamento; nessun passaggio da solo a un'altra chiave |
| Alzare la spesa | c'è | [T] tetto più alto, tipo «a pagamento» e uso per la voce vogliono codice o password; abbassare è libero. Tetto vuoto rifiutato. Massimo di tutte le chiavi messe dalla pagina in `.env` (5 al giorno, 20 al mese): dalla pagina non si tocca. Modello senza prezzo: rifiutato |
| Chiave tolta o cambiata di tipo | c'è | [T] quello che ha speso resta nei conti |
| Testi dell'AI | non fidati | [T] ripuliti da `ai.py`, mostrati come testo, salvati solo nei campi di testo di `video.json`: mai percorsi o stili |
| Indirizzi locali | c'è | solo da `.env`, mai dalla pagina, solo IP privati [T] |

Limiti: chi prende P mentre una chiave viene incollata la vede passare. La chiave che apre l'archivio sta nella stessa cartella dell'archivio: la busta protegge coda e copie del solo elenco, non da chi legge tutta `segreti_collegamenti/`.
O può scrivere in `progetti/`. I testi mandati ai servizi li legge il servizio.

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
1. M scrive in `uscite/`, dove stanno anche `caricato.json` e `telegram_fatti.json`: una ripresa malevola che bucasse ffmpeg potrebbe falsificarli o cambiare un video. Non potrebbe mandare fuori niente da sola.
   Code (FIFO), collegamenti e lucchetti tenuti presi al posto dei file di `uscite/` non fermano «Metti privato» [T]: gli stati si aspettano al massimo 15 secondi, i punti mezzo. Il registro di Telegram (`telegram.blocco`) invece resta comune: tenendolo preso M può far fallire «Togli da Telegram», e la pagina lo dice.
2. Collegamenti simbolici: i file da mandare si aprono senza seguirli e si legge quello aperto [T]. Provato in contenitori Linux, non su altri filesystem.
   Anche gli stati (`caricato.json`, `stati_canale.json`) e il loro blocco si aprono così [T]. Così anche `uscite/canale/` (elenco, storia, copertine, blocco), i registri di Telegram e dei punti e i numeri: un collegamento al loro posto dà errore e fuori non si scrive niente [T].
3. `docker inspect` mostra `AVVISI_TOKEN` a chi comanda Docker su questo PC.
4. `compose.yml` (comandi a mano) non ha tetti: `studio monta` da lì può usare molta più memoria.
5. `avvia.ps1` provato su Docker Desktop per Windows, `avvia.sh` su Docker Engine per Linux (dentro un contenitore, immagini già pronte) [P]. Mac: mai provato.
6. L'indirizzo di chi si collega viene da `cf-connecting-ip`: chi raggiunge la porta senza passare da Cloudflare può scriverlo a piacere, ma la porta è solo su questo computer. Con un tunnel diverso i freni valgono per tutti insieme.
