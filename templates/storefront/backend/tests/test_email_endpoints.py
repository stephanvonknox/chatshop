#!/usr/bin/env python3
"""
Email Functionality Test Suite
====================================

Tests for newsletter subscription, contact form, customer order-confirmation
emails, and the /api/health/email visibility endpoint. None of these tests
hit real SMTP - send_email_notification is monkeypatched wherever an actual
send would otherwise be attempted.
"""

import dataclasses
import pytest
import json
from base64 import b64encode
from datetime import datetime, timedelta
from unittest.mock import patch
from app import (
    app, db, Order, OrderItem, Product, Category, EmailLog,
    _build_order_confirmation_email, _order_to_confirmation_dict,
)
from features.payments.usecases import payment as payment_usecase

TEST_MERCHANT_ID = 'TEST_MERCHANT_ID'


@pytest.fixture
def client():
    """Create test client with in-memory database"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'

    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


class TestNewsletterSubscribe:
    """Tests for POST /api/newsletter/subscribe"""

    def test_subscribe_valid_email(self, client):
        response = client.post(
            '/api/newsletter/subscribe',
            data=json.dumps({'email': 'subscriber@example.com'}),
            content_type='application/json'
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True

    def test_subscribe_repeat_submission_still_succeeds(self, client):
        payload = json.dumps({'email': 'repeat@example.com'})
        first = client.post('/api/newsletter/subscribe', data=payload, content_type='application/json')
        second = client.post('/api/newsletter/subscribe', data=payload, content_type='application/json')

        assert first.status_code == 200
        assert second.status_code == 200

    def test_subscribe_malformed_email_rejected(self, client):
        response = client.post(
            '/api/newsletter/subscribe',
            data=json.dumps({'email': 'not-an-email'}),
            content_type='application/json'
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data

    def test_subscribe_missing_email(self, client):
        response = client.post(
            '/api/newsletter/subscribe',
            data=json.dumps({}),
            content_type='application/json'
        )
        assert response.status_code == 400


class TestContactForm:
    """Tests for POST /api/contact"""

    @patch('features.notifications.usecases.email_log.send_and_log')
    def test_contact_valid_submission(self, mock_send, client):
        mock_send.return_value = True
        payload = {
            'name': 'Jane Doe',
            'email': 'jane@example.com',
            'subject': 'Order question',
            'message': 'Where is my order?'
        }
        response = client.post(
            '/api/contact',
            data=json.dumps(payload),
            content_type='application/json'
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True

        mock_send.assert_called_once()
        subject_arg, html_arg = mock_send.call_args[0][0], mock_send.call_args[0][1]
        assert 'Order question' in subject_arg
        assert 'Jane Doe' in html_arg
        assert 'Where is my order?' in html_arg

    def test_contact_missing_field(self, client):
        response = client.post(
            '/api/contact',
            data=json.dumps({'name': 'Jane Doe', 'email': 'jane@example.com'}),
            content_type='application/json'
        )
        assert response.status_code == 400

    def test_contact_invalid_email(self, client):
        response = client.post(
            '/api/contact',
            data=json.dumps({'name': 'Jane Doe', 'email': 'not-an-email', 'message': 'Hi'}),
            content_type='application/json'
        )
        assert response.status_code == 400

    @patch('features.notifications.usecases.email_log.send_and_log')
    def test_contact_send_failure_returns_500(self, mock_send, client):
        mock_send.return_value = False
        payload = {'name': 'Jane Doe', 'email': 'jane@example.com', 'message': 'Hi'}
        response = client.post(
            '/api/contact',
            data=json.dumps(payload),
            content_type='application/json'
        )
        assert response.status_code == 500


class TestOrderConfirmationEmail:
    """Tests for the customer order-confirmation email builder and its webhook trigger"""

    def test_build_order_confirmation_email_content(self):
        order_dict = {
            'order_number': 'AG20260719TEST0001',
            'customerName': 'John Doe',
            'customerEmail': 'john@example.com',
            'items': [
                {'name': 'Wildflower Goods 500g', 'quantity': 2, 'total': 59.98},
            ],
            'total': 59.98,
            'address': '123 Main St, Denver, CO, 80202',
        }
        email = _build_order_confirmation_email(order_dict)
        assert 'AG20260719TEST0001' in email['subject']
        assert 'AG20260719TEST0001' in email['html']
        assert 'Wildflower Goods 500g' in email['html']
        assert '59.98' in email['html']
        assert '123 Main St' in email['html']

    def test_order_to_confirmation_dict_uses_order_email_not_user(self, client):
        with app.app_context():
            category = Category(name='Test Goods', slug='test-goods-conf')
            db.session.add(category)
            db.session.flush()
            product = Product(
                sku='conf-test-500g', name='Confirmation Test Goods', slug='confirmation-test-goods',
                price=29.99, category_id=category.id, stock_quantity=10, is_active=True
            )
            db.session.add(product)
            db.session.flush()

            order = Order(
                order_number='AG20260719GUEST01',
                email='guest@example.com',
                status='confirmed',
                subtotal=29.99,
                total_amount=29.99,
                payment_status='paid',
                shipping_address={'first_name': 'Guest', 'last_name': 'Buyer', 'city': 'Denver'},
            )
            db.session.add(order)
            db.session.flush()

            item = OrderItem(
                order_id=order.id, product_id=product.id, quantity=1, price=29.99,
                product_name=product.name, product_sku=product.sku
            )
            db.session.add(item)
            db.session.commit()

            # user_id is unset (guest checkout) -- order.email must still be used.
            confirmation_dict = _order_to_confirmation_dict(order)
            assert confirmation_dict['customerEmail'] == 'guest@example.com'
            assert confirmation_dict['order_number'] == 'AG20260719GUEST01'
            assert len(confirmation_dict['items']) == 1
            assert confirmation_dict['items'][0]['name'] == 'Confirmation Test Goods'

    @patch('features.payments.usecases.payment._send_and_log')
    def test_webhook_sends_both_admin_and_customer_emails(self, mock_send, client):
        mock_send.return_value = True

        with app.app_context():
            order = Order(
                order_number='AG20260719WEBHOOK1',
                email='customer@example.com',
                status='pending',
                subtotal=100.0,
                total_amount=100.0,
                payment_method='PhonePe',
                payment_status='pending',
                payment_reference='AG20260719WEBHOOK1',
            )
            db.session.add(order)
            db.session.commit()

        credentials = b64encode(b'testuser:testpass').decode('utf-8')
        webhook_data = {
            'code': 'PAYMENT_SUCCESS',
            'merchantId': TEST_MERCHANT_ID,
            'merchantTransactionId': 'AG20260719WEBHOOK1',
            'data': {}
        }
        with patch('features.payments.usecases.payment.settings',
                    dataclasses.replace(payment_usecase.settings,
                                         phonepe_webhook_user='testuser', phonepe_webhook_pass='testpass')):
            response = client.post(
                '/api/payment/webhook',
                headers={'Authorization': f'Basic {credentials}'},
                data=json.dumps(webhook_data),
                content_type='application/json'
            )
        assert response.status_code == 200
        assert mock_send.call_count == 2

        recipients = {call.kwargs.get('to_email') for call in mock_send.call_args_list}
        # One call uses the default admin recipient (no to_email kwarg passed
        # positionally becomes the default), the other explicitly targets the
        # customer's order email.
        assert 'customer@example.com' in recipients


class TestEmailHealthEndpoint:
    """Tests for GET /api/health/email"""

    def test_healthy_when_recent_send_succeeded(self, client):
        with app.app_context():
            db.session.add(EmailLog(subject='Test', recipient='a@example.com', status='sent'))
            db.session.commit()

        response = client.get('/api/health/email')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['healthy'] is True
        assert data['last_status'] == 'sent'
        assert data['failures_last_24h'] == 0

    def test_unhealthy_when_all_recent_attempts_failed(self, client):
        with app.app_context():
            db.session.add(EmailLog(subject='Test', recipient='a@example.com', status='failed', error_message='boom'))
            db.session.add(EmailLog(subject='Test 2', recipient='a@example.com', status='failed', error_message='boom'))
            db.session.commit()

        response = client.get('/api/health/email')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['healthy'] is False
        assert data['failures_last_24h'] == 2
        assert data['attempts_last_24h'] == 2

    def test_healthy_ignores_failures_older_than_24h(self, client):
        with app.app_context():
            old_failure = EmailLog(
                subject='Old', recipient='a@example.com', status='failed',
                error_message='boom', sent_at=datetime.utcnow() - timedelta(hours=48)
            )
            recent_success = EmailLog(subject='New', recipient='a@example.com', status='sent')
            db.session.add(old_failure)
            db.session.add(recent_success)
            db.session.commit()

        response = client.get('/api/health/email')
        data = json.loads(response.data)
        assert data['healthy'] is True
        assert data['failures_last_24h'] == 0
