# Image dasar Python ringan
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/app/data/inventory.db

WORKDIR /app

# Jalankan aplikasi dengan user biasa (bukan root) demi keamanan
RUN useradd --create-home --uid 1000 appuser

# Pasang dependensi lebih dulu agar layer ini di-cache saat kode berubah
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY static ./static

RUN mkdir -p /app/data && chown -R appuser:appuser /app/data
USER appuser

# Data SQLite disimpan di volume agar tidak hilang saat container dihapus
VOLUME ["/app/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
