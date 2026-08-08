"""
Characterization tests for cart routes/behaviors not already covered by
backend/tests/test_api.py::TestCartEndpoints (get/add/update/remove/clear
happy paths). Pins current behavior before the cart feature migration
(refactor plan, Phase 1, feature 7) -- variant selection, stock validation,
quantity accumulation on repeat add, zero-quantity-removes-item, and the
no-active-session edge cases.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, Product

sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


def _seed_product(sku='SKU1', slug='test-goods', price=100.0, stock_quantity=10, variants=None):
    product = Product(sku=sku, name='Test Goods', slug=slug, price=price,
                       stock_quantity=stock_quantity, variants=variants)
    db.session.add(product)
    db.session.commit()
    return product


class TestNoSessionEdgeCases:
    def test_update_without_session_returns_400(self, client):
        resp = client.put('/api/cart/update', json={'item_id': 1, 'quantity': 1})
        assert resp.status_code == 400

    def test_remove_without_session_returns_400(self, client):
        resp = client.delete('/api/cart/remove/1')
        assert resp.status_code == 400

    def test_clear_without_session_returns_400(self, client):
        resp = client.delete('/api/cart/clear')
        assert resp.status_code == 400


class TestStockValidation:
    def test_add_insufficient_stock_returns_400(self, client):
        with app.app_context():
            product = _seed_product(stock_quantity=2)
            product_id = product.id
        resp = client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 5})
        assert resp.status_code == 400

    def test_add_invalid_quantity_type_returns_400(self, client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id
        resp = client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 'two'})
        assert resp.status_code == 400

    def test_add_zero_quantity_returns_400(self, client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id
        resp = client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 0})
        assert resp.status_code == 400


class TestQuantityAccumulation:
    def test_adding_same_product_twice_accumulates_quantity(self, client):
        with app.app_context():
            product = _seed_product(stock_quantity=10)
            product_id = product.id
        client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 2})
        resp = client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 3})
        assert resp.status_code == 200
        assert resp.get_json()['cart']['total_items'] == 5

    def test_update_to_zero_quantity_removes_item(self, client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id
        add_resp = client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 1})
        item_id = add_resp.get_json()['cart']['items'][0]['id']

        resp = client.put('/api/cart/update', json={'item_id': item_id, 'quantity': 0})
        assert resp.status_code == 200
        assert resp.get_json()['cart']['total_items'] == 0


class TestVariants:
    def test_add_with_matching_variant_sku_uses_variant_price_and_stock(self, client):
        with app.app_context():
            product = _seed_product(
                price=100.0, stock_quantity=999,
                variants=[{'sku': 'V-500G', 'price': 55.0, 'stock_quantity': 3, 'weight': '500g'}],
            )
            product_id = product.id
        resp = client.post('/api/cart/add', json={
            'product_id': product_id, 'quantity': 1, 'variant_sku': 'V-500G',
        })
        assert resp.status_code == 200
        item = resp.get_json()['cart']['items'][0]
        assert item['price'] == 55.0
        assert item['variant_sku'] == 'V-500G'

    def test_add_with_unknown_variant_sku_returns_404(self, client):
        with app.app_context():
            product = _seed_product(variants=[{'sku': 'REAL-SKU', 'price': 10, 'stock_quantity': 5}])
            product_id = product.id
        resp = client.post('/api/cart/add', json={
            'product_id': product_id, 'quantity': 1, 'variant_sku': 'FAKE-SKU',
        })
        assert resp.status_code == 404

    def test_add_variant_insufficient_stock_returns_400(self, client):
        with app.app_context():
            product = _seed_product(
                stock_quantity=999,
                variants=[{'sku': 'LOW-STOCK', 'price': 10, 'stock_quantity': 1}],
            )
            product_id = product.id
        resp = client.post('/api/cart/add', json={
            'product_id': product_id, 'quantity': 5, 'variant_sku': 'LOW-STOCK',
        })
        assert resp.status_code == 400

    def test_same_product_different_variants_are_separate_line_items(self, client):
        with app.app_context():
            product = _seed_product(stock_quantity=999, variants=[
                {'sku': 'V1', 'price': 10, 'stock_quantity': 10},
                {'sku': 'V2', 'price': 20, 'stock_quantity': 10},
            ])
            product_id = product.id
        client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 1, 'variant_sku': 'V1'})
        resp = client.post('/api/cart/add', json={'product_id': product_id, 'quantity': 1, 'variant_sku': 'V2'})
        assert resp.status_code == 200
        assert len(resp.get_json()['cart']['items']) == 2
