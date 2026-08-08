#!/usr/bin/env python3
"""
Live diagnostic for payment callback redirect issue
Monitors what's actually happening when callback is triggered
"""

import sys
sys.path.insert(0, '/root/goods/backend')

from app import app
from flask import request
import logging

# Enable detailed logging
logging.basicConfig(level=logging.DEBUG)

print("="*70)
print("PAYMENT CALLBACK DIAGNOSTIC TOOL")
print("="*70)

print("\n1. Testing if current deployed code has the fix...")

# Check deployed version
import subprocess
result = subprocess.run(
    ['grep', '-A', '5', 'def phonepe_callback', '/var/www/html/goods/backend/app.py'],
    capture_output=True,
    text=True
)

if 'https://acme-storefront.in/order-confirmation.html' in result.stdout:
    print("✅ Deployed code HAS the fixed redirect URLs")
else:
    print("❌ Deployed code MISSING the fixed redirect URLs")
    print("   Run: sudo cp /root/goods/backend/app.py /var/www/html/goods/backend/app.py")
    print("   Then: sudo systemctl restart alpine-goods-backend.service")

print("\n2. Checking status check function...")

result2 = subprocess.run(
    ['grep', '-A', '10', 'state == .COMPLETED', '/var/www/html/goods/backend/app.py'],
    capture_output=True,
    text=True
)

if 'PAYMENT_SUCCESS' in result2.stdout:
    print("✅ Status check maps COMPLETED → PAYMENT_SUCCESS")
else:
    print("❌ Status check NOT mapping COMPLETED correctly")

print("\n3. Testing actual callback flow...")

with app.test_client() as client:
    from unittest.mock import patch
    
    # Test 1: COMPLETED payment (should go to order-confirmation.html)
    print("\n   Test A: COMPLETED payment")
    with patch('app.check_payment_status_internal') as mock:
        mock.return_value = {
            'success': True,
            'payment_status': 'PAYMENT_SUCCESS',
            'code': 'PAYMENT_SUCCESS'
        }
        
        resp = client.get('/api/payment/callback?txnId=TEST_SUCCESS')
        if 'order-confirmation.html' in resp.location:
            print(f"   ✅ Redirects to: {resp.location}")
        else:
            print(f"   ❌ Wrong redirect: {resp.location}")
    
    # Test 2: PENDING payment (should go to cart.html)  
    print("\n   Test B: PENDING payment")
    with patch('app.check_payment_status_internal') as mock:
        mock.return_value = {
            'success': False,
            'payment_status': 'PAYMENT_PENDING',
            'code': 'PAYMENT_PENDING'
        }
        
        resp = client.get('/api/payment/callback?txnId=TEST_PENDING')
        if 'cart.html' in resp.location and 'pending' in resp.location:
            print(f"   ✅ Redirects to: {resp.location}")
        else:
            print(f"   ❌ Wrong redirect: {resp.location}")
    
    # Test 3: FAILED payment (should go to cart.html)
    print("\n   Test C: FAILED payment")
    with patch('app.check_payment_status_internal') as mock:
        mock.return_value = {
            'success': False,
            'payment_status': 'PAYMENT_FAILED',
            'code': 'PAYMENT_FAILED'
        }
        
        resp = client.get('/api/payment/callback?txnId=TEST_FAILED')
        if 'cart.html' in resp.location and 'failed' in resp.location:
            print(f"   ✅ Redirects to: {resp.location}")
        else:
            print(f"   ❌ Wrong redirect: {resp.location}")

print("\n4. PhonePe Test Card Information...")
print("   For testing successful payments in sandbox mode:")
print("   Card Number: 4242 4242 4242 4242")
print("   Expiry: Any future date")
print("   CVV: Any 3 digits")
print("   OTP: 123456")

print("\n5. Manual Testing Steps...")
print("   a. Go to: https://acme-storefront.in/cart.html")
print("   b. Add a product and proceed to checkout")
print("   c. Use PhonePe test card details above")
print("   d. Complete the payment")
print("   e. You should be redirected to order-confirmation.html")

print("\n6. If still redirecting to cart.html after payment success:")
print("   Check these possibilities:")
print("   a. PhonePe may be in sandbox mode and returning different status")
print("   b. Status API may need the PhonePe orderId instead of merchantOrderId")
print("   c. Callback may be receiving different txnId parameter")

print("\n" + "="*70)
print("DIAGNOSTIC COMPLETE")
print("="*70)
