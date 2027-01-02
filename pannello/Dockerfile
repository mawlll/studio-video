FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir --no-deps -r /tmp/requirements.txt && rm /tmp/requirements.txt && pip uninstall -y pip
COPY comune.py tiktok_testo.py tiktok_pagina.py instagram_pagina.py avvisi.py sicurezza.py pagine.py web.py account.py qr.py busta.py guide.py collegamenti.py immagini_pagina.py musica_pagina.py materiale_pagina.py scrivi.py numeri.py consigli_pagina.py temi.py abbonamento.py aiuto.py scadenza.py canale_comune.py canale_pagine.py canale_web.py descrizioni.py descrizioni_pagina.py segnala.py segnala_pagina.py /pannello/
COPY statici /pannello/statici
RUN chmod -R a+rX /pannello
WORKDIR /pannello
USER 1000:1000
CMD ["python", "web.py"]
