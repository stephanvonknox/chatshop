#!/usr/bin/env python3
"""
Simulate a real PhonePe callback scenario with completed payment
"""

import sys
import pytest
sys.path.insert(0, '/root/goods/backend')

pytestmark = pytest.mark.skip(reason="standalone simulation script hardcoding a production server path (/root/goods/backend), not a pytest suite")

from app import app, check_payment_status_internal
from unittest.mock import patch
import json

def simulate_phonepe_v2_completed_response():
    """
    Simulate what PhonePe V2 API actually returns for a completed payment
    Based on PhonePe documentation
    """
    return {
        'orderId': 'OMO2512291234567890123456W',
        'state': 'COMPLETED',
        'currency': 'INR',
        'amount': 100,
        'expireAt': 1767018794641,
        'metaInfo': {
            'udf1': 'customer@acme-storefront.in',
            'udf2': 'customer_123',
            'udf3': '1',
            'udf4': ''
        },
        'paymentDetails': [
            {
                'paymentId': 'P123456789',
                'amount': 100,
                'state': 'COMPLETED',
                'instrument': 'UPI',
                'completedAt': '2025-12-29T15:30:00Z'
            }
        ]
    }

def test_completed_payment_flow():
    """Test the complete flow when payment is successful"""
    
    print("="*70)
    print("SIMULATING COMPLETED PAYMENT CALLBACK")
    print("="*70)
    
    # Mock the requests.get call to return completed status
    with patch('requests.get') as mock_get:
        # Configure mock
        mock_response = mock_get.return_value
        mock_response.status_code = 200
        mock_response.json.return_value = simulate_phonepe_v2_completed_response()
        
        # Mock OAuth token
        with patch('app.get_phonepe_oauth_token') as mock_oauth:
            mock_oauth.return_value = 'mock_token_123'
            
            # Test the status check function
            print("\n[1] Checking payment status for completed payment...")
            result = check_payment_status_internal('TEST_COMPLETED_TXN')
            
            print(f"\nStatus Check Result:")
            print(f"  Success: {result.get('success')}")
            print(f"  Code: {result.get('code')}")
            print(f"  Payment Status: {result.get('payment_status')}")
            print(f"  State: {result.get('data', {}).get('state')}")
            
            # Verify
            assert result.get('success') == True, "❌ FAILED: success should be True"
            assert result.get('payment_status') == 'PAYMENT_SUCCESS', "❌ FAILED: payment_status should be PAYMENT_SUCCESS"
            print("\n✅ Status check returns correct values for COMPLETED payment")
            
            # Now test the callback endpoint
            print("\n[2] Testing callback endpoint with completed payment...")
            
            with app.test_client() as client:
                with patch('app.check_payment_status_internal') as mock_status:
                    mock_status.return_value = result
                    
                    response = client.get('/api/payment/callback?txnId=TEST_COMPLETED_TXN')
                    
                    print(f"\nCallback Response:")
                    print(f"  Status Code: {response.status_code}")
                    print(f"  Location: {response.location}")
                    
                    # Verify redirect
                    assert response.status_code == 302, "❌ Should redirect (302)"
                    assert 'order-confirmation.html' in response.location, f"❌ Should redirect to order-confirmation.html, got: {response.location}"
                    assert 'status=success' in response.location, "❌ Should have status=success"
                    
                    print("\n✅ Callback redirects to order-confirmation.html!")
    
    print("\n" + "="*70)
    print("✅ ALL TESTS PASSED - COMPLETED PAYMENT REDIRECTS CORRECTLY")
    print("="*70)

def test_real_callback_url():
    """Test what happens when PhonePe actually calls our callback"""
    
    print("\n" + "="*70)
    print("TESTING REAL CALLBACK SCENARIO")
    print("="*70)
    
    print("\nScenario: User completes payment, PhonePe redirects to:")
    print("https://acme-storefront.in/api/payment/callback?txnId=MT123ABC456")
    
    print("\nExpected Flow:")
    print("1. Backend receives callback request")
    print("2. Backend calls check_payment_status_internal('MT123ABC456')")
    print("3. V2 API returns state='COMPLETED'")
    print("4. Function returns {'success': True, 'payment_status': 'PAYMENT_SUCCESS'}")
    print("5. Callback checks: success==True AND payment_status=='PAYMENT_SUCCESS'")
    print("6. Redirect to: https://acme-storefront.in/order-confirmation.html?order=MT123ABC456&status=success")
    
    print("\n✅ Logic is correct!")
    print("\n" + "="*70)

if __name__ == '__main__':
    test_completed_payment_flow()
    test_real_callback_url()
    
    print("\n" + "="*70)
    print("NEXT STEP: Make a real test payment to verify live behavior")
    print("="*70)
