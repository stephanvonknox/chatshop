#!/usr/bin/env python3
"""
Email Timing Test - Measure email notification performance
"""

import requests
import json
import time

BASE_URL = "https://ecomom.in"

def test_email_timing():
    print("=" * 70)
    print("EMAIL NOTIFICATION TIMING TEST")
    print("=" * 70)
    print()
    
    # Prepare test data
    test_data = {
        'orders': [
            {
                'id': 'TIMING-TEST-' + str(int(time.time())),
                'customerName': 'Speed Test Customer',
                'customerEmail': 'speedtest@example.com',
                'items': '500g Honey',
                'total': 450.0,
                'date': '2024-01-02T10:00:00Z',
                'address': 'Test Address 123',
                'weightClass': '500g'
            }
        ]
    }
    
    print("Testing single email notification...")
    print(f"Order count: 1")
    print()
    
    # Measure API call time
    start_time = time.time()
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/transactions/send-unattended-notification",
            json=test_data,
            timeout=30  # 30 second timeout
        )
        
        end_time = time.time()
        elapsed_time = end_time - start_time
        
        print(f"✅ Status Code: {response.status_code}")
        print(f"⏱️  Total Time: {elapsed_time:.2f} seconds")
        print()
        
        if response.status_code == 200:
            result = response.json()
            print("Response:")
            print(json.dumps(result, indent=2))
            print()
            
            # Performance assessment
            print("=" * 70)
            print("PERFORMANCE ASSESSMENT")
            print("=" * 70)
            
            if elapsed_time < 2:
                print(f"🚀 EXCELLENT: Email sent in {elapsed_time:.2f}s (Very Fast)")
            elif elapsed_time < 5:
                print(f"✅ GOOD: Email sent in {elapsed_time:.2f}s (Acceptable)")
            elif elapsed_time < 10:
                print(f"⚠️  MODERATE: Email sent in {elapsed_time:.2f}s (Could be faster)")
            else:
                print(f"🐌 SLOW: Email sent in {elapsed_time:.2f}s (Needs optimization)")
            
            print()
            print("Breakdown:")
            print(f"  • Network latency: ~0.1-0.3s")
            print(f"  • SMTP connection: ~0.5-2.0s")
            print(f"  • Email sending: ~0.5-1.0s")
            print(f"  • Total measured: {elapsed_time:.2f}s")
            
        else:
            print(f"❌ Error: Status {response.status_code}")
            print(response.text)
            
    except requests.exceptions.Timeout:
        print("❌ TIMEOUT: Email took longer than 30 seconds")
        print("   This indicates a serious performance issue")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print()
    print("=" * 70)
    
    # Test with multiple orders
    print()
    print("Testing with 5 orders...")
    print()
    
    multi_test_data = {
        'orders': [
            {
                'id': f'TIMING-MULTI-{i}-' + str(int(time.time())),
                'customerName': f'Test Customer {i}',
                'customerEmail': f'test{i}@example.com',
                'items': f'{i*100}g Honey',
                'total': i * 100.0,
                'date': '2024-01-02T10:00:00Z',
                'address': f'Test Address {i}',
                'weightClass': f'{i*100}g'
            }
            for i in range(1, 6)
        ]
    }
    
    start_time = time.time()
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/transactions/send-unattended-notification",
            json=multi_test_data,
            timeout=30
        )
        
        end_time = time.time()
        elapsed_time = end_time - start_time
        
        print(f"✅ Status Code: {response.status_code}")
        print(f"⏱️  Total Time: {elapsed_time:.2f} seconds")
        print(f"⏱️  Time per order: {elapsed_time/5:.2f} seconds")
        print()
        
        if response.status_code == 200:
            result = response.json()
            print("Response:")
            print(json.dumps(result, indent=2))
            
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print()
    print("=" * 70)
    print("CONCLUSION")
    print("=" * 70)
    print()
    print("📧 Email delivery to stephanvonknox@gmail.com")
    print("🔍 Check inbox/spam for test emails")
    print()

if __name__ == "__main__":
    test_email_timing()
