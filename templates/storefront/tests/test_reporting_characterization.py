"""
Characterization tests for reporting routes that had zero prior pytest
coverage: GET /api/admin/stats, GET /api/transactions, PUT
/api/transactions/<id>/attend, PUT /api/transactions/<id>/status, DELETE
/api/transactions/<id>, GET /api/transactions/stats. Written against the
post-migration code (refactor plan, Phase 1, feature 11) since these routes
had no pre-existing test to characterize against beforehand; verified against
a careful line-by-line read of the original app.py implementations being
replaced, to catch any behavior drift the migration might have introduced.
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


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


def _seed_order(order_number, status='confirmed', payment_method='PhonePe', total=100.0, **extra):
    order = Order(order_number=order_number, email='x@example.com', status=status,
                   payment_method=payment_method, subtotal=total, total_amount=total, **extra)
    db.session.add(order)
    db.session.commit()
    return order


class TestAdminStats:
    def test_requires_admin(self, client):
        assert client.get('/api/admin/stats').status_code == 401

    def test_empty_shape(self, admin_client):
        resp = admin_client.get('/api/admin/stats')
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['stats']['total_orders'] == 0
        assert data['stats']['avg_order_value'] == 0
        assert data['recent_orders'] == []
        assert data['low_stock_products'] == []
        assert len(data['monthly_revenue']) == 12

    def test_counts_and_revenue(self, admin_client):
        with app.app_context():
            _seed_order('AG-1', total=50.0)
            _seed_order('AG-2', total=150.0)
        resp = admin_client.get('/api/admin/stats')
        data = resp.get_json()
        assert data['stats']['total_orders'] == 2
        assert data['stats']['total_revenue'] == 200.0
        assert data['stats']['avg_order_value'] == 100.0
        assert len(data['recent_orders']) == 2


class TestTransactionsList:
    def test_requires_admin(self, client):
        assert client.get('/api/transactions').status_code == 401

    def test_excludes_payment_pending_and_failed(self, admin_client):
        with app.app_context():
            _seed_order('AG-VISIBLE', status='confirmed')
            _seed_order('AG-PENDING', status='payment_pending')
            _seed_order('AG-FAILED', status='payment_failed')
        resp = admin_client.get('/api/transactions')
        data = resp.get_json()['transactions']
        ids = {t['id'] for t in data}
        assert ids == {'AG-VISIBLE'}

    def test_manual_vs_online_type(self, admin_client):
        with app.app_context():
            _seed_order('AG-CASH', payment_method='Cash')
            _seed_order('AG-PHONEPE', payment_method='PhonePe')
        resp = admin_client.get('/api/transactions')
        data = resp.get_json()['transactions']
        by_id = {t['id']: t for t in data}
        assert by_id['AG-CASH']['type'] == 'manual'
        assert by_id['AG-PHONEPE']['type'] == 'online'

    def test_attended_status_derived_from_order_status(self, admin_client):
        with app.app_context():
            _seed_order('AG-DELIVERED', status='delivered')
            _seed_order('AG-PENDING2', status='confirmed')
        resp = admin_client.get('/api/transactions')
        data = resp.get_json()['transactions']
        by_id = {t['id']: t for t in data}
        assert by_id['AG-DELIVERED']['status'] == 'attended'
        assert by_id['AG-PENDING2']['status'] == 'pending'

    def test_items_string_built_from_order_items(self, admin_client):
        with app.app_context():
            order = _seed_order('AG-ITEMS')
            db.session.add(OrderItem(order_id=order.id, product_id=1, quantity=2,
                                      price=10, product_name='Goods Jar', product_sku='SKU1'))
            db.session.commit()
        resp = admin_client.get('/api/transactions')
        data = resp.get_json()['transactions']
        assert data[0]['items'] == '2x Goods Jar'


class TestMarkAttended:
    def test_requires_admin(self, client):
        assert client.put('/api/transactions/AG-1/attend').status_code == 401

    def test_nonexistent_returns_404(self, admin_client):
        resp = admin_client.put('/api/transactions/NOPE/attend')
        assert resp.status_code == 404

    def test_marks_attended(self, admin_client):
        with app.app_context():
            _seed_order('AG-ATTEND', status='pending')
        resp = admin_client.put('/api/transactions/AG-ATTEND/attend')
        assert resp.status_code == 200
        assert resp.get_json()['success'] is True
        with app.app_context():
            order = Order.query.filter_by(order_number='AG-ATTEND').first()
            assert order.status == 'attended'


class TestUpdateTransactionStatus:
    def test_invalid_status_returns_400(self, admin_client):
        with app.app_context():
            _seed_order('AG-STATUS')
        resp = admin_client.put('/api/transactions/AG-STATUS/status', json={'status': 'shipped'})
        assert resp.status_code == 400

    def test_nonexistent_returns_404(self, admin_client):
        resp = admin_client.put('/api/transactions/NOPE/status', json={'status': 'attended'})
        assert resp.status_code == 404

    def test_updates_to_valid_status(self, admin_client):
        with app.app_context():
            _seed_order('AG-STATUS2')
        resp = admin_client.put('/api/transactions/AG-STATUS2/status', json={'status': 'attended'})
        assert resp.status_code == 200
        assert resp.get_json()['status'] == 'attended'


class TestDeleteTransaction:
    def test_nonexistent_returns_404(self, admin_client):
        resp = admin_client.delete('/api/transactions/NOPE')
        assert resp.status_code == 404

    def test_deletes_order_and_items(self, admin_client):
        with app.app_context():
            order = _seed_order('AG-DELETE')
            db.session.add(OrderItem(order_id=order.id, product_id=1, quantity=1,
                                      price=10, product_name='X', product_sku='Y'))
            db.session.commit()
        resp = admin_client.delete('/api/transactions/AG-DELETE')
        assert resp.status_code == 200
        with app.app_context():
            assert Order.query.filter_by(order_number='AG-DELETE').first() is None
            assert OrderItem.query.count() == 0


class TestTransactionStats:
    def test_requires_admin(self, client):
        assert client.get('/api/transactions/stats').status_code == 401

    def test_counts_by_status(self, admin_client):
        with app.app_context():
            _seed_order('AG-P', status='pending', total=10)
            _seed_order('AG-A', status='attended', total=20)
            _seed_order('AG-D', status='delivered', total=30)
        resp = admin_client.get('/api/transactions/stats')
        data = resp.get_json()
        assert data['total_orders'] == 3
        assert data['total_revenue'] == 60
        assert data['pending_orders'] == 1
        assert data['attended_orders'] == 2

    def test_includes_payment_pending_orders_unlike_transactions_list(self, admin_client):
        """/api/transactions/stats deliberately queries ALL orders (no status
        exclusion) unlike GET /api/transactions -- pins that distinction."""
        with app.app_context():
            _seed_order('AG-PP', status='payment_pending', total=5)
        resp = admin_client.get('/api/transactions/stats')
        assert resp.get_json()['total_orders'] == 1
