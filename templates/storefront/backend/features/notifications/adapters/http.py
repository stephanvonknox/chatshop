"""build_notifications_blueprint(get_visible_order_numbers, admin_required) is
a factory, not a module-level self-import back to app.py -- see
features/blog/adapters/http.py's docstring for why (Flask CLI multi-import
quirk).

get_visible_order_numbers is injected rather than imported because Order
hasn't moved into its own feature yet (refactor plan feature 10) --
notifications must not reach into app.py's legacy Order model directly."""
import html
import logging
import re

from flask import Blueprint, request, jsonify

from extensions import limiter
from features.notifications.usecases import email_log as email_log_usecase
from features.notifications.adapters.model import email_log_to_dict

logger = logging.getLogger(__name__)

EMAIL_PATTERN = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'


def _build_contact_message_email(data: dict) -> dict:
    """Build (subject, html) for a contact-form submission notification."""
    name = html.escape(data.get('name') or 'N/A')
    email_addr = html.escape(data.get('email') or 'N/A')
    subject_line = html.escape(data.get('subject') or 'General Inquiry')
    message = html.escape(data.get('message') or '').replace('\n', '<br>')

    subject = f"📬 Acme Storefront - Contact Form: {subject_line}"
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
            .message-card {{
                background: #fff;
                border: 1px solid #ddd;
                border-radius: 8px;
                padding: 15px;
                margin-bottom: 15px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .detail {{
                margin: 5px 0;
            }}
            .label {{
                font-weight: bold;
                color: #555;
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
            <h1>📬 New Contact Form Message - Acme Storefront</h1>
        </div>
        <div class="message-card">
            <div class="detail"><span class="label">Name:</span> {name}</div>
            <div class="detail"><span class="label">Email:</span> {email_addr}</div>
            <div class="detail"><span class="label">Subject:</span> {subject_line}</div>
            <div class="detail"><span class="label">Message:</span><br>{message}</div>
        </div>
        <div class="footer">
            <p><strong>Acme Storefront - Contact Form</strong></p>
            <p>Reply directly to this sender at {email_addr}.</p>
        </div>
    </body>
    </html>
    """
    return {'subject': subject, 'html': html_content}


def build_notifications_blueprint(get_visible_order_numbers, admin_required) -> Blueprint:
    notifications_bp = Blueprint('notifications', __name__)

    # Previously unauthenticated -- returned order-linked email log entries
    # (recipient, order number, status) to any caller. Locked down since it's
    # admin-dashboard data with no legitimate public use case; see docs/API.md
    # "Known gaps" for the disclosure.
    @notifications_bp.route('/api/email-history', methods=['GET'])
    @admin_required
    def http_get_email_history():
        """Return logged email history, newest first -- only for confirmed orders"""
        try:
            visible_orders = get_visible_order_numbers()
            logs = email_log_usecase.list_history(limit=200)
            filtered = []
            for log in logs:
                if not log.order_number:
                    # Skip entries with no order_number (can't verify)
                    continue
                nums = [n.strip() for n in log.order_number.split(',')]
                if any(n in visible_orders for n in nums):
                    filtered.append(email_log_to_dict(log))
            return jsonify({'success': True, 'emails': filtered})
        except Exception as e:
            logger.error(f"Error fetching email history: {str(e)}")
            return jsonify({'success': False, 'emails': [], 'error': str(e), 'code': 'internal_error'}), 500

    @notifications_bp.route('/api/health/email', methods=['GET'])
    def http_get_email_health():
        """Report the health of the outbound email pipeline based on EmailLog history.

        Intended to be polled by an external uptime checker (UptimeRobot,
        healthchecks.io, etc.) so a broken SMTP credential pages a human
        instead of only ever showing up in this DB table.
        """
        try:
            # success reflects "did this status check succeed", not "is the
            # pipeline healthy" -- those are different signals. The request
            # always succeeds (200) whether or not the pipeline is healthy;
            # 'healthy' is the field that carries the actual health signal.
            snapshot = email_log_usecase.get_health_snapshot()
            return jsonify({'success': True, **snapshot})
        except Exception as e:
            logger.error(f"Error computing email health: {str(e)}")
            return jsonify({'success': False, 'healthy': False, 'error': str(e), 'code': 'internal_error'}), 500

    @notifications_bp.route('/api/contact', methods=['POST'])
    @limiter.limit("5 per minute")
    def http_submit_contact_message():
        """Handle contact form submissions by emailing the admin inbox"""
        try:
            data = request.get_json()
            if not data:
                return jsonify({'success': False, 'error': 'Request body is required',
                                 'code': 'validation'}), 400

            for field in ('name', 'email', 'message'):
                if not data.get(field):
                    return jsonify({'success': False, 'error': f'{field.capitalize()} is required',
                                     'code': 'validation'}), 400

            if not re.match(EMAIL_PATTERN, data['email']):
                return jsonify({'success': False, 'error': 'Invalid email format', 'code': 'validation'}), 400

            email = _build_contact_message_email(data)
            sent = email_log_usecase.send_and_log(email['subject'], email['html'])

            if sent:
                return jsonify({
                    'success': True,
                    'message': 'Thank you for your message! We will get back to you soon.'
                })
            return jsonify({'success': False, 'error': 'Failed to send message. Please try again later.',
                             'code': 'external_service'}), 500
        except Exception as e:
            logger.error(f"Contact form submission error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to send message. Please try again later.',
                             'code': 'internal_error'}), 500

    return notifications_bp
