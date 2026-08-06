"""Phase G: composite acceptance script.

The locked spec said the rework is "done" only when ALL of these
green-light in a single run, in this order:

1. ``pytest`` exits 0 from the repo root.
2. ``python -m superapp.app`` boots without ImportError. The
   command below boots the app, hits ``/``, and tears it down.
3. A default honey-store-style bundle generates. We generate one
   via the unified ``create_app`` entry point with a one-shot
   minimal styles.md, then check it landed on disk.
4. Hitting ``/`` (or whatever the superapp's entry point is) returns
   200 once step 2 is satisfied.

We boot the superapp on a free port (the lock spec says only
``python -m superapp.app`` is the supported runtime, so we don't try
to wire the in-port-5055 daemon via subprocess from inside pytest).

Exit codes:
  0 = every acceptance gate passed
  1 = at least one gate failed

Run from the repo root:
    python scripts/accept_phase_g.py
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import urllib.error
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def _pick_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _port_in_use(port: int) -> bool:
    """True if ``127.0.0.1:port`` is already bound (refused == free)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            s.connect(("127.0.0.1", port))
        except (ConnectionRefusedError, OSError, TimeoutError):
            return False
        return True


def _wait_for_http(url: str, timeout_s: float = 30.0) -> tuple[int, str]:
    """Poll the URL until it returns a non-zero status or we time out.

    Returns (status_code, body). status_code is 0 if the connection
    failed entirely (treated as 'still booting').
    """
    deadline = time.time() + timeout_s
    last_status = 0
    last_body = ""
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                last_status = resp.status
                last_body = resp.read().decode("utf-8", errors="replace")
                if last_status != 0:
                    return last_status, last_body
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
            pass
        time.sleep(0.4)
    return last_status, last_body


def gate_1_pytest_green() -> bool:
    """1. ``pytest`` exits 0 from the repo root.

    The full suite takes ~6-15 minutes on Windows (test_reporting.py
    alone is 60s; the whole thing with superapp tests is closer to
    15min on a cold first run). 1500s is the safety net. We drain
    pytest's stdout through a background thread so progress is
    visible while it runs.
    """
    print("[gate 1] pytest exits 0 from repo root ...")
    print("         (full suite takes 6-15 min; live tail follows)")

    proc = subprocess.Popen(
        [PYTHON, "-u", "-m", "pytest", "--no-header", "-q"],
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    captured: list[str] = []
    done = threading.Event()

    def _drain() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            captured.append(line)
            # Strip the trailing newline for the live echo.
            sys.stdout.write(f"    pytest| {line}")
            sys.stdout.flush()
        done.set()

    thread = threading.Thread(target=_drain, daemon=True)
    thread.start()

    rc_holder: list[int | None] = [None]

    def _wait() -> None:
        rc_holder[0] = proc.wait()
        # Wait briefly for the drain thread to finish consuming stdout.
        done.wait(timeout=2.0)

    wait_thread = threading.Thread(target=_wait, daemon=True)
    wait_thread.start()
    wait_thread.join(timeout=1500)

    if wait_thread.is_alive():
        proc.kill()
        wait_thread.join(timeout=5)
        print("  FAIL: pytest timed out after 1500s")
        tail = "".join(captured)[-2000:]
        print(tail)
        return False

    output = "".join(captured)
    rc = rc_holder[0]
    if rc != 0:
        print(f"  FAIL: exit {rc}")
        print(output[-2000:])
        return False
    tail_lines = [ln for ln in output.splitlines() if "passed" in ln]
    # Prefer the line that includes the run duration (no `==`).
    summary = next(
        (ln.strip() for ln in tail_lines if "passed" in ln and "skipped" in ln),
        tail_lines[-1].strip() if tail_lines else "(no summary line found)",
    )
    print(f"  PASS ({summary})")
    return True


def gate_3_generate_default_bundle(out_dir: Path) -> tuple[bool, str | None]:
    """3. A default honey-store-style bundle generates."""
    print("[gate 3] default bundle generates via create_app() ...")
    styles_md = out_dir / "styles.md"
    styles_md.write_text(
        "# Honey Mountain\n\n"
        "## Palette\n\n"
        "- matte black (~70%)\n"
        "- warm ivory paper\n"
        "- burnt orange accents\n"
        "- deep crimson seals\n",
        encoding="utf-8",
    )
    # We pass the output_root positionally to ``create_app`` because
    # the module-level ``GENERATED_APPS_DIR`` is captured at import
    # time. Setting env vars in this subprocess doesn't help once
    # the factory module is already imported.
    script = """
import sys, json
sys.path.insert(0, '.')
sys.path.insert(0, 'superapp')
from pathlib import Path
from superapp.app_factory import create_app
result = create_app(
    app_name='Acceptance Bundle',
    selected_features=['core_storefront'],
    styles_md_path={styles_path!r},
    output_root=Path({outdir!r}),
)
print(json.dumps({{'slug': result['slug'], 'path': result['path']}}))
""".format(outdir=str(out_dir), styles_path=str(styles_md))
    result = subprocess.run(
        [PYTHON, "-c", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        print(f"  FAIL: exit {result.returncode}")
        print(result.stdout)
        print(result.stderr)
        return False, None
    # The bundle directory should exist under out_dir now.
    children = [c for c in out_dir.iterdir() if c.is_dir()]
    bundle_dir = next(
        (c for c in children if (c / "backend" / "app.py").exists()),
        children[0] if children else None,
    )
    if not bundle_dir:
        print("  FAIL: no bundle directory created")
        print("stdout:", result.stdout)
        print("stderr:", result.stderr)
        return False, None
    print(f"  PASS ({bundle_dir.name})")
    return True, bundle_dir.name


def main() -> int:
    print(f"=== Phase G composite acceptance ===")
    print(f"Repo root: {REPO_ROOT}\n")

    failures: list[str] = []

    # --- Gate 1: pytest exits 0 ---
    if not gate_1_pytest_green():
        failures.append("gate 1 (pytest)")

    # --- Gate 3: default bundle generates ---
    with tempfile.TemporaryDirectory(prefix="chatshop-accept-") as tmp:
        tmp_path = Path(tmp)
        bundle_out = tmp_path / "generated_apps"
        bundle_out.mkdir()

        passed, slug = gate_3_generate_default_bundle(bundle_out)
        if not passed:
            failures.append("gate 3 (default bundle)")
        else:
            print(f"  bundle path kept at: {bundle_out / slug}")

        # --- Gate 2 + 4: superapp boots + / returns 200 ---
        print("[gate 2+4] python -m superapp.app boots + '/' returns 200 ...")
        # ``python -m superapp.app`` hardcodes port 5055 (see
        # ``app.run(host="127.0.0.1", port=5055, ...)``). Make sure
        # nothing else is squatting on it first; the prior pytest run
        # shouldn't have left anything bound, but a leftover dev
        # server from the user's terminal might be there.
        if _port_in_use(5055):
            failures.append("gate 2+4 (boot,/): port 5055 already in use")
            print("  FAIL: 127.0.0.1:5055 is in use; kill the squatter first")
        else:
            port = 5055
            env = os.environ.copy()
            env["FLASK_ENV"] = "development"
            env["APP_FACTORY_OUTPUT_ROOT"] = str(bundle_out)
            # dummy PhonePe settings so settings.from_env() doesn't bail.
            env.setdefault("PHONEPE_ENV", "sandbox")
            env.setdefault("PHONEPE_SALT_KEY", "dummy-salt-key")
            env.setdefault("PHONEPE_SALT_INDEX", "1")
            env.setdefault("PHONEPE_WEBHOOK_USER", "testuser")
            env.setdefault("PHONEPE_WEBHOOK_PASSWORD", "testpass")
            env.setdefault("PHONEPE_CLIENT_ID", "dummy")
            env.setdefault("PHONEPE_CLIENT_SECRET", "dummy")
            env.setdefault("PHONEPE_MERCHANT_ID", "dummy")

            proc = subprocess.Popen(
                [PYTHON, "-m", "superapp.app"],
                cwd=str(REPO_ROOT),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            try:
                status, body = _wait_for_http(
                    f"http://127.0.0.1:{port}/", timeout_s=45.0
                )
                if status == 200 and (
                    "Layer A" in body
                    or "Factory" in body
                    or "chatshop" in body
                    or "super" in body.lower()
                ):
                    print("  PASS")
                else:
                    failures.append(f"gate 2+4 (boot,/): got status={status}")
                    print(f"  FAIL: status={status}")
                    if body:
                        print(body[:600])
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                # Surface the child's stdout so the failure mode is visible.
                try:
                    output = proc.stdout.read().decode("utf-8", errors="replace")
                except Exception:
                    output = ""
                if "ImportError" in output or "ModuleNotFoundError" in output:
                    failures.append("gate 2 (ImportError during boot)")
                    print("ImportError trace (last 1500 chars):")
                    print(output[-1500:])

    print()
    if failures:
        print(f"FAIL — {len(failures)} gate(s) failed: {failures}")
        return 1
    print("PASS — every Phase G gate is green")
    return 0


if __name__ == "__main__":
    sys.exit(main())
