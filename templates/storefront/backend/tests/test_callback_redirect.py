#!/usr/bin/env python3
"""
Test payment callback redirect logic with different payment statuses
"""

import sys
sys.path.insert(0, '/root/goods/backend')

from app import app
import pytest
from unittest.mock import patch, MagicMock

pytestmark = pytest.mark.skip(
    reason="Patches app.check_payment_status_internal, which moved to "
           "features/payments/usecases/payment.py::check_status_internal in refactor "
           "plan feature 12 -- patches no longer intercept the live call site, so "
           "unmocked tests would silently hit the real PhonePe API instead of failing "
           "loudly. Superseded by backend/tests/test_phonepe_characterization.py::TestCallback, "
           "which patches the correct (new) location.")

class TestCallbackRedirect:
    """Test that callback redirects to correct URLs based on payment status"""
    
    @pytest.fixture
    def client(self):
        app.config['TESTING'] = True
        with app.test_client() as client:
            yield client
    
    def test_successful_payment_redirects_to_confirmation(self, client):
        """Test that PAYMENT_SUCCESS status redirects to order-confirmation.html"""
        
        # Mock the status check to return success
        with patch('app.check_payment_status_internal') as mock_status:
            mock_status.return_value = {
                'success': True,
                'code': 'PAYMENT_SUCCESS',
                'payment_status': 'PAYMENT_SUCCESS',
                'data': {'state': 'COMPLETED'}
            }
            
            response = client.get('/api/payment/callback?txnId=TEST123')
            
            # Should redirect to order-confirmation.html
            assert response.status_code == 302
            assert 'order-confirmation.html' in response.location
            assert 'TEST123' in response.location
            assert 'status=success' in response.location
            print(f"✅ SUCCESS redirect: {response.location}")
    
    def test_pending_payment_redirects_to_cart(self, client):
        """Test that PAYMENT_PENDING status redirects to cart.html"""
        
        with patch('app.check_payment_status_internal') as mock_status:
            mock_status.return_value = {
                'success': False,
                'code': 'PAYMENT_PENDING',
                'payment_status': 'PAYMENT_PENDING',
                'data': {'state': 'PENDING'}
            }
            
            response = client.get('/api/payment/callback?txnId=TEST456')
            
            # Should redirect to cart.html with pending status
            assert response.status_code == 302
            assert 'cart.html' in response.location
            assert 'status=pending' in response.location
            print(f"✅ PENDING redirect: {response.location}")
    
    def test_failed_payment_redirects_to_cart(self, client):
        """Test that PAYMENT_FAILED status redirects to cart.html"""
        
        with patch('app.check_payment_status_internal') as mock_status:
            mock_status.return_value = {
                'success': False,
                'code': 'PAYMENT_FAILED',
                'payment_status': 'PAYMENT_FAILED',
                'data': {'state': 'FAILED'}
            }
            
            response = client.get('/api/payment/callback?txnId=TEST789')
            
            # Should redirect to cart.html with failed status
            assert response.status_code == 302
            assert 'cart.html' in response.location
            assert 'status=failed' in response.location
            print(f"✅ FAILED redirect: {response.location}")
    
    def test_v2_completed_state_mapped_correctly(self, client):
        """Test that V2 API 'COMPLETED' state maps to PAYMENT_SUCCESS"""
        
        # Simulate what V2 API actually returns
        with patch('app.check_payment_status_internal') as mock_status:
            # This is what check_payment_status_internal should return for COMPLETED
            mock_status.return_value = {
                'success': True,  # Should be True for completed
                'code': 'PAYMENT_SUCCESS',
                'payment_status': 'PAYMENT_SUCCESS',
                'data': {
                    'state': 'COMPLETED',
                    'orderId': 'OMO123456',
                    'amount': 100
                }
            }
            
            response = client.get('/api/payment/callback?txnId=TEST_COMPLETED')
            
            assert response.status_code == 302
            assert 'order-confirmation.html' in response.location
            print(f"✅ V2 COMPLETED state redirect: {response.location}")

def test_actual_status_check_function():
    """Test the actual check_payment_status_internal function with V2 API"""
    from app import check_payment_status_internal
    
    print("\n" + "="*60)
    print("Testing actual V2 API status check...")
    print("="*60)
    
    # Test with a recent transaction ID (will be PENDING since not paid)
    result = check_payment_status_internal('MT8A8D3A2D10FD4D3A')
    
    print(f"\nTransaction: MT8A8D3A2D10FD4D3A")
    print(f"Success: {result.get('success')}")
    print(f"Code: {result.get('code')}")
    print(f"Payment Status: {result.get('payment_status')}")
    print(f"State: {result.get('data', {}).get('state')}")
    
    # Verify the mapping is correct
    state = result.get('data', {}).get('state', '').upper()
    
    if state == 'COMPLETED':
        assert result.get('success') == True, "❌ COMPLETED should set success=True"
        assert result.get('payment_status') == 'PAYMENT_SUCCESS', "❌ COMPLETED should map to PAYMENT_SUCCESS"
        print("✅ COMPLETED state correctly mapped to PAYMENT_SUCCESS")
    elif state == 'PENDING':
        assert result.get('payment_status') == 'PAYMENT_PENDING', "❌ PENDING should map to PAYMENT_PENDING"
        print("✅ PENDING state correctly mapped")
    elif state == 'FAILED':
        assert result.get('payment_status') == 'PAYMENT_FAILED', "❌ FAILED should map to PAYMENT_FAILED"
        print("✅ FAILED state correctly mapped")
    
    print("\n" + "="*60)

if __name__ == '__main__':
    # Run pytest
    print("Running callback redirect tests...\n")
    pytest.main([__file__, '-v', '--tb=short'])
    
    # Run actual API test
    test_actual_status_check_function()
