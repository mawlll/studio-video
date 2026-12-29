# YouTube

Serve per caricare i video, cambiare i testi del canale e leggere i numeri. Per montare un video non serve.
Le informazioni vengono dalle pagine ufficiali di Google, lette a dicembre 2026. I nomi dei bottoni possono essere diversi.

## 1. Collegare il canale

Si fa una volta sola, dal computer che ha il browser. Gli stessi passi sono nella pagina **Aiuto** della dashboard.

1. Entra con l'account Google proprietario del canale su https://console.cloud.google.com/auth/overview/personal. È la modalità **Personale**: può usarla solo l'account che crea il progetto, non chiede verifiche, non mostra l'avviso «app non verificata» e il permesso non scade dopo 7 giorni.
2. Crea un progetto nuovo e scegli il tipo **App desktop**. La scelta della modalità non si cambia dopo, e un progetto che hai già non si può convertire.
3. Accetta i termini e scarica subito il file JSON: il segreto che contiene si vede una volta sola. Salvalo nella cartella del programma come `segreti/client.json`.
4. Nello stesso progetto apri https://console.cloud.google.com/apis/library, cerca **YouTube Data API v3** e premi Abilita. Poi fai lo stesso con **YouTube Analytics API**.
5. Nel terminale, nella cartella del programma:

       docker compose run --rm -p 127.0.0.1:28765:28765 youtube collega

6. Apri il link che compare, scegli il canale giusto e lascia spuntate tutte le voci. Senza quella di YouTube Analytics la pagina Numeri resta vuota.

Da quel momento il programma lavora solo su quel canale: `carica` e `pubblica` si rifiutano su un altro.

Il file `segreti/client.json` e gli altri file della cartella `segreti/` sono l'accesso al tuo canale: non mandarli a nessuno e non pubblicarli.

## 2. Se qualcosa non va

- **Permesso scaduto o tolto**: rifai i passi 5 e 6. Succede se togli l'accesso dalla pagina di Google o se il programma resta fermo per 6 mesi.
- **«client_user_mismatch»**: sei entrato con un account diverso da quello che ha creato il progetto.
- **La pagina Numeri dice che manca il permesso**: rifai il passo 5 lasciando spuntata la voce di YouTube Analytics, e controlla che la YouTube Analytics API sia abilitata.
- **Progetto fermo**: Google cancella le credenziali non usate per 6 mesi, avvisando 30 giorni prima. YouTube può togliere l'accesso a un progetto fermo da 90 giorni.
- **Il computer del programma non ha un browser** (un server): collega il canale sul tuo PC e copia la cartella `segreti/`.

## 3. Quanto si può fare in un giorno

Non si paga in denaro: si va a punti, che ripartono a mezzanotte ora del Pacifico (di solito le 9 in Italia).

- 10.000 punti al giorno per letture e modifiche. Una lettura costa 1 punto, una modifica 50.
- 100 caricamenti al giorno.
- Anche una richiesta sbagliata costa almeno 1 punto.

I punti usati e quanto costa ogni azione sono nella pagina **Progetti sul PC**.

## 4. I numeri arrivano in ritardo

YouTube Analytics pubblica i dati dopo 48-72 ore: gli ultimi giorni mancano, non valgono zero. Gli iscritti contati per ogni video sono solo quelli arrivati dalla pagina di quel video, quindi la somma non torna con quella del canale.

## 5. Togliere l'accesso

- Apri https://myaccount.google.com/linkedapps, scegli l'app e togli l'accesso. Il programma non potrà più leggere né cambiare niente sul canale.
- Poi cancella `segreti/permesso.json` dal computer. Per chiudere tutto, elimina anche il progetto da Google Cloud.

## Non verificato

- Il canale di un «account del brand» in modalità Personale.
- Il tetto giornaliero delle richieste ad Analytics: Google non lo pubblica, si vede su https://console.cloud.google.com/iam-admin/quotas.

## Fonti

- https://support.google.com/cloud/answer/15544987
- https://support.google.com/cloud/answer/15549945
- https://support.google.com/cloud/answer/15549257
- https://support.google.com/cloud/answer/15549049
- https://developers.google.com/identity/protocols/oauth2
- https://developers.google.com/identity/protocols/oauth2/native-app
- https://developers.google.com/youtube/reporting/guides/authorization
- https://developers.google.com/youtube/analytics/data_model
- https://developers.google.com/youtube/data/determine_quota_cost
- https://developers.google.com/youtube/terms/developer-policies
- https://support.google.com/accounts/answer/13533235
