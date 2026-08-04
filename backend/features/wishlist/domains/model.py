from datetime import datetime

from extensions import db


class WishlistItem(db.Model):
    """Wishlist item -- references catalog's Product and auth's User by plain
    FK id (no ORM relationship traversal from here). Anemic -- no methods."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
