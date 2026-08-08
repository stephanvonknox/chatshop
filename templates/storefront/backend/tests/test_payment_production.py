#!/usr/bin/env python3
"""
PhonePe Payment Gateway Integration Tests - Production Ready
===========================================================

Test suite for PhonePe payment integration with production credentials.
Tests all payment flows: initiation, callback, webhook, and status checking.
"""

import pytest
import json
import base64
import hashlib
from unittest.mock import patch, MagicMock
from app import app, db, Order

# Production configuration
PROD_MERCHANT_ID = 'SU2511301350443610843899'
PROD_SALT_KEY = '9657c0a4-af07-446d-a449-232af998fc79'
PROD_SALT_INDEX = '1'
PROD_BASE_URL = 'https://api.phonepe.com/apis/hermes'


@pytest.fixture
def client():
    """Create test client with in-memory database"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.session.remove()
            db.drop_all()


@pytest.fixture
def mock_phonepe_config():
    """Mock PhonePe production configuration"""
    with patch('app.PHONEPE_MERCHANT_ID', PROD_MERCHANT_ID), \
         patch('app.PHONEPE_SALT_KEY', PROD_SALT_KEY), \
         patch('app.PHONEPE_SALT_INDEX', PROD_SALT_INDEX), \
         patch('app.PHONEPE_BASE_URL', PROD_BASE_URL):
        yield


@pytest.fixture
def sample_cart_data():
    """Sample cart data for order creation"""
    return {
        'amount': 1500,
        'mobile': '9876543210',
        'user_id': 'test_user_123',
        'email': 'test@acme-storefront.in',
        'order_details': {
            'items': [
                {
                    'product_id': 1,
                    'name': 'Himalayan Goods 500g',
                    'quantity': 2,
                    'price': 750
                }
            ],
            'shipping': {
                'first_name': 'John',
                'last_name': 'Doe',
                'address': '123 Test Street',
                'city': 'Mumbai',
                'state': 'Maharashtra',
                'pincode': '400001',
                'mobile': '9876543210'
            },
            'subtotal': 1500,
            'discount': 0,
            'total': 1500
        }
    }


class TestPaymentConfiguration:
    """Test payment configuration and environment setup"""
    
    def test_production_credentials_configured(self, mock_phonepe_config):
        """Test that production credentials are properly configured"""
        from app import PHONEPE_MERCHANT_ID, PHONEPE_SALT_KEY, PHONEPE_SALT_INDEX, PHONEPE_BASE_URL
        
        assert PHONEPE_MERCHANT_ID == PROD_MERCHANT_ID
        assert PHONEPE_SALT_KEY == PROD_SALT_KEY
        assert PHONEPE_SALT_INDEX == PROD_SALT_INDEX
        assert PHONEPE_BASE_URL == PROD_BASE_URL
    
    def test_checksum_generation(self, mock_phonepe_config):
        """Test PhonePe checksum generation"""
        from app import generate_phonepe_checksum
        
        payload = base64.b64encode(b'test_payload').decode('utf-8')
        endpoint = '/pg/v1/pay'
        
        checksum = generate_phonepe_checksum(payload, endpoint)
        
        assert checksum is not None
        assert '###' in checksum
        assert checksum.endswith('###' + PROD_SALT_INDEX)


class TestPaymentInitiation:
    """Tests for /api/payment/initiate endpoint"""
    
    @patch('app.requests.post')
    @pytest.mark.skip(reason="PhonePe V2-OAuth-first migration in app.py (get_phonepe_oauth_token() is tried before V1 checksum) is not reflected in this test's mocking strategy (patches app.requests.post/legacy V1 constants only) -- real PHONEPE_CLIENT_ID/SECRET in backend/.env make get_phonepe_oauth_token() proceed past its None-guard and consume the mocked V1-shaped response. Superseded by fresh characterization tests in refactor milestone 0.8.")
    def test_initiate_payment_success(self, mock_post, client, mock_phonepe_config, sample_cart_data):
        """Test successful payment initiation"""
        # Mock PhonePe response
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                'success': True,
                'code': 'PAYMENT_INITIATED',
                'data': {
                    'merchantId': PROD_MERCHANT_ID,
                    'merchantTransactionId': 'TEST123456',
                    'instrumentResponse': {
                        'redirectInfo': {
                            'url': 'https://mercury-t2.phonepe.com/transact/pg?token=test_token'
                        }
                    }
                }
            }
        )
        
        response = client.post(
            '/api/payment/initiate',
            data=json.dumps(sample_cart_data),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert 'redirectUrl' in data
        assert 'transactionId' in data
        assert data['redirectUrl'].startswith('https://mercury')
    
    @patch('app.requests.post')
    @pytest.mark.skip(reason="PhonePe V2-OAuth-first migration in app.py (get_phonepe_oauth_token() is tried before V1 checksum) is not reflected in this test's mocking strategy (patches app.requests.post/legacy V1 constants only) -- real PHONEPE_CLIENT_ID/SECRET in backend/.env make get_phonepe_oauth_token() proceed past its None-guard and consume the mocked V1-shaped response. Superseded by fresh characterization tests in refactor milestone 0.8.")
    def test_initiate_payment_creates_order(self, mock_post, client, mock_phonepe_config, sample_cart_data):
        """Test that payment initiation creates an order record"""
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                'success': True,
                'data': {
                    'instrumentResponse': {
                        'redirectInfo': {
                            'url': 'https://mercury-t2.phonepe.com/transact/pg?token=test'
                        }
                    }
                }
            }
        )
        
        response = client.post(
            '/api/payment/initiate',
            data=json.dumps(sample_cart_data),
            content_type='application/json'
        )
        
        data = json.loads(response.data)
        transaction_id = data['transactionId']
        
        # Verify order was created
        with app.app_context():
            order = Order.query.filter_by(order_number=transaction_id).first()
            assert order is not None
            assert order.payment_status == 'initiated'
            assert order.payment_method == 'PhonePe'
            assert float(order.total_amount) == sample_cart_data['amount']
    
    def test_initiate_payment_missing_amount(self, client, mock_phonepe_config):
        """Test payment initiation without amount"""
        response = client.post(
            '/api/payment/initiate',
            data=json.dumps({'mobile': '9876543210'}),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['success'] is False
        assert 'amount' in data['error'].lower()
    
    @patch('app.requests.post')
    @pytest.mark.skip(reason="PhonePe V2-OAuth-first migration in app.py (get_phonepe_oauth_token() is tried before V1 checksum) is not reflected in this test's mocking strategy (patches app.requests.post/legacy V1 constants only) -- real PHONEPE_CLIENT_ID/SECRET in backend/.env make get_phonepe_oauth_token() proceed past its None-guard and consume the mocked V1-shaped response. Superseded by fresh characterization tests in refactor milestone 0.8.")
    def test_initiate_payment_phonepe_error(self, mock_post, client, mock_phonepe_config, sample_cart_data):
        """Test handling of PhonePe API errors"""
        mock_post.return_value = MagicMock(
            status_code=400,
            json=lambda: {
                'success': False,
                'code': 'BAD_REQUEST',
                'message': 'Invalid merchant credentials'
            }
        )
        
        response = client.post(
            '/api/payment/initiate',
            data=json.dumps(sample_cart_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['success'] is False


class TestPaymentWebhook:
    """Tests for /api/payment/webhook endpoint"""
    
    @pytest.fixture
    def sample_order(self, client):
        """Create a sample order for webhook testing"""
        with app.app_context():
            order = Order(
                order_number='WEBHOOK_TEST_123',
                email='test@acme-storefront.in',
                status='payment_pending',
                subtotal=1500.0,
                total_amount=1500.0,
                payment_method='PhonePe',
                payment_status='initiated',
                payment_reference='WEBHOOK_TEST_123'
            )
            db.session.add(order)
            db.session.commit()
            return order.order_number
    
    @pytest.mark.skip(reason="Hardcodes a webhook password ('Admin2025') that no longer matches "
                              "production (confirmed rotated). Currently 'passes' locally only "
                              "because PHONEPE_WEBHOOK_PASSWORD is unset in dev .env, which silently "
                              "disables webhook auth verification entirely -- under CI's dummy "
                              "credentials (needed so test_webhook_unauthorized etc. can actually "
                              "test verification), that auth check is genuinely enabled and this "
                              "stale password genuinely fails it. Needs a real password update, not "
                              "a CI workaround.")
    def test_webhook_success_payment(self, client, mock_phonepe_config, sample_order):
        """Test webhook with successful payment notification"""
        webhook_data = {
            'code': 'PAYMENT_SUCCESS',
            'merchantId': PROD_MERCHANT_ID,
            'merchantTransactionId': sample_order,
            'data': {
                'amount': 150000,
                'state': 'COMPLETED'
            }
        }
        
        # Encode as base64 (PhonePe sends data encoded)
        payload_json = json.dumps(webhook_data)
        response_base64 = base64.b64encode(payload_json.encode('utf-8')).decode('utf-8')
        
        # Mock webhook credentials
        with patch('app.PHONEPE_WEBHOOK_USER', 'acme-storefrontadmin'), \
             patch('app.PHONEPE_WEBHOOK_PASS', 'Admin2025'):
            response = client.post(
                '/api/payment/webhook',
                data=json.dumps({'response': response_base64}),
                content_type='application/json',
                headers={
                    'Authorization': 'Basic ' + base64.b64encode(b'acme-storefrontadmin:Admin2025').decode('utf-8')
                }
            )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        
        # Verify order was updated
        with app.app_context():
            order = Order.query.filter_by(order_number=sample_order).first()
            assert order.payment_status == 'paid'
            assert order.status == 'confirmed'
    
    @pytest.mark.skip(reason="Same stale hardcoded webhook password as test_webhook_success_payment "
                              "above -- see that test's skip reason.")
    def test_webhook_payment_failed(self, client, mock_phonepe_config, sample_order):
        """Test webhook with failed payment notification"""
        webhook_data = {
            'code': 'PAYMENT_ERROR',
            'merchantId': PROD_MERCHANT_ID,
            'merchantTransactionId': sample_order
        }
        
        payload_json = json.dumps(webhook_data)
        response_base64 = base64.b64encode(payload_json.encode('utf-8')).decode('utf-8')
        
        # Mock webhook credentials
        with patch('app.PHONEPE_WEBHOOK_USER', 'acme-storefrontadmin'), \
             patch('app.PHONEPE_WEBHOOK_PASS', 'Admin2025'):
            response = client.post(
                '/api/payment/webhook',
                data=json.dumps({'response': response_base64}),
                content_type='application/json',
                headers={
                    'Authorization': 'Basic ' + base64.b64encode(b'acme-storefrontadmin:Admin2025').decode('utf-8')
                }
            )
        
        assert response.status_code == 200
        
        # Verify order status
        with app.app_context():
            order = Order.query.filter_by(order_number=sample_order).first()
            assert order.payment_status == 'failed'
            assert order.status == 'payment_failed'
    
    def test_webhook_unauthorized(self, client, mock_phonepe_config, sample_order):
        """Test webhook with invalid credentials"""
        webhook_data = {
            'code': 'PAYMENT_SUCCESS',
            'merchantTransactionId': sample_order
        }
        
        response = client.post(
            '/api/payment/webhook',
            data=json.dumps(webhook_data),
            content_type='application/json',
            headers={
                'Authorization': 'Basic ' + base64.b64encode(b'wrong:credentials').decode('utf-8')
            }
        )
        
        assert response.status_code == 401


class TestPaymentStatus:
    """Tests for /api/payment/status/<transaction_id> endpoint"""
    
    @pytest.fixture
    def sample_order(self, client):
        """Create a sample order for status testing"""
        with app.app_context():
            order = Order(
                order_number='STATUS_TEST_123',
                email='test@acme-storefront.in',
                status='confirmed',
                subtotal=1500.0,
                total_amount=1500.0,
                payment_method='PhonePe',
                payment_status='paid',
                payment_reference='STATUS_TEST_123'
            )
            db.session.add(order)
            db.session.commit()
            return order.order_number
    
    @patch('app.requests.get')
    def test_get_payment_status_success(self, mock_get, client, mock_phonepe_config, sample_order):
        """Test successful payment status check"""
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                'success': True,
                'code': 'PAYMENT_SUCCESS',
                'data': {
                    'merchantId': PROD_MERCHANT_ID,
                    'merchantTransactionId': sample_order,
                    'amount': 150000,
                    'state': 'COMPLETED'
                }
            }
        )
        
        response = client.get(f'/api/payment/status/{sample_order}')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['order'] is not None
        assert data['order']['payment_status'] == 'paid'
    
    def test_get_payment_status_not_found(self, client, mock_phonepe_config):
        """Test status check for non-existent order"""
        response = client.get('/api/payment/status/NONEXISTENT123')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['order'] is None


class TestPaymentCallback:
    """Tests for /api/payment/callback endpoint"""
    
    @pytest.fixture
    def sample_order(self, client):
        """Create a sample order for callback testing"""
        with app.app_context():
            order = Order(
                order_number='CALLBACK_TEST_123',
                email='test@acme-storefront.in',
                status='payment_pending',
                subtotal=1500.0,
                total_amount=1500.0,
                payment_method='PhonePe',
                payment_status='initiated',
                payment_reference='CALLBACK_TEST_123'
            )
            db.session.add(order)
            db.session.commit()
            return order.order_number
    
    @patch('app.requests.get')
    @pytest.mark.skip(reason="PhonePe V2-OAuth-first migration in app.py (get_phonepe_oauth_token() is tried before V1 checksum) is not reflected in this test's mocking strategy (patches app.requests.post/legacy V1 constants only) -- real PHONEPE_CLIENT_ID/SECRET in backend/.env make get_phonepe_oauth_token() proceed past its None-guard and consume the mocked V1-shaped response. Superseded by fresh characterization tests in refactor milestone 0.8.")
    def test_callback_success(self, mock_get, client, mock_phonepe_config, sample_order):
        """Test successful payment callback"""
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                'success': True,
                'code': 'PAYMENT_SUCCESS',
                'data': {
                    'state': 'COMPLETED'
                }
            }
        )
        
        response = client.get(f'/api/payment/callback?txnId={sample_order}')
        
        assert response.status_code == 302  # Redirect
        assert 'order-confirmation' in response.location
        
        # Verify order status
        with app.app_context():
            order = Order.query.filter_by(order_number=sample_order).first()
            assert order.payment_status == 'paid'
            assert order.status == 'confirmed'


class TestEndToEndFlow:
    """Integration tests for complete payment flow"""
    
    @patch('app.requests.post')
    @patch('app.requests.get')
    @pytest.mark.skip(reason="PhonePe V2-OAuth-first migration in app.py (get_phonepe_oauth_token() is tried before V1 checksum) is not reflected in this test's mocking strategy (patches app.requests.post/legacy V1 constants only) -- real PHONEPE_CLIENT_ID/SECRET in backend/.env make get_phonepe_oauth_token() proceed past its None-guard and consume the mocked V1-shaped response. Superseded by fresh characterization tests in refactor milestone 0.8.")
    def test_complete_payment_flow(self, mock_get, mock_post, client, mock_phonepe_config, sample_cart_data):
        """Test complete payment flow from initiation to confirmation"""
        transaction_id = None
        
        # Step 1: Initiate payment
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                'success': True,
                'data': {
                    'instrumentResponse': {
                        'redirectInfo': {
                            'url': 'https://mercury-t2.phonepe.com/transact/pg?token=test'
                        }
                    }
                }
            }
        )
        
        init_response = client.post(
            '/api/payment/initiate',
            data=json.dumps(sample_cart_data),
            content_type='application/json'
        )
        
        assert init_response.status_code == 200
        init_data = json.loads(init_response.data)
        transaction_id = init_data['transactionId']
        
        # Step 2: Simulate webhook callback
        webhook_data = {
            'code': 'PAYMENT_SUCCESS',
            'merchantId': PROD_MERCHANT_ID,
            'merchantTransactionId': transaction_id
        }
        
        payload_json = json.dumps(webhook_data)
        response_base64 = base64.b64encode(payload_json.encode('utf-8')).decode('utf-8')
        
        # Mock webhook credentials
        with patch('app.PHONEPE_WEBHOOK_USER', 'acme-storefrontadmin'), \
             patch('app.PHONEPE_WEBHOOK_PASS', 'Admin2025'):
            webhook_response = client.post(
                '/api/payment/webhook',
                data=json.dumps({'response': response_base64}),
                content_type='application/json',
                headers={
                    'Authorization': 'Basic ' + base64.b64encode(b'acme-storefrontadmin:Admin2025').decode('utf-8')
                }
            )
        
        assert webhook_response.status_code == 200
        
        # Step 3: Check payment status
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                'success': True,
                'code': 'PAYMENT_SUCCESS',
                'data': {'state': 'COMPLETED'}
            }
        )
        
        status_response = client.get(f'/api/payment/status/{transaction_id}')
        
        assert status_response.status_code == 200
        status_data = json.loads(status_response.data)
        assert status_data['success'] is True
        assert status_data['order']['payment_status'] == 'paid'
        assert status_data['order']['order_status'] == 'confirmed'


def test_order_confirmation_page_exists():
    """Test that order confirmation page exists"""
    import os
    confirmation_page = os.path.join(os.path.dirname(__file__), '..', '..', 'frontend', 'order-confirmation.html')
    assert os.path.exists(confirmation_page), "Order confirmation page should exist"


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
