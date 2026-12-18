# Deployment image for Render (or any Docker host). Pinned to Python 3.11
# for consistency with the original Fly.io setup and reliable prebuilt wheels
# across dependencies on Linux.
FROM python:3.11-slim

# ffmpeg: audio extraction for video transcription.
# tesseract-ocr: OCR fallback for scanned PDF pages.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# No persistent disk on this host (e.g. Render's free tier) — db_sync.py
# restores the database from a Backblaze B2 snapshot at startup instead, so
# this directory just needs to exist before that first write.
RUN mkdir -p /app/db

EXPOSE 8080

# --workers 1: the app keeps background state in each process (the file
# watcher thread and Flask-Limiter's in-memory rate counters) — more than
# one worker would duplicate all of that rather than share it. --timeout
# 120: transcription calls to Groq can take a while on a longer video and
# shouldn't be killed mid-request. Binds to $PORT when the host provides one
# (Render) and falls back to 8080 otherwise (Fly.io, local Docker runs).
CMD gunicorn --workers 1 --timeout 120 --bind 0.0.0.0:${PORT:-8080} app:app
