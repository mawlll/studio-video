# Codex CLI originale, preso dalle versioni ufficiali di OpenAI su GitHub e non toccato: versione e impronte fissate qui.
# Lette il 30/12/2026 da https://api.github.com/repos/openai/codex/releases/latest (campo «digest»), le stesse versioni del pacchetto @openai/codex.
# Per cambiare versione: la stessa pagina da' nome, indirizzo e sha256. Il collaudo confronta VERSIONE con «codex --version».
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ARG TARGETARCH
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 VERSIONE=0.180.0
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/* && pip uninstall -y pip
RUN python - <<'P'
import hashlib, os, platform, shutil, tarfile, tempfile, urllib.request
nome, giusta = {"amd64": ("codex-x86_64-unknown-linux-musl", "5e71d014a798f154f0bf569f7b3b580b6506ddc3981fadbe8c7947c9bb8ea008"),
                "arm64": ("codex-aarch64-unknown-linux-musl", "4ed8e88d543f90fb5d695303f739f3ec50a515cf1d8cf04f6c24e3d5c9b7409c")}[
    os.environ.get("TARGETARCH") or {"x86_64": "amd64", "aarch64": "arm64"}[platform.machine()]]
h = hashlib.sha256()
with tempfile.TemporaryFile() as f:
    with urllib.request.urlopen(f"https://github.com/openai/codex/releases/download/rust-v{os.environ['VERSIONE']}/{nome}.tar.gz", timeout=120) as r:
        while b := r.read(1 << 20):
            h.update(b); f.write(b)
    if h.hexdigest() != giusta:
        raise SystemExit("Codex scaricato non e' quello di OpenAI: impronta diversa")
    f.seek(0)
    with tarfile.open(fileobj=f) as t, open("/usr/local/bin/codex", "wb") as g:
        shutil.copyfileobj(t.extractfile(nome), g)
os.chmod("/usr/local/bin/codex", 0o755)
P
COPY --from=servente servente.py /servente.py
COPY servente_codex.py /servente_codex.py
RUN chmod a+r /servente.py /servente_codex.py
USER 1000:1000
WORKDIR /tmp
ENTRYPOINT ["python", "/servente_codex.py"]
