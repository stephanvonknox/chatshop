"""Cross-feature composition (cart lookup, product stock, promo validation)
lives here, not in domains/order.py, per architecture-new.md SS11. Usecases
never raise (SS9) -- checkout failures are returned as (None, error_dict)."""
import logging
import uuid

from extensions import db
from features.orders.domains import order as order_ops
from features.cart.domains import cart as cart_ops
from features.catalog.domains import product as product_ops
from features.promotions.domains import promo_code as promo_ops

logger = logging.getLogger(__name__)


def process_checkout(*, session_id, email, shipping_address, payment_method,
                      billing_address=None, shipping_method='standard', promo_code=None):
    'Returns (order, error) -- error is None on success, else {"message": str, "status": int}.'
    if not session_id:
        return None, {'message': 'No active cart session', 'status': 400}

    cart = cart_ops.find_by_session(session_id=session_id)
    if not cart or not cart.items:
        return None, {'message': 'Cart is empty', 'status': 400}

    products_by_id = {}
    for item in cart.items:
        product = product_ops.find_by_id(product_id=item.product_id)
        products_by_id[item.product_id] = product
        if not product or product.stock_quantity < item.quantity:
            name = product.name if product else 'item'
            return None, {'message': f'Insufficient stock for {name}', 'status': 400}

    subtotal = cart_ops.compute_subtotal(cart)
    shipping_amount = order_ops.compute_shipping(subtotal, shipping_method)

    discount_amount = 0
    if promo_code:
        promo = promo_ops.find_by_code(code=promo_code.upper())
        if promo and promo_ops.check_promo_validity(promo, order_amount=subtotal):
            discount_amount = promo_ops.calculate_discount(promo, order_amount=subtotal)
            promo.used_count += 1

    taxable_amount = subtotal - discount_amount
    tax_amount = order_ops.compute_tax(taxable_amount, (shipping_address or {}).get('state', 'CA'))
    total_amount = taxable_amount + tax_amount + shipping_amount

    order = order_ops.create_order(
        order_number=order_ops.generate_order_number(), user_id=cart.user_id, email=email,
        subtotal=subtotal, tax_amount=tax_amount, shipping_amount=shipping_amount,
        discount_amount=discount_amount, total_amount=total_amount,
        shipping_address=shipping_address, billing_address=billing_address or shipping_address,
        shipping_method=shipping_method, payment_method=payment_method,
    )

    for cart_item in cart.items:
        product = products_by_id[cart_item.product_id]
        order_ops.append_item(
            order_id=order.id, product_id=cart_item.product_id, quantity=cart_item.quantity,
            price=cart_item.price, product_name=product.name, product_sku=product.sku,
        )
        product_ops.update_stock_quantity(product_id=cart_item.product_id, delta=-cart_item.quantity)

    cart_ops.bulk_delete_items(cart_id=cart.id)
    db.session.commit()
    return order, None


def process_cod_checkout(*, data: dict, amount, order_id: str = None) -> dict:
    """Returns a response-shaped dict for the caller to jsonify -- mirrors
    the legacy handle_cod_order()'s blanket exception handling exactly, since
    that function is still called directly from payment-initiation code that
    hasn't migrated yet (refactor plan feature 12)."""
    try:
        transaction_id = order_id or f"COD{uuid.uuid4().hex[:12].upper()}"
        order_details = data.get('order_details', {}) or {}
        items = order_details.get('items', [])
        email = data.get('email', 'guest@acme-storefront.in')

        shipping_info = data.get('shipping_info') or order_details.get('shipping') or {}
        swg = order_details.get('shipping_weight_grams')
        if swg and isinstance(shipping_info, dict):
            shipping_info['shipping_weight_grams'] = swg

        try:
            gst_amount = float(order_details.get('gst_amount', 0) or 0)
        except Exception:
            gst_amount = 0.0
        try:
            shipping_fee = float(order_details.get('shipping_fee', 0) or 0)
        except Exception:
            shipping_fee = 0.0

        order = order_ops.create_order(
            order_number=transaction_id, email=email, status='confirmed',
            subtotal=order_details.get('subtotal', float(amount)), tax_amount=gst_amount,
            shipping_amount=shipping_fee, total_amount=float(order_details.get('total', float(amount))),
            payment_method='COD', payment_status='pending', payment_reference=transaction_id,
            discount_amount=order_details.get('discount', 0),
            shipping_address=shipping_info if shipping_info else None,
        )

        for item in items:
            product_data = item.get('product')
            if product_data:
                target_product_id = product_data.get('id')
                product_name = product_data.get('name', 'Product')
                product_sku = item.get('variant_sku') or product_data.get('sku', 'N/A')
            else:
                target_product_id = item.get('product_id') or item.get('id')
                product_name = item.get('name', 'Product')
                product_sku = item.get('sku', 'N/A')

            product = product_ops.find_by_id(product_id=target_product_id) if target_product_id else None
            final_product_id = product.id if product else None
            if not final_product_id:
                logger.warning(f"Product not found for item: {item}")
                continue

            order_ops.append_item(
                order_id=order.id, product_id=final_product_id, product_name=product_name,
                quantity=item.get('quantity', 1), price=item.get('price', 0), product_sku=product_sku,
            )

        db.session.commit()
        logger.info(f"COD order created: {transaction_id} for ₹{amount}")

        return {
            'success': True, 'payment_method': 'COD', 'transactionId': transaction_id,
            'order_number': transaction_id, 'message': 'Order placed successfully! Pay cash on delivery.',
        }
    except Exception as e:
        logger.error(f"COD order creation error: {str(e)}")
        db.session.rollback()
        return {'success': False, 'error': 'Failed to create COD order'}


def get_by_number(*, order_number):
    return order_ops.find_by_number(order_number=order_number)


def list_for_admin(*, status=None, search='', page=1, per_page=20):
    return order_ops.list_for_admin(status=status, search=search, page=page, per_page=per_page)


def process_update_status(*, order_id, status):
    order = order_ops.update_status(order_id=order_id, status=status)
    db.session.commit()
    return order
