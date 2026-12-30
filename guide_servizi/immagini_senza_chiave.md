# Wikimedia Commons e Openverse, senza chiave — verificato 29/12/2026
## Commons
- API `https://commons.wikimedia.org/w/api.php`; file da `upload.wikimedia.org` e, per le miniature, `thumb.wikimedia.org` (visto dal vivo).
- Vuole un User-Agent col contatto di chi usa il programma: `WIKIMEDIA_CONTATTO` in `.env`. Senza, il nome del programma e basta: visti molti 429 su file e clip.
- Provato dal vivo: la ricerca (`list=search`) rispondeva «cirrussearch-too-busy-error»; si passa dalle categorie (`allcategories`, poi `categorymembers`), la ricerca resta di riserva.
- Licenza per ogni file (`extmetadata`): qui solo CC0, pubblico dominio, CC BY. CC BY: autore, licenza e «adattata» in descrizione. Pubblico dominio puo' cambiare da Paese a Paese.
## Openverse
- API `https://api.openverse.org/v1/images/`. Senza chiave: visto dal vivo un limite di 10 ricerche al giorno per indirizzo; finito, 429 con un'attesa di quasi un giorno.
- Solo foto. La licenza e' quella dichiarata da chi pubblica: Openverse non la garantisce.
- NON VERIFICATO: una ricerca vera riuscita con questo programma (limite gia' finito il giorno della prova; provata con risposte finte).
## Pagine ufficiali
https://www.mediawiki.org/wiki/API:Etiquette
https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia
https://api.openverse.org/v1/
https://docs.openverse.org/terms_of_service.html
