import json
import os
import uuid
from datetime import datetime
from typing import Optional

from werkzeug.utils import secure_filename


def _cert_dir(upload_root: str) -> str:
    return os.path.join(upload_root, 'certifications')


def store_uploaded_certification(file, *, upload_root: str, uploaded_by) -> tuple:
    'Cache/IO (store): save an uploaded PDF + latest.json sidecar. Returns (file_url, metadata_write_ok).'
    cert_dir = _cert_dir(upload_root)
    os.makedirs(cert_dir, exist_ok=True)

    filename = secure_filename(file.filename)
    unique_name = f"{uuid.uuid4().hex}_{filename}"
    file.save(os.path.join(cert_dir, unique_name))
    file_url = f"/uploads/certifications/{unique_name}"

    metadata_write_ok = True
    try:
        latest = {'file_url': file_url, 'uploaded_by': uploaded_by, 'created_at': datetime.utcnow().isoformat()}
        with open(os.path.join(cert_dir, 'latest.json'), 'w') as f:
            json.dump(latest, f)
    except Exception:
        metadata_write_ok = False

    return file_url, metadata_write_ok


def find_latest(*, upload_root: str) -> Optional[dict]:
    'Cache/IO (read, idempotent): the latest certification record, or None.'
    cert_meta_path = os.path.join(_cert_dir(upload_root), 'latest.json')
    if not os.path.exists(cert_meta_path):
        return None
    with open(cert_meta_path, 'r') as f:
        return json.load(f)
