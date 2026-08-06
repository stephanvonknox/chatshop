"""Phase A strip: clones must be runnable, the template must stay refused.

Background: Phase A made ``templates/honey-store/backend/{app,run,wsgi}.py``
refuse direct invocation with ``sys.exit(2)``. ``copy_runtime_sources``
clones those files verbatim into every generated bundle, which means
the bundle's own entry points were also refusing -- so the superapp's
process_manager (which spawns ``python run.py`` inside the bundle)
couldn't ever bring up the bundle. The result was a bundle that
"didn't come up healthy in time" no matter how long you waited.

The fix: ``strip_phase_a_refusals(app_dir)`` is called by
``create_app_workspace`` (and ``create_app_bundle``) right after the
clone. It locates the refusal blocks in each of the three entry
points and replaces them with a no-op, so the bundle becomes a
normal Flask app you can run / gunicorn / etc. The template itself
is never touched.

The tests below pin both sides of the contract:
* the template stays refused (Phase A guarantee)
* the clone becomes runnable (Phase E/F/G can launch it)
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from superapp.app_factory import (
    strip_phase_a_refusals,
)
from superapp.app_factory import (
    template_dir,
)


# ---- template side --------------------------------------------------------


TEMPLATE_BACKEND = template_dir() / "backend"


def test_template_app_py_still_refuses_direct_invocation():
    """Phase A guarantee: running ``python app.py`` from the template
    backend directory still exits with a non-zero status. We only need
    to assert non-zero exit + the refusal marker string on stderr."""
    proc = subprocess.run(
        [sys.executable, "app.py"],
        cwd=str(TEMPLATE_BACKEND),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode != 0, (
        "Template app.py must refuse direct invocation (Phase A)."
    )
    assert "template" in proc.stderr.lower() or "superapp" in proc.stderr.lower(), (
        f"Refusal message must mention template/superapp; got: {proc.stderr!r}"
    )


def test_template_run_py_still_refuses_direct_invocation():
    proc = subprocess.run(
        [sys.executable, "run.py"],
        cwd=str(TEMPLATE_BACKEND),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode != 0
    assert "template" in proc.stderr.lower() or "superapp" in proc.stderr.lower()


# ---- clone side -----------------------------------------------------------


def _make_fake_bundle(tmp_path: Path) -> Path:
    """Mirror just enough of ``copy_runtime_sources`` to exercise
    ``strip_phase_a_refusals`` in isolation, without running the full
    feature catalog."""
    backend = tmp_path / "backend"
    backend.mkdir()
    # Copy the three entry points from the template.
    for relative in ("app.py", "run.py", "wsgi.py"):
        (backend / relative).write_text(
            (TEMPLATE_BACKEND / relative).read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    return tmp_path


def test_strip_app_py_replaces_refusal_with_real_main(tmp_path):
    app_dir = _make_fake_bundle(tmp_path)
    strip_phase_a_refusals(app_dir)
    text = (app_dir / "backend" / "app.py").read_text(encoding="utf-8")
    # The refusal block markers must be gone.
    assert "PYTHON_PHASE_A_RUNTIME_REFUSAL_BLOCK" not in text
    assert "Phase A runtime boundary:" not in text
    assert "sys.exit(2)  # EX_USAGE" not in text
    # The replacement must give us a real ``app.run`` call.
    assert "__name__ == '__main__'" in text
    assert "app.run(host=host" in text


def test_strip_run_py_replaces_refusal_with_app_create(tmp_path):
    app_dir = _make_fake_bundle(tmp_path)
    strip_phase_a_refusals(app_dir)
    text = (app_dir / "backend" / "run.py").read_text(encoding="utf-8")
    assert "PYTHON_PHASE_A_RUNTIME_REFUSAL_BLOCK" not in text
    assert "template bundle, not" not in text
    assert "sys.exit(2)" not in text
    # The replacement preserves ``app = create_app()`` so subsequent
    # logging / server-bootstrap lines still resolve.
    assert "app = create_app()" in text


def test_strip_wsgi_py_replaces_refusal_with_dispatcher(tmp_path):
    app_dir = _make_fake_bundle(tmp_path)
    strip_phase_a_refusals(app_dir)
    text = (app_dir / "backend" / "wsgi.py").read_text(encoding="utf-8")
    assert "PYTHON_PHASE_A_RUNTIME_REFUSAL_BLOCK" not in text
    assert "wsgi.py is a template" not in text
    assert "sys.exit(2)" not in text
    assert "DispatcherMiddleware" in text


def test_strip_is_idempotent(tmp_path):
    """Running strip twice must produce the same result -- no double
    replacement, no growing docstrings."""
    app_dir = _make_fake_bundle(tmp_path)
    strip_phase_a_refusals(app_dir)
    first_pass = (app_dir / "backend" / "app.py").read_text(encoding="utf-8")
    strip_phase_a_refusals(app_dir)
    second_pass = (app_dir / "backend" / "app.py").read_text(encoding="utf-8")
    assert first_pass == second_pass, (
        "strip_phase_a_refusals must be idempotent"
    )


def test_strip_does_not_touch_other_py_files(tmp_path):
    """The strip must only touch the three entry points. Every other
    .py file in the backend should be passed through unchanged."""
    backend = tmp_path / "backend"
    backend.mkdir()
    other = backend / "models.py"
    other.write_text("# untouched\nprint('hello')\n", encoding="utf-8")
    for relative in ("app.py", "run.py", "wsgi.py"):
        (backend / relative).write_text(
            (TEMPLATE_BACKEND / relative).read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    strip_phase_a_refusals(tmp_path)
    assert other.read_text(encoding="utf-8") == "# untouched\nprint('hello')\n"


def test_strip_handles_missing_backend_dir(tmp_path):
    """``strip_phase_a_refusals`` must be safe when the bundle has no
    backend/ at all (e.g. an early-stage bundle that failed halfway)."""
    # No backend/ directory.
    strip_phase_a_refusals(tmp_path)
    # No exception, no files written.
    assert list(tmp_path.iterdir()) == []


def test_strip_marks_template_for_first_clone_only():
    """The marker must be added when stripping a fresh clone. We don't
    mutate the template on disk -- only via the in-memory text during
    strip. Verify by stripping a copy and checking the template file
    itself is unchanged."""
    template_app = TEMPLATE_BACKEND / "app.py"
    before = template_app.read_text(encoding="utf-8")
    try:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            strip_phase_a_refusals(tmp_path)  # first run, no markers yet
            # Strip needs content to mark, so provide it.
            (tmp_path / "backend").mkdir()
            (tmp_path / "backend" / "app.py").write_text(before, encoding="utf-8")
            strip_phase_a_refusals(tmp_path)
        # Template file untouched.
        after = template_app.read_text(encoding="utf-8")
        assert before == after, "Template must not be mutated by strip_phase_a_refusals"
    finally:
        pass
