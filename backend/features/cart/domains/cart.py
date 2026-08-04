from extensions import db
from errors import NotFoundError

from features.cart.domains.model import Cart, CartItem


def find_by_session(*, session_id: str):
    'SELECT (single, optional): a cart by session id, or None.'
    return Cart.query.filter_by(session_id=session_id).first()


def create_cart(*, session_id: str, user_id: int = None) -> Cart:
    'INSERT (new aggregate): create a cart for a session.'
    cart = Cart(session_id=session_id, user_id=user_id)
    db.session.add(cart)
    db.session.flush()
    return cart


def get_or_create(*, session_id: str, user_id: int = None) -> Cart:
    'UPDATE (idempotent): the session\'s cart, creating one if missing, associating user_id if newly known.'
    cart = find_by_session(session_id=session_id)
    if not cart:
        return create_cart(session_id=session_id, user_id=user_id)
    if user_id and not cart.user_id:
        cart.user_id = user_id
    return cart


def compute_item_total_price(item: CartItem) -> float:
    'Computation: total price for a cart line item.'
    return float(item.price) * item.quantity


def compute_total_items(cart: Cart) -> int:
    'Computation: total unit count across all line items.'
    return sum(item.quantity for item in cart.items)


def compute_subtotal(cart: Cart) -> float:
    'Computation: cart subtotal across all line items.'
    return sum(compute_item_total_price(item) for item in cart.items)


def find_item_by_id(*, cart_id: int, item_id: int):
    'SELECT (single, optional): a cart item by id, scoped to its cart, or None.'
    return CartItem.query.filter_by(id=item_id, cart_id=cart_id).first()


def find_item_by_product(*, cart_id: int, product_id: int, variant_sku: str = None):
    'SELECT (single, optional): an existing line item for a product(+variant) in a cart, or None.'
    query = CartItem.query.filter_by(cart_id=cart_id, product_id=product_id)
    if variant_sku:
        query = query.filter_by(variant_sku=variant_sku)
    return query.first()


def append_item(*, cart_id: int, product_id: int, quantity: int, price, variant_sku: str = None,
                 variant_name: str = None) -> CartItem:
    'INSERT (append child): add a new line item to a cart.'
    item = CartItem(cart_id=cart_id, product_id=product_id, quantity=quantity, price=price,
                     variant_sku=variant_sku, variant_name=variant_name)
    db.session.add(item)
    db.session.flush()
    return item


def set_item_quantity(item: CartItem, *, quantity: int) -> None:
    'UPDATE: set a line item\'s quantity.'
    item.quantity = quantity


def remove_item(*, cart_id: int, item_id: int) -> None:
    'DELETE: remove a line item from a cart.'
    item = find_item_by_id(cart_id=cart_id, item_id=item_id)
    if not item:
        raise NotFoundError(code='cart_item_not_found', message='Cart item not found')
    db.session.delete(item)


def bulk_delete_items(*, cart_id: int) -> None:
    'DELETE (bulk): remove all line items from a cart.'
    CartItem.query.filter_by(cart_id=cart_id).delete()
