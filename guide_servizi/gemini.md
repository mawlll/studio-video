# Google Gemini

Serve per la voce dei video e, se vuoi, per scrivere copioni, descrizioni e traduzioni. C'è un livello gratuito.
Le informazioni vengono dalle pagine ufficiali, lette a dicembre 2026. I nomi dei bottoni e i prezzi possono cambiare.

## 1. Creare la chiave

1. Apri https://aistudio.google.com/api-keys ed entra con l'account Google. Bisogna avere almeno 18 anni.
2. Accetta i termini: per chi è nuovo il progetto e la chiave nascono da soli.
3. Altrimenti premi **Create API key** e scegli il progetto.
4. Copia la chiave e incollala nella pagina **Collegamenti** della dashboard.

Se la prima prova non riesce, aspetta un minuto: una chiave appena nata può tardare. Se Google chiede una verifica, apri il link nel messaggio e inquadra il codice con il telefono, oppure attiva il pagamento.

La prova dice solo che la chiave esiste: non dice se ha credito.

## 2. Modelli e prezzi

Prezzi in dollari per un milione di token.

| Modello per i testi | Entrata | Uscita |
|---|---|---|
| `gemini-3.5-flash-lite` (consigliato) | 0,30 | 2,50 |
| `gemini-helium` | 1,50 | 7,50 |

Tutti e due si possono usare anche con una chiave gratuita. La qualità in italiano non è stata provata.

| Modello per la voce | Testo in entrata | Audio in uscita | 10 secondi di audio |
|---|---|---|---|
| `gemini-3.8-flash-tts`, fino al 31/12/2026 | 0,50 | 9 | 0,00225 |
| `gemini-3.8-flash-tts`, dal 1/1/2027 | 1 | 18 | 0,0045 |

Il programma usa `gemini-3.8-flash-tts`. Dal 1 gennaio 2027 il prezzo raddoppia: 10 minuti di voce costano circa 0,27 dollari, più il testo. Con una chiave gratuita la voce non si paga.

## 3. Quanto si può fare gratis

Google non pubblica i limiti di questi modelli: i tuoi si vedono su https://aistudio.google.com/rate-limit. Valgono per progetto, non per chiave, e ripartono a mezzanotte ora del Pacifico.

## 4. Dati e termini

- Con una chiave gratuita Google può usare i testi per migliorare i suoi prodotti, anche con revisori umani. Per chi è nello Spazio Economico Europeo, in Svizzera o nel Regno Unito valgono invece le regole dei servizi a pagamento: i testi non si usano per questo.
- I termini dicono che il servizio è per sviluppatori, a fini professionali o d'impresa.
- Se fai usare il programma ad altre persone nello Spazio Economico Europeo, i termini chiedono una chiave a pagamento.

## 5. Mettere un tetto di spesa

- Su https://aistudio.google.com/spend scegli **Monthly spend cap** e **Edit spend cap**. Vale per progetto e arriva con circa 10 minuti di ritardo: la spesa può superarlo di poco.
- Con il credito prepagato il minimo è di solito 5 dollari. Lascia spenta la ricarica automatica: quando il credito finisce si fermano tutte le chiavi di quel conto. Il credito scade dopo 12 mesi e di norma non si rimborsa.

## 6. Cancellare la chiave

Apri https://console.cloud.google.com/apis/credentials, scegli il progetto, poi le azioni sulla chiave e **Delete API key**. Smette di funzionare in pochi minuti e si può recuperare entro 30 giorni. Prima crea e prova quella nuova.

## 7. L'abbonamento Google AI Pro basta?

Non risulta: le chiavi si pagano a parte.

## Fonti

- https://aistudio.google.com/docs/api-key
- https://aistudio.google.com/docs/pricing
- https://aistudio.google.com/docs/models
- https://aistudio.google.com/docs/speech-generation
- https://aistudio.google.com/docs/troubleshooting
- https://aistudio.google.com/docs/rate-limits
- https://aistudio.google.com/docs/billing
- https://aistudio.google.com/docs/terms
- https://aistudio.google.com/docs/verification
- https://docs.cloud.google.com/docs/authentication/api-keys
