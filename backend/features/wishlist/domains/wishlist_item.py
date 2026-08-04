from extensions import db
from errors import NotFoundError

from features.wishlist.domains.model import WishlistItem


def list_for_user(*, user_id: int):
    'SELECT (collection): a user\'s wishlist items, newest first.'
    return WishlistItem.query.filter_by(user_id=user_id).order_by(WishlistItem.created_at.desc()).all()


def find_for_user_and_product(*, user_id: int, product_id: int):
    'SELECT (single, optional): a user\'s wishlist item for a product, or None.'
    return WishlistItem.query.filter_by(user_id=user_id, product_id=product_id).first()


def create_item(*, user_id: int, product_id: int) -> WishlistItem:
    'INSERT (new aggregate): add a product to a user\'s wishlist.'
    item = WishlistItem(user_id=user_id, product_id=product_id)
    db.session.add(item)
    db.session.flush()
    return item


def delete_item(*, item_id: int, user_id: int) -> None:
    'DELETE: remove a wishlist item, scoped to its owning user.'
    item = WishlistItem.query.filter_by(id=item_id, user_id=user_id).first()
    if not item:
        raise NotFoundError(code='wishlist_item_not_found', message='Wishlist item not found')
    db.session.delete(item)
