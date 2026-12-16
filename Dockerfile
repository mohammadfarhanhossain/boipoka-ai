FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FLASK_ENV=production

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

# config.json (Gemini key) and .env.local are dockerignored — inject them
# at runtime (compose volume / platform secret files), or set
# GEMINI_API_KEY / FLASK_SECRET_KEY env vars instead.
CMD ["sh", "-c", "gunicorn wsgi:app --bind 0.0.0.0:${PORT:-5000} --workers 2 --threads 4 --timeout 300 --access-logfile - --error-logfile -"]
