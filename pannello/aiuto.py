"""Pagina «Aiuto»: come si toglie un video e si cambiano i testi, poi quello che si fa solo sul PC, detto per intero. Ogni «si cambia sul PC» delle altre pagine porta qui. Testo fisso: niente dai file."""
from types import SimpleNamespace
from starlette.routing import Route

C = SimpleNamespace()
RILANCIA = """rilancia avvia. Apri il terminale in quella cartella e scrivi, su Windows: <code>powershell -ExecutionPolicy Bypass -File .\\avvia.ps1</code>, su Linux e Mac: <code>bash avvia.sh</code>"""
TESTO = f"""<h1>Aiuto</h1>
<section id="togliere"><h2>Togliere un video, subito</h2><ol class="istruzioni">
<li>Apri il video in <a href="/progetti">Progetti sul PC</a>, poi «Togliere il video».</li>
<li>Scegli: privato su YouTube, via da Telegram, o tutte e due. C'è una conferma sola.</li>
<li>Parte anche mentre si monta, si carica o si legge il canale. Può aspettare la fine di una pubblicazione, di un post o di un cambio di testi già partiti.</li></ol>
<p class="nota">Non cancella niente: il video resta su YouTube, privato. «Annulla» ferma una pubblicazione o un post ancora in fila, non quello che è già partito. I video che non sono fra i progetti si mettono privati da YouTube Studio.</p></section>
<section id="testi"><h2>Cambiare titolo, descrizione e tag</h2><p>In <a href="/">Canale</a> apri il video e scrivi. Vedi prima e dopo, e su YouTube cambia solo dopo il tuo sì. I testi di prima restano salvati: «Rimetti com'era», in fondo alla pagina del video, li riporta.</p>
<p class="nota">Costa circa 52 punti dei 10.000 al giorno. Se è in corso un montaggio o un caricamento, aspetta che finisca; dopo mezz'ora in fila non parte, e il testo resta salvato.</p></section>
<section id="pc"><h2>Cose da fare sul PC</h2><p>Chiavi del canale, spesa massima e voce non si toccano da questa pagina: così, se qualcuno ci entra, lì non arriva.</p></section>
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
<tr><th scope="row"><code>OLLAMA_<wbr>URL</code>, <code>LOCALI</code></th><td>Modelli su questo PC</td></tr></table></div></section>
<section id="voce"><h2>Creare la voce di un video</h2><p>Si fa prima del montaggio. Nel terminale, nella cartella del programma:</p>
<p><code>docker compose run --rm voce NOME</code></p><p>Al posto di NOME metti il nome del progetto. Il comando già pronto è nella pagina di ogni video da montare. Rilegge solo le frasi cambiate e usa prima le chiavi gratuite.</p></section>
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


def rotte(**k):
    C.__dict__.update(k)
    return [Route("/aiuto", lambda req: C.mostra(req, TESTO))]
