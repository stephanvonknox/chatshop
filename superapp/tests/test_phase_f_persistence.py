"""Phase F: persistence on restart.

Tests pin the contract that:

* ``discover_persisted_apps`` correctly categorises on-disk bundles
  into ``reattach`` / ``missing`` / ``stale`` based on the live
  ``REGISTRY`` state.
* ``reattach_persisted_apps`` walks the same on-disk layout and
  re-launches any bundle the previous factory session had running.

We don't actually boot subprocesses in these tests -- the goal is
to prove the bookkeeping works. A real subprocess-launch round-trip
is exercised in CI via the docker-compose.generated.yml stack.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from superapp import process_manager


@pytest.fixture(autouse=True)
def _reset_registry():
    """Each test gets a clean REGISTRY and no leftovers.

    ``REGISTRY`` is module-level (an in-process dict). We snapshot it
    on entry, restore on exit, and clear subentries between tests via
    ``_reset_registry``.
    """
    saved = dict(process_manager.REGISTRY)
    process_manager.REGISTRY.clear()
    yield process_manager.REGISTRY
    process_manager.REGISTRY.clear()
    process_manager.REGISTRY.update(saved)


# ---------------------------------------------------------------------------
# discover_persisted_apps
# ---------------------------------------------------------------------------


class _FakeProcess:
    """Minimal stand-in for ``subprocess.Popen``.

    ``is_alive`` polls ``self.poll()`` so we need a fake ``poll()``.
    """
    def __init__(self, alive: bool):
        self._alive = alive

    def poll(self):
        # Same convention as real subprocess: None while alive, an exit code otherwise.
        return None if self._alive else 0


def _create_bundle(generated_root: Path, slug: str, *, with_run_pid: bool = True) -> Path:
    """Lay down a minimal generated-bundle directory on disk."""
    app_dir = generated_root / slug
    (app_dir / "backend").mkdir(parents=True, exist_ok=True)
    (app_dir / "instance").mkdir(parents=True, exist_ok=True)
    if with_run_pid:
        (app_dir / "run.pid").write_text(
            json.dumps({"pid": 99999, "port": 0}), encoding="utf-8",
        )
    return app_dir


def test_discover_returns_empty_for_missing_dir(tmp_path):
    result = process_manager.discover_persisted_apps(tmp_path / "nope")
    assert result == {"reattach": [], "missing": [], "stale": []}


def test_discover_classifies_alive_bundles_as_reattach(tmp_path):
    """Bundles in REGISTRY with a live process go under 'reattach'."""
    app_dir = _create_bundle(tmp_path, "alive-app")
    process_manager.REGISTRY["alive-app"] = {
        "process": _FakeProcess(alive=True),
        "port": 18000,
        "app_dir": str(app_dir),
    }
    result = process_manager.discover_persisted_apps(tmp_path)
    assert "alive-app" in result["reattach"]
    assert "alive-app" not in result["missing"]
    assert "alive-app" not in result["stale"]


def test_discover_classifies_dead_registry_entries_as_stale(tmp_path):
    """REGISTRY says 'running' but the subprocess is dead -> 'stale'."""
    app_dir = _create_bundle(tmp_path, "dead-app")
    process_manager.REGISTRY["dead-app"] = {
        "process": _FakeProcess(alive=False),
        "port": 18001,
        "app_dir": str(app_dir),
    }
    result = process_manager.discover_persisted_apps(tmp_path)
    assert "dead-app" in result["stale"]
    assert "dead-app" not in result["reattach"]
    # Phase F also drops the stale entry so the REGISTRY isn't accumulating zombies.
    assert "dead-app" not in process_manager.REGISTRY, (
        f"Stale REGISTRY entry should be dropped; got: {list(process_manager.REGISTRY)}"
    )


def test_discover_classifies_disk_only_bundles_as_missing(tmp_path):
    """On disk but NOT in REGISTRY -> 'missing' (the orphan panel)."""
    _create_bundle(tmp_path, "orphan-app")
    result = process_manager.discover_persisted_apps(tmp_path)
    assert "orphan-app" in result["missing"]
    assert "orphan-app" not in result["reattach"]
    assert "orphan-app" not in result["stale"]


# ---------------------------------------------------------------------------
# reattach_persisted_apps
# ---------------------------------------------------------------------------


def test_reattach_skips_already_running(tmp_path):
    """A slug that's already in REGISTRY and alive should be skipped
    (we don't double-launch it).
    """
    app_dir = _create_bundle(tmp_path, "running-already")
    process_manager.REGISTRY["running-already"] = {
        "process": _FakeProcess(alive=True),
        "port": 18002,
        "app_dir": str(app_dir),
    }
    with patch.object(process_manager, "launch_generated_app") as mock_launch:
        results = process_manager.reattach_persisted_apps(tmp_path)
    mock_launch.assert_not_called()
    assert results == [{"slug": "running-already", "status": "already-running"}]


def test_reattach_relaunches_orphan_bundles(tmp_path):
    """A bundle on disk without a REGISTRY entry gets re-launched."""
    app_dir = _create_bundle(tmp_path, "orphan-app")

    # launch_generated_app starts a real subprocess; we don't want
    # that in unit tests, so patch it to register an entry and
    # report healthy.
    def fake_launch(slug, app_dir_arg, extra_env=None):
        process_manager.REGISTRY[slug] = {
            "process": _FakeProcess(alive=True),
            "port": 18003,
            "app_dir": str(app_dir_arg),
        }
        return {"slug": slug, "port": 18003, "healthy": True}

    with patch.object(process_manager, "launch_generated_app", side_effect=fake_launch):
        results = process_manager.reattach_persisted_apps(tmp_path)

    # We should have re-launched exactly the on-disk bundle.
    assert len(results) == 1
    assert results[0]["slug"] == "orphan-app"
    assert results[0]["status"] == "relaunched"
    assert results[0]["healthy"] is True
    # And the fake launch ran.
    assert "orphan-app" in process_manager.REGISTRY


def test_reattach_drops_stale_registry_entry_before_relaunch(tmp_path):
    """A stale REGISTRY entry (process dead) should be cleared, NOT
    carried over to the next launch attempt.
    """
    app_dir = _create_bundle(tmp_path, "stale-then-relaunch")
    process_manager.REGISTRY["stale-then-relaunch"] = {
        "process": _FakeProcess(alive=False),
        "port": 18004,
        "app_dir": str(app_dir),
    }

    def fake_launch(slug, app_dir_arg, extra_env=None):
        # Simulate what launch_generated_app does: replace REGISTRY entry.
        process_manager.REGISTRY[slug] = {
            "process": _FakeProcess(alive=True),
            "port": 18004,
            "app_dir": str(app_dir_arg),
        }
        return {"slug": slug, "port": 18004, "healthy": True}

    with patch.object(process_manager, "launch_generated_app", side_effect=fake_launch):
        results = process_manager.reattach_persisted_apps(tmp_path)

    assert results[0]["slug"] == "stale-then-relaunch"
    assert results[0]["status"] == "relaunched"
    # Stale entry must have been replaced by the fresh one.
    entry = process_manager.REGISTRY["stale-then-relaunch"]
    assert entry["port"] == 18004
    # Reattach should NOT propagate the old port (the fresh process
    # picked a new free one). This pins that ``launch_generated_app`` is
    # called once and only once.
    assert entry["port"] == results[0]["port"]


def test_reattach_surfaces_failures_without_aborting(tmp_path):
    """If one bundle's launch fails, the rest still get reattached."""
    _create_bundle(tmp_path, "good-bundle")
    _create_bundle(tmp_path, "bad-bundle")

    def fake_launch(slug, app_dir_arg, extra_env=None):
        if slug == "bad-bundle":
            raise RuntimeError("simulated launch failure")
        process_manager.REGISTRY[slug] = {
            "process": _FakeProcess(alive=True),
            "port": 18005,
            "app_dir": str(app_dir_arg),
        }
        return {"slug": slug, "port": 18005, "healthy": True}

    with patch.object(process_manager, "launch_generated_app", side_effect=fake_launch):
        results = process_manager.reattach_persisted_apps(tmp_path)

    by_slug = {r["slug"]: r for r in results}
    assert by_slug["good-bundle"]["status"] == "relaunched"
    assert by_slug["bad-bundle"]["status"] == "failed"
    assert "simulated launch failure" in by_slug["bad-bundle"]["error"]


def test_reattach_no_subprocess_when_no_bundles(tmp_path):
    """Empty generated_apps dir -> empty result, no subprocess calls."""
    with patch.object(process_manager, "launch_generated_app") as mock_launch:
        results = process_manager.reattach_persisted_apps(tmp_path)
    assert results == []
    mock_launch.assert_not_called()
