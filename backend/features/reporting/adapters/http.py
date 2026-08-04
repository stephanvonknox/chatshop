"""build_reporting_blueprint(admin_required) is a factory, not a module-level
self-import back to app.py -- see features/blog/adapters/http.py's docstring
for why (Flask CLI multi-import quirk). Reporting has no aggregate of its
own -- response shaping here converts domain objects returned by its
usecases into dicts via the OWNING feature's own adapters/model.py functions
(orders', catalog's), the same cross-feature adapter-to-adapter reuse pattern
features/cart/adapters/model.py already uses for catalog's product_to_dict."""
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from errors import NotFoundError
from features.reporting.usecases import reporting as reporting_usecase
from features.orders.adapters.model import order_to_dict
from features.catalog.adapters.model import product_to_dict

logger = logging.getLogger(__name__)


def _parse_date(value):
    if not value:
        return None
    value = value.replace('Z', '+00:00')
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def build_reporting_blueprint(admin_required) -> Blueprint:
    reporting_bp = Blueprint('reporting', __name__)

    @reporting_bp.route('/api/admin/stats', methods=['GET'])
    @admin_required
    def http_get_admin_stats():
        """Get admin dashboard statistics"""
        try:
            data = reporting_usecase.get_admin_stats()
            return jsonify({
                'success': True,
                'stats': data['stats'],
                'recent_orders': [order_to_dict(o) for o in data['recent_orders']],
                'low_stock_products': [product_to_dict(p) for p in data['low_stock_products']],
                'monthly_revenue': data['monthly_revenue'],
            })
        except Exception as e:
            logger.error(f"Admin stats error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch admin statistics',
                             'code': 'internal_error'}), 500

    # GET (list) and POST (create a manual/offline transaction) are two
    # unrelated concerns sharing one path/handler for historical reasons --
    # intentional, not accidental. See docs/API.md "Dual-concern endpoints".
    @reporting_bp.route('/api/transactions', methods=['GET', 'POST'])
    @admin_required
    def http_handle_transactions():
        """Handle transactions (orders) for admin dashboard"""
        if request.method == 'GET':
            try:
                start = _parse_date(request.args.get('start_date'))
                end = _parse_date(request.args.get('end_date'))
                transactions = reporting_usecase.list_transactions(start=start, end=end)
                return jsonify({'success': True, 'transactions': transactions})
            except Exception as e:
                logger.error(f"Error fetching transactions: {str(e)}")
                return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

        try:
            data = request.get_json()
            order = reporting_usecase.process_create_manual_transaction(data=data)
            return jsonify({'success': True, 'message': 'Transaction created successfully',
                             'id': order.order_number}), 201
        except Exception as e:
            logger.error(f"Error creating transaction: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    @reporting_bp.route('/api/transactions/<order_id>/attend', methods=['PUT'])
    @admin_required
    def http_mark_transaction_attended(order_id):
        """Mark a transaction as attended"""
        try:
            order = reporting_usecase.process_mark_attended(order_number=order_id)
            if not order:
                return jsonify({'success': False, 'error': 'Order not found', 'code': 'not_found'}), 404
            return jsonify({'success': True, 'message': 'Transaction marked as attended'})
        except Exception as e:
            logger.error(f"Error marking transaction as attended: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    @reporting_bp.route('/api/transactions/<order_id>/status', methods=['PUT'])
    @admin_required
    def http_update_transaction_status(order_id):
        """Update a transaction between pending and attended for the admin dashboard."""
        try:
            data = request.get_json(silent=True) or {}
            status = (data.get('status') or '').strip().lower()
            if status not in ['pending', 'attended']:
                return jsonify({'success': False, 'error': 'Invalid transaction status',
                                 'code': 'validation'}), 400

            reporting_usecase.process_update_transaction_status(order_number=order_id, status=status)
            return jsonify({'success': True, 'message': f'Transaction marked as {status}', 'status': status})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Order not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Error updating transaction status: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    @reporting_bp.route('/api/transactions/<order_id>', methods=['DELETE'])
    @admin_required
    def http_delete_transaction(order_id):
        """Delete a transaction by order ID"""
        try:
            deleted = reporting_usecase.process_delete_transaction(order_number=order_id)
            if not deleted:
                return jsonify({'success': False, 'error': 'Order not found', 'code': 'not_found'}), 404
            logger.info(f"Transaction {order_id} deleted successfully")
            return jsonify({'success': True, 'message': 'Transaction deleted successfully'})
        except Exception as e:
            logger.error(f"Error deleting transaction: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    @reporting_bp.route('/api/transactions/stats', methods=['GET'])
    @admin_required
    def http_get_transaction_stats():
        """Get transaction statistics for date range"""
        try:
            start = _parse_date(request.args.get('start_date'))
            end = _parse_date(request.args.get('end_date'))
            return jsonify({'success': True, **reporting_usecase.get_transaction_stats(start=start, end=end)})
        except Exception as e:
            logger.error(f"Error fetching transaction stats: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    @reporting_bp.route('/api/transactions/send-unattended-notification', methods=['POST'])
    @admin_required
    def http_send_unattended_notification():
        """Send email notification for unattended orders"""
        try:
            data = request.get_json() or {}
            if 'orders' not in data:
                return jsonify({'success': False, 'error': 'Orders data required', 'code': 'validation'}), 400

            orders = data.get('orders') or []
            if not isinstance(orders, list):
                return jsonify({'success': False, 'error': 'Orders must be a list', 'code': 'validation'}), 400

            if not orders:
                return jsonify({'success': True, 'message': 'No unattended orders to notify',
                                 'sent': False}), 200

            success = reporting_usecase.send_unattended_notification(orders=orders)
            if success:
                logger.info(f"Unattended orders notification sent successfully for {len(orders)} orders")
                return jsonify({
                    'success': True,
                    'message': f'Email notification sent successfully for {len(orders)} unattended orders',
                    'sent': True,
                    'count': len(orders),
                })

            return jsonify({'success': False, 'message': 'Failed to send email notification', 'sent': False,
                             'error': 'Failed to send email notification', 'code': 'external_service'}), 500
        except Exception as e:
            logger.error(f"Error sending unattended notification: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'sent': False, 'code': 'internal_error'}), 500

    @reporting_bp.route('/api/admin/customers', methods=['GET'])
    @admin_required
    def http_get_admin_customers():
        """Get customer purchase history aggregated by email"""
        try:
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 20, type=int), 100)
            search = request.args.get('search', '')

            data = reporting_usecase.list_customers(search=search, page=page, per_page=per_page)
            return jsonify({
                'success': True,
                'stats': data['stats'],
                'customers': [
                    {
                        **c,
                        'total_spent': round(c['total_spent'], 2),
                        'first_order_at': c['first_order_at'].isoformat(),
                        'last_order_at': c['last_order_at'].isoformat(),
                    }
                    for c in data['customers']
                ],
                'pagination': data['pagination'],
            })
        except Exception as e:
            logger.error(f"Admin customers error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch customers',
                             'code': 'internal_error'}), 500

    @reporting_bp.route('/api/admin/customers/detail', methods=['GET'])
    @admin_required
    def http_get_admin_customer_detail():
        """Get one customer's full purchase history by email"""
        try:
            email = request.args.get('email', '').strip()
            if not email:
                return jsonify({'success': False, 'error': 'email query parameter is required',
                                 'code': 'validation'}), 400

            data = reporting_usecase.get_customer_detail(email=email)
            if not data:
                return jsonify({'success': False, 'error': 'Customer not found', 'code': 'not_found'}), 404

            summary = data['summary']
            return jsonify({
                'success': True,
                'email': data['email'],
                'display_name': data['display_name'],
                'summary': {
                    **summary,
                    'first_order_at': summary['first_order_at'].isoformat(),
                    'last_order_at': summary['last_order_at'].isoformat(),
                },
                'completed_orders': [order_to_dict(o) for o in data['completed_orders']],
                'incomplete_orders': [order_to_dict(o) for o in data['incomplete_orders']],
                'failed_orders': [order_to_dict(o) for o in data['failed_orders']],
            })
        except Exception as e:
            logger.error(f"Admin customer detail error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch customer detail',
                             'code': 'internal_error'}), 500

    return reporting_bp
