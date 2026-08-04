"""
Characterization tests for promo code admin routes, pinning current behavior
before the promotions feature migration (refactor plan, Phase 1, feature 3).
backend/tests/test_api.py::TestPromoCodeEndpoints already covers /api/promo/
validate (valid + invalid); this file covers the admin CRUD + stats routes,
which have no existing coverage at all.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, User, PromoCode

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


def _seed_promo(code='SAVE10', discount_type='percentage', discount_value=10, **extra):
    promo = PromoCode(code=code, discount_type=discount_type, discount_value=discount_value, **extra)
    db.session.add(promo)
    db.session.commit()
    return promo


class TestAdminList:
    def test_requires_admin_auth(self, anon_client):
        resp = anon_client.get('/api/admin/promo-codes')
        assert resp.status_code == 401

    def test_lists_ordered_by_created_desc(self, admin_client):
        with app.app_context():
            _seed_promo(code='FIRST')
            _seed_promo(code='SECOND')
        resp = admin_client.get('/api/admin/promo-codes')
        assert resp.status_code == 200
        codes = [p['code'] for p in resp.get_json()['promo_codes']]
        assert codes == ['SECOND', 'FIRST']


class TestStats:
    def test_stats_shape(self, admin_client):
        with app.app_context():
            _seed_promo(code='ACTIVE1', used_count=2, is_active=True)
            _seed_promo(code='INACTIVE1', used_count=0, is_active=False)
        resp = admin_client.get('/api/admin/promo-codes/stats')
        assert resp.status_code == 200
        stats = resp.get_json()['stats']
        assert stats['total_codes'] == 2
        assert stats['active_codes'] == 1
        assert stats['total_uses'] == 2


class TestCreate:
    def test_missing_required_field_returns_400(self, admin_client):
        resp = admin_client.post('/api/admin/promo-codes', json={'code': 'X'})
        assert resp.status_code == 400

    def test_duplicate_code_returns_409(self, admin_client):
        with app.app_context():
            _seed_promo(code='DUPE')
        resp = admin_client.post('/api/admin/promo-codes', json={
            'code': 'dupe', 'discount_type': 'percentage', 'discount_value': 5,
        })
        assert resp.status_code == 409

    def test_create_success_uppercases_code(self, admin_client):
        resp = admin_client.post('/api/admin/promo-codes', json={
            'code': 'newcode', 'discount_type': 'fixed', 'discount_value': 15,
        })
        assert resp.status_code == 201
        assert resp.get_json()['promo_code']['code'] == 'NEWCODE'


class TestUpdate:
    def test_404_for_missing_id(self, admin_client):
        resp = admin_client.put('/api/admin/promo-codes/999', json={'description': 'x'})
        assert resp.status_code == 404

    def test_rename_to_existing_code_returns_409(self, admin_client):
        with app.app_context():
            _seed_promo(code='ONE')
            two = _seed_promo(code='TWO')
            two_id = two.id
        resp = admin_client.put(f'/api/admin/promo-codes/{two_id}', json={'code': 'ONE'})
        assert resp.status_code == 409

    def test_update_success(self, admin_client):
        with app.app_context():
            promo = _seed_promo(code='UPDATABLE')
            promo_id = promo.id
        resp = admin_client.put(f'/api/admin/promo-codes/{promo_id}', json={'is_active': False})
        assert resp.status_code == 200
        assert resp.get_json()['promo_code']['is_active'] is False


class TestDelete:
    def test_delete_success_then_404(self, admin_client):
        with app.app_context():
            promo = _seed_promo(code='DELETABLE')
            promo_id = promo.id
        resp = admin_client.delete(f'/api/admin/promo-codes/{promo_id}')
        assert resp.status_code == 200
        resp2 = admin_client.delete(f'/api/admin/promo-codes/{promo_id}')
        assert resp2.status_code == 404


class TestValidateBusinessRules:
    """Pins PromoCode.is_valid()/calculate_discount() behavior (moving to a
    domain operation) -- expiry, usage limit, minimum order, discount cap."""

    def test_expired_code_is_invalid(self, anon_client):
        from datetime import datetime, timedelta
        with app.app_context():
            _seed_promo(code='EXPIRED', valid_until=datetime.utcnow() - timedelta(days=1))
        resp = anon_client.post('/api/promo/validate', json={'code': 'EXPIRED', 'order_amount': 100})
        assert resp.status_code == 400

    def test_usage_limit_reached_is_invalid(self, anon_client):
        with app.app_context():
            _seed_promo(code='MAXED', usage_limit=1, used_count=1)
        resp = anon_client.post('/api/promo/validate', json={'code': 'MAXED', 'order_amount': 100})
        assert resp.status_code == 400

    def test_below_minimum_order_is_invalid(self, anon_client):
        with app.app_context():
            _seed_promo(code='MINORDER', minimum_order_amount=50)
        resp = anon_client.post('/api/promo/validate', json={'code': 'MINORDER', 'order_amount': 10})
        assert resp.status_code == 400

    def test_percentage_discount_respects_cap(self, anon_client):
        with app.app_context():
            _seed_promo(code='CAPPED', discount_type='percentage', discount_value=50, discount_cap=20)
        resp = anon_client.post('/api/promo/validate', json={'code': 'CAPPED', 'order_amount': 100})
        assert resp.status_code == 200
        assert resp.get_json()['discount_amount'] == 20

    def test_fixed_discount_does_not_exceed_order_amount(self, anon_client):
        with app.app_context():
            _seed_promo(code='FIXEDBIG', discount_type='fixed', discount_value=200)
        resp = anon_client.post('/api/promo/validate', json={'code': 'FIXEDBIG', 'order_amount': 50})
        assert resp.status_code == 200
        assert resp.get_json()['discount_amount'] == 50
