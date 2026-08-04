import secrets

from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db
from errors import NotFoundError

from features.auth.domains.model import User


def find_by_email(*, email: str):
    'SELECT (single, optional): a user by email, or None.'
    return User.query.filter_by(email=email).first()


def find_by_id(*, user_id: int):
    'SELECT (single, optional): a user by id, or None.'
    return User.query.get(user_id)


def count_active() -> int:
    'Computation (count): number of active users.'
    return User.query.filter_by(is_active=True).count()


def create_user(*, email: str, password: str, first_name: str, last_name: str, phone: str = '') -> User:
    'INSERT (new aggregate): create a user with a hashed password.'
    user = User(email=email, first_name=first_name, last_name=last_name, phone=phone,
                password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.flush()
    return user


def verify_password(user: User, password: str) -> bool:
    'Computation (verify): whether a plaintext password matches a user\'s stored hash.'
    return check_password_hash(user.password_hash, password)


def update_profile(*, user_id: int, fields: dict) -> User:
    'UPDATE: apply a partial field update (first_name/last_name/phone only) to a user.'
    user = find_by_id(user_id=user_id)
    if not user:
        raise NotFoundError(code='user_not_found', message='User not found')
    for field in ('first_name', 'last_name', 'phone'):
        if field in fields:
            setattr(user, field, fields[field])
    return user


def create_google_user(*, email: str, first_name: str, last_name: str, google_id: str) -> User:
    'INSERT (new aggregate): create a user from Google OAuth claims.'
    user = User(email=email, first_name=first_name, last_name=last_name, phone='', google_id=google_id,
                password_hash=generate_password_hash(secrets.token_urlsafe(32)))
    db.session.add(user)
    db.session.flush()
    return user


def set_google_id(user: User, *, google_id: str) -> None:
    'UPDATE: link an existing user to a Google account id.'
    user.google_id = google_id
