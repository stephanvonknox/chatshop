from pathlib import Path

from superapp.app_factory import (
    _STATE_COLOR_DENYLIST,
    _THEME_VARIABLE_FAMILIES,
    _is_denylisted_var,
    build_theme_overrides,
    extract_theme_palette,
)

FIXTURE_PATH = Path(__file__).with_name("fixtures") / "ukiyo-e.md"


def test_extract_theme_palette_reads_real_design_brief():
    text = FIXTURE_PATH.read_text(encoding="utf-8")
    colors = extract_theme_palette(text)

    assert colors == ["#161616", "#f7f1e1", "#b5541a", "#8b0f26"]


def test_extract_theme_palette_returns_none_without_palette_section():
    text = "# No Palette Here\n\nJust prose, no ## Palette heading.\n"
    assert extract_theme_palette(text) is None


def test_extract_theme_palette_skips_unrecognized_bullets():
    text = "# Spec\n\n## Palette\n\n- Some indescribable shimmering hue\n- Crimson\n"
    assert extract_theme_palette(text) == ["#a4132f"]


def test_build_theme_overrides_covers_every_known_family():
    colors = ["#161616", "#f7f1e1", "#b5541a", "#8b0f26"]
    overrides = build_theme_overrides(colors)

    for family_name, roles in _THEME_VARIABLE_FAMILIES.items():
        for role, var_names in roles.items():
            for var_name in var_names:
                assert var_name in overrides, f"{family_name}.{role} -- missing {var_name}"


def test_build_theme_overrides_never_emits_denylisted_state_colors():
    palettes = [
        ["#161616", "#f7f1e1", "#b5541a", "#8b0f26"],
        ["#000000"],
        ["#000000", "#ffffff"],
        ["#111111", "#222222", "#333333", "#444444", "#555555", "#666666", "#777777"],
    ]
    for colors in palettes:
        overrides = build_theme_overrides(colors)
        leaked = [name for name in overrides if _is_denylisted_var(name)]
        assert not leaked, f"denylisted var(s) leaked for {colors}: {leaked}"


def test_denylist_catches_every_known_state_variable_name():
    known_state_vars = ["--danger", "--success", "--warning", "--info", "--error", "--success-green"]
    for var_name in known_state_vars:
        assert _is_denylisted_var(var_name), f"{var_name} should be denylisted"


def test_theme_variable_families_never_declare_a_denylisted_variable():
    # Defense in depth: even if this fails, build_theme_overrides' own filter
    # still protects the output -- but the table itself should be clean.
    for family_name, roles in _THEME_VARIABLE_FAMILIES.items():
        for role, var_names in roles.items():
            for var_name in var_names:
                assert not _is_denylisted_var(var_name), (
                    f"{family_name}.{role} declares denylisted var {var_name}"
                )


def test_build_theme_overrides_handles_single_color_palette():
    overrides = build_theme_overrides(["#336699"])
    assert overrides["--brand-dark"] == "#336699"
    assert not any(_is_denylisted_var(name) for name in overrides)


def test_build_theme_overrides_accent_is_distinct_for_two_colors():
    # Regression: ordered[1:-1] is empty for exactly 2 colors, which used to
    # fall back to reusing the darkest color as the accent too, making the
    # "dark" and "accent" tokens indistinguishable in the rendered theme.
    overrides = build_theme_overrides(["#000000", "#ffffff"])
    assert overrides["--brand-accent-1"] not in ("#000000", overrides["--brand-dark"])
    assert overrides["--brand-accent-1"] == "#7f7f7f"  # midpoint of black and white
