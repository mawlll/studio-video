# Pezzi di terzi

Il programma è distribuito con licenza GPL-3.0 (file `LICENSE`). Qui sotto quello che viene da altri.

## Compreso nel repository

| File | Cos'è | Licenza |
|---|---|---|
| `pannello/statici/testo.woff2`, `testo_forte.woff2` | Inter 4.001 (Regular, SemiBold), ridotto ai caratteri che servono | SIL Open Font License 1.1: [Inter-OFL.txt](Inter-OFL.txt) |
| `pannello/statici/titoli.woff2`, `accesso.woff2` | Inter Display 4.001 (Black), ridotto ai caratteri che servono | SIL Open Font License 1.1: [Inter-OFL.txt](Inter-OFL.txt) |
| `progetti/esempio_short/voce/*.wav` | Voce sintetica delle tre frasi dell'esempio, fatta con Gemini TTS | Generata per questo progetto; non è la voce di una persona |

Copyright (c) 2016 The Inter Project Authors (https://github.com/rsms/inter). I font restano sotto la loro licenza, non sotto la GPL.
Le immagini `pannello/statici/marchio.png` e `giu.svg` sono disegnate per questo progetto e seguono la GPL-3.0.

## Scaricato durante la costruzione, non compreso nel repository

Solo se colleghi un abbonamento: Claude Code (Anthropic) e Antigravity CLI (Google), programmi proprietari con le condizioni di chi li distribuisce; Codex CLI (OpenAI), Apache-2.0.

Licenze lette nei pacchetti installati. Chi distribuisce le immagini Docker già costruite deve rispettare anche queste.

| Pezzo | Licenza |
|---|---|
| Immagine `python:3.13-slim` (Python, Debian) | PSF-2.0; pacchetti Debian ognuno con la sua |
| FFmpeg 7.1 di Debian, compilato con `--enable-gpl` | GPL |
| Font Inter e JetBrains Mono (pacchetti Debian) | OFL-1.1 e Apache-2.0 |
| Font Noto Color Emoji (pacchetto Debian) | OFL-1.1 e Apache-2.0 |
| Chromium senza finestra, scaricato da Playwright | BSD-3-Clause e altre, elencate nel browser |
| playwright, requests, google-api-python-client, google-auth, google-auth-oauthlib, google-auth-httplib2, google-api-core, googleapis-common-protos, proto-plus, opentelemetry-api | Apache-2.0 |
| cryptography, packaging, uritemplate | Apache-2.0 oppure BSD |
| protobuf, idna, oauthlib, pyasn1, pyasn1_modules, pycparser, starlette, uvicorn, click | BSD |
| charset-normalizer, httplib2, pyparsing, urllib3, anyio, h11 | MIT |
| cffi | MIT-0 |
| greenlet | MIT e PSF-2.0 |
| requests-oauthlib | ISC |
| certifi | MPL-2.0 |
| typing_extensions | PSF-2.0 |
