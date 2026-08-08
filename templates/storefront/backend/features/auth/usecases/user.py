"""Session/token issuance (generate_auth_token) and Flask session cookie
writes stay in adapters/http.py, not here -- usecases hold no framework
context. Google OAuth here preserves its exact current (unverified) behavior
per an explicit product decision during the refactor; fixing that is a
tracked follow-up, not part of this migration."""
from extensions import db
from features.auth.domains import user as user_ops


def process_register(*, email, password, first_name, last_name, phone=''):
    'Returns (user, error) -- error is None on success, else {"message": str, "status": int}.'
    email = email.lower()
    if user_ops.find_by_email(email=email):
        return None, {'message': 'User already exists with this email', 'status': 409}
    if len(password) < 8:
        return None, {'message': 'Password must be at least 8 characters long', 'status': 400}
    user = user_ops.create_user(email=email, password=password, first_name=first_name,
                                 last_name=last_name, phone=phone)
    db.session.commit()
    return user, None


def process_login(*, email, password):
    'Returns (user, error).'
    user = user_ops.find_by_email(email=email.lower())
    if not user or not user_ops.verify_password(user, password):
        return None, {'message': 'Invalid email or password', 'status': 401}
    if not user.is_active:
        return None, {'message': 'Account is deactivated', 'status': 403}
    return user, None


def get_profile(*, user_id):
    return user_ops.find_by_id(user_id=user_id)


def process_update_profile(*, user_id, fields):
    user = user_ops.update_profile(user_id=user_id, fields=fields)
    db.session.commit()
    return user


def process_google_login(*, email, given_name, family_name, sub):
    'Returns (user, error). Mechanical move -- unverified email trust preserved (tracked follow-up).'
    email = email.lower()
    user = user_ops.find_by_email(email=email)
    if not user:
        user = user_ops.create_google_user(email=email, first_name=given_name, last_name=family_name, google_id=sub)
        db.session.commit()
    elif not user.google_id and sub:
        user_ops.set_google_id(user, google_id=sub)
        db.session.commit()

    if not user.is_active:
        return None, {'message': 'Account is deactivated', 'status': 403}
    return user, None
