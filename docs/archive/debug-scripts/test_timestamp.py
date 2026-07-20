#!/usr/bin/env python3
"""Test timestamp handling"""

import requests
import json
from datetime import datetime
import time

BASE_URL = "https://ecomom.in"

# Test 1: Create a transaction with current timestamp
print("=" * 70)
print("TIMESTAMP DIAGNOSTIC TEST")
print("=" * 70)
print()

current_time = datetime.now()
print(f"Current server time: {current_time}")
print(f"Current server time ISO: {current_time.isoformat()}")
print()

# Create a manual transaction with just a date (like the form does)
order_id = f"TIME-TEST-{int(time.time())}"
payload = {
    "id": order_id,
    "customerName": "Timestamp Test",
    "customerEmail": "time@test.com",
    "address": "Test",
    "items": "Test Item",
    "weightClass": "1kg",
    "total": 100.0,
    "date": "2026-01-02",  # Just date, no time
    "paymentMethod": "Cash"
}

print("Creating transaction with date:", payload['date'])
response = requests.post(f"{BASE_URL}/api/transactions", json=payload)
print(f"Status: {response.status_code}")

if response.status_code == 201:
    print("✅ Transaction created")
    print()
    
    # Wait and retrieve
    time.sleep(1)
    
    # Get the transaction back
    response = requests.get(f"{BASE_URL}/api/transactions")
    data = response.json()
    
    # Find our transaction
    our_transaction = None
    for t in data['transactions']:
        if t['id'] == order_id:
            our_transaction = t
            break
    
    if our_transaction:
        print("Retrieved transaction:")
        print(f"  ID: {our_transaction['id']}")
        print(f"  Date from API: {our_transaction['date']}")
        print(f"  Type: {type(our_transaction['date'])}")
        print()
        
        # Parse it like the frontend does
        date_str = our_transaction['date']
        parsed = datetime.fromisoformat(date_str) if 'T' in date_str else datetime.fromisoformat(date_str + 'T00:00:00')
        print(f"  Parsed datetime: {parsed}")
        print(f"  Formatted: {parsed.strftime('%d %b %Y, %I:%M %p')}")
        print()
        
        # Test with JavaScript-like parsing
        print("JavaScript Date() behavior simulation:")
        print(f"  new Date('{date_str}') would parse as:")
        # In JS, a string without time is parsed as local midnight
        print(f"    {date_str} → Midnight local time")
        
else:
    print(f"❌ Failed: {response.text}")

print()
print("=" * 70)
print("RECOMMENDED FIX")
print("=" * 70)
print()
print("The issue: Date inputs send '2026-01-02' (no time)")
print("Backend stores as: 2026-01-02T00:00:00 (midnight)")
print("Frontend parses: new Date('2026-01-02T00:00:00') → midnight")
print()
print("Solution: Add current time to date-only inputs on the frontend")
