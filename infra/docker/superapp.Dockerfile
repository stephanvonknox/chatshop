# syntax=docker/dockerfile:1
FROM python:3.12-slim

# Phase C: thin image for the superapp. The superapp's only runtime deps
# are `python`, `requests`, and `flask` -- which are already listed in
# templates/honey-store/backend/requirements.txt. We install them here
# so the superapp image is self-contained. Generated-app services should
# be layered on top of templates/honey-store/backend/Dockerfile.
#
# Why is this not a multi-stage build with the template? Two reasons:
# 1. The superapp reads templates/honey-store/ at *runtime* (it has to:
#    `copy_runtime_sources` walks the template tree). We can't COPY the
#    template into the image -- that's runtime state, not a build input.
# 2. Generated apps end up at /app/superapp/generated_apps/<slug>/ and
#    are still their own deployable -- they need their own Dockerfile,
#    not this one.

WORKDIR /app

# Copy just the superapp/ tree + minimal host metadata. Tighter than
# `COPY . .` so we don't ship tests/, docs/, etc. into the image.
COPY superapp/ ./superapp/
COPY pyproject.toml README.md ./
COPY infra/docker/superapp_entrypoint.sh /entrypoint.sh

# Install dependencies. The superapp is small, so we can install the
# whole backend's requirements -- they're already a superapp runtime
# dependency (Flask-Limiter, requests, etc.).
COPY templates/honey-store/backend/requirements.txt ./templates/honey-store/backend/requirements.txt
RUN pip install --no-cache-dir -r ./templates/honey-store/backend/requirements.txt

ENV PYTHONUNBUFFERED=1 \
    FLASK_ENV=production \
    PORT=5055

EXPOSE 5055

ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "-m", "superapp.app"]
