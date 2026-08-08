"""build_payments_blueprint(admin_required) is a factory, not a module-level
self-import back to app.py -- see features/blog/adapters/http.py's docstring
for why (Flask CLI multi-import quirk).

COD is dispatched to orders' usecase directly here (not from payments'
usecases/payment.py) since architecture-new.md SS11 forbids a usecase
calling another feature's usecase -- only adapters may do this, and only
because Flask needs a single JSON body branched by payment_method. This is
intentional, not accidental duplication with /api/orders/cod -- see
docs/API.md "Dual-concern endpoints" for the full rationale; don't add a
third entry point."""
import json
import logging

from flask import Blueprint, request, jsonify, redirect
import requests

from extensions import limiter
from features.orders.usecases import order as orders_usecase
from features.orders.adapters.model import order_to_dict
from features.payments.usecases import payment as payment_usecase

logger = logging.getLogger(__name__)


def build_payments_blueprint(admin_required) -> Blueprint:
    payments_bp = Blueprint('payments', __name__)

    @payments_bp.route('/api/payment/initiate', methods=['POST'])
    @limiter.limit("20 per minute")
    def http_initiate_phonepe_payment():
        'Initiate a PhonePe payment (V2 OAuth with V1 fallback).'
        try:
            data = request.get_json()
            amount = data.get('amount')
            payment_method = data.get('payment_method', 'PhonePe')

            if not amount:
                return jsonify({'success': False, 'error': 'Amount is required', 'code': 'validation'}), 400

            if payment_method == 'COD':
                result = orders_usecase.process_cod_checkout(
                    data=data, amount=amount, order_id=data.get('order_id'),
                )
                if not result.get('success'):
                    result.setdefault('code', 'internal_error')
                return jsonify(result), (200 if result.get('success') else 500)

            response, status = payment_usecase.process_initiate(data=data, host_url=request.host_url)
            return jsonify(response), status

        except requests.exceptions.Timeout:
            logger.error("PhonePe API timeout")
            return jsonify({'success': False, 'error': 'Payment gateway timeout', 'code': 'external_service'}), 504
        except requests.exceptions.RequestException as e:
            logger.error(f"PhonePe API error: {str(e)}")
            return jsonify({'success': False, 'error': 'Payment gateway error', 'code': 'external_service'}), 502
        except Exception as e:
            logger.error(f"Payment initiation error: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    @payments_bp.route('/api/payment/callback', methods=['GET', 'POST'])
    def http_phonepe_callback():
        'Handle redirect callback from PhonePe after payment.'
        try:
            transaction_id = request.args.get('txnId') or request.form.get('transactionId')
            url = payment_usecase.process_callback(transaction_id=transaction_id)
            return redirect(url)
        except Exception as e:
            logger.error(f"Payment callback error: {str(e)}")
            return redirect('https://acme-storefront.in/cart.html?status=error')

    @payments_bp.route('/api/payment/webhook', methods=['POST'])
    def http_phonepe_webhook():
        'PhonePe server-to-server payment status webhook.'
        try:
            auth = request.authorization
            data = request.get_json() or {}
            x_verify = request.headers.get('X-VERIFY')

            response, status = payment_usecase.process_webhook(
                auth_username=auth.username if auth else None,
                auth_password=auth.password if auth else None,
                x_verify_header=x_verify, data=data,
            )
            return jsonify(response), status
        except json.JSONDecodeError as e:
            logger.error(f"Webhook JSON decode error: {str(e)}")
            return jsonify({'success': False, 'error': 'Invalid JSON', 'code': 'validation'}), 400
        except Exception as e:
            logger.error(f"Webhook error: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    # Unauthenticated by design, same as /api/orders/<order_number> (guest
    # checkout has no session to gate on) -- reconciliation side effects on
    # a match are already idempotent (see
    # test_replayed_webhook_for_already_paid_order_does_not_resend_email),
    # so the residual risk is enumeration, not duplicate processing.
    # Rate-limited instead of authenticated for the same reason as order
    # lookup. See docs/API.md "Known gaps".
    @payments_bp.route('/api/payment/status/<transaction_id>', methods=['GET'])
    @limiter.limit("20 per minute")
    def http_get_payment_status(transaction_id):
        'Check payment status for an order/transaction.'
        try:
            return jsonify(payment_usecase.get_status(transaction_id=transaction_id))
        except Exception as e:
            logger.error(f"Get payment status error: {str(e)}")
            return jsonify({'success': False, 'error': str(e), 'code': 'internal_error'}), 500

    # Lives here rather than under orders/adapters/http.py despite the
    # /api/admin/orders/... path -- it's PhonePe-specific (checks
    # payment_method == 'PhonePe', calls the PhonePe refund API), so it
    # belongs with the rest of the gateway integration. See docs/API.md
    # "Dual-concern endpoints".
    @payments_bp.route('/api/admin/orders/<int:order_id>/refund', methods=['POST'])
    @admin_required
    def http_refund_order(order_id):
        'Initiate a refund for a paid PhonePe order (admin only).'
        try:
            data = request.get_json(silent=True) or {}
            response, status = payment_usecase.process_refund(order_id=order_id, amount=data.get('amount'))
            if response.get('success') and 'order' in response:
                response = {**response, 'order': order_to_dict(response['order'])}
            return jsonify(response), status
        except requests.exceptions.Timeout:
            logger.error("PhonePe refund API timeout")
            return jsonify({'success': False, 'error': 'Payment gateway timeout', 'code': 'external_service'}), 504
        except requests.exceptions.RequestException as e:
            logger.error(f"PhonePe refund API error: {str(e)}")
            return jsonify({'success': False, 'error': 'Payment gateway error', 'code': 'external_service'}), 502
        except Exception as e:
            logger.error(f"Refund error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to process refund', 'code': 'internal_error'}), 500

    return payments_bp
