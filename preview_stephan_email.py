#!/usr/bin/env python3
"""
Generate email preview showing it will be sent to stephanvonknox@gmail.com
"""

from datetime import datetime
import webbrowser
import os

def create_email_preview():
    """Create email preview with updated recipient"""
    
    orders = [
        {
            "id": "TEST-001",
            "customerName": "Rajesh Kumar",
            "customerEmail": "rajesh.kumar@example.com",
            "items": "Wildflower Honey 500g x 2, Acacia Honey 1kg x 1",
            "weightClass": "500G, 1KG",
            "total": 1299.00,
            "date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
            "address": "123 MG Road, Bangalore, Karnataka, 560001"
        },
        {
            "id": "TEST-002",
            "customerName": "Priya Sharma",
            "customerEmail": "priya.sharma@example.com",
            "items": "Forest Honey 250g x 3",
            "weightClass": "250G",
            "total": 750.00,
            "date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
            "address": "456 Park Street, Kolkata, West Bengal, 700016"
        }
    ]
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Unattended Orders Alert - Ecomom Honey</title>
        <style>
            body {{
                font-family: 'Arial', sans-serif;
                line-height: 1.6;
                color: #333;
                max-width: 800px;
                margin: 0 auto;
                padding: 20px;
                background-color: #f5f5f5;
            }}
            .container {{
                background: white;
                border-radius: 10px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                overflow: hidden;
            }}
            .header {{
                background: linear-gradient(135deg, #d4a574, #b8860b);
                color: white;
                padding: 30px;
                text-align: center;
            }}
            .header h1 {{
                margin: 0 0 10px 0;
                font-size: 28px;
            }}
            .recipient-box {{
                background: #e3f2fd;
                border: 2px solid #2196f3;
                color: #0d47a1;
                padding: 20px;
                margin: 20px;
                border-radius: 5px;
                text-align: center;
            }}
            .recipient-box strong {{
                font-size: 18px;
                display: block;
                margin-bottom: 10px;
            }}
            .recipient-email {{
                font-size: 24px;
                font-weight: bold;
                color: #1565c0;
            }}
            .alert {{
                background-color: #fff3cd;
                border: 1px solid #ffc107;
                color: #856404;
                padding: 15px;
                margin: 20px;
                border-radius: 5px;
            }}
            .stats {{
                background: #e8f5e9;
                padding: 15px;
                border-radius: 5px;
                margin: 20px;
                text-align: center;
            }}
            .stats-number {{
                font-size: 36px;
                font-weight: bold;
                color: #2d5016;
            }}
            .orders-container {{
                padding: 0 20px 20px 20px;
            }}
            .order-card {{
                background: #fff;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                padding: 20px;
                margin-bottom: 20px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .order-header {{
                font-size: 20px;
                font-weight: bold;
                color: #b8860b;
                margin-bottom: 15px;
                padding-bottom: 10px;
                border-bottom: 2px solid #d4a574;
            }}
            .order-detail {{
                margin: 8px 0;
                padding: 5px 0;
            }}
            .label {{
                font-weight: bold;
                color: #555;
                display: inline-block;
                width: 150px;
            }}
            .value {{
                color: #333;
            }}
            .total {{
                font-size: 18px;
                color: #2d5016;
                font-weight: bold;
            }}
            .footer {{
                margin-top: 30px;
                padding: 30px;
                border-top: 2px solid #d4a574;
                text-align: center;
                background-color: #fef9e7;
            }}
            .btn {{
                display: inline-block;
                background: #b8860b;
                color: white;
                padding: 12px 30px;
                text-decoration: none;
                border-radius: 5px;
                font-weight: bold;
                margin-top: 15px;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="recipient-box">
                <strong>📧 EMAIL PREVIEW - Will be sent to:</strong>
                <div class="recipient-email">stephanvonknox@gmail.com</div>
            </div>
            
            <div class="header">
                <h1>🔔 Unattended Orders Alert</h1>
                <p>Ecomom Honey - Admin Notification</p>
            </div>
            
            <div class="stats">
                <div class="stats-number">{len(orders)}</div>
                <div>Unattended Orders Requiring Attention</div>
            </div>
            
            <div class="alert">
                <strong>⚠️ Action Required!</strong><br>
                The following orders are pending and need to be processed.
            </div>
            
            <div class="orders-container">
    """
    
    for idx, order in enumerate(orders, 1):
        html_content += f"""
                <div class="order-card">
                    <div class="order-header">Order #{idx}: {order['id']}</div>
                    <div class="order-detail">
                        <span class="label">Customer:</span>
                        <span class="value">{order['customerName']}</span>
                    </div>
                    <div class="order-detail">
                        <span class="label">Email:</span>
                        <span class="value">{order['customerEmail']}</span>
                    </div>
                    <div class="order-detail">
                        <span class="label">Items:</span>
                        <span class="value">{order['items']}</span>
                    </div>
                    <div class="order-detail">
                        <span class="label">Weight Class:</span>
                        <span class="value">{order['weightClass']}</span>
                    </div>
                    <div class="order-detail">
                        <span class="label">Total Amount:</span>
                        <span class="value total">₹{order['total']:.2f}</span>
                    </div>
                    <div class="order-detail">
                        <span class="label">Order Date:</span>
                        <span class="value">{order['date']}</span>
                    </div>
                    <div class="order-detail">
                        <span class="label">Delivery Address:</span>
                        <span class="value">{order['address']}</span>
                    </div>
                </div>
        """
    
    html_content += f"""
            </div>
            
            <div class="footer">
                <p><strong>Ecomom Honey - Admin Notification System</strong></p>
                <p>This is an automated notification sent to the admin.</p>
                <a href="https://ecomom.in/transactions.html" class="btn">View Transactions Dashboard</a>
                <p style="margin-top: 20px; font-size: 14px; color: #666;">
                    <strong>Recipient:</strong> stephanvonknox@gmail.com<br>
                    <strong>Sender:</strong> noreply@ecomom.in<br>
                    <strong>Generated:</strong> {datetime.now().strftime("%B %d, %Y at %I:%M %p")}
                </p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return html_content

if __name__ == "__main__":
    print("=" * 70)
    print("  Email Preview Generator")
    print("  Recipient: stephanvonknox@gmail.com")
    print("=" * 70)
    print()
    
    html = create_email_preview()
    
    preview_file = "/tmp/email_preview_stephan.html"
    with open(preview_file, "w", encoding="utf-8") as f:
        f.write(html)
    
    print(f"✅ Email preview created: {preview_file}")
    print()
    print("Opening in browser...")
    webbrowser.open(f"file://{preview_file}")
    
    print()
    print("✅ Preview opened successfully")
    print()
    print("=" * 70)
    print("This email will be sent to: stephanvonknox@gmail.com")
    print("=" * 70)
    print()
