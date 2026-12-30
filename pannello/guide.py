"""Testi della procedura guidata. Vengono da guide_servizi/ (pagine ufficiali): li' ci sono fonti e cose non verificate.
servizio: nome, a cosa serve, pagina dove si crea la chiave, passi, da sapere prima, come mettere un tetto sul sito, come si spegne."""

LETTE = "dicembre 2026"
SERVIZI = {
    "gemini": {
        "nome": "Gemini, con chiave", "per": "Testi e voce. Ha un livello gratuito.", "url": "https://aistudio.google.com/api-keys", "sito": "Google AI Studio",
        "passi": ["Entra con il tuo account Google e accetta i termini: progetto e chiave di solito nascono da soli.",
                  "Se non c'è ancora una chiave, premi «Create API key» e scegli il progetto.", "Copia la chiave intera."],
        "prima": ["Il livello gratuito ha un numero di richieste al giorno che Google non pubblica: lo vedi nel tuo account.",
                  "I termini di Google dicono che l'API è per uso professionale o d'impresa. Se la usi per offrire un servizio ad altri in Europa, serve una chiave a pagamento.",
                  "Per usare invece il tuo conto Google, anche con Google AI Pro o Ultra, c'è la voce «Gemini, abbonamento»: sono due cose separate."],
        "guai": "Chiave appena creata e rifiutata? Aspetta un minuto e riprova: a volte tarda.",
        "tetto": ("https://aistudio.google.com/spend", "Monthly spend cap, poi Edit spend cap"),
        "spegni": "Google Cloud, Credenziali: Delete API key. Prima crea e prova quella nuova."},
    "openai": {
        "nome": "OpenAI", "per": "Testi. A pagamento.", "url": "https://platform.openai.com/api-keys", "sito": "OpenAI Platform",
        "passi": ["Entra o registrati: serve un cellulare per la verifica.",
                  "Carica un po' di credito nella pagina Billing, minimo 5 dollari. La ricarica automatica è già accesa: spegnila prima di confermare.",
                  "Torna alle chiavi e creane una nuova, con un nome che riconosci.", "Copiala subito: dopo non si rivede."],
        "prima": ["L'abbonamento ChatGPT Plus non comprende queste chiavi: si paga a parte.",
                  "Per usare invece il piano ChatGPT che hai già c'è la voce «ChatGPT, abbonamento»: sono due cose separate."],
        "guai": "Non usare una chiave di amministrazione (inizia con sk-admin): può troppo, e qui viene rifiutata.",
        "tetto": ("https://platform.openai.com/settings/organization/limits", "Edit spend limit, poi accendi «Enforce a hard limit»: senza, non blocca"),
        "spegni": "Pagina delle chiavi, icona del cestino. Fa effetto entro 15 minuti."},
    "claude": {
        "nome": "Claude, a consumo", "per": "Testi. Serve una chiave API, si paga quello che si usa.", "url": "https://platform.claude.com/keys/api-keys", "sito": "Claude Console",
        "passi": ["Entra o registrati.", "Compra un po' di credito nella pagina Billing, minimo 5 dollari.", "Nella pagina delle chiavi premi «Create key». Se propone altri modi di collegarsi, scegli «Somewhere else».",
                  "Dai un nome, scegli la durata e un workspace.", "Copiala subito: si vede una volta sola."],
        "prima": ["L'API si paga a parte dagli abbonamenti. Alcuni piani (Max, Ultra, Team) hanno crediti mensili da richiedere: serve comunque una chiave.",
                  "Per usare invece il piano che hai già c'è la voce «Claude, abbonamento»: sono due cose separate."],
        "guai": "Serve la chiave per sviluppatori, non quella di amministrazione.",
        "tetto": ("https://platform.claude.com/spending/spend-limits", "Monthly spend limit, poi Set limit"),
        "spegni": "Pagina delle chiavi: «Disable» la sospende, «Delete» la elimina."},
    "grok": {
        "nome": "Grok", "per": "Testi. A pagamento.", "url": "https://console.x.ai/team/default/api-keys", "sito": "la console di xAI",
        "passi": ["Registrati con lo stesso account di Grok.", "In Billing compra un po' di credito prepagato.", "In API Keys premi «Create API Key» e dalle un nome.", "Copiala intera."],
        "prima": ["L'abbonamento a Grok e l'API si pagano a parte."],
        "guai": "Tieni spenta la ricarica automatica: finito il credito, si ferma tutto da solo.",
        "tetto": ("https://console.x.ai/", "Billing: lascia a 0 il limite oltre il credito prepagato"),
        "spegni": "API Keys, tre puntini: «Disable key» la sospende, «Delete key» la elimina."},
    "deepseek": {
        "nome": "DeepSeek", "per": "Testi. A pagamento.", "url": "https://platform.deepseek.com/api_keys", "sito": "DeepSeek Platform",
        "passi": ["Registrati.", "Fai una ricarica piccola nella pagina Top up.", "Per avere un tetto: crea prima un progetto con il suo limite mensile, poi la chiave dentro quel progetto.",
                  "Apri «API keys», crea una chiave, dalle un nome e copiala."],
        "prima": ["I testi che scrivi vanno in Cina e restano lì. L'informativa dice che possono servire ad addestrare i modelli; se per l'API ci si possa opporre non è scritto. Niente dati personali o riservati."],
        "guai": "Nelle ore di punta (in Italia d'inverno 2-5 e 7-11, da lunedì a venerdì) costa il doppio.",
        "tetto": ("https://platform.deepseek.com/projects", "limite mensile del progetto, da mettere prima di creare la chiave"),
        "spegni": "«API Keys», icona del cestino, «Revoke». Subito."},
    "telegram": {
        "nome": "Telegram", "per": "Il bot che pubblica i post sul canale. Gratis.", "url": "https://t.me/BotFather", "sito": "BotFather",
        "passi": ["Apri la chat con @BotFather e scrivi /newbot.", "Scegli un nome e poi un nome utente che finisce in «bot»: quello non si cambia più.",
                  "Copia il token: numeri, due punti e una fila di lettere.",
                  "Aggiungi il bot al tuo canale fra gli amministratori, con il solo permesso di pubblicare messaggi. Dal telefono basta aprire t.me/NOMEDELBOT?startchannel&admin=post_messages, con il nome utente del tuo bot.",
                  "Scegli il canale sul PC, nel file .env: TG_CANALE=@nome_del_canale, poi rilancia avvia. Se il canale è privato serve il suo numero: come trovarlo è nella pagina Aiuto."],
        "prima": ["Chi ha il token comanda il bot: usa un bot fatto apposta per questo.",
                  "Finché il canale non è scelto non parte nessun post."],
        "guai": "La prova guarda il token, il canale e se il bot ci può pubblicare. Non manda nessun messaggio.",
        "tetto": None, "spegni": "A BotFather scrivi /token per averne uno nuovo, poi prova che il vecchio non funzioni più."},
    "pixabay": {
        "nome": "Pixabay", "per": "Foto e clip per i video. Gratis.", "url": "https://pixabay.com/api/docs/", "sito": "Pixabay", "lette": "dicembre 2026",
        "passi": ["Registrati su Pixabay ed entra.", "Apri la pagina dell'API: la chiave è scritta lì, vicino a «key».", "Copiala intera: numeri, un trattino e una fila di lettere e numeri."],
        "prima": ["Si possono usare e modificare anche nei video che guadagnano. Non si possono rivendere le immagini così come sono, né usare marchi riconoscibili per vendere qualcosa.",
                  "Le foto arrivano al massimo a 1280 punti: nei video verticali spesso stanno in un riquadro, le clip invece sono grandi."],
        "guai": "La prova fa una sola ricerca. Il limite è 100 richieste al minuto, e le risposte si tengono 24 ore come chiede Pixabay.",
        "tetto": None, "spegni": "dal tuo profilo su Pixabay; se non trovi come, scrivi alla loro assistenza."},
    "coverr": {
        "nome": "Coverr", "per": "Clip per i video, anche verticali. Gratis.", "url": "https://coverr.co/developers", "sito": "Coverr", "lette": "dicembre 2026",
        "passi": ["Registrati su Coverr ed entra.", "Nella pagina per sviluppatori crea la tua applicazione («add your app»).", "La chiave compare subito: copiala intera."],
        "prima": ["Il livello gratuito (Demo) fa 50 richieste all'ora.", "Coverr vuole essere citato: la riga «Videos by Coverr» va in descrizione da sola. Non toglierla."],
        "guai": "Cerca solo in inglese: per questo «Scrivi» propone le parole in inglese.",
        "tetto": None, "spegni": "Coverr, impostazioni del profilo, la tua applicazione."},
    "pexels": {
        "nome": "Pexels", "per": "Foto e clip per i video. Chiavi nuove sospese.", "url": "https://www.pexels.com/api/", "sito": "Pexels", "lette": "dicembre 2026",
        "passi": ["Entra con l'account che ha già la chiave.", "Apri la pagina dell'API, «Your API Key».", "Copiala intera."],
        "prima": ["Chiavi nuove sospese da Pexels: solo se ne hai già una.", "Si possono usare e modificare anche nei video che guadagnano. Il nome di Pexels e degli autori va in descrizione da solo."],
        "guai": "Limiti: 200 richieste all'ora e 20.000 al mese. Pexels non ha un filtro per adulti: guarda sempre le immagini prima di pubblicare.",
        "tetto": None, "spegni": "dalla pagina dell'API di Pexels, o scrivendo alla loro assistenza."},
}
LOCALI = {
    "passi": ["Installa Ollama dal suo sito e tienilo acceso.", "Dal terminale scarica un modello adatto ai testi, per esempio: ollama pull qwen3.5:9b (serve una scheda video da circa 8 GB; più piccolo: qwen3.5:4b).",
              "Ollama si trova da solo. Se è su un'altra porta, scrivi OLLAMA_URL nel file .env sul PC e rilancia avvia.",
              "Per proporre sempre lo stesso modello, scrivi il suo nome in OLLAMA_MODELLO.",
              "LM Studio, llama.cpp e simili: accendi il loro server e scrivi in .env, per esempio, LOCALI=LM Studio=http://host.docker.internal:1234. Poi rilancia avvia."],
    "prima": ["Niente chiavi e niente spesa: i testi restano sul tuo PC.", "L'indirizzo si mette solo sul PC, mai da questa pagina: così nessuno può usarla per raggiungere la tua rete.",
              "Su Linux Ollama ascolta solo sé stesso: va acceso con OLLAMA_HOST messo sull'indirizzo di Docker (di solito 172.17.0.1), mai su 0.0.0.0 se il PC è raggiungibile da fuori."]}
