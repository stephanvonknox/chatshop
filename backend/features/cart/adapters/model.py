"""Response shapes. No Pydantic (Flask, not FastAPI, per the refactor plan's
YAGNI decision) -- reuses catalog's product_to_dict (pure, side-effect-free)
rather than reimplementing it here, the same pragmatic adapter-to-adapter
reuse used by features/wishlist/adapters/model.py."""
from features.catalog.adapters.model import product_to_dict
from features.cart.domains import cart as cart_ops


def cart_item_to_dict(item) -> dict:
    return {
        'id': item.id,
        'product': product_to_dict(item.product) if item.product else None,
        'quantity': item.quantity,
        'price': float(item.price),
        'total_price': cart_ops.compute_item_total_price(item),
        'variant_sku': item.variant_sku,
        'variant_name': item.variant_name,
        'created_at': item.created_at.isoformat(),
    }


def cart_to_dict(cart) -> dict:
    return {
        'id': cart.id,
        'session_id': cart.session_id,
        'user_id': cart.user_id,
        'items': [cart_item_to_dict(item) for item in cart.items],
        'total_items': cart_ops.compute_total_items(cart),
        'subtotal': cart_ops.compute_subtotal(cart),
        'updated_at': cart.updated_at.isoformat(),
    }
