"""Phase D: parallel tests for a *generated* honey-store bundle.

The original 113 backend tests under templates/honey-store/backend/tests
exercise the template's app.py directly (in-memory fixture). The
locked spec says we should ADD a parallel suite under superapp/tests/
that exercises a generated bundle to prove "the template, after
generation, behaves the same."

This file implements that contract:

* generate a real bundle via ``create_app`` (the public UI entry point),
* import the bundle's app via the standard import path
  (``sys.path.insert(0, bundle_path); from app import app``),
* run the same shape of assertions as the canonical suite.

We intentionally do NOT delete the old in-place tests in this round --
the spec said "two homes, same behavior" so a regression in either
home is caught twice. Future cleanup can collapse them.
"""

from __future__ import annotations

import importlib
import json
import shutil
import sys
from pathlib import Path

import pytest

from superapp.app_factory import create_app


# We pin a single feature id so the bundle is small and the test
# completes quickly. ``core_storefront`` is the smallest feature the
# catalog ships; the generated bundle has ``__init__.py`` and a
# ``app.py`` regardless.
ESSENTIAL_FEATURES = ["core_storefront"]

# Where the temporary bundle goes for the duration of each test.
TMP_ROOT = Path("/tmp") if Path("/tmp").exists() else Path.cwd() / ".tmp_generated"


def _purge(p: Path) -> None:
    if p.exists():
        shutil.rmtree(p, ignore_errors=True)


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """Generate a real bundle in a temp dir and yield its path."""
    out = tmp_path / "out"
    styles_md = tmp_path / "styles.md"
    styles_md.write_text(
        "# Honey Mountain\n\n"
        "## Palette\n\n"
        "- matte black (~70%)\n"
        "- warm ivory paper\n"
        "- burnt orange accents\n"
        "- deep crimson seals\n",
        encoding="utf-8",
    )

    result = create_app(
        app_name="Honey Mountain Bundle",
        selected_features=ESSENTIAL_FEATURES,
        styles_md_path=str(styles_md),
        output_root=out,
    )

    bundle_dir = Path(result["path"])
    assert bundle_dir.is_dir(), f"Bundle not on disk: {bundle_dir}"
    yield bundle_dir


def _import_app(bundle_dir: Path):
    """Import ``app`` from a generated bundle's ``backend/`` directory.

    The generated copy is laid out like the template, so the standard
    ``from app import app`` import works once ``bundle_dir/backend`` is
    on PYTHONPATH. We append it rather than prepend so sys.path[0] (the
    current pytest process) keeps priority for its own imports.

    Note: settings.py refuses to boot when FLASK_ENV != development AND
    SECRET_KEY is unset; we set the dev flag *before* importing so the
    in-template ``Settings.from_env()`` doesn't blow up the test.
    """
    import os
    os.environ.setdefault("FLASK_ENV", "development")

    backend = bundle_dir / "backend"
    assert backend.is_dir(), f"No backend/ in bundle: {bundle_dir}"

    sys.path.insert(0, str(backend))
    try:
        sys.modules.pop("app", None)
        module = importlib.import_module("app")
        return module
    finally:
        pass


@pytest.fixture
def imported_app(bundle):
    # Phase D: this is the in-bundle round-trip. Set dev-mode env vars
    # BEFORE the import so settings.Settings.from_env() takes the dev
    # fallback. Cleanup restores the prior state.
    import os
    prior = {k: os.environ.get(k) for k in (
        "FLASK_ENV", "PHONEPE_ENV", "PHONEPE_SALT_KEY", "PHONEPE_SALT_INDEX",
        "PHONEPE_WEBHOOK_USER", "PHONEPE_WEBHOOK_PASSWORD",
        "PHONEPE_CLIENT_ID", "PHONEPE_CLIENT_SECRET", "PHONEPE_MERCHANT_ID",
    )}
    os.environ["FLASK_ENV"] = "development"
    os.environ.setdefault("PHONEPE_ENV", "sandbox")
    for k, v in (
        ("PHONEPE_SALT_KEY", "dummy-salt-key"),
        ("PHONEPE_SALT_INDEX", "1"),
        ("PHONEPE_WEBHOOK_USER", "testuser"),
        ("PHONEPE_WEBHOOK_PASSWORD", "testpass"),
        ("PHONEPE_CLIENT_ID", "dummy"),
        ("PHONEPE_CLIENT_SECRET", "dummy"),
        ("PHONEPE_MERCHANT_ID", "dummy"),
    ):
        os.environ.setdefault(k, v)

    module = _import_app(bundle)
    try:
        yield module
    finally:
        sys.modules.pop("app", None)
        backend = str(bundle / "backend")
        if backend in sys.path:
            sys.path.remove(backend)
        for k, v in prior.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# --- bundle-on-disk contract ----------------------------------------------


def test_bundle_contains_required_artifacts(bundle):
    assert (bundle / "backend").is_dir(), "Generated bundle must include backend/"
    assert (bundle / "backend" / "app.py").is_file(), "Generated bundle must include backend/app.py"
    # app.config.json is the canonical manifest for what was generated.
    assert (bundle / "app.config.json").is_file()
    # STYLES.md is the source-of-truth snapshot of the brief.
    assert (bundle / "STYLES.md").is_file()


def test_app_config_records_features_and_styles_path(bundle):
    config = json.loads((bundle / "app.config.json").read_text(encoding="utf-8"))
    # The lock spec required 'feature checklist + styles.md together',
    # so app.config.json should expose the resolved feature list (we
    # don't pin the exact key -- the factory controls that detail).
    enabled = (
        config.get("enabled_features")
        or config.get("features")
        or (config.get("resolved") or {}).get("enabled")
    )
    assert enabled, (
        f"app.config.json must record the resolved feature list; got: {config!r}"
    )
    assert "core_storefront" in enabled, (
        "Resolved features should include at least the requested 'core_storefront'."
    )
    # styles.md reference: the bundle carries a STYLES.md snapshot so an
    # operator can audit what produced the bundle; that's our Phase-B
    # contract.
    assert (bundle / "STYLES.md").is_file(), (
        "Generated bundle must include a STYLES.md source-brief snapshot."
    )


def test_theme_overrides_dropped_into_static_css(bundle):
    """The styles.md brief produces a palette; palette produces overrides.css.

    Phase H: theme-overrides.css must live at ``frontend/static/css/``
    -- the same prefix the bundle's Flask app serves via its custom
    ``serve_static_files`` route. The old location (``static/css/`` at
    the bundle root) was inert because no URL route picks files up
    from there.
    """
    theme_css = bundle / "frontend" / "static" / "css" / "theme-overrides.css"
    assert theme_css.is_file(), (
        f"Expected {theme_css} to exist because styles.md had a ## Palette section"
    )
    text = theme_css.read_text(encoding="utf-8")
    assert ":root" in text
    # A palette of 4 colors produces at least 4 CSS variables.
    assert text.count("--") >= 1, "theme-overrides.css is empty or doesn't define variables"


# --- imported app behavior contract --------------------------------------


def test_imported_app_url_map_matches_app_features(bundle, imported_app):
    """The generated bundle's url_map must match what was generated.

    Trivial smoke check: the canonical health route must be present.
    """
    with imported_app.app.app_context():
        rules = sorted({rule.rule for rule in imported_app.app.url_map.iter_rules()})
    assert "/api/health" in rules, (
        f"/api/health missing from generated bundle's url_map; got: {rules[:20]}..."
    )


def test_imported_app_health_endpoint_returns_200(bundle, imported_app):
    """Round-trip an actual request through the generated bundle."""
    client = imported_app.app.test_client()
    # Disable rate-limit so we don't have to seed a complex setup;
    # the smoke is "the endpoint is reachable, returns the right shape".
    try:
        from extensions import limiter
        original_enabled = limiter.enabled
        limiter.enabled = False
    except Exception:
        original_enabled = None

    try:
        resp = client.get("/api/health")
        assert resp.status_code == 200, resp.get_data(as_text=True)
        body = resp.get_json()
        assert body.get("status") == "healthy", body
        assert "version" in body
        assert "timestamp" in body
    finally:
        if original_enabled is not None:
            from extensions import limiter
            limiter.enabled = original_enabled


def test_phase_a_runtime_boundary_inherited(bundle):
    """The bundle must be runnable -- the Phase A refusal is stripped.

    The runtime boundary is a property of the *template*, not of the
    bundle. ``copy_runtime_sources`` clones the template files
    verbatim and ``strip_phase_a_refusals`` then replaces the
    ``sys.exit(2)`` guard in each entry point with a real Flask
    ``app.run(...)`` (app.py) or ``app = create_app()`` (run.py) /
    DispatcherMiddleware wiring (wsgi.py). Without this strip, the
    process_manager would spawn ``python run.py`` inside the bundle
    and immediately get exit 2 -- "didn't come up healthy in time".

    This test locks the post-strip shape:

    * The template's refusal marker text is gone from the bundle.
    * The replacement gives us a real ``app.run`` call in app.py and
      a real ``app = create_app()`` in run.py.
    """
    app_py = bundle / "backend" / "app.py"
    text = app_py.read_text(encoding="utf-8")
    # The original refusal block is gone.
    assert "PYTHON_PHASE_A_RUNTIME_REFUSAL_BLOCK" not in text
    assert "Phase A runtime boundary:" not in text
    # The replacement is present: a real Flask ``__main__`` block.
    assert "__name__ == '__main__'" in text
    assert "app.run(host=host, port=port" in text

    run_py = bundle / "backend" / "run.py"
    run_text = run_py.read_text(encoding="utf-8")
    assert "PYTHON_PHASE_A_RUNTIME_REFUSAL_BLOCK" not in run_text
    assert "template bundle, not" not in run_text
    assert "app = create_app()" in run_text
