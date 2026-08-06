"""
Characterization test for POST /api/transactions (manual admin transaction
entry) -- no prior pytest coverage existed (test_customer_weight_fix.py has
no test_* functions so pytest never collects it; it only exercises the GET
branch as a standalone script anyway). Pins current behavior before feature
10 of the refactor plan updates this route's internals to call the new
orders domain ops instead of constructing Order/OrderItem inline (a dedup
step explicitly called for by the plan) -- the route itself stays in app.py
until feature 11 (reporting), but its Order-row-construction logic is being
touched now, so it needs a regression net now.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, User, Order, OrderItem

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


class TestManualTransactionEntry:
    def test_requires_admin(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        with app.test_client() as client:
            with app.app_context():
                db.drop_all()
                db.create_all()
            resp = client.post('/api/transactions', json={})
            assert resp.status_code == 401

    def test_creates_order_with_defaults(self, admin_client):
        resp = admin_client.post('/api/transactions', json={
            'customerName': 'Walk-in Customer', 'total': 250.0,
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data['message'] == 'Transaction created successfully'
        assert 'id' in data

        with app.app_context():
            order = Order.query.filter_by(order_number=data['id']).first()
            assert order is not None
            assert order.status == 'pending'
            assert order.payment_method == 'Cash'
            assert order.email == 'manual@transaction.local'
            assert float(order.subtotal) == 250.0
            assert float(order.total_amount) == 250.0
            assert order.shipping_address['first_name'] == 'Walk-in Customer'

    def test_uses_provided_id_as_order_number(self, admin_client):
        resp = admin_client.post('/api/transactions', json={'id': 'CUSTOM-ID-1', 'total': 10})
        assert resp.status_code == 201
        assert resp.get_json()['id'] == 'CUSTOM-ID-1'

    def test_creates_order_item_when_items_provided(self, admin_client):
        resp = admin_client.post('/api/transactions', json={
            'total': 99.5, 'items': '2x Wildflower Honey 500g', 'weightClass': '1KG',
        })
        assert resp.status_code == 201
        order_number = resp.get_json()['id']

        with app.app_context():
            order = Order.query.filter_by(order_number=order_number).first()
            items = OrderItem.query.filter_by(order_id=order.id).all()
            assert len(items) == 1
            assert items[0].product_name == '2x Wildflower Honey 500g'
            assert items[0].product_sku == '1KG'
            assert items[0].quantity == 1
            assert float(items[0].price) == 99.5
            assert items[0].product_id == 1

    def test_no_item_created_when_items_absent(self, admin_client):
        resp = admin_client.post('/api/transactions', json={'total': 5})
        assert resp.status_code == 201
        order_number = resp.get_json()['id']
        with app.app_context():
            order = Order.query.filter_by(order_number=order_number).first()
            assert OrderItem.query.filter_by(order_id=order.id).count() == 0

    def test_default_weight_sku_is_manual(self, admin_client):
        resp = admin_client.post('/api/transactions', json={'total': 10, 'items': 'Some item'})
        order_number = resp.get_json()['id']
        with app.app_context():
            order = Order.query.filter_by(order_number=order_number).first()
            item = OrderItem.query.filter_by(order_id=order.id).first()
            assert item.product_sku == 'MANUAL'
