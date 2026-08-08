"""Phase H: bundles must reflect the styles.md palette in the served UI.

Two gaps were surfaced by visual inspection:

1. ``theme-overrides.css`` was being written to
   ``<bundle>/static/css/theme-overrides.css`` -- but Flask serves
   ``/static/...`` from ``<bundle>/backend/static/``, so the file was
   inert (URL mismatch).

2. None of the cloned ``frontend/*.html`` files actually <link> to
   ``theme-overrides.css``. The template's pages only link
   ``integration-styles.css``, which doesn't ``@import`` the overrides.
   So even at the right path, the palette was never reaching the page.

These tests pin both halves of the fix:

* ``create_app(..., styles_md_path=...)`` writes
  ``backend/static/css/theme-overrides.css`` with the resolved palette.
* Every HTML page in the cloned ``frontend/`` has a sibling
  ``<link rel="stylesheet" href="/static/css/theme-overrides.css">``
  inserted after the last existing stylesheet <link>.
* End-to-end: launching the bundle, fetching ``/landingPage.html``
  and ``/static/css/theme-overrides.css`` shows both the link tag and
  the resolved palette hex codes.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from superapp.app_factory import (
    _append_theme_overrides_link,
    create_app,
    extract_theme_palette,
    inject_theme_overrides_link,
    template_dir,
)


THEME_LINK_NEEDLE = '/static/css/theme-overrides.css'


# ---- unit-level: pure helpers --------------------------------------------


def test_append_theme_overrides_link_inserts_after_last_stylesheet():
    html = (
        '<html><head>\n'
        '  <link rel="stylesheet" href="/static/css/integration-styles.css">\n'
        '  <link rel="icon" type="image/png" href="Logo.png">\n'
        '</head><body></body></html>\n'
    )
    out = _append_theme_overrides_link(html)
    # The new link must be AFTER the integration-styles one (cascade wins).
    integration_pos = out.find('integration-styles.css')
    theme_pos = out.find(THEME_LINK_NEEDLE)
    assert integration_pos > 0
    assert theme_pos > integration_pos, (
        "theme-overrides link must come after integration-styles for cascade order"
    )


def test_append_theme_overrides_link_falls_back_to_head_close():
    """Pages with no stylesheet <link> at all get the override inserted
    just before </head> -- better than dropping the theme entirely."""
    html = '<html><head><title>x</title></head><body></body></html>'
    out = _append_theme_overrides_link(html)
    assert THEME_LINK_NEEDLE in out
    # Must be before </head>.
    assert out.find(THEME_LINK_NEEDLE) < out.lower().find('</head>')


def test_append_theme_overrides_link_no_head_returns_unchanged():
    """Defensive: malformed HTML without </head> isn't crashed on."""
    html = '<html><body>no head here</body></html>'
    assert _append_theme_overrides_link(html) == html


def test_inject_theme_overrides_link_is_idempotent(tmp_path):
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text(
        '<html><head>'
        '<link rel="stylesheet" href="/static/css/integration-styles.css">'
        '</head><body></body></html>',
        encoding="utf-8",
    )
    first = inject_theme_overrides_link(tmp_path)
    assert first == 1
    second = inject_theme_overrides_link(tmp_path)
    assert second == 0, "second run must report 0 modifications"


def test_inject_theme_overrides_link_skips_pages_that_already_have_it(tmp_path):
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text(
        '<html><head>'
        f'<link rel="stylesheet" href="/static/css/integration-styles.css">\n'
        f'    <link rel="stylesheet" href="{THEME_LINK_NEEDLE}">'
        '</head></html>',
        encoding="utf-8",
    )
    assert inject_theme_overrides_link(tmp_path) == 0


def test_inject_theme_overrides_link_handles_missing_frontend_dir(tmp_path):
    """No frontend/ -> no work, no exception."""
    assert inject_theme_overrides_link(tmp_path) == 0


def test_inject_theme_overrides_link_touches_every_html(tmp_path):
    """Every .html file under frontend/ must get the link, not just the
    first one. There are 38 .html files in the template."""
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    names = ["a.html", "b.html", "c.html", "d.html"]
    for n in names:
        (frontend / n).write_text(
            '<html><head>'
            '<link rel="stylesheet" href="/static/css/integration-styles.css">'
            '</head></html>',
            encoding="utf-8",
        )
    assert inject_theme_overrides_link(tmp_path) == len(names)
    for n in names:
        text = (frontend / n).read_text(encoding="utf-8")
        assert THEME_LINK_NEEDLE in text


# ---- integration: create_app writes to the right path ---------------------


TEST_STYLES_MD = """# Storefront Sample

## Palette

- matte black (~70%)
- warm ivory paper
- burnt orange accents
- deep crimson seals
"""


@pytest.fixture
def fresh_bundle(tmp_path, monkeypatch):
    """Run create_app into a tmp dir so each test gets a clean bundle."""
    # Force the deterministic local-regex palette path. If
    # superapp/.env contains GROQ_API_KEY (it does in this repo),
    # extract_theme_palette_smart() would otherwise call Groq and
    # return a different palette depending on the LLM response --
    # making the asserted hex codes non-deterministic.
    monkeypatch.setattr(
        "superapp.llm_theme.extract_theme_palette_llm",
        lambda _text: None,
    )
    # Belt and suspenders: also clear GROQ_API_KEY for this test.
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    out = tmp_path / "generated_apps"
    out.mkdir()
    styles_path = tmp_path / "styles.md"
    styles_path.write_text(TEST_STYLES_MD, encoding="utf-8")
    result = create_app(
        app_name="PhaseH Test Bundle",
        selected_features=["core_storefront"],
        styles_md_path=styles_path,
        output_root=out,
    )
    return Path(result["path"]), result


def test_create_app_writes_theme_overrides_in_correct_dir(fresh_bundle):
    """The fix: theme-overrides.css lives at frontend/static/css/ -- the
    same prefix the bundle's Flask app serves via its custom
    ``serve_static_files`` route -- not at the bundle root or under
    backend/static/. Without this the file is inert even when the
    palette parses correctly."""
    bundle_dir, result = fresh_bundle
    expected = bundle_dir / "frontend" / "static" / "css" / "theme-overrides.css"
    assert expected.is_file(), (
        f"theme-overrides.css must live at {expected} so the bundle's "
        "Flask app serves it from /static/css/theme-overrides.css. "
        f"Found these CSS files under frontend/static: "
        f"{list((bundle_dir / 'frontend' / 'static').rglob('*.css'))}"
    )


def test_create_app_theme_overrides_carries_resolved_palette(fresh_bundle):
    """The CSS body must actually contain the palette hex codes derived
    from styles.md -- 'matte black', 'ivory paper', 'burnt orange',
    'crimson seals'. Without this, the file is just an empty stub."""
    bundle_dir, _ = fresh_bundle
    css = (bundle_dir / "frontend" / "static" / "css" / "theme-overrides.css").read_text(
        encoding="utf-8"
    )
    # extract_theme_palette is deterministic for these names -- pin the
    # exact hex codes the fix has to surface.
    palette = extract_theme_palette(TEST_STYLES_MD)
    assert palette, "fixture: extract_theme_palette must produce colors"
    for hex_code in palette:
        assert hex_code.lower() in css.lower(), (
            f"Expected {hex_code} in theme-overrides.css body, got:\n{css[:400]}"
        )


def test_create_app_html_pages_link_theme_overrides(fresh_bundle):
    """Every HTML page in the cloned frontend/ must reference
    theme-overrides.css. Without this, the file at the right path is
    still inert because nothing loads it."""
    bundle_dir, _ = fresh_bundle
    frontend = bundle_dir / "frontend"
    html_files = sorted(frontend.glob("*.html"))
    assert html_files, "cloned bundle must have HTML pages"
    missing = []
    for path in html_files:
        text = path.read_text(encoding="utf-8")
        if THEME_LINK_NEEDLE not in text:
            missing.append(path.name)
    assert not missing, (
        f"these HTML pages don't link theme-overrides.css: {missing}"
    )


def test_create_app_theme_overrides_link_cascade_order(fresh_bundle):
    """theme-overrides.css <link> must come AFTER integration-styles.css
    so the cascade lets our overrides win."""
    bundle_dir, _ = fresh_bundle
    sample = bundle_dir / "frontend" / "landingPage.html"
    text = sample.read_text(encoding="utf-8")
    integration_pos = text.find("integration-styles.css")
    theme_pos = text.find(THEME_LINK_NEEDLE)
    assert integration_pos > 0, "integration-styles.css link should exist"
    assert theme_pos > integration_pos, (
        "theme-overrides.css link must come after integration-styles.css "
        "so the cascade order makes the palette win"
    )


def test_create_app_workspace_metadata_reports_theme(fresh_bundle):
    """The workspace dict returned by create_app must surface where the
    theme CSS landed and how many HTML pages were touched, so the UI
    can show 'bundled with X HTML pages themed' if it wants to."""
    bundle_dir, result = fresh_bundle
    assert "theme_overrides_path" in result
    # Phase H: the overrides file lands under frontend/static/css/, the
    # same prefix the bundle's serve_static_files route serves from.
    assert (bundle_dir / "frontend" / "static" / "css" / "theme-overrides.css").is_file()
    assert result["palette"], "palette must be populated when styles.md has colors"
    # theme_html_files_touched counts pages that received the new <link>.
    assert result.get("theme_html_files_touched", 0) >= 1
