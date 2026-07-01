import os
import ipaddress
import socket
import sys
import tempfile

import pytest

# Ensure repo root is on sys.path so `from backend.app import app` works
# even when pytest chooses a different rootdir/cwd.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

# These values are installed before any application import. SQLAlchemy binds
# during import, so changing DATABASE_URL later is too late and can make a
# seemingly isolated test operate on production.
TEST_RUNTIME = tempfile.mkdtemp(prefix="ecomom-tests-")
os.environ["APP_ENV"] = "testing"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_RUNTIME}/ecomom-test.db"
os.environ["UPLOAD_FOLDER"] = f"{TEST_RUNTIME}/uploads"
os.environ["PHONEPE_ENV"] = "sandbox"
os.environ["PHONEPE_BASE_URL"] = (
    "https://api-preprod.phonepe.com/apis/pg-sandbox"
)
os.environ["SMTP_SERVER"] = "127.0.0.1"
os.environ["SMTP_PORT"] = "1025"
os.environ["SMTP_PASSWORD"] = ""
os.environ["SECRET_KEY"] = "testing-only-secret"
os.environ.pop("PHONEPE_CLIENT_ID", None)
os.environ.pop("PHONEPE_CLIENT_SECRET", None)
os.environ.pop("PHONEPE_MERCHANT_ID", None)
os.environ.pop("PHONEPE_SALT_KEY", None)


@pytest.fixture(autouse=True)
def block_external_network(request, monkeypatch):
    """Default tests may use loopback only; sandbox tests opt in explicitly."""
    if request.node.get_closest_marker("sandbox"):
        return

    original_connect = socket.socket.connect

    def guarded_connect(sock, address):
        host = address[0] if isinstance(address, tuple) else address
        try:
            is_loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            is_loopback = host == "localhost"
        if not is_loopback:
            raise RuntimeError(
                f"External network blocked by hermetic test boundary: {host}"
            )
        return original_connect(sock, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
