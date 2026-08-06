"""Phase E: styles.md upload via :5055 UI.

The locked spec called for a file upload (textarea as fallback) that
goes through the unified ``create_app`` entry point. This file pins
the contract that the new ``/apps/generate`` route:

1. Accepts a multipart/form-data POST with ``app_name``, ``features``,
   and a ``styles_md`` file.
2. Rejects when either the feature checklist or the file upload is
   absent -- no half-bundle gets generated.
3. On success, redirects to ``/?created=<slug>`` and ends up with a
   workspace on disk that contains a STYLES.md snapshot.

Note: these tests use Flask's test client (no live server), which is
what every other superapp route test does. A full curl/HTTP test would
boot the server and is out of scope for this lane.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import pytest

# Important: the route module is loaded lazily so the in-process Flask
# app has a chance to bind its configuration. We import via the package
# path used elsewhere in superapp/tests/.


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Bring up the superapp Flask test client with a temp output root.

    The superapp uses ``GENERATED_APPS_DIR`` at module-import time, so
    we patch it before importing the app module to redirect generated
    bundles into tmp_path.
    """
    out = tmp_path / "generated_apps"
    out.mkdir()
    # Patch the constant the factory reads; do this BEFORE importing
    # the superapp so it picks up the patched value.
    monkeypatch.setattr("superapp.app_factory.GENERATED_APPS_DIR", out)
    # Also patch the runtime-config lookup if it resolves through the
    # app's ``app.config``.
    import os
    os.environ["APP_FACTORY_OUTPUT_ROOT"] = str(out)

    # Reset the imports so the monkey-patched constant wins.
    for mod_name in list(sys.modules):
        if mod_name.startswith("superapp"):
            del sys.modules[mod_name]

    from superapp.app import app  # noqa: E402
    app.config["APP_FACTORY_OUTPUT_ROOT"] = str(out)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c, out

    # Cleanup: detach the modules again so the next test gets a fresh app.
    for mod_name in list(sys.modules):
        if mod_name.startswith("superapp"):
            del sys.modules[mod_name]


def _styles_md_bytes(text: str) -> bytes:
    return text.encode("utf-8")


# --- acceptance: success path --------------------------------------------


def test_generate_with_both_checklist_and_styles_creates_workspace(client):
    """Both inputs -> workspace on disk (the post-launch health-check
    is checked separately; here we only assert the bundle got generated.
    """
    test_client, out = client
    styles = (
        b"# Honey Mountain\n\n"
        b"## Palette\n\n"
        b"- matte black (~70%)\n"
        b"- warm ivory paper\n"
        b"- burnt orange accents\n"
        b"- deep crimson seals\n"
    )
    data = {
        "app_name": "Honey Mountain UI",
        "features": ["core_storefront"],
        "styles_md": (io.BytesIO(styles), "styles.md"),
    }
    resp = test_client.post(
        "/apps/generate",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303), (
        f"Expected a redirect after generate; got {resp.status_code}: {resp.data!r}"
    )

    # Phase E note: in the test env we don't actually run
    # ``launch_generated_app`` -- that requires a daemon subprocess.
    # Either outcome is acceptable for this test as long as the
    # *bundle* landed on disk.
    children = list(out.iterdir())
    bundle = next((c for c in children if c.is_dir()), None)
    assert bundle is not None, (
        f"Expected a generated bundle directory under {out}; got {children}"
    )


def test_generate_writes_styles_md_snapshot(client):
    """The bundle carries a STYLES.md source-of-truth snapshot."""
    test_client, out = client
    styles = b"## Palette\n\n- black\n- white\n"
    data = {
        "app_name": "Snapshot Test",
        "features": ["core_storefront"],
        "styles_md": (io.BytesIO(styles), "styles.md"),
    }
    resp = test_client.post(
        "/apps/generate",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303), resp.data
    # Locate the generated bundle in the temp out dir. We don't read the
    # slug from the redirect since the launch-health-error variant
    # doesn't carry a ``created=`` parameter.
    children = list(out.iterdir())
    bundle = next((c for c in children if c.is_dir()), None)
    assert bundle is not None, f"No bundle in {out}"
    assert (bundle / "STYLES.md").is_file(), (
        f"STYLES.md snapshot missing from {bundle}"
    )


# --- rejection: features missing ----------------------------------------


def test_generate_rejects_when_no_features_checked(client):
    """No feature checklist -> redirect with error, no workspace."""
    test_client, out = client
    data = {
        "app_name": "No Features",
        "styles_md": (io.BytesIO(b"## Palette\n\n- black\n"), "styles.md"),
    }
    resp = test_client.post(
        "/apps/generate",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    location = resp.headers.get("Location", "")
    assert "error=" in location, (
        "Expected an error= query string when features are missing"
    )
    assert not any(out.iterdir()), (
        f"No workspace should be written when features missing; got: {list(out.iterdir())}"
    )


# --- rejection: styles.md missing ----------------------------------------


def test_generate_rejects_when_no_styles_md_upload(client):
    """Missing upload -> redirect with error."""
    test_client, _ = client
    data = {"app_name": "No Styles", "features": ["core_storefront"]}
    resp = test_client.post(
        "/apps/generate",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    location = resp.headers.get("Location", "")
    assert "error=" in location


def test_generate_rejects_when_styles_md_is_empty(client):
    """Empty styles.md -> redirect with error."""
    test_client, _ = client
    data = {
        "app_name": "Empty Styles",
        "features": ["core_storefront"],
        "styles_md": (io.BytesIO(b""), "styles.md"),
    }
    resp = test_client.post(
        "/apps/generate",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    location = resp.headers.get("Location", "")
    assert "error=" in location


def test_generate_rejects_when_app_name_missing(client):
    """Empty app_name -> redirect with an error parameter."""
    test_client, _ = client
    data = {
        "app_name": "   ",
        "features": ["core_storefront"],
        "styles_md": (io.BytesIO(b"## Palette\n\n- black\n"), "styles.md"),
    }
    resp = test_client.post(
        "/apps/generate",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    location = resp.headers.get("Location", "")
    assert "error=" in location
    # URLSearch form-encoded ' ' shows up as '+'.
    decoded = location.lower().replace("+", " ")
    assert "app name" in decoded


# --- legacy route alias --------------------------------------------------


def test_from_markdown_alias_redirects_with_error(client):
    """The old single-input endpoint redirects to index with a deprecation message."""
    test_client, _ = client
    data = {"app_name": "Legacy Test", "spec": (io.BytesIO(b"# x\n"), "spec.md")}
    resp = test_client.post(
        "/apps/from-markdown",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert resp.status_code == 308, (
        f"Legacy alias should redirect with 308; got {resp.status_code}"
    )
    location = resp.headers.get("Location", "")
    assert "error=" in location
    assert "generate" in location.lower()  # points at the new canonical path
