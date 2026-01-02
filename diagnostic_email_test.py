#!/usr/bin/env python3
"""
Diagnostic test for email notification flow
"""

import requests
import json
import time

BASE_URL = "https://ecomom.in"

def get_current_state():
    """Get current transaction state"""
    response = requests.get(f"{BASE_URL}/api/transactions")
    if response.status_code == 200:
        data = response.json()
        transactions = data.get('transactions', [])
        pending = [t for t in transactions if t['status'] == 'pending']
        attended = [t for t in transactions if t['status'] == 'attended']
        return {
            'total': len(transactions),
            'pending': len(pending),
            'attended': len(attended),
            'pending_orders': pending[:3]  # Show first 3
        }
    return None

def test_flow():
    print("=" * 70)
    print("EMAIL NOTIFICATION DIAGNOSTIC TEST")
    print("=" * 70)
    print()
    
    # Step 1: Get initial state
    print("STEP 1: Getting initial state...")
    print("-" * 70)
    initial_state = get_current_state()
    if initial_state:
        print(f"✅ Total transactions: {initial_state['total']}")
        print(f"✅ Pending (unattended): {initial_state['pending']}")
        print(f"✅ Attended: {initial_state['attended']}")
        print()
        print("Sample pending orders:")
        for order in initial_state['pending_orders']:
            print(f"  - {order['id']}: {order['customerName']} (₹{order['total']})")
        print()
    else:
        print("❌ Failed to get initial state")
        return
    
    initial_pending_count = initial_state['pending']
    
    # Step 2: Create a new manual transaction
    print("STEP 2: Creating new manual transaction...")
    print("-" * 70)
    
    order_id = f"DIAG-TEST-{int(time.time())}"
    payload = {
        "id": order_id,
        "customerName": "Diagnostic Test Customer",
        "customerEmail": "diagnostic@test.com",
        "address": "Test Address",
        "items": "500g Honey",
        "weightClass": "500g",
        "total": 450.00,
        "date": "2026-01-02T15:30:00Z",
        "paymentMethod": "Cash",
        "notes": "Email flow diagnostic test"
    }
    
    response = requests.post(f"{BASE_URL}/api/transactions", json=payload)
    
    if response.status_code == 201:
        print(f"✅ Transaction created: {order_id}")
        print()
    else:
        print(f"❌ Failed to create transaction: {response.status_code}")
        print(response.text)
        return
    
    # Step 3: Wait and check new state
    print("STEP 3: Waiting 2 seconds and checking new state...")
    print("-" * 70)
    time.sleep(2)
    
    new_state = get_current_state()
    if new_state:
        print(f"✅ Total transactions: {new_state['total']}")
        print(f"✅ Pending (unattended): {new_state['pending']}")
        print(f"✅ Attended: {new_state['attended']}")
        print()
        
        pending_diff = new_state['pending'] - initial_pending_count
        if pending_diff > 0:
            print(f"🔔 Pending count INCREASED by {pending_diff}")
            print(f"   Before: {initial_pending_count}")
            print(f"   After: {new_state['pending']}")
            print()
            print("✅ This SHOULD trigger an email notification on the frontend!")
            print()
        else:
            print(f"⚠️  Pending count did NOT increase")
            print(f"   Before: {initial_pending_count}")
            print(f"   After: {new_state['pending']}")
            print()
    
    # Step 4: Simulate what the frontend should do
    print("STEP 4: Testing email notification endpoint...")
    print("-" * 70)
    
    # Get the actual pending orders
    all_pending = [t for t in requests.get(f"{BASE_URL}/api/transactions").json()['transactions'] 
                   if t['status'] == 'pending']
    
    email_data = {
        'orders': all_pending
    }
    
    print(f"Sending notification for {len(all_pending)} pending orders...")
    
    start_time = time.time()
    email_response = requests.post(
        f"{BASE_URL}/api/transactions/send-unattended-notification",
        json=email_data
    )
    elapsed = time.time() - start_time
    
    if email_response.status_code == 200:
        result = email_response.json()
        print(f"✅ Email sent successfully in {elapsed:.2f}s")
        print(f"   {result.get('message')}")
        print()
    else:
        print(f"❌ Email failed: {email_response.status_code}")
        print(email_response.text)
        print()
    
    # Final instructions
    print("=" * 70)
    print("FRONTEND TESTING INSTRUCTIONS")
    print("=" * 70)
    print()
    print("Now test on the actual page:")
    print()
    print("1. Open: https://ecomom.in/transactions.html")
    print("2. Press F12 to open Browser Console")
    print("3. Look for these logs on page load:")
    print(f"   📊 Email check: count={new_state['pending']}, lastCount=0, isFirstRender=true")
    print()
    print("4. Click 'Add Manual Transaction' and submit")
    print("5. After submission, look for:")
    print(f"   📊 Email check: count={new_state['pending']+1}, lastCount={new_state['pending']}, isFirstRender=false")
    print("   🔔 New unattended orders detected!")
    print("   ✅ Email notification sent successfully")
    print()
    print("6. Check stephanvonknox@gmail.com inbox/spam")
    print()
    print("=" * 70)
    print()
    print(f"✅ Diagnostic test transaction created: {order_id}")
    print(f"📊 Current pending count: {new_state['pending']}")
    print(f"📧 Email sent to: stephanvonknox@gmail.com")
    print()

if __name__ == "__main__":
    test_flow()
