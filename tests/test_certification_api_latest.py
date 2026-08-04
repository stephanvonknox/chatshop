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
    app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'tests', 'tmp_uploads2')

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield client

    try:
        import shutil
        shutil.rmtree(app.config['UPLOAD_FOLDER'])
    except Exception:
        pass


def create_user():
    user = User(email='admin2@example.com', first_name='Admin2', last_name='User', is_admin=True,
                password_hash=generate_password_hash('password123'))
    db.session.add(user)
    db.session.commit()
    return user


def test_latest_certification_not_found(client):
    resp = client.get('/api/certification/latest')
    assert resp.status_code == 404
    data = resp.get_json()
    assert data['found'] is False


def test_latest_certification_after_upload(client):
    with app.app_context():
        user = create_user()

    # Login
    login_resp = client.post('/api/auth/login', json={'email': 'admin2@example.com', 'password': 'password123'})
    assert login_resp.status_code == 200

    # Upload
    file_content = b'%PDF-1.4 test pdf content'
    data = {'pdf': (io.BytesIO(file_content), 'cert2.pdf')}
    upload_resp = client.post('/api/certification/upload', data=data, content_type='multipart/form-data')
    assert upload_resp.status_code == 200

    latest = client.get('/api/certification/latest')
    assert latest.status_code == 200
    d = latest.get_json()
    assert d['found'] is True
    assert 'certification' in d
    assert d['certification']['file_url'].endswith('.pdf')
    # Also ensure the latest.json exists on disk
    upload_root = app.config['UPLOAD_FOLDER']
    cert_meta_path = os.path.join(upload_root, 'certifications', 'latest.json')
    assert os.path.exists(cert_meta_path)
