"""Phase B: the unified create_app() entry point must require BOTH the
feature checklist and styles.md. Either missing is a hard error; a
missing styles.md is treated as ``MissingGenerationInput``.

The original ``create_app_workspace`` and ``create_app_bundle`` keep
working unchanged -- those are internal / CLI helpers and they're
covered by the existing superapp tests. ``create_app`` is the new
public UI-facing entry point and pins the locked spec.
"""

from __future__ import annotations

import pytest

from superapp.app_factory import (
    MissingGenerationInput,
    create_app,
)


# Minimal feature id from the catalog that's guaranteed to exist and
# resolves cleanly under the dependency rules.
ESSENTIAL_FEATURES = ["core_storefront"]


# --- rejection contracts ---------------------------------------------------


def test_create_app_refuses_when_features_missing(tmp_path):
    """No feature checklist -> MissingGenerationInput."""
    styles_md = tmp_path / "styles.md"
    styles_md.write_text("# Cool\n\n## Palette\n\n- black\n- white\n", encoding="utf-8")
    with pytest.raises(MissingGenerationInput) as exc:
        create_app(
            app_name="storefrontnostyles",
            selected_features=[],
            styles_md_path=str(styles_md),
            output_root=tmp_path / "out",
        )
    assert "feature checklist" in str(exc.value).lower()


def test_create_app_refuses_when_styles_md_missing(tmp_path):
    """styles.md omitted -> MissingGenerationInput."""
    out = tmp_path / "out"
    with pytest.raises(MissingGenerationInput) as exc:
        create_app(
            app_name="nofeatures",
            selected_features=ESSENTIAL_FEATURES,
            styles_md_path=None,
            output_root=out,
        )
    assert "styles.md" in str(exc.value).lower()


def test_create_app_refuses_when_styles_md_path_is_unreadable(tmp_path):
    """Styles.md path doesn't exist -> MissingGenerationInput."""
    with pytest.raises(MissingGenerationInput) as exc:
        create_app(
            app_name="badpath",
            selected_features=ESSENTIAL_FEATURES,
            styles_md_path=tmp_path / "nope.md",
            output_root=tmp_path / "out",
        )
    assert "not found" in str(exc.value).lower() or "no such file" in str(exc.value).lower()


def test_create_app_refuses_when_styles_md_is_empty(tmp_path):
    """Empty styles.md -> MissingGenerationInput (no theme possible)."""
    styles_md = tmp_path / "styles.md"
    styles_md.write_text("   \n\n  \n", encoding="utf-8")
    with pytest.raises(MissingGenerationInput) as exc:
        create_app(
            app_name="emptystyles",
            selected_features=ESSENTIAL_FEATURES,
            styles_md_path=str(styles_md),
            output_root=tmp_path / "out",
        )
    assert "empty" in str(exc.value).lower()


# --- happy path ------------------------------------------------------------


def test_create_app_with_both_inputs_writes_workspace_and_theme(tmp_path):
    """Both inputs -> workspace copied + palette extracted + theme overrides written.

    The bundled app ends up at ``<output_root>/<slug>/`` with a
    ``static/css/theme-overrides.css`` (when the palette produced one)
    and a ``STYLES.md`` snapshot alongside the existing ``FEATURES.md``.
    """
    styles_md = tmp_path / "styles.md"
    styles_md.write_text(
        "# Storefront Sample\n\n"
        "## Palette\n\n"
        "- matte black (~70%)\n"
        "- warm ivory paper\n"
        "- burnt orange accents\n"
        "- deep crimson seals\n",
        encoding="utf-8",
    )

    out = tmp_path / "out"
    result = create_app(
        app_name="Storefront Sample",
        selected_features=ESSENTIAL_FEATURES,
        styles_md_path=str(styles_md),
        output_root=out,
    )

    bundle = out / "storefront-sample"
    assert bundle.is_dir(), result
    # styles.md snapshot is in the bundle so the operator can audit
    # the source-of-truth palette later.
    assert (bundle / "STYLES.md").is_file()
    # A palette was extracted; ``theme-overrides.css`` may not exist
    # only if the palette was empty, but for a typical brief it will.
    assert "palette" in result and result["palette"], (
        f"Expected palette to be extracted from styles.md; got: {result!r}"
    )
    if result.get("theme_overrides_path"):
        # Phase H: theme-overrides.css lives at frontend/static/css/ --
        # the same prefix the bundle's Flask app serves via its custom
        # serve_static_files route. Writing under backend/static/ or
        # the bundle root is inert because Flask's /static/ handler
        # reads from frontend/static/ only.
        theme_css = bundle / "frontend" / "static" / "css" / "theme-overrides.css"
        assert theme_css.is_file()
        # The :root block is the documented contract.
        content = theme_css.read_text(encoding="utf-8")
        assert ":root" in content
        # Must contain at least one CSS variable assignment.
        assert "--brand" in content or content.count("--") >= 1


def test_create_app_reports_styles_md_path_in_result(tmp_path):
    """The result dict carries the resolved styles.md path so the UI
    can render a confirmation banner ('Generated from <styles.md>')."""
    styles_md = tmp_path / "styles.md"
    styles_md.write_text(
        "## Palette\n\n- black\n- white\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    result = create_app(
        app_name="audit",
        selected_features=ESSENTIAL_FEATURES,
        styles_md_path=str(styles_md),
        output_root=out,
    )
    assert result["styles_md_path"] == str(styles_md)


# --- type contract ---------------------------------------------------------


def test_missing_generation_input_is_a_feature_catalog_error():
    """MissingGenerationInput subclasses FeatureCatalogError so existing
    UI error handlers (which catch ``FeatureCatalogError``) keep
    working without code changes."""
    from superapp.app_factory import FeatureCatalogError
    assert issubclass(MissingGenerationInput, FeatureCatalogError)
