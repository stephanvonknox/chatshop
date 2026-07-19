#!/usr/bin/env python3
"""
Customer Purchase History Admin API Test Suite
================================================

Tests for GET /api/admin/customers and GET /api/admin/customers/detail,
which power the CustomersAdmin.html "previous purchases / incomplete
purchases" report. Orders are grouped by email (case-insensitive) since
Order.user_id is never populated by the real checkout paths.
"""

import pytest
import json
import sys
import os
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app import app, db, Order, User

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


def make_order(email, status, total_amount, days_ago=0, shipping_address=None, user_id=None):
    return Order(
        order_number=f"T-{uuid.uuid4().hex[:12]}",
        email=email,
        status=status,
        subtotal=total_amount,
        total_amount=total_amount,
        shipping_address=shipping_address,
        user_id=user_id,
        created_at=datetime.utcnow() - timedelta(days=days_ago)
    )


class TestAdminCustomersList:
    def test_aggregates_multiple_orders_same_email(self, client):
        with app.app_context():
            db.session.add_all([
                make_order('same@x.com', 'confirmed', 100, days_ago=2),
                make_order('same@x.com', 'confirmed', 50, days_ago=1),
                make_order('same@x.com', 'confirmed', 25, days_ago=0),
            ])
            db.session.commit()

        response = client.get('/api/admin/customers')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data['customers']) == 1
        assert data['customers'][0]['total_orders'] == 3

    def test_total_spent_excludes_incomplete_orders(self, client):
        with app.app_context():
            db.session.add_all([
                make_order('a@x.com', 'confirmed', 100),
                make_order('a@x.com', 'payment_pending', 999),
            ])
            db.session.commit()

        response = client.get('/api/admin/customers')
        data = json.loads(response.data)
        customer = data['customers'][0]
        assert customer['total_spent'] == 100.0

    def test_incomplete_and_failed_counted_separately(self, client):
        with app.app_context():
            db.session.add_all([
                make_order('a@x.com', 'confirmed', 100),
                make_order('a@x.com', 'payment_pending', 50),
                make_order('a@x.com', 'payment_pending', 60),
                make_order('a@x.com', 'payment_failed', 70),
            ])
            db.session.commit()

        response = client.get('/api/admin/customers')
        customer = json.loads(response.data)['customers'][0]
        assert customer['completed_orders'] == 1
        assert customer['incomplete_count'] == 2
        assert customer['failed_count'] == 1
        assert customer['total_orders'] == 4

    def test_case_insensitive_email_grouping(self, client):
        with app.app_context():
            db.session.add_all([
                make_order('Foo@X.com', 'confirmed', 10),
                make_order('foo@x.com', 'confirmed', 20),
            ])
            db.session.commit()

        response = client.get('/api/admin/customers')
        data = json.loads(response.data)
        assert len(data['customers']) == 1
        assert data['customers'][0]['total_orders'] == 2

    def test_empty_state(self, client):
        response = client.get('/api/admin/customers')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['customers'] == []
        assert data['pagination']['total'] == 0

    def test_search_filters_by_email_substring(self, client):
        with app.app_context():
            db.session.add_all([
                make_order('alice@x.com', 'confirmed', 10),
                make_order('bob@x.com', 'confirmed', 20),
            ])
            db.session.commit()

        response = client.get('/api/admin/customers?search=alice')
        data = json.loads(response.data)
        assert len(data['customers']) == 1
        assert data['customers'][0]['email'] == 'alice@x.com'

    def test_pagination(self, client):
        with app.app_context():
            for i in range(25):
                db.session.add(make_order(f'user{i}@x.com', 'confirmed', 10, days_ago=i))
            db.session.commit()

        response = client.get('/api/admin/customers?page=1&per_page=20')
        data = json.loads(response.data)
        assert len(data['customers']) == 20
        assert data['pagination']['total'] == 25
        assert data['pagination']['has_next'] is True

        response2 = client.get('/api/admin/customers?page=2&per_page=20')
        data2 = json.loads(response2.data)
        assert len(data2['customers']) == 5
        assert data2['pagination']['has_next'] is False

    def test_display_name_derivation_guest_fallback(self, client):
        with app.app_context():
            db.session.add(make_order('noaddr@x.com', 'confirmed', 10, shipping_address=None))
            db.session.commit()

        response = client.get('/api/admin/customers')
        customer = json.loads(response.data)['customers'][0]
        assert customer['display_name'] == 'Guest'

    def test_display_name_derivation_from_shipping_address(self, client):
        with app.app_context():
            db.session.add(make_order('named@x.com', 'confirmed', 10, shipping_address={'name': 'Jane Doe'}))
            db.session.commit()

        response = client.get('/api/admin/customers')
        customer = json.loads(response.data)['customers'][0]
        assert customer['display_name'] == 'Jane Doe'

    def test_admin_can_list_customers(self, client):
        with app.app_context():
            db.session.add(make_order('a@x.com', 'confirmed', 10))
            db.session.commit()

        response = client.get('/api/admin/customers')
        assert response.status_code == 200

    def test_stats_reflect_full_dataset_not_just_current_page(self, client):
        with app.app_context():
            for i in range(25):
                db.session.add(make_order(f'user{i}@x.com', 'confirmed', 10, days_ago=i))
            db.session.add(make_order('incomplete@x.com', 'payment_pending', 999, days_ago=0))
            db.session.commit()

        response = client.get('/api/admin/customers?page=1&per_page=20')
        stats = json.loads(response.data)['stats']
        assert stats['total_customers'] == 26
        assert stats['total_revenue'] == 250.0
        assert stats['customers_with_incomplete'] == 1


class TestAdminCustomerDetail:
    def test_completed_vs_incomplete_split(self, client):
        with app.app_context():
            db.session.add_all([
                make_order('a@x.com', 'confirmed', 100),
                make_order('a@x.com', 'confirmed', 50),
                make_order('a@x.com', 'payment_pending', 30),
            ])
            db.session.commit()

        response = client.get('/api/admin/customers/detail?email=a@x.com')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data['completed_orders']) == 2
        assert len(data['incomplete_orders']) == 1
        assert data['completed_orders'][0]['order_number']

    def test_not_found_for_unknown_email(self, client):
        response = client.get('/api/admin/customers/detail?email=nobody@x.com')
        assert response.status_code == 404

    def test_missing_email_param(self, client):
        response = client.get('/api/admin/customers/detail')
        assert response.status_code == 400

    def test_case_insensitive_lookup(self, client):
        with app.app_context():
            db.session.add(make_order('Mixed@X.com', 'confirmed', 10))
            db.session.commit()

        response = client.get('/api/admin/customers/detail?email=mixed@x.com')
        assert response.status_code == 200

    def test_admin_can_view_customer_detail(self, client):
        with app.app_context():
            db.session.add(make_order('a@x.com', 'confirmed', 10))
            db.session.commit()

        response = client.get('/api/admin/customers/detail?email=a@x.com')
        assert response.status_code == 200


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
