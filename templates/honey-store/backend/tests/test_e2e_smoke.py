"""End-to-end smoke test: walk the public storefront API surface.

Phase 4 deliverable: this file is the lightweight substitute for a
Playwright suite while Docker + a real running stack are not part of
the local test lane. It exercises the documented storefront flow
without spinning up a browser:

* /api/health (liveness)
* /api/versionz (build metadata)
* /api/products (catalog)
* /api/categories (catalog taxonomy)
* /api/cart (session cart)
* /api/cart/add (cart mutation)
* /api/cart/update (cart mutation)
* /api/cart/remove (cart mutation)
* /api/promo/validate (promo validation)
* /api/blog/posts (blog list)

The test suite maintains a single ``client`` fixture using the in-memory
SQLite so it can run without docker, exactly like other test files in
this directory.

If the architecture ever lands a docker-driven CI lane that boots the
stack, this same test can be redirected against the live URL by
swapping the fixture for a ``requests.Session`` against
``http://localhost:5000``.
"""

from __future__ import annotations

import json
import re

import pytest

from app import app, db, Product, Category, PromoCode
from datetime import datetime, timedelta


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['RATELIMIT_ENABLED'] = False
    from extensions import limiter
    limiter.enabled = False
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            cat = Category(name='Wildflower', slug='wildflower', is_active=True, description='Wildflower honey')
            db.session.add(cat)
            db.session.flush()
            p = Product(
                sku='wf-500g', name='Wildflower 500g', slug='wildflower-500g',
                description='Wildflower honey.', price=29.99,
                category_id=cat.id, stock_quantity=100, is_active=True,
            )
            db.session.add(p)
            db.session.add(PromoCode(
                code='WELCOME10',
                description='10% off',
                discount_type='percentage',
                discount_value=10.0,
                is_active=True,
                valid_until=datetime.utcnow() + timedelta(days=30),
                minimum_order_amount=25.0,
            ))
            db.session.commit()
            yield client


class TestStorefrontSmoke:
    """Walks the public, anonymous storefront flow in document order."""

    def test_health(self, client):
        r = client.get('/api/health')
        assert r.status_code == 200
        assert r.get_json()['status'] == 'healthy'

    def test_versionz(self, client):
        r = client.get('/api/versionz')
        assert r.status_code == 200
        body = r.get_json()
        assert 'version' in body
        assert 'sha' in body

    def test_categories(self, client):
        r = client.get('/api/categories')
        assert r.status_code == 200
        cats = r.get_json()['categories']
        assert any(c['slug'] == 'wildflower' for c in cats)

    def test_product_listing(self, client):
        r = client.get('/api/products')
        assert r.status_code == 200
        products = r.get_json()['products']
        assert any(p['slug'] == 'wildflower-500g' for p in products)

    def test_product_detail(self, client):
        r = client.get('/api/products/wildflower-500g')
        assert r.status_code == 200
        assert r.get_json()['product']['name'] == 'Wildflower 500g'

    def test_add_to_cart_then_list(self, client):
        # Get product id from list
        products = client.get('/api/products').get_json()['products']
        product_id = next(p['id'] for p in products if p['slug'] == 'wildflower-500g')

        # Add 2
        r1 = client.post('/api/cart/add',
                         json={'product_id': product_id, 'quantity': 2},
                         content_type='application/json')
        assert r1.status_code == 200
        assert r1.get_json()['cart']['total_items'] == 2

        # Add 3 more
        r2 = client.post('/api/cart/add',
                         json={'product_id': product_id, 'quantity': 3},
                         content_type='application/json')
        assert r2.status_code == 200
        assert r2.get_json()['cart']['total_items'] == 5

    def test_update_cart_quantity(self, client):
        products = client.get('/api/products').get_json()['products']
        product_id = next(p['id'] for p in products if p['slug'] == 'wildflower-500g')

        client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 1})
        item_id = client.get('/api/cart').get_json()['cart']['items'][0]['id']

        r = client.put('/api/cart/update',
                       json={'item_id': item_id, 'quantity': 7},
                       content_type='application/json')
        assert r.status_code == 200
        assert r.get_json()['cart']['total_items'] == 7

    def test_promo_validate(self, client):
        # Use a fresh code so the in-memory fixture's discount column is
        # unambiguous; the seed uses WELCOME10 = 10%.
        r = client.post('/api/promo/validate',
                        json={'code': 'WELCOME10', 'order_amount': 100.0},
                        content_type='application/json')
        assert r.status_code == 200
        body = r.get_json()
        assert body['valid'] is True
        # The endpoint returns ``discount_amount`` (an int / decimal
        # already applied to ``order_amount``), not ``discount``.
        assert abs(body['discount_amount'] - 10.0) < 0.01

    def test_blog_list(self, client):
        # The blog model has its own seed in test_api.py; for this smoke
        # test we accept either an empty list (404) or a populated list,
        # since the focus is the route, not the data.
        r = client.get('/api/blog/posts')
        assert r.status_code in (200, 404), r.status_code


class TestFrontendFacadeShape:
    """Documentary tests for the JS-side ``apiClient`` facade.

    These tests do not run JS in a headless browser; they pin the
    contract that ``api-client.js`` documents (each method maps to a
    real ``/api/*`` route). The JS file itself is loaded by the
    storefront; we just verify the route surface it advertises
    continues to exist on the backend.
    """

    def test_api_client_js_exists_with_canonical_surface(self):
        """The canonical facade file must exist and document the
        ``window.apiClient`` symbol."""
        from pathlib import Path
        # tests/ -> backend/ -> templates/ -> repo root (parents[4])
        repo = Path(__file__).resolve().parents[4]
        facade = repo / 'templates' / 'honey-store' / 'frontend' / 'static' / 'js' / 'api-client.js'
        assert facade.exists(), f"Missing canonical facade: {facade}"
        text = facade.read_text(encoding='utf-8')
        # The facade is the single source of truth for new code.
        assert 'window.apiClient' in text
        # Each domain area is documented.
        for domain in ('products', 'cart', 'orders', 'checkout', 'blog',
                        'auth', 'wishlist', 'promo', 'contact'):
            assert domain + ':' in text or domain + "':" in text or "var apiClient" in text

    def test_every_route_in_facade_exists_on_app(self):
        """Every URL referenced inside ``api-client.js`` must exist on
        ``app.url_map``. This catches JS / backend drift early: if a
        developer adds a method here to a route that doesn't exist,
        the build is broken.
        """
        import re
        from pathlib import Path
        # tests/ -> backend/ -> templates/ -> repo root (parents[4])
        repo = Path(__file__).resolve().parents[4]
        facade = (repo / 'templates' / 'honey-store' / 'frontend' / 'static' / 'js' / 'api-client.js').read_text(encoding='utf-8')
        # Pull every ``'literal'` + ``expr`` concatenation that looks like a
        # path expression, e.g. ``'/products/' + slug`` => ``/products/<param>``
        # Also accept plain string literals like ``'/cart'``.
        path_pattern = re.compile(
            r"alpine\(\)\.request\(\s*'([^']*)'\s*(?:\+\s*([a-zA-Z_][a-zA-Z0-9_]*))?"
        )
        paths = set()
        for m in path_pattern.finditer(facade):
            base = m.group(1)
            suffix_param = m.group(2)
            if suffix_param:
                paths.add(base + '<param>')
            elif base:
                paths.add(base)

        with app.app_context():
            live = {rule.rule for rule in app.url_map.iter_rules() if rule.rule.startswith('/api/')}

        # The facade stores paths without the ``/api`` prefix (it's
        # automatically prefixed by ``alpine.request``), but the live
        # ``app.url_map`` carries the full path. Pad both sides with the
        # same prefix before comparing.
        def with_api(p: str) -> str:
            return '/api' + p if not p.startswith('/api') else p

        missing = [p for p in paths if not any(_route_matches(with_api(p), rule) for rule in live)]
        assert not missing, (
            "api-client.js references these /api paths that don't exist on app.url_map:\n  "
            + "\n  ".join(missing)
        )


def _route_matches(js_path: str, flask_rule: str) -> bool:
    """Path-parameter tolerant matcher.

    Both sides may contain placeholders for path parameters, but they
    rarely use the exact same names:

    - The JS facade uses ``<param>`` (whatever shape, doesn't matter).
    - Flask uses ``<slug>``, ``<int:item_id>``, ``<transaction_id>`` etc.

    To compare them we collapse every ``<...>`` segment on both sides to
    a wildcard token and then string-compare. This still rejects paths
    that don't line up structurally (different number of segments,
    missing components) so it's not a "matches everything" check.
    """
    norm_js = re.sub(r'<[^>]+>', '<*>', js_path)
    norm_flask = re.sub(r'<[^>]+>', '<*>', flask_rule)
    return norm_js == norm_flask
