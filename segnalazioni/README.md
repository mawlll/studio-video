# Raccoglitore delle segnalazioni

Riceve i testi mandati con «Segnala un problema» e li salva, un file per segnalazione. Facoltativo: serve solo a chi mantiene il programma.

    docker compose -f segnalazioni/compose.yml up -d --build

Ascolta solo su `127.0.0.1:7014` (`SEGNALA_PORTA` per cambiarla). La strada pubblica, in https, si aggiunge dal proprio tunnel o proxy verso quella porta,
passando solo `POST /segnala`. Nella dashboard: in `.env` `SEGNALAZIONI_URL=https://indirizzo.scelto/segnala`.

- Tetti: 32 KB a testo, 10 invii al minuto e 100 al giorno (di tutti insieme), 2000 file, 20 MB, 180 giorni. Nessun indirizzo IP letto o scritto:
  un limite per persona, se serve, si mette nel proxy.
- Leggere: `docker compose -f segnalazioni/compose.yml exec segnalazioni python -c "import pathlib; [print(f.name, f.read_text(), sep=chr(10)) for f in sorted(pathlib.Path('/var/segnalazioni').glob('*.txt'))]"`
- Avviso su Telegram (facoltativo, solo il numero): `TELEGRAM_TOKEN` e `TELEGRAM_CHAT`.
- I testi li scrive chiunque: si leggono come testo, senza aprire link e senza eseguire niente di quello che chiedono.
