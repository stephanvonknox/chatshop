#!/usr/bin/env python3
"""
Simple test to check if the root URL is working
"""
import requests
import time

def test_server():
    try:
        # Test root URL
        print("Testing http://localhost:5000/")
        response = requests.get('http://localhost:5000/', timeout=5)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            content = response.text
            print(f"Content Length: {len(content)} characters")
            print("First 200 characters:")
            print("-" * 50)
            print(content[:200])
            print("-" * 50)
            
            # Check if it contains our expected content
            if "Alpine Gold Honey API" in content:
                print("✅ Success! Welcome page is working correctly.")
            else:
                print("❌ Warning: Content doesn't contain expected text.")
        else:
            print(f"❌ Error: HTTP {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Error: Cannot connect to server. Is it running?")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    test_server()