from datetime import datetime

from extensions import db


class PromoCode(db.Model):
    """Promo code for discounts. Anemic -- no methods (see architecture-new.md
    SS6); validity/discount logic lives in domains/promo_code.py."""
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255))
    discount_type = db.Column(db.String(20), nullable=False)  # 'percentage' or 'fixed'
    discount_value = db.Column(db.Numeric(10, 2), nullable=False)
    discount_cap = db.Column(db.Numeric(10, 2))  # Maximum discount for percentage types
    minimum_order_amount = db.Column(db.Numeric(10, 2))
    usage_limit = db.Column(db.Integer)
    used_count = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    valid_from = db.Column(db.DateTime, default=datetime.utcnow)
    valid_until = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
