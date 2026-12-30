# Claude Code originale, preso da Anthropic e non toccato: versione e impronta fissate qui.
# Impronte lette il 29/12/2026 dal manifest.json di questa versione, con la firma di Anthropic controllata (31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE).
# Per cambiare versione: https://code.claude.com/docs/en/setup, «Binary integrity». Il collaudo confronta VERSIONE con «claude --version».
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ARG TARGETARCH
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 VERSIONE=2.1.352
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* && pip uninstall -y pip
RUN python - <<'P'
import hashlib, os, platform, urllib.request
arco = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}[os.environ.get("TARGETARCH") or platform.machine()]
giusta = {"x64": "8bc94a846d365351c589c3e249b3c15de0f4fa7b17e32b903ad137d9cfdfa2fa", "arm64": "c8cb45c2b0d99c8ff8c8d5c82bee3164a367da500de74635afb656278edf8588"}[arco]
h = hashlib.sha256()
with urllib.request.urlopen(f"https://downloads.claude.ai/claude-code-releases/{os.environ['VERSIONE']}/linux-{arco}/claude", timeout=120) as r, open("/usr/local/bin/claude", "wb") as f:
    while b := r.read(1 << 20):
        h.update(b); f.write(b)
if h.hexdigest() != giusta:
    raise SystemExit("Claude Code scaricato non e' quello di Anthropic: impronta diversa")
os.chmod("/usr/local/bin/claude", 0o755)
P
COPY servente.py /servente.py
RUN chmod a+r /servente.py
USER 1000:1000
WORKDIR /tmp
ENTRYPOINT ["python", "/servente.py"]
