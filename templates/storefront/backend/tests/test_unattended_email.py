#!/usr/bin/env python3
"""
Test script for unattended order email notifications
"""

import pytest
import requests
import json
from datetime import datetime

pytestmark = pytest.mark.skip(reason="standalone diagnostic script requiring a live server at localhost:5000, not a pytest suite")

# Test configuration
BASE_URL = "http://localhost:5000"
ENDPOINT = f"{BASE_URL}/api/transactions/send-unattended-notification"

def test_email_notification():
    """Test sending email notification for unattended orders"""
    
    print("=" * 60)
    print("Testing Unattended Order Email Notification")
    print("=" * 60)
    
    # Sample unattended orders data
    test_orders = [
        {
            "id": "TEST-001",
            "customerName": "John Doe",
            "customerEmail": "john.doe@example.com",
            "items": "Wildflower Goods 500g x 2, Acacia Goods 1kg x 1",
            "weightClass": "500G, 1KG",
            "total": 1299.00,
            "date": datetime.now().isoformat(),
            "address": "123 Main Street, Mumbai, Maharashtra, 400001"
        },
        {
            "id": "TEST-002",
            "customerName": "Jane Smith",
            "customerEmail": "jane.smith@example.com",
            "items": "Forest Goods 250g x 3",
            "weightClass": "250G",
            "total": 750.00,
            "date": datetime.now().isoformat(),
            "address": "456 Park Avenue, Delhi, Delhi, 110001"
        }
    ]
    
    print(f"\n📧 Sending email notification for {len(test_orders)} test orders...")
    print(f"Endpoint: {ENDPOINT}")
    
    try:
        response = requests.post(
            ENDPOINT,
            json={"orders": test_orders},
            headers={"Content-Type": "application/json"}
        )
        
        print(f"\n✅ Response Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Success: {result.get('message', 'Email sent')}")
            print(f"   Sent: {result.get('sent', False)}")
            print(f"   Count: {result.get('count', 0)}")
            
            print("\n" + "=" * 60)
            print("✅ TEST PASSED - Email notification sent successfully!")
            print("=" * 60)
            print("\n📬 Please check acmestorefront@gmail.com for the test email.")
            return True
        else:
            print(f"❌ Error: {response.text}")
            print("\n" + "=" * 60)
            print("❌ TEST FAILED - Email notification not sent")
            print("=" * 60)
            return False
            
    except Exception as e:
        print(f"❌ Exception occurred: {str(e)}")
        print("\n" + "=" * 60)
        print("❌ TEST FAILED - Exception during email send")
        print("=" * 60)
        return False

def test_empty_orders():
    """Test with empty orders list"""
    
    print("\n" + "=" * 60)
    print("Testing Empty Orders List")
    print("=" * 60)
    
    try:
        response = requests.post(
            ENDPOINT,
            json={"orders": []},
            headers={"Content-Type": "application/json"}
        )
        
        print(f"✅ Response Status Code: {response.status_code}")
        result = response.json()
        print(f"✅ Message: {result.get('message', 'No message')}")
        
        if response.status_code == 200 and not result.get('sent', True):
            print("✅ Correctly handled empty orders list")
            return True
        else:
            print("⚠️  Unexpected response for empty orders")
            return False
            
    except Exception as e:
        print(f"❌ Exception: {str(e)}")
        return False

def test_single_order():
    """Test with a single order"""
    
    print("\n" + "=" * 60)
    print("Testing Single Order Notification")
    print("=" * 60)
    
    single_order = [{
        "id": "SINGLE-TEST-001",
        "customerName": "Test Customer",
        "customerEmail": "test@example.com",
        "items": "Premium Goods Gift Box x 1",
        "weightClass": "Mixed",
        "total": 2500.00,
        "date": datetime.now().isoformat(),
        "address": "789 Test Road, Bangalore, Karnataka, 560001"
    }]
    
    try:
        response = requests.post(
            ENDPOINT,
            json={"orders": single_order},
            headers={"Content-Type": "application/json"}
        )
        
        print(f"✅ Response Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Success: {result.get('message', 'Email sent')}")
            print("\n📬 Please check acmestorefront@gmail.com for the single order test email.")
            return True
        else:
            print(f"❌ Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Exception: {str(e)}")
        return False

if __name__ == "__main__":
    print("\n🛍️ Acme Storefront - Unattended Order Email Test Suite 🛍️\n")
    
    results = []
    
    # Test 1: Multiple orders
    results.append(("Multiple Orders Test", test_email_notification()))
    
    # Test 2: Empty orders
    results.append(("Empty Orders Test", test_empty_orders()))
    
    # Test 3: Single order
    results.append(("Single Order Test", test_single_order()))
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{status}: {test_name}")
    
    print("\n" + "=" * 60)
    print(f"Results: {passed}/{total} tests passed")
    print("=" * 60)
    
    if passed == total:
        print("\n🎉 All tests passed! Email notification system is working correctly.")
    else:
        print("\n⚠️  Some tests failed. Please check the configuration.")
    
    print("\n📝 Note: Make sure to configure SMTP settings in .env file:")
    print("   - SMTP_SERVER (default: smtp.gmail.com)")
    print("   - SMTP_PORT (default: 587)")
    print("   - SMTP_USERNAME (your Gmail address)")
    print("   - SMTP_PASSWORD (your Gmail app password)")
    print("\n")
