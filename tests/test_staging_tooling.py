import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def make_release(path: Path, prohibited: bool = False) -> None:
    (path / "web").mkdir(parents=True)
    (path / "backend").mkdir()
    (path / "web/index.html").write_text("synthetic release\n")
    (path / "backend/app.py").write_text("# synthetic release\n")
    (path / "release-metadata.json").write_text(
        '{"commit":"synthetic","database_compatibility":"no schema migration"}\n'
    )
    if prohibited:
        (path / "web/test-leak.html").write_text("must be rejected\n")
    subprocess.run(
        [
            "bash",
            "-c",
            "find . -type f ! -name release-manifest.sha256 -print0 | "
            "sort -z | xargs -0 sha256sum > release-manifest.sha256",
        ],
        cwd=path,
        check=True,
    )
    subprocess.run(["chmod", "-R", "a-w", str(path)], check=True)


@pytest.mark.unit
def test_approval_bundle_requires_every_artifact(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/create-approval-bundle.sh"),
            str(evidence),
            str(tmp_path / "approval.tar.gz"),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "missing approval artifact" in result.stderr


@pytest.mark.unit
def test_approval_bundle_accepts_complete_five_cycle_evidence(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    required = [
        "summary.txt",
        "staging-preflight.log",
        "release-control.sha256",
        "release-candidate.sha256",
        "rollback-drill.log",
        "phonepe-sandbox-reconciliation.txt",
        "smtp-capture.txt",
        "google-oauth-staging.txt",
        "operator-signoff.txt",
    ]
    for name in required:
        (evidence / name).write_text("synthetic test evidence\n")
    for cycle in range(1, 6):
        cycle_dir = evidence / f"cycle-{cycle}"
        cycle_dir.mkdir()
        (cycle_dir / "result").write_text("PASS\n")

    output = tmp_path / "approval.tar.gz"
    subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/create-approval-bundle.sh"),
            str(evidence),
            str(output),
        ],
        check=True,
    )

    assert output.is_file()
    assert Path(f"{output}.sha256").is_file()


@pytest.mark.unit
def test_release_verifier_accepts_curated_immutable_payload(tmp_path):
    release = tmp_path / "release"
    make_release(release)

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/verify-release.sh"),
            str(release),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "release checksums and immutability verified" in result.stdout


@pytest.mark.unit
def test_release_verifier_rejects_test_or_secret_payload(tmp_path):
    release = tmp_path / "release"
    make_release(release, prohibited=True)

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/verify-release.sh"),
            str(release),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "Prohibited release files" in result.stderr
