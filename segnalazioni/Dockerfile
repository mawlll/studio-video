# Il servizio che riceve le segnalazioni dei problemi: solo Python, senza librerie in piu' ne' pip.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
 && pip uninstall -y pip && mkdir /var/segnalazioni && chown 101:101 /var/segnalazioni
COPY --chmod=0444 server.py /server.py
USER 101:101
EXPOSE 8080
CMD ["python", "-I", "/server.py"]
