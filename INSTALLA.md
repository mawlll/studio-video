# Installare Studio Video

Funziona su Windows con Docker Desktop e su Linux con Docker Engine (qui provato solo dentro un container). Il Mac, Intel e Apple Silicon, è previsto ma **non provato**.

Non serve saper programmare: si installa Docker, si lancia un comando, si sceglie una password.
Servono circa 10 GB liberi, internet e un Docker recente (Docker 28 e Compose 2.34, o successivi). La prima accensione dura diversi minuti, le altre pochi secondi.

Prima [scarica il progetto](#scaricare-il-progetto), poi vai alla parte del tuo computer: [Windows](#windows) · [Linux](#linux) · [Mac](#mac). Alla fine leggi [La prima volta](#la-prima-volta).

## Scaricare il progetto

- **Senza Git**: in questa pagina di GitHub premi il bottone verde **Code**, poi **Download ZIP**. Estrai il file e metti la cartella dove vuoi tenerla: è la «cartella del progetto» di cui si parla qui sotto. Se dentro c'è solo un'altra cartella, è quella giusta: ci devono essere `avvia.ps1` e `avvia.sh`.
- **Con Git**: copia l'indirizzo di questa pagina e scrivi `git clone` seguito da quell'indirizzo, poi `cd studio-video`.

## Windows

1. Installa **Docker Desktop** da https://www.docker.com/products/docker-desktop/ e riavvia il PC se lo chiede.
2. Apri Docker Desktop e aspetta la scritta **Engine running**.
3. Clic destro sul file ZIP scaricato, **Estrai tutto**. Apri in Esplora file la cartella estratta, quella con `avvia.ps1`, scrivi `powershell` nella barra dell'indirizzo e premi Invio.
4. Copia questo comando e premi Invio:

       powershell -ExecutionPolicy Bypass -File .\avvia.ps1

Gli altri comandi si scrivono allo stesso modo, aggiungendo una parola in fondo. Per esempio:

       powershell -ExecutionPolicy Bypass -File .\avvia.ps1 ferma

## Linux

1. Installa Docker Engine con Compose seguendo la pagina della tua distribuzione: https://docs.docker.com/engine/install/ (va bene anche Docker Desktop).
2. Permetti al tuo utente di usarlo, poi **esci dalla sessione e rientra**. Attenzione: chi è nel gruppo `docker` può fare tutto sul computer, come l'amministratore.

       sudo usermod -aG docker "$USER"

3. Estrai lo ZIP (o usa `git clone`), apri un terminale nella cartella del progetto, quella con `avvia.sh`, e lancia (senza `sudo`):

       bash avvia.sh

## Mac

Previsto ma non provato, né su Intel né su Apple Silicon: se qualcosa non torna, guarda [Problemi comuni](#problemi-comuni).

1. Guarda quale processore hai: menu Apple, **Informazioni su questo Mac**. «Apple M1, M2, M3...» vuol dire Apple Silicon, altrimenti Intel.
2. Scarica **Docker Desktop** per il tuo processore da https://www.docker.com/products/docker-desktop/, trascinalo in Applicazioni e aprilo.
3. Aspetta la scritta **Engine running**.
4. Apri lo ZIP scaricato con un doppio clic: si estrae da solo. Apri il **Terminale**, scrivi `cd ` (con lo spazio), trascina dentro la cartella estratta e premi Invio. Poi:

       bash avvia.sh

Tieni il progetto dentro la tua cartella utente (per esempio in Documenti): Docker la vede già.
Safari: c'è un accorgimento per l'indirizzo `http://127.0.0.1`, ma non è mai stato provato su un Mac vero. Se dopo la password torna la pagina di accesso, usa Chrome o Firefox.

## La prima volta

Il comando prepara le cartelle, costruisce il programma e poi chiede:

- **nome e password** della dashboard: almeno 14 caratteri. Mentre scrivi non si vede nulla, è normale;
- **il codice a 6 cifre**, consigliato ma facoltativo: premi Invio per farne a meno, oppure scrivi `SI`, apri sul telefono un'app come Google Authenticator o Aegis, aggiungi un account e inquadra il disegno che appare, oppure scrivi a mano la chiave che sta sotto («a tempo»). Poi scrivi il codice che l'app ti mostra. Non fotografare e non mandare a nessuno il disegno o la chiave. Si mette e si toglie quando vuoi anche dalla pagina **Account**.

Alla fine si apre la dashboard: http://127.0.0.1:8790. Si vede solo da questo computer.
Su Linux con Docker Engine l'indirizzo è http://[::1]:8790 (vuol dire lo stesso: «questo computer»). Quello giusto è sempre scritto nell'ultima riga.

La prima pagina, **Canale**, dice «Il canale non è collegato» finché non colleghi il canale YouTube: il link porta ai passi, nella pagina **Aiuto**. Per montare un video non serve nessuna chiave: prova subito con `avvia esegui studio monta esempio_short`, il video esce in `uscite/esempio_short/video.mp4`.

Puoi rilanciare il comando quando vuoi: non cancella e non sovrascrive video, password o impostazioni. Fallo dopo ogni aggiornamento del progetto.

### Dalla pagina, il primo video

1. In **Scrivi** racconta di cosa parla il video. Puoi aggiungere richieste: il tono, quante scene, cosa dire o non dire. Ogni video nuovo chiude con pochi secondi che invitano a iscriversi e mettere mi piace: per non averli, spegni la casella «Invito finale». Quelle non seguite si leggono in cima al foglio, prima di salvare. Serve un servizio AI collegato; il copione si può anche scrivere a mano, in `progetti/<nome>/video.json`.
2. Se vuoi una musica, caricala in **Musica** o direttamente nel foglio. Il volume si regola con un cursore e «Ascolta voce e musica» fa sentire l'effetto. «Usa per tutti i prossimi video» la mette da sola in ogni video nuovo; nel foglio si cambia o si toglie.
3. Premi «Salva e fai tutto»: voce, immagini, montaggio e caricamento privato. Senza canale collegato si ferma prima del caricamento.
4. Se compare **«Attenzione, scena vuota»**, per quella scena non si è trovata nessuna immagine adatta. «Riempi automaticamente» cerca ancora; «Riempi manualmente» prende una tua foto (jpg, png, webp) o un tuo video (mp4, mov, webm), fino a 90 MB. Quando le scene sono piene il lavoro riparte da solo.

Le altre impostazioni si scrivono nel file `.env`: sono spiegate una per una in [.env.example](.env.example).

## Comandi

Nella tabella `avvia` sta per `powershell -ExecutionPolicy Bypass -File .\avvia.ps1` su Windows e per `bash avvia.sh` su Linux e Mac.

| Comando | Cosa fa |
|---|---|
| `avvia` | prepara, costruisce, accende e apre la dashboard |
| `avvia prova` | controlla se è tutto a posto, senza toccare niente |
| `avvia stato` | dice cosa è acceso |
| `avvia ferma` | spegne; i dati restano |
| `avvia password` | cambia la password |
| `avvia codice` | mette il codice a 6 cifre, o lo rifà (telefono nuovo) |
| `avvia claude` | collega il tuo abbonamento Claude (facoltativo); `avvia claude esci` lo scollega |
| `avvia gemini` | collega il tuo conto Google, gratuito o con Google AI Pro o Ultra, per i testi (facoltativo); `avvia gemini esci` lo scollega. Google può usare testi e risposte per migliorare i suoi prodotti, e delle persone possono leggerli |
| `avvia codex` | collega il tuo piano ChatGPT, per i testi (facoltativo); `avvia codex esci` lo scollega. Prima, nelle impostazioni di sicurezza di ChatGPT, va acceso l'accesso col codice del dispositivo |
| `avvia cartelle` | elenca le cartelle del computer collegate |
| `avvia esegui studio nuovo mio_video lungo` | crea il video da preparare, in `progetti/mio_video` (`short` al posto di `lungo` per uno Short) |
| `avvia esegui studio monta mio_video` | monta il video |

**Abbonamenti (`claude`, `gemini`, `codex`): mai provati con un conto vero**, solo contro servizi finti. Con ChatGPT, finito il piano, OpenAI può consumare i crediti che hai già sul conto e non c'è modo di vietarlo: sicuro è solo non averne. Le condizioni di OpenAI non coprono chiaramente questo uso. Prima di collegarne uno leggi [SICUREZZA.md](SICUREZZA.md).

## Far leggere al progetto una cartella del computer

Il progetto vede solo la sua cartella. Se foto e video stanno altrove, puoi collegare quella cartella: il progetto potrà **leggerla, mai modificarla**. La pagina della dashboard non la vede.

    avvia cartelle aggiungi

Trascina la cartella nella finestra, premi Invio, controlla il percorso e scrivi `SI`. Oppure scrivi tutto insieme, con un nome a scelta in fondo:

- Windows: `powershell -ExecutionPolicy Bypass -File .\avvia.ps1 cartelle aggiungi "D:\Video vacanze" vacanze`
- Linux: `bash avvia.sh cartelle aggiungi "$HOME/Video/Vacanze" vacanze`
- Mac: `bash avvia.sh cartelle aggiungi "$HOME/Movies/Vacanze" vacanze`

Poi rilancia `avvia`, che controlla se si legge. Dentro il progetto la cartella si chiama `vacanze`. Si crea il video, si cerca il file e se ne copia uno dentro:

    avvia esegui studio nuovo mio_video lungo
    avvia esegui studio cartelle cerca mare
    avvia esegui studio cartelle copia mio_video "vacanze/Foto e video/Mare.MP4"

Il primo comando serve una volta sola per ogni video. Il secondo scrive il percorso da mettere nel terzo.
La copia prende un nome semplice (`mare.mp4`), da scrivere in `video.json`: `"file": "mare.mp4"`. Il percorso della cartella collegata lì non vale. Si copiano solo musica (mp3, wav, m4a, aac, flac, ogg, opus), video (mp4, mov, m4v, mkv, webm, avi) e foto (png, jpg, webp).

Per scollegarla: `avvia cartelle togli vacanze`. I tuoi file non vengono toccati.

- Collega solo la cartella che serve. Vengono rifiutati: disco intero, cartella utente intera, cartelle di sistema, cartelle nascoste (chiavi e password), questo stesso progetto.
- Se la cartella sta su un disco staccato, `avvia` avvisa e accende senza. Riattacca il disco e rilancia.
- Il comando `docker compose` scritto a mano non vede le cartelle collegate: usa `avvia esegui ...`.
- **Windows**: le cartelle di rete (`\\server\...` e i dischi di rete) e le lettere fatte con `subst` non si possono collegare. Copia i file su un disco del PC.
- **Linux**: il progetto legge con il tuo utente e il tuo gruppo principale. Una cartella che leggi solo grazie a un altro gruppo (dischi condivisi, NAS) non la vede: `avvia` dice «NON si legge». Rimedio: `stat -c %g "/percorso/cartella"` dà il numero di quel gruppo; mettilo in `.env` nella riga `STUDIO_GID=` e rilancia.
- **Mac**: Docker Desktop vede già la tua cartella utente e i dischi in `/Volumes`. Se dice «mounts denied», apri Docker Desktop, **Settings**, **Resources**, **File sharing**, aggiungi la cartella e premi **Apply**. Se il Mac chiede se Docker può accedere a Documenti, Scrivania o a un disco esterno, rispondi di sì; se avevi detto no: Impostazioni di Sistema, **Privacy e sicurezza**, **File e cartelle**, Docker.

## Registrare lo schermo (facoltativo)

Si fa sul computer, fuori da Docker. Prima crea il video con `avvia esegui studio nuovo mio_video lungo`; la registrazione finisce in `progetti/mio_video/`.

- **Windows**: `strumenti\registra_pc.ps1` e `strumenti\registra_telefono.ps1` (servono ffmpeg, adb e scrcpy).
- **Mac** (previsto ma non provato): `brew install ffmpeg scrcpy` e `brew install --cask android-platform-tools`, poi i comandi qui sotto. La prima volta il Mac chiede il permesso: Impostazioni di Sistema, **Privacy e sicurezza**, **Registrazione schermo**, accendi il Terminale, poi chiudilo e riaprilo.
- **Linux**: `ffmpeg`, `xrandr`, `adb` e `scrcpy` dai pacchetti della distribuzione. Lo schermo si registra solo con X11: con Wayland il comando lo dice e si ferma.

      bash strumenti/registra_pc.sh mio_video passo1 30
      bash strumenti/registra_telefono.sh mio_video passo1 30

Il numero sono i secondi. La registrazione parte solo quando premi Invio.

## Aggiornare

1. `avvia ferma`.
2. Fai una copia intera della cartella da un'altra parte. Contiene le tue chiavi: cancellala quando sei tranquillo.
3. Copia i file nuovi sopra i vecchi (o `git pull`) e rilancia `avvia`. Video, progetti, password e accesso al canale non si toccano. Il rilancio serve: prepara le cartelle nuove e ricostruisce il programma. I contenitori riavviati a mano restano quelli vecchi.

Per tornare indietro: `avvia ferma`, `docker compose -f compose.pannello.yml down`, poi rimetti dalla copia **solo il programma** e rilancia `avvia`. Non rimettere `coda/`, `uscite/`, `progetti/`, `conti/`, `segreti*` e `.env`: quelli di adesso sanno cosa è già stato caricato e pubblicato, quelli vecchi no.

## Problemi comuni

| Messaggio | Cosa fare |
|---|---|
| Docker è spento | Apri Docker Desktop e aspetta **Engine running**. Su Linux: `sudo systemctl start docker` |
| Il tuo utente non può usare Docker (Linux) | `sudo usermod -aG docker "$USER"`, poi esci dalla sessione e rientra |
| Docker o Compose troppo vecchio | Aggiorna Docker Desktop. Su Linux togli i pacchetti Docker della distribuzione e installa quelli della pagina indicata sopra |
| Contenitori Windows | Clic destro sull'icona di Docker, **Switch to Linux containers** |
| WSL non installato o vecchio (Windows) | In PowerShell: `wsl --install` oppure `wsl --update`, poi riavvia |
| La virtualizzazione è spenta (Windows) | Si accende nel BIOS del PC: cerca «attivare virtualizzazione» e il modello del tuo computer |
| Porta occupata («port is already allocated», «ports are not available») | Un altro programma usa la porta 8790. Chiudilo, oppure aggiungi a `.env` la riga `STUDIO_PORTA=8890` e rilancia |
| «Pool overlaps» con un'altra rete | Aggiungi a `.env` la riga `STUDIO_RETE=fd13:4156:2ad5:2::/64` e rilancia |
| Password giusta ma accesso rifiutato, da un indirizzo tuo (tunnel) | Aggiungi a `.env` la riga `ORIGINE=https://studio.example.com` con il tuo indirizzo e rilancia |
| «manca TG_CANALE» | Aggiungi a `.env` la riga `TG_CANALE=` con `@nome` del tuo canale Telegram, o il suo numero, e rilancia. Senza, i post non partono e quelli già usciti non si tolgono da qui |
| Errore di rete IPv6 alla prima accensione (Linux) | IPv6 è spento nel sistema: la pagina ne ha bisogno, solo dentro il computer. Va riacceso |
| Costruzione non riuscita | Quasi sempre è la connessione o il disco pieno: rilancia; `avvia prova` controlla il resto |
| La dashboard rifiuta il codice | Ogni codice vale una volta sola: aspetta il successivo. Controlla che l'ora del telefono sia automatica |
| «Attenzione, scena vuota» | Nella pagina del video premi «Riempi automaticamente», oppure «Riempi manualmente» e scegli una tua foto o un tuo video |
| Una foto dell'iPhone viene rifiutata (HEIC) | Impostazioni, Fotocamera, Formati, **Più compatibile**; per una foto già fatta basta mandarne uno screenshot |
| Password dimenticata | `avvia password` |
| Non riesco a scrivere in una cartella (Linux) | Lancia il comando `sudo chown ...` che il programma ti mostra |

Per spostare tutto su un altro computer copia la cartella intera, `.env`, `segreti/`, `segreti_pannello/`, `segreti_collegamenti/`, `segreti_claude/`, `segreti_gemini/`, `segreti_codex/` e `conti/` compresi: sono le tue chiavi e le spese già fatte, non mandarli a nessuno. Poi lancia `avvia` e ricollega le cartelle, perché i percorsi cambiano. Se arrivi da un altro computer, su Linux e Mac le righe `STUDIO_UID` e `STUDIO_GID` in `.env` devono corrispondere al tuo utente: se `STUDIO_UID` è diversa, `avvia` si ferma e dice quale numero scrivere.
