FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browser
RUN apt-get update && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends ffmpeg fonts-inter fonts-jetbrains-mono fonts-noto-color-emoji \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
 && apt-get update && playwright install --with-deps --only-shell chromium \
 && rm -rf /var/lib/apt/lists/* /tmp/* && pip uninstall -y pip
COPY app /app
COPY tests /tests
RUN chmod -R a+rX /app /tests
WORKDIR /app
USER 1000:1000
ENTRYPOINT ["python", "/app/studio.py"]
CMD ["--help"]
