"""Cross-feature composition (orders' Order, catalog's Product, notifications'
domain-level email_log ops) lives here per architecture-new.md SS11. Usecases
never raise a domain error (SS9) for the flows that must always return an
HTTP-shaped response (webhook, status); network/timeout exceptions from
requests are allowed to propagate -- adapters/http.py translates those, the
same pattern the original route handlers used."""
import base64
import json
import logging
import uuid
from datetime import datetime

from extensions import db
from settings import Settings
from clients.payments import phonepe as phonepe_client
from clients.messaging.smtp_email import send_email
from features.orders.domains import order as order_ops
from features.catalog.domains import product as product_ops
from features.notifications.domains import email_log as email_log_ops
from features.reporting.domains.reporting import build_unattended_orders_email
from features.payments.domains.notification import build_confirmation_email
from features.payments.usecases import notification as notification_usecase

logger = logging.getLogger(__name__)
settings = Settings.from_env()

if settings.phonepe_env == 'sandbox':
    PHONEPE_BASE_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox'
    PHONEPE_AUTH_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token'
else:
    PHONEPE_BASE_URL = 'https://api.phonepe.com/apis/pg'
    PHONEPE_AUTH_URL = 'https://api.phonepe.com/apis/identity-manager/v1/oauth/token'


def _get_oauth_token():
    return phonepe_client.get_oauth_token(
        client_id=settings.phonepe_client_id, client_secret=settings.phonepe_client_secret,
        client_version=settings.phonepe_client_version, auth_url=PHONEPE_AUTH_URL,
    )


def _send_and_log(subject: str, html_content: str, to_email: str = None, order_number: str = None) -> bool:
    """Send + log inline (rather than calling notifications' usecase, which
    SS11 forbids from another feature's usecase) -- mirrors
    features/notifications/usecases/email_log.py::send_and_log exactly."""
    to_email = to_email or settings.email_recipient
    try:
        send_email(
            subject, html_content, to_email,
            sender=settings.email_sender, smtp_server=settings.smtp_server, smtp_port=settings.smtp_port,
            smtp_username=settings.smtp_username, smtp_password=settings.smtp_password,
        )
        logger.info(f"Email sent successfully to {to_email}")
        try:
            email_log_ops.record_sent(subject=subject, recipient=to_email, order_number=order_number)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return True
    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        try:
            email_log_ops.record_failed(subject=subject, recipient=to_email, error_message=str(e),
                                         order_number=order_number)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return False


def _send_order_confirmation_notifications(order) -> None:
    """Admin + customer emails on first confirmation -- deduped: the original
    duplicated this identically in both phonepe_webhook() and
    get_payment_status()."""
    try:
        order_dict = notification_usecase.get_unattended_dict(order)
        email = build_unattended_orders_email(
            [order_dict], subject=f"🔔 Ecomom Honey - New Order Confirmed ({order.order_number})"
        )
        sent = _send_and_log(email['subject'], email['html'], order_number=order.order_number)
        if sent:
            logger.info(f"Admin notification email sent for confirmed order {order.order_number}")
        else:
            logger.warning(f"Admin notification email failed for confirmed order {order.order_number}")
    except Exception as e:
        logger.error(f"Failed to send admin notification for order {getattr(order, 'order_number', None)}: {str(e)}")

    try:
        confirmation_dict = notification_usecase.get_confirmation_dict(order)
        confirmation_email = build_confirmation_email(confirmation_dict)
        sent = _send_and_log(confirmation_email['subject'], confirmation_email['html'],
                              to_email=order.email, order_number=order.order_number)
        if sent:
            logger.info(f"Customer confirmation email sent for order {order.order_number}")
        else:
            logger.warning(f"Customer confirmation email failed for order {order.order_number}")
    except Exception as e:
        logger.error(f"Failed to send customer confirmation for order {getattr(order, 'order_number', None)}: {str(e)}")


def _create_pending_order(data: dict, transaction_id: str, amount: float, *, payment_status: str,
                           payment_reference: str):
    order_details = data.get('order_details', {}) or {}
    shipping_info = order_details.get('shipping') if isinstance(order_details.get('shipping'), dict) else None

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
        order_number=transaction_id, email=data.get('email', 'pending@payment.local'), status='payment_pending',
        subtotal=float(order_details.get('subtotal', float(amount))), tax_amount=gst_amount,
        shipping_amount=shipping_fee, discount_amount=float(order_details.get('discount', 0) or 0),
        total_amount=float(order_details.get('total', float(amount))), payment_method='PhonePe',
        payment_status=payment_status, payment_reference=payment_reference, shipping_address=shipping_info,
    )

    items = order_details.get('items', [])
    if isinstance(items, list) and items:
        for item in items:
            product_data = item.get('product') if isinstance(item, dict) else None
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
                logger.warning(f"Product not found for item (PhonePe pending order): {item}")
                continue

            order_ops.append_item(
                order_id=order.id, product_id=final_product_id, product_name=product_name,
                quantity=item.get('quantity', 1), price=item.get('price', 0), product_sku=product_sku,
            )
    return order


def process_initiate(*, data: dict, host_url: str) -> tuple:
    """Returns (response_dict, status_code). COD is handled by the adapter
    (calling orders' usecase directly) before this is ever invoked -- SS11
    forbids a usecase calling another feature's usecase, only its domains."""
    amount = data.get('amount')
    user_id = data.get('user_id', 'guest')
    mobile = data.get('mobile', '')
    order_id = data.get('order_id')

    if not amount:
        return {'success': False, 'error': 'Amount is required', 'code': 'validation'}, 400

    transaction_id = order_id or f"MT{uuid.uuid4().hex[:16].upper()}"
    amount_paise = int(float(amount) * 100)
    base_url = host_url.rstrip('/')

    oauth_token = _get_oauth_token()

    if oauth_token:
        logger.info("Using PhonePe V2 API with OAuth")
        return _initiate_v2(data, transaction_id, amount_paise, base_url, oauth_token)

    if settings.phonepe_merchant_id and settings.phonepe_salt_key:
        logger.info("Using PhonePe V1 API with checksum")
        return _initiate_v1(data, transaction_id, amount_paise, base_url, user_id, mobile)

    logger.error("PhonePe credentials not configured (neither OAuth nor legacy)")
    return {
        'success': False,
        'error': 'Online payment temporarily unavailable. Please use Cash on Delivery.',
        'use_cod': True,
    }, 503


def _initiate_v2(data: dict, transaction_id: str, amount_paise: int, base_url: str, oauth_token: str) -> tuple:
    redirect_url = f"{base_url}/api/payment/callback?txnId={transaction_id}"

    order_details = data.get('order_details', {})
    meta_info = None
    if order_details:
        meta_info = {
            "udf1": data.get('email', ''),
            "udf2": data.get('user_id', 'guest'),
            "udf3": str(order_details.get('subtotal', '')),
            "udf4": order_details.get('promo_code', ''),
        }

    status_code, resp_data = phonepe_client.initiate_v2_payment(
        base_url=PHONEPE_BASE_URL, merchant_order_id=transaction_id, amount_paise=amount_paise,
        redirect_url=redirect_url, oauth_token=oauth_token, meta_info=meta_info,
    )

    if status_code == 200 and resp_data.get('redirectUrl'):
        redirect = resp_data.get('redirectUrl')
        phonepe_order_id = resp_data.get('orderId')
        amount = amount_paise / 100

        order = order_ops.find_by_number(order_number=transaction_id)
        if not order:
            _create_pending_order(data, transaction_id, amount, payment_status='initiated',
                                   payment_reference=phonepe_order_id or transaction_id)
        else:
            order.payment_status = 'initiated'
            order.payment_reference = phonepe_order_id or transaction_id
        db.session.commit()

        return {
            'success': True, 'redirectUrl': redirect, 'transactionId': transaction_id, 'orderId': phonepe_order_id,
        }, 200

    error_msg = resp_data.get('message', 'Payment initiation failed')
    error_code = resp_data.get('code', '')
    logger.error(f"PhonePe V2 payment failed: {error_msg} (code: {error_code})")
    return {
        'success': False, 'error': f'Payment gateway error: {error_msg}. Please try Cash on Delivery.',
        'use_cod': True, 'code': 'external_service',
    }, 503


def _initiate_v1(data: dict, transaction_id: str, amount_paise: int, base_url: str, user_id: str,
                  mobile: str) -> tuple:
    redirect_url = f"{base_url}/api/payment/callback?txnId={transaction_id}"
    callback_url = f"{base_url}/api/payment/webhook"

    resp_data = phonepe_client.initiate_v1_payment(
        base_url=PHONEPE_BASE_URL, merchant_id=settings.phonepe_merchant_id, merchant_transaction_id=transaction_id,
        merchant_user_id=user_id, amount_paise=amount_paise, redirect_url=redirect_url, callback_url=callback_url,
        mobile=mobile, salt_key=settings.phonepe_salt_key, salt_index=settings.phonepe_salt_index,
    )

    if resp_data.get('success'):
        redirect = resp_data.get('data', {}).get('instrumentResponse', {}).get('redirectInfo', {}).get('url')
        if redirect:
            amount = amount_paise / 100
            order = order_ops.find_by_number(order_number=transaction_id)
            if not order:
                _create_pending_order(data, transaction_id, amount, payment_status='initiated',
                                       payment_reference=transaction_id)
            else:
                order.payment_status = 'initiated'
                order.payment_reference = transaction_id
            db.session.commit()

            return {'success': True, 'redirectUrl': redirect, 'transactionId': transaction_id}, 200
        return {'success': False, 'error': 'No redirect URL in response', 'code': 'internal_error'}, 500

    error_msg = resp_data.get('message', 'Payment initiation failed')
    error_code = resp_data.get('code', '')
    logger.error(f"PhonePe V1 payment initiation failed: {error_msg} (code: {error_code})")

    if 'Api Mapping Not Found' in error_msg or 'not found' in error_msg.lower() or 'MERCHANT_NOT_ACTIVE' in error_code:
        return {
            'success': False,
            'error': 'Online payment is temporarily unavailable while our payment gateway completes activation. '
                      'Please use Cash on Delivery option.',
            'use_cod': True, 'activation_pending': True, 'code': 'external_service',
        }, 503
    return {
        'success': False, 'error': f'Payment gateway error: {error_msg}. Please try Cash on Delivery.',
        'use_cod': True, 'code': 'external_service',
    }, 503


def check_status_internal(transaction_id: str) -> dict:
    'Internal helper: check PhonePe payment status (V2 OAuth, fallback to V1 checksum).'
    try:
        oauth_token = _get_oauth_token()

        if oauth_token:
            try:
                resp_data = phonepe_client.check_v2_status(
                    base_url=PHONEPE_BASE_URL, merchant_order_id=transaction_id, oauth_token=oauth_token,
                )
                state = resp_data.get('state', '').upper()

                if state == 'COMPLETED':
                    return {'success': True, 'code': 'PAYMENT_SUCCESS', 'payment_status': 'PAYMENT_SUCCESS',
                            'data': resp_data}
                elif state == 'PENDING':
                    return {'success': False, 'code': 'PAYMENT_PENDING', 'payment_status': 'PAYMENT_PENDING',
                            'data': resp_data}
                elif state == 'FAILED':
                    return {'success': False, 'code': 'PAYMENT_FAILED', 'payment_status': 'PAYMENT_FAILED',
                            'data': resp_data}
                else:
                    return {'success': False, 'code': state or 'UNKNOWN', 'payment_status': state or 'UNKNOWN',
                            'message': resp_data.get('message', 'Unknown status'), 'data': resp_data}
            except Exception as e:
                logger.warning(f"V2 API status check failed, trying V1: {str(e)}")

        if not settings.phonepe_merchant_id or not settings.phonepe_salt_key:
            return {'success': False, 'error': 'Payment gateway not configured'}

        resp_data = phonepe_client.check_v1_status(
            base_url=PHONEPE_BASE_URL, merchant_id=settings.phonepe_merchant_id,
            merchant_transaction_id=transaction_id, salt_key=settings.phonepe_salt_key,
            salt_index=settings.phonepe_salt_index,
        )

        if resp_data.get('success'):
            return {'success': True, 'code': resp_data.get('code'), 'payment_status': resp_data.get('code'),
                    'data': resp_data.get('data', {})}
        return {'success': False, 'code': resp_data.get('code'), 'payment_status': resp_data.get('code'),
                'message': resp_data.get('message')}

    except Exception as e:
        logger.error(f"Payment status check error: {str(e)}")
        return {'success': False, 'error': str(e)}


def process_callback(*, transaction_id: str) -> str:
    'Returns the redirect URL string for the browser.'
    if not transaction_id:
        logger.warning("Payment callback received without transaction ID")
        return 'https://ecomom.in/cart.html?status=error&message=missing_transaction'

    status_response = check_status_internal(transaction_id)
    order = order_ops.find_by_number_or_reference(order_number=transaction_id)

    if status_response.get('success') and status_response.get('payment_status') == 'PAYMENT_SUCCESS':
        if order:
            order.status = 'confirmed'
            order.payment_status = 'paid'
            order.updated_at = datetime.utcnow()
            db.session.commit()
        return f'https://ecomom.in/order-confirmation.html?order={transaction_id}&status=success'

    elif status_response.get('payment_status') == 'PAYMENT_PENDING':
        if order:
            order.payment_status = 'pending'
            db.session.commit()
        return f'https://ecomom.in/cart.html?status=pending&txnId={transaction_id}'

    else:
        if order:
            order.status = 'payment_failed'
            order.payment_status = 'failed'
            db.session.commit()
        error_code = status_response.get('code', 'UNKNOWN')
        return f'https://ecomom.in/cart.html?status=failed&error={error_code}'


def process_webhook(*, auth_username: str, auth_password: str, x_verify_header: str, data: dict) -> tuple:
    'Returns (response_dict, status_code).'
    response_base64 = data.get('response')

    basic_auth_ok = False
    if auth_username is not None and settings.phonepe_webhook_pass:
        if auth_username == settings.phonepe_webhook_user and auth_password == settings.phonepe_webhook_pass:
            basic_auth_ok = True
        else:
            logger.warning(f"Webhook auth failed for user: {auth_username}")
            return {'success': False, 'error': 'Unauthorized', 'code': 'unauthorized'}, 401

    checksum_ok = False
    if response_base64:
        if x_verify_header and settings.phonepe_salt_key:
            if not phonepe_client.verify_callback_checksum(
                response_base64, x_verify_header,
                salt_key=settings.phonepe_salt_key, salt_index=settings.phonepe_salt_index,
            ):
                logger.warning("Webhook checksum verification failed")
                return {'success': False, 'error': 'Invalid checksum', 'code': 'validation'}, 400
            checksum_ok = True

    if not basic_auth_ok and not checksum_ok:
        if settings.phonepe_webhook_pass or settings.phonepe_salt_key:
            logger.warning("Webhook rejected: no valid Basic Auth or X-VERIFY checksum provided")
            return {'success': False, 'error': 'Unauthorized', 'code': 'unauthorized'}, 401
        logger.warning("Webhook received with no verification configured "
                        "(PHONEPE_WEBHOOK_PASS/PHONEPE_SALT_KEY unset) - processing unverified")

    if response_base64:
        response_json = base64.b64decode(response_base64).decode('utf-8')
        response_data = json.loads(response_json)
    else:
        response_data = data

    logger.info(f"Webhook received: {response_data}")

    code = response_data.get('code', '')
    transaction_id = response_data.get('merchantTransactionId', '')
    payment_data = response_data.get('data', {})

    if not transaction_id:
        transaction_id = payment_data.get('merchantTransactionId', '')

    if not transaction_id:
        logger.warning("Webhook received without transaction ID")
        return {'success': False, 'error': 'Missing transaction ID', 'code': 'validation'}, 400

    order = order_ops.find_by_number_or_reference(order_number=transaction_id)
    if not order:
        logger.warning(f"Order not found for transaction: {transaction_id}")
        return {'success': False, 'error': 'Order not found', 'code': 'not_found'}, 404

    if code == 'PAYMENT_SUCCESS':
        was_paid = (order.payment_status == 'paid')
        order.status = 'confirmed'
        order.payment_status = 'paid'
        logger.info(f"Payment successful for order: {transaction_id}")
        if not was_paid:
            _send_order_confirmation_notifications(order)
    elif code == 'PAYMENT_PENDING':
        order.payment_status = 'pending'
        logger.info(f"Payment pending for order: {transaction_id}")
    elif code in ['PAYMENT_ERROR', 'PAYMENT_DECLINED', 'PAYMENT_CANCELLED']:
        order.status = 'payment_failed'
        order.payment_status = 'failed'
        logger.info(f"Payment failed for order: {transaction_id} - {code}")
    else:
        order.payment_status = code.lower() if code else 'unknown'
        logger.info(f"Payment status update for order: {transaction_id} - {code}")

    order.updated_at = datetime.utcnow()
    db.session.commit()
    return {'success': True}, 200


def get_status(*, transaction_id: str) -> dict:
    order = order_ops.find_by_number_or_reference(order_number=transaction_id)

    local_status = None
    if order:
        local_status = {
            'order_number': order.order_number, 'payment_status': order.payment_status,
            'order_status': order.status, 'amount': float(order.total_amount),
            'created_at': order.created_at.isoformat(),
        }

    phonepe_status = check_status_internal(transaction_id)

    if order and phonepe_status.get('success'):
        code = phonepe_status.get('code')
        if code == 'PAYMENT_SUCCESS' and order.payment_status != 'paid':
            order.status = 'confirmed'
            order.payment_status = 'paid'
            order.updated_at = datetime.utcnow()
            db.session.commit()
            local_status['payment_status'] = 'paid'
            local_status['order_status'] = 'confirmed'
            _send_order_confirmation_notifications(order)
        elif code in ['PAYMENT_ERROR', 'PAYMENT_DECLINED', 'PAYMENT_CANCELLED'] and order.payment_status not in ['paid', 'failed']:
            order.status = 'payment_failed'
            order.payment_status = 'failed'
            db.session.commit()
            local_status['payment_status'] = 'failed'
            local_status['order_status'] = 'payment_failed'

    return {'success': True, 'transaction_id': transaction_id, 'phonepe_status': phonepe_status, 'order': local_status}


def process_refund(*, order_id: int, amount) -> tuple:
    'Returns (response_dict, status_code). response_dict["order"] is a raw Order object on success.'
    order = order_ops.find_by_id(order_id=order_id)
    if not order:
        return {'success': False, 'error': 'Order not found', 'code': 'not_found'}, 404

    if order.payment_status != 'paid':
        return {'success': False, 'error': 'Only paid orders can be refunded', 'code': 'validation'}, 400

    if order.payment_method != 'PhonePe':
        return {'success': False, 'error': 'Refunds are only supported for PhonePe payments',
                'code': 'validation'}, 400

    try:
        refund_amount = float(amount) if amount is not None else float(order.total_amount)
    except (TypeError, ValueError):
        return {'success': False, 'error': 'Invalid refund amount', 'code': 'validation'}, 400

    if refund_amount <= 0 or refund_amount > float(order.total_amount):
        return {'success': False, 'error': 'Refund amount must be greater than 0 and at most the order total',
                'code': 'validation'}, 400

    oauth_token = _get_oauth_token()
    if not oauth_token:
        return {'success': False, 'error': 'Payment gateway authentication failed',
                'code': 'external_service'}, 502

    refund_id = f"RFD{uuid.uuid4().hex[:12].upper()}"
    response = phonepe_client.request_refund(
        base_url=PHONEPE_BASE_URL, refund_id=refund_id, original_order_id=order.order_number,
        amount_paise=int(round(refund_amount * 100)), oauth_token=oauth_token,
    )
    try:
        resp_data = response.json()
    except ValueError:
        resp_data = {}

    logger.info(f"PhonePe refund response for order {order.order_number}: {resp_data}")

    if response.status_code not in (200, 201):
        return {'success': False, 'error': resp_data.get('message', 'Refund request failed'),
                'details': resp_data, 'code': 'external_service'}, 502

    is_full_refund = refund_amount >= float(order.total_amount)
    order.status = 'refunded' if is_full_refund else order.status
    order.payment_status = 'refunded' if is_full_refund else 'partially_refunded'
    order.updated_at = datetime.utcnow()
    db.session.commit()

    return {
        'success': True, 'message': 'Refund initiated successfully', 'refund_id': refund_id,
        'phonepe_response': resp_data, 'order': order,
    }, 200
