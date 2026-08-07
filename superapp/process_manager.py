"""Runs each generated Layer A app as its own subprocess on a private
loopback port, so the Super Admin factory can reverse-proxy it under
http://127.0.0.1:5055/<slug>/ without Docker.

A subprocess per app (not an in-process import) is required, not a
convenience: the generated backend package reuses Layer A's flat module
names (extensions, settings, features.*) rather than package-relative
imports, so two generated apps' modules can't both live in sys.modules at
once. A separate OS process per app sidesteps that entirely."""

from __future__ import annotations

import atexit
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

REGISTRY: dict[str, dict] = {}


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_health(port: int, timeout: float = 35.0) -> bool:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/api/health"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(0.3)
    return False


def stop_generated_app(slug: str) -> None:
    entry = REGISTRY.pop(slug, None)
    if not entry:
        return
    process: subprocess.Popen = entry["process"]
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
    log_handle = entry.get("log_handle")
    if log_handle:
        log_handle.close()
    pid_file = Path(entry["app_dir"]) / "run.pid"
    pid_file.unlink(missing_ok=True)


def is_alive(slug: str) -> bool:
    entry = REGISTRY.get(slug)
    if not entry:
        return False
    return entry["process"].poll() is None


def launch_generated_app(slug: str, app_dir: Path, extra_env: Optional[dict] = None) -> dict:
    """(Re)launch the generated app at app_dir/backend as its own subprocess.
    Stops any previous process already running for this slug first."""
    stop_generated_app(slug)

    port = find_free_port()
    backend_dir = app_dir / "backend"
    instance_dir = app_dir / "instance"
    uploads_dir = app_dir / "uploads"
    instance_dir.mkdir(parents=True, exist_ok=True)
    uploads_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.update({
        "HOST": "127.0.0.1",
        "PORT": str(port),
        # Deliberately not 'development': run.py's debug flag is derived
        # straight from FLASK_ENV, and Flask's dev server spawns a second
        # reloader process whenever debug=True. We already isolate each
        # generated app in its own subprocess -- doubling that up with an
        # unmanaged reloader child just leaks processes for no benefit.
        "FLASK_ENV": "production",
        "SECRET_KEY": secrets.token_urlsafe(48),
        "DATABASE_URL": f"sqlite:///{(instance_dir / 'app.db').resolve().as_posix()}",
        "UPLOAD_FOLDER": str(uploads_dir.resolve()),
        "PYTHONIOENCODING": "utf-8",
    })
    if extra_env:
        env.update(extra_env)

    log_path = app_dir / "run.log"
    log_handle = open(log_path, "a", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, "run.py"],
        cwd=str(backend_dir),
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
    )

    healthy = _wait_for_health(port)
    REGISTRY[slug] = {
        "process": process,
        "port": port,
        "app_dir": str(app_dir),
        "log_handle": log_handle,
        "healthy": healthy,
        "theme_css": _load_theme_css(app_dir),
    }
    # Recorded so a *future* factory process -- started after this one was
    # ungracefully killed (Stop-Process -Force skips atexit, so _stop_all()
    # never runs) -- can find and clean up this process via
    # cleanup_orphaned_processes() instead of leaving it locking app_dir's
    # files forever.
    (app_dir / "run.pid").write_text(
        json.dumps({"pid": process.pid, "port": port}), encoding="utf-8"
    )
    return {"slug": slug, "port": port, "healthy": healthy}


def _load_theme_css(app_dir: Path) -> Optional[str]:
    """theme.json (written by app.py when a spec's design brief yields a
    palette) holds CSS custom-property overrides; cache the rendered
    :root{...} block once at launch so the proxy doesn't re-read/re-render
    it on every single request."""
    theme_path = app_dir / "theme.json"
    if not theme_path.is_file():
        return None
    try:
        overrides = json.loads(theme_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not overrides:
        return None
    declarations = "".join(f"{name}:{value} !important;" for name, value in overrides.items())
    return f":root{{{declarations}}}"


def _stop_all() -> None:
    for slug in list(REGISTRY):
        stop_generated_app(slug)


atexit.register(_stop_all)


def _listening_pid_by_port() -> dict[int, int]:
    """One `netstat -ano` pass -> {port: pid} for every LISTENING TCP
    socket. Used to confirm a recorded PID is *actually* still the process
    we launched before killing it -- PIDs get reused, a bare PID match
    alone isn't proof."""
    try:
        output = subprocess.run(
            ["netstat", "-ano"], capture_output=True, text=True, timeout=10
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    result: dict[int, int] = {}
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0] != "TCP" or parts[-2] != "LISTENING":
            continue
        try:
            port = int(parts[1].rsplit(":", 1)[1])
            pid = int(parts[-1])
        except (ValueError, IndexError):
            continue
        result[port] = pid
    return result


def cleanup_orphaned_processes(generated_apps_dir: Path) -> list[str]:
    """Kill any generated-app subprocess left running from a previous,
    ungracefully-terminated factory session (Stop-Process -Force skips
    atexit, so _stop_all() never got a chance to run for it) and remove its
    stale run.pid. Only terminates a PID after confirming via netstat that
    it is still actually LISTENING on the exact port recorded at launch
    time -- a bare PID match isn't enough, since PIDs get reused."""
    cleaned: list[str] = []
    if not generated_apps_dir.is_dir():
        return cleaned
    listening = _listening_pid_by_port()
    for pid_file in generated_apps_dir.glob("*/run.pid"):
        slug = pid_file.parent.name
        try:
            recorded = json.loads(pid_file.read_text(encoding="utf-8"))
            pid, port = int(recorded["pid"]), int(recorded["port"])
        except (json.JSONDecodeError, OSError, KeyError, ValueError):
            pid_file.unlink(missing_ok=True)
            continue
        if listening.get(port) == pid:
            try:
                os.kill(pid, signal.SIGTERM)
                cleaned.append(slug)
            except OSError:
                pass
        pid_file.unlink(missing_ok=True)
    return cleaned


def discover_persisted_apps(generated_apps_dir: Path) -> dict:
    """Phase F: enumerate every bundle on disk and bucket it by lifecycle.

    Returns::

        {
            "reattach":  [slug, ...],   # on disk AND already in REGISTRY
                                           # AND process is alive.
            "missing":   [slug, ...],   # on disk, NOT in REGISTRY. Either
                                           # the factory process restarted
                                           # (REGISTRY was in-memory) or the
                                           # bundle was *never* launched in
                                           # this factory session.
            "stale":     [slug, ...],   # REGISTRY says alive, but the
                                           # subprocess is actually dead.
        }

    The factory UI surfaces "missing" as an Orphans panel so an operator
    can reattach without needing to remember the slug.
    """
    if not generated_apps_dir.is_dir():
        return {"reattach": [], "missing": [], "stale": []}
    result: dict[str, list[str]] = {"reattach": [], "missing": [], "stale": []}
    for app_dir in sorted(p for p in generated_apps_dir.iterdir() if p.is_dir()):
        slug = app_dir.name
        in_registry = slug in REGISTRY
        if in_registry and is_alive(slug):
            result["reattach"].append(slug)
        elif in_registry and not is_alive(slug):
            # REGISTRY says it's running but the process is dead; clean
            # up the registry entry but leave the on-disk bundle alone.
            REGISTRY.pop(slug, None)
            result["stale"].append(slug)
        else:
            result["missing"].append(slug)
    return result


def reattach_persisted_apps(generated_apps_dir: Path) -> list[dict]:
    """Phase F: re-launch every bundle that should be live.

    Called once at superapp boot so a restart doesn't drop apps that
    were running in the previous session. The on-disk directory is
    the source of truth; the ``run.pid`` port assignment is purely
    informational (a fresh process gets a new free port).

    Returns a list of per-slug results so the caller can surface
    status in startup logs / UI.
    """
    if not generated_apps_dir.is_dir():
        return []
    results: list[dict] = []
    for app_dir in sorted(p for p in generated_apps_dir.iterdir() if p.is_dir()):
        slug = app_dir.name
        if slug in REGISTRY and is_alive(slug):
            results.append({"slug": slug, "status": "already-running"})
            continue
        REGISTRY.pop(slug, None)
        try:
            launch_result = launch_generated_app(slug, app_dir)
            results.append({
                "slug": slug,
                "status": "relaunched",
                "port": launch_result["port"],
                "healthy": launch_result["healthy"],
            })
        except Exception as exc:  # noqa: BLE001 -- surface failure to caller
            results.append({"slug": slug, "status": "failed", "error": str(exc)})
    return results
