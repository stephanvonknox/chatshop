"""Fail-closed guards for testing and staging runtimes."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse


PRODUCTION_HOSTS = {"ecomom.in", "www.ecomom.in", "api.phonepe.com", "smtp.gmail.com"}
PRODUCTION_PATH_MARKERS = {
    "/var/www/ecomom.in",
    "/var/www/html/honey",
    "/root/honey",
}


def assert_safe_nonproduction(environment: str | None = None) -> None:
    """Reject production resources when APP_ENV is testing or staging."""
    environment = (environment or os.getenv("APP_ENV", "")).strip().lower()
    if environment not in {"testing", "staging"}:
        return

    violations: list[str] = []
    database_url = os.getenv("DATABASE_URL", "")
    upload_folder = os.getenv("UPLOAD_FOLDER", "")
    smtp_server = os.getenv("SMTP_SERVER", "")
    phonepe_env = os.getenv("PHONEPE_ENV", "")
    phonepe_base_url = os.getenv("PHONEPE_BASE_URL", "")

    if not database_url.startswith("sqlite:///"):
        violations.append("DATABASE_URL must use an isolated SQLite database")
    else:
        database_path = database_url.removeprefix("sqlite:///")
        resolved = str(Path(database_path).expanduser().resolve())
        if any(
            marker in candidate
            for candidate in (database_path, resolved)
            for marker in PRODUCTION_PATH_MARKERS
        ):
            violations.append("DATABASE_URL points at a production/workspace path")

    if upload_folder:
        resolved_upload = str(Path(upload_folder).expanduser().resolve())
        if any(
            marker in candidate
            for candidate in (upload_folder, resolved_upload)
            for marker in PRODUCTION_PATH_MARKERS
        ):
            violations.append("UPLOAD_FOLDER points at a production/workspace path")

    if smtp_server.lower() in PRODUCTION_HOSTS:
        violations.append("SMTP_SERVER is a production mail service")
    if phonepe_env.lower() != "sandbox":
        violations.append("PHONEPE_ENV must be sandbox")
    if urlparse(phonepe_base_url).hostname in PRODUCTION_HOSTS:
        violations.append("PHONEPE_BASE_URL is a production payment service")

    if violations:
        joined = "; ".join(violations)
        raise RuntimeError(f"Unsafe {environment} configuration: {joined}")
