FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Police Liberation Sans pour le compilateur PDF Typst
# - Sources apt basculées en HTTPS (certains réseaux d'école/entreprise interceptent le HTTP)
# - Étape non bloquante : si l'installation échoue, Typst utilise ses polices embarquées
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources 2>/dev/null || true; \
    (apt-get update && apt-get install -y --no-install-recommends fonts-liberation) \
    || echo "WARN: fonts-liberation non installee, polices Typst embarquees utilisees"; \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
