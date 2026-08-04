from datetime import datetime

from extensions import db
from errors import NotFoundError, ConflictError

from features.promotions.domains.model import PromoCode


def list_all(*, order_by_created_desc: bool = False):
    'SELECT (collection): all promo codes.'
    query = PromoCode.query
    if order_by_created_desc:
        query = query.order_by(PromoCode.created_at.desc())
    return query.all()


def find_by_id(*, promo_id: int):
    'SELECT (single, optional): a promo code by id, or None.'
    return PromoCode.query.get(promo_id)


def find_by_code(*, code: str):
    'SELECT (single, optional): a promo code by its (uppercased) code, or None.'
    return PromoCode.query.filter_by(code=code).first()


def check_promo_validity(promo: PromoCode, *, order_amount: float = 0) -> bool:
    'Computation (check): whether a promo code currently applies to an order amount.'
    now = datetime.utcnow()
    if not promo.is_active:
        return False
    if promo.valid_from and now < promo.valid_from:
        return False
    if promo.valid_until and now > promo.valid_until:
        return False
    if promo.usage_limit and promo.used_count >= promo.usage_limit:
        return False
    if promo.minimum_order_amount and order_amount < float(promo.minimum_order_amount):
        return False
    return True


def calculate_discount(promo: PromoCode, *, order_amount: float) -> float:
    'Computation (calculate): discount amount a promo code applies to an order.'
    if not check_promo_validity(promo, order_amount=order_amount):
        return 0.0
    if promo.discount_type == 'percentage':
        discount = order_amount * (float(promo.discount_value) / 100)
        if promo.discount_cap:
            discount = min(discount, float(promo.discount_cap))
        return discount
    return min(float(promo.discount_value), order_amount)


def create_promo(*, code: str, discount_type: str, discount_value, discount_cap=None,
                  minimum_order_amount=0, usage_limit=None, is_active: bool = True,
                  valid_until: str = None) -> PromoCode:
    'INSERT (new aggregate): create a promo code with a unique, uppercased code.'
    code = code.upper()
    if find_by_code(code=code):
        raise ConflictError(code='promo_code_already_exists', message='Promo code already exists')
    promo = PromoCode(
        code=code, discount_type=discount_type, discount_value=discount_value,
        discount_cap=discount_cap, minimum_order_amount=minimum_order_amount,
        usage_limit=usage_limit, is_active=is_active,
        valid_until=datetime.fromisoformat(valid_until) if valid_until else None,
    )
    db.session.add(promo)
    db.session.flush()
    return promo


def update_promo(*, promo_id: int, fields: dict) -> PromoCode:
    'UPDATE: apply a partial field update to a promo code by id.'
    promo = find_by_id(promo_id=promo_id)
    if not promo:
        raise NotFoundError(code='promo_code_not_found', message='Promo code not found')

    if 'code' in fields:
        new_code = fields['code'].upper()
        if new_code != promo.code:
            if find_by_code(code=new_code):
                raise ConflictError(code='promo_code_already_exists', message='Promo code already exists')
            promo.code = new_code
    if 'description' in fields:
        promo.description = fields['description']
    if 'discount_type' in fields:
        promo.discount_type = fields['discount_type']
    if 'discount_value' in fields:
        promo.discount_value = fields['discount_value']
    if 'discount_cap' in fields:
        promo.discount_cap = fields['discount_cap']
    if 'minimum_order_amount' in fields:
        promo.minimum_order_amount = fields['minimum_order_amount']
    if 'usage_limit' in fields:
        promo.usage_limit = fields['usage_limit']
    if 'is_active' in fields:
        promo.is_active = fields['is_active']
    if 'valid_until' in fields:
        promo.valid_until = datetime.fromisoformat(fields['valid_until']) if fields['valid_until'] else None

    return promo


def delete_promo(*, promo_id: int) -> None:
    'DELETE: remove a promo code by id.'
    promo = find_by_id(promo_id=promo_id)
    if not promo:
        raise NotFoundError(code='promo_code_not_found', message='Promo code not found')
    db.session.delete(promo)
