"""No aggregate of its own (SS3.4/plan feature 11) -- this holds the one pure
computation (no DB, no cross-feature reads) that fits the domains/ 'build'
verb, per architecture-new.md SS5.1. Also used directly by not-yet-migrated
payment code in app.py (refactor plan feature 12)."""


def build_unattended_orders_email(orders: list, subject: str) -> dict:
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
            .alert {{
                background-color: #fff3cd;
                border: 1px solid #ffc107;
                color: #856404;
                padding: 15px;
                border-radius: 5px;
                margin-bottom: 20px;
            }}
            .order-card {{
                background: #fff;
                border: 1px solid #ddd;
                border-radius: 8px;
                padding: 15px;
                margin-bottom: 15px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .order-header {{
                font-size: 18px;
                font-weight: bold;
                color: #b8860b;
                margin-bottom: 10px;
            }}
            .order-detail {{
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
            <h1>🔔 Unattended Orders Alert - Acme Storefront</h1>
            <p>You have {len(orders)} unattended order(s) requiring attention</p>
        </div>

        <div class="alert">
            <strong>⚠️ Action Required:</strong> The following orders are pending and need to be processed.
        </div>

        <div class="orders-container">
    """

    for idx, order in enumerate(orders, 1):
        order_id = order.get('id', 'N/A')
        customer_name = order.get('customerName', 'N/A')
        customer_email = order.get('customerEmail', 'N/A')
        items = order.get('items', 'N/A')
        total = float(order.get('total') or 0)
        date = order.get('date', 'N/A')
        address = order.get('address', 'N/A')
        weight = order.get('weightClass', 'N/A')

        html_content += f"""
            <div class="order-card">
                <div class="order-header">Order #{idx}: {order_id}</div>
                <div class="order-detail"><span class="label">Customer:</span> {customer_name}</div>
                <div class="order-detail"><span class="label">Email:</span> {customer_email}</div>
                <div class="order-detail"><span class="label">Items:</span> {items}</div>
                <div class="order-detail"><span class="label">Weight Class:</span> {weight}</div>
                <div class="order-detail"><span class="label">Total Amount:</span> ₹{total:.2f}</div>
                <div class="order-detail"><span class="label">Order Date:</span> {date}</div>
                <div class="order-detail"><span class="label">Delivery Address:</span> {address}</div>
            </div>
        """

    html_content += """
        </div>

        <div class="footer">
            <p><strong>Acme Storefront - Admin Notification System</strong></p>
            <p>This is an automated notification. Please log in to the admin panel to process these orders.</p>
            <p style="margin-top: 10px;">
                <a href="https://acme-storefront.in/transactions.html"
                   style="background: #b8860b; color: white; padding: 10px 20px;
                          text-decoration: none; border-radius: 5px; display: inline-block;">
                    View Transactions
                </a>
            </p>
        </div>
    </body>
    </html>
    """
    return {'subject': subject, 'html': html_content}
