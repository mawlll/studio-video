# Claude (Anthropic)

Serve, se vuoi, per scrivere copioni, descrizioni e traduzioni. È a pagamento.
Le informazioni vengono dalle pagine ufficiali, lette a dicembre 2026. I nomi dei bottoni e i prezzi possono cambiare.

## 1. Creare la chiave

1. Entra su https://platform.claude.com, oppure registrati.
2. Compra un po' di credito su https://platform.claude.com/spending/billing: il minimo è 5 dollari.
3. Apri https://platform.claude.com/keys/api-keys e premi **Create key**. Se propone altri modi di collegarsi, scegli **Somewhere else**.
4. Dai un nome alla chiave e compila le altre voci:
   - **Expires** è la durata e non si cambia dopo;
   - **Linked account** è il tuo nome, con accanto «(you)»;
   - **Scope** dev'essere un solo workspace, non **Organization**.
5. Copia subito la chiave, perché si vede una volta sola, e incollala nella pagina **Collegamenti** della dashboard. Comincia con `sk-ant-`.

Serve una «Developer API key», non una «Admin API key». La prova dice se la chiave è valida: non dice se ha credito.

## 2. Modelli e prezzi

Prezzi in dollari per un milione di token.

| Modello | Entrata | Uscita |
|---|---|---|
| `claude-haiku-5-5`, richieste fino a 100.000 token (consigliato) | 0,10 | 0,50 |
| `claude-haiku-5-5`, richieste più lunghe | 0,50 | 2,50 |
| `claude-haiku-4-5-20251001` | 1 | 5 |
| `claude-sonnet-5-6` (testi migliori) | 2 | 10 |
| `claude-opus-5-6` | 4 | 20 |

La qualità in italiano non è stata provata.

## 3. Gratis e dati

- Non c'è un livello gratuito né un credito di benvenuto.
- Di norma i testi mandati con la chiave non servono ad addestrare i modelli, salvo il tuo consenso o un parere inviato da te.

## 4. Mettere un tetto di spesa

Su https://platform.claude.com/spending/spend-limits scegli **Monthly spend limit** e **Set limit**. Lascia spenta la ricarica automatica: il credito prepagato fa da secondo freno. Il credito scade dopo un anno e non si rimborsa.

## 5. Cancellare la chiave

Nella pagina delle chiavi **Disable** la ferma e si può riaccendere, **Delete** la cancella per sempre.

## 6. L'abbonamento a Claude basta?

In parte. Free, Pro ed Enterprise non comprendono credito per le chiavi. Max, Ultra e Team comprendono un credito mensile, da chiedere su claude.ai in **Settings**, **Billing**, **API credits**. I nuovi abbonati lo hanno dopo 7 giorni e non si accumula. Una chiave serve comunque.

## Fonti

- https://platform.claude.com/docs/en/get-api-key
- https://platform.claude.com/docs/en/manage-claude/api-keys
- https://platform.claude.com/docs/en/about-claude/pricing
- https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers
- https://support.claude.com/en/articles/8977456-how-do-i-pay-for-my-claude-api-usage
- https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan
- https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training
