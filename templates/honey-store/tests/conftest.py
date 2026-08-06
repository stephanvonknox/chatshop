import os
import sys

# Ensure this template's root (templates/honey-store/) is on sys.path so
# `from backend.app import app` works even when pytest chooses a different
# rootdir/cwd.
TEMPLATE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if TEMPLATE_ROOT not in sys.path:
    sys.path.insert(0, TEMPLATE_ROOT)


def login_as_admin(client, db, User, email='pytest-admin@example.com'):
    """Create (or reuse) an admin user and authenticate the test client's
    session as that admin, bypassing the rate-limited /api/auth/login route.
    Must be called within an active app context."""
    from werkzeug.security import generate_password_hash

    admin = User.query.filter_by(email=email).first()
    if not admin:
        admin = User(email=email, first_name='Pytest', last_name='Admin', is_active=True, is_admin=True,
                      password_hash=generate_password_hash('pytest-admin-password'))
        db.session.add(admin)
        db.session.commit()
    elif not admin.is_admin:
        admin.is_admin = True
        db.session.commit()

    with client.session_transaction() as sess:
        sess['user_id'] = admin.id

    return admin
