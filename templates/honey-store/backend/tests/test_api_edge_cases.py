"""Edge-case / regression tests.

These tests cover behaviors that are easy to break with a drive-by edit and
hard to catch with end-to-end happy-path tests. They are deliberately small
in number but high in leverage: each one guards a documented contract the
team has fixed in the past (or wants to guarantee going forward).
"""

from __future__ import annotations

import json

import pytest
from werkzeug.security import generate_password_hash

from app import app, db, User


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    # Each test starts with the limiter ON so the JSON-429 regression test
    # can exercise the override path. Tests that don't care about rate
    # limits also work fine under this default (5-10 per-minute budgets are
    # not exhausted in a single request).
    app.config['RATELIMIT_ENABLED'] = True
    from extensions import limiter
    limiter.enabled = True
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


@pytest.fixture
def unlimited_client():
    """Like ``client`` but with the rate limiter disabled.

    Used by tests that need many requests to the same endpoint
    (login-then-profile, etc.) where the rate limiter would otherwise trip.
    """
    app.config['RATELIMIT_ENABLED'] = False
    from extensions import limiter
    limiter.enabled = False
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


def test_rate_limit_returns_json_not_html(client):
    """429 from Flask-Limiter must be JSON, matching the rest of the API.

    Flask-Limiter's default 429 is an HTML error page; app.py overrides it
    to JSON so clients always see the same envelope. This test fires 6
    register requests (limit is 5/minute) and asserts the 6th comes back as
    application/json with a `code: rate_limited` body.

    Why this matters: an HTML 429 page through a JSON-only client (e.g.,
    the storefront's fetch() with ``Accept: application/json``) will throw
    a JSON parse error instead of triggering the rate-limit retry path,
    so the override is a real contract, not a nice-to-have.
    """
    for i in range(5):
        r = client.post('/api/auth/register', json={
            'email': f'rate-{i}@example.com',
            'password': 'a-strong-password',
            'first_name': 'Rate', 'last_name': 'Limit',
        })
        # First 5 should be either 201 (created) or 4xx (validation), never 429.
        assert r.status_code != 429, f"Iteration {i} unexpectedly hit rate limit"

    r6 = client.post('/api/auth/register', json={
        'email': 'rate-6@example.com',
        'password': 'a-strong-password',
        'first_name': 'Rate', 'last_name': 'Limit',
    })
    assert r6.status_code == 429, f"Expected 429 on 6th hit, got {r6.status_code}: {r6.data!r}"

    # Content type must be JSON, not the default Flask-Limiter HTML page.
    ct = r6.headers.get('Content-Type', '')
    assert 'application/json' in ct, f"Expected JSON content-type, got {ct!r}"

    body = r6.get_json()
    assert body is not None, "429 body was not valid JSON"
    assert body.get('code') == 'rate_limited', f"Missing rate_limited code: {body!r}"
    assert body.get('success') is False


def test_api_health_response_shape():
    """The /api/health endpoint must return status, timestamp, version.

    This is the endpoint uptime monitors will hit; freezing the contract
    here is what guarantees alert dashboards keep working when versions
    change.
    """
    with app.test_client() as client:
        r = client.get('/api/health')
        assert r.status_code == 200
        body = r.get_json()
        assert body['status'] == 'healthy'
        assert 'timestamp' in body
        assert 'version' in body


def test_api_versionz_returns_build_metadata():
    """/api/versionz must return version, sha, and service -- never raise.

    Used by deployment trackers and uptime monitors to verify what build
    is running. Falling back to ``"unknown"`` for missing Git/.version is
    acceptable; raising is not.
    """
    with app.test_client() as client:
        r = client.get('/api/versionz')
        assert r.status_code == 200
        body = r.get_json()
        assert body['success'] is True
        assert 'version' in body
        assert 'sha' in body
        assert body['service'] == 'honey-store-backend'
        # sha must be either 'unknown' or a short hex string (7-40 chars).
        assert body['sha'] == 'unknown' or all(c in '0123456789abcdef' for c in body['sha'].lower()), (
            f"Unexpected sha format: {body['sha']!r}"
        )


def test_request_id_header_is_echoed_and_minted():
    """/api/* responses carry an X-Request-Id header.

    If the caller provides one (e.g. nginx, ALB, or a logging proxy), it's
    echoed verbatim; otherwise a fresh one is minted. Used to correlate
    logs across services and to debug specific user-reported incidents.
    """
    with app.test_client() as c:
        # Inbound X-Request-Id must be echoed verbatim
        r1 = c.get('/api/health', headers={'X-Request-Id': 'trace-abc-123'})
        assert r1.status_code == 200
        assert r1.headers.get('X-Request-Id') == 'trace-abc-123', (
            f"Inbound X-Request-Id not echoed: got {r1.headers.get('X-Request-Id')!r}"
        )

        # No inbound header -> auto-mint a non-empty one
        r2 = c.get('/api/health')
        rid = r2.headers.get('X-Request-Id')
        assert rid, "X-Request-Id missing on response"
        assert rid != 'trace-abc-123', "Auto-minted id should not echo prior inbound id"
        assert len(rid) >= 8, f"Auto-minted id suspiciously short: {rid!r}"


def test_login_does_not_leak_password_in_response(unlimited_client):
    """A successful login must never echo the password back in the body.

    This is a defensive sanity check for accidental ``**data`` spread bugs
    where future refactors include ``password_hash`` in a user_dict.
    """
    with app.app_context():
        db.session.add(User(
            email='noleak@example.com', first_name='No', last_name='Leak',
            is_active=True, password_hash=generate_password_hash('right-pass'),
        ))
        db.session.commit()

    r = unlimited_client.post('/api/auth/login', json={'email': 'noleak@example.com', 'password': 'right-pass'})
    assert r.status_code == 200
    body_text = r.data.decode('utf-8', errors='replace')
    assert 'right-pass' not in body_text, "Login response leaked the plaintext password"
    assert 'password_hash' not in body_text, "Login response leaked password_hash"
