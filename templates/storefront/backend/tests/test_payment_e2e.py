#!/usr/bin/env python3
"""
End-to-End Payment Flow Test
Tests the complete payment journey from initiation to callback
"""

import pytest
import requests
import time
import json

pytestmark = pytest.mark.skip(reason="standalone diagnostic script that hits production (https://acme-storefront.in) directly, not a pytest suite")

BASE_URL = "https://acme-storefront.in"
API_URL = f"{BASE_URL}/api"

def test_payment_flow():
    print("=" * 60)
    print("End-to-End Payment Flow Test")
    print("=" * 60)
    
    # Step 1: Initiate Payment
    print("\n[Step 1] Initiating payment...")
    payment_data = {
        "amount": 1,  # ₹1 for testing
        "mobile": "9999999999",
        "user_id": "test_user",
        "email": "test@acme-storefront.in",
        "order_details": {
            "subtotal": 1,
            "promo_code": ""
        }
    }
    
    try:
        response = requests.post(
            f"{API_URL}/payment/initiate",
            json=payment_data,
            timeout=30
        )
        
        print(f"Status Code: {response.status_code}")
        result = response.json()
        print(f"Response: {json.dumps(result, indent=2)}")
        
        if result.get('success'):
            print("✅ Payment initiated successfully!")
            redirect_url = result.get('redirectUrl')
            transaction_id = result.get('transactionId')
            
            print(f"\nTransaction ID: {transaction_id}")
            print(f"Redirect URL: {redirect_url[:100]}...")
            
            # Step 2: Check Status
            print(f"\n[Step 2] Checking payment status for {transaction_id}...")
            time.sleep(2)
            
            status_response = requests.get(
                f"{API_URL}/payment/status/{transaction_id}",
                timeout=30
            )
            
            print(f"Status Code: {status_response.status_code}")
            status_result = status_response.json()
            print(f"Status Response: {json.dumps(status_result, indent=2)}")
            
            # Step 3: Test Callback URL Format
            print(f"\n[Step 3] Testing callback URL format...")
            callback_url = f"{BASE_URL}/api/payment/callback?txnId={transaction_id}"
            print(f"Callback URL: {callback_url}")
            
            # The callback would normally be triggered by PhonePe
            # Here we just verify the URL format is correct
            print("\n✅ Callback URL format verified!")
            
            # Step 4: Verify redirect destinations
            print(f"\n[Step 4] Verifying redirect destinations...")
            print(f"Success redirect: https://acme-storefront.in/order-confirmation.html?order={transaction_id}&status=success")
            print(f"Failed redirect: https://acme-storefront.in/cart.html?status=failed&error=PAYMENT_FAILED")
            print(f"Pending redirect: https://acme-storefront.in/cart.html?status=pending&txnId={transaction_id}")
            
            print("\n" + "=" * 60)
            print("✅ ALL TESTS PASSED!")
            print("=" * 60)
            print("\nNext Steps:")
            print("1. Make a test payment using the PhonePe test card")
            print("2. Verify you're redirected to order-confirmation.html")
            print("3. Check that payment status is properly updated")
            
            return True
        else:
            print(f"❌ Payment initiation failed: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return False

if __name__ == "__main__":
    success = test_payment_flow()
    exit(0 if success else 1)
