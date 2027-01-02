"""Pagina «Aiuto»: come si toglie un video e si cambiano i testi, poi quello che si fa solo sul PC, detto per intero. Ogni «si cambia sul PC» delle altre pagine porta qui. Testo fisso: niente dai file."""
from types import SimpleNamespace
from starlette.routing import Route
import segnala

C = SimpleNamespace()
RILANCIA = """rilancia avvia. Apri il terminale in quella cartella e scrivi, su Windows: <code>powershell -ExecutionPolicy Bypass -File .\\avvia.ps1</code>, su Linux e Mac: <code>bash avvia.sh</code>"""
TESTO = f"""<h1>Aiuto</h1>
<section id="voce"><h2>Cosa fa da solo</h2><p>In <a href="/scrivi">Scrivi</a> rileggi il copione e tocchi «Salva e fai tutto». Poi faccio io, uno dopo l'altro:</p><ol class="istruzioni">
<li>La voce. Prima con le chiavi Gemini gratuite; se non bastano, con quella a pagamento, sempre dentro il tetto che hai messo. Le frasi già lette non si rifanno.</li>
<li>Le immagini: una foto o una clip gratuita per scena, controllate dall'AI se c'è una chiave Gemini gratuita. Se per una scena non trovo niente cerco con altre parole, poi l'oggetto del video, poi riuso un'immagine già buona di un'altra scena, tagliata diversa, e te lo dico. Se nel video non ce n'è nemmeno una mi fermo prima di montare: in cima alla pagina trovi «Attenzione, scena vuota», e la riempi con un tocco o con una foto o un video tuoi. Poi riparto da solo.</li>
<li>Il montaggio.</li><li>Il caricamento su YouTube, privato: lo vedi solo tu.</li></ol>
<p>La barra in cima alla pagina del video conta le letture, le ricerche e le scene finite davvero. Dove il conto non c'è resta senza percentuale.</p>
<p>Lì mi fermo. Pubblicare su YouTube e mandare il post su Telegram lo decidi tu, ogni volta con una conferma.</p>
<p class="nota">Se qualcosa non va mi fermo e la pagina del video dice perché. Sistemato, tocca «Riprendi»: riparto da lì. «Ferma» interrompe voce, immagini e montaggio; un caricamento già partito finisce, e resta privato. Per un video scritto prima c'è «Fai tutto» nella sua pagina.</p></section>
<section id="invito"><h2>L'invito a iscriversi</h2><p>Ogni video nuovo finisce con pochi secondi che invitano a iscriversi e a mettere mi piace. L'invito parla del video: ne dice l'argomento e ne mostra l'oggetto. Se nel copione manca, lo aggiungo quando salvi, col titolo del video dentro. Per un video senza, in «Scrivi» spegni la casella «Invito finale», sopra «Salva e fai tutto».</p></section>
<section id="musica"><h2>Mettere una musica</h2><p>La strada corta: in «Scrivi», subito sopra «Salva e fai tutto», c'è «Musica». Carichi il file lì, è scelto da solo, e parti. Oppure:</p><ol class="istruzioni"><li>In <a href="/musica">Musica</a> carica il file. In poco tempo compare fra i tuoi brani, e lo puoi ascoltare.</li>
<li>In <a href="/scrivi">Scrivi</a>, nel foglio del video, scegli «Musica sotto» e sposta il cursore del volume. «Ascolta voce e musica» ti fa sentire l'effetto. Poi «Salva e fai tutto».</li></ol>
<p class="nota">La musica entra e esce piano, ricomincia se è corta e si abbassa quando la voce parla. Vuoi sempre la stessa? In Musica, «Per tutti i prossimi video»: ogni video nuovo parte con quel brano e quel volume, e in «Scrivi» lo cambi o lo togli. Un brano usato da un video non ancora su YouTube non si elimina.</p></section>
<section id="idee"><h2>Avere idee per i prossimi video</h2><p>In <a href="/consigli">Consigli</a>, si tengono i temi (le tue serie) e il piano della settimana, e «Genera consigli» fa scrivere all'AI un report da tutti i dati del programma: come sta andando, cosa funziona, cosa fare. Più sotto, la stessa pagina mostra come vanno gli ultimi video, cosa esce su YouTube sugli stessi argomenti e qualche idea scritta dall'AI, se c'è una chiave che non costa. Si rifanno da soli una volta alla settimana. «Scrivi il copione» porta l'idea nel modulo: rileggila prima di usarla.</p></section>
<section id="togliere"><h2>Togliere un video, subito</h2><ol class="istruzioni">
<li>Apri il video in <a href="/progetti">Progetti sul PC</a>, poi «Togliere il video».</li>
<li>Scegli: privato su YouTube, via da Telegram, o tutte e due. C'è una conferma sola.</li>
<li>Parte anche mentre si monta, si carica o si legge il canale. Può aspettare la fine di una pubblicazione, di un post o di un cambio di testi già partiti.</li></ol>
<p class="nota">Non cancella niente: il video resta su YouTube, privato. «Annulla» ferma una pubblicazione o un post ancora in fila, non quello che è già partito. I video che non sono fra i progetti si mettono privati da YouTube Studio.</p></section>
<section id="programmare"><h2>Programmare l'uscita</h2><p>Quando il video è su YouTube, privato, sotto «Pubblica» scegli giorno e ora (italiana) e tocca «Programma». Dopo la conferma resta privato, e a quell'ora YouTube lo rende pubblico da solo, anche a PC spento.</p>
<p>Fino ad allora puoi cambiare la data, annullarla o toccare «Pubblica subito». Vale solo per video mai usciti: uno già stato pubblico YouTube non lo programma. Il post su Telegram non parte da solo: si manda dopo, a video uscito.</p></section>
<section id="eliminare"><h2>Eliminare un video dal PC</h2><p>«Elimina», in fondo alla pagina del video, c'è solo per quelli mai pubblicati. Il video va nel cestino, in fondo a <a href="/progetti">Progetti sul PC</a>, e ci resta 30 giorni: «Rimetti» lo riporta com'era. Dopo si cancella da solo.</p>
<p class="nota">Se era già su YouTube, lì resta, privato: si cancella da YouTube Studio. Rimesso, non si carica una seconda volta.</p></section>
<section id="testi"><h2>Cambiare titolo, descrizione e tag</h2><p>In <a href="/">Canale</a> apri il video e scrivi. Vedi prima e dopo, e su YouTube cambia solo dopo il tuo sì. I testi di prima restano salvati: «Rimetti com'era», in fondo alla pagina del video, li riporta.</p>
<p class="nota">Costa circa 52 punti dei 10.000 al giorno. Se è in corso un montaggio o un caricamento, aspetta che finisca; dopo mezz'ora in fila non parte, e il testo resta salvato.</p></section>
<section id="descrizioni"><h2>Link di affiliazione e sponsor</h2><p>In <a href="/descrizioni">Descrizioni</a> scrivi i testi che vanno in tutti i video: per ognuno scegli prima o dopo la descrizione, e se va su YouTube o Telegram. Dal video puoi toglierne qualcuno solo lì.</p>
<p>I video nuovi li hanno al caricamento. Quelli già su YouTube cambiano solo da «Aggiorna i video già caricati»: prima vedi l'elenco e il costo, circa 51 punti a video. Spegnendo un blocco e aggiornando di nuovo si toglie, senza toccare il resto.</p>
<p class="nota">Le descrizioni tradotte in altre lingue non cambiano.</p></section>
<section id="collegati"><h2>Collegare uno Short al video lungo</h2><p>Nella pagina di uno Short premi «Collega il video lungo»; in quella di un video lungo, «Collega gli Short». Il link va in tutte e due le descrizioni: prima lo salvi, poi guardi cosa cambia e confermi la scrittura su YouTube. Scollegando si toglie.</p>
<p>Nella descrizione di uno Short i link non si cliccano. Il «Video correlato», che invece si clicca, si sceglie solo a mano in YouTube Studio: la pagina ti porta lì.</p></section>
<section id="pc"><h2>Cose da fare sul PC</h2><p>Le chiavi del canale YouTube e la spesa massima non si toccano da questa pagina: così, se qualcuno ci entra, lì non arriva.</p></section>
<section id="env"><h2>Cambiare un'impostazione</h2><ol class="istruzioni">
<li>Sul PC apri la cartella del programma: è quella che contiene il file <code>compose.pannello.yml</code>.</li>
<li>Lì apri il file <code>.env</code> con un editor di testo, per esempio Blocco note. Se non c'è, creane uno vuoto con quel nome, punto compreso.</li>
<li>Una riga per impostazione, senza spazi attorno all'uguale. Esempio: <code>TITOLO=Il mio canale</code></li>
<li>Salva e {RILANCIA}</li></ol>
<p class="nota">Riavviare i contenitori non basta: le impostazioni nuove si leggono solo rilanciando avvia. Video, password e lavori fatti restano.</p>
<div class="scorri"><table class="conti larga nomi"><tr><th scope="col">Voce</th><th scope="col">A cosa serve</th></tr>
<tr><th scope="row"><code>TITOLO</code></th><td>Il nome scritto in alto</td></tr>
<tr><th scope="row"><code>TG_CANALE</code></th><td>Il canale Telegram dei post</td></tr>
<tr><th scope="row"><code>TETTO_<wbr>MASSIMO_<wbr>GIORNO</code></th><td>Dollari al giorno per tutte le chiavi messe da qui. Senza, 5</td></tr>
<tr><th scope="row"><code>TETTO_<wbr>MASSIMO_<wbr>MESE</code></th><td>Lo stesso, al mese. Senza, 20</td></tr>
<tr><th scope="row"><code>GEMINI_<wbr>TETTO_<wbr>GIORNO</code></th><td>Dollari al giorno per la chiave Gemini a pagamento scritta in .env</td></tr>
<tr><th scope="row"><code>OLLAMA_<wbr>URL</code>, <code>LOCALI</code></th><td>Modelli su questo PC</td></tr>
<tr><th scope="row"><code>SEGNALAZIONI_<wbr>URL</code></th><td>Facoltativo. L'indirizzo https a cui mandare le segnalazioni dei problemi: senza, la voce «Segnala un problema» non c'è</td></tr>
<tr><th scope="row"><code>WIKIMEDIA_<wbr>CONTATTO</code></th><td>Facoltativo. Una tua pagina web o un indirizzo da dare a Wikimedia, che lo chiede ai programmi: senza, può rispondere più lentamente. Va solo a loro</td></tr></table></div></section>
<section id="immagini"><h2>Cercare le immagini di un video</h2><p>Lo fa «Fai tutto», dopo la voce e prima del montaggio. Nella pagina del video, sezione Immagini, «Cambia» ne cerca un'altra per quella scena: poi il video va rimontato, e finché non lo è non si carica.</p>
<p>Se vicino a «Pubblica» leggi «Guarda le immagini: marchi e volti», l'AI non le ha controllate: aprile una per una prima di pubblicare.</p>
<p>Dal PC, nel terminale, nella cartella del programma: <code>docker compose run --rm immagini NOME</code></p><p>Le parole da cercare sono in «Scrivi», scena per scena; ai copioni che non le hanno le aggiungo io, con una richiesta sola a una chiave che non costa. I file scelti sono in <code>progetti/NOME/immagini</code>: guardali prima di montare. Una non ti piace? <code>docker compose run --rm immagini NOME --cambia 2</code> cambia quella della scena 2.</p>
<p class="nota">Controlla volti e marchi: la licenza della foto non li copre. Chi va citato finisce da solo in fondo alla descrizione.</p></section>
<section id="sostituire"><h2>Sostituire un video già su YouTube</h2><p>YouTube non lascia cambiare un video già caricato: se ne carica uno nuovo e si toglie il vecchio.</p><ol class="istruzioni">
<li>Nella pagina del video vecchio, «Rifare questo video» lo apre in «Scrivi»: correggi e salva come versione nuova. Se usa riprese, musica o immagini tue, copia invece la cartella del progetto sul PC con un altro nome.</li>
<li>Tocca «Fai tutto»: il nuovo arriva su YouTube privato. Guardalo.</li>
<li>Nella pagina del nuovo, «Sostituire un video vecchio»: scegli quale, e se metterlo privato o cancellarlo per sempre.</li></ol>
<p class="nota">Il collegamento cambia: visite, mi piace, commenti e playlist del vecchio non passano al nuovo.</p></section>
<section id="telegram"><h2>Scegliere il canale Telegram</h2><ol class="istruzioni">
<li>Il bot dev'essere fra gli amministratori del canale, con il permesso di pubblicare messaggi. Dal telefono: <code>t.me/NOMEDELBOT?startchannel&amp;admin=post_messages</code></li>
<li>Canale pubblico: in <code>.env</code> scrivi <code>TG_CANALE=@nome_del_canale</code>.</li>
<li>Canale privato: serve il suo numero. Scrivi un post qualsiasi nel canale, poi nel terminale <code>docker compose run --rm --entrypoint python youtube /app/tg.py canali</code>. Risponde con la riga già pronta da copiare in <code>.env</code>.</li>
<li>Salva e rilancia avvia (<a href="#env">come si fa</a>).</li>
<li>In <a href="/collegamenti">Collegamenti</a> apri il bot e premi «Prova»: dice il nome del canale e se può pubblicare, senza mandare niente.</li></ol></section>
<section id="youtube"><h2>Collegare il canale YouTube</h2><ol class="istruzioni">
<li>Con l'account del canale apri <a href="https://console.cloud.google.com/auth/overview/personal" target="_blank" rel="noreferrer noopener">Google Cloud, modalità Personale</a> e crea un progetto nuovo, tipo «App desktop».</li>
<li>Scarica il file JSON e salvalo nella cartella del programma come <code>segreti/client.json</code>.</li>
<li>Nello stesso progetto, dalla <a href="https://console.cloud.google.com/apis/library" target="_blank" rel="noreferrer noopener">libreria delle API</a>, abilita «YouTube Data API v3» e «YouTube Analytics API».</li>
<li>Nel terminale: <code>docker compose run --rm -p 127.0.0.1:28765:28765 youtube collega</code></li>
<li>Apri il link che compare, scegli il canale giusto e lascia spuntate tutte le voci, anche quella di YouTube Analytics: senza, la pagina Numeri resta vuota.</li>
<li>Fatto: la pagina Canale legge i video da sola, in un attimo.</li></ol>
<p class="nota">Se il permesso è solo scaduto bastano il quarto e il quinto passo. I nomi sul sito di Google possono cambiare.</p></section>"""


# solo con TikTok collegato: se no l'aiuto resta quello di sempre
SOLO = "Il post su Telegram non parte da solo: si manda dopo, a video uscito."
CON_TIKTOK = "Il post su Telegram, se lasci la spunta, parte da qui quando il video è uscito: a quell'ora serve il PC acceso."
TIKTOK = """<section id="tiktok"><h2>Mandare gli Short anche su TikTok</h2><p>«Pubblica» e «Programma» chiedono dove va il video: YouTube, Telegram, TikTok. Togli la spunta a quello che non vuoi. Vale per gli Short fino a 3 minuti; uno già pubblico si manda dalla sua pagina, alla voce «TikTok». In «Descrizioni» puoi mettere un blocco di testo anche qui (di serie no: i link non si aprono).</p>
<p><b>Instagram:</b> se in Buffer c'è anche un canale Instagram professionale, c'è pure la sua spunta: lo Short esce come Reel, con lo stesso file e le stesse regole. Nella didascalia i link non si aprono.</p>
<p>In coda si può annullare. Uscito, si toglie solo dal sito di TikTok, dal tuo profilo. Se non si sa se è uscito non lo rimando da solo: guarda sul profilo e dimmi se c'è o no.</p>
<p class="nota">Se cambi la data a mano in YouTube Studio, TikTok esce lo stesso all'ora di prima: cambiala da qui. La chiave di Buffer dura al massimo un anno: quando scade, rifalla e incollala in <a href="/collegamenti">Collegamenti</a>.</p></section>"""
INSIEME = TESTO.replace(SOLO, CON_TIKTOK).replace('<section id="eliminare">', TIKTOK + '\n<section id="eliminare">')


# solo con SEGNALAZIONI_URL
SEGNALA = """
<section id="segnala"><h2>Segnalare un problema</h2><p><a href="/segnala?da=/aiuto">Segnala un problema</a>: scrivi che cosa è successo, guardi l'anteprima di quello che parte, poi lo mandi a chi mantiene il programma. Parte solo quando tocchi «Invia».</p></section>"""


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/aiuto", lambda req: C.mostra(req, (INSIEME if C.tiktok() else TESTO) + (SEGNALA if segnala.indirizzo() else "")))]
