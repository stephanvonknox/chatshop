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


def _wait_for_health(port: int, timeout: float = 20.0) -> bool:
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
