"""Cross-feature composition (catalog's Product, for the weight-class
fallback) lives here, not in domains/notification.py, per
architecture-new.md SS11."""
from features.catalog.domains import product as product_ops
from features.payments.domains.notification import format_order_address


def get_unattended_dict(order) -> dict:
    'Convert an Order to the minimal dict expected by the unattended-orders email builder.'
    customer_name = "Guest"
    if order.shipping_address and isinstance(order.shipping_address, dict):
        fname = order.shipping_address.get('first_name', '')
        lname = order.shipping_address.get('last_name', '')
        if fname or lname:
            customer_name = f"{fname} {lname}".strip()
    elif getattr(order, 'user', None):
        customer_name = f"{order.user.first_name} {order.user.last_name}".strip()

    items_list = []
    if getattr(order, 'items', None):
        for item in order.items:
            try:
                items_list.append(f"{item.quantity}x {item.product_name}")
            except Exception:
                continue

    weight_class = "—"
    try:
        weights = []
        if getattr(order, 'items', None):
            for item in order.items:
                try:
                    prod = product_ops.find_by_id(product_id=item.product_id)
                    if prod and getattr(prod, 'weight', None):
                        w = prod.weight
                        weights.append(f"{w/1000:g}KG" if w >= 1000 else f"{w:g}G")
                except Exception:
                    continue
        if weights:
            weight_class = ", ".join(sorted(set(weights)))
    except Exception:
        pass

    return {
        'id': order.order_number,
        'customerName': customer_name,
        'customerEmail': order.email,
        'items': ", ".join(items_list),
        'weightClass': weight_class,
        'total': float(order.total_amount or 0),
        'date': order.created_at.isoformat() if order.created_at else '',
        'address': format_order_address(order),
    }


def get_confirmation_dict(order) -> dict:
    'Convert an Order to the dict expected by the customer confirmation email builder.'
    customer_name = "Valued Customer"
    if order.shipping_address and isinstance(order.shipping_address, dict):
        fname = order.shipping_address.get('first_name', '')
        lname = order.shipping_address.get('last_name', '')
        if fname or lname:
            customer_name = f"{fname} {lname}".strip()
    elif getattr(order, 'user', None):
        customer_name = f"{order.user.first_name} {order.user.last_name}".strip()

    items = []
    if getattr(order, 'items', None):
        for item in order.items:
            try:
                items.append({
                    'name': item.product_name,
                    'quantity': item.quantity,
                    'total': float(item.price) * item.quantity,
                })
            except Exception:
                continue

    return {
        'order_number': order.order_number,
        'customerName': customer_name,
        'customerEmail': order.email,
        'items': items,
        'total': float(order.total_amount or 0),
        'date': order.created_at.isoformat() if order.created_at else '',
        'address': format_order_address(order),
    }
