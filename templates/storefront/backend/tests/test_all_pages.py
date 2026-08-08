#!/usr/bin/env python3
"""
Test script to verify all Acme Storefront pages are working
"""
import pytest
import requests

pytestmark = pytest.mark.skip(reason="standalone diagnostic script requiring a live server at localhost:5000, not a pytest suite")

def test_all_pages():
    base_url = 'http://localhost:5000'
    pages = {
        'Home': '/',
        'About Us': '/about', 
        'Contact Us': '/contact',
        'API Health': '/api/health',
        'Products': '/api/products',
        'Blog Posts': '/api/blog/posts'
    }
    
    print("🛍️ Acme Storefront - Page Testing")
    print("=" * 50)
    
    all_working = True
    
    for name, path in pages.items():
        try:
            url = base_url + path
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                status = "✅ Working"
                size = f"({len(response.text)} chars)" if path.startswith('/api') == False else f"({len(response.text)} chars JSON)"
            else:
                status = f"❌ Error {response.status_code}"
                size = ""
                all_working = False
                
            print(f"{name:12} | {status} {size}")
            
        except Exception as e:
            print(f"{name:12} | ❌ Failed - {str(e)[:30]}...")
            all_working = False
    
    print("=" * 50)
    if all_working:
        print("🎉 All pages working perfectly!")
        print("\n📋 Available URLs:")
        for name, path in pages.items():
            print(f"   • {name}: {base_url}{path}")
    else:
        print("⚠️  Some pages have issues.")
    
    return all_working

if __name__ == '__main__':
    test_all_pages()