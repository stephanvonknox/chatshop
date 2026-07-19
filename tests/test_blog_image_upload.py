import io
import os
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
    app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'tests', 'tmp_uploads')

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            login_as_admin(client, db, User)
            yield client

    try:
        import shutil
        shutil.rmtree(app.config['UPLOAD_FOLDER'])
    except Exception:
        pass


def test_blog_upload_requires_file(client):
    resp = client.post('/api/blog/upload', data={}, content_type='multipart/form-data')
    assert resp.status_code == 400
    assert resp.json and 'error' in resp.json


def test_blog_upload_rejects_invalid_extension(client):
    data = {'file': (io.BytesIO(b'not an image'), 'test.txt')}
    resp = client.post('/api/blog/upload', data=data, content_type='multipart/form-data')
    assert resp.status_code == 400
    assert resp.json and 'error' in resp.json


def test_blog_upload_success(client):
    # Minimal JPEG header bytes are enough for server-side extension validation
    jpeg_bytes = b'\xff\xd8\xff\xe0' + b'0' * 128
    data = {'file': (io.BytesIO(jpeg_bytes), 'featured.jpg')}

    resp = client.post('/api/blog/upload', data=data, content_type='multipart/form-data')
    assert resp.status_code == 201

    payload = resp.json
    assert payload.get('success') is True
    image_url = payload.get('image_url')
    assert image_url and image_url.startswith('/uploads/')

    filename = os.path.basename(image_url)
    assert filename.startswith('blog_')

    uploaded_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    assert os.path.exists(uploaded_path)
    with open(uploaded_path, 'rb') as f:
        saved = f.read()
    assert saved == jpeg_bytes
