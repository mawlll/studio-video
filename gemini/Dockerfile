# Antigravity CLI originale, preso da Google e non toccato: versione e impronte fissate qui.
# Lette il 29/12/2026 dai manifest usati da https://antigravity.google/cli/install.sh (…run.app/manifests/linux_amd64.json e linux_arm64.json). Google non pubblica una firma a parte.
# Per cambiare versione: gli stessi manifest danno version, url e sha512. Il collaudo confronta VERSIONE con «agy --version».
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ARG TARGETARCH
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 VERSIONE=1.6.5 RILASCIO=1.6.5-6320729260687360
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* && pip uninstall -y pip
RUN python - <<'P'
import hashlib, os, platform, shutil, tarfile, tempfile, urllib.request
dove, giusta = {"amd64": ("linux-x64/cli_linux_x64", "3b9749fb83e1b10b22aa168449467d417b216a1dac595d574453f86c7f8022c46004381f9d5bf8898b44dd5bbc6cbacc9abc3c4b338dbcafb02f4962f36bb1f8"),
                "arm64": ("linux-arm/cli_linux_arm64", "e9133262ff02b247489eca683d912334033875cc86e59300fcaa237b84696d7b66de345a69abdec01fa15a7fd4876abbd4d87347f06a8128ff891e89c664984e")}[
    os.environ.get("TARGETARCH") or {"x86_64": "amd64", "aarch64": "arm64"}[platform.machine()]]
h = hashlib.sha512()
with tempfile.TemporaryFile() as f:
    with urllib.request.urlopen(f"https://storage.googleapis.com/antigravity-public/antigravity-cli/{os.environ['RILASCIO']}/{dove}.tar.gz", timeout=120) as r:
        while b := r.read(1 << 20):
            h.update(b); f.write(b)
    if h.hexdigest() != giusta:
        raise SystemExit("Antigravity scaricato non e' quello di Google: impronta diversa")
    f.seek(0)
    with tarfile.open(fileobj=f) as t, open("/usr/local/bin/agy", "wb") as g:
        shutil.copyfileobj(t.extractfile("antigravity"), g)
os.chmod("/usr/local/bin/agy", 0o755)
P
COPY --from=servente servente.py /servente.py
COPY servente_gemini.py /servente_gemini.py
RUN chmod a+r /servente.py /servente_gemini.py
USER 1000:1000
WORKDIR /tmp
ENTRYPOINT ["python", "/servente_gemini.py"]
