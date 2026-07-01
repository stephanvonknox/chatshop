import socket

import pytest

from backend.runtime_safety import assert_safe_nonproduction


@pytest.mark.unit
def test_testing_accepts_disposable_resources(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("UPLOAD_FOLDER", str(tmp_path / "uploads"))
    monkeypatch.setenv("PHONEPE_ENV", "sandbox")
    monkeypatch.setenv(
        "PHONEPE_BASE_URL",
        "https://api-preprod.phonepe.com/apis/pg-sandbox",
    )
    monkeypatch.setenv("SMTP_SERVER", "127.0.0.1")

    assert_safe_nonproduction("testing")


@pytest.mark.unit
@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DATABASE_URL", "sqlite:////var/www/html/honey/backend/instance/alpine_gold.db"),
        ("UPLOAD_FOLDER", "/var/www/ecomom.in/uploads"),
        ("PHONEPE_ENV", "production"),
        ("PHONEPE_BASE_URL", "https://api.phonepe.com/apis/pg"),
        ("SMTP_SERVER", "smtp.gmail.com"),
    ],
)
def test_testing_rejects_each_production_resource(monkeypatch, tmp_path, name, value):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("UPLOAD_FOLDER", str(tmp_path / "uploads"))
    monkeypatch.setenv("PHONEPE_ENV", "sandbox")
    monkeypatch.setenv(
        "PHONEPE_BASE_URL",
        "https://api-preprod.phonepe.com/apis/pg-sandbox",
    )
    monkeypatch.setenv("SMTP_SERVER", "127.0.0.1")
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError, match="Unsafe testing configuration"):
        assert_safe_nonproduction("testing")


@pytest.mark.unit
def test_production_runtime_is_not_changed_by_nonproduction_guard(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:////var/www/live.db")
    monkeypatch.setenv("PHONEPE_ENV", "production")

    assert_safe_nonproduction("production")


@pytest.mark.unit
def test_default_suite_blocks_external_network():
    with socket.socket() as connection:
        with pytest.raises(RuntimeError, match="External network blocked"):
            connection.connect(("1.1.1.1", 443))
