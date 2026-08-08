from extensions import db
from features.promotions.domains import promo_code as promo_ops


def list_all(*, order_by_created_desc=False):
    return promo_ops.list_all(order_by_created_desc=order_by_created_desc)


def find_by_code(*, code):
    return promo_ops.find_by_code(code=code)


def check_promo_validity(promo, *, order_amount=0):
    return promo_ops.check_promo_validity(promo, order_amount=order_amount)


def calculate_discount(promo, *, order_amount):
    return promo_ops.calculate_discount(promo, order_amount=order_amount)


def compute_stats():
    promos = promo_ops.list_all()
    total_codes = len(promos)
    active_codes = sum(1 for p in promos if p.is_active)
    total_uses = sum(p.used_count for p in promos)
    total_discount = 0
    for p in promos:
        if p.discount_type == 'percentage':
            avg_order_value = 50  # Assume average order value
            discount_per_use = (avg_order_value * float(p.discount_value) / 100)
        else:
            discount_per_use = float(p.discount_value)
        total_discount += discount_per_use * p.used_count
    stats = {
        'total_codes': total_codes,
        'active_codes': active_codes,
        'total_uses': total_uses,
        'total_discount_given': round(total_discount, 2),
    }
    return stats, promos


def process_create(*, code, discount_type, discount_value, discount_cap=None,
                    minimum_order_amount=0, usage_limit=None, is_active=True, valid_until=None):
    promo = promo_ops.create_promo(
        code=code, discount_type=discount_type, discount_value=discount_value,
        discount_cap=discount_cap, minimum_order_amount=minimum_order_amount,
        usage_limit=usage_limit, is_active=is_active, valid_until=valid_until,
    )
    db.session.commit()
    return promo


def process_update(*, promo_id, fields):
    promo = promo_ops.update_promo(promo_id=promo_id, fields=fields)
    db.session.commit()
    return promo


def process_delete(*, promo_id):
    promo_ops.delete_promo(promo_id=promo_id)
    db.session.commit()
