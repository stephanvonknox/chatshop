"""
Characterization tests for wishlist routes -- no prior coverage existed at
all. Pins current behavior before the wishlist feature migration (refactor
plan, Phase 1, feature 6).
"""
import sys
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, User, Product, WishlistItem

sys.path.insert(0, str(Path(__file__).parent))
from conftest import login_as_admin


@pytest.fixture
def user_client():
    """login_as_admin just creates+authenticates a user; login_required only
    cares that someone is logged in, not is_admin, so it's fine to reuse here."""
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


def _seed_product(sku='SKU1', slug='test-honey', price=100.0):
    product = Product(sku=sku, name='Test Honey', slug=slug, price=price)
    db.session.add(product)
    db.session.commit()
    return product


class TestWishlistAuth:
    def test_get_requires_login(self, anon_client):
        assert anon_client.get('/api/wishlist').status_code == 401

    def test_add_requires_login(self, anon_client):
        assert anon_client.post('/api/wishlist/add', json={'product_id': 1}).status_code == 401

    def test_remove_requires_login(self, anon_client):
        assert anon_client.delete('/api/wishlist/remove/1').status_code == 401


class TestWishlistFlow:
    def test_empty_wishlist(self, user_client):
        resp = user_client.get('/api/wishlist')
        assert resp.status_code == 200
        assert resp.get_json()['wishlist'] == []

    def test_add_missing_product_id_returns_400(self, user_client):
        resp = user_client.post('/api/wishlist/add', json={})
        assert resp.status_code == 400

    def test_add_nonexistent_product_returns_404(self, user_client):
        resp = user_client.post('/api/wishlist/add', json={'product_id': 999999})
        assert resp.status_code == 404

    def test_add_then_list_then_remove(self, user_client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id

        add_resp = user_client.post('/api/wishlist/add', json={'product_id': product_id})
        assert add_resp.status_code == 201
        item = add_resp.get_json()['item']
        assert item['product']['id'] == product_id

        list_resp = user_client.get('/api/wishlist')
        assert list_resp.status_code == 200
        assert len(list_resp.get_json()['wishlist']) == 1

        item_id = item['id']
        remove_resp = user_client.delete(f'/api/wishlist/remove/{item_id}')
        assert remove_resp.status_code == 200

        list_resp2 = user_client.get('/api/wishlist')
        assert list_resp2.get_json()['wishlist'] == []

    def test_add_duplicate_returns_200_not_201(self, user_client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id

        first = user_client.post('/api/wishlist/add', json={'product_id': product_id})
        assert first.status_code == 201

        second = user_client.post('/api/wishlist/add', json={'product_id': product_id})
        assert second.status_code == 200
        assert second.get_json()['message'] == 'Product already in wishlist'

    def test_remove_nonexistent_item_returns_404(self, user_client):
        resp = user_client.delete('/api/wishlist/remove/999999')
        assert resp.status_code == 404

    def test_remove_another_users_item_returns_404(self, user_client):
        """A wishlist item scoped to a different user_id must not be removable."""
        with app.app_context():
            product = _seed_product()
            other_user = User(email='other@example.com', first_name='O', last_name='U',
                               password_hash=generate_password_hash('x'))
            db.session.add(other_user)
            db.session.commit()
            item = WishlistItem(user_id=other_user.id, product_id=product.id)
            db.session.add(item)
            db.session.commit()
            item_id = item.id

        resp = user_client.delete(f'/api/wishlist/remove/{item_id}')
        assert resp.status_code == 404
