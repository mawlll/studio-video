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
## NASA Images, Met, Cleveland, Art Institute of Chicago — verificato 01/01/2027
- NASA: `https://images-api.nasa.gov/search`, file da `images-assets.nasa.gov`. La ricerca da' le misure delle foto; per i video servono `collection.json` e `metadata.json`. Clip: copia `~medium.mp4` (vista 1280x720 su un video). Credito «NASA»; logo e insegne NASA non sono di pubblico dominio; dentro l'archivio c'e' anche materiale di altri. Qui: fuori cio' che nomina copyright, ESA, JAXA, ISRO e simili, o loghi; video solo se riprese grezze (b-roll, time-lapse, footage).
- Met: `/public/collection/v1.1/search` (la v1 search e' spenta), poi `/public/collection/v1/objects/{id}`. Solo `isPublicDomain`. Immagini da `images.metmuseum.org`, che rimanda a `images2`. Le misure del file grande non sono dette: si stimano dalla miniatura.
- Cleveland: `https://openaccess-api.clevelandart.org/api/artworks/?cc0=1`. Solo CC0.
- Art Institute: `https://api.artic.edu/api/v1/artworks/search`, immagini IIIF `/full/843,/0/default.jpg`. Vuole la testata `AIC-User-Agent`: qui il solo nome del programma. Senza, le immagini rispondono 403 (controllo anti-robot), visto dal vivo.
- NON VERIFICATO: un giro intero con le fonti vere (provato con siti finti; dal vivo solo le richieste a mano alle API).
https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf
https://www.nasa.gov/nasa-brand-center/images-and-media/
https://metmuseum.github.io/
https://openaccess-api.clevelandart.org/
https://api.artic.edu/docs/
## Pagine ufficiali
https://www.mediawiki.org/wiki/API:Etiquette
https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia
https://api.openverse.org/v1/
https://docs.openverse.org/terms_of_service.html
