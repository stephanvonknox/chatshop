"""Session/Bearer-token auth guards, relocated out of app.py so every feature
(starting with blog's admin routes) has a stable import target from day one,
instead of a forward dependency on the auth feature migration.

build_auth_guards(app, user_model) is a factory, not a module-level `from app
import app, User` self-reference: this codebase imports app.py under two
different names in different test files (`from app import ...` and
`from backend.app import ...`), which register as two distinct entries in
sys.modules for the same file. A hardcoded self-import back to a fixed name
deadlocks under whichever path wasn't used to enter app.py in the first place
(ImportError: partially initialized module). Passing `app`/`User` in as
arguments sidesteps that entirely -- this module never imports app.py.

`user_model` is `User` from app.py until the auth feature migration moves it
to features/auth/domains/model.py; only the `user_model.query.get(...)` call
below needs to change at that point."""
from functools import wraps
from flask import request, session, g, jsonify
from itsdangerous import URLSafeTimedSerializer


def build_auth_guards(app, user_model):
    """Returns (generate_auth_token, verify_token, login_required, admin_required)
    bound to the given Flask app + user row class."""

    def generate_auth_token(user_id: int) -> str:
        """Generate a signed auth token"""
        s = URLSafeTimedSerializer(app.config['SECRET_KEY'])
        return s.dumps({'user_id': user_id})

    def verify_token(token: str):
        """Verify a signed auth token"""
        s = URLSafeTimedSerializer(app.config['SECRET_KEY'])
        try:
            data = s.loads(token, max_age=86400 * 30)  # 30 days
            return data['user_id']
        except Exception:
            return None

    def _resolve_authenticated_user():
        """Resolve the current user from session cookie or Bearer token, without redirecting."""
        user_id = session.get('user_id')

        if not user_id:
            auth_header = request.headers.get('Authorization')
            if auth_header and auth_header.startswith('Bearer '):
                token = auth_header.split(' ', 1)[1]
                user_id = verify_token(token)

        if not user_id:
            return None

        user = user_model.query.get(user_id)
        if not user or not user.is_active:
            return None

        return user

    def login_required(f):
        """Require a valid, active, logged-in user (session cookie or Bearer token)."""
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user = _resolve_authenticated_user()
            if not user:
                return jsonify({'success': False, 'error': 'Authentication required',
                                 'code': 'unauthorized'}), 401

            request.current_user = user
            g.current_user = user
            return f(*args, **kwargs)
        return decorated_function

    def admin_required(f):
        """Require a valid, active, logged-in user who also has admin privileges."""
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user = _resolve_authenticated_user()
            if not user:
                return jsonify({'success': False, 'error': 'Authentication required',
                                 'code': 'unauthorized'}), 401
            if not user.is_admin:
                return jsonify({'success': False, 'error': 'Admin privileges required',
                                 'code': 'forbidden'}), 403

            request.current_user = user
            g.current_user = user
            return f(*args, **kwargs)
        return decorated_function

    return generate_auth_token, verify_token, login_required, admin_required
