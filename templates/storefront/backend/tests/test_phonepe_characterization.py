"""
Characterization tests for PhonePe payment behavior, written per refactor
plan milestone 0.8, before any feature code was touched (V2 OAuth-first,
falling back to V1 checksum). Updated for feature 12's migration: the actual
call sites moved from app.py to features/payments/usecases/payment.py and
clients/payments/phonepe.py, so the @patch targets below point at the new
locations -- the assertions (status codes, DB state, idempotency) are
unchanged, pinning the same observable behavior as before the move.

Settings is a frozen dataclass (backend/settings.py), so credential overrides
patch the module-level `settings` name to a dataclasses.replace()'d copy
rather than mutating individual frozen attributes.

Pins, in particular, the idempotency guard in process_webhook() (the
`was_paid` check around the PAYMENT_SUCCESS branch) and the equivalent guard
in get_status() -- a webhook replay or status poll for an already-paid order
must not re-send notification emails. This is the regression net for every
later feature migration that touches Order.payment_status (orders, payments)
or EmailLog (notifications).
"""
import dataclasses
import json
from base64 import b64encode
from unittest.mock import patch, MagicMock

import pytest

from app import app, db, Order
from features.payments.usecases import payment as payment_usecase


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


def _settings_with(**overrides):
    return dataclasses.replace(payment_usecase.settings, **overrides)


def _make_order(order_number='TXN0001', payment_status='initiated', status='payment_pending', email='buyer@example.com'):
    order = Order(
        order_number=order_number,
        email=email,
        status=status,
        subtotal=100.0,
        total_amount=100.0,
        payment_method='PhonePe',
        payment_status=payment_status,
        payment_reference=order_number,
    )
    db.session.add(order)
    db.session.commit()
    return order


class TestInitiateV2Primary:
    """/api/payment/initiate tries OAuth (V2) first, then V1 checksum,
    then 503s with use_cod -- see features/payments/usecases/payment.py::process_initiate()."""

    @patch('clients.payments.phonepe.requests.post')
    @patch('features.payments.usecases.payment._get_oauth_token')
    def test_v2_success_creates_order_and_returns_redirect(self, mock_oauth, mock_post, client):
        mock_oauth.return_value = 'fake-oauth-token'
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {'orderId': 'PPE_ORDER_1', 'redirectUrl': 'https://mercury.phonepe.com/pay?token=abc'},
        )

        resp = client.post('/api/payment/initiate', json={'amount': 500, 'email': 'x@example.com'})

        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['redirectUrl'].startswith('https://mercury.phonepe.com')
        assert 'transactionId' in data

        with app.app_context():
            order = Order.query.filter_by(order_number=data['transactionId']).first()
            assert order is not None
            assert order.payment_status == 'initiated'
            assert order.payment_reference == 'PPE_ORDER_1'

    @patch('features.payments.usecases.payment._get_oauth_token')
    def test_oauth_missing_returns_503_never_falls_back_to_v1(self, mock_oauth, client):
        """Phase 3: when OAuth is unavailable we no longer fall back to V1.

        Even if legacy V1 credentials are configured, the canonical
        runtime path is OAuth-only. This test pins the post-Phase-3
        contract that V1 will never be reached from ``process_initiate``,
        regardless of how legacy settings are set.
        """
        mock_oauth.return_value = None
        with patch('features.payments.usecases.payment.settings',
                    _settings_with(phonepe_merchant_id='TEST_MID', phonepe_salt_key='test_salt', phonepe_salt_index='1')), \
             patch('clients.payments.phonepe.requests.post') as mock_post:
            resp = client.post('/api/payment/initiate', json={'amount': 250})

        assert resp.status_code == 503
        body = resp.get_json()
        assert body['success'] is False
        assert body['use_cod'] is True
        # V1 path must NOT have makern tried (mock_post never invoked)
        assert not mock_post.called, (
            "V1 fallback was silently re-introduced; expected 503/use_cod only"
        )

    @patch('features.payments.usecases.payment._get_oauth_token')
    def test_returns_503_use_cod_when_no_credentials_at_all(self, mock_oauth, client):
        mock_oauth.return_value = None
        with patch('features.payments.usecases.payment.settings',
                    _settings_with(phonepe_merchant_id=None, phonepe_salt_key=None)):
            resp = client.post('/api/payment/initiate', json={'amount': 250})

        assert resp.status_code == 503
        data = resp.get_json()
        assert data['success'] is False
        assert data['use_cod'] is True

    def test_missing_amount_returns_400(self, client):
        resp = client.post('/api/payment/initiate', json={})
        assert resp.status_code == 400
        assert resp.get_json()['success'] is False


class TestCallback:
    """GET/POST /api/payment/callback -- browser redirect after payment."""

    @patch('features.payments.usecases.payment.check_status_internal')
    def test_success_marks_order_paid_and_redirects_to_confirmation(self, mock_status, client):
        with app.app_context():
            _make_order('TXN_CB_OK', payment_status='initiated')
        mock_status.return_value = {'success': True, 'payment_status': 'PAYMENT_SUCCESS'}

        resp = client.get('/api/payment/callback?txnId=TXN_CB_OK')

        assert resp.status_code == 302
        assert 'order-confirmation' in resp.headers['Location']
        assert 'status=success' in resp.headers['Location']
        with app.app_context():
            order = Order.query.filter_by(order_number='TXN_CB_OK').first()
            assert order.payment_status == 'paid'
            assert order.status == 'confirmed'

    @patch('features.payments.usecases.payment.check_status_internal')
    def test_pending_redirects_to_cart_with_pending_status(self, mock_status, client):
        with app.app_context():
            _make_order('TXN_CB_PENDING', payment_status='initiated')
        mock_status.return_value = {'success': False, 'payment_status': 'PAYMENT_PENDING'}

        resp = client.get('/api/payment/callback?txnId=TXN_CB_PENDING')

        assert resp.status_code == 302
        assert 'status=pending' in resp.headers['Location']
        with app.app_context():
            order = Order.query.filter_by(order_number='TXN_CB_PENDING').first()
            assert order.payment_status == 'pending'

    @patch('features.payments.usecases.payment.check_status_internal')
    def test_failure_marks_order_failed_and_redirects_to_cart(self, mock_status, client):
        with app.app_context():
            _make_order('TXN_CB_FAIL', payment_status='initiated')
        mock_status.return_value = {'success': False, 'payment_status': 'PAYMENT_FAILED', 'code': 'PAYMENT_DECLINED'}

        resp = client.get('/api/payment/callback?txnId=TXN_CB_FAIL')

        assert resp.status_code == 302
        assert 'status=failed' in resp.headers['Location']
        with app.app_context():
            order = Order.query.filter_by(order_number='TXN_CB_FAIL').first()
            assert order.payment_status == 'failed'
            assert order.status == 'payment_failed'

    def test_missing_transaction_id_redirects_with_error(self, client):
        resp = client.get('/api/payment/callback')
        assert resp.status_code == 302
        assert 'status=error' in resp.headers['Location']


class TestWebhookIdempotency:
    """POST /api/payment/webhook -- server-to-server, Basic-Auth protected.
    PhonePe may deliver the same webhook more than once; the `was_paid` guard
    must make a replay a no-op for notifications."""

    @patch('features.payments.usecases.payment._send_and_log')
    def test_replayed_webhook_for_already_paid_order_does_not_resend_email(self, mock_send_email, client):
        mock_send_email.return_value = True
        credentials = b64encode(b'testuser:testpass').decode('utf-8')
        with app.app_context():
            _make_order('TXN_IDEMP', payment_status='pending', status='payment_pending')

        webhook_payload = {
            'code': 'PAYMENT_SUCCESS',
            'merchantId': 'TEST_MID',
            'merchantTransactionId': 'TXN_IDEMP',
            'data': {},
        }

        with patch('features.payments.usecases.payment.settings',
                    _settings_with(phonepe_webhook_user='testuser', phonepe_webhook_pass='testpass')):
            # First delivery: order transitions pending -> paid, notifications sent.
            resp1 = client.post(
                '/api/payment/webhook',
                headers={'Authorization': f'Basic {credentials}'},
                data=json.dumps(webhook_payload),
                content_type='application/json',
            )
            assert resp1.status_code == 200
            assert mock_send_email.call_count == 2  # admin + customer

            with app.app_context():
                order = Order.query.filter_by(order_number='TXN_IDEMP').first()
                assert order.payment_status == 'paid'

            # Second delivery (PhonePe retries/duplicates webhooks): order is
            # already paid -- the was_paid guard must suppress re-notification.
            resp2 = client.post(
                '/api/payment/webhook',
                headers={'Authorization': f'Basic {credentials}'},
                data=json.dumps(webhook_payload),
                content_type='application/json',
            )
        assert resp2.status_code == 200
        assert mock_send_email.call_count == 2  # unchanged -- no new sends

    def test_rejects_wrong_basic_auth(self, client):
        with app.app_context():
            _make_order('TXN_BADAUTH')
        credentials = b64encode(b'wrong:creds').decode('utf-8')
        with patch('features.payments.usecases.payment.settings',
                    _settings_with(phonepe_webhook_user='testuser', phonepe_webhook_pass='testpass')):
            resp = client.post(
                '/api/payment/webhook',
                headers={'Authorization': f'Basic {credentials}'},
                data=json.dumps({'code': 'PAYMENT_SUCCESS', 'merchantTransactionId': 'TXN_BADAUTH'}),
                content_type='application/json',
            )
        assert resp.status_code == 401

    def test_missing_transaction_id_returns_400(self, client):
        credentials = b64encode(b'testuser:testpass').decode('utf-8')
        with patch('features.payments.usecases.payment.settings',
                    _settings_with(phonepe_webhook_user='testuser', phonepe_webhook_pass='testpass')):
            resp = client.post(
                '/api/payment/webhook',
                headers={'Authorization': f'Basic {credentials}'},
                data=json.dumps({'code': 'PAYMENT_SUCCESS'}),
                content_type='application/json',
            )
        assert resp.status_code == 400

    def test_unknown_order_returns_404(self, client):
        credentials = b64encode(b'testuser:testpass').decode('utf-8')
        with patch('features.payments.usecases.payment.settings',
                    _settings_with(phonepe_webhook_user='testuser', phonepe_webhook_pass='testpass')):
            resp = client.post(
                '/api/payment/webhook',
                headers={'Authorization': f'Basic {credentials}'},
                data=json.dumps({'code': 'PAYMENT_SUCCESS', 'merchantTransactionId': 'DOES_NOT_EXIST'}),
                content_type='application/json',
            )
        assert resp.status_code == 404


class TestPaymentStatusEndpointIdempotency:
    """GET /api/payment/status/<transaction_id> has its own, separate
    idempotency guard (order.payment_status != 'paid') before re-sending
    notifications -- pin it the same way as the webhook's."""

    @patch('features.payments.usecases.payment.check_status_internal')
    def test_returns_local_and_remote_status(self, mock_status, client):
        with app.app_context():
            _make_order('TXN_STATUS', payment_status='initiated')
        mock_status.return_value = {'success': True, 'code': 'PAYMENT_SUCCESS', 'payment_status': 'PAYMENT_SUCCESS'}

        resp = client.get('/api/payment/status/TXN_STATUS')

        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['order']['order_number'] == 'TXN_STATUS'
        assert data['order']['payment_status'] == 'paid'

    @patch('features.payments.usecases.payment._send_and_log')
    @patch('features.payments.usecases.payment.check_status_internal')
    def test_polling_an_already_paid_order_does_not_resend_email(self, mock_status, mock_send_email, client):
        mock_send_email.return_value = True
        with app.app_context():
            _make_order('TXN_STATUS_PAID', payment_status='paid', status='confirmed')
        mock_status.return_value = {'success': True, 'code': 'PAYMENT_SUCCESS', 'payment_status': 'PAYMENT_SUCCESS'}

        resp = client.get('/api/payment/status/TXN_STATUS_PAID')

        assert resp.status_code == 200
        mock_send_email.assert_not_called()
