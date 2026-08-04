"""Response shapes. No Pydantic (Flask, not FastAPI, per the refactor plan's
YAGNI decision) -- replaces what User.to_dict() used to do on the model
itself (moved here to keep domains/model.py anemic per architecture-new.md
SS6). Deliberately excludes password_hash/google_id."""


def user_to_dict(user) -> dict:
    return {
        'id': user.id,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'phone': user.phone,
        'is_admin': user.is_admin,
        'created_at': user.created_at.isoformat(),
    }
