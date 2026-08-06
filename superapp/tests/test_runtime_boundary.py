"""Runtime-boundary guard (Phase A).

These tests pin the contract that the honey-store template is *not*
meant to be runnable on its own. The supported entry point is
``python -m superapp.app``; anything that tries to boot the template
directly should fail loudly with a pointer to superapp.

We exercise three of the four rejected paths (``python app.py``,
``python run.py``, ``python wsgi.py``). The fourth
(``gunicorn``) is symmetric and is covered in spirit here.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


# Resolve the template directory once at module load. The path is
# stable across the workspace: superapp/ is a sibling of templates/.
REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_BACKEND = REPO_ROOT / "templates" / "honey-store" / "backend"


# A small Python interpreter helper so this test stays platform-neutral.
def _py() -> list:
    return [sys.executable, "-c"]


def _run_inline(snippet: str, *, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        _py() + [snippet],
        cwd=str(cwd or TEMPLATE_BACKEND),
        capture_output=True,
        text=True,
        timeout=60,
    )


# --- app.py ----------------------------------------------------------------


def test_app_py_refuses_to_run_directly():
    """Running ``python app.py`` exits 2 (EX_USAGE) with a pointer to
    ``python -m superapp.app``.

    We import the module via subprocess (not via ``import app``) so the
    real entry-point codepath actually executes. Budget is 30s -- the
    template bundle's startup work (settings, db init, init_sample_data,
    etc.) runs before the refusal prints, and slow CI runners need
    headroom.
    """
    result = subprocess.run(
        [sys.executable, "app.py"],
        cwd=str(TEMPLATE_BACKEND),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 2, (
        f"app.py should exit 2 (EX_USAGE); got {result.returncode}.\n"
        f"stdout: {result.stdout!r}\nstderr: {result.stderr!r}"
    )
    combined = result.stderr + result.stdout
    assert "python -m superapp.app" in combined, (
        "Refusal message must point users at the superapp.\n"
        f"Got: {combined!r}"
    )
    assert "template" in combined.lower(), (
        "Refusal message must say 'template' so users understand why.\n"
        f"Got: {combined!r}"
    )


# --- run.py ----------------------------------------------------------------


def test_run_py_refuses_to_run_directly():
    result = subprocess.run(
        [sys.executable, "run.py"],
        cwd=str(TEMPLATE_BACKEND),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 2, result.stderr
    assert "superapp" in (result.stderr + result.stdout)


# --- wsgi.py ---------------------------------------------------------------


def test_wsgi_py_refuses_to_run_directly():
    result = subprocess.run(
        [sys.executable, "wsgi.py"],
        cwd=str(TEMPLATE_BACKEND),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 2, result.stderr
    assert "superapp" in (result.stderr + result.stdout)


# --- import path stays open for tests/fixtures ----------------------------


def test_create_app_still_importable_for_tests():
    """The fixture / test path that imports ``app.py`` must keep
    working, otherwise pytest breaks for the entire backend tree.

    Refusing to boot *directly* should not break the
    ``from app import app, db`` patterns every test fixture uses.
    """
    result = _run_inline(
        "import sys; sys.path.insert(0, '.'); "
        "from app import app, db; "
        "print('ok', type(app).__name__)",
        cwd=None,  # not used; _run_inline defaults
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert "ok Flask" in result.stdout, result.stdout


# --- documentation pointer --------------------------------------------------


def test_runtime_md_present_and_referenced():
    """The template's RUNTIME.md must exist so anyone browsing the
    template directory sees the runtime boundary immediately.
    """
    readme = TEMPLATE_BACKEND / "RUNTIME.md"
    assert readme.exists(), f"Missing {readme}"
    text = readme.read_text(encoding="utf-8")
    assert "python -m superapp.app" in text
    assert "template bundle" in text.lower()
