# ---- Basis-Python-Image ----
FROM python:3.13-slim

# Arbeitsverzeichnis
WORKDIR /app

# Requirements installieren
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Quellcode kopieren
COPY . .

# Cloud Run erwartet, dass dein Container auf Port 8080 lauscht
ENV PORT=8080

# Startbefehl
CMD ["python", "main.py"]
