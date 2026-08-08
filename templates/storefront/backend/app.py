#!/usr/bin/env python3
"""
Acme Storefront E-commerce Backend
====================================

A comprehensive Flask backend for the Acme Storefront e-commerce website.
Supports product catalog, shopping cart, user management, blog, and order processing.
"""

from flask import Flask, request, jsonify, session, render_template_string, send_from_directory, redirect, g
from werkzeug.utils import secure_filename
import io
import uuid
import pathlib
from flask_cors import CORS
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import uuid
import os
import json
import logging
import sys  # Phase A: used by the template-boundary refusal at __main__
import hashlib
import base64
import requests
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv
import html

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from settings import Settings
settings = Settings.from_env()

# static_folder=None: Flask's default static_folder='static' auto-registers
# its own built-in /static/<path:filename> route pointing at backend/static/
# (orphaned Vite-style build output from an unrelated, earlier frontend
# attempt -- confirmed nothing in this codebase references it via
# url_for('static', ...) or any literal path). That built-in route silently
# shadows this file's own serve_static_files() below, since Flask registers
# it before any @app.route decorator runs. Disabling it is what lets our
# own /static/<path:filename> route (serving frontend/static/) actually work.
app = Flask(__name__, static_folder=None)


@app.before_request
def _start_request_with_id():
    """Stamp every request with a UUID so logs across services can be correlated.

    Honors an inbound ``X-Request-Id`` header when present (lets ops set the
    id on the way in, e.g. from nginx or a load balancer), otherwise mints
    a fresh one. The id is exposed on ``g.request_id`` for handlers and
    echoed back in the response ``X-Request-Id`` header for debugging.
    """
    g.request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex


@app.after_request
def _attach_request_id_header(response):
    """Echo the request id on the response so clients and proxies can log it."""
    rid = getattr(g, "request_id", None)
    if rid:
        response.headers["X-Request-Id"] = rid
    return response


app.config['SECRET_KEY'] = settings.secret_key
app.config['SQLALCHEMY_DATABASE_URI'] = settings.database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# Use absolute path to web-accessible uploads folder
app.config['UPLOAD_FOLDER'] = settings.upload_folder
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Initialize extensions
from extensions import db, migrate, limiter
db.init_app(app)
migrate.init_app(app, db)
CORS(app, supports_credentials=True)
limiter.init_app(app)

from errors import (
    DomainError, NotFoundError, ConflictError, ValidationError,
    AuthError, ForbiddenError, RateLimitError, ExternalServiceError,
)

_DOMAIN_ERROR_STATUS = {
    NotFoundError: 404,
    ConflictError: 409,
    ValidationError: 422,
    AuthError: 401,
    ForbiddenError: 403,
    RateLimitError: 429,
    ExternalServiceError: 502,
}


@app.errorhandler(DomainError)
def handle_domain_error(err: DomainError):
    status = _DOMAIN_ERROR_STATUS.get(type(err), 500)
    return jsonify({'success': False, 'error': err.message, 'code': err.code}), status


@app.errorhandler(429)
def handle_rate_limit_exceeded(err):
    """Flask-Limiter's default 429 is an HTML error page -- every other error
    response in this API is JSON (see docs/API.md's response envelope), so
    without this override rate-limited clients get a different content type
    than every other failure mode."""
    return jsonify({'success': False, 'error': 'Rate limit exceeded. Please try again later.',
                     'code': 'rate_limited'}), 429

# Email Configuration
EMAIL_RECIPIENT = settings.email_recipient

# =============================================================================
# DEAD CODE -- send_email_notification() through _build_order_confirmation_email()
# below (through line ~317) are reachable ONLY from the unregistered legacy
# PhonePe routes further down this file (initiate_phonepe_payment,
# phonepe_webhook, get_payment_status -- see their own "Relaxed cutover"
# comments). Both features that used to call these live (orders #10,
# payments #12) are now fully migrated; nothing outside this file's own dead
# routes calls them. Kept, not deleted, for the same relaxed-cutover reason
# as the routes themselves -- see refund_order()'s comment below for why.
# Safe to delete together with the dead routes in the same follow-up commit.
# =============================================================================


def send_email_notification(subject: str, html_content: str, to_email: str = EMAIL_RECIPIENT, order_number: str = None) -> bool:
    """DEAD (see banner above) -- superseded by
    features/notifications/usecases/email_log.py::send_and_log, which owns
    the real send+log logic. Only the dead payment routes in this file still
    call it by name."""
    return _notifications_email_usecase.send_and_log(subject, html_content, to_email, order_number=order_number)


def _format_order_address(order: 'Order') -> str:
    """Best-effort address formatting for notification emails."""
    try:
        if order.shipping_address and isinstance(order.shipping_address, dict):
            sa = order.shipping_address
            addr1 = (
                sa.get('address_line_1')
                or sa.get('address1')
                or sa.get('address')
                or sa.get('street')
                or ''
            )
            addr2 = (
                sa.get('address_line_2')
                or sa.get('address2')
                or sa.get('apt')
                or sa.get('apartment')
                or sa.get('suite')
                or ''
            )
            city = sa.get('city') or ''
            state = sa.get('state') or ''
            postal = (
                sa.get('postal_code')
                or sa.get('zip')
                or sa.get('pincode')
                or ''
            )

            addr_parts = [addr1, addr2, city, state, postal]
            return ", ".join([p for p in addr_parts if p])
    except Exception:
        pass
    return ""


def _order_to_unattended_dict(order: 'Order') -> Dict[str, Any]:
    """Convert an Order model to the minimal dict expected by unattended email builder."""
    customer_name = "Guest"
    if order.shipping_address and isinstance(order.shipping_address, dict):
        fname = order.shipping_address.get('first_name', '')
        lname = order.shipping_address.get('last_name', '')
        if fname or lname:
            customer_name = f"{fname} {lname}".strip()
    elif getattr(order, 'user', None):
        customer_name = f"{order.user.first_name} {order.user.last_name}".strip()

    items_list: List[str] = []
    if getattr(order, 'items', None):
        for item in order.items:
            try:
                items_list.append(f"{item.quantity}x {item.product_name}")
            except Exception:
                continue

    # Best-effort weight class
    weight_class = "—"
    try:
        weights: List[str] = []
        if getattr(order, 'items', None):
            for item in order.items:
                try:
                    prod = Product.query.get(item.product_id)
                    if prod and getattr(prod, 'weight', None):
                        w = prod.weight
                        if w >= 1000:
                            weights.append(f"{w/1000:g}KG")
                        else:
                            weights.append(f"{w:g}G")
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
        'address': _format_order_address(order)
    }


# build_unattended_orders_email moved to features/reporting/domains/reporting.py
# (feature 11 of the refactor plan). Re-exported here for the strangler period
# -- payment code below (not yet migrated -- refactor plan feature 12) still
# calls it by this name.
from features.reporting.domains.reporting import build_unattended_orders_email as _build_unattended_orders_email  # noqa: E402

def _order_to_confirmation_dict(order: 'Order') -> Dict[str, Any]:
    """Convert an Order model to the dict expected by the customer confirmation email builder."""
    customer_name = "Valued Customer"
    if order.shipping_address and isinstance(order.shipping_address, dict):
        fname = order.shipping_address.get('first_name', '')
        lname = order.shipping_address.get('last_name', '')
        if fname or lname:
            customer_name = f"{fname} {lname}".strip()
    elif getattr(order, 'user', None):
        customer_name = f"{order.user.first_name} {order.user.last_name}".strip()

    items: List[Dict[str, Any]] = []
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
        'address': _format_order_address(order),
    }

def _build_order_confirmation_email(order_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Build (subject, html) for a customer-facing order confirmation email."""
    order_number = order_dict.get('order_number', 'N/A')
    customer_name = html.escape(order_dict.get('customerName') or 'Valued Customer')
    total = float(order_dict.get('total') or 0)
    address = html.escape(order_dict.get('address') or '')

    subject = f"🛍️ Your Acme Storefront Order #{order_number} is Confirmed!"

    items_html = ""
    for item in order_dict.get('items', []):
        name = html.escape(str(item.get('name', '')))
        qty = item.get('quantity', 0)
        item_total = float(item.get('total', 0))
        items_html += f"""
            <tr>
                <td style="padding: 10px; border-bottom: 1px solid #eee;">{name}</td>
                <td style="padding: 10px; border-bottom: 1px solid #eee; text-align: center;">{qty}</td>
                <td style="padding: 10px; border-bottom: 1px solid #eee; text-align: right;">₹{item_total:.2f}</td>
            </tr>
        """

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{
                font-family: 'Arial', sans-serif;
                line-height: 1.6;
                color: #333;
                max-width: 800px;
                margin: 0 auto;
                padding: 20px;
            }}
            .header {{
                background: linear-gradient(135deg, #d4a574, #b8860b);
                color: white;
                padding: 20px;
                border-radius: 8px;
                margin-bottom: 20px;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin-bottom: 20px;
            }}
            th {{
                text-align: left;
                padding: 10px;
                background: #fef9e7;
                color: #8b6914;
            }}
            .total-row td {{
                padding: 10px;
                font-weight: bold;
                border-top: 2px solid #d4a574;
            }}
            .footer {{
                margin-top: 30px;
                padding-top: 20px;
                border-top: 2px solid #d4a574;
                text-align: center;
                color: #666;
            }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>🛍️ Thank You For Your Order!</h1>
            <p>Order #{order_number}</p>
        </div>
        <p>Hi {customer_name},</p>
        <p>We've received your order and it's now confirmed. Here's a summary:</p>
        <table>
            <thead>
                <tr>
                    <th>Item</th>
                    <th style="text-align: center;">Qty</th>
                    <th style="text-align: right;">Total</th>
                </tr>
            </thead>
            <tbody>
                {items_html}
                <tr class="total-row">
                    <td colspan="2">Order Total</td>
                    <td style="text-align: right;">₹{total:.2f}</td>
                </tr>
            </tbody>
        </table>
        <p><strong>Shipping Address:</strong><br>{address}</p>
        <div class="footer">
            <p><strong>Acme Storefront</strong></p>
            <p>Thank you for choosing pure, authentic goods. We'll notify you when your order ships.</p>
        </div>
    </body>
    </html>
    """
    return {'subject': subject, 'html': html_content}

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# =============================================================================
# DATABASE MODELS
# =============================================================================

# User and Address moved to features/auth/domains/model.py (feature 8 of the
# refactor plan). Re-exported here for the strangler period. _user_to_dict is
# used by remaining routes below (orders/reporting haven't migrated yet)
# since User.to_dict() no longer exists on the now-anemic row.
from features.auth.domains.model import User, Address  # noqa: E402
from features.auth.adapters.model import user_to_dict as _user_to_dict  # noqa: E402

# Category, Product, and Review moved to features/catalog/domains/model.py
# (feature 5 of the refactor plan). Re-exported here for the strangler period.
from features.catalog.domains.model import Category, Product, Review  # noqa: E402

# Cart and CartItem moved to features/cart/domains/model.py (feature 7 of the
# refactor plan). Re-exported here for the strangler period -- their SQLAlchemy
# mapper registration is needed even though no route in this file references
# them by name anymore (checkout moved to features/orders in feature 10).
from features.cart.domains.model import Cart, CartItem  # noqa: E402,F401

# Order and OrderItem moved to features/orders/domains/model.py (feature 10
# of the refactor plan). Re-exported here for the strangler period.
# _order_to_dict is used by refund_order() below (payments hasn't migrated
# yet -- refactor plan feature 12) since Order.to_dict() no longer exists on
# the now-anemic row. _orders_usecase is used by handle_cod_order() below,
# kept as a compatibility wrapper for initiate_phonepe_payment().
from features.orders.domains.model import Order, OrderItem  # noqa: E402
from features.orders.adapters.model import order_to_dict as _order_to_dict  # noqa: E402
from features.orders.usecases import order as _orders_usecase  # noqa: E402

# WishlistItem moved to features/wishlist/domains/model.py (feature 6 of the
# refactor plan). Re-exported here for the strangler period.
from features.wishlist.domains.model import WishlistItem  # noqa: E402

# BlogPost moved to features/blog/domains/model.py (feature 1 of the refactor
# plan). Re-exported here for the strangler period: guarantees SQLAlchemy
# mapper registration regardless of import order, and keeps init_sample_data()
# below (not yet migrated) working unchanged.
from features.blog.domains.model import BlogPost  # noqa: E402


# PromoCode moved to features/promotions/domains/model.py (feature 3 of the
# refactor plan). Re-exported here for the strangler period. _promo_check_validity
# / _promo_calculate_discount are used by create_order() below (not yet
# migrated) since PromoCode.is_valid()/calculate_discount() no longer exist
# on the now-anemic row.
from features.promotions.domains.model import PromoCode  # noqa: E402
from features.promotions.domains.promo_code import (  # noqa: E402
    check_promo_validity as _promo_check_validity,
    calculate_discount as _promo_calculate_discount,
)

# SiteSetting and CarouselImage moved to features/site_content/domains/model.py
# (feature 2 of the refactor plan). Re-exported here for the strangler period.
from features.site_content.domains.model import SiteSetting, CarouselImage  # noqa: E402
from features.site_content.domains.site_setting import ensure_table_exists as _ensure_site_settings_table  # noqa: E402
if not _ensure_site_settings_table(app):
    logger.warning("Could not ensure SiteSetting table exists")

# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

# EmailLog moved to features/notifications/domains/model.py (feature 9 of the
# refactor plan). Re-exported here for the strangler period.
from features.notifications.domains.model import EmailLog  # noqa: E402
from features.notifications.usecases import email_log as _notifications_email_usecase  # noqa: E402


# =============================================================================
# AUTH HELPERS
# =============================================================================

from security.auth_guard import build_auth_guards
generate_auth_token, verify_token, login_required, admin_required = build_auth_guards(app, User)

# =============================================================================
# FEATURE BLUEPRINTS
# =============================================================================

from features.blog.adapters.http import build_blog_blueprint
app.register_blueprint(build_blog_blueprint(admin_required))

from features.site_content.adapters.http import build_site_content_blueprint
app.register_blueprint(build_site_content_blueprint(admin_required))

from features.promotions.adapters.http import build_promotions_blueprint
app.register_blueprint(build_promotions_blueprint(admin_required))

from features.certification.adapters.http import build_certification_blueprint
app.register_blueprint(build_certification_blueprint(admin_required))

from features.catalog.adapters.http import build_catalog_blueprint
app.register_blueprint(build_catalog_blueprint(admin_required, login_required))

from features.wishlist.adapters.http import build_wishlist_blueprint
app.register_blueprint(build_wishlist_blueprint(login_required))

from features.cart.adapters.http import cart_bp
app.register_blueprint(cart_bp)

from features.auth.adapters.http import build_auth_blueprint
app.register_blueprint(build_auth_blueprint(generate_auth_token, verify_token, login_required))

def _get_visible_order_numbers():
    """Injected into notifications' blueprint to avoid a cross-feature usecase
    import (§11) -- notifications composes this via a callback rather than
    calling into orders' usecases directly."""
    return {o.order_number for o in Order.query.filter(
        ~Order.status.in_(['payment_pending', 'payment_failed'])
    ).all()}

from features.notifications.adapters.http import build_notifications_blueprint
app.register_blueprint(build_notifications_blueprint(_get_visible_order_numbers, admin_required))

from features.orders.adapters.http import build_orders_blueprint
app.register_blueprint(build_orders_blueprint(admin_required))

from features.reporting.adapters.http import build_reporting_blueprint
app.register_blueprint(build_reporting_blueprint(admin_required))

from features.payments.adapters.http import build_payments_blueprint
app.register_blueprint(build_payments_blueprint(admin_required))

# =============================================================================
# API ROUTES
# =============================================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'success': True,
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0.0'
    })


def _resolve_version_info():
    """Compose version metadata for ``/api/versionz``.

    Reads ``.version`` at the repo root for the deployed build version and
    probes Git (``git rev-parse --short HEAD``) for the SHA. Both fall back
    to ``"unknown"`` in environments where they're unavailable (containers
    without Git, local dev machines, etc.) so the endpoint never raises.
    """
    import subprocess
    from pathlib import Path
    repo_root = Path(__file__).resolve().parents[3]
    version_file = repo_root / ".version"
    version = version_file.read_text().strip() if version_file.exists() else "unknown"
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root), capture_output=True, text=True, timeout=1.0,
        ).stdout.strip() or "unknown"
    except Exception:
        sha = "unknown"
    return {
        "version": version,
        "sha": sha,
        "service": "storefront-backend",
    }


@app.route('/api/versionz', methods=['GET'])
def version_check():
    """Operational version probe for uptime monitors / `kubectl describe pod`.

    Returns the build version (from ``.version``), the short git SHA, and a
    service name. Read-only, never raises, and is safe to expose to
    unauthenticated monitors since it discloses no PII.
    """
    return jsonify({"success": True, **_resolve_version_info()})

# -----------------------------------------------------------------------------
# Order Routes
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Admin Routes
# -----------------------------------------------------------------------------


# Relaxed cutover (refactor plan feature 12, "live money" -- kept present but
# unregistered for one extra deploy cycle rather than deleted immediately,
# unlike every other feature): superseded by
# features/payments/adapters/http.py::http_refund_order. Delete this function
# in a follow-up commit once production traffic has round-tripped through the
# new path.
# @app.route('/api/admin/orders/<int:order_id>/refund', methods=['POST'])
# @admin_required
def refund_order(order_id):
    """Initiate a refund for a paid PhonePe order (admin only)."""
    try:
        order = Order.query.get(order_id)
        if not order:
            return jsonify({'error': 'Order not found'}), 404

        if order.payment_status != 'paid':
            return jsonify({'error': 'Only paid orders can be refunded'}), 400

        if order.payment_method != 'PhonePe':
            return jsonify({'error': 'Refunds are only supported for PhonePe payments'}), 400

        data = request.get_json(silent=True) or {}
        raw_amount = data.get('amount')
        try:
            refund_amount = float(raw_amount) if raw_amount is not None else float(order.total_amount)
        except (TypeError, ValueError):
            return jsonify({'error': 'Invalid refund amount'}), 400

        if refund_amount <= 0 or refund_amount > float(order.total_amount):
            return jsonify({'error': 'Refund amount must be greater than 0 and at most the order total'}), 400

        oauth_token = get_phonepe_oauth_token()
        if not oauth_token:
            return jsonify({'error': 'Payment gateway authentication failed'}), 502

        refund_id = f"RFD{uuid.uuid4().hex[:12].upper()}"
        payload = {
            'merchantRefundId': refund_id,
            'originalMerchantOrderId': order.order_number,
            'amount': int(round(refund_amount * 100))
        }
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'O-Bearer {oauth_token}'
        }
        url = f"{PHONEPE_BASE_URL}/payments/v2/refund"

        response = requests.post(url, json=payload, headers=headers, timeout=30)
        try:
            resp_data = response.json()
        except ValueError:
            resp_data = {}

        logger.info(f"PhonePe refund response for order {order.order_number}: {resp_data}")

        if response.status_code not in (200, 201):
            return jsonify({
                'success': False,
                'error': resp_data.get('message', 'Refund request failed'),
                'details': resp_data
            }), 502

        is_full_refund = refund_amount >= float(order.total_amount)
        order.status = 'refunded' if is_full_refund else order.status
        order.payment_status = 'refunded' if is_full_refund else 'partially_refunded'
        order.updated_at = datetime.utcnow()
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Refund initiated successfully',
            'refund_id': refund_id,
            'phonepe_response': resp_data,
            'order': _order_to_dict(order)
        })

    except requests.exceptions.Timeout:
        logger.error("PhonePe refund API timeout")
        return jsonify({'success': False, 'error': 'Payment gateway timeout'}), 504
    except requests.exceptions.RequestException as e:
        logger.error(f"PhonePe refund API error: {str(e)}")
        return jsonify({'success': False, 'error': 'Payment gateway error'}), 502
    except Exception as e:
        db.session.rollback()
        logger.error(f"Refund error: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to process refund'}), 500


# -----------------------------------------------------------------------------
# Newsletter Routes
# -----------------------------------------------------------------------------

@app.route('/api/newsletter/subscribe', methods=['POST'])
@limiter.limit("5 per minute")
def subscribe_newsletter():
    """Subscribe to newsletter"""
    try:
        data = request.get_json()
        email = data.get('email')

        if not email:
            return jsonify({'success': False, 'error': 'Email is required', 'code': 'validation'}), 400

        # Basic email validation
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return jsonify({'success': False, 'error': 'Invalid email format', 'code': 'validation'}), 400

        logger.info(f"Newsletter subscription: {email}")

        return jsonify({
            'success': True,
            'message': 'Successfully subscribed to newsletter!'
        })

    except Exception as e:
        logger.error(f"Newsletter subscription error: {str(e)}")
        return jsonify({'success': False, 'error': 'Subscription failed', 'code': 'internal_error'}), 500

# =============================================================================
# DATABASE INITIALIZATION AND SAMPLE DATA
# =============================================================================

def init_sample_data():
    """Initialize database with sample data"""
    
    # Create categories
    categories_data = [
        {
            'name': 'Wildflower Goods',
            'slug': 'wildflower-goods',
            'description': 'Pure wildflower goods from alpine meadows',
            'sort_order': 1
        },
        {
            'name': 'Single Blossom',
            'slug': 'single-blossom',
            'description': 'Goods from specific flower sources',
            'sort_order': 2
        },
        {
            'name': 'Raw Goods',
            'slug': 'raw-goods',
            'description': 'Unprocessed, pure raw goods',
            'sort_order': 3
        }
    ]
    
    categories = {}
    for cat_data in categories_data:
        category = Category.query.filter_by(slug=cat_data['slug']).first()
        if not category:
            category = Category(**cat_data)
            db.session.add(category)
            db.session.flush()
        categories[cat_data['slug']] = category
    
    # Create products
    products_data = [
        {
            'sku': 'wildflower-500g',
            'name': 'Wildflower Goods',
            'slug': 'wildflower-goods-500g',
            'description': 'Pure, raw wildflower goods harvested from high-altitude alpine meadows. This golden treasure captures the essence of mountain wildflowers in every drop.',
            'short_description': 'Pure wildflower goods from alpine meadows.',
            'price': 64.99,
            'compare_at_price': 74.99,
            'weight': 500,
            'category': categories['wildflower-goods'],
            'stock_quantity': 50,
            'is_featured': True,
            'floral_notes': ['Lavender', 'Clover', 'Dandelion', 'hill herbs'],
            'harvest_location': 'Alpine Meadows, Colorado',
            'harvest_altitude': 2500,
            'harvest_season': 'Summer',
            'certifications': ['Raw', 'Organic', 'Non-GMO'],
            'nutritional_info': {
                'calories_per_100g': 304,
                'carbohydrates': 82.4,
                'sugars': 82.1,
                'protein': 0.3,
                'fat': 0
            }
        },
        {
            'sku': 'alpine-squeeze-12oz',
            'name': 'Alpine Squeeze',
            'slug': 'alpine-squeeze-12oz',
            'description': 'Convenient squeeze bottle of our premium alpine goods. Perfect for tea, toast, and cooking.',
            'short_description': 'Convenient squeeze bottle goods.',
            'price': 24.99,
            'weight': 340,
            'volume': 355,
            'category': categories['wildflower-goods'],
            'stock_quantity': 75,
            'floral_notes': ['Mountain flowers', 'Herbs'],
            'harvest_location': 'Rocky Mountains',
            'harvest_altitude': 2000,
            'harvest_season': 'Late Summer',
            'certifications': ['Raw', 'Pure']
        },
        {
            'sku': 'clover-blossom-16oz',
            'name': 'Clover Blossom Goods',
            'slug': 'clover-blossom-goods-16oz',
            'description': 'Single-source clover blossom goods with a mild, sweet flavor profile. Perfect for everyday use.',
            'short_description': 'Mild, sweet clover goods.',
            'price': 34.99,
            'weight': 454,
            'category': categories['single-blossom'],
            'stock_quantity': 60,
            'floral_notes': ['Clover', 'Sweet grass'],
            'harvest_location': 'Prairie Meadows',
            'harvest_season': 'Spring',
            'certifications': ['Pure', 'Filtered']
        },
        {
            'sku': 'lavender-goods-8oz',
            'name': 'Lavender Goods',
            'slug': 'lavender-goods-8oz',
            'description': 'Delicate lavender goods with floral notes and calming properties. A gourmet treat.',
            'short_description': 'Delicate lavender goods.',
            'price': 42.99,
            'weight': 227,
            'category': categories['single-blossom'],
            'stock_quantity': 30,
            'is_featured': True,
            'floral_notes': ['Lavender', 'Herbs', 'Floral'],
            'harvest_location': 'Lavender Fields, Provence',
            'harvest_season': 'Mid Summer',
            'certifications': ['Raw', 'Organic', 'Artisanal']
        },
        {
            'sku': 'artisan-ceramic-dish-12oz',
            'name': 'Artisan Ceramic Dish',
            'slug': 'artisan-ceramic-dish-12oz',
            'description': 'Hand-thrown ceramic dish straight from the kiln. Includes a natural matte glaze for the complete goods experience.',
            'short_description': 'Hand-thrown ceramic dish with a natural matte glaze.',
            'price': 89.99,
            'weight': 340,
            'category': categories['raw-goods'],
            'stock_quantity': 20,
            'is_featured': True,
            'floral_notes': ['Pure goods', 'Matte glaze', 'Natural'],
            'harvest_location': 'Mountain Workshops',
            'harvest_season': 'Late Summer',
            'certifications': ['Handmade', 'Small-batch', 'Natural']
        }
    ]
    
    for prod_data in products_data:
        product = Product.query.filter_by(sku=prod_data['sku']).first()
        if not product:
            category = prod_data.pop('category')
            product = Product(**prod_data, category_id=category.id)
            db.session.add(product)
    
    # Create sample blog posts
    blog_posts_data = [
        {
            'title': 'The Art of Craftsmanship in Alpine Meadows',
            'slug': 'art-of-craftsmanship-alpine-meadows',
            'excerpt': 'Discover the ancient craft of mountain craftsmanship and how altitude affects goods quality.',
            'content': 'Craftsmanship in alpine environments presents unique challenges and rewards...',
            'author': 'Sarah Mountain',
            'tags': ['craftsmanship', 'alpine', 'craft'],
            'is_published': True,
            'published_at': datetime.utcnow() - timedelta(days=7)
        },
        {
            'title': 'Understanding Goods Crystallization',
            'slug': 'understanding-goods-crystallization',
            'excerpt': 'Why does goods crystallize and what does it mean for quality?',
            'content': 'Goods crystallization is a natural process that occurs when...',
            'author': 'Dr. Maker Expert',
            'tags': ['goods', 'science', 'education'],
            'is_published': True,
            'published_at': datetime.utcnow() - timedelta(days=14)
        },
        {
            'title': 'Seasonal Floral Notes in Mountain Goods',
            'slug': 'seasonal-floral-notes-mountain-goods',
            'excerpt': 'How different seasons create unique flavor profiles in our goods.',
            'content': 'The changing seasons in mountain meadows create a symphony of flavors...',
            'author': 'Maria Flores',
            'tags': ['flavors', 'seasons', 'tasting'],
            'is_published': True,
            'published_at': datetime.utcnow() - timedelta(days=21)
        }
    ]
    
    for post_data in blog_posts_data:
        blog_post = BlogPost.query.filter_by(slug=post_data['slug']).first()
        if not blog_post:
            blog_post = BlogPost(**post_data)
            db.session.add(blog_post)
    
    # Create sample promo codes
    promo_codes_data = [
        {
            'code': 'WELCOME10',
            'description': '10% off your first order',
            'discount_type': 'percentage',
            'discount_value': 10.0,
            'minimum_order_amount': 25.0,
            'usage_limit': 100,
            'valid_until': datetime.utcnow() + timedelta(days=30)
        },
        {
            'code': 'FREESHIP',
            'description': 'Free shipping on orders over ₹50',
            'discount_type': 'fixed',
            'discount_value': 5.99,
            'minimum_order_amount': 50.0,
            'usage_limit': 1000,
            'valid_until': datetime.utcnow() + timedelta(days=60)
        }
    ]
    
    for promo_data in promo_codes_data:
        promo = PromoCode.query.filter_by(code=promo_data['code']).first()
        if not promo:
            promo = PromoCode(**promo_data)
            db.session.add(promo)
    
    # Create a default user for reviews
    default_user = User.query.filter_by(email='customer@example.com').first()
    if not default_user:
        default_user = User(
            email='customer@example.com',
            first_name='Alpine',
            last_name='Customer',
            password_hash=generate_password_hash('password123'),
        )
        db.session.add(default_user)
    
    db.session.commit()
    logger.info("Sample data initialized successfully")

# =============================================================================
# APPLICATION INITIALIZATION
# =============================================================================

def create_tables():
    """Create database tables and sample data"""
    db.create_all()
    init_sample_data()

# =============================================================================
# STATIC FILE ROUTES - Serve frontend HTML files
# =============================================================================

@app.route('/')
def serve_root():
    """Bare root has no page of its own -- send visitors to the landing page."""
    return redirect('/landingPage.html')

@app.route('/static/<path:filename>')
def serve_static_files(filename):
    """Serve static files from frontend/static"""
    try:
        return send_from_directory('../frontend/static', filename)
    except Exception as e:
        logger.error(f"Error serving static file {filename}: {str(e)}")
        return jsonify({'error': 'File not found'}), 404

@app.route('/landingPage.html')
def serve_landing_page():
    """Serve the landing page"""
    try:
        return send_from_directory('../frontend', 'landingPage.html')
    except Exception as e:
        logger.error(f"Error serving landing page: {str(e)}")
        return jsonify({'error': 'Landing page not found'}), 404

@app.route('/aboutUs.html')
def serve_about_page():
    """Serve the about us page"""
    try:
        return send_from_directory('../frontend', 'aboutUs.html')
    except Exception as e:
        logger.error(f"Error serving about page: {str(e)}")
        return jsonify({'error': 'About page not found'}), 404

@app.route('/contactUs.html')
def serve_contact_page():
    """Serve the contact us page"""
    try:
        return send_from_directory('../frontend', 'contactUs.html')
    except Exception as e:
        logger.error(f"Error serving contact page: {str(e)}")
        return jsonify({'error': 'Contact page not found'}), 404

@app.route('/transactions.html')
def serve_transactions_page():
    """Serve the transactions page with no cache"""
    try:
        response = send_from_directory('../frontend', 'transactions.html')
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        return response
    except Exception as e:
        logger.error(f"Error serving transactions page: {str(e)}")
        return jsonify({'error': 'Transactions page not found'}), 404

@app.route('/Product_Listing_Page.html')
def serve_products_page():
    """Serve the products listing page"""
    try:
        return send_from_directory('../frontend', 'Product_Listing_Page.html')
    except Exception as e:
        logger.error(f"Error serving products page: {str(e)}")
        return jsonify({'error': 'Products page not found'}), 404

@app.route('/Product_Detail_Page.html')
def serve_product_detail_page():
    """Serve the product detail page"""
    try:
        response = send_from_directory('../frontend', 'Product_Detail_Page.html')
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        return response
    except Exception as e:
        logger.error(f"Error serving product detail page: {str(e)}")
        return jsonify({'error': 'Product detail page not found'}), 404

@app.route('/cart.html')
def serve_cart_page_new():
    """Serve the new shopping cart page"""
    try:
        return send_from_directory('../frontend', 'cart.html')
    except Exception as e:
        logger.error(f"Error serving cart page: {str(e)}")
        return jsonify({'error': 'Cart page not found'}), 404

@app.route('/cartAlt.html')
def serve_cart_page():
    """Serve the shopping cart page (legacy)"""
    try:
        return send_from_directory('../frontend', 'cartAlt.html')
    except Exception as e:
        logger.error(f"Error serving cart page: {str(e)}")
        return jsonify({'error': 'Cart page not found'}), 404

@app.route('/blogAlt.html')
def serve_blog_page():
    """Serve the blog page"""
    try:
        return send_from_directory('../frontend', 'blogAlt.html')
    except Exception as e:
        logger.error(f"Error serving blog page: {str(e)}")
        return jsonify({'error': 'Blog page not found'}), 404

@app.route('/frontend-integration.js')
def serve_frontend_js():
    """Serve the frontend integration JavaScript"""
    try:
        return send_from_directory('..', 'frontend-integration.js')
    except Exception as e:
        logger.error(f"Error serving frontend JS: {str(e)}")
        return jsonify({'error': 'Frontend JS not found'}), 404

# =============================================================================
# DEAD CODE -- PHONEPE PAYMENT GATEWAY INTEGRATION (V2 API with OAuth)
#
# Everything from here to get_payment_status() (the end of this section) is
# superseded by features/payments/{usecases/payment.py,adapters/http.py} and
# clients/payments/phonepe.py (refactor plan feature 12). The routes below
# are deliberately left present-but-unregistered (their @app.route decorators
# are commented out) rather than deleted immediately, as a rollback reference
# for one deploy cycle -- see each route's own "Relaxed cutover" comment.
# Delete this whole section in a follow-up commit once production traffic has
# round-tripped through the new path.
#
# Exception: the PHONEPE_* constants just below are NOT purely dead -- some
# older/quarantined test files (backend/tests/test_payment.py etc., see their
# own skip reasons) still do e.g. @patch('app.PHONEPE_WEBHOOK_USER', ...),
# which requires the attribute to exist on this module even though no live
# code reads it anymore. Leave them defined until those test files are
# deleted alongside this section.
# =============================================================================

# PhonePe Configuration - V2 API (OAuth-based)
PHONEPE_CLIENT_ID = settings.phonepe_client_id
PHONEPE_CLIENT_SECRET = settings.phonepe_client_secret
PHONEPE_CLIENT_VERSION = settings.phonepe_client_version

# Legacy V1 API Configuration (for backward compatibility)
PHONEPE_MERCHANT_ID = settings.phonepe_merchant_id
PHONEPE_SALT_KEY = settings.phonepe_salt_key
PHONEPE_SALT_INDEX = settings.phonepe_salt_index

# PhonePe API URLs
# V2 API (OAuth): https://api.phonepe.com/apis/pg/checkout/v2/pay
# V1 API (legacy): https://api.phonepe.com/apis/pg/pg/v1/pay
PHONEPE_ENV = settings.phonepe_env

if PHONEPE_ENV == 'sandbox':
    PHONEPE_BASE_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox'
    PHONEPE_AUTH_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token'
else:
    PHONEPE_BASE_URL = 'https://api.phonepe.com/apis/pg'
    PHONEPE_AUTH_URL = 'https://api.phonepe.com/apis/identity-manager/v1/oauth/token'

PHONEPE_WEBHOOK_USER = settings.phonepe_webhook_user
PHONEPE_WEBHOOK_PASS = settings.phonepe_webhook_pass

# OAuth token cache
_phonepe_token_cache = {
    'access_token': None,
    'expires_at': 0
}

def get_phonepe_oauth_token() -> Optional[str]:
    'Get OAuth access token for PhonePe V2 API (cached until expiry).'
    import time
    
    # Check if we have a valid cached token
    if _phonepe_token_cache['access_token'] and _phonepe_token_cache['expires_at'] > time.time():
        return _phonepe_token_cache['access_token']
    
    if not PHONEPE_CLIENT_ID or not PHONEPE_CLIENT_SECRET:
        logger.warning("PhonePe OAuth credentials not configured")
        return None
    
    try:
        response = requests.post(
            PHONEPE_AUTH_URL,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            data={
                'client_id': PHONEPE_CLIENT_ID,
                'client_version': PHONEPE_CLIENT_VERSION,
                'client_secret': PHONEPE_CLIENT_SECRET,
                'grant_type': 'client_credentials'
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            _phonepe_token_cache['access_token'] = data.get('access_token')
            # Set expiry with 5-minute buffer
            _phonepe_token_cache['expires_at'] = data.get('expires_at', time.time() + 3600) - 300
            logger.info("PhonePe OAuth token obtained successfully")
            return _phonepe_token_cache['access_token']
        else:
            logger.error(f"Failed to get PhonePe OAuth token: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        logger.error(f"Error getting PhonePe OAuth token: {str(e)}")
        return None

def generate_phonepe_checksum(payload_base64: str, endpoint: str) -> str:
    'Generate X-VERIFY checksum for PhonePe V1 API calls.'
    verification_str = payload_base64 + endpoint + PHONEPE_SALT_KEY
    checksum = hashlib.sha256(verification_str.encode('utf-8')).hexdigest()
    return f"{checksum}###{PHONEPE_SALT_INDEX}"

def verify_phonepe_callback(response_base64: str, x_verify: str) -> bool:
    'Verify callback/webhook checksum from PhonePe.'
    if not PHONEPE_SALT_KEY:
        logger.warning("PHONEPE_SALT_KEY not configured, skipping verification")
        return True
    verification_str = response_base64 + PHONEPE_SALT_KEY
    expected_checksum = hashlib.sha256(verification_str.encode('utf-8')).hexdigest() + "###" + PHONEPE_SALT_INDEX
    return x_verify == expected_checksum

def handle_cod_order(data: dict, amount: float, user_id: str, order_id: str = None) -> tuple:
    """Compatibility wrapper -- see features/orders/usecases/order.py::process_cod_checkout,
    which now owns the actual COD order-creation logic (feature 10 of the
    refactor plan). Kept here because initiate_phonepe_payment() below (not
    yet migrated -- refactor plan feature 12) still calls it by name."""
    result = _orders_usecase.process_cod_checkout(data=data, amount=amount, order_id=order_id)
    return jsonify(result), (200 if result.get('success') else 500)

# Relaxed cutover (refactor plan feature 12, "live money") -- superseded by
# features/payments/adapters/http.py::http_initiate_phonepe_payment. See
# refund_order()'s comment above for why this stays present-but-unregistered.
# @app.route('/api/payment/initiate', methods=['POST'])
# @limiter.limit("20 per minute")
def initiate_phonepe_payment():
    'Initiate a PhonePe payment (V2 OAuth with V1 fallback).'
    # Expects JSON: { amount: number (INR), mobile?, user_id?, order_id?, payment_method? }
    # Returns: { success, redirectUrl?, transactionId?, error?, use_cod? }
    try:
        data = request.get_json()
        amount = data.get('amount')
        user_id = data.get('user_id', 'guest')
        mobile = data.get('mobile', '')
        order_id = data.get('order_id')
        payment_method = data.get('payment_method', 'PhonePe')

        if not amount:
            return jsonify({'success': False, 'error': 'Amount is required'}), 400

        # Handle COD (Cash on Delivery) orders directly
        if payment_method == 'COD':
            return handle_cod_order(data, amount, user_id, order_id)

        # Generate unique transaction ID
        transaction_id = order_id or f"MT{uuid.uuid4().hex[:16].upper()}"
        
        # PhonePe expects amount in paise (1 INR = 100 paise)
        amount_paise = int(float(amount) * 100)
        
        # Determine redirect URL based on environment
        base_url = request.host_url.rstrip('/')

        # Try V2 API first (OAuth-based)
        oauth_token = get_phonepe_oauth_token()
        
        if oauth_token:
            logger.info("Using PhonePe V2 API with OAuth")
            return initiate_payment_v2(data, transaction_id, amount_paise, base_url, oauth_token)
        
        # Fallback to V1 API (Checksum-based)
        if PHONEPE_MERCHANT_ID and PHONEPE_SALT_KEY:
            logger.info("Using PhonePe V1 API with checksum")
            return initiate_payment_v1(data, transaction_id, amount_paise, base_url, user_id, mobile)
        
        # No valid credentials
        logger.error("PhonePe credentials not configured (neither OAuth nor legacy)")
        return jsonify({
            'success': False, 
            'error': 'Online payment temporarily unavailable. Please use Cash on Delivery.',
            'use_cod': True
        }), 503

    except requests.exceptions.Timeout:
        logger.error("PhonePe API timeout")
        return jsonify({'success': False, 'error': 'Payment gateway timeout'}), 504
    except requests.exceptions.RequestException as e:
        logger.error(f"PhonePe API error: {str(e)}")
        return jsonify({'success': False, 'error': 'Payment gateway error'}), 502
    except Exception as e:
        logger.error(f"Payment initiation error: {str(e)}")
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


def initiate_payment_v2(data: dict, transaction_id: str, amount_paise: int, base_url: str, oauth_token: str) -> tuple:
    'Initiate payment using PhonePe V2 API (OAuth-based Standard Checkout).'
    try:
        # V2 API payload format
        payload = {
            "merchantOrderId": transaction_id,
            "amount": amount_paise,
            "expireAfter": 1200,  # 20 minutes
            "paymentFlow": {
                "type": "PG_CHECKOUT",
                "message": "Payment for Acme Storefront Order",
                "merchantUrls": {
                    "redirectUrl": f"{base_url}/api/payment/callback?txnId={transaction_id}"
                }
            }
        }
        
        # Add metadata if available
        order_details = data.get('order_details', {})
        if order_details:
            payload["metaInfo"] = {
                "udf1": data.get('email', ''),
                "udf2": data.get('user_id', 'guest'),
                "udf3": str(order_details.get('subtotal', '')),
                "udf4": order_details.get('promo_code', '')
            }
        
        endpoint = "/checkout/v2/pay"
        url = f"{PHONEPE_BASE_URL}{endpoint}"
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'O-Bearer {oauth_token}'
        }
        
        logger.info(f"PhonePe V2 Request - Transaction: {transaction_id}, Amount: {amount_paise} paise, URL: {url}")
        
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        resp_data = response.json()
        
        logger.info(f"PhonePe V2 response: {resp_data}")
        
        # V2 API returns orderId and redirectUrl directly
        if response.status_code == 200 and resp_data.get('redirectUrl'):
            redirect_url = resp_data.get('redirectUrl')
            phonepe_order_id = resp_data.get('orderId')
            
            # Store transaction in database for tracking
            amount = amount_paise / 100
            order = Order.query.filter_by(order_number=transaction_id).first()
            if not order:
                order_details = data.get('order_details', {}) or {}
                shipping_info = order_details.get('shipping') if isinstance(order_details.get('shipping'), dict) else None

                # Preserve shipping_weight_grams inside shipping_address JSON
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

                order = Order(
                    order_number=transaction_id,
                    email=data.get('email', 'pending@payment.local'),
                    status='payment_pending',
                    subtotal=float(order_details.get('subtotal', float(amount))),
                    tax_amount=gst_amount,
                    shipping_amount=shipping_fee,
                    discount_amount=float(order_details.get('discount', 0) or 0),
                    total_amount=float(order_details.get('total', float(amount))),
                    payment_method='PhonePe',
                    payment_status='initiated',
                    payment_reference=phonepe_order_id or transaction_id,
                    shipping_address=shipping_info
                )
                db.session.add(order)
                db.session.flush()

                # Persist order items for invoice/print-bill (best-effort)
                items = order_details.get('items', [])
                if isinstance(items, list) and items:
                    for item in items:
                        product_data = item.get('product') if isinstance(item, dict) else None
                        if product_data:
                            target_product_id = product_data.get('id')
                            product_name = product_data.get('name', 'Product')
                            product_sku = item.get('variant_sku') or product_data.get('sku', 'N/A')
                            # variant_name is not stored in OrderItem schema; keep in product_name/sku only
                        else:
                            target_product_id = item.get('product_id') or item.get('id')
                            product_name = item.get('name', 'Product')
                            product_sku = item.get('sku', 'N/A')
                            # variant_name is not stored in OrderItem schema; keep in product_name/sku only

                        product = Product.query.get(target_product_id) if target_product_id else None
                        final_product_id = product.id if product else None
                        if not final_product_id:
                            logger.warning(f"Product not found for item (PhonePe pending order): {item}")
                            continue

                        order_item = OrderItem(
                            order=order,
                            product_id=final_product_id,
                            product_name=product_name,
                            quantity=item.get('quantity', 1),
                            price=item.get('price', 0),
                            product_sku=product_sku
                        )
                        db.session.add(order_item)
            else:
                order.payment_status = 'initiated'
                order.payment_reference = phonepe_order_id or transaction_id
            db.session.commit()
            
            return jsonify({
                'success': True,
                'redirectUrl': redirect_url,
                'transactionId': transaction_id,
                'orderId': phonepe_order_id
            })
        else:
            error_msg = resp_data.get('message', 'Payment initiation failed')
            error_code = resp_data.get('code', '')
            logger.error(f"PhonePe V2 payment failed: {error_msg} (code: {error_code})")
            
            return jsonify({
                'success': False, 
                'error': f'Payment gateway error: {error_msg}. Please try Cash on Delivery.',
                'use_cod': True
            }), 503
            
    except Exception as e:
        logger.error(f"PhonePe V2 initiation error: {str(e)}")
        raise


def initiate_payment_v1(data: dict, transaction_id: str, amount_paise: int, base_url: str, user_id: str, mobile: str) -> tuple:
    'Initiate payment using PhonePe V1 API (checksum-based).'
    # Log configuration for debugging
    logger.info(f"PhonePe V1 Config - Merchant ID: {PHONEPE_MERCHANT_ID}, Base URL: {PHONEPE_BASE_URL}")
    
    payload = {
        "merchantId": PHONEPE_MERCHANT_ID,
        "merchantTransactionId": transaction_id,
        "merchantUserId": str(user_id)[:36],  # Max 36 chars
        "amount": amount_paise,
        "redirectUrl": f"{base_url}/api/payment/callback?txnId={transaction_id}",
        "redirectMode": "POST",
        "callbackUrl": f"{base_url}/api/payment/webhook",
        "paymentInstrument": {
            "type": "PAY_PAGE"
        }
    }

    # Add mobile number if provided
    if mobile and len(mobile) >= 10:
        payload["mobileNumber"] = mobile[-10:]  # Last 10 digits

    # Encode payload to Base64
    payload_json = json.dumps(payload)
    base64_payload = base64.b64encode(payload_json.encode('utf-8')).decode('utf-8')

    # Calculate Checksum
    endpoint = "/pg/v1/pay"
    x_verify = generate_phonepe_checksum(base64_payload, endpoint)

    logger.info(f"PhonePe V1 Request - Transaction: {transaction_id}, Amount: {amount_paise} paise, URL: {PHONEPE_BASE_URL}{endpoint}")

    headers = {
        'Content-Type': 'application/json',
        'X-VERIFY': x_verify
    }

    # Call PhonePe API
    response = requests.post(
        f"{PHONEPE_BASE_URL}{endpoint}",
        json={'request': base64_payload},
        headers=headers,
        timeout=30
    )

    resp_data = response.json()
    logger.info(f"PhonePe V1 response: {resp_data}")

    if resp_data.get('success'):
        redirect_url = resp_data.get('data', {}).get('instrumentResponse', {}).get('redirectInfo', {}).get('url')
        if redirect_url:
            # Store transaction in database for tracking
            amount = amount_paise / 100
            order = Order.query.filter_by(order_number=transaction_id).first()
            if not order:
                # Create a pending order record
                order_details = data.get('order_details', {}) or {}
                shipping_info = order_details.get('shipping') if isinstance(order_details.get('shipping'), dict) else None

                # Preserve shipping_weight_grams inside shipping_address JSON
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

                order = Order(
                    order_number=transaction_id,
                    email=data.get('email', 'pending@payment.local'),
                    status='payment_pending',
                    subtotal=float(order_details.get('subtotal', float(amount))),
                    tax_amount=gst_amount,
                    shipping_amount=shipping_fee,
                    discount_amount=float(order_details.get('discount', 0) or 0),
                    total_amount=float(order_details.get('total', float(amount))),
                    payment_method='PhonePe',
                    payment_status='initiated',
                    payment_reference=transaction_id,
                    shipping_address=shipping_info
                )
                db.session.add(order)
                db.session.flush()

                # Persist order items for invoice/print-bill (best-effort)
                items = order_details.get('items', [])
                if isinstance(items, list) and items:
                    for item in items:
                        product_data = item.get('product') if isinstance(item, dict) else None
                        if product_data:
                            target_product_id = product_data.get('id')
                            product_name = product_data.get('name', 'Product')
                            product_sku = item.get('variant_sku') or product_data.get('sku', 'N/A')
                            # variant_name is not stored in OrderItem schema; keep in product_name/sku only
                        else:
                            target_product_id = item.get('product_id') or item.get('id')
                            product_name = item.get('name', 'Product')
                            product_sku = item.get('sku', 'N/A')
                            # variant_name is not stored in OrderItem schema; keep in product_name/sku only

                        product = Product.query.get(target_product_id) if target_product_id else None
                        final_product_id = product.id if product else None
                        if not final_product_id:
                            logger.warning(f"Product not found for item (PhonePe pending order): {item}")
                            continue

                        order_item = OrderItem(
                            order=order,
                            product_id=final_product_id,
                            product_name=product_name,
                            quantity=item.get('quantity', 1),
                            price=item.get('price', 0),
                            product_sku=product_sku
                        )
                        db.session.add(order_item)
            else:
                order.payment_status = 'initiated'
                order.payment_reference = transaction_id
            db.session.commit()

            return jsonify({
                'success': True,
                'redirectUrl': redirect_url,
                'transactionId': transaction_id
            })
        else:
            return jsonify({'success': False, 'error': 'No redirect URL in response'}), 500
    else:
        error_msg = resp_data.get('message', 'Payment initiation failed')
        error_code = resp_data.get('code', '')
        logger.error(f"PhonePe V1 payment initiation failed: {error_msg} (code: {error_code})")
        
        # Provide better error message and suggest COD
        if 'Api Mapping Not Found' in error_msg or 'not found' in error_msg.lower() or 'MERCHANT_NOT_ACTIVE' in error_code:
            return jsonify({
                'success': False, 
                'error': 'Online payment is temporarily unavailable while our payment gateway completes activation. Please use Cash on Delivery option.',
                'use_cod': True,
                'activation_pending': True
            }), 503
        else:
            return jsonify({
                'success': False, 
                'error': f'Payment gateway error: {error_msg}. Please try Cash on Delivery.',
                'use_cod': True
            }), 503


# Relaxed cutover (refactor plan feature 12, "live money") -- superseded by
# features/payments/adapters/http.py::http_phonepe_callback. See
# refund_order()'s comment above for why this stays present-but-unregistered.
# @app.route('/api/payment/callback', methods=['GET', 'POST'])
def phonepe_callback():
    'Handle redirect callback from PhonePe after payment.'
    # User is redirected here after completing/canceling payment on PhonePe.
    try:
        transaction_id = request.args.get('txnId') or request.form.get('transactionId')
        
        if not transaction_id:
            logger.warning("Payment callback received without transaction ID")
            return redirect('https://acme-storefront.in/cart.html?status=error&message=missing_transaction')

        # Check payment status from PhonePe
        status_response = check_payment_status_internal(transaction_id)
        
        order = Order.query.filter(
            db.or_(
                Order.order_number == transaction_id,
                Order.payment_reference == transaction_id
            )
        ).first()

        if status_response.get('success') and status_response.get('payment_status') == 'PAYMENT_SUCCESS':
            # Payment successful
            if order:
                order.status = 'confirmed'
                order.payment_status = 'paid'
                order.updated_at = datetime.utcnow()
                db.session.commit()
            
            return redirect(f'https://acme-storefront.in/order-confirmation.html?order={transaction_id}&status=success')
        
        elif status_response.get('payment_status') == 'PAYMENT_PENDING':
            # Payment still pending
            if order:
                order.payment_status = 'pending'
                db.session.commit()
            return redirect(f'https://acme-storefront.in/cart.html?status=pending&txnId={transaction_id}')
        
        else:
            # Payment failed or cancelled
            if order:
                order.status = 'payment_failed'
                order.payment_status = 'failed'
                db.session.commit()
            
            error_code = status_response.get('code', 'UNKNOWN')
            return redirect(f'https://acme-storefront.in/cart.html?status=failed&error={error_code}')

    except Exception as e:
        logger.error(f"Payment callback error: {str(e)}")
        db.session.rollback()
        return redirect('https://acme-storefront.in/cart.html?status=error')

# Relaxed cutover (refactor plan feature 12, "live money") -- superseded by
# features/payments/adapters/http.py::http_phonepe_webhook. See
# refund_order()'s comment above for why this stays present-but-unregistered.
# @app.route('/api/payment/webhook', methods=['POST'])
def phonepe_webhook():
    'PhonePe server-to-server payment status webhook.'
    # Receive payment status updates from PhonePe (Server-to-Server).
    # Called by PhonePe to notify about payment status changes.
    # Protected by Basic Authentication configured in PhonePe dashboard.
    try:
        # Verify Basic Authentication (primary mechanism configured in PhonePe dashboard)
        auth = request.authorization
        basic_auth_ok = False
        if auth and PHONEPE_WEBHOOK_PASS:
            if auth.username == PHONEPE_WEBHOOK_USER and auth.password == PHONEPE_WEBHOOK_PASS:
                basic_auth_ok = True
            else:
                logger.warning(f"Webhook auth failed for user: {auth.username}")
                return jsonify({'error': 'Unauthorized'}), 401

        # Parse the response
        data = request.get_json() or {}
        response_base64 = data.get('response')

        checksum_ok = False
        if response_base64:
            # Verify checksum if X-VERIFY header is present
            x_verify = request.headers.get('X-VERIFY')
            if x_verify and PHONEPE_SALT_KEY:
                if not verify_phonepe_callback(response_base64, x_verify):
                    logger.warning("Webhook checksum verification failed")
                    return jsonify({'error': 'Invalid checksum'}), 400
                checksum_ok = True

        # Reject unauthenticated webhook calls once at least one verification
        # mechanism is actually configured. If neither is configured, we can't
        # verify the caller at all, so we still process but log loudly.
        if not basic_auth_ok and not checksum_ok:
            if PHONEPE_WEBHOOK_PASS or PHONEPE_SALT_KEY:
                logger.warning("Webhook rejected: no valid Basic Auth or X-VERIFY checksum provided")
                return jsonify({'error': 'Unauthorized'}), 401
            logger.warning("Webhook received with no verification configured (PHONEPE_WEBHOOK_PASS/PHONEPE_SALT_KEY unset) - processing unverified")

        if response_base64:
            # Decode the response
            response_json = base64.b64decode(response_base64).decode('utf-8')
            response_data = json.loads(response_json)
        else:
            # Fallback to direct JSON or form data
            response_data = data if data else request.form.to_dict()

        logger.info(f"Webhook received: {response_data}")

        # Extract payment details
        code = response_data.get('code', '')
        merchant_id = response_data.get('merchantId', '')
        transaction_id = response_data.get('merchantTransactionId', '')
        payment_data = response_data.get('data', {})
        
        if not transaction_id:
            transaction_id = payment_data.get('merchantTransactionId', '')

        if not transaction_id:
            logger.warning("Webhook received without transaction ID")
            return jsonify({'error': 'Missing transaction ID'}), 400

        # Find the order
        order = Order.query.filter(
            db.or_(
                Order.order_number == transaction_id,
                Order.payment_reference == transaction_id
            )
        ).first()

        if not order:
            logger.warning(f"Order not found for transaction: {transaction_id}")
            return jsonify({'error': 'Order not found'}), 404

        # Update order based on payment status
        if code == 'PAYMENT_SUCCESS':
            was_paid = (order.payment_status == 'paid')
            order.status = 'confirmed'
            order.payment_status = 'paid'
            logger.info(f"Payment successful for order: {transaction_id}")

            # Send admin notification only once per order.
            if not was_paid:
                try:
                    order_dict = _order_to_unattended_dict(order)
                    email = _build_unattended_orders_email(
                        [order_dict],
                        subject=f"🔔 Acme Storefront - New Order Confirmed ({order.order_number})"
                    )
                    sent = send_email_notification(email['subject'], email['html'], order_number=order.order_number)
                    if sent:
                        logger.info(f"Admin notification email sent for confirmed order {order.order_number} (webhook)")
                    else:
                        logger.warning(f"Admin notification email failed for confirmed order {order.order_number} (webhook)")
                except Exception as e:
                    logger.error(f"Failed to send admin notification for order {getattr(order, 'order_number', transaction_id)} (webhook): {str(e)}")

                # Send customer order-confirmation email (separate try/except so a
                # failure here never blocks the admin notification above or vice versa).
                try:
                    confirmation_dict = _order_to_confirmation_dict(order)
                    confirmation_email = _build_order_confirmation_email(confirmation_dict)
                    sent = send_email_notification(
                        confirmation_email['subject'], confirmation_email['html'],
                        to_email=order.email, order_number=order.order_number
                    )
                    if sent:
                        logger.info(f"Customer confirmation email sent for order {order.order_number} (webhook)")
                    else:
                        logger.warning(f"Customer confirmation email failed for order {order.order_number} (webhook)")
                except Exception as e:
                    logger.error(f"Failed to send customer confirmation for order {getattr(order, 'order_number', transaction_id)} (webhook): {str(e)}")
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

        return jsonify({'success': True}), 200

    except json.JSONDecodeError as e:
        logger.error(f"Webhook JSON decode error: {str(e)}")
        return jsonify({'error': 'Invalid JSON'}), 400
    except Exception as e:
        logger.error(f"Webhook error: {str(e)}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

def check_payment_status_internal(transaction_id: str) -> dict:
    'Internal helper: check PhonePe payment status (V2 OAuth, fallback to V1 checksum).'
    try:
        # Try V2 API first (OAuth-based)
        oauth_token = get_phonepe_oauth_token()
        
        if oauth_token:
            try:
                # V2 API uses GET with merchant order ID in path
                endpoint = f"/checkout/v2/order/{transaction_id}/status"
                url = f"{PHONEPE_BASE_URL}{endpoint}"
                
                headers = {
                    'Content-Type': 'application/json',
                    'Authorization': f'O-Bearer {oauth_token}'
                }
                
                response = requests.get(url, headers=headers, timeout=30)
                resp_data = response.json()
                
                logger.info(f"PhonePe V2 status check response for {transaction_id}: {resp_data}")
                
                # V2 API returns state field
                state = resp_data.get('state', '').upper()
                
                if state == 'COMPLETED':
                    return {
                        'success': True,
                        'code': 'PAYMENT_SUCCESS',
                        'payment_status': 'PAYMENT_SUCCESS',
                        'data': resp_data
                    }
                elif state == 'PENDING':
                    return {
                        'success': False,
                        'code': 'PAYMENT_PENDING',
                        'payment_status': 'PAYMENT_PENDING',
                        'data': resp_data
                    }
                elif state == 'FAILED':
                    return {
                        'success': False,
                        'code': 'PAYMENT_FAILED',
                        'payment_status': 'PAYMENT_FAILED',
                        'data': resp_data
                    }
                else:
                    return {
                        'success': False,
                        'code': state or 'UNKNOWN',
                        'payment_status': state or 'UNKNOWN',
                        'message': resp_data.get('message', 'Unknown status'),
                        'data': resp_data
                    }
            except Exception as e:
                logger.warning(f"V2 API status check failed, trying V1: {str(e)}")
        
        # Fallback to V1 API (Checksum-based)
        if not PHONEPE_MERCHANT_ID or not PHONEPE_SALT_KEY:
            return {'success': False, 'error': 'Payment gateway not configured'}

        endpoint = f"/pg/v1/status/{PHONEPE_MERCHANT_ID}/{transaction_id}"
        
        # Generate checksum for status check
        verification_str = endpoint + PHONEPE_SALT_KEY
        checksum = hashlib.sha256(verification_str.encode('utf-8')).hexdigest()
        x_verify = f"{checksum}###{PHONEPE_SALT_INDEX}"

        headers = {
            'Content-Type': 'application/json',
            'X-VERIFY': x_verify,
            'X-MERCHANT-ID': PHONEPE_MERCHANT_ID
        }

        response = requests.get(
            f"{PHONEPE_BASE_URL}{endpoint}",
            headers=headers,
            timeout=30
        )

        resp_data = response.json()
        logger.info(f"PhonePe V1 status check response for {transaction_id}: {resp_data}")

        if resp_data.get('success'):
            return {
                'success': True,
                'code': resp_data.get('code'),
                'payment_status': resp_data.get('code'),
                'data': resp_data.get('data', {})
            }
        else:
            return {
                'success': False,
                'code': resp_data.get('code'),
                'payment_status': resp_data.get('code'),
                'message': resp_data.get('message')
            }

    except Exception as e:
        logger.error(f"Payment status check error: {str(e)}")
        return {'success': False, 'error': str(e)}

# Relaxed cutover (refactor plan feature 12, "live money") -- superseded by
# features/payments/adapters/http.py::http_get_payment_status. See
# refund_order()'s comment above for why this stays present-but-unregistered.
# @app.route('/api/payment/status/<transaction_id>', methods=['GET'])
def get_payment_status(transaction_id):
    'Check payment status for an order/transaction.'
    try:
        # First check our database
        order = Order.query.filter(
            db.or_(
                Order.order_number == transaction_id,
                Order.payment_reference == transaction_id
            )
        ).first()

        local_status = None
        if order:
            local_status = {
                'order_number': order.order_number,
                'payment_status': order.payment_status,
                'order_status': order.status,
                'amount': float(order.total_amount),
                'created_at': order.created_at.isoformat()
            }

        # Check with PhonePe for latest status
        phonepe_status = check_payment_status_internal(transaction_id)

        # Update local record if PhonePe has newer info
        if order and phonepe_status.get('success'):
            code = phonepe_status.get('code')
            if code == 'PAYMENT_SUCCESS' and order.payment_status != 'paid':
                order.status = 'confirmed'
                order.payment_status = 'paid'
                order.updated_at = datetime.utcnow()
                db.session.commit()
                local_status['payment_status'] = 'paid'
                local_status['order_status'] = 'confirmed'

                # Trigger admin email immediately on confirmation.
                try:
                    order_dict = _order_to_unattended_dict(order)
                    email = _build_unattended_orders_email(
                        [order_dict],
                        subject=f"🔔 Acme Storefront - New Order Confirmed ({order.order_number})"
                    )
                    sent = send_email_notification(email['subject'], email['html'], order_number=order.order_number)
                    if sent:
                        logger.info(f"Admin notification email sent for confirmed order {order.order_number}")
                    else:
                        logger.warning(f"Admin notification email failed for confirmed order {order.order_number}")
                except Exception as e:
                    logger.error(f"Failed to send admin notification for order {getattr(order, 'order_number', transaction_id)}: {str(e)}")

                # Send customer order-confirmation email (separate try/except so a
                # failure here never blocks the admin notification above or vice versa).
                try:
                    confirmation_dict = _order_to_confirmation_dict(order)
                    confirmation_email = _build_order_confirmation_email(confirmation_dict)
                    sent = send_email_notification(
                        confirmation_email['subject'], confirmation_email['html'],
                        to_email=order.email, order_number=order.order_number
                    )
                    if sent:
                        logger.info(f"Customer confirmation email sent for order {order.order_number}")
                    else:
                        logger.warning(f"Customer confirmation email failed for order {order.order_number}")
                except Exception as e:
                    logger.error(f"Failed to send customer confirmation for order {getattr(order, 'order_number', transaction_id)}: {str(e)}")
            elif code in ['PAYMENT_ERROR', 'PAYMENT_DECLINED', 'PAYMENT_CANCELLED'] and order.payment_status not in ['paid', 'failed']:
                order.status = 'payment_failed'
                order.payment_status = 'failed'
                db.session.commit()
                local_status['payment_status'] = 'failed'
                local_status['order_status'] = 'payment_failed'

        return jsonify({
            'success': True,
            'transaction_id': transaction_id,
            'phonepe_status': phonepe_status,
            'order': local_status
        })

    except Exception as e:
        logger.error(f"Get payment status error: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

# Serve images and other assets
@app.route('/Logo.png')
def serve_logo():
    'Serve the logo image'
    try:
        return send_from_directory('..', 'Logo.png')
    except Exception as e:
        logger.error(f"Error serving logo: {str(e)}")
        return jsonify({'error': 'Logo not found'}), 404

# Catch-all route should be LAST
@app.route('/<path:filename>')
def serve_project_files(filename):
    'Catch-all route to serve any file from the project directory'
    try:
        # Only serve safe file types
        safe_extensions = ['.html', '.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.txt', '.pdf']
        if any(filename.lower().endswith(ext) for ext in safe_extensions):
            # HTML pages live in frontend/; everything else (images, css,
            # js) stays at the project root where it always has.
            base_dir = '../frontend' if filename.lower().endswith('.html') else '..'
            try:
                response = send_from_directory(base_dir, filename)
            except Exception:
                if base_dir != '..':
                    raise
                # Some project-root-relative image references (e.g.
                # landingPage.html's carousel images) actually live under
                # assets/ or assets/corossol/, not the project root itself
                # -- fall back there before giving up.
                try:
                    response = send_from_directory('../assets', filename)
                except Exception:
                    response = send_from_directory('../assets/corossol', filename)
            # Disable caching for HTML files
            if filename.endswith('.html'):
                response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
                response.headers['Pragma'] = 'no-cache'
                response.headers['Expires'] = '0'
            return response
        else:
            return jsonify({'error': 'File type not allowed'}), 403
    except Exception as e:
        logger.error(f"Error serving file {filename}: {str(e)}")
        return jsonify({'error': 'File not found'}), 404

# =============================================================================
# APPLICATION STARTUP
# =============================================================================

def create_app() -> Flask:
    """Facade over the module-level `app` singleton, not a true multi-instance
    factory -- `app`/`db`/`migrate`/`limiter` are all created and init_app()'d
    exactly once, at module import time. Exists so run.py/wsgi.py and future
    Blueprint registration all go through one stable entry point."""
    return app


if __name__ == '__main__':
    # Phase A runtime boundary:
    #
    # templates/storefront/ is now a *template bundle* the superapp reads
    # from and clones. Running it directly (e.g. ``python app.py`` or
    # ``python run.py``) is no longer the supported way to start an app.
    # The only supported entry point is ``python -m superapp.app`` from
    # the repo root, which clones this directory per generated bundle,
    # rewrites the .env + theme, and runs that clone.
    #
    # We refuse loudly here rather than silently starting on a port --
    # a developer who tries to run this should see a clear pointer to
    # the right command instead of "storefront is up but unrelated to
    # superapp" behavior.
    sys.stderr.write(
        "\n[storefront bundle] This directory is a template, not a runnable app.\n"
        "Run the superapp instead:\n\n"
        "    python -m superapp.app\n\n"
        "See PRODUCTION_READINESS.md (\"Phase A: runtime boundary\") for the\n"
        "rationale and docs/ARCHITECTURE.md for the architecture.\n"
    )
    sys.exit(2)  # EX_USAGE: argv was wrong
