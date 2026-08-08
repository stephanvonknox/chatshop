"""Phase C: superapp runs at 5055 and fronts generated apps at /<slug>/.

These tests pin the *shape* of the new deployment surface without
booting Docker from inside pytest (Compose tests live in CI; here we
just verify the static artifacts exist and the nginx config references
the right upstreams).

The locked spec said:
- Compose runs superapp + generated-apps + nginx
- Generated apps are reverse-proxied at /<slug>/
- Path-based, not vhost-based (default chosen when spec was loose)

So we assert: docker-compose.generated.yml exists, has a 'superapp'
service on port 5055, has an nginx service that depends on it via
service_healthy, and the nginx.conf has a /<slug>/ reverse-proxy
block with a deny-list of reserved slugs.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "docker-compose.generated.yml"
NGINX_CONF = REPO_ROOT / "infra" / "docker" / "nginx" / "nginx.conf"
SUPERAPP_DOCKERFILE = REPO_ROOT / "infra" / "docker" / "superapp.Dockerfile"

# Slugs that must NOT be treated as a generated-app proxy target --
# they collide with existing routes (/api, /static, /uploads) or with
# infrastructure endpoints (/health, /versionz, /admin).
RESERVED_SLUGS = ["api", "static", "uploads", "admin", "health", "versionz", "robots", "sitemap"]


def _read(path: Path) -> str:
    assert path.exists(), f"Missing {path}"
    return path.read_text(encoding="utf-8")


# --- docker-compose.generated.yml shape -----------------------------------


def test_compose_file_present_and_superapp_service():
    text = _read(COMPOSE_FILE)
    assert "superapp:" in text, "docker-compose.generated.yml must declare a superapp service"
    assert "5055:5055" in text or "\"5055:5055\"" in text, (
        "superapp service must expose :5055; today its healthcheck hits "
        "http://localhost:5055/ so the port must be wired through."
    )


def test_compose_nginx_depends_on_superapp_healthy():
    text = _read(COMPOSE_FILE)
    # The depends_on block under nginx must reference superapp with
    # condition: service_healthy -- without that, nginx comes up before
    # superapp is ready and the proxy 502s for the first ~10 seconds.
    assert "nginx:" in text
    assert "depends_on:" in text
    assert "superapp:" in text
    assert "condition: service_healthy" in text, (
        "nginx must wait for superapp's healthcheck before serving"
    )


def test_compose_has_healthcheck_on_superapp():
    text = _read(COMPOSE_FILE)
    # Healthcheck must hit the superapp's factory UI on 5055.
    assert "healthcheck:" in text
    assert "localhost:5055" in text


# --- nginx.conf shape ------------------------------------------------------


def test_nginx_conf_references_superapp_upstream():
    text = _read(NGINX_CONF)
    # api/ and / proxies must point at the superapp (port 5055), NOT
    # the legacy :5000 from when storefront/backend ran standalone.
    assert "http://app:5055" in text, (
        "nginx.conf must reverse-proxy / and /api/ to app:5055 "
        "(the superapp), not :5000"
    )
    # The legacy /api/ -> app:5000 line must be gone.
    assert "http://app:5000" not in text, (
        "Legacy app:5000 upstream must be replaced with app:5055"
    )


def test_nginx_conf_has_slug_reverse_proxy_block():
    text = _read(NGINX_CONF)
    # The Phase C block: ``location ~ ^/<slug>/<rest>``.
    assert "location ~ ^/" in text, "slug reverse-proxy block missing"
    assert "proxy_pass" in text


def test_nginx_conf_denylist_includes_reserved_slugs():
    text = _read(NGINX_CONF)
    for reserved in RESERVED_SLUGS:
        assert reserved in text, (
            f"Reserved slug '{reserved}' missing from nginx denylist"
        )


# --- Dockerfile + entrypoint ---------------------------------------------


def test_superapp_dockerfile_exposes_5055():
    text = _read(SUPERAPP_DOCKERFILE)
    assert "EXPOSE 5055" in text
    assert "superapp.app" in text or 'python -m superapp' in text


# --- whole-stack coherence -----------------------------------------------


def test_pipeline_consistency():
    """Sanity-check: the /<slug>/ regex in nginx accepts the same slug
    shape that the factory's slugify() produces. If these drift apart,
    generated apps would 404 on first request.
    """
    from superapp.app_factory import slugify

    samples = ["Storefront Sample", "storefront", "Test 123!", "café-and-things"]
    for s in samples:
        slug = slugify(s)
        assert re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}[a-z0-9]", slug), (
            f"slugify({s!r}) = {slug!r}; the nginx regex {r'[a-z0-9][a-z0-9-]{0,30}[a-z0-9]'} "
            "would reject it, leading to a 404 the first time a generated "
            "app is hit."
        )
