# Pixabay — letto 29/12/2026
1. Registrarsi, entrare, aprire https://pixabay.com/api/docs/ : la chiave e' scritta li', accanto a `key`.
2. Incollarla in Collegamenti. Forma: numeri, trattino, lettere e numeri (non bloccante).
- Prova: `GET https://pixabay.com/api/?key=...&q=coffee&per_page=3`. Chiave errata: HTTP 400 «Invalid or missing API key» (visto dal vivo).
- Foto `/api/`, clip `/api/videos/`. Limite 100 richieste al minuto. Le risposte si conservano 24 ore (lo chiedono loro). File scaricati, mai collegati.
- Uso commerciale e modifiche si', rivendere il file com'e' no. Dire che viene da Pixabay: lo fa la descrizione.
- NON VERIFICATO: chiamata con chiave vera; revoca della chiave.
## Pagine ufficiali
https://pixabay.com/api/docs/
https://pixabay.com/service/license-summary/
