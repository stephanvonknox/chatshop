#!/usr/bin/env python3
"""
Category Admin API Test Suite
==============================

Tests for the dynamic category management endpoints used by ProductsAdmin.html's
Categories tab, and for category_id filtering on the public product listing.
"""

import pytest
import json
import sys
import os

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


class TestAdminCategoriesList:
    def test_list_includes_inactive_categories(self, client):
        with app.app_context():
            db.session.add(Category(name='Active Cat', slug='active-cat', is_active=True))
            db.session.add(Category(name='Inactive Cat', slug='inactive-cat', is_active=False))
            db.session.commit()

        response = client.get('/api/admin/categories')
        assert response.status_code == 200

        data = json.loads(response.data)
        names = {c['name'] for c in data['categories']}
        assert names == {'Active Cat', 'Inactive Cat'}

        by_name = {c['name']: c['is_active'] for c in data['categories']}
        assert by_name['Active Cat'] is True
        assert by_name['Inactive Cat'] is False

    def test_public_categories_excludes_inactive(self, client):
        with app.app_context():
            db.session.add(Category(name='Active Cat', slug='active-cat', is_active=True))
            db.session.add(Category(name='Inactive Cat', slug='inactive-cat', is_active=False))
            db.session.commit()

        response = client.get('/api/categories')
        assert response.status_code == 200

        data = json.loads(response.data)
        names = {c['name'] for c in data['categories']}
        assert names == {'Active Cat'}
        assert data['categories'][0]['is_active'] is True


class TestAdminCategoryCrud:
    """Category create/update/delete, authenticated as an admin (see
    admin_required in backend/app.py)."""

    def test_create_category_as_admin(self, client):
        response = client.post(
            '/api/admin/categories',
            data=json.dumps({'name': 'Hair care'}),
            content_type='application/json'
        )
        assert response.status_code == 201
        data = json.loads(response.data)
        assert data['category']['name'] == 'Hair care'
        assert data['category']['slug'] == 'hair-care'

    def test_update_category_as_admin(self, client):
        with app.app_context():
            category = Category(name='Skin care', slug='skin-care')
            db.session.add(category)
            db.session.commit()
            category_id = category.id

        response = client.put(
            f'/api/admin/categories/{category_id}',
            data=json.dumps({'description': 'Updated description'}),
            content_type='application/json'
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['category']['description'] == 'Updated description'

    def test_delete_category_as_admin(self, client):
        with app.app_context():
            category = Category(name='Empty Category', slug='empty-category')
            db.session.add(category)
            db.session.commit()
            category_id = category.id

        response = client.delete(f'/api/admin/categories/{category_id}')
        assert response.status_code == 200

        with app.app_context():
            assert Category.query.get(category_id).is_active is False

    def test_delete_category_with_active_products_is_blocked(self, client):
        with app.app_context():
            category = Category(name='Goods Varieties', slug='goods-varieties')
            db.session.add(category)
            db.session.flush()
            db.session.add(Product(
                sku='goods-001', name='Test Goods', slug='test-goods',
                price=10, category_id=category.id, is_active=True
            ))
            db.session.commit()
            category_id = category.id

        response = client.delete(f'/api/admin/categories/{category_id}')
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data


class TestProductsFilteredByCategory:
    def test_category_id_filters_product_list(self, client):
        with app.app_context():
            goods = Category(name='Goods Varieties', slug='goods-varieties')
            hair = Category(name='Hair care', slug='hair-care')
            db.session.add_all([goods, hair])
            db.session.flush()

            db.session.add(Product(
                sku='goods-001', name='Wildflower Goods', slug='wildflower-goods',
                price=10, category_id=goods.id, is_active=True
            ))
            db.session.add(Product(
                sku='hair-001', name='Hair Oil', slug='hair-oil',
                price=15, category_id=hair.id, is_active=True
            ))
            db.session.commit()
            goods_id = goods.id

        response = client.get(f'/api/products?category_id={goods_id}')
        assert response.status_code == 200

        data = json.loads(response.data)
        names = {p['name'] for p in data['products']}
        assert names == {'Wildflower Goods'}


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
