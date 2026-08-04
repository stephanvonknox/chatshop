import io
import os
import pytest
from pathlib import Path

# Add backend to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from app import app, db, User
from werkzeug.security import generate_password_hash

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'tests', 'tmp_uploads')

    # Ensure clean upload folder
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client

    # Teardown: remove upload folder
    try:
        import shutil
        shutil.rmtree(app.config['UPLOAD_FOLDER'])
    except Exception:
        pass


def create_user():
    user = User(email='admin@example.com', first_name='Admin', last_name='User', is_admin=True,
                password_hash=generate_password_hash('password123'))
    db.session.add(user)
    db.session.commit()
    return user


def test_upload_requires_auth(client):
    # Send without login
    data = {'pdf': (io.BytesIO(b'%PDF-1.4 test pdf'), 'test.pdf')}
    resp = client.post('/api/certification/upload', data=data, content_type='multipart/form-data')
    assert resp.status_code == 401
    assert resp.json and 'error' in resp.json


def test_upload_success(client):
    with app.app_context():
        user = create_user()

    # Login via API
    login_resp = client.post('/api/auth/login', json={'email': 'admin@example.com', 'password': 'password123'})
    assert login_resp.status_code == 200

    # Perform upload
    file_content = b'%PDF-1.4 test pdf content'
    data = {'pdf': (io.BytesIO(file_content), 'cert.pdf')}
    resp = client.post('/api/certification/upload', data=data, content_type='multipart/form-data')

    assert resp.status_code == 200
    assert resp.json.get('success') is True
    file_url = resp.json.get('file_url')
    assert file_url and file_url.endswith('.pdf')

    # Check file exists on disk
    # Uploaded file should exist under UPLOAD_FOLDER/certifications
    upload_root = app.config['UPLOAD_FOLDER']
    uploaded_abs_path = os.path.join(upload_root, 'certifications', os.path.basename(file_url))
    assert os.path.exists(uploaded_abs_path), f"Expected uploaded file at {uploaded_abs_path}"
    with open(uploaded_abs_path, 'rb') as f:
        saved = f.read()
    assert saved == file_content
