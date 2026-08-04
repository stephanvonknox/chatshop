import uuid
from datetime import datetime

from extensions import db
from errors import NotFoundError
from features.orders.domains.model import Order, OrderItem


def generate_order_number() -> str:
    'Computation: a unique customer-facing order number.'
    timestamp = datetime.now().strftime('%Y%m%d')
    random_part = str(uuid.uuid4())[:8].upper()
    return f"AG{timestamp}{random_part}"


def compute_shipping(subtotal: float, shipping_method: str = 'standard') -> float:
    'Computation: shipping cost for a subtotal/method.'
    shipping_rates = {
        'standard': 5.99,
        'express': 12.99,
        'overnight': 24.99,
        'free': 0.0
    }
    # Free shipping over ₹75
    if subtotal >= 75.0:
        return 0.0
    return shipping_rates.get(shipping_method, 5.99)


def compute_tax(subtotal: float, state: str = 'CA') -> float:
    'Computation: tax amount for a subtotal/state.'
    tax_rates = {
        'CA': 0.0875,  # California
        'NY': 0.08,    # New York
        'TX': 0.0625,  # Texas
        'FL': 0.06,    # Florida
    }
    rate = tax_rates.get(state, 0.08)  # Default 8%
    return subtotal * rate


def create_order(*, order_number: str, email: str, subtotal, total_amount, status: str = 'pending',
                  user_id: int = None, tax_amount=0, shipping_amount=0, discount_amount=0,
                  shipping_address=None, billing_address=None, shipping_method: str = None,
                  payment_method: str = None, payment_status: str = 'pending', payment_reference: str = None,
                  created_at=None) -> Order:
    'INSERT (new aggregate): create an order.'
    order = Order(
        order_number=order_number, user_id=user_id, email=email, status=status,
        subtotal=subtotal, tax_amount=tax_amount, shipping_amount=shipping_amount,
        discount_amount=discount_amount, total_amount=total_amount,
        shipping_address=shipping_address, billing_address=billing_address,
        shipping_method=shipping_method, payment_method=payment_method,
        payment_status=payment_status, payment_reference=payment_reference,
        **({'created_at': created_at} if created_at is not None else {}),
    )
    db.session.add(order)
    db.session.flush()
    return order


def append_item(*, order_id: int, product_id: int, quantity: int, price, product_name: str,
                 product_sku: str) -> OrderItem:
    'INSERT (child row): add an item to an order.'
    item = OrderItem(order_id=order_id, product_id=product_id, quantity=quantity, price=price,
                      product_name=product_name, product_sku=product_sku)
    db.session.add(item)
    db.session.flush()
    return item


def find_by_number(*, order_number: str):
    'SELECT (single, optional): an order by its order_number.'
    return Order.query.filter_by(order_number=order_number).first()


def find_by_id(*, order_id: int):
    'SELECT (single, optional): an order by id.'
    return Order.query.get(order_id)


def find_by_number_or_reference(*, order_number: str):
    'SELECT (single, optional): an order by order_number or payment_reference.'
    return Order.query.filter(
        db.or_(Order.order_number == order_number, Order.payment_reference == order_number)
    ).first()


def list_for_admin(*, status: str = None, search: str = '', page: int = 1, per_page: int = 20):
    'SELECT (multi, paginated): orders for the admin order list, newest first.'
    query = Order.query
    if status:
        query = query.filter(Order.status == status)
    if search:
        search_term = f"%{search}%"
        query = query.filter(db.or_(Order.order_number.ilike(search_term), Order.email.ilike(search_term)))
    query = query.order_by(Order.created_at.desc())
    return query.paginate(page=page, per_page=per_page, error_out=False)


def update_status(*, order_id: int, status: str) -> Order:
    'UPDATE: set an order\'s status.'
    order = find_by_id(order_id=order_id)
    if not order:
        raise NotFoundError(code='order_not_found', message='Order not found')
    order.status = status
    order.updated_at = datetime.utcnow()
    return order


def update_status_by_number(*, order_number: str, status: str) -> Order:
    'UPDATE: set an order\'s status, looked up by order_number.'
    order = find_by_number(order_number=order_number)
    if not order:
        raise NotFoundError(code='order_not_found', message='Order not found')
    order.status = status
    order.updated_at = datetime.utcnow()
    return order


def list_all():
    'SELECT (multi): all orders, newest first.'
    return Order.query.order_by(Order.created_at.desc()).all()


def list_visible(*, start=None, end=None):
    'SELECT (multi): orders excluding payment_pending/payment_failed, optionally date-filtered, newest first.'
    query = Order.query.filter(~Order.status.in_(['payment_pending', 'payment_failed']))
    if start:
        query = query.filter(Order.created_at >= start)
    if end:
        query = query.filter(Order.created_at <= end)
    return query.order_by(Order.created_at.desc()).all()


def list_between(*, start=None, end=None):
    'SELECT (multi): all orders, optionally date-filtered.'
    query = Order.query
    if start:
        query = query.filter(Order.created_at >= start)
    if end:
        query = query.filter(Order.created_at <= end)
    return query.all()


def list_recent(*, limit: int = 5):
    'SELECT (multi): the most recently created orders.'
    return Order.query.order_by(Order.created_at.desc()).limit(limit).all()


def count_all() -> int:
    'Computation (count): total number of orders.'
    return Order.query.count()


def compute_total_amount(*, start=None, end=None) -> float:
    'Computation (aggregate): sum of total_amount across orders, optionally date-filtered.'
    query = db.session.query(db.func.sum(Order.total_amount))
    if start:
        query = query.filter(Order.created_at >= start)
    if end:
        query = query.filter(Order.created_at < end)
    return query.scalar() or 0


def delete_order(*, order: Order) -> None:
    'DELETE: remove an order (items cascade via the relationship).'
    db.session.delete(order)
