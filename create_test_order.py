#!/usr/bin/env python3
"""
Create a test manual transaction to trigger email notification on live page
"""

import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:5000"

print("=" * 70)
print("  CREATING TEST ORDER TO TRIGGER LIVE EMAIL NOTIFICATION")
print("=" * 70)
print()

# Create a new manual transaction
order_data = {
    "id": f"EMAIL-TRIGGER-TEST-{int(datetime.now().timestamp())}",
    "date": datetime.now().isoformat(),
    "customerName": "Email Test Customer",
    "customerEmail": "emailtest@example.com",
    "address": "Test Address for Email Trigger, Mumbai, MH, 400001",
    "items": "Wildflower Honey 500g x 2 (Email Trigger Test)",
    "weightClass": "500G",
    "total": 899.00,
    "paymentMethod": "UPI",
    "notes": "Test order to trigger email notification"
}

print("Creating new test order...")
print(f"Order ID: {order_data['id']}")
print(f"Customer: {order_data['customerName']}")
print(f"Total: ₹{order_data['total']:.2f}")
print()

try:
    # Create the order
    response = requests.post(
        f"{BASE_URL}/api/transactions",
        json=order_data,
        headers={"Content-Type": "application/json"},
        timeout=10
    )
    
    if response.status_code == 201:
        result = response.json()
        print(f"✅ Order created successfully!")
        print(f"   Order ID: {result.get('id')}")
        print()
        
        print("=" * 70)
        print("  WHAT SHOULD HAPPEN NOW")
        print("=" * 70)
        print()
        print("1. The new order appears in transactions with status 'pending'")
        print()
        print("2. Within 15 seconds, the transactions page auto-refreshes")
        print()
        print("3. Frontend detects unattended count changed")
        print()
        print("4. Email sent to stephanvonknox@gmail.com automatically")
        print()
        print("=" * 70)
        print("  TO VERIFY")
        print("=" * 70)
        print()
        print("Option 1: Open browser to https://ecomom.in/transactions.html")
        print("  • Press F12 to open console")
        print("  • Look for: '🔔 New unattended orders detected!'")
        print("  • Look for: 'Email notification sent successfully'")
        print()
        print("Option 2: Wait 1-2 minutes and check stephanvonknox@gmail.com")
        print()
        print("Option 3: Manually trigger notification now:")
        print("  python3 /root/honey/comprehensive_email_test.py")
        print()
        
    else:
        print(f"❌ Failed to create order: {response.status_code}")
        print(f"   Response: {response.text}")
        
except Exception as e:
    print(f"❌ Error: {e}")

print()
