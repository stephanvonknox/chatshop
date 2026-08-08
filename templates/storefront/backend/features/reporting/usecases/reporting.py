"""Reporting has no aggregate of its own (SS3.4/plan feature 11) -- every
function here composes cross-feature reads/writes through the owning
feature's own domains/ operations (orders, catalog, auth, notifications),
per architecture-new.md SS11. Usecases never raise a domain error except by
letting the owning feature's domain op raise it (SS9); adapters/http.py
translates those."""
from datetime import datetime, timedelta

import logging

from extensions import db
from settings import Settings
from clients.messaging.smtp_email import send_email
from features.orders.domains import order as order_ops
from features.catalog.domains import product as product_ops
from features.auth.domains import user as user_ops
from features.notifications.domains import email_log as email_log_ops
from features.reporting.domains.reporting import build_unattended_orders_email

logger = logging.getLogger(__name__)
settings = Settings.from_env()


def _derive_customer_name(order) -> str:
    'Determine a display name for an order\'s customer.'
    if order.shipping_address and isinstance(order.shipping_address, dict):
        full_name = order.shipping_address.get('name', '')
        if full_name:
            return full_name.strip()
        fname = order.shipping_address.get('first_name', '')
        lname = order.shipping_address.get('last_name', '')
        if fname or lname:
            return f"{fname} {lname}".strip()
    if order.user:
        return f"{order.user.first_name} {order.user.last_name}"
    return "Guest"


def get_admin_stats() -> dict:
    total_products = product_ops.count_active()
    total_orders = order_ops.count_all()
    total_users = user_ops.count_active()

    total_revenue = order_ops.compute_total_amount()
    recent_orders = order_ops.list_recent(limit=5)
    low_stock_products = product_ops.list_low_stock()

    monthly_revenue = []
    for i in range(12):
        month_start = datetime.utcnow().replace(day=1) - timedelta(days=30 * i)
        month_end = month_start + timedelta(days=30)
        revenue = order_ops.compute_total_amount(start=month_start, end=month_end)
        monthly_revenue.append({'month': month_start.strftime('%B %Y'), 'revenue': float(revenue)})

    return {
        'stats': {
            'total_products': total_products,
            'total_orders': total_orders,
            'total_users': total_users,
            'total_revenue': float(total_revenue),
            'avg_order_value': float(total_revenue / total_orders) if total_orders > 0 else 0,
        },
        'recent_orders': recent_orders,
        'low_stock_products': low_stock_products,
        'monthly_revenue': monthly_revenue,
    }


def list_transactions(*, start=None, end=None) -> list:
    orders = order_ops.list_visible(start=start, end=end)

    transactions = []
    for order in orders:
        customer_name = "Guest"
        if order.shipping_address and isinstance(order.shipping_address, dict):
            # Cart sends 'name'; manual entries use 'first_name'/'last_name'
            full_name = order.shipping_address.get('name', '')
            if full_name:
                customer_name = full_name.strip()
            else:
                fname = order.shipping_address.get('first_name', '')
                lname = order.shipping_address.get('last_name', '')
                if fname or lname:
                    customer_name = f"{fname} {lname}".strip()
        elif order.user:
            customer_name = f"{order.user.first_name} {order.user.last_name}"

        items_list = []
        if order.items:
            for item in order.items:
                items_list.append(f"{item.quantity}x {item.product_name}")
        items_str = ", ".join(items_list)

        t_type = 'online'
        if order.payment_method in ['Cash', 'Manual', 'POS']:
            t_type = 'manual'

        status = 'pending'
        if order.status in ['delivered', 'shipped', 'completed', 'attended']:
            status = 'attended'

        address_str = ""
        if order.shipping_address and isinstance(order.shipping_address, dict):
            sa = order.shipping_address
            addr1 = sa.get('address_line_1') or sa.get('address1') or sa.get('address') or sa.get('street') or ''
            addr2 = (
                sa.get('address_line_2') or sa.get('address2') or sa.get('apt')
                or sa.get('apartment') or sa.get('suite') or ''
            )
            city = sa.get('city') or ''
            state = sa.get('state') or ''
            postal = sa.get('postal_code') or sa.get('zip') or sa.get('pincode') or ''
            addr_parts = [addr1, addr2, city, state, postal]
            address_str = ", ".join([p for p in addr_parts if p])

        phone_str = ""
        if order.shipping_address and isinstance(order.shipping_address, dict):
            phone_str = (
                order.shipping_address.get('phone')
                or order.shipping_address.get('mobile')
                or order.shipping_address.get('phone_number')
                or ""
            )
        if not phone_str and getattr(order, 'user', None) is not None:
            phone_str = getattr(order.user, 'phone', '') or phone_str

        weight_class = "—"
        if t_type == 'manual':
            if order.items and order.items[0].product_sku:
                weight_class = order.items[0].product_sku
                if weight_class == 'MANUAL':
                    weight_class = "—"
        else:
            stored_weight = None
            if order.shipping_address and isinstance(order.shipping_address, dict):
                stored_weight = order.shipping_address.get('shipping_weight_grams')
            if stored_weight and float(stored_weight) > 0:
                w = float(stored_weight)
                weight_class = f"{w/1000:g}KG" if w >= 1000 else f"{w:g}G"
            else:
                weights = []
                if order.items:
                    for item in order.items:
                        prod = product_ops.find_by_id(product_id=item.product_id)
                        if prod and prod.weight:
                            w = prod.weight
                            weights.append(f"{w/1000:g}KG" if w >= 1000 else f"{w:g}G")
                if weights:
                    weight_class = ", ".join(set(weights))

        transactions.append({
            'id': order.order_number,
            'customerName': customer_name,
            'customerEmail': order.email,
            'phone': phone_str,
            'items': items_str,
            'weightClass': weight_class,
            'total': float(order.total_amount),
            'date': order.created_at.isoformat() + 'Z',
            'status': status,
            'type': t_type,
            'paymentMethod': order.payment_method,
            'attendedDate': (order.updated_at.isoformat() + 'Z') if status == 'attended' else None,
            'address': address_str,
        })

    return transactions


def process_create_manual_transaction(*, data: dict):
    order_date = datetime.now()  # Use local server time (IST)
    if data.get('date'):
        try:
            date_str = data.get('date')
            date_str = date_str.replace('Z', '').replace('+00:00', '')
            if 'T' not in date_str:
                current_time = datetime.now().strftime('%H:%M:%S')
                date_str = f"{date_str}T{current_time}"
            elif date_str.endswith('T00:00:00') or date_str.endswith('T00:00'):
                current_time = datetime.now().strftime('%H:%M:%S')
                date_str = date_str.split('T')[0] + f'T{current_time}'
            order_date = datetime.fromisoformat(date_str)
        except ValueError:
            pass

    order = order_ops.create_order(
        order_number=data.get('id') or order_ops.generate_order_number(),
        email=data.get('customerEmail') or 'manual@transaction.local',
        status='pending',  # Manual transactions start as pending (Unattended)
        subtotal=data.get('total', 0),
        total_amount=data.get('total', 0),
        payment_method=data.get('paymentMethod', 'Cash'),
        created_at=order_date,
        payment_reference=data.get('notes'),
        shipping_address={
            'first_name': data.get('customerName', 'Guest'),
            'last_name': '',
            'email': data.get('customerEmail'),
            'phone': data.get('phone') or '',
            'address_line_1': data.get('address', ''),
        },
    )

    if data.get('items'):
        weight_sku = data.get('weightClass') or 'MANUAL'
        order_ops.append_item(
            order_id=order.id, product_name=data.get('items'), quantity=1, price=data.get('total', 0),
            product_id=1,  # Placeholder product ID for manual transactions
            product_sku=weight_sku,
        )

    db.session.commit()
    return order


def process_mark_attended(*, order_number: str):
    order = order_ops.find_by_number(order_number=order_number)
    if not order:
        return None
    order.status = 'attended'
    order.updated_at = datetime.utcnow()
    db.session.commit()
    return order


def process_update_transaction_status(*, order_number: str, status: str):
    order = order_ops.update_status_by_number(order_number=order_number, status=status)
    db.session.commit()
    return order


def process_delete_transaction(*, order_number: str) -> bool:
    order = order_ops.find_by_number(order_number=order_number)
    if not order:
        return False
    order_ops.delete_order(order=order)
    db.session.commit()
    return True


def get_transaction_stats(*, start=None, end=None) -> dict:
    orders = order_ops.list_between(start=start, end=end)
    total_orders = len(orders)
    total_revenue = sum(float(o.total_amount) for o in orders)
    pending_orders = sum(1 for o in orders if o.status == 'pending')
    attended_orders = sum(1 for o in orders if o.status in ['delivered', 'shipped', 'completed', 'attended'])
    return {
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'pending_orders': pending_orders,
        'attended_orders': attended_orders,
    }


def send_unattended_notification(*, orders: list) -> bool:
    """Send + log inline (rather than calling notifications' usecase, which
    §11 forbids from another feature's usecase) -- mirrors
    features/notifications/usecases/email_log.py::send_and_log exactly."""
    email = build_unattended_orders_email(orders, subject=f"🔔 Acme Storefront - {len(orders)} Unattended Order(s) Alert")
    order_nums = ', '.join(str(o.get('id', o.get('order_number', ''))) for o in orders if o.get('id') or o.get('order_number'))
    order_number = order_nums or None
    to_email = settings.email_recipient

    try:
        send_email(
            email['subject'], email['html'], to_email,
            sender=settings.email_sender, smtp_server=settings.smtp_server, smtp_port=settings.smtp_port,
            smtp_username=settings.smtp_username, smtp_password=settings.smtp_password,
        )
        logger.info(f"Email sent successfully to {to_email}")
        try:
            email_log_ops.record_sent(subject=email['subject'], recipient=to_email, order_number=order_number)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return True
    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        try:
            email_log_ops.record_failed(subject=email['subject'], recipient=to_email, error_message=str(e),
                                         order_number=order_number)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return False


def list_customers(*, search: str = '', page: int = 1, per_page: int = 20) -> dict:
    search = (search or '').strip().lower()
    orders = order_ops.list_all()

    customers = {}
    for order in orders:
        key = (order.email or '').strip().lower()
        if not key:
            continue
        if search and search not in key:
            continue
        if key not in customers:
            customers[key] = {
                'email': order.email,
                'display_name': _derive_customer_name(order),
                'total_orders': 0,
                'completed_orders': 0,
                'total_spent': 0.0,
                'incomplete_count': 0,
                'failed_count': 0,
                'first_order_at': order.created_at,
                'last_order_at': order.created_at,
            }
        c = customers[key]
        c['total_orders'] += 1
        if order.status == 'payment_pending':
            c['incomplete_count'] += 1
        elif order.status == 'payment_failed':
            c['failed_count'] += 1
        else:
            c['completed_orders'] += 1
            c['total_spent'] += float(order.total_amount)
        if order.created_at < c['first_order_at']:
            c['first_order_at'] = order.created_at
        if order.created_at > c['last_order_at']:
            c['last_order_at'] = order.created_at

    result = sorted(customers.values(), key=lambda c: c['last_order_at'], reverse=True)

    total = len(result)
    start = (page - 1) * per_page
    page_items = result[start:start + per_page]

    total_orders_all = sum(c['total_orders'] for c in result)
    stats = {
        'total_customers': total,
        'total_revenue': round(sum(c['total_spent'] for c in result), 2),
        'customers_with_incomplete': sum(1 for c in result if c['incomplete_count'] > 0),
        'avg_orders_per_customer': round(total_orders_all / total, 2) if total else 0,
    }

    return {
        'stats': stats,
        'customers': page_items,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': total,
            'pages': (total + per_page - 1) // per_page if total else 0,
            'has_next': start + per_page < total,
            'has_prev': page > 1,
        },
    }


def get_customer_detail(*, email: str):
    orders = order_ops.list_all()
    orders = [o for o in orders if (o.email or '').strip().lower() == email.strip().lower()]
    orders.sort(key=lambda o: o.created_at, reverse=True)

    if not orders:
        return None

    completed_orders = [o for o in orders if o.status not in ('payment_pending', 'payment_failed')]
    incomplete_orders = [o for o in orders if o.status == 'payment_pending']
    failed_orders = [o for o in orders if o.status == 'payment_failed']
    total_spent = sum(float(o.total_amount) for o in completed_orders)

    return {
        'email': orders[0].email,
        'display_name': _derive_customer_name(orders[0]),
        'summary': {
            'total_orders': len(orders),
            'completed_count': len(completed_orders),
            'incomplete_count': len(incomplete_orders),
            'failed_count': len(failed_orders),
            'total_spent': round(total_spent, 2),
            'first_order_at': orders[-1].created_at,
            'last_order_at': orders[0].created_at,
        },
        'completed_orders': completed_orders,
        'incomplete_orders': incomplete_orders,
        'failed_orders': failed_orders,
    }
