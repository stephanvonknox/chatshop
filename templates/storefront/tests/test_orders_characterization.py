"""
Characterization tests for order routes not already covered by
backend/tests/test_api.py::TestOrderEndpoints (POST /api/orders happy/empty-cart
paths). Pins current behavior before the orders feature migration (refactor
plan, Phase 1, feature 10): GET /api/orders/<order_number>, POST /api/orders/cod,
GET /api/admin/orders, PUT /api/admin/orders/<id>/status.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, User, Category, Product, Order

sys.path.insert(0, str(Path(__file__).parent))
from conftest import login_as_admin


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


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


def _seed_product(sku='SKU1', price=100.0, stock=10):
    cat = Category(name='Goods', slug='goods')
    db.session.add(cat)
    db.session.flush()
    product = Product(sku=sku, name='Test Goods', slug='test-goods-' + sku, price=price,
                       category_id=cat.id, stock_quantity=stock)
    db.session.add(product)
    db.session.commit()
    return product


class TestGetOrder:
    def test_get_nonexistent_order_returns_404(self, client):
        resp = client.get('/api/orders/NOPE12345')
        assert resp.status_code == 404

    def test_get_existing_order(self, client):
        with app.app_context():
            order = Order(order_number='AG-TEST-1', email='x@example.com', subtotal=10, total_amount=10)
            db.session.add(order)
            db.session.commit()
        resp = client.get('/api/orders/AG-TEST-1')
        assert resp.status_code == 200
        data = resp.get_json()['order']
        assert data['order_number'] == 'AG-TEST-1'
        assert data['email'] == 'x@example.com'
        assert data['items'] == []


class TestCodOrder:
    def test_missing_amount_returns_400(self, client):
        resp = client.post('/api/orders/cod', json={})
        assert resp.status_code == 400

    def test_creates_order_with_items(self, client):
        with app.app_context():
            product = _seed_product()
            product_id = product.id

        resp = client.post('/api/orders/cod', json={
            'amount': 199.0,
            'email': 'cod@example.com',
            'order_details': {
                'subtotal': 199.0, 'total': 199.0, 'gst_amount': 10.0, 'shipping_fee': 5.0,
                'items': [{'product_id': product_id, 'name': 'Test Goods', 'sku': 'SKU1',
                           'quantity': 2, 'price': 99.5}],
                'shipping': {'city': 'Denver'},
            },
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['payment_method'] == 'COD'
        assert 'transactionId' in data

        with app.app_context():
            order = Order.query.filter_by(order_number=data['order_number']).first()
            assert order is not None
            assert order.status == 'confirmed'
            assert order.payment_method == 'COD'
            assert order.payment_status == 'pending'
            assert float(order.tax_amount) == 10.0
            assert float(order.shipping_amount) == 5.0
            assert len(order.items) == 1
            assert order.items[0].quantity == 2

    def test_skips_item_with_unknown_product(self, client):
        resp = client.post('/api/orders/cod', json={
            'amount': 50.0,
            'order_details': {'total': 50.0, 'items': [{'product_id': 999999, 'name': 'Ghost', 'quantity': 1}]},
        })
        assert resp.status_code == 200
        data = resp.get_json()
        with app.app_context():
            order = Order.query.filter_by(order_number=data['order_number']).first()
            assert len(order.items) == 0

    def test_uses_provided_order_id_as_order_number(self, client):
        resp = client.post('/api/orders/cod', json={'amount': 20.0, 'order_id': 'MYCUSTOMID'})
        assert resp.status_code == 200
        assert resp.get_json()['order_number'] == 'MYCUSTOMID'


class TestAdminOrders:
    def test_requires_admin(self, client):
        resp = client.get('/api/admin/orders')
        assert resp.status_code == 401

    def test_lists_orders_paginated(self, admin_client):
        with app.app_context():
            for i in range(3):
                db.session.add(Order(order_number=f'AG-{i}', email='a@example.com', subtotal=1, total_amount=1))
            db.session.commit()
        resp = admin_client.get('/api/admin/orders?per_page=2')
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data['orders']) == 2
        assert data['pagination']['total'] == 3

    def test_filters_by_status(self, admin_client):
        with app.app_context():
            db.session.add(Order(order_number='AG-A', email='a@example.com', subtotal=1, total_amount=1,
                                  status='pending'))
            db.session.add(Order(order_number='AG-B', email='b@example.com', subtotal=1, total_amount=1,
                                  status='delivered'))
            db.session.commit()
        resp = admin_client.get('/api/admin/orders?status=delivered')
        data = resp.get_json()
        assert len(data['orders']) == 1
        assert data['orders'][0]['order_number'] == 'AG-B'

    def test_searches_by_order_number_or_email(self, admin_client):
        with app.app_context():
            db.session.add(Order(order_number='AG-FINDME', email='nobody@example.com', subtotal=1, total_amount=1))
            db.session.add(Order(order_number='AG-OTHER', email='other@example.com', subtotal=1, total_amount=1))
            db.session.commit()
        resp = admin_client.get('/api/admin/orders?search=findme')
        data = resp.get_json()
        assert len(data['orders']) == 1
        assert data['orders'][0]['order_number'] == 'AG-FINDME'


class TestUpdateOrderStatus:
    def test_requires_admin(self, client):
        resp = client.put('/api/admin/orders/1/status', json={'status': 'shipped'})
        assert resp.status_code == 401

    def test_invalid_status_returns_400(self, admin_client):
        with app.app_context():
            order = Order(order_number='AG-X', email='a@example.com', subtotal=1, total_amount=1)
            db.session.add(order)
            db.session.commit()
            order_id = order.id
        resp = admin_client.put(f'/api/admin/orders/{order_id}/status', json={'status': 'bogus'})
        assert resp.status_code == 400

    def test_nonexistent_order_returns_404(self, admin_client):
        resp = admin_client.put('/api/admin/orders/999999/status', json={'status': 'shipped'})
        assert resp.status_code == 404

    def test_updates_status(self, admin_client):
        with app.app_context():
            order = Order(order_number='AG-Y', email='a@example.com', subtotal=1, total_amount=1)
            db.session.add(order)
            db.session.commit()
            order_id = order.id
        resp = admin_client.put(f'/api/admin/orders/{order_id}/status', json={'status': 'shipped'})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['order']['status'] == 'shipped'
