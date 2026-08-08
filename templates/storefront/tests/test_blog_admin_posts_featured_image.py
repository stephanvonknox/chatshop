import pytest
from pathlib import Path

# Add backend to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from app import app, db, User

sys.path.insert(0, str(Path(__file__).parent))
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


def test_create_post_persists_featured_image(client):
    payload = {
        'title': 'My Featured Image Post',
        'excerpt': 'Short',
        'content': '<p>Hello</p>',
        'featured_image': '/uploads/blog_20260108_000000_featured.jpg',
        'is_published': False,
        'author': 'Admin',
        'tags': []
    }

    resp = client.post('/api/admin/blog/posts', json=payload)
    assert resp.status_code == 201
    post = resp.json.get('post')
    assert post
    assert post.get('featured_image') == payload['featured_image']


def test_update_post_can_change_featured_image(client):
    create_payload = {
        'title': 'Update Featured Image Post',
        'excerpt': 'Short',
        'content': '<p>Hello</p>',
        'featured_image': '/uploads/blog_old.jpg',
        'is_published': False,
        'author': 'Admin',
        'tags': []
    }

    create_resp = client.post('/api/admin/blog/posts', json=create_payload)
    assert create_resp.status_code == 201
    created = create_resp.json['post']
    slug = created['slug']

    update_payload = {
        'featured_image': '/uploads/blog_new.jpg',
        'title': created['title'],
        'excerpt': created.get('excerpt', ''),
        'content': created.get('content', '<p>Hello</p>'),
        'author': created.get('author', 'Admin'),
        'is_published': created.get('is_published', False),
        'tags': created.get('tags', [])
    }

    update_resp = client.put(f'/api/admin/blog/posts/{slug}', json=update_payload)
    assert update_resp.status_code == 200
    updated = update_resp.json.get('post')
    assert updated
    assert updated.get('featured_image') == update_payload['featured_image']


def test_featured_image_visible_in_public_api_when_published(client):
    payload = {
        'title': 'Published Featured Image Post',
        'excerpt': 'Short',
        'content': '<p>Hello</p>',
        'featured_image': '/uploads/blog_published.jpg',
        'is_published': True,
        'author': 'Admin',
        'tags': []
    }

    create_resp = client.post('/api/admin/blog/posts', json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json['post']
    slug = created['slug']

    # Public endpoint should only show published posts
    public_resp = client.get(f'/api/blog/posts/{slug}')
    assert public_resp.status_code == 200
    public_post = public_resp.json.get('post')
    assert public_post
    assert public_post.get('featured_image') == payload['featured_image']
