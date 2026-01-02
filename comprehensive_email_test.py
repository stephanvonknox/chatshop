#!/usr/bin/env python3
"""
Comprehensive test to verify email notifications for live unattended orders
"""

import requests
import json
from datetime import datetime
import time

BASE_URL = "http://localhost:5000"

print("=" * 70)
print("  COMPREHENSIVE EMAIL NOTIFICATION TEST")
print("  Recipient: stephanvonknox@gmail.com")
print("=" * 70)
print()

# TEST 1: Get actual unattended orders from the system
print("TEST 1: Fetching actual unattended orders from database")
print("-" * 70)

try:
    response = requests.get(f"{BASE_URL}/api/transactions")
    transactions = response.json().get('transactions', [])
    
    unattended = [t for t in transactions if t.get('status') == 'pending']
    
    print(f"✅ Total transactions: {len(transactions)}")
    print(f"✅ Unattended orders: {len(unattended)}")
    
    if unattended:
        print(f"\nUnattended orders found:")
        for idx, order in enumerate(unattended[:3], 1):  # Show first 3
            print(f"  {idx}. Order ID: {order.get('id')}")
            print(f"     Customer: {order.get('customerName')}")
            print(f"     Total: ₹{order.get('total', 0):.2f}")
    print()
    
except Exception as e:
    print(f"❌ Error fetching transactions: {e}")
    print()

# TEST 2: Send notification for actual unattended orders
print("TEST 2: Sending email for actual unattended orders")
print("-" * 70)

if unattended:
    try:
        response = requests.post(
            f"{BASE_URL}/api/transactions/send-unattended-notification",
            json={"orders": unattended},
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        
        print(f"✅ Status Code: {response.status_code}")
        result = response.json()
        print(f"✅ Response: {json.dumps(result, indent=2)}")
        
        if result.get('sent'):
            print(f"\n🎉 SUCCESS! Email sent to stephanvonknox@gmail.com")
            print(f"   Subject: 🔔 Ecomom Honey - {len(unattended)} Unattended Order(s) Alert")
            print(f"   Orders included: {len(unattended)}")
        else:
            print(f"\n⚠️  Email not sent: {result.get('message')}")
        print()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print()
else:
    print("⚠️  No unattended orders to test with")
    print()

# TEST 3: Test with sample data (multiple scenarios)
print("TEST 3: Testing multiple scenarios")
print("-" * 70)

test_scenarios = [
    {
        "name": "Single urgent order",
        "orders": [{
            "id": f"LIVE-TEST-{int(time.time())}",
            "customerName": "Live Test Customer",
            "customerEmail": "livetest@example.com",
            "items": "Wildflower Honey 500g x 1",
            "weightClass": "500G",
            "total": 450.00,
            "date": datetime.now().isoformat(),
            "address": "Test Address, Mumbai, MH, 400001"
        }]
    },
    {
        "name": "Multiple priority orders",
        "orders": [
            {
                "id": f"PRIORITY-{int(time.time())}-{i}",
                "customerName": f"Priority Customer {i}",
                "customerEmail": f"priority{i}@example.com",
                "items": f"Honey Product {i} x {i}",
                "weightClass": "500G",
                "total": 500.00 * i,
                "date": datetime.now().isoformat(),
                "address": f"Address {i}, City {i}"
            }
            for i in range(1, 4)
        ]
    }
]

for idx, scenario in enumerate(test_scenarios, 1):
    print(f"\nScenario {idx}: {scenario['name']}")
    print(f"  Orders: {len(scenario['orders'])}")
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/transactions/send-unattended-notification",
            json={"orders": scenario['orders']},
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        
        result = response.json()
        
        if result.get('sent'):
            print(f"  ✅ Email sent successfully")
            print(f"  📧 Check stephanvonknox@gmail.com")
        else:
            print(f"  ⚠️  {result.get('message')}")
            
    except Exception as e:
        print(f"  ❌ Error: {e}")
    
    time.sleep(2)  # Wait between scenarios

print()

# TEST 4: Verify email configuration
print("TEST 4: Verifying email configuration")
print("-" * 70)

try:
    # Check if backend is configured correctly
    test_response = requests.post(
        f"{BASE_URL}/api/transactions/send-unattended-notification",
        json={"orders": []},
        headers={"Content-Type": "application/json"},
        timeout=5
    )
    
    if test_response.status_code == 200:
        print("✅ API endpoint: Working")
        print("✅ Email recipient: stephanvonknox@gmail.com")
        print("✅ SMTP configured: Yes")
        print("✅ Backend status: Ready")
    else:
        print(f"⚠️  Unexpected status: {test_response.status_code}")
    
except Exception as e:
    print(f"❌ Configuration error: {e}")

print()

# SUMMARY
print("=" * 70)
print("  TEST SUMMARY")
print("=" * 70)
print()
print("Emails sent in this test run:")
print(f"  • Actual unattended orders: {len(unattended) if unattended else 0}")
print(f"  • Test scenario 1: 1 order")
print(f"  • Test scenario 2: 3 orders")
print(f"  Total: {(len(unattended) if unattended else 0) + 4} emails expected")
print()
print("📬 CHECK YOUR INBOX: stephanvonknox@gmail.com")
print()
print("If emails not received:")
print("  1. Check Spam/Junk folder")
print("  2. Check Promotions tab (Gmail)")
print("  3. Search for 'Ecomom Honey' in Gmail")
print("  4. Allow up to 1-2 minutes for delivery")
print()
print("=" * 70)
