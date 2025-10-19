#!/usr/bin/env python3
"""
Demo script showing the Alpine Gold Honey API functionality
"""

import requests
import json
from time import sleep

# API base URL
BASE_URL = 'http://localhost:5000/api'

def demo_api():
    """Demonstrate the API functionality"""
    print("🍯 Alpine Gold Honey Backend API Demo")
    print("=" * 50)
    
    # Health check
    print("\n1. Health Check:")
    response = requests.get(f'{BASE_URL}/health')
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    # Get products
    print("\n2. Get Products:")
    response = requests.get(f'{BASE_URL}/products')
    products_data = response.json()
    products = products_data.get('products', [])
    print(f"Found {len(products)} products:")
    for product in products[:2]:  # Show first 2
        print(f"  - {product['name']}: ₹{product['price']} ({product['stock_quantity']} in stock)")
    
    # Get a specific product
    print("\n3. Get Specific Product:")
    if products:
        slug = products[0]['slug']
        response = requests.get(f'{BASE_URL}/products/{slug}')
        product_data = response.json()
        product = product_data.get('product', {})
        print(f"Product: {product.get('name', 'Unknown')}")
        description = product.get('description', '')
        print(f"Description: {description[:100]}..." if len(description) > 100 else f"Description: {description}")
        print(f"Price: ₹{product.get('price', 'Unknown')}")
    
    # Add to cart
    print("\n4. Add to Cart:")
    session = requests.Session()  # Use session to maintain cart
    if products:
        product_id = products[0]['id']
        cart_data = {
            'product_id': product_id,
            'quantity': 2
        }
        response = session.post(f'{BASE_URL}/cart/add', 
                               json=cart_data)
        print(f"Added to cart: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    # Get cart
    print("\n5. Get Cart Contents:")
    response = session.get(f'{BASE_URL}/cart')
    cart_data = response.json()
    print(f"Cart total: ₹{cart_data['cart']['subtotal']}")
    print(f"Items: {cart_data['cart']['total_items']}")
    
    # Get blog posts
    print("\n6. Get Blog Posts:")
    response = requests.get(f'{BASE_URL}/blog/posts')
    posts_data = response.json()
    posts = posts_data.get('posts', [])
    print(f"Found {len(posts)} blog posts:")
    for post in posts[:2]:  # Show first 2
        print(f"  - {post['title']} by {post['author']}")
    
    # Search
    print("\n7. Search Products:")
    response = requests.get(f'{BASE_URL}/search?q=honey')
    search_data = response.json()
    results = search_data.get('results', {})
    products_found = results.get('products', [])
    blog_posts_found = results.get('blog_posts', [])
    print(f"Search results for 'honey': {len(products_found)} products, {len(blog_posts_found)} blog posts")
    
    print("\n✅ Demo completed successfully!")
    print("\nThe backend is fully functional and ready for frontend integration!")

if __name__ == '__main__':
    try:
        demo_api()
    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to the API server.")
        print("Make sure the backend server is running on localhost:5000")
        print("Run: cd /home/stephan/projects/h/backend && source venv/bin/activate && python3 app.py")
    except Exception as e:
        print(f"❌ Error: {e}")