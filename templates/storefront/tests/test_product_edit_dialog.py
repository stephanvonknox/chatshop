#!/usr/bin/env python3
"""
Product Edit Dialog Test Suite
==============================

Tests for the comprehensive product edit dialog in ProductsAdmin.html.
Tests cover the new fields: ingredients, shipping, thumbnails, youtube, benefits, FAQ.
"""

import pytest
import json
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app import app, db, Product, Category, User

sys.path.insert(0, os.path.dirname(__file__))
from conftest import login_as_admin

@pytest.fixture
def client():
    """Create test client, authenticated as an admin"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'

    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            login_as_admin(client, db, User)
            yield client

@pytest.fixture
def sample_product(client):
    """Create a sample product for testing"""
    with app.app_context():
        # Create category
        category = Category(
            name='Goods',
            slug='goods',
            description='Goods products'
        )
        db.session.add(category)
        db.session.flush()
        
        # Create product with new fields
        product = Product(
            sku='test-goods-500g',
            name='Test Wildflower Goods',
            slug='test-wildflower-goods',
            description='Premium wildflower goods',
            short_description='Delicious wildflower goods',
            price=29.99,
            category_id=category.id,
            stock_quantity=100,
            is_active=True,
            # New fields
            ingredients='Pure wildflower goods, no additives',
            shipping='Ships within 2-3 business days. Free shipping over ₹500.',
            thumbnails=['thumb1.jpg', 'thumb2.jpg', 'thumb3.jpg'],
            feature_image='feature.jpg',
            youtube_url='https://www.youtube.com/embed/abc123',
            youtube_title='How to enjoy our goods',
            youtube_description='A guide to tasting our premium goods',
            benefits=[
                {'title': 'Natural Energy', 'description': 'Provides sustained energy'},
                {'title': 'Rich in Antioxidants', 'description': 'Contains beneficial compounds'}
            ],
            faq=[
                {'question': 'Is this goods raw?', 'answer': 'Yes, it is 100% raw and unprocessed'},
                {'question': 'How should I store it?', 'answer': 'Store in a cool, dry place'}
            ]
        )
        db.session.add(product)
        db.session.commit()
        
        return {
            'product_id': product.id,
            'category_id': category.id
        }


class TestProductDetailFields:
    """Test product detail page fields in API"""
    
    def test_get_product_includes_new_fields(self, client, sample_product):
        """Test that GET product returns all new fields"""
        response = client.get('/api/admin/products')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'products' in data
        assert len(data['products']) > 0
        
        product = data['products'][0]
        
        # Check new fields are present
        assert 'ingredients' in product
        assert 'shipping' in product
        assert 'thumbnails' in product
        assert 'feature_image' in product
        assert 'youtube_url' in product
        assert 'youtube_title' in product
        assert 'youtube_description' in product
        assert 'benefits' in product
        assert 'faq' in product
        
        # Check values
        assert product['ingredients'] == 'Pure wildflower goods, no additives'
        assert product['shipping'] == 'Ships within 2-3 business days. Free shipping over ₹500.'
        assert len(product['thumbnails']) == 3
        assert product['feature_image'] == 'feature.jpg'
        assert 'youtube.com' in product['youtube_url']
        assert len(product['benefits']) == 2
        assert len(product['faq']) == 2
    
    def test_update_product_ingredients(self, client, sample_product):
        """Test updating product ingredients"""
        product_id = sample_product['product_id']
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'ingredients': 'Updated ingredients: Raw goods, natural enzymes'
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert data['product']['ingredients'] == 'Updated ingredients: Raw goods, natural enzymes'
    
    def test_update_product_shipping(self, client, sample_product):
        """Test updating product shipping information"""
        product_id = sample_product['product_id']
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'shipping': 'Express shipping available. Delivery in 1-2 days.'
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert 'Express shipping' in data['product']['shipping']
    
    def test_update_product_thumbnails(self, client, sample_product):
        """Test updating product thumbnails"""
        product_id = sample_product['product_id']
        
        new_thumbnails = ['new_thumb1.jpg', 'new_thumb2.jpg', 'new_thumb3.jpg', 'new_thumb4.jpg']
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'thumbnails': new_thumbnails
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert len(data['product']['thumbnails']) == 4
        assert data['product']['thumbnails'][0] == 'new_thumb1.jpg'
    
    def test_update_product_feature_image(self, client, sample_product):
        """Test updating product feature image"""
        product_id = sample_product['product_id']
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'feature_image': 'new_feature.jpg'
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert data['product']['feature_image'] == 'new_feature.jpg'
    
    def test_update_product_youtube_fields(self, client, sample_product):
        """Test updating product YouTube fields"""
        product_id = sample_product['product_id']
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'youtube_url': 'https://www.youtube.com/embed/new123',
                'youtube_title': 'New Video Title',
                'youtube_description': 'New video description'
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert 'new123' in data['product']['youtube_url']
        assert data['product']['youtube_title'] == 'New Video Title'
        assert data['product']['youtube_description'] == 'New video description'
    
    def test_update_product_benefits(self, client, sample_product):
        """Test updating product benefits"""
        product_id = sample_product['product_id']
        
        new_benefits = [
            {'title': 'Health Benefit 1', 'description': 'Description 1'},
            {'title': 'Health Benefit 2', 'description': 'Description 2'},
            {'title': 'Health Benefit 3', 'description': 'Description 3'}
        ]
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'benefits': new_benefits
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert len(data['product']['benefits']) == 3
        assert data['product']['benefits'][0]['title'] == 'Health Benefit 1'
    
    def test_update_product_faq(self, client, sample_product):
        """Test updating product FAQ"""
        product_id = sample_product['product_id']
        
        new_faq = [
            {'question': 'Q1?', 'answer': 'A1'},
            {'question': 'Q2?', 'answer': 'A2'},
            {'question': 'Q3?', 'answer': 'A3'},
            {'question': 'Q4?', 'answer': 'A4'}
        ]
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'faq': new_faq
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert len(data['product']['faq']) == 4
        assert data['product']['faq'][0]['question'] == 'Q1?'
    
    def test_update_all_detail_fields_at_once(self, client, sample_product):
        """Test updating all product detail fields in a single request"""
        product_id = sample_product['product_id']
        
        update_data = {
            'name': 'Updated Product Name',
            'price': 39.99,
            'short_description': 'Updated short description',
            'ingredients': 'Updated ingredients',
            'shipping': 'Updated shipping info',
            'thumbnails': ['t1.jpg', 't2.jpg'],
            'feature_image': 'updated_feature.jpg',
            'youtube_url': 'https://youtube.com/embed/updated',
            'youtube_title': 'Updated Video',
            'youtube_description': 'Updated description',
            'benefits': [{'title': 'Benefit', 'description': 'Desc'}],
            'faq': [{'question': 'FAQ?', 'answer': 'Answer'}]
        }
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps(update_data),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        
        product = data['product']
        assert product['name'] == 'Updated Product Name'
        assert product['price'] == 39.99
        assert product['ingredients'] == 'Updated ingredients'
        assert product['shipping'] == 'Updated shipping info'
        assert len(product['thumbnails']) == 2
        assert product['feature_image'] == 'updated_feature.jpg'
        assert len(product['benefits']) == 1
        assert len(product['faq']) == 1
    
    def test_update_nonexistent_product(self, client):
        """Test updating a product that doesn't exist"""
        response = client.put(
            '/api/admin/products/99999',
            data=json.dumps({'name': 'Test'}),
            content_type='application/json'
        )
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_empty_arrays_for_optional_fields(self, client, sample_product):
        """Test that empty arrays are handled correctly"""
        product_id = sample_product['product_id']
        
        response = client.put(
            f'/api/admin/products/{product_id}',
            data=json.dumps({
                'thumbnails': [],
                'benefits': [],
                'faq': []
            }),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] == True
        assert data['product']['thumbnails'] == []
        assert data['product']['benefits'] == []
        assert data['product']['faq'] == []


class TestProductListWithNewFields:
    """Test product listing includes new fields"""
    
    def test_admin_products_list_has_new_fields(self, client, sample_product):
        """Test that admin product list returns all new fields"""
        response = client.get('/api/admin/products')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        product = data['products'][0]
        
        # Verify all new fields exist
        new_fields = [
            'ingredients', 'shipping', 'thumbnails', 'feature_image',
            'youtube_url', 'youtube_title', 'youtube_description',
            'benefits', 'faq'
        ]
        
        for field in new_fields:
            assert field in product, f"Field '{field}' missing from product response"


class TestProductCreationWithNewFields:
    """Test creating products with new fields"""
    
    def test_create_product_with_all_new_fields(self, client):
        """Test creating a product with all new detail fields"""
        with app.app_context():
            # Create category first
            category = Category(
                name='Test Category',
                slug='test-category',
                description='Test'
            )
            db.session.add(category)
            db.session.commit()
            category_id = category.id
        
        product_data = {
            'name': 'New Product With Details',
            'sku': 'new-product-001',
            'price': 49.99,
            'description': 'Full description',
            'short_description': 'Short desc',
            'stock_quantity': 50,
            'is_active': True,
            'ingredients': 'Premium ingredients',
            'shipping': 'Fast shipping',
            'thumbnails': ['t1.jpg', 't2.jpg', 't3.jpg'],
            'feature_image': 'feature.jpg',
            'youtube_url': 'https://youtube.com/embed/test',
            'youtube_title': 'Test Video',
            'youtube_description': 'Test video description',
            'benefits': [
                {'title': 'Benefit 1', 'description': 'Description 1'}
            ],
            'faq': [
                {'question': 'Question 1?', 'answer': 'Answer 1'}
            ]
        }
        
        response = client.post(
            '/api/admin/products',
            data=json.dumps(product_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201 or response.status_code == 200


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
