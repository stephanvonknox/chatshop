#!/usr/bin/env python3
"""
Test manual transaction email notification flow
"""

import requests
import json
import time

BASE_URL = "https://ecomom.in"

def create_manual_transaction():
    """Create a manual transaction via API"""
    order_id = f"MANUAL-TEST-{int(time.time())}"
    
    payload = {
        "id": order_id,
        "customerName": "Manual Test Customer",
        "customerEmail": "manual@test.com",
        "address": "123 Test Street",
        "items": "1kg Honey",
        "weightClass": "1kg",
        "total": 999.00,
        "date": "2026-01-02T15:00:00Z",
        "paymentMethod": "Cash",
        "notes": "Email notification test"
    }
    
    print("=" * 70)
    print("MANUAL TRANSACTION EMAIL TEST")
    print("=" * 70)
    print()
    print(f"Creating manual transaction: {order_id}")
    print()
    
    try:
        # Create the transaction
        response = requests.post(
            f"{BASE_URL}/api/transactions",
            json=payload,
            timeout=10
        )
        
        print(f"Status: {response.status_code}")
        
        if response.status_code == 201:
            result = response.json()
            print(f"✅ Transaction created successfully")
            print(f"   Order ID: {result.get('transaction', {}).get('id', order_id)}")
            print()
            
            # Wait a moment for the transaction to be available
            print("Waiting 2 seconds for transaction to be available...")
            time.sleep(2)
            
            # Get current unattended count
            stats_response = requests.get(f"{BASE_URL}/api/transactions/stats")
            if stats_response.status_code == 200:
                stats = stats_response.json()
                pending_count = stats.get('pending_orders', 0)
                print(f"📊 Current unattended orders count: {pending_count}")
                print()
            
            print("=" * 70)
            print("INSTRUCTIONS")
            print("=" * 70)
            print()
            print("To test email notification:")
            print()
            print("1. Open https://ecomom.in/transactions.html in your browser")
            print("2. Open Browser Console (F12 → Console tab)")
            print("3. Watch for console logs showing:")
            print("   - 📊 Email check: count=X, lastCount=Y, isFirstRender=false")
            print("   - 🔔 New unattended orders detected!")
            print("   - ✅ Email notification sent successfully")
            print()
            print("4. The page auto-refreshes every 15 seconds")
            print("5. Email should trigger when count increases")
            print()
            print("OR test immediately:")
            print("1. While on transactions.html, add another manual transaction")
            print("2. Watch console for email notification logs")
            print("3. Check stephanvonknox@gmail.com inbox")
            print()
            print(f"✅ Test transaction {order_id} is now pending")
            print()
            
        else:
            print(f"❌ Failed to create transaction")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print("=" * 70)

if __name__ == "__main__":
    create_manual_transaction()
