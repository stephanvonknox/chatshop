# syntax=docker/dockerfile:1
FROM python:3.12-slim

# Prevent .pyc files and force stdout/stderr to be unbuffered so logs
# show up immediately in `docker logs` instead of being buffered.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so this layer is cached across builds that
# only change application code, not requirements.txt.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# app.py hardcodes UPLOAD_FOLDER to /var/www/html/uploads (outside /app) -
# create it here and hand it to the same non-root user, since the app
# would otherwise fail to write to it (or need root) at runtime.
RUN useradd --create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p /var/www/html/uploads \
    && chown -R appuser:appuser /app /var/www/html
USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:5000/api/health', timeout=2).status == 200 else 1)"

# Matches the production invocation (gunicorn -w 4 -b 127.0.0.1:5000 app:app),
# except bound to 0.0.0.0 so the nginx container can reach it over the
# Docker network instead of only localhost.
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
