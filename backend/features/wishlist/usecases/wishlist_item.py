from extensions import db
from features.wishlist.domains import wishlist_item as wishlist_ops
from features.catalog.domains import product as product_ops


def list_for_user(*, user_id):
    return wishlist_ops.list_for_user(user_id=user_id)


def process_add(*, user_id, product_id):
    'Returns (item, created) on success, or (None, None) if the product does not exist (usecases never raise, SS9).'
    if not product_ops.find_by_id(product_id=product_id):
        return None, None

    existing = wishlist_ops.find_for_user_and_product(user_id=user_id, product_id=product_id)
    if existing:
        return existing, False

    item = wishlist_ops.create_item(user_id=user_id, product_id=product_id)
    db.session.commit()
    return item, True


def process_remove(*, item_id, user_id):
    wishlist_ops.delete_item(item_id=item_id, user_id=user_id)
    db.session.commit()
