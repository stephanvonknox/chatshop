"""No aggregate of its own (payments composes into orders' Order, per
architecture-new.md SS3.4/plan feature 12) -- these are pure 'build'/'format'
computations (§5.1) with zero DB access and zero cross-feature reads. The
dict-builders that read order.items/order.user AND cross into catalog for
product weight live in usecases/ instead (SS11)."""
import html as html_lib


def format_order_address(order) -> str:
    'Best-effort address formatting for notification emails.'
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


def build_confirmation_email(order_dict: dict) -> dict:
    'Build (subject, html) for a customer-facing order confirmation email.'
    order_number = order_dict.get('order_number', 'N/A')
    customer_name = html_lib.escape(order_dict.get('customerName') or 'Valued Customer')
    total = float(order_dict.get('total') or 0)
    address = html_lib.escape(order_dict.get('address') or '')

    subject = f"🛍️ Your Acme Storefront Order #{order_number} is Confirmed!"

    items_html = ""
    for item in order_dict.get('items', []):
        name = html_lib.escape(str(item.get('name', '')))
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
