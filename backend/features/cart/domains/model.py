from datetime import datetime

from extensions import db


class Cart(db.Model):
    """Shopping cart -- root aggregate; CartItem is a 1:N child (cascade
    delete). Anemic -- no methods/properties; computed totals live in
    domains/cart.py."""
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(255), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = db.relationship('CartItem', backref='cart', lazy=True, cascade='all, delete-orphan')


class CartItem(db.Model):
    """Cart line item -- 1:N child of Cart, references catalog's Product by
    plain FK id. Anemic -- no methods/properties."""
    id = db.Column(db.Integer, primary_key=True)
    cart_id = db.Column(db.Integer, db.ForeignKey('cart.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    price = db.Column(db.Numeric(10, 2), nullable=False)  # Price at time of adding to cart
    variant_sku = db.Column(db.String(100), nullable=True)  # Selected variant SKU
    variant_name = db.Column(db.String(100), nullable=True)  # Selected variant display name (e.g., "500g")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
