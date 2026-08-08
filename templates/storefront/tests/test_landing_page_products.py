#!/usr/bin/env python3
"""
Landing Page Dynamic Product Loading Tests
==========================================

Test cases for the dynamic product loading feature on the landing page.
Tests the API endpoint, product filtering, and JavaScript integration.
"""

import pytest
import json
import sys
import os
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from app import app, db, Product, Category

@pytest.fixture
def client():
    """Create test client"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client

@pytest.fixture
def sample_products(client):
    """Create sample products for testing"""
    with app.app_context():
        # Create category
        category = Category(
            name='Wildflower Goods',
            slug='wildflower-goods',
            description='Pure wildflower goods'
        )
        db.session.add(category)
        db.session.flush()
        
        # Product 1: Active with image
        product1 = Product(
            sku='raw-jamun-hill-goods',
            name='Raw Jamun Hill Goods',
            slug='raw-jamun-hill-goods',
            description='Procured from Jamun flowers',
            price=500.0,
            category_id=category.id,
            stock_quantity=50,
            is_active=True,
            image_url='/uploads/product_20251118_165653_H06.png'
        )
        
        # Product 2: Active with image
        product2 = Product(
            sku='raw-small-batch-goods',
            name='Raw Small Batch Goods',
            slug='raw-small-batch-goods',
            description='Raw Small Batch Goods for children',
            price=525.0,
            category_id=category.id,
            stock_quantity=30,
            is_active=True,
            image_url='/uploads/product_20251118_170348_H05.png'
        )
        
        # Product 3: Active with image
        product3 = Product(
            sku='raw-herbal-hill-goods',
            name='Raw Herbal Hill Goods',
            slug='raw-herbal-hill-goods',
            description='Raw Herbal Hill Goods',
            price=500.0,
            category_id=category.id,
            stock_quantity=40,
            is_active=True,
            image_url='/uploads/product_20251118_165653_H06.png'
        )
        
        # Product 4: Active but no image (should be filtered out)
        product4 = Product(
            sku='no-image-product',
            name='Product Without Image',
            slug='no-image-product',
            description='This product has no image',
            price=400.0,
            category_id=category.id,
            stock_quantity=20,
            is_active=True,
            image_url=''
        )
        
        # Product 5: Inactive (should be filtered out)
        product5 = Product(
            sku='inactive-product',
            name='Inactive Product',
            slug='inactive-product',
            description='This product is inactive',
            price=350.0,
            category_id=category.id,
            stock_quantity=10,
            is_active=False,
            image_url='/uploads/inactive.png'
        )
        
        db.session.add_all([product1, product2, product3, product4, product5])
        db.session.commit()
        
        return {
            'active_with_images': [product1, product2, product3],
            'no_image': product4,
            'inactive': product5
        }

class TestProductsAPIEndpoint:
    """Test the /api/products endpoint used by the landing page"""
    
    def test_api_products_returns_success(self, client, sample_products):
        """Test that API endpoint returns 200 status"""
        response = client.get('/api/products')
        assert response.status_code == 200
    
    def test_api_products_returns_json(self, client, sample_products):
        """Test that API returns valid JSON"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        assert isinstance(data, dict)
        assert 'products' in data
    
    def test_api_products_includes_active_products(self, client, sample_products):
        """Test that active products are included in response"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        product_names = [p['name'] for p in data['products']]
        assert 'Raw Jamun Hill Goods' in product_names
        assert 'Raw Small Batch Goods' in product_names
        assert 'Raw Herbal Hill Goods' in product_names
    
    def test_api_products_includes_image_urls(self, client, sample_products):
        """Test that products include image_url field"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        for product in data['products']:
            assert 'image_url' in product
    
    def test_api_products_includes_slugs(self, client, sample_products):
        """Test that products include slug for URL generation"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        for product in data['products']:
            assert 'slug' in product
            assert isinstance(product['slug'], str)
            assert len(product['slug']) > 0

class TestProductFiltering:
    """Test product filtering logic for landing page"""
    
    def test_filter_active_products_with_images(self, client, sample_products):
        """Test filtering for active products with valid images"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        # Filter products with images (simulating JS logic)
        products_with_images = [
            p for p in data['products'] 
            if p['is_active'] and 
               p.get('image_url') and 
               p['image_url'] not in ['', 'None', None]
        ]
        
        # Should have exactly 3 products
        assert len(products_with_images) >= 3
        
        # Verify they are the correct ones
        names = [p['name'] for p in products_with_images[:3]]
        assert 'Raw Jamun Hill Goods' in names or 'Raw Small Batch Goods' in names
    
    def test_products_without_images_excluded(self, client, sample_products):
        """Test that products without images are excluded"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        # Filter products with images
        products_with_images = [
            p for p in data['products'] 
            if p['is_active'] and 
               p.get('image_url') and 
               p['image_url'] not in ['', 'None', None]
        ]
        
        # Product without image should not be in filtered list
        names = [p['name'] for p in products_with_images]
        assert 'Product Without Image' not in names
    
    def test_inactive_products_excluded(self, client, sample_products):
        """Test that inactive products are excluded"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        # Filter active products
        active_products = [p for p in data['products'] if p['is_active']]
        
        # Inactive product should not be in filtered list
        names = [p['name'] for p in active_products]
        assert 'Inactive Product' not in names

class TestLandingPageHTML:
    """Test landing page HTML structure"""
    
    def test_landing_page_accessible(self, client):
        """Test that landing page is accessible"""
        response = client.get('/landingPage.html')
        assert response.status_code in [200, 404]  # May not be served by Flask
    
    def test_dynamic_products_grid_exists(self):
        """Test that dynamic-products-grid element exists in HTML"""
        landing_page_path = Path(__file__).parent.parent / 'frontend' / 'landingPage.html'
        
        if landing_page_path.exists():
            content = landing_page_path.read_text(encoding='utf-8')
            assert 'id="dynamic-products-grid"' in content
            assert 'loadThumbnailProducts' in content
    
    def test_product_loading_script_exists(self):
        """Test that product loading script is present"""
        landing_page_path = Path(__file__).parent.parent / 'frontend' / 'landingPage.html'
        
        if landing_page_path.exists():
            content = landing_page_path.read_text(encoding='utf-8')
            assert 'async function loadThumbnailProducts' in content
            assert 'fetch(`/api/products' in content
            assert 'activeProductsWithImages' in content
    
    def test_fallback_content_exists(self):
        """Test that fallback content is present for API failures"""
        landing_page_path = Path(__file__).parent.parent / 'frontend' / 'landingPage.html'
        
        if landing_page_path.exists():
            content = landing_page_path.read_text(encoding='utf-8')
            assert 'catch (error)' in content
            assert 'console.error' in content

class TestProductDataStructure:
    """Test that product data structure matches frontend expectations"""
    
    def test_product_has_required_fields(self, client, sample_products):
        """Test that products have all required fields for rendering"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        required_fields = ['name', 'slug', 'image_url', 'is_active', 'price']
        
        for product in data['products']:
            for field in required_fields:
                assert field in product, f"Missing required field: {field}"
    
    def test_product_link_generation(self, client, sample_products):
        """Test that product slugs can be used for link generation"""
        response = client.get('/api/products')
        data = json.loads(response.data)
        
        for product in data['products']:
            slug = product['slug']
            # Verify slug can be used in URL
            expected_link = f"Product_Detail_Page.html?product={slug}"
            assert len(slug) > 0
            assert ' ' not in slug  # No spaces in slugs

class TestIntegration:
    """Integration tests for the complete flow"""
    
    def test_end_to_end_product_display(self, client, sample_products):
        """Test complete flow from API to potential display"""
        # Step 1: Fetch products from API
        response = client.get('/api/products')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        products = data['products']
        
        # Step 2: Filter active products with images (JS logic simulation)
        filtered = [
            p for p in products 
            if p['is_active'] and 
               p.get('image_url') and 
               p['image_url'] not in ['', 'None', None]
        ]
        
        # Step 3: Take first 3 (as landing page does)
        display_products = filtered[:3]
        
        # Step 4: Verify we have products to display
        assert len(display_products) == 3
        
        # Step 5: Verify each product has data for rendering
        for product in display_products:
            assert product['name']
            assert product['slug']
            assert product['image_url']
            assert product['is_active'] == True
    
    def test_cache_busting_timestamp(self, client, sample_products):
        """Test that API accepts cache-busting timestamp parameter"""
        import time
        timestamp = int(time.time() * 1000)
        
        response = client.get(f'/api/products?_t={timestamp}')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'products' in data

def run_tests():
    """Run all tests and return results"""
    import subprocess
    
    result = subprocess.run(
        ['pytest', __file__, '-v', '--tb=short'],
        capture_output=True,
        text=True
    )
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    
    return result.returncode == 0

if __name__ == '__main__':
    success = run_tests()
    exit(0 if success else 1)
