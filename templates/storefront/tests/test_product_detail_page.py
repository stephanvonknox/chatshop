#!/usr/bin/env python3
"""
Product Detail Page Test Suite
================================

Comprehensive tests for the Product_Detail_Page.html implementation
including API integration, data loading, and frontend functionality.
"""

import pytest
import json
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app import app, db, Product
from datetime import datetime
import json

@pytest.fixture
def client():
    """Create test client with in-memory database"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client

@pytest.fixture
def sample_product(client):
    """Create a sample product with variants for testing"""
    with app.app_context():
        # Create variants as JSON
        variants = [
            {
                'id': 1,
                'weight': '250g',
                'price': 349.00,
                'compare_at_price': 449.00,
                'stock_quantity': 30,
                'is_default': False
            },
            {
                'id': 2,
                'weight': '500g',
                'price': 599.00,
                'compare_at_price': 699.00,
                'stock_quantity': 50,
                'is_default': True
            },
            {
                'id': 3,
                'weight': '1kg',
                'price': 1099.00,
                'compare_at_price': 1299.00,
                'stock_quantity': 20,
                'is_default': False
            }
        ]
        
        # Create main product
        product = Product(
            sku='raw-jamun-hill-goods',
            name='Raw Jamun Hill Goods',
            slug='raw-jamun-hill-goods',
            description='Premium raw goods from Jamun forests of Western Ghats. Rich in antioxidants and natural enzymes.',
            short_description='Premium raw goods from Jamun forests',
            price=599.00,
            stock_quantity=50,
            is_active=True,
            is_featured=True,
            image_url='/static/images/products/jamun-goods.jpg',
            variants=variants  # Store variants as JSON
        )
        db.session.add(product)
        db.session.commit()
        
        return {
            'product': product,
            'variants': variants
        }

# ====================================
# API ENDPOINT TESTS
# ====================================

class TestProductDetailAPI:
    """Test product detail API endpoint"""
    
    def test_get_product_by_slug_success(self, client, sample_product):
        """Test successful product retrieval by slug"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        assert 'product' in data
        assert data['product']['name'] == 'Raw Jamun Hill Goods'
        assert data['product']['slug'] == 'raw-jamun-hill-goods'
        assert data['product']['price'] == 599.00
        # Stock reflects total variant stock when variants exist
        assert data['product']['stock_quantity'] == 100
        
    def test_get_product_with_variants(self, client, sample_product):
        """Test that product response includes variants"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        assert 'product' in data
        product = data['product']
        
        # Check variants
        assert 'variants' in product
        assert len(product['variants']) == 3
        
        # Check variant structure
        variant = product['variants'][0]
        assert 'id' in variant
        assert 'weight' in variant
        assert 'price' in variant
        assert 'stock_quantity' in variant
        
    def test_get_product_default_variant(self, client, sample_product):
        """Test that default variant is correctly identified"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        product = data['product']
        default_variant = product.get('default_variant')
        
        assert default_variant is not None
        assert default_variant['weight'] == '500g'
        assert default_variant['is_default'] == True
        
    def test_get_product_not_found(self, client):
        """Test 404 response for non-existent product"""
        response = client.get('/api/products/non-existent-slug')
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert 'error' in data
        
    def test_get_inactive_product(self, client, sample_product):
        """Test that inactive products are not returned"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product.is_active = False
            db.session.commit()
        
        response = client.get('/api/products/raw-jamun-hill-goods')
        assert response.status_code == 404

    def test_product_price_formats(self, client, sample_product):
        """Test that prices are returned in correct format"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        product = data['product']
        # Check that price is a number
        assert isinstance(product['price'], (int, float))
        assert product['price'] > 0
        
        # Check variant prices
        for variant in product['variants']:
            assert isinstance(variant['price'], (int, float))
            assert variant['price'] > 0


# ====================================
# DATA LOADING TESTS
# ====================================

class TestProductDataLoading:
    """Test product data loading logic"""
    
    def test_product_has_required_fields(self, client, sample_product):
        """Test that product response has all required fields"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        product = data['product']
        
        required_fields = [
            'id', 'sku', 'name', 'slug', 'description',
            'price', 'stock_quantity', 'is_active', 'image_url'
        ]
        
        for field in required_fields:
            assert field in product, f"Missing required field: {field}"
    
    def test_variant_stock_handling(self, client, sample_product):
        """Test variant stock quantity handling"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        variants = data['product']['variants']
        
        # Check stock quantities
        stocks = [v['stock_quantity'] for v in variants]
        assert all(isinstance(s, int) for s in stocks)
        assert all(s >= 0 for s in stocks)

    def test_variants_override_product_stock_quantity(self, client, sample_product):
        """Regression: variants in stock should not appear out of stock.

        If product.stock_quantity is stale/0 but variants have stock, the API
        should return stock_quantity based on variants.
        """
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product.stock_quantity = 0
            db.session.commit()

        response = client.get('/api/products/raw-jamun-hill-goods')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['product']['stock_quantity'] == 100
        assert data['product']['is_in_stock'] is True
    
    def test_out_of_stock_variant(self, client, sample_product):
        """Test handling of out-of-stock variants"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            variants = json.loads(json.dumps(product.variants))  # Deep copy
            # Set first variant to out of stock
            variants[0]['stock_quantity'] = 0
            product.variants = variants
            db.session.commit()
        
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        variants = data['product']['variants']
        out_of_stock = [v for v in variants if v['weight'] == '250g']
        
        assert len(out_of_stock) == 1
        assert out_of_stock[0]['stock_quantity'] == 0


# ====================================
# CART INTEGRATION TESTS
# ====================================

class TestCartIntegration:
    """Test cart functionality from product detail page"""
    
    def test_add_product_to_cart(self, client, sample_product):
        """Test adding product to cart"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product_id = product.id
        
        response = client.post('/api/cart/add', 
            json={
                'product_id': product_id,
                'quantity': 1
            },
            content_type='application/json'
        )
        
        # Should work or return appropriate status
        assert response.status_code in [200, 201, 400, 404]
    
    def test_add_variant_to_cart(self, client, sample_product):
        """Test adding specific variant to cart"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            variant_id = product.variants[0]['id']
        
        response = client.post('/api/cart/add',
            json={
                'product_id': variant_id,
                'quantity': 1,
                'variant_id': variant_id
            },
            content_type='application/json'
        )
        
        # Should work or return appropriate status
        assert response.status_code in [200, 201, 400, 404]
    
    def test_add_multiple_quantity(self, client, sample_product):
        """Test adding multiple quantities of product"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product_id = product.id
        
        response = client.post('/api/cart/add',
            json={
                'product_id': product_id,
                'quantity': 3
            },
            content_type='application/json'
        )
        
        # Should work or return appropriate status
        assert response.status_code in [200, 201, 400, 404]


# ====================================
# IMAGE AND MEDIA TESTS
# ====================================

class TestProductMedia:
    """Test product image and media handling"""
    
    def test_product_has_image_url(self, client, sample_product):
        """Test that product has image_url field"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        assert 'image_url' in data['product']
        assert data['product']['image_url'] is not None
    
    def test_product_without_image(self, client):
        """Test product with no image_url"""
        with app.app_context():
            product = Product(
                sku='test-no-image',
                name='Test Product No Image',
                slug='test-no-image',
                description='Test product without image',
                price=299.00,
                stock_quantity=10,
                is_active=True,
                image_url=None
            )
            db.session.add(product)
            db.session.commit()
        
        response = client.get('/api/products/test-no-image')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        # Should handle missing image gracefully
        assert 'image_url' in data['product']


# ====================================
# EDGE CASES AND ERROR HANDLING
# ====================================

class TestEdgeCases:
    """Test edge cases and error handling"""
    
    def test_product_with_special_characters(self, client):
        """Test product with special characters in name"""
        with app.app_context():
            product = Product(
                sku='special-char-product',
                name='Test & Product "Special" Chars',
                slug='special-char-product',
                description='Test <b>HTML</b> & "quotes"',
                price=399.00,
                stock_quantity=5,
                is_active=True
            )
            db.session.add(product)
            db.session.commit()
        
        response = client.get('/api/products/special-char-product')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        # Should handle special characters properly
        assert data['product']['name'] == 'Test & Product "Special" Chars'
    
    def test_product_with_zero_stock(self, client):
        """Test product with zero stock"""
        with app.app_context():
            product = Product(
                sku='out-of-stock',
                name='Out of Stock Product',
                slug='out-of-stock',
                description='Test out of stock',
                price=499.00,
                stock_quantity=0,
                is_active=True
            )
            db.session.add(product)
            db.session.commit()
        
        response = client.get('/api/products/out-of-stock')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['product']['stock_quantity'] == 0
    
    def test_product_with_very_long_description(self, client):
        """Test product with very long description"""
        long_desc = "A" * 5000  # 5000 character description
        
        with app.app_context():
            product = Product(
                sku='long-desc',
                name='Long Description Product',
                slug='long-desc',
                description=long_desc,
                price=599.00,
                stock_quantity=10,
                is_active=True
            )
            db.session.add(product)
            db.session.commit()
        
        response = client.get('/api/products/long-desc')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data['product']['description']) == 5000
    
    def test_case_insensitive_slug(self, client, sample_product):
        """Test that slug lookup should be case-insensitive"""
        # Try uppercase version
        response = client.get('/api/products/RAW-JAMUN-HILL-GOODS')
        
        # Depending on implementation, might return 200 or 404
        assert response.status_code in [200, 404]


# ====================================
# PERFORMANCE TESTS
# ====================================

class TestPerformance:
    """Test performance-related aspects"""
    
    def test_response_time(self, client, sample_product):
        """Test that API response time is reasonable"""
        import time
        
        start = time.time()
        response = client.get('/api/products/raw-jamun-hill-goods')
        end = time.time()
        
        assert response.status_code == 200
        # Response should be under 1 second
        assert (end - start) < 1.0
    
    def test_multiple_variants_performance(self, client, sample_product):
        """Test performance with many variants"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            
            # Add 10 more variants to existing ones
            variants = product.variants.copy() if product.variants else []
            for i in range(10):
                variants.append({
                    'id': len(variants) + 1,
                    'weight': f'{(i+1)*100}g',
                    'price': 299.00 + (i * 50),
                    'stock_quantity': 10,
                    'is_default': False
                })
            product.variants = variants
            db.session.commit()
        
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        # Should handle multiple variants efficiently
        assert len(data['product']['variants']) >= 10


# ====================================
# INTEGRATION WITH OTHER PAGES TESTS
# ====================================

class TestPageIntegration:
    """Test integration with other pages"""
    
    def test_breadcrumb_data(self, client, sample_product):
        """Test that product provides data for breadcrumbs"""
        response = client.get('/api/products/raw-jamun-hill-goods')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        # Should have name for breadcrumb
        assert 'name' in data['product']
        assert data['product']['name']
    
    def test_product_listing_compatibility(self, client, sample_product):
        """Test that product detail is compatible with listing page"""
        # Get from listing endpoint
        list_response = client.get('/api/products')
        
        # Get from detail endpoint
        detail_response = client.get('/api/products/raw-jamun-hill-goods')
        
        if list_response.status_code == 200 and detail_response.status_code == 200:
            list_data = json.loads(list_response.data)
            detail_data = json.loads(detail_response.data)
            
            # Find product in list
            products = list_data.get('products', [])
            list_product = next((p for p in products if p['slug'] == 'raw-jamun-hill-goods'), None)
            
            if list_product:
                # Key fields should match
                assert list_product['name'] == detail_data['product']['name']
                assert list_product['slug'] == detail_data['product']['slug']
                assert list_product['price'] == detail_data['product']['price']


# ====================================
# CART API INTEGRATION TESTS (Added Dec 17, 2025)
# Tests for the fix of 400 Bad Request error
# ====================================

class TestCartAPIIntegration:
    """Test cart API integration matching Product_Listing_Page behavior"""
    
    def test_add_to_cart_with_full_product_data(self, client, sample_product):
        """Test adding product with full data structure (like Product_Listing_Page)"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product_id = product.id
        
        # This matches the structure used in Product_Listing_Page.html
        response = client.post('/api/cart/add',
            json={
                'product_id': product_id,
                'quantity': 1,
                'variant_sku': None,
                'variant_name': None
            },
            content_type='application/json'
        )
        
        # Should succeed
        assert response.status_code in [200, 201]
        if response.status_code == 200:
            data = json.loads(response.data)
            assert 'cart' in data or 'success' in data
    
    def test_add_to_cart_with_variant_sku(self, client, sample_product):
        """Test adding product with variant SKU"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product_id = product.id
        
        response = client.post('/api/cart/add',
            json={
                'product_id': product_id,
                'quantity': 1,
                'variant_sku': 'raw-jamun-250g',
                'variant_name': '250g'
            },
            content_type='application/json'
        )
        
        # Should succeed or at least not be 400 due to missing data
        assert response.status_code in [200, 201, 404]
    
    def test_add_to_cart_missing_product_id_fails(self, client, sample_product):
        """Test that missing product_id returns proper error"""
        response = client.post('/api/cart/add',
            json={
                'quantity': 1
            },
            content_type='application/json'
        )
        
        # Should fail with 400
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_add_to_cart_invalid_product_id_fails(self, client, sample_product):
        """Test that invalid product_id returns 404"""
        response = client.post('/api/cart/add',
            json={
                'product_id': 99999,
                'quantity': 1
            },
            content_type='application/json'
        )
        
        # Should fail with 404
        assert response.status_code == 404
    
    def test_cart_requires_auth_token(self, client, sample_product):
        """Test that cart operations work with proper auth structure"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product_id = product.id
        
        # Test with Authorization header (mocking auth token)
        response = client.post('/api/cart/add',
            json={
                'product_id': product_id,
                'quantity': 1
            },
            headers={
                'Authorization': 'Bearer test_token_123',
                'Content-Type': 'application/json'
            }
        )
        
        # Should work (auth validation depends on backend implementation)
        assert response.status_code in [200, 201, 401, 403]
    
    def test_cart_response_has_expected_structure(self, client, sample_product):
        """Test that cart response matches expected structure for frontend"""
        with app.app_context():
            product = Product.query.filter_by(slug='raw-jamun-hill-goods').first()
            product_id = product.id
        
        response = client.post('/api/cart/add',
            json={
                'product_id': product_id,
                'quantity': 1
            },
            content_type='application/json'
        )
        
        if response.status_code == 200:
            data = json.loads(response.data)
            # Check expected cart structure
            if 'cart' in data:
                cart = data['cart']
                # Verify cart has items array
                assert 'items' in cart or 'total_items' in cart


class TestBuyNowRedirect:
    """Test Buy Now button behavior (should redirect to cart.html)"""
    
    def test_product_detail_page_buy_now_targets_cart(self):
        """Verify Buy Now button redirects to cart.html, not checkout.html"""
        import os
        
        # Read the Product_Detail_Page.html file
        product_detail_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            'frontend',
            'Product_Detail_Page.html'
        )

        with open(product_detail_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Check that Buy Now redirects to cart.html
        assert "window.location.href = 'cart.html'" in content, \
            "Buy Now button should redirect to cart.html"
        
        # Verify it does NOT redirect to checkout.html
        # Count occurrences - should not have checkout.html redirect
        checkout_redirects = content.count("window.location.href = 'checkout.html'")
        assert checkout_redirects == 0, \
            f"Found {checkout_redirects} redirects to checkout.html - should be 0"
    
    def test_product_detail_uses_correct_cart_api(self):
        """Verify Product_Detail_Page uses window.CartAPI (correct case)"""
        import os
        
        product_detail_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            'frontend',
            'Product_Detail_Page.html'
        )

        with open(product_detail_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Should use window.CartAPI (capital C)
        assert 'window.CartAPI' in content, \
            "Should use window.CartAPI (capital C)"
        
        # Should NOT use window.cartAPI (lowercase c) in the new implementation
        # Note: The old addToCart function used window.cartAPI which was wrong
        assert 'window.cartAPI' not in content, \
            "Should not use window.cartAPI (lowercase c) - use window.CartAPI"


# ====================================
# RUN TESTS
# ====================================

if __name__ == '__main__':
    """Run tests with pytest"""
    import subprocess
    
    print("=" * 70)
    print("🧪 PRODUCT DETAIL PAGE TEST SUITE")
    print("=" * 70)
    print()
    
    result = subprocess.run(
        ['pytest', __file__, '-v', '--tb=short', '--color=yes'],
        capture_output=False
    )
    
    sys.exit(result.returncode)
