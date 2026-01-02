#!/usr/bin/env python3
"""
Quick test to verify the API endpoint is accessible
"""

import requests
import json

# Test the API endpoint
url = "http://localhost:5000/api/transactions/send-unattended-notification"

print("Testing API endpoint...")
print(f"URL: {url}")

try:
    # Send a minimal test
    response = requests.post(
        url,
        json={"orders": []},
        headers={"Content-Type": "application/json"},
        timeout=5
    )
    
    print(f"✅ Status Code: {response.status_code}")
    print(f"✅ Response: {response.json()}")
    
    if response.status_code == 200:
        print("\n✅ SUCCESS: API endpoint is working!")
    else:
        print("\n⚠️ WARNING: API returned non-200 status")
        
except Exception as e:
    print(f"❌ ERROR: {str(e)}")
    print("\n❌ FAILED: Could not connect to API")
