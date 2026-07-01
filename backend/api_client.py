#!/usr/bin/env python3
"""
Ecomom Honey Backend API Client
===================================

A Python client library for interacting with the Ecomom Honey backend API.
Useful for frontend integration, testing, and external integrations.
"""

import requests
import json
from typing import Dict, List, Optional, Any
from urllib.parse import urljoin

class EcomomAPIClient:
    """Client for Ecomom Honey API"""
    
    def __init__(self, base_url: str = "http://localhost:5000", api_key: Optional[str] = None):
        """
        Initialize the API client
        
        Args:
            base_url: Base URL of the API
            api_key: Optional API key for authentication
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.session = requests.Session()
        
        if api_key:
            self.session.headers.update({'Authorization': f'Bearer {api_key}'})
        
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make HTTP request to API"""
        url = urljoin(f"{self.base_url}/api/", endpoint.lstrip('/'))
        
        try:
            response = self.session.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise APIError(f"Request failed: {str(e)}")
        except json.JSONDecodeError:
            raise APIError("Invalid JSON response")
    
    # Product Methods
    def get_products(self, **filters) -> Dict[str, Any]:
        """Get products with optional filters"""
        return self._make_request('GET', 'products', params=filters)
    
    def get_product(self, slug: str) -> Dict[str, Any]:
        """Get single product by slug"""
        return self._make_request('GET', f'products/{slug}')
    
    def add_product_review(self, product_id: int, rating: int, title: str, comment: str) -> Dict[str, Any]:
        """Add review to product"""
        data = {
            'rating': rating,
            'title': title,
            'comment': comment
        }
        return self._make_request('POST', f'products/{product_id}/reviews', json=data)
    
    # Category Methods
    def get_categories(self) -> Dict[str, Any]:
        """Get all categories"""
        return self._make_request('GET', 'categories')
    
    # Cart Methods
    def get_cart(self) -> Dict[str, Any]:
        """Get current cart"""
        return self._make_request('GET', 'cart')
    
    def add_to_cart(self, product_id: int, quantity: int = 1) -> Dict[str, Any]:
        """Add item to cart"""
        data = {
            'product_id': product_id,
            'quantity': quantity
        }
        return self._make_request('POST', 'cart/add', json=data)
    
    def update_cart_item(self, item_id: int, quantity: int) -> Dict[str, Any]:
        """Update cart item quantity"""
        data = {
            'item_id': item_id,
            'quantity': quantity
        }
        return self._make_request('PUT', 'cart/update', json=data)
    
    def remove_from_cart(self, item_id: int) -> Dict[str, Any]:
        """Remove item from cart"""
        return self._make_request('DELETE', f'cart/remove/{item_id}')
    
    def clear_cart(self) -> Dict[str, Any]:
        """Clear entire cart"""
        return self._make_request('DELETE', 'cart/clear')
    
    # Order Methods
    def create_order(self, email: str, shipping_address: Dict, payment_method: str, **kwargs) -> Dict[str, Any]:
        """Create new order"""
        data = {
            'email': email,
            'shipping_address': shipping_address,
            'payment_method': payment_method,
            **kwargs
        }
        return self._make_request('POST', 'orders', json=data)
    
    def get_order(self, order_number: str) -> Dict[str, Any]:
        """Get order by order number"""
        return self._make_request('GET', f'orders/{order_number}')
    
    # Promo Code Methods
    def validate_promo_code(self, code: str, order_amount: float = 0) -> Dict[str, Any]:
        """Validate promo code"""
        data = {
            'code': code,
            'order_amount': order_amount
        }
        return self._make_request('POST', 'promo/validate', json=data)
    
    # Blog Methods
    def get_blog_posts(self, **filters) -> Dict[str, Any]:
        """Get blog posts with optional filters"""
        return self._make_request('GET', 'blog/posts', params=filters)
    
    def get_blog_post(self, slug: str) -> Dict[str, Any]:
        """Get single blog post by slug"""
        return self._make_request('GET', f'blog/posts/{slug}')
    
    # Search Methods
    def search(self, query: str) -> Dict[str, Any]:
        """Search across products and blog posts"""
        return self._make_request('GET', 'search', params={'q': query})
    
    # Health Check
    def health_check(self) -> Dict[str, Any]:
        """Check API health"""
        return self._make_request('GET', 'health')

class APIError(Exception):
    """Exception raised for API errors"""
    pass

# Example usage and testing functions
def run_examples():
    """Run example API calls"""
    client = EcomomAPIClient()
    
    print("Ecomom Honey API Client Examples")
    print("=" * 40)
    
    try:
        # Health check
        health = client.health_check()
        print(f"✓ Health check: {health['status']}")
        
        # Get products
        products = client.get_products(featured=True)
        print(f"✓ Found {len(products['products'])} featured products")
        
        # Get categories
        categories = client.get_categories()
        print(f"✓ Found {len(categories['categories'])} categories")
        
        # Search
        search_results = client.search("wildflower")
        print(f"✓ Search found {len(search_results['results']['products'])} products")
        
        # Get cart (should be empty initially)
        cart = client.get_cart()
        print(f"✓ Cart has {cart['cart']['total_items']} items")
        
        # Get blog posts
        blog_posts = client.get_blog_posts()
        print(f"✓ Found {len(blog_posts['posts'])} blog posts")
        
    except APIError as e:
        print(f"✗ API Error: {e}")
    except Exception as e:
        print(f"✗ Unexpected error: {e}")

if __name__ == '__main__':
    run_examples()


# Temporary import compatibility for external clients. Remove only after the
# documented observation window confirms there are no remaining consumers.
AlpineGoldAPIClient = EcomomAPIClient
