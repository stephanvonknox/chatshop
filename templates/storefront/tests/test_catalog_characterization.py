"""
Characterization tests for catalog routes/computed fields not already covered
by backend/tests/test_api.py (public products/categories/reviews) or
tests/test_categories_admin.py (admin category CRUD) / tests/test_product_edit_dialog.py
(admin product field updates). Pins behavior before the catalog feature
migration (refactor plan, Phase 1, feature 5) -- especially Product's
average_rating/review_count/is_in_stock/is_low_stock/effective_stock_quantity
properties and get_default_variant(), which move off the anemic model here.
"""
import sys
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, User, Category, Product, Review

sys.path.insert(0, str(Path(__file__).parent))
from conftest import login_as_admin


@pytest.fixture
def admin_client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            login_as_admin(client, db, User)
            yield client


@pytest.fixture
def anon_client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


def _seed_category(name='Goods', slug='goods', **extra):
    cat = Category(name=name, slug=slug, **extra)
    db.session.add(cat)
    db.session.commit()
    return cat


def _seed_product(sku='SKU1', name='Test Goods', slug='test-goods', price=100.0, **extra):
    product = Product(sku=sku, name=name, slug=slug, price=price, **extra)
    db.session.add(product)
    db.session.commit()
    return product


class TestProductComputedFields:
    def test_average_rating_and_review_count(self, anon_client):
        with app.app_context():
            u = User(email='u@example.com', first_name='A', last_name='B',
                     password_hash=generate_password_hash('x'))
            db.session.add(u)
            db.session.commit()
            product = _seed_product()
            db.session.add(Review(product_id=product.id, user_id=u.id, rating=4))
            db.session.add(Review(product_id=product.id, user_id=u.id, rating=2))
            db.session.commit()
            product_id = product.id

        resp = anon_client.get('/api/products/test-goods')
        assert resp.status_code == 200
        p = resp.get_json()['product']
        assert p['average_rating'] == 3.0
        assert p['review_count'] == 2

    def test_stock_flags_no_variants(self, anon_client):
        with app.app_context():
            _seed_product(sku='LOW1', slug='low-stock', stock_quantity=3, low_stock_threshold=10)
            _seed_product(sku='OUT1', slug='out-of-stock', stock_quantity=0)

        low = anon_client.get('/api/products/low-stock').get_json()['product']
        assert low['is_in_stock'] is True
        assert low['is_low_stock'] is True

        out = anon_client.get('/api/products/out-of-stock').get_json()['product']
        assert out['is_in_stock'] is False

    def test_effective_stock_quantity_sums_variants(self, anon_client):
        with app.app_context():
            _seed_product(
                sku='VAR1', slug='variant-product', stock_quantity=999,
                variants=[{'sku': 'V1', 'stock_quantity': 5}, {'sku': 'V2', 'stock_quantity': 7}],
            )
        p = anon_client.get('/api/products/variant-product').get_json()['product']
        assert p['stock_quantity'] == 12  # sum of variants, not the raw column

    def test_default_variant(self, anon_client):
        with app.app_context():
            _seed_product(
                sku='VAR2', slug='default-variant-product',
                variants=[{'sku': 'A', 'is_default': False}, {'sku': 'B', 'is_default': True}],
            )
        p = anon_client.get('/api/products/default-variant-product').get_json()['product']
        assert p['default_variant']['sku'] == 'B'


class TestReviewValidation:
    # Reviews now require login (see docs/API.md Known gaps -- previously
    # anonymous and always hardcoded to user_id=1). These tests exercise
    # validation logic, so they authenticate first rather than becoming
    # accidental auth tests; auth-rejection itself is covered separately
    # in backend/tests/test_api.py::test_add_product_review_requires_login.
    def test_missing_field_returns_400(self, admin_client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id
        resp = admin_client.post(f'/api/products/{product_id}/reviews', json={'rating': 5, 'title': 'x'})
        assert resp.status_code == 400

    def test_invalid_rating_returns_400(self, admin_client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id
        resp = admin_client.post(
            f'/api/products/{product_id}/reviews',
            json={'rating': 6, 'title': 'x', 'comment': 'y'},
        )
        assert resp.status_code == 400

    def test_nonexistent_product_returns_404(self, admin_client):
        resp = admin_client.post('/api/products/999999/reviews', json={'rating': 5, 'title': 'x', 'comment': 'y'})
        assert resp.status_code == 404


class TestAdminProducts:
    def test_requires_admin_auth(self, anon_client):
        resp = anon_client.get('/api/admin/products')
        assert resp.status_code == 401

    def test_list_includes_inactive(self, admin_client):
        with app.app_context():
            _seed_product(sku='ACTIVE1', slug='active-1', is_active=True)
            _seed_product(sku='INACTIVE1', slug='inactive-1', is_active=False)
        resp = admin_client.get('/api/admin/products')
        assert resp.status_code == 200
        assert resp.get_json()['pagination']['total'] == 2

    def test_create_auto_generates_sku_and_slug(self, admin_client):
        resp = admin_client.post('/api/admin/products', json={'name': 'New Goods Jar', 'price': 250})
        assert resp.status_code == 201
        product = resp.get_json()['product']
        assert product['sku']
        assert product['slug'] == 'new-goods-jar'

    def test_create_missing_required_field_returns_400(self, admin_client):
        resp = admin_client.post('/api/admin/products', json={'name': 'X'})
        assert resp.status_code == 400

    def test_delete_is_soft_delete(self, admin_client):
        with app.app_context():
            product = _seed_product(sku='DEL1', slug='to-delete')
            product_id = product.id
        resp = admin_client.delete(f'/api/admin/products/{product_id}')
        assert resp.status_code == 200
        with app.app_context():
            p = Product.query.get(product_id)
            assert p is not None  # not actually removed
            assert p.is_active is False

    def test_update_404_for_missing_id(self, admin_client):
        resp = admin_client.put('/api/admin/products/999999', json={'name': 'x'})
        assert resp.status_code == 404


class TestAdminCategoryDeleteBlockedByProducts:
    def test_delete_blocked_when_active_products_exist(self, admin_client):
        with app.app_context():
            cat = _seed_category()
            _seed_product(sku='CATP1', slug='cat-product', category_id=cat.id, is_active=True)
            cat_id = cat.id
        resp = admin_client.delete(f'/api/admin/categories/{cat_id}')
        assert resp.status_code == 400
