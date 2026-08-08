"""build_orders_blueprint(admin_required) is a factory, not a module-level
self-import back to app.py -- see features/blog/adapters/http.py's docstring
for why (Flask CLI multi-import quirk)."""
import logging

from flask import Blueprint, request, jsonify, session

from extensions import limiter
from errors import NotFoundError
from features.orders.usecases import order as order_usecase
from features.orders.adapters.model import order_to_dict

logger = logging.getLogger(__name__)


def build_orders_blueprint(admin_required) -> Blueprint:
    orders_bp = Blueprint('orders', __name__)

    @orders_bp.route('/api/orders', methods=['POST'])
    def http_create_order():
        """Create new order from cart"""
        try:
            data = request.get_json()

            required_fields = ['email', 'shipping_address', 'payment_method']
            for field in required_fields:
                if field not in data:
                    return jsonify({'success': False, 'error': f'Missing required field: {field}',
                                     'code': 'validation'}), 400

            order, error = order_usecase.process_checkout(
                session_id=session.get('session_id'), email=data['email'],
                shipping_address=data['shipping_address'], payment_method=data['payment_method'],
                billing_address=data.get('billing_address'),
                shipping_method=data.get('shipping_method', 'standard'),
                promo_code=data.get('promo_code'),
            )
            if error:
                return jsonify({'success': False, 'error': error['message'],
                                 'code': error.get('code', 'validation')}), error['status']

            return jsonify({'success': True, 'message': 'Order created successfully',
                             'order': order_to_dict(order)}), 201
        except Exception as e:
            logger.error(f"Error creating order: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to create order', 'code': 'internal_error'}), 500

    # Unauthenticated by design -- guest checkout (no account) uses this to
    # show the post-purchase confirmation page, confirmed via
    # alpine-api.js's getOrder(). order_number is AG<date><8 hex uuid4
    # chars>, ~4.3B values/day, not sequential -- rate-limited instead of
    # gated behind auth to keep guest checkout working while making bulk
    # enumeration impractical. See docs/API.md "Known gaps".
    @orders_bp.route('/api/orders/<order_number>', methods=['GET'])
    @limiter.limit("20 per minute")
    def http_get_order(order_number):
        """Get order by order number"""
        try:
            order = order_usecase.get_by_number(order_number=order_number)
            if not order:
                return jsonify({'success': False, 'error': 'Order not found', 'code': 'not_found'}), 404
            return jsonify({'success': True, 'order': order_to_dict(order)})
        except Exception as e:
            logger.error(f"Error fetching order {order_number}: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch order', 'code': 'internal_error'}), 500

    # Also reachable via /api/payment/initiate with payment_method: "COD" (see
    # docs/API.md "Dual-concern endpoints") -- both exist because different
    # frontend call sites were written against different entry points.
    @orders_bp.route('/api/orders/cod', methods=['POST'])
    def http_create_cod_order():
        """Create a Cash on Delivery order directly."""
        try:
            data = request.get_json()
            amount = data.get('amount')
            if not amount:
                return jsonify({'success': False, 'error': 'Amount is required', 'code': 'validation'}), 400

            result = order_usecase.process_cod_checkout(data=data, amount=amount, order_id=data.get('order_id'))
            if not result.get('success'):
                result.setdefault('code', 'internal_error')
            return jsonify(result), (200 if result.get('success') else 500)
        except Exception as e:
            logger.error(f"COD endpoint error: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    @orders_bp.route('/api/admin/orders', methods=['GET'])
    @admin_required
    def http_get_admin_orders():
        """Get orders for admin management"""
        try:
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 20, type=int), 100)
            orders = order_usecase.list_for_admin(
                status=request.args.get('status'), search=request.args.get('search', '').strip(),
                page=page, per_page=per_page,
            )
            return jsonify({
                'success': True,
                'orders': [order_to_dict(order) for order in orders.items],
                'pagination': {
                    'page': orders.page, 'pages': orders.pages, 'per_page': orders.per_page,
                    'total': orders.total, 'has_next': orders.has_next, 'has_prev': orders.has_prev,
                }
            })
        except Exception as e:
            logger.error(f"Admin orders error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch orders', 'code': 'internal_error'}), 500

    @orders_bp.route('/api/admin/orders/<int:order_id>/status', methods=['PUT'])
    @admin_required
    def http_update_order_status(order_id):
        """Update order status"""
        try:
            data = request.get_json()
            status = data.get('status')
            if status not in ['pending', 'processing', 'shipped', 'delivered', 'cancelled']:
                return jsonify({'success': False, 'error': 'Invalid status', 'code': 'validation'}), 400

            order = order_usecase.process_update_status(order_id=order_id, status=status)
            return jsonify({
                'success': True, 'message': f'Order status updated to {status}', 'order': order_to_dict(order),
            })
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Order not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Order status update error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to update order status',
                             'code': 'internal_error'}), 500

    return orders_bp
