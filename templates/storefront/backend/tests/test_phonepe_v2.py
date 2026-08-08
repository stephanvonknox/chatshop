#!/usr/bin/env python3
"""
Test PhonePe V2 API (OAuth-based Standard Checkout)

Instructions:
1. Log in to PhonePe Business Dashboard: https://business.phonepe.com/
2. Go to Developer Settings
3. Find your API credentials:
   - Client ID
   - Client Secret  
   - Client Version (usually '1')
4. Update the credentials below and run this script
"""

import os
import json
import pytest
import requests
import uuid
from dotenv import load_dotenv

pytestmark = pytest.mark.skip(reason="standalone manual script requiring real PhonePe Business Dashboard credentials and a token obtained by hand (test_payment_initiation takes a 'token' param, not a fixture), not a pytest suite")

# Load environment variables
load_dotenv()

# V2 API Credentials - Get these from PhonePe Business Dashboard
PHONEPE_CLIENT_ID = os.environ.get('PHONEPE_CLIENT_ID', '')
PHONEPE_CLIENT_SECRET = os.environ.get('PHONEPE_CLIENT_SECRET', '')
PHONEPE_CLIENT_VERSION = os.environ.get('PHONEPE_CLIENT_VERSION', '1')
PHONEPE_ENV = os.environ.get('PHONEPE_ENV', 'production')

if PHONEPE_ENV == 'sandbox':
    AUTH_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token'
    PAY_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox/checkout/v2/pay'
else:
    AUTH_URL = 'https://api.phonepe.com/apis/identity-manager/v1/oauth/token'
    PAY_URL = 'https://api.phonepe.com/apis/pg/checkout/v2/pay'

def get_oauth_token():
    """Get OAuth access token from PhonePe"""
    print(f"\n=== Getting OAuth Token ===")
    print(f"Auth URL: {AUTH_URL}")
    print(f"Client ID: {PHONEPE_CLIENT_ID[:10]}... (truncated)" if PHONEPE_CLIENT_ID else "Client ID: NOT SET")
    
    if not PHONEPE_CLIENT_ID or not PHONEPE_CLIENT_SECRET:
        print("❌ ERROR: PHONEPE_CLIENT_ID and PHONEPE_CLIENT_SECRET are required!")
        print("\nPlease add these to your .env file:")
        print("  PHONEPE_CLIENT_ID=your_client_id")
        print("  PHONEPE_CLIENT_SECRET=your_client_secret")
        print("  PHONEPE_CLIENT_VERSION=1")
        return None
    
    try:
        response = requests.post(
            AUTH_URL,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            data={
                'client_id': PHONEPE_CLIENT_ID,
                'client_version': PHONEPE_CLIENT_VERSION,
                'client_secret': PHONEPE_CLIENT_SECRET,
                'grant_type': 'client_credentials'
            },
            timeout=30
        )
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print("✅ OAuth token obtained successfully!")
            print(f"Token Type: {data.get('token_type')}")
            print(f"Expires At: {data.get('expires_at')}")
            return data.get('access_token')
        else:
            print(f"❌ Failed: {response.text}")
            return None
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return None

def test_payment_initiation(token):
    """Test payment initiation with V2 API"""
    print(f"\n=== Testing Payment Initiation ===")
    print(f"Pay URL: {PAY_URL}")
    
    if not token:
        print("❌ No OAuth token available. Cannot proceed.")
        return
    
    transaction_id = f"TEST{uuid.uuid4().hex[:12].upper()}"
    
    payload = {
        "merchantOrderId": transaction_id,
        "amount": 100,  # 1 INR in paise
        "expireAfter": 1200,
        "paymentFlow": {
            "type": "PG_CHECKOUT",
            "message": "Test Payment for Acme Storefront",
            "merchantUrls": {
                "redirectUrl": "https://acme-storefront.in/api/payment/callback?txnId=" + transaction_id
            }
        }
    }
    
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'O-Bearer {token}'
    }
    
    try:
        response = requests.post(PAY_URL, json=payload, headers=headers, timeout=30)
        
        print(f"Status Code: {response.status_code}")
        resp_data = response.json()
        print(f"Response: {json.dumps(resp_data, indent=2)}")
        
        if response.status_code == 200 and resp_data.get('redirectUrl'):
            print("\n✅ SUCCESS! Payment initiation works!")
            print(f"Redirect URL: {resp_data.get('redirectUrl')}")
            print(f"Order ID: {resp_data.get('orderId')}")
            return True
        else:
            print(f"\n❌ Payment initiation failed: {resp_data.get('message', 'Unknown error')}")
            return False
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("PhonePe V2 API (Standard Checkout) Test")
    print("=" * 60)
    print(f"Environment: {PHONEPE_ENV}")
    
    token = get_oauth_token()
    if token:
        test_payment_initiation(token)
    else:
        print("\n" + "=" * 60)
        print("HOW TO FIX:")
        print("=" * 60)
        print("""
1. Log in to PhonePe Business Dashboard:
   https://business.phonepe.com/

2. Navigate to: Developer Settings > API Keys

3. Copy these credentials:
   - Client ID
   - Client Secret
   - Client Version (usually '1')

4. Add them to /root/goods/backend/.env:
   PHONEPE_CLIENT_ID=your_client_id_here
   PHONEPE_CLIENT_SECRET=your_client_secret_here
   PHONEPE_CLIENT_VERSION=1

5. Restart the backend:
   sudo systemctl restart alpine-goods-backend.service

6. Run this test again:
   cd /root/goods/backend && source venv/bin/activate
   python test_phonepe_v2.py
""")
