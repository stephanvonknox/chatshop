#!/usr/bin/env python3
"""
Acme Storefront Backend Test Suite
====================================

Comprehensive tests for the Acme Storefront e-commerce backend.
"""

import pytest
import json
from werkzeug.security import generate_password_hash
from app import app, db, Product, Category, Cart, CartItem, Order, BlogPost, PromoCode, User
from datetime import datetime, timedelta


def _login(client, email='pytest-reviewer@example.com'):
    """Create (or reuse) a plain user and authenticate the test client's
    session -- mirrors tests/conftest.py's login_as_admin but for a
    non-admin user, kept local to avoid a cross-directory import."""
    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(email=email, first_name='Pytest', last_name='Reviewer', is_active=True,
                     password_hash=generate_password_hash('pytest-password'))
        db.session.add(user)
        db.session.commit()
    with client.session_transaction() as sess:
        sess['user_id'] = user.id
    return user

@pytest.fixture
def client():
    """Create test client"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()  # Ensure clean state
            db.create_all()
            yield client

@pytest.fixture
def sample_data(client):
    """Create sample data for testing"""
    with app.app_context():
        # Create category
        category = Category(
            name='Test Goods',
            slug='test-goods',
            description='Test category'
        )
        db.session.add(category)
        db.session.flush()
        
        # Create product
        product = Product(
            sku='test-goods-500g',
            name='Test Wildflower Goods',
            slug='test-wildflower-goods',
            description='Test goods description',
            price=29.99,
            category_id=category.id,
            stock_quantity=100,
            is_active=True
        )
        db.session.add(product)
        
        # Create blog post
        blog_post = BlogPost(
            title='Test Blog Post',
            slug='test-blog-post',
            content='Test content',
            author='Test Author',
            is_published=True,
            published_at=datetime.utcnow()
        )
        db.session.add(blog_post)
        
        # Create promo code
        promo = PromoCode(
            code='TEST10',
            description='Test 10% discount',
            discount_type='percentage',
            discount_value=10.0,
            is_active=True,
            valid_until=datetime.utcnow() + timedelta(days=30)
        )
        db.session.add(promo)
        
        db.session.commit()
        
        # Return IDs instead of objects to avoid session issues
        return {
            'category_id': category.id,
            'product_id': product.id,
            'blog_post_id': blog_post.id,
            'promo_id': promo.id
        }

class TestHealthEndpoint:
    """Test health check endpoint"""
    
    def test_health_check(self, client):
        """Test health check returns correct response"""
        response = client.get('/api/health')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['status'] == 'healthy'
        assert 'timestamp' in data
        assert 'version' in data

class TestProductEndpoints:
    """Test product-related endpoints"""
    
    def test_get_products(self, client, sample_data):
        """Test getting products list"""
        response = client.get('/api/products')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'products' in data
        assert 'pagination' in data
        assert len(data['products']) >= 1
    
    def test_get_product_by_slug(self, client, sample_data):
        """Test getting single product by slug"""
        response = client.get('/api/products/test-wildflower-goods')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'product' in data
        assert data['product']['name'] == 'Test Wildflower Goods'
    
    def test_get_nonexistent_product(self, client):
        """Test getting non-existent product returns 404"""
        response = client.get('/api/products/nonexistent-product')
        assert response.status_code == 404
    
    def test_add_product_review_requires_login(self, client, sample_data):
        """Reviews were previously postable anonymously and always attributed
        to user_id=1 -- a real bug (see docs/API.md Known gaps), now closed:
        posting without a session is rejected outright."""
        product_id = sample_data['product_id']
        response = client.post(
            f'/api/products/{product_id}/reviews',
            data=json.dumps({'rating': 5, 'title': 'x', 'comment': 'y'}),
            content_type='application/json'
        )
        assert response.status_code == 401

    def test_add_product_review(self, client, sample_data):
        """Test adding product review"""
        product_id = sample_data['product_id']
        with app.app_context():
            reviewer = _login(client)
            reviewer_id = reviewer.id

        review_data = {
            'rating': 5,
            'title': 'Great goods!',
            'comment': 'Absolutely delicious goods with amazing floral notes.'
        }

        response = client.post(
            f'/api/products/{product_id}/reviews',
            data=json.dumps(review_data),
            content_type='application/json'
        )
        assert response.status_code == 201

        data = json.loads(response.data)
        assert data['message'] == 'Review added successfully'
        assert 'review' in data

        with app.app_context():
            from app import Review
            saved = Review.query.get(data['review']['id'])
            # The bug this closes: every review used to be hardcoded to
            # user_id=1 regardless of who posted it.
            assert saved.user_id == reviewer_id

class TestCategoryEndpoints:
    """Test category-related endpoints"""
    
    def test_get_categories(self, client, sample_data):
        """Test getting categories list"""
        response = client.get('/api/categories')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'categories' in data
        assert len(data['categories']) >= 1

class TestCartEndpoints:
    """Test cart-related endpoints"""
    
    def test_get_empty_cart(self, client):
        """Test getting empty cart"""
        response = client.get('/api/cart')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'cart' in data
        assert data['cart']['total_items'] == 0
    
    def test_add_to_cart(self, client, sample_data):
        """Test adding item to cart"""
        product_id = sample_data['product_id']
        
        cart_data = {
            'product_id': product_id,
            'quantity': 2
        }
        
        response = client.post(
            '/api/cart/add',
            data=json.dumps(cart_data),
            content_type='application/json'
        )
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['message'] == 'Item added to cart'
        assert data['cart']['total_items'] == 2
    
    def test_add_invalid_product_to_cart(self, client):
        """Test adding non-existent product to cart"""
        cart_data = {
            'product_id': 99999,
            'quantity': 1
        }
        
        response = client.post(
            '/api/cart/add',
            data=json.dumps(cart_data),
            content_type='application/json'
        )
        assert response.status_code == 404
    
    def test_update_cart_item(self, client, sample_data):
        """Test updating cart item quantity"""
        # First add item to cart
        product_id = sample_data['product_id']
        cart_data = {'product_id': product_id, 'quantity': 1}
        
        client.post(
            '/api/cart/add',
            data=json.dumps(cart_data),
            content_type='application/json'
        )
        
        # Get cart to find item ID
        cart_response = client.get('/api/cart')
        cart_data = json.loads(cart_response.data)
        item_id = cart_data['cart']['items'][0]['id']
        
        # Update quantity
        update_data = {
            'item_id': item_id,
            'quantity': 3
        }
        
        response = client.put(
            '/api/cart/update',
            data=json.dumps(update_data),
            content_type='application/json'
        )
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['cart']['total_items'] == 3
    
    def test_remove_from_cart(self, client, sample_data):
        """Test removing item from cart"""
        # First add item to cart
        product_id = sample_data['product_id']
        cart_data = {'product_id': product_id, 'quantity': 1}
        
        client.post(
            '/api/cart/add',
            data=json.dumps(cart_data),
            content_type='application/json'
        )
        
        # Get cart to find item ID
        cart_response = client.get('/api/cart')
        cart_data = json.loads(cart_response.data)
        item_id = cart_data['cart']['items'][0]['id']
        
        # Remove item
        response = client.delete(f'/api/cart/remove/{item_id}')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['cart']['total_items'] == 0
    
    def test_clear_cart(self, client, sample_data):
        """Test clearing entire cart"""
        # First add item to cart
        product_id = sample_data['product_id']
        cart_data = {'product_id': product_id, 'quantity': 2}
        
        client.post(
            '/api/cart/add',
            data=json.dumps(cart_data),
            content_type='application/json'
        )
        
        # Clear cart
        response = client.delete('/api/cart/clear')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['cart']['total_items'] == 0

class TestPromoCodeEndpoints:
    """Test promo code endpoints"""
    
    def test_validate_valid_promo_code(self, client, sample_data):
        """Test validating valid promo code"""
        promo_data = {
            'code': 'TEST10',
            'order_amount': 50.0
        }
        
        response = client.post(
            '/api/promo/validate',
            data=json.dumps(promo_data),
            content_type='application/json'
        )
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['valid'] is True
        assert data['discount_amount'] == 5.0  # 10% of 50
    
    def test_validate_invalid_promo_code(self, client):
        """Test validating invalid promo code"""
        promo_data = {
            'code': 'INVALID',
            'order_amount': 50.0
        }
        
        response = client.post(
            '/api/promo/validate',
            data=json.dumps(promo_data),
            content_type='application/json'
        )
        assert response.status_code == 404

class TestOrderEndpoints:
    """Test order-related endpoints"""
    
    def test_create_order(self, client, sample_data):
        """Test creating order from cart"""
        # First add item to cart
        product_id = sample_data['product_id']
        cart_data = {'product_id': product_id, 'quantity': 1}
        
        client.post(
            '/api/cart/add',
            data=json.dumps(cart_data),
            content_type='application/json'
        )
        
        # Create order
        order_data = {
            'email': 'test@example.com',
            'shipping_address': {
                'first_name': 'John',
                'last_name': 'Doe',
                'address_line_1': '123 Main St',
                'city': 'Denver',
                'state': 'CO',
                'postal_code': '80202',
                'country': 'US'
            },
            'payment_method': 'credit_card'
        }
        
        response = client.post(
            '/api/orders',
            data=json.dumps(order_data),
            content_type='application/json'
        )
        assert response.status_code == 201
        
        data = json.loads(response.data)
        assert data['message'] == 'Order created successfully'
        assert 'order' in data
        assert data['order']['email'] == 'test@example.com'
    
    def test_create_order_empty_cart(self, client):
        """Test creating order with empty cart"""
        order_data = {
            'email': 'test@example.com',
            'shipping_address': {
                'first_name': 'John',
                'last_name': 'Doe',
                'address_line_1': '123 Main St',
                'city': 'Denver',
                'state': 'CO',
                'postal_code': '80202',
                'country': 'US'
            },
            'payment_method': 'credit_card'
        }
        
        response = client.post(
            '/api/orders',
            data=json.dumps(order_data),
            content_type='application/json'
        )
        assert response.status_code == 400

class TestBlogEndpoints:
    """Test blog-related endpoints"""
    
    def test_get_blog_posts(self, client, sample_data):
        """Test getting blog posts"""
        response = client.get('/api/blog/posts')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'posts' in data
        assert 'pagination' in data
        assert len(data['posts']) >= 1
    
    def test_get_blog_post_by_slug(self, client, sample_data):
        """Test getting single blog post by slug"""
        response = client.get('/api/blog/posts/test-blog-post')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'post' in data
        assert data['post']['title'] == 'Test Blog Post'

if __name__ == '__main__':
    pytest.main([__file__, '-v'])