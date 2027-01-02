# Studio Video

Turn a text file into a finished video, on your own computer. Shorts (1080x1920) and long tutorials (1920x1080), with a private web dashboard to edit, upload to YouTube, post to Telegram and, if you want, send Shorts to TikTok and Instagram. Everything runs in Docker.

The program, the dashboard and the guides are in Italian.

## What it does

- Builds videos from a `video.json`: title cards, lists, code, clips, images, voice, subtitles, music, thumbnail, chapters.
- Finds free photos and clips for each scene (Wikimedia Commons, Openverse, three museum collections, NASA; Pixabay, Coverr, Pexels and Cloudflare Workers AI with a key) and, with a free Gemini key, has the AI check them.
- Never leaves a scene empty in silence: it tries other words, then the subject of the video, then reuses a good image from another scene. If nothing is left it stops, warns you, and lets you retry or upload your own photo or video.
- Does voice, images, editing and private upload in one click, from the dashboard.
- Keeps your own music library to put under the videos, with a volume slider and a preview of voice and music together.
- Can start every new video with a default track and volume, which you can change or remove for each video.
- Uploads to YouTube, always as private. Going public takes a separate confirmation.
- Schedules a private video to go public at a date and time you choose.
- Replaces a published video with a new version.
- Suggests new video ideas from your own numbers and from YouTube searches.
- Edits titles, descriptions and tags of your channel, with a preview and the old text kept.
- Posts videos to a Telegram channel and removes them.
- Sends vertical Shorts to TikTok and Instagram Reels through Buffer (optional, your own Buffer account and key), always after a confirmation.
- Adds affiliate and sponsor blocks to descriptions, and links Shorts with long videos.
- Keeps video themes (series) with a weekly plan, and writes a report on your channel with the AI service you choose (section «Consigli»).
- Can offer a «Segnala un problema» form, only if you set the address of a collector (see `segnalazioni/`). Without an address the form is not there and nothing is sent.
- Writes scripts and translations with the AI service you choose (Gemini, OpenAI, Claude, Grok, DeepSeek, Ollama or an OpenAI-compatible local server), with spending limits. Follows the requests you write with the topic (tone, number of scenes, a closing invitation to subscribe) and tells you which ones it did not follow.
- Can also write texts with your own Claude, Gemini or ChatGPT subscription (optional, see below).
- Shows channel numbers from YouTube Analytics, with views up to now taken from the video counters.

Building a video needs no account and no key. YouTube, Telegram, Buffer and AI are optional.

## Requirements

- Docker 28 or later with Compose 2.34 or later (Docker Desktop on Windows and Mac, Docker Engine or Desktop on Linux)
- About 10 GB of free disk space, and internet access for the first build

## Download

On this GitHub page press **Code**, then **Download ZIP**, and extract it. Or, with Git: `git clone` followed by the address of this page, then `cd studio-video`. The project folder is the one that contains `avvia.ps1` and `avvia.sh`.

## Start

Windows (PowerShell, in the project folder):

    powershell -ExecutionPolicy Bypass -File .\avvia.ps1

Linux and Mac:

    bash avvia.sh

The script builds the images, asks for a dashboard user name and password, then opens http://127.0.0.1:8790 (http://[::1]:8790 on Linux with Docker Engine). The page is reachable only from your computer.

Build the ready-made example, voice included:

    powershell -ExecutionPolicy Bypass -File .\avvia.ps1 esegui studio monta esempio_short
    bash avvia.sh esegui studio monta esempio_short

The result is `uscite/esempio_short/video.mp4`.

## What has been tested

| | Status |
|---|---|
| Windows with Docker Desktop | Tested |
| Linux with Docker Engine | Tested inside a test container, not on a separate machine |
| Mac, Intel and Apple Silicon | **Never tested** |
| YouTube upload, Telegram posts | Tested with the real services |
| Editing channel texts, making a video private and removing a Telegram post from the dashboard | Tested only against fake servers |
| Gemini voice, Ollama | Tested with the real service |
| Scheduling a video, replacing a video | Tested only against fake servers, never on a real video |
| Empty scenes, uploaded photos and videos, music preview, default track, requests in scripts | Tested with real video and audio processing, but against fake photo sites and fake AI services |
| Claude, Gemini and ChatGPT subscriptions | Tested only against fake servers, **never with a real account** |
| Gemini text, OpenAI, Claude, Grok, DeepSeek | Tested only against fake servers, never with a real key |
| Error alerts on Telegram | Tested only against a fake server |
| TikTok and Instagram through Buffer | Tested only against a fake Buffer, **never with the real service** |
| Description blocks, themes, channel report, problem reports | Tested only against fake servers |

## Using your own subscription (optional, experimental)

`avvia claude`, `avvia gemini` and `avvia codex` sign you in with the original program of each company, in a separate container. The dashboard never sees your login. Personal use only, each person with their own account.

- The Gemini and ChatGPT connections have **never been tried with a real account**, and neither has the Claude one.
- **ChatGPT can spend credits already on your account**: OpenAI offers no setting to forbid it. The program checks the limit before each request, but a request can still go over. The only sure way is to have no credits.
- **OpenAI's terms do not clearly cover this use** (a dashboard asking for texts). This is our reading, not an opinion from OpenAI.
- With a Gemini subscription Google may use your texts to improve its products, and people may read them.

Read [SICUREZZA.md](SICUREZZA.md) before connecting one.

## Guides (in Italian)

- [INSTALLA.md](INSTALLA.md): installation step by step, common problems
- [LEGGIMI.md](LEGGIMI.md): every command and the `video.json` format
- [SICUREZZA.md](SICUREZZA.md): who sees what, and the known limits. Read it before opening the dashboard to the internet
- [.env.example](.env.example): every setting explained
- [guide_servizi/](guide_servizi/): how to get the keys of each service

Never publish `.env`, `segreti*/` or `conti/`: they hold your keys and your spending records.

## License

[GPL-3.0](LICENSE). Fonts and other third-party parts: [licenze/TERZE_PARTI.md](licenze/TERZE_PARTI.md).

YouTube, Telegram, TikTok, Instagram, Buffer and the AI services belong to their owners. This project is not affiliated with them.
