"""
Characterization tests for blog routes, pinning current behavior before the
blog feature migration (refactor plan, Phase 1, feature 1). Existing coverage
in test_blog_admin_posts_featured_image.py and test_blog_image_upload.py is
narrower (featured_image field, upload validation) -- this file covers the
routes/behaviors those don't: public list/pagination/filters, public single
post + 404, admin list + status filter + auth enforcement, delete, and
validation errors.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from app import app, db, User, BlogPost

sys.path.insert(0, str(Path(__file__).parent))
from conftest import login_as_admin


@pytest.fixture
def admin_client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            login_as_admin(client, db, User)
            yield client


@pytest.fixture
def anon_client():
    """Same fresh DB, no session -- for public routes and auth-enforcement checks."""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


def _seed_post(slug='hello-world', is_published=True, tags=None, title='Hello World', **extra):
    from datetime import datetime
    post = BlogPost(
        title=title,
        slug=slug,
        excerpt='an excerpt',
        content='full content here',
        author='Admin',
        tags=tags or [],
        is_published=is_published,
        published_at=datetime.utcnow() if is_published else None,
        **extra,
    )
    db.session.add(post)
    db.session.commit()
    return post


class TestPublicList:
    def test_lists_only_published_posts_with_pagination_shape(self, anon_client):
        with app.app_context():
            _seed_post(slug='published-1', is_published=True)
            _seed_post(slug='draft-1', is_published=False)

        resp = anon_client.get('/api/blog/posts')
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data['posts']) == 1
        assert data['posts'][0]['slug'] == 'published-1'
        assert set(data['pagination'].keys()) == {'page', 'pages', 'per_page', 'total', 'has_next', 'has_prev'}

    def test_filters_by_tag(self, anon_client):
        with app.app_context():
            _seed_post(slug='tagged', tags=['honey'])
            _seed_post(slug='untagged', tags=['other'])

        resp = anon_client.get('/api/blog/posts?tag=honey')
        assert resp.status_code == 200
        slugs = [p['slug'] for p in resp.get_json()['posts']]
        assert slugs == ['tagged']

    def test_filters_by_search_across_title_content_excerpt(self, anon_client):
        with app.app_context():
            _seed_post(slug='match', title='Special Wildflower Honey')
            _seed_post(slug='no-match', title='Unrelated Post')

        resp = anon_client.get('/api/blog/posts?search=wildflower')
        assert resp.status_code == 200
        slugs = [p['slug'] for p in resp.get_json()['posts']]
        assert slugs == ['match']


class TestPublicSingle:
    def test_returns_published_post_by_slug(self, anon_client):
        with app.app_context():
            _seed_post(slug='visible', is_published=True)

        resp = anon_client.get('/api/blog/posts/visible')
        assert resp.status_code == 200
        assert resp.get_json()['post']['slug'] == 'visible'

    def test_404_for_unpublished_post(self, anon_client):
        with app.app_context():
            _seed_post(slug='hidden', is_published=False)

        resp = anon_client.get('/api/blog/posts/hidden')
        assert resp.status_code == 404

    def test_404_for_nonexistent_slug(self, anon_client):
        resp = anon_client.get('/api/blog/posts/does-not-exist')
        assert resp.status_code == 404


class TestAdminList:
    def test_requires_admin_auth(self, anon_client):
        resp = anon_client.get('/api/admin/blog/posts')
        assert resp.status_code == 401

    def test_lists_all_statuses_by_default(self, admin_client):
        with app.app_context():
            _seed_post(slug='pub', is_published=True)
            _seed_post(slug='draft', is_published=False)

        resp = admin_client.get('/api/admin/blog/posts')
        assert resp.status_code == 200
        assert resp.get_json()['pagination']['total'] == 2

    def test_status_filter_draft(self, admin_client):
        with app.app_context():
            _seed_post(slug='pub', is_published=True)
            _seed_post(slug='draft', is_published=False)

        resp = admin_client.get('/api/admin/blog/posts?status=draft')
        assert resp.status_code == 200
        slugs = [p['slug'] for p in resp.get_json()['posts']]
        assert slugs == ['draft']


class TestCreateValidation:
    def test_missing_title_returns_400(self, admin_client):
        resp = admin_client.post('/api/admin/blog/posts', json={'content': 'body'})
        assert resp.status_code == 400

    def test_missing_content_returns_400(self, admin_client):
        resp = admin_client.post('/api/admin/blog/posts', json={'title': 'T'})
        assert resp.status_code == 400

    def test_duplicate_title_gets_suffixed_slug(self, admin_client):
        resp1 = admin_client.post('/api/admin/blog/posts', json={'title': 'Same Title', 'content': 'a'})
        resp2 = admin_client.post('/api/admin/blog/posts', json={'title': 'Same Title', 'content': 'b'})
        assert resp1.status_code == 201
        assert resp2.status_code == 201
        assert resp1.get_json()['post']['slug'] != resp2.get_json()['post']['slug']


class TestUpdateDelete:
    def test_update_404_for_missing_slug(self, admin_client):
        resp = admin_client.put('/api/admin/blog/posts/nope', json={'title': 'x'})
        assert resp.status_code == 404

    def test_delete_success_then_404(self, admin_client):
        with app.app_context():
            _seed_post(slug='to-delete')

        resp = admin_client.delete('/api/admin/blog/posts/to-delete')
        assert resp.status_code == 200

        resp2 = admin_client.delete('/api/admin/blog/posts/to-delete')
        assert resp2.status_code == 404

    def test_delete_requires_admin_auth(self, anon_client):
        with app.app_context():
            _seed_post(slug='protected')
        resp = anon_client.delete('/api/admin/blog/posts/protected')
        assert resp.status_code == 401
