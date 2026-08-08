"""Cross-feature composition (product lookup, variant matching, stock checks)
lives here, not in domains/cart.py, per architecture-new.md SS11: cart's
domains/ never queries catalog's Product directly. Usecases never raise
(SS9) -- failures are returned as (None, error_dict) for the adapter to
translate into the matching HTTP response."""
from extensions import db
from features.cart.domains import cart as cart_ops
from features.catalog.domains import product as product_ops


def get_cart(*, session_id, user_id=None):
    cart = cart_ops.get_or_create(session_id=session_id, user_id=user_id)
    db.session.commit()
    return cart


def _match_variant(product, variant_sku, variant_name):
    if not product.variants:
        return None
    matched = None
    if variant_sku:
        for variant in product.variants:
            if variant.get('sku') == variant_sku:
                matched = variant
                break
    if not matched and variant_name:
        wanted = str(variant_name).strip().lower()
        for variant in product.variants:
            if str(variant.get('weight', '')).strip().lower() == wanted:
                matched = variant
                break
    return matched


def _effective_stock_for_item(product, item):
    'Stock available for an existing cart line item, honoring its stored variant if any.'
    available_stock = product.stock_quantity
    if item.variant_sku and getattr(product, 'variants', None):
        matched = False
        for variant in (product.variants or []):
            if variant.get('sku') == item.variant_sku:
                available_stock = variant.get('stock_quantity', product.stock_quantity)
                matched = True
                break
        if not matched and item.variant_name:
            wanted = str(item.variant_name).strip().lower()
            for variant in (product.variants or []):
                if str(variant.get('weight', '')).strip().lower() == wanted:
                    available_stock = variant.get('stock_quantity', product.stock_quantity)
                    break
    return available_stock


def process_add(*, session_id, product_id, quantity, variant_sku=None, variant_name=None):
    'Returns (cart, error) -- error is None on success, else {"message": str, "status": int}.'
    product = product_ops.find_by_id(product_id=product_id)
    if not product or not product.is_active:
        return None, {'message': 'Product not found', 'status': 404}

    item_price = product.price
    available_stock = product.stock_quantity

    if (variant_sku or variant_name) and product.variants:
        matched_variant = _match_variant(product, variant_sku, variant_name)
        if not matched_variant:
            return None, {'message': 'Variant not found', 'status': 404}
        item_price = matched_variant.get('price', product.price)
        available_stock = matched_variant.get('stock_quantity', product.stock_quantity)
        if not variant_sku:
            variant_sku = matched_variant.get('sku')
        if not variant_sku:
            weight_part = str(matched_variant.get('weight') or variant_name or '').strip()
            variant_sku = f"{product.sku}-{weight_part}".replace(' ', '').upper()

    if available_stock < quantity:
        return None, {'message': 'Insufficient stock', 'status': 400}

    cart = cart_ops.get_or_create(session_id=session_id)
    existing_item = cart_ops.find_item_by_product(cart_id=cart.id, product_id=product_id, variant_sku=variant_sku)
    if existing_item:
        new_quantity = existing_item.quantity + quantity
        if available_stock < new_quantity:
            return None, {'message': 'Insufficient stock', 'status': 400}
        cart_ops.set_item_quantity(existing_item, quantity=new_quantity)
    else:
        cart_ops.append_item(
            cart_id=cart.id, product_id=product_id, quantity=quantity, price=item_price,
            variant_sku=variant_sku, variant_name=variant_name,
        )

    db.session.commit()
    return cart, None


def process_update_quantity(*, session_id, item_id, quantity):
    'Returns (cart, error).'
    if not session_id:
        return None, {'message': 'No active cart session', 'status': 400}
    cart = cart_ops.find_by_session(session_id=session_id)
    if not cart:
        return None, {'message': 'Cart not found', 'status': 404}
    item = cart_ops.find_item_by_id(cart_id=cart.id, item_id=item_id)
    if not item:
        return None, {'message': 'Cart item not found', 'status': 404}

    if quantity == 0:
        cart_ops.remove_item(cart_id=cart.id, item_id=item_id)
    else:
        product = product_ops.find_by_id(product_id=item.product_id)
        available_stock = _effective_stock_for_item(product, item)
        if available_stock < quantity:
            return None, {'message': 'Insufficient stock', 'status': 400, 'available_stock': available_stock}
        cart_ops.set_item_quantity(item, quantity=quantity)

    db.session.commit()
    return cart, None


def process_remove(*, session_id, item_id):
    'Returns (cart, error).'
    if not session_id:
        return None, {'message': 'No active cart session', 'status': 400}
    cart = cart_ops.find_by_session(session_id=session_id)
    if not cart:
        return None, {'message': 'Cart not found', 'status': 404}
    item = cart_ops.find_item_by_id(cart_id=cart.id, item_id=item_id)
    if not item:
        return None, {'message': 'Cart item not found', 'status': 404}
    cart_ops.remove_item(cart_id=cart.id, item_id=item_id)
    db.session.commit()
    return cart, None


def process_clear(*, session_id):
    'Returns (cart, error).'
    if not session_id:
        return None, {'message': 'No active cart session', 'status': 400}
    cart = cart_ops.find_by_session(session_id=session_id)
    if not cart:
        return None, {'message': 'Cart not found', 'status': 404}
    cart_ops.bulk_delete_items(cart_id=cart.id)
    db.session.commit()
    return cart, None
