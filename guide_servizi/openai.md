# OpenAI

Serve, se vuoi, per scrivere copioni, descrizioni e traduzioni. È a pagamento. Per la voce il programma usa solo Gemini.
Le informazioni vengono dalle pagine ufficiali, lette a dicembre 2026. I nomi dei bottoni e i prezzi possono cambiare.

## 1. Creare la chiave

1. Apri https://platform.openai.com/api-keys ed entra, oppure registrati. Per la verifica serve un cellulare.
2. Carica un po' di credito su https://platform.openai.com/settings/organization/billing: il minimo è 5 dollari. La ricarica automatica è già accesa: spegnila prima di confermare.
3. Torna alla pagina delle chiavi e crea una chiave nuova, con un nome che riconosci. Puoi mettere subito un tetto di spesa mensile.
4. Copia subito la chiave, perché dopo non si rivede, e incollala nella pagina **Collegamenti** della dashboard.

Le chiavi che cominciano con `sk-admin-` sono di amministrazione e non vanno bene.

## 2. Modelli e prezzi

Prezzi in dollari per un milione di token.

| Modello | Entrata | Uscita |
|---|---|---|
| `gpt-6-luna` (consigliato) | 0,10 | 0,50 |
| `gpt-6.1-terra` (scrittura più naturale) | 1 | 5 |

Sopra i 272.000 token in entrata, con `gpt-6-luna` l'entrata costa il doppio e l'uscita una volta e mezza. I modelli `gpt-4o`, `gpt-4o-mini`, `gpt-4.1` e `gpt-4.1-mini` si spengono il 14 gennaio 2027. La qualità in italiano non è stata provata.

## 3. Gratis e dati

- `gpt-6-luna` non si può usare senza pagare.
- I testi mandati con la chiave non servono ad addestrare i modelli, a meno che tu non lo accetti. OpenAI li tiene fino a 30 giorni per controllare gli abusi.
- Il credito comprato scade dopo un anno e di norma non si rimborsa.

## 4. Mettere un tetto di spesa

- Per tutto l'account: https://platform.openai.com/settings/organization/limits, voce **Spend**, **Edit spend limit**. Accendi **Enforce a hard limit**: senza, il limite avvisa ma non blocca.
- Per una chiave sola: pagina delle chiavi, modifica, **Monthly spend limit**, **Set hard limit**.

Il blocco non è immediato: la spesa può superare di poco il tetto.

## 5. Cancellare la chiave

Nella pagina delle chiavi premi il cestino accanto alla chiave. Smette di funzionare di solito in pochi secondi, al massimo in 15 minuti.

## 6. L'abbonamento a ChatGPT basta?

No: ChatGPT Plus non comprende le chiavi, che si pagano a parte. ChatGPT Pro e Business, attivi da almeno 7 giorni, possono chiedere un credito mensile per le chiavi, che non si accumula.

## Fonti

- https://developers.openai.com/api/docs/quickstart
- https://developers.openai.com/api/docs/pricing
- https://developers.openai.com/api/docs/models/gpt-6-luna
- https://developers.openai.com/api/docs/deprecations
- https://developers.openai.com/api/docs/guides/spend-limits
- https://developers.openai.com/api/docs/guides/your-data
- https://developers.openai.com/api/docs/guides/chatgpt-api-credits
- https://help.openai.com/en/articles/8264644
- https://help.openai.com/en/articles/9039756
- https://help.openai.com/en/articles/4936850
