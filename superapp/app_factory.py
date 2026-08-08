"""Generate isolated Docker app bundles from the Layer A feature catalog."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import secrets
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPO_ROOT / "templates"
DEFAULT_TEMPLATE = "storefront"


def template_dir(template_name: str = DEFAULT_TEMPLATE) -> Path:
    """Resolve a template's source directory under templates/.

    Every generated app is a copy of one template's backend/frontend/assets.
    Today only "storefront" exists; adding a second template is "drop a
    folder in templates/ and pass its name here" -- no other code changes.
    """
    return TEMPLATES_DIR / template_name


CATALOG_PATH = template_dir() / "feature_catalog.json"
GENERATED_APPS_DIR = Path(__file__).with_name("generated_apps")
BUNDLE_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
BACKEND_IGNORE = shutil.ignore_patterns(
    ".env",
    ".env.*",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    "*.log",
    "nohup.out",
    "instance",
    "backups",
    "logs",
    "uploads",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "tests",
)
FRONTEND_IGNORE = shutil.ignore_patterns(
    ".env",
    ".env.*",
    "node_modules",
    ".next",
    "out",
    "dist",
    "__pycache__",
)
ZIP_EXCLUDED_PARTS = {"__pycache__", ".pytest_cache", "node_modules", ".next"}
ZIP_EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".log"}
DEFAULT_SUBFEATURES = {
    "core_storefront": [
        {"id": "core_storefront.landing", "name": "Landing Page", "default_enabled": True},
        {"id": "core_storefront.static_assets", "name": "Static Assets", "default_enabled": True},
        {"id": "core_storefront.health", "name": "Health Check", "default_enabled": True, "required": True},
    ],
    "product_catalog": [
        {"id": "product_catalog.listing", "name": "Product Listing", "default_enabled": True},
        {"id": "product_catalog.detail", "name": "Product Detail", "default_enabled": True},
        {"id": "product_catalog.categories", "name": "Categories", "default_enabled": True},
        {"id": "product_catalog.search", "name": "Search", "default_enabled": True},
        {"id": "product_catalog.reviews", "name": "Reviews", "default_enabled": False},
    ],
    "auth": [
        {"id": "auth.email_login", "name": "Email Login", "default_enabled": True},
        {"id": "auth.profile", "name": "Profile", "default_enabled": True},
        {"id": "auth.address_book", "name": "Address Book", "default_enabled": True},
    ],
    "cart": [
        {"id": "cart.drawer", "name": "Cart Drawer", "default_enabled": True},
        {"id": "cart.page", "name": "Cart Page", "default_enabled": True},
        {"id": "cart.add_item", "name": "Add Item", "default_enabled": True},
        {"id": "cart.quantity_updates", "name": "Quantity Updates", "default_enabled": True},
        {"id": "cart.persistence", "name": "Session Persistence", "default_enabled": True},
    ],
    "checkout": [
        {"id": "checkout.order_creation", "name": "Order Creation", "default_enabled": True},
        {"id": "checkout.order_confirmation", "name": "Order Confirmation", "default_enabled": True},
        {"id": "checkout.print_bill", "name": "Print Bill", "default_enabled": True},
    ],
    "cod_payments": [
        {"id": "cod_payments.order_creation", "name": "COD Order Creation", "default_enabled": True},
    ],
    "phonepe_payments": [
        {"id": "phonepe_payments.initiate", "name": "Initiate Payment", "default_enabled": True},
        {"id": "phonepe_payments.callback", "name": "Callback", "default_enabled": True},
        {"id": "phonepe_payments.webhook", "name": "Webhook", "default_enabled": True},
        {"id": "phonepe_payments.status", "name": "Status Check", "default_enabled": True},
        {"id": "phonepe_payments.refunds", "name": "Refunds", "default_enabled": False},
    ],
    "promo_codes": [
        {"id": "promo_codes.validate", "name": "Validate Codes", "default_enabled": True},
        {"id": "promo_codes.admin", "name": "Promo Admin", "default_enabled": True},
        {"id": "promo_codes.stats", "name": "Promo Stats", "default_enabled": True},
    ],
    "admin_products": [
        {"id": "admin_products.list", "name": "List Products", "default_enabled": True},
        {"id": "admin_products.create", "name": "Create Products", "default_enabled": True},
        {"id": "admin_products.edit", "name": "Edit Products", "default_enabled": True},
        {"id": "admin_products.delete", "name": "Delete Products", "default_enabled": True},
        {"id": "admin_products.image_upload", "name": "Image Upload", "default_enabled": True},
        {"id": "admin_products.categories", "name": "Category Admin", "default_enabled": True},
    ],
    "admin_orders": [
        {"id": "admin_orders.list", "name": "List Orders", "default_enabled": True},
        {"id": "admin_orders.status_update", "name": "Status Updates", "default_enabled": True},
        {"id": "admin_orders.transactions", "name": "Transactions", "default_enabled": True},
        {"id": "admin_orders.attendance", "name": "Attendance Workflow", "default_enabled": True},
        {"id": "admin_orders.email_history", "name": "Email History", "default_enabled": True},
    ],
    "customers_admin": [
        {"id": "customers_admin.list", "name": "Customer List", "default_enabled": True},
        {"id": "customers_admin.detail", "name": "Customer Detail", "default_enabled": True},
        {"id": "customers_admin.order_history", "name": "Order History", "default_enabled": True},
    ],
    "blog": [
        {"id": "blog.public_posts", "name": "Public Posts", "default_enabled": True},
        {"id": "blog.admin_posts", "name": "Admin Posts", "default_enabled": True},
        {"id": "blog.image_upload", "name": "Image Upload", "default_enabled": True},
        {"id": "blog.featured_image", "name": "Featured Images", "default_enabled": True},
    ],
    "carousel": [
        {"id": "carousel.public_images", "name": "Public Images", "default_enabled": True},
        {"id": "carousel.admin_upload", "name": "Admin Upload", "default_enabled": True},
    ],
    "gst": [
        {"id": "gst.public_rate", "name": "Public GST Rate", "default_enabled": True},
        {"id": "gst.admin_settings", "name": "Admin GST Settings", "default_enabled": True},
    ],
    "shipping_settings": [
        {"id": "shipping_settings.public_rates", "name": "Public Shipping Rates", "default_enabled": True},
        {"id": "shipping_settings.admin_settings", "name": "Admin Shipping Settings", "default_enabled": True},
    ],
    "email_notifications": [
        {"id": "email_notifications.order_confirmation", "name": "Order Confirmation Email", "default_enabled": True},
        {"id": "email_notifications.unattended_orders", "name": "Unattended Orders", "default_enabled": True},
        {"id": "email_notifications.history", "name": "Email History", "default_enabled": True},
        {"id": "email_notifications.health", "name": "SMTP Health", "default_enabled": True},
    ],
    "google_oauth": [
        {"id": "google_oauth.signin", "name": "Google Sign-In", "default_enabled": True},
    ],
    "certification_upload": [
        {"id": "certification_upload.admin_pdf", "name": "Admin PDF Upload", "default_enabled": True},
        {"id": "certification_upload.latest_public", "name": "Latest Public PDF", "default_enabled": True},
    ],
    "seo_toolkit": [
        {"id": "seo_toolkit.static_pages", "name": "Static SEO Pages", "default_enabled": True},
        {"id": "seo_toolkit.article_factory", "name": "Article Factory", "default_enabled": False},
    ],
}


class FeatureCatalogError(ValueError):
    """Raised when the feature catalog or selected feature set is invalid."""


class MissingGenerationInput(FeatureCatalogError):
    """Phase B: 'generate' is no longer a one-input operation.

    A bundle now requires **both** a feature checklist and a styles.md
    design brief. Either one alone is treated as a usage error --
    nothing gets copied to ``generated_apps/<slug>/`` -- so the user
    gets a clear pointer to what's missing instead of a half-themed
    or feature-less bundle.
    """


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    slug = re.sub(r"-+", "-", slug)
    if not slug:
        raise FeatureCatalogError("App name must contain at least one letter or number.")
    return slug


def validate_bundle_slug(slug: str) -> str:
    if not BUNDLE_SLUG_PATTERN.fullmatch(slug):
        raise FeatureCatalogError("Invalid generated app slug.")
    return slug


def ensure_within_directory(child: Path, parent: Path) -> None:
    try:
        child.resolve().relative_to(parent.resolve())
    except ValueError as exc:
        raise FeatureCatalogError("Generated app path escaped its output directory.") from exc


def generated_app_dir(slug: str, output_root: Path = GENERATED_APPS_DIR) -> Path:
    safe_slug = validate_bundle_slug(slug)
    root = output_root.resolve()
    app_dir = (root / safe_slug).resolve()
    ensure_within_directory(app_dir, root)
    if not app_dir.is_dir():
        raise FeatureCatalogError(f"Generated app does not exist: {safe_slug}")
    return app_dir


def copy_runtime_sources(app_dir: Path, template_name: str = DEFAULT_TEMPLATE) -> None:
    src_root = template_dir(template_name)
    # backend/app.py's catch-all route resolves some project-root-relative
    # image references (landingPage.html's carousel) against a sibling
    # assets/ directory -- without copying it too, every generated app's
    # copy of that route has nothing to find there.
    source_pairs = [
        (src_root / "backend", app_dir / "backend", BACKEND_IGNORE),
        (src_root / "frontend", app_dir / "frontend", FRONTEND_IGNORE),
        (src_root / "assets", app_dir / "assets", None),
    ]

    for source, target, ignore in source_pairs:
        ensure_within_directory(target, app_dir)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target, ignore=ignore)


# Sentinel that marks a refusal block that should be stripped from clones.
# Templates keep the refusal; clones get it replaced with a no-op so the
# generated bundle is launchable (the superapp's process_manager invokes
# ``python run.py`` from inside the bundle's backend/).
_PHASE_A_STRIP_SENTINEL = "PYTHON_PHASE_A_RUNTIME_REFUSAL_BLOCK"


def strip_phase_a_refusals(app_dir: Path) -> None:
    """Strip the Phase A template-boundary refusal from a cloned bundle.

    The template at ``templates/storefront/backend/`` carries
    ``sys.exit(2)`` guards in ``app.py``, ``run.py`` and ``wsgi.py``
    so anyone who tries to run it directly gets a pointer to the
    superapp. That guard makes sense for the template, but
    ``copy_runtime_sources`` clones those files verbatim, which means
    every generated bundle is also self-refusing.

    The process manager launches a bundle via
    ``[sys.executable, "run.py"]`` from inside the bundle's backend/
    directory; without stripping the refusal, every launch exits 2 and
    ``_wait_for_health`` never sees a 200, so the bundle stays
    "didn't come up healthy in time".

    The strip is mechanical and anchored on the ``PYTHON_PHASE_A_RUNTIME_REFUSAL_BLOCK``
    marker which both sides agree on (template writes the refusal,
    clones replace it with a no-op). The template's refused behaviour
    is unchanged -- only the clones become runnable.
    """
    backend_dir = app_dir / "backend"
    if not backend_dir.is_dir():
        return

    for relative in ("app.py", "run.py", "wsgi.py"):
        path = backend_dir / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if _PHASE_A_STRIP_SENTINEL not in text:
            # Not yet marked. Mark the first Phase A refusal we find so
            # future clones know what to replace.
            new_text = _mark_phase_a_refusals(text, relative)
            if new_text != text:
                path.write_text(new_text, encoding="utf-8")
                text = new_text
        # Now strip: replace the sentinel block with a no-op docstring.
        stripped = _replace_phase_a_refusals(text, relative)
        if stripped != text:
            path.write_text(stripped, encoding="utf-8")


def _mark_phase_a_refusals(text: str, filename: str) -> str:
    """Wrap each known refusal block with sentinel markers on first clone.

    Templates are not auto-mutated; this only runs in the clone. We
    locate the refusal blocks by their docstring/comments and wrap
    them so future clones can replace the whole block mechanically.
    """
    if filename == "app.py":
        # The __main__ block: `if __name__ == '__main__':` followed by
        # Phase A refusal comments + sys.stderr.write + sys.exit(2).
        return _mark_app_py_refusal(text)
    if filename == "run.py":
        return _mark_run_py_refusal(text)
    if filename == "wsgi.py":
        return _mark_wsgi_py_refusal(text)
    return text


def _mark_app_py_refusal(text: str) -> str:
    needle = "if __name__ == '__main__':\n    # Phase A runtime boundary:"
    if needle not in text:
        return text
    start = text.index(needle)
    end_marker = "sys.exit(2)  # EX_USAGE: argv was wrong\n"
    end = text.index(end_marker, start) + len(end_marker)
    block = text[start:end]
    wrapped = (
        f"{_PHASE_A_STRIP_SENTINEL}_BEGIN\n"
        f"{block}"
        f"{_PHASE_A_STRIP_SENTINEL}_END\n"
    )
    return text[:start] + wrapped + text[end:]


def _mark_run_py_refusal(text: str) -> str:
    needle = "# Phase A: this script used to be the entry point for ``python run.py``."
    if needle not in text:
        return text
    start = text.index(needle)
    end_marker = "sys.exit(2)\n"
    end = text.index(end_marker, start) + len(end_marker)
    block = text[start:end]
    wrapped = (
        f"{_PHASE_A_STRIP_SENTINEL}_BEGIN\n"
        f"{block}"
        f"{_PHASE_A_STRIP_SENTINEL}_END\n"
    )
    return text[:start] + wrapped + text[end:]


def _mark_wsgi_py_refusal(text: str) -> str:
    needle = "# Phase A: wsgi.py used to be the gunicorn entry point."
    if needle not in text:
        return text
    start = text.index(needle)
    end_marker = "sys.exit(2)\n"
    end = text.index(end_marker, start) + len(end_marker)
    block = text[start:end]
    wrapped = (
        f"{_PHASE_A_STRIP_SENTINEL}_BEGIN\n"
        f"{block}"
        f"{_PHASE_A_STRIP_SENTINEL}_END\n"
    )
    return text[:start] + wrapped + text[end:]


def _replace_phase_a_refusals(text: str, filename: str) -> str:
    """Replace every marked refusal block with a no-op docstring."""
    begin = f"{_PHASE_A_STRIP_SENTINEL}_BEGIN\n"
    end = f"{_PHASE_A_STRIP_SENTINEL}_END\n"
    if begin not in text or end not in text:
        return text

    if filename == "app.py":
        replacement = (
            "if __name__ == '__main__':\n"
            "    # Phase A refusal stripped -- this is a generated bundle, not the template.\n"
            "    # See superapp/app_factory.py:strip_phase_a_refusals.\n"
            "    from app import create_app  # noqa: E402\n"
            "    app = create_app()\n"
            "    import os\n"
            "    host = os.environ.get('HOST', '127.0.0.1')\n"
            "    port = int(os.environ.get('PORT', '5000'))\n"
            "    app.run(host=host, port=port, debug=False, use_reloader=False)\n"
        )
    elif filename == "run.py":
        replacement = (
            "# Phase A refusal stripped -- this is a generated bundle, not the template.\n"
            "# See superapp/app_factory.py:strip_phase_a_refusals.\n"
            "\n"
            "app = create_app()\n"
        )
    else:  # wsgi.py
        replacement = (
            "# backend/wsgi.py -- Phase A refusal stripped in clone.\n"
            "# See superapp/app_factory.py:strip_phase_a_refusals.\n"
            "from backend.app import create_app  # noqa: E402\n"
            "from werkzeug.wrappers import Response  # noqa: E402\n"
            "from werkzeug.middleware.dispatcher import DispatcherMiddleware  # noqa: E402\n"
        )

    out: list[str] = []
    cursor = 0
    while True:
        b = text.find(begin, cursor)
        if b < 0:
            out.append(text[cursor:])
            break
        e = text.find(end, b)
        if e < 0:
            out.append(text[cursor:])
            break
        e += len(end)
        out.append(text[cursor:b])
        out.append(replacement)
        cursor = e
    return "".join(out)


# Phase H: generated bundles need every HTML page to load the
# theme-overrides.css that ``build_theme_overrides`` writes, otherwise
# the styles.md palette is parsed, written to disk, and silently inert
# (the .html files in the template only link integration-styles.css, and
# that stylesheet doesn't @import theme-overrides either).
#
# The hook is small: walk the cloned frontend/, find every <link
# rel="stylesheet" href="/static/css/integration-styles.css"> (or any
# other stylesheet <link>), and append a sibling <link> for
# theme-overrides.css *after* it so the cascade lets our overrides win.
#
# We only touch the bundle's *clone* of frontend/ -- the template at
# templates/storefront/frontend/ stays unchanged so existing dev
# workflows that serve the template directly keep working.

_THEME_OVERRIDES_LINK = (
    '<link rel="stylesheet" href="/static/css/theme-overrides.css">'
)


def inject_theme_overrides_link(app_dir: Path) -> int:
    """Append a stylesheet <link> for theme-overrides.css to every HTML
    page under the cloned frontend/. Returns the number of files
    modified.

    Idempotent: a second call returns 0 because every page already has
    the link. Skips any file that already references
    theme-overrides.css so we don't double-add on re-runs.
    """
    frontend_dir = app_dir / "frontend"
    if not frontend_dir.is_dir():
        return 0
    touched = 0
    for html_path in sorted(frontend_dir.glob("*.html")):
        try:
            text = html_path.read_text(encoding="utf-8")
        except OSError:
            continue
        if "theme-overrides.css" in text:
            continue
        new_text = _append_theme_overrides_link(text)
        if new_text != text:
            html_path.write_text(new_text, encoding="utf-8")
            touched += 1
    return touched


def _append_theme_overrides_link(html: str) -> str:
    """Insert the theme-overrides <link> right after the last existing
    stylesheet <link> so the cascade order is preserved
    (theme-overrides wins because it's loaded last).

    Falls back to inserting before ``</head>`` if no stylesheet <link>
    is found. Falls back to a no-op if ``<head>`` itself is missing.
    """
    # Pattern: <link rel="stylesheet" ...> (with any whitespace/attrs in between).
    pattern = re.compile(
        r'<link\b[^>]*rel="stylesheet"[^>]*>',
        re.IGNORECASE,
    )
    matches = list(pattern.finditer(html))
    if matches:
        last = matches[-1]
        insertion_point = last.end()
        # Inject on its own line so it doesn't get tangled with the
        # previous link's attributes in any future re-grep.
        return (
            html[:insertion_point]
            + "\n    "
            + _THEME_OVERRIDES_LINK
            + html[insertion_point:]
        )
    # No stylesheet <link> at all -- try to inject before </head>.
    head_close = html.lower().rfind("</head>")
    if head_close < 0:
        return html
    return (
        html[:head_close]
        + "    "
        + _THEME_OVERRIDES_LINK
        + "\n  "
        + html[head_close:]
    )


def render_backend_dockerfile() -> str:
    return """# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \\
    PYTHONUNBUFFERED=1 \\
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --create-home --shell /usr/sbin/nologin appuser \\
    && mkdir -p /app/instance /var/www/html/uploads \\
    && sed -i 's/\\r$//' /app/docker-entrypoint.sh \\
    && chmod +x /app/docker-entrypoint.sh

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \\
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:5000/api/health', timeout=2).status == 200 else 1)"

ENTRYPOINT ["/bin/sh", "/app/docker-entrypoint.sh"]
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
"""


def render_backend_entrypoint() -> str:
    return """#!/bin/sh
set -eu

mkdir -p /app/instance /var/www/html/uploads
chown -R appuser:appuser /app/instance /var/www/html/uploads

python /app/init_generated_app.py
chown -R appuser:appuser /app/instance /var/www/html/uploads

if [ "$(id -u)" = "0" ]; then
  exec su appuser -s /bin/sh -c "$*"
fi

exec "$@"
"""


def render_backend_init_script() -> str:
    return '''"""Initialize the generated app database before gunicorn starts."""

from app import app, db, init_sample_data


def main() -> None:
    with app.app_context():
        db.create_all()
        init_sample_data()


if __name__ == "__main__":
    main()
'''


def write_backend_runtime_files(app_dir: Path) -> None:
    backend_dir = app_dir / "backend"
    ensure_within_directory(backend_dir, app_dir)
    backend_dir.mkdir(parents=True, exist_ok=True)
    (backend_dir / "Dockerfile").write_text(render_backend_dockerfile(), encoding="utf-8")
    (backend_dir / "docker-entrypoint.sh").write_text(render_backend_entrypoint(), encoding="utf-8")
    (backend_dir / "init_generated_app.py").write_text(render_backend_init_script(), encoding="utf-8")


def read_host_port(app_dir: Path, default: int = 18080) -> int:
    compose_file = app_dir / "docker-compose.yml"
    if not compose_file.is_file():
        return default
    content = compose_file.read_text(encoding="utf-8")
    match = re.search(r'["\']?(\d{4,5}):80["\']?', content)
    if not match:
        match = re.search(r"published:\s*[\"']?(\d{4,5})[\"']?", content)
    if not match:
        return default
    port = int(match.group(1))
    return port if 1024 <= port <= 65535 else default


def ensure_self_contained_scaffold(app_dir: Path, slug: str) -> None:
    host_port = read_host_port(app_dir)
    project_name = f"tailored-{slug}"
    ensure_generated_app_config(app_dir, slug)
    write_backend_runtime_files(app_dir)
    (app_dir / "docker-compose.yml").write_text(
        render_compose(slug, host_port, project_name),
        encoding="utf-8",
    )
    (app_dir / "nginx.Dockerfile").write_text(
        render_nginx_dockerfile(),
        encoding="utf-8",
    )
    (app_dir / "smoke-test.py").write_text(
        render_smoke_test(host_port),
        encoding="utf-8",
    )


def ensure_generated_app_config(app_dir: Path, slug: str) -> None:
    config_path = app_dir / "app.config.json"
    if not config_path.is_file():
        return
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return
    if "subfeatures" in config and "enabled_subfeatures" in config:
        return

    catalog = load_catalog()
    selected = config.get("enabled_features") or [
        feature_id
        for feature_id, enabled in (config.get("features") or {}).items()
        if enabled
    ]
    resolved = resolve_features(catalog, selected)
    app_name = config.get("app_name") or slug
    upgraded = build_app_config(app_name, slug, resolved, catalog)
    upgraded["generated_at"] = config.get("generated_at") or upgraded["generated_at"]
    config_path.write_text(json.dumps(upgraded, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def should_skip_zip_file(path: Path) -> bool:
    if any(part in ZIP_EXCLUDED_PARTS for part in path.parts):
        return True
    if path.name in {".DS_Store", "Thumbs.db", "nohup.out"}:
        return True
    return path.suffix.lower() in ZIP_EXCLUDED_SUFFIXES


def create_bundle_zip(slug: str, output_root: Path = GENERATED_APPS_DIR) -> tuple[str, bytes]:
    app_dir = generated_app_dir(slug, output_root)
    root = output_root.resolve()
    if not (app_dir / "backend").is_dir() or not (app_dir / "frontend").is_dir():
        copy_runtime_sources(app_dir)
    ensure_self_contained_scaffold(app_dir, slug)
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(app_dir.rglob("*")):
            if not path.is_file():
                continue
            if should_skip_zip_file(path):
                continue
            ensure_within_directory(path, root)
            arcname = Path(slug) / path.relative_to(app_dir)
            archive.write(path, arcname.as_posix())

    return f"{slug}-docker-bundle.zip", buffer.getvalue()


def load_catalog(path: Path = CATALOG_PATH) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        catalog = json.load(handle)
    enrich_catalog(catalog)
    validate_catalog(catalog)
    return catalog


def enrich_catalog(catalog: dict) -> None:
    for feature in catalog.get("features", []):
        if "subfeatures" not in feature:
            feature["subfeatures"] = DEFAULT_SUBFEATURES.get(feature.get("id"), [])


def feature_map(catalog: dict) -> dict[str, dict]:
    return {feature["id"]: feature for feature in catalog.get("features", [])}


def subfeature_map(catalog: dict) -> dict[str, tuple[str, dict]]:
    subfeatures: dict[str, tuple[str, dict]] = {}
    for feature in catalog.get("features", []):
        for subfeature in feature.get("subfeatures", []):
            subfeatures[subfeature["id"]] = (feature["id"], subfeature)
    return subfeatures


def validate_catalog(catalog: dict) -> None:
    features = catalog.get("features")
    if not isinstance(features, list) or not features:
        raise FeatureCatalogError("Catalog must contain a non-empty features list.")

    seen: set[str] = set()
    seen_subfeatures: set[str] = set()
    for feature in features:
        feature_id = feature.get("id")
        if not feature_id or not isinstance(feature_id, str):
            raise FeatureCatalogError("Every feature needs a string id.")
        if feature_id in seen:
            raise FeatureCatalogError(f"Duplicate feature id: {feature_id}")
        seen.add(feature_id)
        for subfeature in feature.get("subfeatures", []):
            subfeature_id = subfeature.get("id")
            if not subfeature_id or not isinstance(subfeature_id, str):
                raise FeatureCatalogError(f"Every subfeature under {feature_id} needs a string id.")
            if subfeature_id in seen_subfeatures or subfeature_id in seen:
                raise FeatureCatalogError(f"Duplicate subfeature id: {subfeature_id}")
            if not subfeature_id.startswith(f"{feature_id}."):
                raise FeatureCatalogError(f"Subfeature {subfeature_id} must be namespaced under {feature_id}.")
            seen_subfeatures.add(subfeature_id)

    for feature in features:
        feature_id = feature["id"]
        for dependency in feature.get("depends_on", []):
            if dependency not in seen:
                raise FeatureCatalogError(f"{feature_id} depends on unknown feature {dependency}.")
        for conflict in feature.get("conflicts_with", []):
            if conflict not in seen:
                raise FeatureCatalogError(f"{feature_id} conflicts with unknown feature {conflict}.")
        known_ids = seen | seen_subfeatures
        for subfeature in feature.get("subfeatures", []):
            subfeature_id = subfeature["id"]
            for dependency in subfeature.get("depends_on", []):
                if dependency not in known_ids:
                    raise FeatureCatalogError(f"{subfeature_id} depends on unknown item {dependency}.")


def resolve_features(catalog: dict, selected_ids: Iterable[str]) -> dict:
    features_by_id = feature_map(catalog)
    subfeatures_by_id = subfeature_map(catalog)
    selected = {item_id for item_id in selected_ids if item_id}
    selected_features = selected & set(features_by_id)
    selected_subfeatures = selected & set(subfeatures_by_id)
    unknown = selected - set(features_by_id) - set(subfeatures_by_id)
    if unknown:
        raise FeatureCatalogError(f"Unknown feature(s): {', '.join(sorted(unknown))}")

    enabled = set(selected_features)
    enabled.update(
        feature["id"]
        for feature in features_by_id.values()
        if feature.get("required")
    )
    enabled_subfeatures = set(selected_subfeatures)

    for subfeature_id in list(enabled_subfeatures):
        parent_id, _subfeature = subfeatures_by_id[subfeature_id]
        enabled.add(parent_id)

    changed = True
    while changed:
        changed = False
        for feature_id in list(enabled):
            for dependency in features_by_id[feature_id].get("depends_on", []):
                if dependency not in enabled:
                    enabled.add(dependency)
                    changed = True
            for subfeature in features_by_id[feature_id].get("subfeatures", []):
                if subfeature.get("default_enabled") or subfeature.get("required"):
                    subfeature_id = subfeature["id"]
                    if subfeature_id not in enabled_subfeatures:
                        enabled_subfeatures.add(subfeature_id)
                        changed = True
        for subfeature_id in list(enabled_subfeatures):
            parent_id, subfeature = subfeatures_by_id[subfeature_id]
            if parent_id not in enabled:
                enabled.add(parent_id)
                changed = True
            for dependency in subfeature.get("depends_on", []):
                if dependency in features_by_id and dependency not in enabled:
                    enabled.add(dependency)
                    changed = True
                elif dependency in subfeatures_by_id and dependency not in enabled_subfeatures:
                    enabled_subfeatures.add(dependency)
                    changed = True

    for feature_id in enabled:
        conflicts = set(features_by_id[feature_id].get("conflicts_with", []))
        active_conflicts = conflicts & enabled
        if active_conflicts:
            raise FeatureCatalogError(
                f"{feature_id} conflicts with {', '.join(sorted(active_conflicts))}."
            )

    return {
        "enabled": sorted(enabled),
        "enabled_subfeatures": sorted(enabled_subfeatures),
        "auto_enabled": sorted(enabled - selected_features),
        "auto_enabled_subfeatures": sorted(enabled_subfeatures - selected_subfeatures),
        "selected": sorted(selected_features),
        "selected_subfeatures": sorted(selected_subfeatures),
        "features": [features_by_id[feature_id] for feature_id in sorted(enabled)],
        "subfeatures": [
            subfeatures_by_id[subfeature_id][1]
            for subfeature_id in sorted(enabled_subfeatures)
        ],
    }


_SPEC_H1_PATTERN = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_SPEC_CHECKLIST_PATTERN = re.compile(r"^\s*-\s*\[([ xX])\]\s*(.+?)\s*$", re.MULTILINE)


def _match_spec_feature_label(label: str, valid_ids: set[str], name_to_id: dict[str, str]) -> "str | None":
    cleaned = label.strip().strip("`").strip()
    if cleaned in valid_ids:
        return cleaned
    if cleaned.lower() in name_to_id:
        return name_to_id[cleaned.lower()]
    # Tolerate "id -- trailing description" / "id: trailing description".
    head = re.split(r"\s+--\s+|:|\s-\s", cleaned, maxsplit=1)[0].strip().strip("`")
    if head in valid_ids:
        return head
    if head.lower() in name_to_id:
        return name_to_id[head.lower()]
    return None


def parse_spec_markdown(text: str, catalog: dict) -> tuple[str, list[str]]:
    """Parse a strict-adherence app spec: a '# App Name' heading, optionally
    followed by a feature checklist ('- [x] <id or name>'). Only checked
    items are selected -- unchecked or unmentioned features are excluded
    even if the catalog marks them default_enabled, so the generated app
    matches exactly what the spec says and nothing else.

    A spec with no checklist at all (e.g. a pure design/creative brief with
    no feature section) is treated as feature-agnostic: it resolves to just
    the catalog's required features, not an error -- see
    extract_theme_palette() for how such a spec still shapes the app via
    its visual theme instead of its feature set."""
    heading_match = _SPEC_H1_PATTERN.search(text)
    if not heading_match:
        raise FeatureCatalogError("Spec must start with a '# App Name' heading.")
    app_name = heading_match.group(1).strip()

    features_by_id = feature_map(catalog)
    subfeatures_by_id = subfeature_map(catalog)
    valid_ids = set(features_by_id) | set(subfeatures_by_id)
    name_to_id: dict[str, str] = {
        feature["name"].strip().lower(): feature_id
        for feature_id, feature in features_by_id.items()
    }
    name_to_id.update({
        subfeature["name"].strip().lower(): subfeature_id
        for subfeature_id, (_parent_id, subfeature) in subfeatures_by_id.items()
    })

    selected: list[str] = []
    unmatched: list[str] = []
    checklist_items = _SPEC_CHECKLIST_PATTERN.findall(text)
    for checked_char, label in checklist_items:
        if not checked_char.strip():
            continue
        matched_id = _match_spec_feature_label(label, valid_ids, name_to_id)
        if matched_id is None:
            unmatched.append(label.strip())
        else:
            selected.append(matched_id)

    if unmatched:
        raise FeatureCatalogError(
            "Spec references unknown feature(s): " + ", ".join(sorted(set(unmatched)))
            + ". Use an id or name from /api/catalog."
        )
    if checklist_items and not selected:
        raise FeatureCatalogError(
            "Spec has a checklist but nothing is checked ('- [x] ...'). Check at least one item."
        )

    return app_name, selected


_SPEC_PALETTE_HEADING = re.compile(r"^##\s+palette\s*$", re.MULTILINE | re.IGNORECASE)
_SPEC_SECTION_BOUNDARY = re.compile(r"^##\s+\S", re.MULTILINE)
_SPEC_PALETTE_BULLET = re.compile(r"^\s*-\s+(.+?)\s*$", re.MULTILINE)
_NAMED_COLORS: dict[str, str] = {
    "black": "#141414", "matte black": "#161616", "jet black": "#0a0a0a", "charcoal": "#2b2b2b",
    "white": "#ffffff", "ivory": "#fffff0", "warm ivory": "#f7f1e1", "cream": "#fdf6e3",
    "beige": "#f0e4d0", "tan": "#d2b48c",
    "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0",
    "red": "#c0392b", "crimson": "#a4132f", "deep crimson": "#8b0f26", "maroon": "#7a1f1f",
    "orange": "#e07b1a", "burnt orange": "#b5541a", "amber": "#b8860b", "gold": "#c9a227",
    "yellow": "#d4b106",
    "brown": "#8b4513",
    "green": "#2d5016", "forest green": "#1f3d16", "olive": "#556b2f",
    "blue": "#2b5f8a", "navy": "#1b2a4a", "teal": "#1f6f6f",
    "purple": "#5b3a6e", "violet": "#6a4c93",
    "pink": "#c76b8a",
}
_COLOR_NAME_PATTERN = re.compile(
    "|".join(re.escape(name) for name in sorted(_NAMED_COLORS, key=len, reverse=True)),
    re.IGNORECASE,
)


def _extract_palette_section(text: str) -> "str | None":
    """Return the text under a '## Palette' heading, up to the next '##'
    section or end of document; None if the brief has no such heading.
    Shared by extract_theme_palette (reads it with the local regex table)
    and extract_theme_palette_smart (scopes the LLM to it, when present)."""
    heading_match = _SPEC_PALETTE_HEADING.search(text)
    if not heading_match:
        return None
    section_start = heading_match.end()
    boundary_match = _SPEC_SECTION_BOUNDARY.search(text, section_start)
    return text[section_start: boundary_match.start() if boundary_match else len(text)]


def extract_theme_palette(text: str) -> "list[str] | None":
    """Best-effort: pull hex colors out of a '## Palette' section's bullet
    list by matching common color-name phrases ('burnt orange', 'deep
    crimson', ...). Unlike parse_spec_markdown's feature checklist, this is
    inherently a heuristic reading of prose, not a deterministic parse --
    bullets that don't name a recognizable color are silently skipped.

    Scope, as audited against every file in frontend/*.html (38 pages):
    - Reaches the single canonical "storefront" variable family in
      _THEME_VARIABLE_FAMILIES (~33 of 38 pages use at least one of its
      names, after migrating the 4 pages that previously used incompatible
      variable names onto it).
    - Cannot reach the 5 pages with zero CSS variables at all
      (ProductDetailEdit.html, redirect_to_admin.html, redirect_to_blog.html,
      refund.html, return.html) -- doing so would mean rewriting raw hex
      literals in HTML text, which risks corrupting unrelated content and
      was deliberately rejected.
    - Reads only the '## Palette' section's color names. Typography,
      imagery, layout, linework, composition, texture, and every other
      dimension a design brief might describe are not read from anywhere
      and not applied anywhere -- palette color only, nothing more."""
    section_text = _extract_palette_section(text)
    if section_text is None:
        return None

    colors: list[str] = []
    for (bullet,) in [(m.group(1),) for m in _SPEC_PALETTE_BULLET.finditer(section_text)]:
        cleaned = bullet.replace("\\~", "").replace("~", "")
        match = _COLOR_NAME_PATTERN.search(cleaned)
        if match:
            hex_value = _NAMED_COLORS[match.group(0).lower()]
            if hex_value not in colors:
                colors.append(hex_value)
    return colors or None


def extract_theme_palette_smart(text: str) -> "list[str] | None":
    """Prefer Groq's interpretation of the design brief (handles color
    language the fixed name table below can't, e.g. 'rust', 'terracotta',
    comparative descriptions) when GROQ_API_KEY is configured; fall back to
    extract_theme_palette()'s local regex match otherwise or on any Groq
    failure. Never raises -- llm_theme.extract_theme_palette_llm() already
    swallows every failure mode and returns None.

    When the brief has an explicit '## Palette' section, only that section
    is sent to Groq -- an LLM handed the *entire* brief will happily pull
    colors from unrelated descriptive prose (product imagery, tone-of-voice
    language) instead of the section the author actually labeled as the
    palette, since its prompt has no notion of that heading being special.
    A brief with no such heading still gets the full free-form read, since
    that's the only signal available for a pure-prose brief."""
    from . import llm_theme
    if llm_theme.is_available():
        llm_input = _extract_palette_section(text) or text
        llm_result = llm_theme.extract_theme_palette_llm(llm_input)
        if llm_result:
            return llm_result
    return extract_theme_palette(text)


# frontend/*.html previously had 5 distinct, incompatible CSS
# custom-property families (this session's earlier audit); blogAdmin.html,
# Product_Detail_Page.html, ProductsDetail.html, and policy.html have since
# been migrated onto this one canonical "storefront" set of names (values
# preserved exactly -- same-name-different-value tokens are normal design-
# system practice, and the point was giving the theming system one
# consistent target, not forcing identical defaults everywhere). 5 pages
# with zero CSS variables at all remain out of reach either way (see
# extract_theme_palette's docstring). Unused variable names are inert on
# pages that don't reference them (CSS spec guarantee), so this table only
# needing one entry now is a simplification, not a behavior change.
# Keyed by template name (see DEFAULT_TEMPLATE/template_dir above), but still
# a hardcoded Python constant rather than per-template data on disk -- fine
# while "storefront" is the only template, since there's nothing to switch on yet.
# When a 2nd template is added, this should move to
# templates/<name>/theme_families.json and be loaded via template_dir(),
# same as feature_catalog.json already is.
_THEME_VARIABLE_FAMILIES: dict[str, dict[str, list[str]]] = {
    "storefront": {
        "dark": ["--brand-dark", "--brand-dark-alt"],
        "light": ["--brand-tint", "--white"],
        "accent_primary": ["--brand-accent-1"],
        "accent_secondary": ["--brand-accent-2"],
        "accent_tertiary": ["--brand-accent-3", "--brand-accent-4", "--brand-accent-5"],
    },
}

# Functional/state colors must never be repainted by an unrelated aesthetic
# brief -- a themed app where red no longer means "error" is a real UX
# regression, not a style choice. Enforced as a hard filter (defense in
# depth), not just by omission from the table above, so a future family
# added to _THEME_VARIABLE_FAMILIES can't silently reintroduce the risk.
_STATE_COLOR_DENYLIST = ("danger", "success", "warning", "info", "error")


def _is_denylisted_var(var_name: str) -> bool:
    lowered = var_name.lower()
    return any(term in lowered for term in _STATE_COLOR_DENYLIST)


def _relative_luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _midpoint_hex(hex_a: str, hex_b: str) -> str:
    ra, ga, ba = (int(hex_a[i:i + 2], 16) for i in (1, 3, 5))
    rb, gb, bb = (int(hex_b[i:i + 2], 16) for i in (1, 3, 5))
    return f"#{(ra + rb) // 2:02x}{(ga + gb) // 2:02x}{(ba + bb) // 2:02x}"


def _blend_toward(hex_color: str, target_hex: str, ratio: float) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    tr, tg, tb = (int(target_hex[i:i + 2], 16) for i in (1, 3, 5))
    nr = round(r + (tr - r) * ratio)
    ng = round(g + (tg - g) * ratio)
    nb = round(b + (tb - b) * ratio)
    return f"#{nr:02x}{ng:02x}{nb:02x}"


def _accent_shade_sequence(accents: list[str], count: int) -> list[str]:
    """Produce exactly `count` colors for `count` distinct CSS variable
    slots (e.g. --forest-light/--mountain-blue/--brown -- three separate
    tokens a template can render as a gradient, so them collapsing to one
    flat color is a visible regression, not a cosmetic detail).

    First pass through `count` slots cycles the extracted accents as-is.
    Once those are exhausted, each further pass nudges lightness up/down
    (toward white on odd passes, black on even ones, growing each lap) so a
    repeated slot is always visually distinct from its source color instead
    of a byte-identical duplicate -- this holds even with a single extracted
    accent, where naive cycling would otherwise repeat the same hex for
    every slot."""
    result: list[str] = []
    for i in range(count):
        base = accents[i % len(accents)]
        lap = i // len(accents)
        if lap == 0:
            result.append(base)
        elif lap % 2 == 1:
            result.append(_blend_toward(base, "#ffffff", 0.18 * ((lap + 1) // 2)))
        else:
            result.append(_blend_toward(base, "#000000", 0.18 * (lap // 2)))
    return result


def build_theme_overrides(colors: list[str]) -> dict[str, str]:
    """Map extracted colors onto every known family's CSS custom properties
    (see _THEME_VARIABLE_FAMILIES): darkest -> each family's dark tokens,
    lightest -> light tokens, remaining accents assigned one-per-variable
    (see _accent_shade_sequence) across accent_primary/accent_secondary/
    accent_tertiary's combined variable list. Never emits a denylisted
    state-color variable, regardless of family."""
    ordered = sorted(colors, key=_relative_luminance)
    darkest, lightest = ordered[0], ordered[-1]
    # With exactly 2 colors, ordered[1:-1] is empty -- falling back to
    # ordered[:1] would make the accent identical to the dark tokens
    # (indistinguishable in the rendered theme). A midpoint blend gives a
    # genuinely distinct accent instead; with only 1 color, the midpoint of
    # a color with itself is itself, so this degrades gracefully to the
    # same (unavoidable) result as before in that case.
    accents = ordered[1:-1] or [_midpoint_hex(darkest, lightest)]
    white_fallback = lightest if _relative_luminance(lightest) > 200 else "#ffffff"

    overrides: dict[str, str] = {}
    for family in _THEME_VARIABLE_FAMILIES.values():
        for var_name in family.get("dark", []):
            overrides[var_name] = darkest
        for var_name in family.get("light", []):
            overrides[var_name] = white_fallback if var_name == "--white" else lightest
        # accent_primary/secondary/tertiary can each hold multiple CSS
        # variables (e.g. accent_tertiary = forest-light/mountain-blue/
        # brown, three separate gradient stops on the actual template) --
        # assigning per *variable* rather than per role is what keeps those
        # from collapsing onto one flat color.
        accent_var_names = [
            var_name
            for role in ("accent_primary", "accent_secondary", "accent_tertiary")
            for var_name in family.get(role, [])
        ]
        shades = _accent_shade_sequence(accents, len(accent_var_names))
        for var_name, color in zip(accent_var_names, shades):
            overrides[var_name] = color

    return {name: value for name, value in overrides.items() if not _is_denylisted_var(name)}


def collect_required_env_vars(resolved_features: dict) -> list[str]:
    env_vars: set[str] = set()
    for feature in resolved_features["features"]:
        env_vars.update(feature.get("env_vars", []))
    for subfeature in resolved_features.get("subfeatures", []):
        env_vars.update(subfeature.get("env_vars", []))
    return sorted(env_vars)


def build_app_config(app_name: str, slug: str, resolved_features: dict, catalog: dict) -> dict:
    enabled = set(resolved_features["enabled"])
    enabled_subfeatures = set(resolved_features.get("enabled_subfeatures", []))
    return {
        "app_name": app_name,
        "app_slug": slug,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_layer": catalog.get("layer", "A"),
        "catalog_version": catalog.get("catalog_version"),
        "features": {
            feature["id"]: feature["id"] in enabled
            for feature in catalog.get("features", [])
        },
        "subfeatures": {
            subfeature["id"]: subfeature["id"] in enabled_subfeatures
            for feature in catalog.get("features", [])
            for subfeature in feature.get("subfeatures", [])
        },
        "enabled_features": resolved_features["enabled"],
        "enabled_subfeatures": resolved_features.get("enabled_subfeatures", []),
        "required_env_vars": collect_required_env_vars(resolved_features),
        "notes": [
            "Layer A remains the golden source.",
            "This bundle isolates env, database, uploads, network, and container project name.",
            "Feature flags are generated now; runtime enforcement is the next gated milestone."
        ]
    }


def render_env(app_name: str, slug: str) -> str:
    secret_key = secrets.token_urlsafe(48)
    return "\n".join(
        [
            f"APP_NAME={app_name}",
            f"APP_SLUG={slug}",
            "FLASK_ENV=production",
            f"SECRET_KEY={secret_key}",
            "DATABASE_URL=sqlite:///tailored_app.db",
            "APP_FACTORY_FEATURE_CONFIG=/app/app.config.json",
            "",
            "# Optional integrations stay blank until the selected feature needs them.",
            "PHONEPE_ENV=",
            "PHONEPE_CLIENT_ID=",
            "PHONEPE_CLIENT_SECRET=",
            "PHONEPE_CLIENT_VERSION=",
            "PHONEPE_WEBHOOK_USER=storefrontadmin",
            "PHONEPE_WEBHOOK_PASSWORD=",
            "EMAIL_SENDER=",
            "EMAIL_RECIPIENT=",
            "SMTP_SERVER=smtp.gmail.com",
            "SMTP_PORT=587",
            "SMTP_USERNAME=",
            "SMTP_PASSWORD=",
            "GOOGLE_CLIENT_ID=",
            "GOOGLE_CLIENT_SECRET=",
            "SEO_TOOLKIT_ENABLED=false",
            "",
        ]
    )


def render_nginx_conf() -> str:
    return """server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index landingPage.html index.html;

    client_max_body_size 20M;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://app:5000/api/;
        proxy_redirect off;
    }

    location /uploads/ {
        alias /usr/share/nginx/html/uploads/;
        access_log off;
        expires 30d;
        add_header Cache-Control "public";
    }

    location /static/ {
        alias /usr/share/nginx/html/static/;
        access_log off;
        expires 30d;
        add_header Cache-Control "public";
    }

    location /app.config.json {
        add_header Cache-Control "no-store";
        try_files /app.config.json =404;
    }

    location / {
        try_files $uri $uri/ /landingPage.html;
    }
}
"""


def render_nginx_dockerfile() -> str:
    return """# syntax=docker/dockerfile:1
FROM nginx:1.27-alpine

COPY frontend/ /usr/share/nginx/html/
COPY app.config.json /usr/share/nginx/html/app.config.json
COPY nginx.conf /etc/nginx/conf.d/default.conf

# uploads/ is runtime-written data shared from the backend container.
"""


def compose_path(from_dir: Path, target: Path) -> str:
    relative = os.path.relpath(target.resolve(), from_dir.resolve())
    return relative.replace("\\", "/")


def render_compose(
    slug: str,
    host_port: int,
    project_name: str,
) -> str:
    return f"""name: {project_name}
services:
  app:
    build:
      context: ./backend
    env_file:
      - ./.env
    volumes:
      - db_data:/app/instance
      - uploads_data:/var/www/html/uploads
      - ./app.config.json:/app/app.config.json:ro
    expose:
      - "5000"
    restart: unless-stopped

  nginx:
    build:
      context: .
      dockerfile: nginx.Dockerfile
    ports:
      - "{host_port}:80"
    volumes:
      - uploads_data:/usr/share/nginx/html/uploads:ro
    depends_on:
      app:
        condition: service_healthy
    restart: unless-stopped

volumes:
  db_data:
    name: {slug}_db_data
  uploads_data:
    name: {slug}_uploads_data
"""


def render_feature_summary(resolved_features: dict) -> str:
    lines = ["Enabled features", "================", ""]
    for feature in resolved_features["features"]:
        lines.append(f"- {feature['id']}: {feature['name']} ({feature['risk_level']})")
    lines.append("")
    if resolved_features.get("enabled_subfeatures"):
        lines.append("Enabled subfeatures")
        lines.append("===================")
        for subfeature_id in resolved_features["enabled_subfeatures"]:
            lines.append(f"- {subfeature_id}")
        lines.append("")
    if resolved_features["auto_enabled"]:
        lines.append("Auto-enabled dependencies/defaults")
        lines.append("===============================")
        for feature_id in resolved_features["auto_enabled"]:
            lines.append(f"- {feature_id}")
        lines.append("")
    if resolved_features.get("auto_enabled_subfeatures"):
        lines.append("Auto-enabled subfeatures")
        lines.append("========================")
        for subfeature_id in resolved_features["auto_enabled_subfeatures"]:
            lines.append(f"- {subfeature_id}")
        lines.append("")
    return "\n".join(lines)


def render_bundle_readme(app_name: str, slug: str, host_port: int) -> str:
    return f"""# {app_name}

Generated tailored Layer A app bundle.

## Run

```bash
docker compose up --build -d
```

Open:

```text
http://localhost:{host_port}
```

## Stop

```bash
docker compose down
```

## Smoke Test

```bash
python smoke-test.py
```

## Safety

- This bundle uses its own Docker project name.
- Database state lives in the `{slug}_db_data` Docker volume.
- Uploads live in the `{slug}_uploads_data` Docker volume.
- Layer A backend and frontend source are copied into this bundle at generation time.
- The backend image is built from `./backend`.
- The nginx image is built from `./frontend`, `./app.config.json`, and `./nginx.conf`.
- Feature flags are captured in `app.config.json`; runtime enforcement is the next gated milestone.
"""


def render_smoke_test(host_port: int) -> str:
    return f'''"""Smoke-test this generated Docker app."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request


BASE_URL = "http://127.0.0.1:{host_port}"
CHECKS = [
    ("/", 200),
    ("/api/health", 200),
    ("/api/products", 200),
    ("/api/categories", 200),
    ("/app.config.json", 200),
]


def fetch(path: str) -> int:
    with urllib.request.urlopen(f"{{BASE_URL}}{{path}}", timeout=10) as response:
        return response.status


def wait_for_health() -> None:
    deadline = time.time() + 90
    last_error = None
    while time.time() < deadline:
        try:
            if fetch("/api/health") == 200:
                return
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
        time.sleep(2)
    raise RuntimeError(f"Health check did not pass: {{last_error}}")


def main() -> int:
    subprocess.run(["docker", "compose", "config"], check=True)
    subprocess.run(["docker", "compose", "up", "--build", "-d"], check=True)
    try:
        wait_for_health()
        results = []
        for path, expected in CHECKS:
            status = fetch(path)
            results.append({{"path": path, "status": status, "expected": expected}})
            if status != expected:
                print(json.dumps(results, indent=2))
                return 1
        print(json.dumps(results, indent=2))
        return 0
    finally:
        subprocess.run(["docker", "compose", "down", "-v"], check=False)


if __name__ == "__main__":
    sys.exit(main())
'''


def render_workspace_readme(app_name: str, slug: str) -> str:
    return f"""# {app_name}

Generated tailored Layer A app bundle, served live by the Super Admin
factory at http://127.0.0.1:5055/{slug}/ -- no Docker involved.

## Run standalone (optional)

```bash
cd backend
python run.py
```

## Safety

- Layer A backend and frontend source are copied into this bundle at
  generation time; the golden source under the repo's own `backend/` and
  `frontend/` is never modified.
- This app's SQLite database and uploads live under this bundle's own
  `instance/` and `uploads/` directories -- isolated from every other
  generated app and from Layer A itself.
- Feature flags are captured in `app.config.json`; runtime enforcement is
  the next gated milestone.
"""


def create_app(
    app_name: str,
    selected_features: Iterable[str],
    styles_md_path,
    output_root: Path = GENERATED_APPS_DIR,
    overwrite: bool = True,
    template_name: str = DEFAULT_TEMPLATE,
) -> dict:
    """Phase B unified entry point.

    Per the locked spec, ``generate`` is now strictly **feature
    checklist + styles.md together**. Either missing raises
    ``MissingGenerationInput`` -- a subclass of ``FeatureCatalogError``
    so existing UI error handlers keep working unchanged.

    Both inputs are required because:
    - The feature checklist decides *what* the bundle contains
      (which routes, which blueprints, which DB models).
    - styles.md decides *how it looks* (palette + tone, via
      ``extract_theme_palette_smart`` -> ``build_theme_overrides``).

    Order of operations (also per the locked spec): features first
    -> workspace copy -> theme write. Theme is computed against the
    in-place templates after the workspace exists, so a styles.md
    failure leaves you with a workspace you can inspect, not a
    half-built runnable app.

    This delegates to the existing ``create_app_workspace``;
    theme injection happens *after* the workspace exists, then a
    ``STYLES.md`` snapshot is dropped alongside ``FEATURES.md`` in the
    bundle so the generated app's README can reference both inputs.
    """
    # --- input validation ----------------------------------------------
    selected_features = list(selected_features or [])
    if not selected_features:
        raise MissingGenerationInput(
            "Feature checklist is required to generate an app. "
            "Pick at least one feature in the factory UI."
        )

    if styles_md_path is None:
        raise MissingGenerationInput(
            "styles.md is required to generate an app. "
            "Upload a Markdown design brief along with the feature checklist."
        )
    styles_path = Path(styles_md_path)
    if not styles_path.exists() or not styles_path.is_file():
        raise MissingGenerationInput(
            f"styles.md not found at {styles_path}. Upload a Markdown "
            f"design brief along with the feature checklist."
        )
    styles_text = styles_path.read_text(encoding="utf-8").strip()
    if not styles_text:
        raise MissingGenerationInput(
            f"styles.md at {styles_path} is empty. Provide at least a "
            f"few lines (e.g. ## Palette) so the factory can extract a theme."
        )

    # --- build the workspace first (features) --------------------------
    workspace = create_app_workspace(
        app_name=app_name,
        selected_features=selected_features,
        output_root=output_root,
        overwrite=overwrite,
        template_name=template_name,
    )
    workspace["styles_md_path"] = str(styles_path)

    # --- then theme it (styles.md) -------------------------------------
    palette = extract_theme_palette_smart(styles_text)
    workspace["palette"] = palette
    if palette:
        overrides = build_theme_overrides(palette)
        # The bundle's ``app.py`` has ``static_folder=None`` and serves
        # ``/static/...`` from ``frontend/static/`` via a custom route
        # (see ``serve_static_files`` in templates/storefront/backend/app.py).
        # Every HTML page in the cloned ``frontend/`` already requests
        # ``/static/css/integration-styles.css`` via a relative <link>.
        # The theme overrides have to land at the same prefix --
        # ``frontend/static/css/theme-overrides.css`` -- so the bundle's
        # Flask app serves it from /static/css/theme-overrides.css.
        # Writing anywhere else (the bundle root, backend/static/, etc.)
        # is inert and the styles.md palette never reaches the UI.
        theme_css_path = (
            Path(workspace["path"]) / "frontend" / "static" / "css" / "theme-overrides.css"
        )
        try:
            theme_css_path.parent.mkdir(parents=True, exist_ok=True)
            theme_css_path.write_text(
                ":root {\n" + "\n".join(f"  {k}: {v};" for k, v in overrides.items()) + "\n}\n",
                encoding="utf-8",
            )
            workspace["theme_overrides_path"] = str(theme_css_path)
        except OSError as exc:
            workspace["theme_error"] = f"theme write failed: {exc}"
        # Phase H: every HTML page needs to actually <link> to the
        # theme-overrides.css we just wrote, otherwise it's an inert
        # file on disk. Walk the cloned frontend/ and append the
        # stylesheet link after the last existing one so the cascade
        # order makes our overrides win.
        try:
            touched = inject_theme_overrides_link(Path(workspace["path"]))
            workspace["theme_html_files_touched"] = touched
        except OSError as exc:
            workspace["theme_html_inject_error"] = f"html link inject failed: {exc}"

    # Snapshot the source styles.md into the bundle so operators can see
    # what the bundle was generated from, alongside the resolved palette.
    styles_snapshot = Path(workspace["path"]) / "STYLES.md"
    try:
        styles_snapshot.write_text(styles_path.read_text(encoding="utf-8"), encoding="utf-8")
    except OSError as exc:
        workspace["styles_snapshot_error"] = f"snapshot write failed: {exc}"

    return workspace


def create_app_workspace(
    app_name: str,
    selected_features: Iterable[str],
    output_root: Path = GENERATED_APPS_DIR,
    overwrite: bool = True,
    template_name: str = DEFAULT_TEMPLATE,
) -> dict:
    """Write a tailored app bundle meant to run as a plain subprocess
    (superapp.process_manager) and be reverse-proxied under /<slug>/ --
    no Dockerfile/compose/nginx artifacts, unlike create_app_bundle().

    template_name selects which templates/<name>/ this app is cloned from;
    defaults to the only template that exists today (storefront)."""
    catalog = load_catalog(template_dir(template_name) / "feature_catalog.json")
    slug = slugify(app_name)
    resolved = resolve_features(catalog, selected_features)
    app_config = build_app_config(app_name, slug, resolved, catalog)

    app_dir = output_root / slug
    if app_dir.exists():
        if not overwrite:
            raise FeatureCatalogError(f"Generated app already exists: {app_dir}")
        root = output_root.resolve()
        ensure_within_directory(app_dir, root)
        try:
            shutil.rmtree(app_dir)
        except PermissionError as exc:
            # A previous factory process (before a restart, e.g.) can leave
            # this app's subprocess running orphaned -- process_manager's
            # in-memory REGISTRY doesn't survive a factory restart, so
            # stop_generated_app(slug) upstream has nothing to stop even
            # though the OS process (and its open SQLite/log handles) is
            # still very much alive. Surface that plainly instead of a raw
            # WinError 32 traceback.
            raise FeatureCatalogError(
                f"Can't regenerate '{slug}': its files are locked by a still-running process "
                "from a previous factory session (likely orphaned by a factory restart). "
                "Stop that process manually, then try again."
            ) from exc

    app_dir.mkdir(parents=True, exist_ok=True)
    copy_runtime_sources(app_dir, template_name)
    strip_phase_a_refusals(app_dir)
    files = {
        "app.config.json": json.dumps(app_config, indent=2, sort_keys=True) + "\n",
        "FEATURES.md": render_feature_summary(resolved),
        "README.md": render_workspace_readme(app_name, slug),
    }
    for relative_path, content in files.items():
        (app_dir / relative_path).write_text(content, encoding="utf-8")

    return {
        "app_name": app_name,
        "slug": slug,
        "path": str(app_dir),
        "enabled_features": resolved["enabled"],
        "auto_enabled": resolved["auto_enabled"],
    }


def create_app_bundle(
    app_name: str,
    selected_features: Iterable[str],
    output_root: Path = GENERATED_APPS_DIR,
    host_port: int = 18080,
    overwrite: bool = False,
    template_name: str = DEFAULT_TEMPLATE,
) -> dict:
    catalog = load_catalog(template_dir(template_name) / "feature_catalog.json")
    slug = slugify(app_name)
    project_name = f"tailored-{slug}"
    resolved = resolve_features(catalog, selected_features)
    app_config = build_app_config(app_name, slug, resolved, catalog)

    app_dir = output_root / slug
    if app_dir.exists():
        if not overwrite:
            raise FeatureCatalogError(f"Generated app already exists: {app_dir}")
        root = output_root.resolve()
        ensure_within_directory(app_dir, root)
        shutil.rmtree(app_dir)

    app_dir.mkdir(parents=True, exist_ok=True)
    copy_runtime_sources(app_dir, template_name)
    strip_phase_a_refusals(app_dir)
    write_backend_runtime_files(app_dir)
    files = {
        "app.config.json": json.dumps(app_config, indent=2, sort_keys=True) + "\n",
        ".env": render_env(app_name, slug),
        "docker-compose.yml": render_compose(slug, host_port, project_name),
        "nginx.Dockerfile": render_nginx_dockerfile(),
        "nginx.conf": render_nginx_conf(),
        "FEATURES.md": render_feature_summary(resolved),
        "README.md": render_bundle_readme(app_name, slug, host_port),
        "smoke-test.py": render_smoke_test(host_port),
    }

    for relative_path, content in files.items():
        (app_dir / relative_path).write_text(content, encoding="utf-8")

    return {
        "app_name": app_name,
        "slug": slug,
        "path": str(app_dir),
        "host_port": host_port,
        "project_name": project_name,
        "enabled_features": resolved["enabled"],
        "auto_enabled": resolved["auto_enabled"],
        "files": sorted(files),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a tailored Layer A app bundle.")
    parser.add_argument("--app-name", required=True)
    parser.add_argument("--features", nargs="*", default=[])
    parser.add_argument("--host-port", type=int, default=18080)
    parser.add_argument("--output-root", type=Path, default=GENERATED_APPS_DIR)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = create_app_bundle(
        app_name=args.app_name,
        selected_features=args.features,
        output_root=args.output_root,
        host_port=args.host_port,
        overwrite=args.overwrite,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
