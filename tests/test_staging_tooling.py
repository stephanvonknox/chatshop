import subprocess
import sqlite3
import tarfile
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def make_backup_fixture(path: Path) -> None:
    path.mkdir()
    database = path / "database.sqlite"
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE proof (id INTEGER PRIMARY KEY)")
    connection.commit()
    connection.close()
    for directory in ("uploads", "ecomom.in"):
        source = path.parent / directory
        source.mkdir()
        (source / "proof.txt").write_text("synthetic restore proof\n")
        with tarfile.open(path / f"{directory}.tar.gz", "w:gz") as archive:
            archive.add(source, arcname=directory)
    subprocess.run(
        [
            "bash",
            "-c",
            "sha256sum database.sqlite uploads.tar.gz ecomom.in.tar.gz "
            "> manifest.sha256",
        ],
        cwd=path,
        check=True,
    )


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
    assert "approval state must be OPERATOR_SIGNED" in result.stderr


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
    (evidence / "approval-state").write_text("OPERATOR_SIGNED\n")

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
def test_approval_state_cannot_skip_gates(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/advance-approval-state.sh"),
            str(evidence),
            "CANDIDATE_HEALTHY",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "expected BUILT" in result.stderr


@pytest.mark.unit
def test_approval_state_requires_state_specific_evidence(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/advance-approval-state.sh"),
            str(evidence),
            "BUILT",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "release-candidate.sha256" in result.stderr


@pytest.mark.unit
def test_integration_gate_rejects_incomplete_manual_claims(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "approval-state").write_text("CANDIDATE_HEALTHY\n")
    (evidence / "phonepe-sandbox-reconciliation.txt").write_text(
        "environment=sandbox\nsuccess=PASS\n"
    )
    (evidence / "google-oauth-staging.txt").write_text("result=PASS\n")
    (evidence / "smtp-capture.txt").write_text("result=PASS\n")

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/advance-approval-state.sh"),
            str(evidence),
            "INTEGRATIONS_PASSED",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "pending=PASS" in result.stderr


@pytest.mark.unit
def test_rollback_gate_rejects_more_than_five_minutes(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "approval-state").write_text("FIVE_CYCLES_PASSED\n")
    (evidence / "rollback-drill.log").write_text(
        "result=PASS\n"
        "duration_seconds=301\n"
        "database_restore=false\n"
        "state_loss=false\n"
    )

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/advance-approval-state.sh"),
            str(evidence),
            "ROLLBACK_PROVEN",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "exceeds 300 seconds" in result.stderr


@pytest.mark.unit
def test_backup_verifier_restores_checksum_valid_fixture(tmp_path):
    backup = tmp_path / "backup"
    make_backup_fixture(backup)
    (backup / "ecomom.in.tar.gz").rename(backup / "storefront.tar.gz")
    manifest = (backup / "manifest.sha256").read_text().replace(
        "ecomom.in.tar.gz", "storefront.tar.gz"
    )
    (backup / "manifest.sha256").write_text(manifest)

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/verify-production-backup.sh"),
            str(backup),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "isolated restore verified" in result.stdout


@pytest.mark.unit
def test_backup_verifier_rejects_tampered_database(tmp_path):
    backup = tmp_path / "backup"
    make_backup_fixture(backup)
    (backup / "ecomom.in.tar.gz").rename(backup / "storefront.tar.gz")
    manifest = (backup / "manifest.sha256").read_text().replace(
        "ecomom.in.tar.gz", "storefront.tar.gz"
    )
    (backup / "manifest.sha256").write_text(manifest)
    with (backup / "database.sqlite").open("ab") as stream:
        stream.write(b"tampered")

    result = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/stability/verify-production-backup.sh"),
            str(backup),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "FAILED" in result.stdout or "FAILED" in result.stderr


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
