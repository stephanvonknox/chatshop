"""
Characterization tests for auth routes (register/login/logout/verify/profile/
google) -- no prior real coverage existed (tests/conftest.py's login_as_admin
bypasses the actual login route entirely). Pins current behavior before the
auth feature migration (refactor plan, Phase 1, feature 8).

Google OAuth is deliberately migrated with its exact current (unverified)
behavior preserved per an explicit user decision -- fixing that gap is a
tracked follow-up, not part of this migration. These tests pin the *current*
insecure-but-existing behavior so the migration doesn't accidentally change it
either direction.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))
from werkzeug.security import generate_password_hash
from app import app, db, User, limiter

sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    # Auth routes are rate-limited (@limiter.limit(...)); the limiter's memory
    # storage persists for the whole process (app/limiter are true singletons
    # now -- see backend/extensions.py), so repeated register/login calls
    # across this file's many tests would otherwise trip the per-minute limit.
    # RATELIMIT_ENABLED config alone doesn't reliably work here since
    # limiter.init_app(app) already ran at import time -- disable directly.
    limiter.enabled = False
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client


def _register(client, email='new@example.com', password='password123', first_name='A', last_name='B'):
    return client.post('/api/auth/register', json={
        'email': email, 'password': password, 'first_name': first_name, 'last_name': last_name,
    })


class TestRegister:
    def test_missing_field_returns_400(self, client):
        resp = client.post('/api/auth/register', json={'email': 'x@example.com'})
        assert resp.status_code == 400

    def test_short_password_returns_400(self, client):
        resp = _register(client, password='short')
        assert resp.status_code == 400

    def test_success_returns_token_and_sets_session(self, client):
        resp = _register(client)
        assert resp.status_code == 201
        data = resp.get_json()
        assert data['success'] is True
        assert 'token' in data
        assert data['user']['email'] == 'new@example.com'

        # session was set -- verify should now succeed without a token
        verify_resp = client.get('/api/auth/verify')
        assert verify_resp.status_code == 200
        assert verify_resp.get_json()['valid'] is True

    def test_duplicate_email_returns_409(self, client):
        _register(client)
        resp = _register(client)
        assert resp.status_code == 409


class TestLogin:
    def test_missing_credentials_returns_400(self, client):
        resp = client.post('/api/auth/login', json={'email': 'x@example.com'})
        assert resp.status_code == 400

    def test_wrong_password_returns_401(self, client):
        _register(client)
        resp = client.post('/api/auth/login', json={'email': 'new@example.com', 'password': 'wrongpass'})
        assert resp.status_code == 401

    def test_nonexistent_user_returns_401(self, client):
        resp = client.post('/api/auth/login', json={'email': 'nobody@example.com', 'password': 'x'})
        assert resp.status_code == 401

    def test_success_returns_token(self, client):
        _register(client)
        resp = client.post('/api/auth/login', json={'email': 'new@example.com', 'password': 'password123'})
        assert resp.status_code == 200
        assert 'token' in resp.get_json()

    def test_deactivated_account_returns_403(self, client):
        with app.app_context():
            user = User(email='inactive@example.com', first_name='I', last_name='N', is_active=False,
                        password_hash=generate_password_hash('password123'))
            db.session.add(user)
            db.session.commit()
        resp = client.post('/api/auth/login', json={'email': 'inactive@example.com', 'password': 'password123'})
        assert resp.status_code == 403


class TestLogoutAndVerify:
    def test_verify_without_session_returns_401(self, client):
        resp = client.get('/api/auth/verify')
        assert resp.status_code == 401

    def test_logout_clears_session(self, client):
        _register(client)
        assert client.get('/api/auth/verify').status_code == 200
        logout_resp = client.post('/api/auth/logout')
        assert logout_resp.status_code == 200
        assert client.get('/api/auth/verify').status_code == 401

    def test_verify_via_bearer_token(self, client):
        register_resp = _register(client)
        token = register_resp.get_json()['token']
        client.post('/api/auth/logout')  # clear session, force bearer path

        resp = client.get('/api/auth/verify', headers={'Authorization': f'Bearer {token}'})
        assert resp.status_code == 200
        assert resp.get_json()['valid'] is True


class TestProfile:
    def test_get_requires_auth(self, client):
        resp = client.get('/api/auth/profile')
        assert resp.status_code == 401

    def test_get_returns_current_user(self, client):
        _register(client)
        resp = client.get('/api/auth/profile')
        assert resp.status_code == 200
        assert resp.get_json()['user']['email'] == 'new@example.com'

    def test_update_changes_allowed_fields(self, client):
        _register(client)
        resp = client.put('/api/auth/profile', json={'first_name': 'Changed', 'phone': '5551234'})
        assert resp.status_code == 200
        user = resp.get_json()['user']
        assert user['first_name'] == 'Changed'
        assert user['phone'] == '5551234'

    def test_update_ignores_disallowed_fields(self, client):
        _register(client)
        resp = client.put('/api/auth/profile', json={'is_admin': True})
        assert resp.status_code == 200
        assert resp.get_json()['user']['is_admin'] is False


class TestGoogleOAuth:
    """Pins current (unverified) behavior -- see module docstring."""

    def test_missing_email_returns_400(self, client):
        resp = client.post('/api/auth/google', json={'user_info': {'given_name': 'X'}})
        assert resp.status_code == 400

    def test_creates_new_user_from_unverified_claims(self, client):
        resp = client.post('/api/auth/google', json={
            'user_info': {'email': 'googleuser@example.com', 'given_name': 'G', 'family_name': 'U', 'sub': 'sub123'},
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['user']['email'] == 'googleuser@example.com'

        with app.app_context():
            user = User.query.filter_by(email='googleuser@example.com').first()
            assert user is not None
            assert user.google_id == 'sub123'

    def test_existing_user_reuses_account(self, client):
        _register(client, email='existing@example.com')
        resp = client.post('/api/auth/google', json={
            'user_info': {'email': 'existing@example.com', 'given_name': 'X', 'family_name': 'Y', 'sub': 'sub456'},
        })
        assert resp.status_code == 200
        with app.app_context():
            matching = User.query.filter_by(email='existing@example.com').all()
            assert len(matching) == 1  # no duplicate created
            assert matching[0].google_id == 'sub456'

    def test_deactivated_account_returns_403(self, client):
        with app.app_context():
            user = User(email='deactivated@example.com', first_name='D', last_name='E', is_active=False,
                        password_hash=generate_password_hash('x'))
            db.session.add(user)
            db.session.commit()
        resp = client.post('/api/auth/google', json={
            'user_info': {'email': 'deactivated@example.com', 'sub': 'sub789'},
        })
        assert resp.status_code == 403
