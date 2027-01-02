# Cloudflare Workers AI (immagini generate) — letto 01/01/2027
- API: `POST https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell`, `Authorization: Bearer {token}`, `{"prompt", "steps": 4, "seed"}`. Risposta `result.image` in base64 (JPEG). Prompt al massimo 2048 caratteri, `steps` al massimo 8.
- Gratis 10.000 neuroni al giorno, si azzera alle 00:00 UTC. Piano gratuito: oltre, le richieste falliscono; piano Workers Paid: oltre si paga. FLUX schnell: 4,80 neuroni a riquadro 512x512 e 9,60 a passo (circa 60 a immagine, stima). FLUX klein 4b: circa 104 al megapixel, non usato.
- Token: pagina Workers AI, «Use REST API», «Create a Workers AI API Token»; lì anche l'Account ID. Token fatto a mano: permessi «Workers AI - Read» e «Workers AI - Edit».
- Nel programma: solo per le scene senza foto o clip vere, prima di ripetere quella di un'altra scena; al massimo 2 prove a scena, 12 a giro, 100 al giorno. La prova della chiave chiede solo l'elenco dei modelli (`/ai/models/search`).
- NON VERIFICATO: nessuna richiesta vera (nessun account); provato con un server finto.
## Pagine ufficiali
https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/
https://developers.cloudflare.com/workers-ai/platform/pricing/
https://developers.cloudflare.com/workers-ai/get-started/rest-api/
