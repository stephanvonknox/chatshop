"""
Characterization test for GET /api/email-history -- no prior coverage existed
(test_email_endpoints.py covers /api/contact and /api/health/email, but not
this route). Pins current behavior before the notifications feature migration
(refactor plan, Phase 1, feature 9): only EmailLog rows whose order_number
matches a currently-visible Order (i.e. not payment_pending/payment_failed)
are returned, and rows with no order_number at all are always excluded.

Updated for the API-boundary-clarity pass: this route is now @admin_required
(it was unauthenticated before, disclosed in docs/API.md "Known gaps" as a
deliberate access-control tightening, not a preserved behavior) -- every test
below now authenticates as admin first.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, EmailLog, Order, User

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
            login_as_admin(client, db, User)
            yield client


def _seed_order(order_number, status='confirmed'):
    order = Order(order_number=order_number, email='x@example.com', status=status,
                   subtotal=10, total_amount=10)
    db.session.add(order)
    db.session.commit()
    return order


class TestEmailHistory:
    def test_requires_admin(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        with app.test_client() as anon_client:
            with app.app_context():
                db.drop_all()
                db.create_all()
            resp = anon_client.get('/api/email-history')
            assert resp.status_code == 401

    def test_empty_history(self, client):
        resp = client.get('/api/email-history')
        assert resp.status_code == 200
        assert resp.get_json()['emails'] == []

    def test_excludes_logs_with_no_order_number(self, client):
        with app.app_context():
            db.session.add(EmailLog(subject='S', recipient='a@example.com', status='sent', order_number=None))
            db.session.commit()
        resp = client.get('/api/email-history')
        assert resp.get_json()['emails'] == []

    def test_includes_log_for_visible_order(self, client):
        with app.app_context():
            _seed_order('AG001', status='confirmed')
            db.session.add(EmailLog(subject='S', recipient='a@example.com', status='sent', order_number='AG001'))
            db.session.commit()
        resp = client.get('/api/email-history')
        emails = resp.get_json()['emails']
        assert len(emails) == 1
        assert emails[0]['order_number'] == 'AG001'

    def test_excludes_log_for_payment_pending_order(self, client):
        with app.app_context():
            _seed_order('AG002', status='payment_pending')
            db.session.add(EmailLog(subject='S', recipient='a@example.com', status='sent', order_number='AG002'))
            db.session.commit()
        resp = client.get('/api/email-history')
        assert resp.get_json()['emails'] == []

    def test_includes_log_when_any_comma_separated_order_is_visible(self, client):
        with app.app_context():
            _seed_order('AG003', status='payment_failed')
            _seed_order('AG004', status='confirmed')
            db.session.add(EmailLog(subject='S', recipient='a@example.com', status='sent',
                                     order_number='AG003, AG004'))
            db.session.commit()
        resp = client.get('/api/email-history')
        emails = resp.get_json()['emails']
        assert len(emails) == 1

    def test_ordered_newest_first(self, client):
        with app.app_context():
            _seed_order('AG005', status='confirmed')
            log1 = EmailLog(subject='First', recipient='a@example.com', status='sent', order_number='AG005')
            db.session.add(log1)
            db.session.commit()
            log2 = EmailLog(subject='Second', recipient='a@example.com', status='sent', order_number='AG005')
            db.session.add(log2)
            db.session.commit()
        resp = client.get('/api/email-history')
        emails = resp.get_json()['emails']
        assert len(emails) == 2
        assert emails[0]['subject'] == 'Second'
