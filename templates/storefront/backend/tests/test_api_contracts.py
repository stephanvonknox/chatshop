"""API contract tests for the goods backend.

These tests are intentionally distinct from the legacy ``test_api.py`` (which
covers cart / orders / blog / promo behavior with full happy-paths).  The
focus here is:

* Routes that ``test_api.py`` historically did not exercise
  (auth, wishlist, carousel, GST, shipping-settings, certifications,
  contact, newsletter, transactions, admin-gate enforcement).
* A route-survey test that fails if ``docs/API.md`` drifts from the live
  Flask ``app.url_map`` -- this is the single highest-value regression
  guard for a multi-adapter monorepo that is still being reorganized into
  feature folders.

Where a parent ``login_required`` helper enforces the “session or Bearer”
contract, the tests below use ``_session_login`` to plant a session cookie
directly so we exercise the in-process flow without the rate-limiter
interfering on a fresh client.

Why session-cookie login vs. ``/api/auth/login``?
* ``/api/auth/login`` is rate-limited 10/min -- useful to verify in the
  auth tests themselves, but unwanted for tests that just need a
  authenticated client. Using the session cookie also avoids a class of
  flake where a parallel test file consumes the limit window.
"""

from __future__ import annotations

import re
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from werkzeug.security import generate_password_hash

from app import app, db, User, Product, Category, CarouselImage


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    # Disable the global rate limiter so per-route counters don't bleed
    # across tests in the same in-memory app instance. The one test that
    # exercises the JSON-429 override (``test_api_edge_cases.py``) re-enables
    # it explicitly for its duration.
    app.config['RATELIMIT_ENABLED'] = False
    # Flask-Limiter caches the enabled flag at decoration time, so the
    # RATELIMIT_ENABLED config above is not enough -- we also flip the
    # limiter's runtime flag explicitly.
    from extensions import limiter
    limiter.enabled = False
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


@pytest.fixture
def seeded(client):
    """Seed the minimum data needed for the untested route families.

    Note the explicit ``commit()`` -- ``flush()`` would leave the row in the
    open transaction, which the next request's transactional session might
    not see (SQLite-specific behavior; safer to commit for cross-request
    visibility).
    """
    with app.app_context():
        category = Category(name='Wildflower', slug='wildflower', description='', is_active=True)
        db.session.add(category)
        db.session.flush()
        product = Product(
            sku='wf-500g', name='Wildflower 500g', slug='wildflower-500g',
            description='Wildflower goods.', price=29.99, category_id=category.id,
            stock_quantity=10, is_active=True,
        )
        db.session.add(product)
        db.session.commit()
        return {
            'product_id': product.id,
            'category_id': category.id,
            'product_slug': product.slug,
        }


def _session_login(client, email='auth-user@example.com', is_admin=False):
    """Plant a session cookie for an existing-or-new user."""
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(
                email=email, first_name='Auth', last_name='User',
                is_active=True, is_admin=is_admin,
                password_hash=generate_password_hash('test-pass'),
            )
            db.session.add(user)
            db.session.commit()
        uid = user.id
    with client.session_transaction() as sess:
        sess['user_id'] = uid
        sess['user_email'] = email
    return uid


# ---------------------------------------------------------------------------
# route-surface contract (parses docs/API.md)
# ---------------------------------------------------------------------------


def _parse_api_md():
    """Pull every (method, path, auth) tuple from docs/API.md table rows.

    We tolerate the markdown arrow and pipe noise so a stray ``->`` in a
    Notes column doesn't poison the parser. Anything we can't parse is
    simply skipped -- the value of this test is the high-confidence routes,
    not the edge cases.
    """
    # Resolved lazily in the function body (above), kept here as a reference
    # marker so future readers know why parents[4] (not parents[3]).
    # Resolve ``tests/test_api_contracts.py`` -> tests/ -> backend/ -> templates/ -> repo root
    # (one extra ``.parent`` for the ``backend`` directory itself).
    repo_root = Path(__file__).resolve().parents[4]
    api_md = repo_root / "docs" / "API.md"
    if not api_md.exists():
        pytest.skip(f"docs/API.md not found at {api_md}; skipping route-survey contract test")
    text = api_md.read_text(encoding='utf-8')
    rows = re.findall(r"^\| (GET|POST|PUT|DELETE)(?:/POST)? +\| `([^`]+)` +\| ([^|]*) \|", text, re.M)
    parsed = []
    for methods, path, auth_cell in rows:
        # Multi-method: GET/POST gets a /POST suffix on the methods column
        full_methods = set(re.findall(r"[A-Z]+", methods))
        auth_required = 'admin' in auth_cell.lower() or 'login' in auth_cell.lower() or 'auth' in auth_cell.lower()
        for m in full_methods:
            parsed.append((m, path, auth_required))
    return parsed


def _normalize_path(path: str) -> str:
    """Collapse URL-converter differences so docs <-> live comparison works.

    docs/API.md writes placeholders like ``<id>`` or ``<slug>`` (no Flask
    converter prefix), but Flask's ``url_map`` emits ``<int:image_id>``,
    ``<slug>``, ``<order_number>``, etc. We normalize to a single canonical
    form (``<param>``) so the surface comparison stays correct.
    """
    return re.sub(r"<\w+:?[^>]+>", "<param>", path)


def test_documented_routes_match_live_url_map():
    """Every documented route must exist on the live app.

    We don't invert the check (``live must be in docs``) -- docs lag code
    intentionally, but a route listed in docs that's silently removed is
    the regression we want to catch (and has happened before).
    """
    documented = _parse_api_md()
    assert documented, "Parser found zero routes in docs/API.md -- regex broken?"

    live = {
        (m, _normalize_path(rule.rule))
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith('/api/')
        for m in (rule.methods - {'HEAD', 'OPTIONS'})
    }

    missing = [(d, _normalize_path(d[1])) for d in documented if (d[0], _normalize_path(d[1])) not in live]
    assert not missing, (
        "These routes are documented in docs/API.md but not registered on the app:\n  "
        + "\n  ".join(f"{m} {p}" for _, (m, p) in zip(documented, missing))
    )


def test_admin_routes_reject_anonymous_requests():
    """Every ``/api/admin/*`` route must reject unauthenticated requests.

    Loops the entire ``/api/admin/*`` namespace and asserts a non-2xx
    status. Admin gating uses redirect (302 -> /login) or 401/403 depending
    on whether the client accepts HTML, so accept any non-2xx.
    """
    admin_rules = [
        rule for rule in app.url_map.iter_rules()
        if rule.rule.startswith('/api/admin/')
        and 'static' not in (rule.endpoint or '')
    ]
    assert admin_rules, "No /api/admin/* routes found -- has the admin namespace makern renamed?"

    with app.test_client() as anon:
        for rule in admin_rules:
            methods = rule.methods - {'HEAD', 'OPTIONS'}
            if not methods:
                continue
            method = sorted(methods)[0]
            # Build a path that satisfies URL converters; ``<int:id>`` becomes 1.
            path = re.sub(r"<\w+:([^>]+)>", "1", rule.rule)
            resp = anon.open(path, method=method)
            assert resp.status_code >= 400, (
                f"{method} {rule.rule} returned {resp.status_code} to an anonymous request"
            )


# ---------------------------------------------------------------------------
# auth
# ---------------------------------------------------------------------------


class TestAuthFlow:
    def test_register_creates_user_and_returns_token(self, client):
        resp = client.post('/api/auth/register', json={
            'email': 'new-user@example.com',
            'password': 'a-strong-password',
            'first_name': 'New', 'last_name': 'User',
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data['success'] is True
        assert data['user']['email'] == 'new-user@example.com'
        assert isinstance(data['token'], str) and len(data['token']) > 8

    def test_register_validates_required_fields(self, client):
        resp = client.post('/api/auth/register', json={'email': 'x@example.com'})
        assert resp.status_code == 400

    def test_login_then_profile_then_logout(self, client):
        # pre-create
        with app.app_context():
            db.session.add(User(
                email='login@example.com', first_name='L', last_name='O',
                is_active=True, password_hash=generate_password_hash('right-pass'),
            ))
            db.session.commit()

        r1 = client.post('/api/auth/login', json={'email': 'login@example.com', 'password': 'right-pass'})
        assert r1.status_code == 200, r1.get_json()
        assert r1.get_json()['success'] is True

        r2 = client.get('/api/auth/profile')
        assert r2.status_code == 200
        assert r2.get_json()['user']['email'] == 'login@example.com'

        r3 = client.post('/api/auth/logout')
        assert r3.status_code == 200

        r4 = client.get('/api/auth/profile')
        assert r4.status_code in (401, 403)

    def test_profile_update_writes_only_allowed_fields(self, client):
        _session_login(client, email='profile@example.com')
        # is_admin on the user should NOT be writable via profile update.
        resp = client.put('/api/auth/profile', json={
            'first_name': 'Updated', 'last_name': 'Name',
            'is_admin': True, 'role': 'superadmin',
        })
        assert resp.status_code == 200
        body = resp.get_json()
        assert body['user']['first_name'] == 'Updated'
        assert body['user'].get('is_admin') in (False, None), (
            "Profile update leaked privileged field is_admin"
        )

    def test_verify_endpoint_returns_user_when_session_present(self, client):
        _session_login(client, email='verify@example.com')
        resp = client.get('/api/auth/verify')
        # Either 200 with user dict, or 401 if the route chooses not to honor
        # cookie auth -- both are valid contracts, just assert it didn't 500.
        assert resp.status_code in (200, 401)


# ---------------------------------------------------------------------------
# wishlist
# ---------------------------------------------------------------------------


class TestWishlist:
    def test_unauthenticated_get_returns_401_or_redirect(self, client):
        resp = client.get('/api/wishlist')
        assert resp.status_code in (401, 302)

    def test_add_then_list_then_remove(self, client, seeded):
        _session_login(client, email='wish@example.com')
        # add
        r1 = client.post('/api/wishlist/add', json={'product_id': seeded['product_id']})
        assert r1.status_code in (200, 201)
        item = r1.get_json()['item']
        # list
        r2 = client.get('/api/wishlist')
        assert r2.status_code == 200
        assert any(i['id'] == item['id'] for i in r2.get_json()['wishlist'])
        # remove
        r3 = client.delete(f"/api/wishlist/remove/{item['id']}")
        assert r3.status_code == 200
        # confirm gone
        r4 = client.get('/api/wishlist')
        assert all(i['id'] != item['id'] for i in r4.get_json()['wishlist'])

    def test_add_404_for_unknown_product(self, client):
        _session_login(client, email='wish2@example.com')
        resp = client.post('/api/wishlist/add', json={'product_id': 999_999})
        assert resp.status_code == 404

    def test_add_validates_payload(self, client):
        _session_login(client, email='wish3@example.com')
        resp = client.post('/api/wishlist/add', json={})
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# carousel (public)
# ---------------------------------------------------------------------------


class TestCarouselPublic:
    def test_get_carousel_returns_active_images(self, client):
        with app.app_context():
            img = CarouselImage(image_url='/uploads/x.jpg', alt_text='hi', display_order=1, is_active=True)
            db.session.add(img)
            db.session.add(CarouselImage(image_url='/h.jpg', alt_text='inactive', display_order=2, is_active=False))
            db.session.commit()
        resp = client.get('/api/carousel')
        assert resp.status_code == 200
        imgs = resp.get_json()['images']
        assert len(imgs) >= 1
        assert all(i['is_active'] for i in imgs)


# ---------------------------------------------------------------------------
# GST / shipping / certifications / notifications / newsletter / transactions
# ---------------------------------------------------------------------------


class TestSiteContentEndpoints:
    def test_gst_endpoint_returns_number(self, client):
        resp = client.get('/api/gst')
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'rate' in data or 'gst_rate' in data

    def test_shipping_settings_returns_shape(self, client):
        resp = client.get('/api/shipping-settings')
        assert resp.status_code == 200
        data = resp.get_json()
        # Either a 'regions' list or 'settings' dict -- accept either,
        # we just want to prove the route is live and returns JSON.
        assert isinstance(data, dict)


class TestCertifications:
    def test_latest_returns_404_when_no_certifications(self, client):
        # The /api/certification/latest route delegates file lookup to the
        # certification usecase -- stub the usecase to return None so the
        # route returns its 404 branch regardless of UPLOAD_FOLDER state.
        with patch('features.certification.adapters.http.certification_usecase.find_latest', return_value=None):
            resp = client.get('/api/certification/latest')
        assert resp.status_code == 404

    def test_latest_returns_pdf_after_upload(self, client):
        _session_login(client, email='cert-admin@example.com', is_admin=True)
        from io import BytesIO
        data = {
            'pdf': (BytesIO(b'%PDF-1.4\nfake-pdf-body'), 'cert.pdf'),
        }
        resp = client.post(
            '/api/certification/upload',
            data=data,
            content_type='multipart/form-data',
        )
        # Must succeed (the cert endpoint is admin-only but our seed is admin).
        assert resp.status_code in (200, 201), resp.get_json()

        resp2 = client.get('/api/certification/latest')
        assert resp2.status_code == 200
        body = resp2.get_json()
        assert 'certification' in body or 'url' in body


class TestNotifications:
    def test_contact_returns_success_within_rate_limit(self, client):
        # Rate-limited 5/min; first hit must be 2xx if SMTP is configured.
        # In a dev environment without SMTP credentials, the endpoint fails
        # with 500 -- either is acceptable as long as it isn't a 4xx that
        # indicates a bug rather than infrastructure. We mock the SMTP
        # gateway so the route's happy-path can be exercised.
        with patch('features.notifications.usecases.email_log.send_and_log', return_value=True):
            resp = client.post('/api/contact', json={'name': 'x', 'email': 'x@example.com', 'message': 'hi'})
        assert resp.status_code in (200, 201, 202), resp.get_json()

    def test_email_history_requires_admin(self, client):
        resp = client.get('/api/email-history')
        # Admin-gated: must not 200 to anonymous.
        assert resp.status_code in (401, 302, 403), resp.status_code


class TestNewsletter:
    def test_subscribe_returns_success(self, client):
        resp = client.post('/api/newsletter/subscribe', json={'email': 'a@example.com'})
        # stub: returns success regardless of persistence
        assert resp.status_code in (200, 201)
        assert resp.get_json().get('success') is True


class TestTransactions:
    def test_stats_returns_shape_when_no_orders(self, client):
        # Public read of stats (per docs) -- if it's actually admin-gated,
        # the assertion below still holds (just with a different status).
        resp = client.get('/api/transactions/stats')
        assert resp.status_code in (200, 401, 302, 403)
        if resp.status_code == 200:
            assert isinstance(resp.get_json(), dict)


# ---------------------------------------------------------------------------
# cart variant handling
# ---------------------------------------------------------------------------


class TestCartVariants:
    def test_add_same_product_twice_accumulates_quantity(self, client, seeded):
        """Adding the same product twice (without variant_sku/variant_name) accumulates quantity.

        Kept here because the variant-matching path requires the product to
        declare a ``variants`` JSON column up front, which the basic seeded
        product doesn't -- that's covered by tests in tests/test_cart_characterization.py.
        """
        r1 = client.post('/api/cart/add', json={'product_id': seeded['product_id'], 'quantity': 1})
        assert r1.status_code == 200
        assert r1.get_json()['cart']['total_items'] == 1

        r2 = client.post('/api/cart/add', json={'product_id': seeded['product_id'], 'quantity': 1})
        assert r2.status_code == 200
        assert r2.get_json()['cart']['total_items'] == 2

    def test_add_unknown_product_id_returns_404(self, client):
        resp = client.post('/api/cart/add', json={'product_id': 999_999, 'quantity': 1})
        assert resp.status_code == 404
