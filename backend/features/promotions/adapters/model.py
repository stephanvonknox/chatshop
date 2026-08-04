"""Response shapes. No Pydantic (Flask, not FastAPI, per the refactor plan's
YAGNI decision) -- replaces what PromoCode.to_dict() used to do on the model
itself (moved here to keep domains/model.py anemic per architecture-new.md
SS6)."""


def promo_code_to_dict(promo) -> dict:
    return {
        'id': promo.id,
        'code': promo.code,
        'description': promo.description,
        'discount_type': promo.discount_type,
        'discount_value': float(promo.discount_value),
        'discount_cap': float(promo.discount_cap) if promo.discount_cap else None,
        'minimum_order_amount': float(promo.minimum_order_amount) if promo.minimum_order_amount else None,
        'usage_limit': promo.usage_limit,
        'used_count': promo.used_count,
        'is_active': promo.is_active,
        'valid_from': promo.valid_from.isoformat(),
        'valid_until': promo.valid_until.isoformat() if promo.valid_until else None,
    }
