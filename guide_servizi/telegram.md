# Telegram

Serve un bot per pubblicare i video nel tuo canale Telegram. È gratis.
Le informazioni vengono dalle pagine ufficiali, lette a dicembre 2026.

## 1. Creare il bot

1. Apri Telegram e avvia https://t.me/BotFather.
2. Scrivi `/newbot`.
3. Scegli il nome: è libero e si può cambiare.
4. Scegli lo username: da 5 a 32 caratteri, solo lettere latine, numeri e `_`, e deve finire in `bot`. Non si può cambiare dopo.
5. Copia il token che ti dà BotFather e incollalo nella pagina **Collegamenti** della dashboard. Chi ha il token controlla il bot: non mandarlo a nessuno.

Usa un bot solo per questo programma: se un altro programma legge gli stessi messaggi, il numero del canale può non arrivare.

## 2. Farlo pubblicare nel canale

Il proprietario del canale deve mettere il bot fra gli amministratori, con il solo permesso di pubblicare messaggi.

- Il modo più veloce è aprire questo link dal telefono, con lo username del tuo bot al posto di `NOMEDELBOT`: `https://t.me/NOMEDELBOT?startchannel&admin=post_messages`. Scegli il canale e conferma.
- A mano: apri le informazioni del canale, poi gli amministratori, aggiungi il bot cercandolo per username e lascia attivo il permesso di pubblicare. I nomi delle voci cambiano secondo l'app.

## 3. Dire al programma qual è il canale

- **Canale pubblico**: nel file `.env` scrivi `TG_CANALE=@nome_del_canale`.
- **Canale privato**: serve il suo numero, che comincia di solito con `-100`. Scrivi un post qualsiasi nel canale, poi entro 24 ore lancia nel terminale:

      docker compose run --rm --entrypoint python youtube /app/tg.py canali

  Il comando risponde con la riga già pronta da copiare in `.env`.

Poi rilancia `avvia`. In **Collegamenti** apri il bot e premi **Prova**: dice il nome del canale e se il bot può pubblicare, senza mandare niente.

## 4. Limiti

- Circa un messaggio al secondo nello stesso canale.
- Un post si può togliere con il bot solo entro 48 ore; dopo va tolto a mano dall'app.
- Telegram Premium non serve.

## 5. Cambiare o cancellare il token

- Se il token è perso o rubato, scrivi `/token` a BotFather per averne uno nuovo e mettilo in Collegamenti. Controlla con **Prova** che quello vecchio non funzioni più.
- `/deletebot` cancella il bot e non si torna indietro.

## Non verificato

- Se `/token` spegne subito il token vecchio.
- I nomi esatti delle voci nelle varie app di Telegram.

## Fonti

- https://core.telegram.org/bots/features
- https://core.telegram.org/bots/tutorial
- https://core.telegram.org/bots/api
- https://core.telegram.org/bots/faq
- https://core.telegram.org/api/links
- https://core.telegram.org/api/bots/ids
