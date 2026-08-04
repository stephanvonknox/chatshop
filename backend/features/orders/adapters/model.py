def order_item_to_dict(item) -> dict:
    return {
        'id': item.id,
        'product_id': item.product_id,
        'product_name': item.product_name,
        'product_sku': item.product_sku,
        'quantity': item.quantity,
        'price': float(item.price),
        'total_price': float(item.price) * item.quantity,
    }


def order_to_dict(order) -> dict:
    return {
        'id': order.id,
        'order_number': order.order_number,
        'user_id': order.user_id,
        'email': order.email,
        'status': order.status,
        'subtotal': float(order.subtotal),
        'tax_amount': float(order.tax_amount),
        'shipping_amount': float(order.shipping_amount),
        'discount_amount': float(order.discount_amount),
        'total_amount': float(order.total_amount),
        'shipping_address': order.shipping_address,
        'billing_address': order.billing_address,
        'shipping_method': order.shipping_method,
        'tracking_number': order.tracking_number,
        'payment_method': order.payment_method,
        'payment_status': order.payment_status,
        'items': [order_item_to_dict(item) for item in order.items],
        'created_at': order.created_at.isoformat(),
        'updated_at': order.updated_at.isoformat(),
        'shipped_at': order.shipped_at.isoformat() if order.shipped_at else None,
        'delivered_at': order.delivered_at.isoformat() if order.delivered_at else None,
    }
