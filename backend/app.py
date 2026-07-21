#!/usr/bin/env python3
"""
Ecomom Honey E-commerce Backend
====================================

A comprehensive Flask backend for the Ecomom Honey e-commerce website.
Supports product catalog, shopping cart, user management, blog, and order processing.
"""

from flask import Flask, request, jsonify, session, render_template_string, send_from_directory, redirect, g
from werkzeug.utils import secure_filename
import io
import uuid
import pathlib
from functools import wraps
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from itsdangerous import URLSafeTimedSerializer
from datetime import datetime, timedelta
import uuid
import os
import json
import logging
import hashlib
import base64
import requests
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv
import smtplib
import html
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)

_is_production = os.environ.get('FLASK_ENV') != 'development'
_secret_key = os.environ.get('SECRET_KEY')
if not _secret_key:
    if _is_production:
        raise RuntimeError(
            'SECRET_KEY environment variable is not set. Refusing to start with an '
            'insecure default in production (set FLASK_ENV=development to bypass locally).'
        )
    _secret_key = 'ecomom-honey-secret-key-2024'  # dev-only fallback
app.config['SECRET_KEY'] = _secret_key

app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///ecomom_honey.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# Use absolute path to web-accessible uploads folder
app.config['UPLOAD_FOLDER'] = os.path.join('/var/www/html', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Initialize extensions
db = SQLAlchemy(app)
migrate = Migrate(app, db)
CORS(app, supports_credentials=True)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri='memory://'
)

# Email Configuration
EMAIL_SENDER = os.environ.get('EMAIL_SENDER', 'noreply@ecomom.in')
EMAIL_RECIPIENT = os.environ.get('EMAIL_RECIPIENT', 'ecomomhoney@gmail.com')
SMTP_SERVER = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
SMTP_PORT = int(os.environ.get('SMTP_PORT', '587'))
SMTP_USERNAME = os.environ.get('SMTP_USERNAME', EMAIL_SENDER)
SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')

def send_email_notification(subject: str, html_content: str, to_email: str = EMAIL_RECIPIENT, order_number: str = None) -> bool:
    """
    Send email notification using SMTP
    
    Args:
        subject: Email subject
        html_content: HTML content of the email
        to_email: Recipient email address
        order_number: Optional order number(s) associated with this email
    
    Returns:
        bool: True if email was sent successfully, False otherwise
    """
    try:
        # Create message
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = EMAIL_SENDER
        msg['To'] = to_email
        
        # Add HTML content
        html_part = MIMEText(html_content, 'html')
        msg.attach(html_part)
        
        # Send email
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            if SMTP_PASSWORD:
                server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(msg)
        
        logger.info(f"Email sent successfully to {to_email}")
        # Log successful send
        try:
            log = EmailLog(subject=subject, recipient=to_email, status='sent', order_number=order_number)
            db.session.add(log)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return True
        
    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        # Log failed send
        try:
            log = EmailLog(subject=subject, recipient=to_email, status='failed', error_message=str(e), order_number=order_number)
            db.session.add(log)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return False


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


def _build_unattended_orders_email(orders: List[Dict[str, Any]], subject: str) -> Dict[str, Any]:
    """Build (subject, html) for unattended orders notification."""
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
            <h1>🔔 Unattended Orders Alert - Ecomom Honey</h1>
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
            <p><strong>Ecomom Honey - Admin Notification System</strong></p>
            <p>This is an automated notification. Please log in to the admin panel to process these orders.</p>
            <p style="margin-top: 10px;">
                <a href="https://ecomom.in/transactions.html" 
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
                    'total': float(item.total_price or 0),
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

    subject = f"🍯 Your Ecomom Honey Order #{order_number} is Confirmed!"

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
            <h1>🍯 Thank You For Your Order!</h1>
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
            <p><strong>Ecomom Honey</strong></p>
            <p>Thank you for choosing pure, authentic honey. We'll notify you when your order ships.</p>
        </div>
    </body>
    </html>
    """
    return {'subject': subject, 'html': html_content}

def _build_contact_message_email(data: Dict[str, Any]) -> Dict[str, Any]:
    """Build (subject, html) for a contact-form submission notification."""
    name = html.escape(data.get('name') or 'N/A')
    email_addr = html.escape(data.get('email') or 'N/A')
    subject_line = html.escape(data.get('subject') or 'General Inquiry')
    message = html.escape(data.get('message') or '').replace('\n', '<br>')

    subject = f"📬 Ecomom Honey - Contact Form: {subject_line}"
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
            <h1>📬 New Contact Form Message - Ecomom Honey</h1>
        </div>
        <div class="message-card">
            <div class="detail"><span class="label">Name:</span> {name}</div>
            <div class="detail"><span class="label">Email:</span> {email_addr}</div>
            <div class="detail"><span class="label">Subject:</span> {subject_line}</div>
            <div class="detail"><span class="label">Message:</span><br>{message}</div>
        </div>
        <div class="footer">
            <p><strong>Ecomom Honey - Contact Form</strong></p>
            <p>Reply directly to this sender at {email_addr}.</p>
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

class User(db.Model):
    """User model for customer accounts"""
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20))
    google_id = db.Column(db.String(255), unique=True, nullable=True, index=True)
    is_active = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    addresses = db.relationship('Address', backref='user', lazy=True, cascade='all, delete-orphan')
    orders = db.relationship('Order', backref='user', lazy=True)
    reviews = db.relationship('Review', backref='user', lazy=True)
    wishlist = db.relationship('WishlistItem', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password: str) -> None:
        """Hash and set user password"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Check if provided password matches hash"""
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> Dict[str, Any]:
        """Convert user to dictionary"""
        return {
            'id': self.id,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'phone': self.phone,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat()
        }

class Address(db.Model):
    """Address model for shipping/billing addresses"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # 'shipping' or 'billing'
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    company = db.Column(db.String(100))
    address_line_1 = db.Column(db.String(200), nullable=False)
    address_line_2 = db.Column(db.String(200))
    city = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(50), nullable=False)
    postal_code = db.Column(db.String(20), nullable=False)
    country = db.Column(db.String(50), nullable=False)
    is_default = db.Column(db.Boolean, default=False)

    def to_dict(self) -> Dict[str, Any]:
        """Convert address to dictionary"""
        return {
            'id': self.id,
            'type': self.type,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'company': self.company,
            'address_line_1': self.address_line_1,
            'address_line_2': self.address_line_2,
            'city': self.city,
            'state': self.state,
            'postal_code': self.postal_code,
            'country': self.country,
            'is_default': self.is_default
        }

class Category(db.Model):
    """Product category model"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    image_url = db.Column(db.String(255))
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    products = db.relationship('Product', backref='category', lazy=True)

    def to_dict(self) -> Dict[str, Any]:
        """Convert category to dictionary"""
        return {
            'id': self.id,
            'name': self.name,
            'slug': self.slug,
            'description': self.description,
            'image_url': self.image_url,
            'sort_order': self.sort_order,
            'is_active': self.is_active,
            'product_count': len(self.products) if self.products else 0
        }

class Product(db.Model):
    """Product model for honey products"""
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    description = db.Column(db.Text)
    short_description = db.Column(db.String(500))
    price = db.Column(db.Numeric(10, 2), nullable=False)
    compare_at_price = db.Column(db.Numeric(10, 2))
    cost = db.Column(db.Numeric(10, 2))
    weight = db.Column(db.Float)  # in grams
    volume = db.Column(db.Float)  # in ml
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'))
    image_url = db.Column(db.String(255))
    gallery_images = db.Column(db.JSON)  # Array of image URLs
    stock_quantity = db.Column(db.Integer, default=0)
    low_stock_threshold = db.Column(db.Integer, default=10)
    is_active = db.Column(db.Boolean, default=True)
    is_featured = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Product variants (NEW)
    variants = db.Column(db.JSON)  # Array of variant objects
    
    # Product detail page fields
    ingredients = db.Column(db.Text)  # Ingredients information
    shipping = db.Column(db.Text)  # Shipping information
    how_to_use_title = db.Column(db.String(255))  # How to Use section heading
    how_to_use = db.Column(db.Text)  # How to Use section content (newline-separated)
    benefits_title = db.Column(db.String(255))  # Benefits section heading
    thumbnails = db.Column(db.JSON)  # Array of thumbnail URLs
    feature_image = db.Column(db.String(255))  # Feature image URL
    youtube_url = db.Column(db.String(500))  # YouTube embed URL
    youtube_title = db.Column(db.String(255))  # YouTube video title
    youtube_description = db.Column(db.Text)  # YouTube video description
    benefits = db.Column(db.JSON)  # Array of benefit objects {title, description}
    faq = db.Column(db.JSON)  # Array of FAQ objects {question, answer}
    
    # Product attributes (JSON fields)
    floral_notes = db.Column(db.JSON)  # Array of flavor notes
    harvest_location = db.Column(db.String(200))
    harvest_altitude = db.Column(db.Integer)  # in meters



    harvest_season = db.Column(db.String(50))
    certifications = db.Column(db.JSON)  # Array of certifications
    nutritional_info = db.Column(db.JSON)  # Nutritional information
    
    # SEO fields
    meta_title = db.Column(db.String(255))
    meta_description = db.Column(db.Text)
    
    # Relationships
    reviews = db.relationship('Review', backref='product', lazy=True, cascade='all, delete-orphan')
    cart_items = db.relationship('CartItem', backref='product', lazy=True)
    order_items = db.relationship('OrderItem', backref='product', lazy=True)
    wishlist_items = db.relationship('WishlistItem', backref='product', lazy=True, cascade='all, delete-orphan')

    @property
    def average_rating(self) -> float:
        """Calculate average rating from reviews"""
        if not self.reviews:
            return 0.0
        return sum(review.rating for review in self.reviews) / len(self.reviews)

    @property
    def review_count(self) -> int:
        """Get total number of reviews"""
        return len(self.reviews) if self.reviews else 0

    @property
    def is_in_stock(self) -> bool:
        """Check if product is in stock"""
        return self.effective_stock_quantity > 0

    @property
    def is_low_stock(self) -> bool:
        """Check if product is low in stock"""
        return 0 < self.effective_stock_quantity <= self.low_stock_threshold

    @property
    def effective_stock_quantity(self) -> int:
        """Effective stock quantity for public storefront.

        If variants exist, stock should reflect the sum of variant stock.
        Otherwise, fall back to the product-level stock_quantity column.
        """
        variants_list = self._normalized_variants_list()
        if variants_list:
            total = 0
            for variant in variants_list:
                if not isinstance(variant, dict):
                    continue
                try:
                    qty = int(variant.get('stock_quantity') or 0)
                except (TypeError, ValueError):
                    qty = 0
                if qty > 0:
                    total += qty
            return int(total)

        try:
            return int(self.stock_quantity or 0)
        except (TypeError, ValueError):
            return 0

    def _normalized_variants_list(self):
        """Return variants as a list of dicts.

        Variants should be stored as JSON, but we defensively handle strings.
        """
        if not self.variants:
            return []

        if isinstance(self.variants, list):
            return self.variants

        if isinstance(self.variants, str):
            try:
                return json.loads(self.variants) or []
            except Exception:
                return []

        return []

    def to_dict(self, include_reviews: bool = False) -> Dict[str, Any]:
        """Convert product to dictionary"""
        effective_stock = self.effective_stock_quantity
        result = {
            'id': self.id,
            'sku': self.sku,
            'name': self.name,
            'slug': self.slug,
            'description': self.description,
            'short_description': self.short_description,
            'price': float(self.price),
            'compare_at_price': float(self.compare_at_price) if self.compare_at_price else None,
            'weight': self.weight,
            'volume': self.volume,
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else None,
            'category': self.category.to_dict() if self.category else None,
            'image_url': self.image_url,
            'gallery_images': self.gallery_images or [],
            'is_active': self.is_active,
            'stock_quantity': effective_stock,
            'is_in_stock': effective_stock > 0,
            'is_low_stock': 0 < effective_stock <= self.low_stock_threshold,
            'is_featured': self.is_featured,
            'floral_notes': self.floral_notes or [],
            'harvest_location': self.harvest_location,
            'harvest_altitude': self.harvest_altitude,
            'harvest_season': self.harvest_season,
            'certifications': self.certifications or [],
            'nutritional_info': self.nutritional_info or {},
            'average_rating': self.average_rating,
            'review_count': self.review_count,
            'created_at': self.created_at.isoformat(),
            
            # Product detail page fields
            'ingredients': self.ingredients,
            'shipping': self.shipping,
            'how_to_use_title': self.how_to_use_title,
            'how_to_use': self.how_to_use,
            'benefits_title': self.benefits_title,
            'thumbnails': self.thumbnails or [],
            'feature_image': self.feature_image,
            'youtube_url': self.youtube_url,
            'youtube_title': self.youtube_title,
            'youtube_description': self.youtube_description,
            'benefits': self.benefits or [],
            'faq': self.faq or [],
            
            # Variants (NEW) - safely handle variants field
            'variants': self._normalized_variants_list(),
            'default_variant': self.get_default_variant()
        }
        
        if include_reviews:
            result['reviews'] = [review.to_dict() for review in self.reviews]
            
        return result
    
    def get_default_variant(self):
        """Get the default variant or first one"""
        if not self.variants:
            return None
        
        # Handle case where variants is a string (shouldn't happen but does)
        if isinstance(self.variants, str):
            try:
                import json
                variants_list = json.loads(self.variants)
            except:
                return None
        else:
            variants_list = self.variants
        
        # Ensure it's a list
        if not isinstance(variants_list, list) or not variants_list:
            return None
        
        # Find default variant
        for variant in variants_list:
            if isinstance(variant, dict) and variant.get('is_default'):
                return variant
        
        # Return first if no default
        return variants_list[0] if variants_list else None

class Cart(db.Model):
    """Shopping cart model"""
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(255), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    items = db.relationship('CartItem', backref='cart', lazy=True, cascade='all, delete-orphan')

    @property
    def total_items(self) -> int:
        """Get total number of items in cart"""
        return sum(item.quantity for item in self.items)

    @property
    def subtotal(self) -> float:
        """Calculate cart subtotal"""
        return sum(item.total_price for item in self.items)

    def to_dict(self) -> Dict[str, Any]:
        """Convert cart to dictionary"""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'user_id': self.user_id,
            'items': [item.to_dict() for item in self.items],
            'total_items': self.total_items,
            'subtotal': self.subtotal,
            'updated_at': self.updated_at.isoformat()
        }

class CartItem(db.Model):
    """Cart item model"""
    id = db.Column(db.Integer, primary_key=True)
    cart_id = db.Column(db.Integer, db.ForeignKey('cart.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    price = db.Column(db.Numeric(10, 2), nullable=False)  # Price at time of adding to cart
    variant_sku = db.Column(db.String(100), nullable=True)  # Selected variant SKU
    variant_name = db.Column(db.String(100), nullable=True)  # Selected variant display name (e.g., "500g")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def total_price(self) -> float:
        """Calculate total price for this cart item"""
        return float(self.price) * self.quantity

    def to_dict(self) -> Dict[str, Any]:
        """Convert cart item to dictionary"""
        return {
            'id': self.id,
            'product': self.product.to_dict() if self.product else None,
            'quantity': self.quantity,
            'price': float(self.price),
            'total_price': self.total_price,
            'variant_sku': self.variant_sku,
            'variant_name': self.variant_name,
            'created_at': self.created_at.isoformat()
        }

class Order(db.Model):
    """Order model"""
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    email = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(50), nullable=False, default='pending')
    
    # Order totals
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)
    tax_amount = db.Column(db.Numeric(10, 2), default=0)
    shipping_amount = db.Column(db.Numeric(10, 2), default=0)
    discount_amount = db.Column(db.Numeric(10, 2), default=0)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    
    # Shipping information
    shipping_address = db.Column(db.JSON)
    billing_address = db.Column(db.JSON)
    shipping_method = db.Column(db.String(100))
    tracking_number = db.Column(db.String(100))
    
    # Payment information
    payment_method = db.Column(db.String(50))
    payment_status = db.Column(db.String(50), default='pending')
    payment_reference = db.Column(db.String(255))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    shipped_at = db.Column(db.DateTime)
    delivered_at = db.Column(db.DateTime)
    
    # Relationships
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')

    @staticmethod
    def generate_order_number() -> str:
        """Generate unique order number"""
        timestamp = datetime.now().strftime('%Y%m%d')
        random_part = str(uuid.uuid4())[:8].upper()
        return f"AG{timestamp}{random_part}"

    def to_dict(self) -> Dict[str, Any]:
        """Convert order to dictionary"""
        return {
            'id': self.id,
            'order_number': self.order_number,
            'user_id': self.user_id,
            'email': self.email,
            'status': self.status,
            'subtotal': float(self.subtotal),
            'tax_amount': float(self.tax_amount),
            'shipping_amount': float(self.shipping_amount),
            'discount_amount': float(self.discount_amount),
            'total_amount': float(self.total_amount),
            'shipping_address': self.shipping_address,
            'billing_address': self.billing_address,
            'shipping_method': self.shipping_method,
            'tracking_number': self.tracking_number,
            'payment_method': self.payment_method,
            'payment_status': self.payment_status,
            'items': [item.to_dict() for item in self.items],
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'shipped_at': self.shipped_at.isoformat() if self.shipped_at else None,
            'delivered_at': self.delivered_at.isoformat() if self.delivered_at else None
        }

class OrderItem(db.Model):
    """Order item model"""
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)  # Price at time of order
    
    # Product snapshot (in case product changes)
    product_name = db.Column(db.String(200), nullable=False)
    product_sku = db.Column(db.String(50), nullable=False)

    @property
    def total_price(self) -> float:
        """Calculate total price for this order item"""
        return float(self.price) * self.quantity

    def to_dict(self) -> Dict[str, Any]:
        """Convert order item to dictionary"""
        return {
            'id': self.id,
            'product_id': self.product_id,
            'product_name': self.product_name,
            'product_sku': self.product_sku,
            'quantity': self.quantity,
            'price': float(self.price),
            'total_price': self.total_price
        }

class Review(db.Model):
    """Product review model"""
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    title = db.Column(db.String(200))
    comment = db.Column(db.Text)
    is_verified_purchase = db.Column(db.Boolean, default=False)
    is_approved = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        """Convert review to dictionary"""
        return {
            'id': self.id,
            'user_name': f"{self.user.first_name} {self.user.last_name[0]}." if self.user else "Anonymous",
            'rating': self.rating,
            'title': self.title,
            'comment': self.comment,
            'is_verified_purchase': self.is_verified_purchase,
            'created_at': self.created_at.isoformat()
        }

class WishlistItem(db.Model):
    """Wishlist item model"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        """Convert wishlist item to dictionary"""
        return {
            'id': self.id,
            'product': self.product.to_dict() if self.product else None,
            'created_at': self.created_at.isoformat()
        }

class BlogPost(db.Model):
    """Blog post model"""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(255), unique=True, nullable=False)
    excerpt = db.Column(db.Text)
    content = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(100), nullable=False)
    featured_image = db.Column(db.String(255))
    tags = db.Column(db.JSON)  # Array of tags
    is_published = db.Column(db.Boolean, default=False)
    published_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # SEO fields
    meta_title = db.Column(db.String(255))
    meta_description = db.Column(db.Text)

    def to_dict(self) -> Dict[str, Any]:
        """Convert blog post to dictionary"""
        return {
            'id': self.id,
            'title': self.title,
            'slug': self.slug,
            'excerpt': self.excerpt,
            'content': self.content,
            'author': self.author,
            'featured_image': self.featured_image,
            'tags': self.tags or [],
            'is_published': self.is_published,
            'published_at': self.published_at.isoformat() if self.published_at else None,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class PromoCode(db.Model):
    """Promo code model for discounts"""
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255))
    discount_type = db.Column(db.String(20), nullable=False)  # 'percentage' or 'fixed'
    discount_value = db.Column(db.Numeric(10, 2), nullable=False)
    discount_cap = db.Column(db.Numeric(10, 2))  # Maximum discount for percentage types
    minimum_order_amount = db.Column(db.Numeric(10, 2))
    usage_limit = db.Column(db.Integer)
    used_count = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    valid_from = db.Column(db.DateTime, default=datetime.utcnow)
    valid_until = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def is_valid(self, order_amount: float = 0) -> bool:
        """Check if promo code is valid"""
        now = datetime.utcnow()
        
        # Check if code is active
        if not self.is_active:
            return False
            
        # Check date validity
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
            
        # Check usage limit
        if self.usage_limit and self.used_count >= self.usage_limit:
            return False
            
        # Check minimum order amount
        if self.minimum_order_amount and order_amount < float(self.minimum_order_amount):
            return False
            
        return True

    def calculate_discount(self, order_amount: float) -> float:
        """Calculate discount amount"""
        if not self.is_valid(order_amount):
            return 0.0
            
        if self.discount_type == 'percentage':
            discount = order_amount * (float(self.discount_value) / 100)
            # Apply cap if set for percentage discounts
            if self.discount_cap:
                discount = min(discount, float(self.discount_cap))
            return discount
        else:  # fixed amount
            return min(float(self.discount_value), order_amount)

    def to_dict(self) -> Dict[str, Any]:
        """Convert promo code to dictionary"""
        return {
            'id': self.id,
            'code': self.code,
            'description': self.description,
            'discount_type': self.discount_type,
            'discount_value': float(self.discount_value),
            'discount_cap': float(self.discount_cap) if self.discount_cap else None,
            'minimum_order_amount': float(self.minimum_order_amount) if self.minimum_order_amount else None,
            'usage_limit': self.usage_limit,
            'used_count': self.used_count,
            'is_active': self.is_active,
            'valid_from': self.valid_from.isoformat(),
            'valid_until': self.valid_until.isoformat() if self.valid_until else None
        }

class SiteSetting(db.Model):
    """Simple key/value site-wide settings (e.g., GST rate)."""
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    value = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'key': self.key,
            'value': self.value,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


def ensure_site_settings_table() -> None:
    """Create the SiteSetting table if missing (gunicorn imports app without running __main__)."""
    try:
        with app.app_context():
            SiteSetting.__table__.create(db.engine, checkfirst=True)
    except Exception as e:
        logger.warning(f"Could not ensure SiteSetting table exists: {str(e)}")


ensure_site_settings_table()

class CarouselImage(db.Model):
    """Carousel image model for homepage carousel"""
    id = db.Column(db.Integer, primary_key=True)
    image_url = db.Column(db.String(500), nullable=False)
    alt_text = db.Column(db.String(255))
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        """Convert carousel image to dictionary"""
        return {
            'id': self.id,
            'image_url': self.image_url,
            'alt_text': self.alt_text,
            'display_order': self.display_order,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

class EmailLog(db.Model):
    """Log of all emails sent by the application"""
    __tablename__ = 'email_log'
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(500), nullable=False)
    recipient = db.Column(db.String(255), nullable=False)
    order_number = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(20), nullable=False)  # 'sent' or 'failed'
    error_message = db.Column(db.Text, nullable=True)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'subject': self.subject,
            'recipient': self.recipient,
            'order_number': self.order_number,
            'status': self.status,
            'error_message': self.error_message,
            'sent_at': (self.sent_at.isoformat() + 'Z') if self.sent_at else None
        }

def get_or_create_cart(session_id: str, user_id: Optional[int] = None) -> Cart:
    """Get existing cart or create new one"""
    cart = Cart.query.filter_by(session_id=session_id).first()
    
    if not cart:
        cart = Cart(session_id=session_id, user_id=user_id)
        db.session.add(cart)
        db.session.commit()
    elif user_id and not cart.user_id:
        # Associate cart with user after login
        cart.user_id = user_id
        db.session.commit()
    
    return cart

def calculate_shipping(subtotal: float, shipping_method: str = 'standard') -> float:
    """Calculate shipping cost"""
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

def calculate_tax(subtotal: float, state: str = 'CA') -> float:
    """Calculate tax amount"""
    tax_rates = {
        'CA': 0.0875,  # California
        'NY': 0.08,    # New York
        'TX': 0.0625,  # Texas
        'FL': 0.06,    # Florida
    }
    
    rate = tax_rates.get(state, 0.08)  # Default 8%
    return subtotal * rate


def get_site_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    setting = SiteSetting.query.filter_by(key=key).first()
    if not setting:
        return default
    return setting.value if setting.value is not None else default


def set_site_setting(key: str, value: str) -> SiteSetting:
    setting = SiteSetting.query.filter_by(key=key).first()
    if not setting:
        setting = SiteSetting(key=key, value=value)
        db.session.add(setting)
    else:
        setting.value = value
    db.session.commit()
    return setting

# =============================================================================
# AUTH HELPERS
# =============================================================================

def generate_auth_token(user_id: int) -> str:
    """Generate a signed auth token"""
    s = URLSafeTimedSerializer(app.config['SECRET_KEY'])
    return s.dumps({'user_id': user_id})

def verify_token(token: str) -> Optional[int]:
    """Verify a signed auth token"""
    s = URLSafeTimedSerializer(app.config['SECRET_KEY'])
    try:
        data = s.loads(token, max_age=86400*30) # 30 days
        return data['user_id']
    except:
        return None

def _resolve_authenticated_user():
    """Resolve the current user from session cookie or Bearer token, without redirecting."""
    user_id = session.get('user_id')

    if not user_id:
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ', 1)[1]
            user_id = verify_token(token)

    if not user_id:
        return None

    user = User.query.get(user_id)
    if not user or not user.is_active:
        return None

    return user


def login_required(f):
    """Require a valid, active, logged-in user (session cookie or Bearer token)."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = _resolve_authenticated_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401

        request.current_user = user
        g.current_user = user
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Require a valid, active, logged-in user who also has admin privileges."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = _resolve_authenticated_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if not user.is_admin:
            return jsonify({'error': 'Admin privileges required'}), 403

        request.current_user = user
        g.current_user = user
        return f(*args, **kwargs)
    return decorated_function

# =============================================================================
# ROOT ROUTE
# =============================================================================

@app.route('/')
def index():
    """Welcome page for the Ecomom Honey API"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Ecomom Honey API</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
            .container { max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
            h1 { color: #d4a574; margin-bottom: 30px; }
            h2 { color: #8b4513; margin-top: 30px; }
            .endpoint { background: #f8f8f8; padding: 15px; margin: 10px 0; border-radius: 5px; border-left: 4px solid #d4a574; }
            .status { background: #e8f5e8; color: #2d5016; padding: 10px; border-radius: 5px; margin: 20px 0; }
            code { background: #f0f0f0; padding: 2px 5px; border-radius: 3px; }
            .demo-link { background: #d4a574; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; display: inline-block; margin: 10px 0; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🍯 Ecomom Honey API Server</h1>
            
            <div class="status">
                ✅ <strong>Server Status:</strong> Running and Healthy<br>
                🚀 <strong>Version:</strong> 1.0.0<br>
                📍 <strong>Base URL:</strong> http://localhost:5000/api
            </div>
            
            <h2>📋 Available Endpoints</h2>
            
            <div class="endpoint">
                <strong>GET /api/health</strong><br>
                Server health check
            </div>
            
            <div class="endpoint">
                <strong>GET /api/products</strong><br>
                Get honey products with pagination
            </div>
            
            <div class="endpoint">
                <strong>GET /api/products/{slug}</strong><br>
                Get specific product details
            </div>
            
            <div class="endpoint">
                <strong>GET /api/cart</strong><br>
                Get shopping cart contents
            </div>
            
            <div class="endpoint">
                <strong>POST /api/cart/add</strong><br>
                Add item to shopping cart
            </div>
            
            <div class="endpoint">
                <strong>GET /api/blog/posts</strong><br>
                Get blog posts about honey and beekeeping
            </div>
            
            <div class="endpoint">
                <strong>GET /api/search?q=honey</strong><br>
                Search products and blog posts
            </div>
            
            <h2>🧪 Try the API</h2>
            <p>
                <a href="/api/health" class="demo-link">Test Health Check</a>
                <a href="/api/products" class="demo-link">View Products</a>
                <a href="/api/blog/posts" class="demo-link">View Blog Posts</a>
            </p>
            
            <h2>📖 Documentation</h2>
            <p>This is a RESTful API backend for the Ecomom Honey e-commerce website. All endpoints return JSON data and support CORS for frontend integration.</p>
            
            <p><strong>Sample Usage:</strong></p>
            <code>curl http://localhost:5000/api/products</code>
            
            <h2>� Company Pages</h2>
            <p>
                <a href="/about" class="demo-link">About Ecomom Honey</a>
                <a href="/contact" class="demo-link">Contact Us</a>
            </p>
            
            <h2>�🔗 Frontend Integration</h2>
            <p>Connect your HTML frontend using the JavaScript API client provided in the backend directory.</p>
        </div>
    </body>
    </html>
    """

@app.route('/about')
def about_us():
    """About Us page for Ecomom Honey - Premium Design"""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>About Us - Ecomom Honey</title>
        <meta name="description" content="Discover our story of pure mountain honey crafted with passion since 1978">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700;800&family=Inter:wght@300;400;500;600;700&display=swap');

            * { margin: 0; padding: 0; box-sizing: border-box; }

            :root {
                --honey-gold: #d4a574;
                --honey-amber: #b8860b;
                --honey-dark: #8b6914;
                --forest-green: #2d5016;
                --forest-light: #4a7c59;
                --mountain-blue: #87ceeb;
                --cream: #fef9e7;
                --brown: #8b4513;
                --white: #ffffff;
                --shadow: rgba(0, 0, 0, 0.1);
            }

            body {
                font-family: 'Inter', sans-serif;
                line-height: 1.6;
                color: #333;
                overflow-x: hidden;
                background: var(--cream);
            }

            /* Custom Scrollbar */
            ::-webkit-scrollbar { width: 12px; }
            ::-webkit-scrollbar-track { background: var(--cream); }
            ::-webkit-scrollbar-thumb {
                background: linear-gradient(to bottom, var(--honey-gold), var(--honey-amber));
                border-radius: 6px;
            }

            /* Header */
            .header {
                position: fixed;
                top: 0;
                width: 100%;
                background: rgba(254, 249, 231, 0.95);
                backdrop-filter: blur(15px);
                z-index: 1000;
                padding: 1rem 0;
                border-bottom: 1px solid rgba(212, 165, 116, 0.2);
            }

            .nav-container {
                max-width: 1400px;
                margin: 0 auto;
                padding: 0 2rem;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }

            .logo {
                font-family: 'Playfair Display', serif;
                font-size: 1.8rem;
                font-weight: 700;
                color: var(--forest-green);
                text-decoration: none;
            }

            .honey-text {
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
            }

            .nav-links {
                display: flex;
                gap: 2rem;
                list-style: none;
            }

            .nav-links a {
                color: var(--forest-green);
                text-decoration: none;
                font-weight: 500;
                transition: all 0.3s ease;
                padding: 0.5rem 1rem;
                border-radius: 8px;
            }

            .nav-links a:hover {
                background: rgba(212, 165, 116, 0.1);
                color: var(--honey-amber);
            }

            /* Hero Section */
            .hero {
                min-height: 100vh;
                display: flex;
                align-items: center;
                position: relative;
                background: linear-gradient(135deg, var(--cream) 0%, rgba(212, 165, 116, 0.1) 100%);
                overflow: hidden;
            }

            .floating-elements {
                position: absolute;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                pointer-events: none;
                overflow: hidden;
            }

            .honeycomb-bg {
                position: absolute;
                width: 300px;
                height: 300px;
                background: url('data:image/svg+xml,<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><defs><pattern id="honeycomb" x="0" y="0" width="20" height="20" patternUnits="userSpaceOnUse"><polygon points="10,0 20,5.77 20,14.23 10,20 0,14.23 0,5.77" fill="none" stroke="rgba(212,165,116,0.3)" stroke-width="1"/></pattern></defs><rect width="100" height="100" fill="url(%23honeycomb)"/></svg>');
                animation: rotate 30s linear infinite;
                top: 10%;
                right: 10%;
                opacity: 0.5;
            }

            @keyframes rotate {
                from { transform: rotate(0deg); }
                to { transform: rotate(360deg); }
            }

            @keyframes fadeInUp {
                from { opacity: 0; transform: translateY(30px); }
                to { opacity: 1; transform: translateY(0); }
            }

            .hero-content {
                max-width: 1400px;
                margin: 0 auto;
                padding: 0 2rem;
                text-align: center;
                z-index: 2;
                position: relative;
            }

            .hero h1 {
                font-family: 'Playfair Display', serif;
                font-size: 4.5rem;
                font-weight: 800;
                color: var(--forest-green);
                margin-bottom: 1.5rem;
                line-height: 1.1;
                opacity: 0;
                animation: fadeInUp 1s ease 0.2s forwards;
            }

            .hero p {
                font-size: 1.3rem;
                color: var(--forest-light);
                margin-bottom: 2.5rem;
                opacity: 0;
                animation: fadeInUp 1s ease 0.4s forwards;
                max-width: 600px;
                margin-left: auto;
                margin-right: auto;
            }

            /* Main Content */
            .main-content {
                padding: 6rem 0;
            }

            .container {
                max-width: 1400px;
                margin: 0 auto;
                padding: 0 2rem;
            }

            .section {
                margin-bottom: 6rem;
            }

            .section-title {
                font-family: 'Playfair Display', serif;
                font-size: 3rem;
                font-weight: 700;
                color: var(--forest-green);
                text-align: center;
                margin-bottom: 3rem;
            }

            .story-grid {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 4rem;
                align-items: center;
                margin-bottom: 4rem;
            }

            .story-text {
                font-size: 1.1rem;
                line-height: 1.8;
                color: var(--forest-light);
            }

            .story-text h3 {
                font-family: 'Playfair Display', serif;
                font-size: 1.8rem;
                color: var(--forest-green);
                margin-bottom: 1rem;
            }

            .story-visual {
                position: relative;
                height: 400px;
                border-radius: 20px;
                overflow: hidden;
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 8rem;
                color: rgba(255, 255, 255, 0.8);
            }

            /* Values Grid */
            .values-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
                gap: 2rem;
                margin-top: 3rem;
            }

            .value-card {
                background: #fff;
                border-radius: 16px;
                padding: 2rem;
                box-shadow: 0 8px 20px rgba(0,0,0,0.08);
                border: 2px solid transparent;
                transition: 0.3s ease;
                text-align: center;
            }

            .value-card:hover {
                border-color: var(--honey-gold);
                transform: translateY(-6px);
            }

            .value-icon {
                font-size: 3rem;
                margin-bottom: 1rem;
            }

            .value-card h3 {
                font-family: 'Playfair Display', serif;
                color: var(--forest-green);
                margin-bottom: 1rem;
                font-size: 1.4rem;
            }

            /* Awards Section */
            .awards-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 1.5rem;
                margin-top: 2rem;
            }

            .award-item {
                background: #fff;
                border-radius: 12px;
                padding: 1.5rem;
                box-shadow: 0 4px 12px rgba(0,0,0,0.06);
                display: flex;
                align-items: center;
                gap: 1rem;
            }

            .award-icon {
                font-size: 2rem;
            }

            .award-text {
                font-weight: 600;
                color: var(--forest-green);
            }

            /* CTA Section */
            .cta-section {
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                border-radius: 20px;
                padding: 4rem 2rem;
                text-align: center;
                color: white;
                margin-top: 4rem;
            }

            .cta-section h2 {
                font-family: 'Playfair Display', serif;
                font-size: 2.5rem;
                margin-bottom: 1rem;
            }

            .btn-group {
                display: flex;
                gap: 1rem;
                justify-content: center;
                margin-top: 2rem;
                flex-wrap: wrap;
            }

            .btn {
                padding: 0.75rem 2rem;
                border-radius: 50px;
                font-weight: 600;
                text-decoration: none;
                transition: all 0.3s ease;
                display: inline-block;
            }

            .btn-white {
                background: white;
                color: var(--forest-green);
            }

            .btn-white:hover {
                transform: translateY(-2px);
                box-shadow: 0 8px 20px rgba(0,0,0,0.1);
            }

            .btn-outline {
                background: transparent;
                color: white;
                border: 2px solid white;
            }

            .btn-outline:hover {
                background: white;
                color: var(--honey-amber);
            }

            /* Responsive */
            @media (max-width: 768px) {
                .hero h1 { font-size: 3rem; }
                .story-grid { grid-template-columns: 1fr; gap: 2rem; }
                .nav-links { display: none; }
                .btn-group { flex-direction: column; align-items: center; }
            }
        </style>
    </head>
    <body>
        <header class="header">
            <div class="nav-container">
                <a href="/" class="logo">Alpine <span class="honey-text">Gold</span></a>
                <nav class="nav-links">
                    <a href="/">Home</a>
                    <a href="/about">About</a>
                    <a href="/contact">Contact</a>
                    <a href="/api/products">Products</a>
                </nav>
            </div>
        </header>

        <section class="hero">
            <div class="floating-elements">
                <div class="honeycomb-bg"></div>
            </div>
            <div class="hero-content">
                <h1>Our <span class="honey-text">Story</span></h1>
                <p>Four decades of passion, tradition, and the purest mountain honey crafted from Alpine meadows where nature meets perfection.</p>
            </div>
        </section>

        <main class="main-content">
            <div class="container">
                <section class="section">
                    <div class="story-grid">
                        <div class="story-text">
                            <h3>A Legacy Born in the Mountains</h3>
                            <p>In 1978, nestled high in the pristine Alpine meadows, our founder Master Beekeeper Sarah Mountain discovered her calling among the wildflower-covered peaks. What began as a simple love for nature's golden treasure has evolved into a four-generation legacy of crafting the world's finest mountain honey.</p>
                            <p>At elevations reaching 10,000 feet, where the air is pure and wildflowers bloom in abundance, our bees create liquid gold that captures the essence of untouched alpine wilderness.</p>
                        </div>
                        <div class="story-visual">🏔️</div>
                    </div>

                    <div class="story-grid">
                        <div class="story-visual">🍯</div>
                        <div class="story-text">
                            <h3>The Alpine Advantage</h3>
                            <p>Our high-altitude apiaries benefit from a unique terroir that creates honey with exceptional complexity and purity. The extreme elevation, pristine environment, and diverse mountain flora contribute to flavors that simply cannot be replicated at lower altitudes.</p>
                            <p>Every drop represents the pure essence of mountain wildflowers, captured by bees that thrive in one of Earth's most challenging and beautiful environments.</p>
                        </div>
                    </div>
                </section>

                <section class="section">
                    <h2 class="section-title">Our Values</h2>
                    <div class="values-grid">
                        <div class="value-card">
                            <div class="value-icon">🌿</div>
                            <h3>Sustainable Legacy</h3>
                            <p>We practice regenerative beekeeping that nurtures both bee colonies and mountain ecosystems for future generations.</p>
                        </div>
                        <div class="value-card">
                            <div class="value-icon">🍯</div>
                            <h3>Raw Purity</h3>
                            <p>Never heated, never filtered. Our honey flows directly from hive to jar, preserving every enzyme and nutrient nature intended.</p>
                        </div>
                        <div class="value-card">
                            <div class="value-icon">🏔️</div>
                            <h3>Mountain Heritage</h3>
                            <p>Four generations of alpine beekeeping wisdom, preserving traditional methods while embracing sustainable innovation.</p>
                        </div>
                        <div class="value-card">
                            <div class="value-icon">🐝</div>
                            <h3>Bee Welfare</h3>
                            <p>Our bees' health and happiness come first. Happy bees create exceptional honey in harmony with their mountain home.</p>
                        </div>
                    </div>
                </section>

                <section class="section">
                    <h2 class="section-title">Recognition & Awards</h2>
                    <div class="awards-grid">
                        <div class="award-item">
                            <div class="award-icon">🏆</div>
                            <div class="award-text">National Honey Board Outstanding Raw Honey 2023</div>
                        </div>
                        <div class="award-item">
                            <div class="award-icon">🥇</div>
                            <div class="award-text">Best Wildflower Honey - Rocky Mountain Beekeepers 2022</div>
                        </div>
                        <div class="award-item">
                            <div class="award-icon">🌟</div>
                            <div class="award-text">USDA Certified Organic Since 2019</div>
                        </div>
                        <div class="award-item">
                            <div class="award-icon">🐝</div>
                            <div class="award-text">Bee Better Certified Sustainable Practices</div>
                        </div>
                    </div>
                </section>

                <div class="cta-section">
                    <h2>Experience Alpine Excellence</h2>
                    <p>Taste the difference that altitude, passion, and four decades of expertise make in every golden drop.</p>
                    <div class="btn-group">
                        <a href="/api/products" class="btn btn-white">Explore Our Honey</a>
                        <a href="/contact" class="btn btn-outline">Visit Our Farm</a>
                    </div>
                </div>
            </div>
        </main>
    </body>
    </html>
    """

@app.route('/contact')
def contact_us():
    """Contact Us page for Ecomom Honey - Premium Design"""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Contact Us - Ecomom Honey</title>
        <meta name="description" content="Visit our mountain farm, schedule tours, or get in touch with our honey experts">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700;800&family=Inter:wght@300;400;500;600;700&display=swap');

            * { margin: 0; padding: 0; box-sizing: border-box; }

            :root {
                --honey-gold: #d4a574;
                --honey-amber: #b8860b;
                --honey-dark: #8b6914;
                --forest-green: #2d5016;
                --forest-light: #4a7c59;
                --mountain-blue: #87ceeb;
                --cream: #fef9e7;
                --brown: #8b4513;
                --white: #ffffff;
                --shadow: rgba(0, 0, 0, 0.1);
            }

            body {
                font-family: 'Inter', sans-serif;
                line-height: 1.6;
                color: #333;
                overflow-x: hidden;
                background: var(--cream);
            }

            /* Custom Scrollbar */
            ::-webkit-scrollbar { width: 12px; }
            ::-webkit-scrollbar-track { background: var(--cream); }
            ::-webkit-scrollbar-thumb {
                background: linear-gradient(to bottom, var(--honey-gold), var(--honey-amber));
                border-radius: 6px;
            }

            /* Header */
            .header {
                position: fixed;
                top: 0;
                width: 100%;
                background: rgba(254, 249, 231, 0.95);
                backdrop-filter: blur(15px);
                z-index: 1000;
                padding: 1rem 0;
                border-bottom: 1px solid rgba(212, 165, 116, 0.2);
            }

            .nav-container {
                max-width: 1400px;
                margin: 0 auto;
                padding: 0 2rem;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }

            .logo {
                font-family: 'Playfair Display', serif;
                font-size: 1.8rem;
                font-weight: 700;
                color: var(--forest-green);
                text-decoration: none;
            }

            .honey-text {
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
            }

            .nav-links {
                display: flex;
                gap: 2rem;
                list-style: none;
            }

            .nav-links a {
                color: var(--forest-green);
                text-decoration: none;
                font-weight: 500;
                transition: all 0.3s ease;
                padding: 0.5rem 1rem;
                border-radius: 8px;
            }

            .nav-links a:hover {
                background: rgba(212, 165, 116, 0.1);
                color: var(--honey-amber);
            }

            /* Hero Section */
            .hero {
                min-height: 80vh;
                display: flex;
                align-items: center;
                position: relative;
                background: linear-gradient(135deg, var(--cream) 0%, rgba(212, 165, 116, 0.1) 100%);
                overflow: hidden;
            }

            .floating-elements {
                position: absolute;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                pointer-events: none;
                overflow: hidden;
            }

            .honeycomb-bg {
                position: absolute;
                width: 250px;
                height: 250px;
                background: url('data:image/svg+xml,<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><defs><pattern id="honeycomb" x="0" y="0" width="20" height="20" patternUnits="userSpaceOnUse"><polygon points="10,0 20,5.77 20,14.23 10,20 0,14.23 0,5.77" fill="none" stroke="rgba(212,165,116,0.3)" stroke-width="1"/></pattern></defs><rect width="100" height="100" fill="url(%23honeycomb)"/></svg>');
                animation: rotate 30s linear infinite;
                top: 20%;
                right: 10%;
                opacity: 0.4;
            }

            .mountain-bg {
                position: absolute;
                bottom: 0;
                left: 0;
                width: 100%;
                height: 60%;
                background: linear-gradient(to top, var(--forest-green) 0%, var(--forest-light) 40%, var(--mountain-blue) 100%);
                clip-path: polygon(0 100%, 15% 70%, 35% 85%, 50% 60%, 70% 75%, 85% 50%, 100% 80%, 100% 100%);
                opacity: 0.1;
            }

            @keyframes rotate {
                from { transform: rotate(0deg); }
                to { transform: rotate(360deg); }
            }

            @keyframes fadeInUp {
                from { opacity: 0; transform: translateY(30px); }
                to { opacity: 1; transform: translateY(0); }
            }

            .hero-content {
                max-width: 1400px;
                margin: 0 auto;
                padding: 0 2rem;
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 4rem;
                align-items: center;
                z-index: 2;
                position: relative;
            }

            .hero-text h1 {
                font-family: 'Playfair Display', serif;
                font-size: 4rem;
                font-weight: 800;
                color: var(--forest-green);
                margin-bottom: 1.5rem;
                line-height: 1.1;
                opacity: 0;
                animation: fadeInUp 1s ease 0.2s forwards;
            }

            .hero-text p {
                font-size: 1.2rem;
                color: var(--forest-light);
                margin-bottom: 2rem;
                opacity: 0;
                animation: fadeInUp 1s ease 0.4s forwards;
            }

            .quick-contact {
                background: rgba(255, 255, 255, 0.9);
                backdrop-filter: blur(10px);
                border-radius: 20px;
                padding: 2rem;
                box-shadow: 0 20px 40px rgba(0,0,0,0.1);
                opacity: 0;
                animation: fadeInUp 1s ease 0.6s forwards;
            }

            .quick-contact h3 {
                font-family: 'Playfair Display', serif;
                color: var(--forest-green);
                margin-bottom: 1.5rem;
                font-size: 1.5rem;
            }

            .contact-item {
                display: flex;
                align-items: center;
                gap: 1rem;
                margin-bottom: 1rem;
                padding: 0.75rem;
                border-radius: 12px;
                transition: all 0.3s ease;
            }

            .contact-item:hover {
                background: rgba(212, 165, 116, 0.1);
            }

            .contact-icon {
                width: 40px;
                height: 40px;
                border-radius: 10px;
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                display: flex;
                align-items: center;
                justify-content: center;
                color: white;
                font-size: 1.2rem;
            }

            /* Main Content */
            .main-content {
                padding: 6rem 0;
            }

            .container {
                max-width: 1400px;
                margin: 0 auto;
                padding: 0 2rem;
            }

            .section {
                margin-bottom: 6rem;
            }

            .section-title {
                font-family: 'Playfair Display', serif;
                font-size: 3rem;
                font-weight: 700;
                color: var(--forest-green);
                text-align: center;
                margin-bottom: 3rem;
            }

            /* Contact Grid */
            .contact-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
                gap: 2rem;
                margin-top: 3rem;
            }

            .contact-card {
                background: #fff;
                border-radius: 20px;
                padding: 2.5rem;
                box-shadow: 0 20px 40px rgba(0,0,0,0.08);
                border: 2px solid transparent;
                transition: 0.3s ease;
                position: relative;
                overflow: hidden;
            }

            .contact-card::before {
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                width: 100%;
                height: 4px;
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
            }

            .contact-card:hover {
                transform: translateY(-8px);
                box-shadow: 0 30px 60px rgba(0,0,0,0.12);
            }

            .card-header {
                display: flex;
                align-items: center;
                gap: 1rem;
                margin-bottom: 2rem;
            }

            .card-icon {
                width: 60px;
                height: 60px;
                border-radius: 15px;
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                display: flex;
                align-items: center;
                justify-content: center;
                color: white;
                font-size: 1.8rem;
            }

            .card-header h3 {
                font-family: 'Playfair Display', serif;
                color: var(--forest-green);
                font-size: 1.4rem;
            }

            .contact-details {
                margin-bottom: 1.5rem;
            }

            .detail-item {
                display: flex;
                align-items: flex-start;
                gap: 0.75rem;
                margin-bottom: 1rem;
                padding: 0.5rem 0;
            }

            .detail-label {
                font-weight: 600;
                color: var(--forest-green);
                min-width: 80px;
            }

            .detail-value {
                color: var(--forest-light);
                flex: 1;
            }

            /* Hours Table */
            .hours-table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 1rem;
                border-radius: 12px;
                overflow: hidden;
                box-shadow: 0 4px 12px rgba(0,0,0,0.05);
            }

            .hours-table th {
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                color: white;
                padding: 1rem;
                font-weight: 600;
                text-align: left;
            }

            .hours-table td {
                padding: 0.75rem 1rem;
                border-bottom: 1px solid rgba(212, 165, 116, 0.2);
                background: white;
            }

            .hours-table tr:nth-child(even) td {
                background: rgba(254, 249, 231, 0.5);
            }

            /* Map Section */
            .map-container {
                background: linear-gradient(135deg, var(--forest-green), var(--forest-light));
                border-radius: 20px;
                padding: 3rem;
                text-align: center;
                color: white;
                position: relative;
                overflow: hidden;
            }

            .map-container::before {
                content: '';
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 300px;
                height: 300px;
                background: url('data:image/svg+xml,<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><defs><pattern id="mountains" x="0" y="0" width="20" height="20" patternUnits="userSpaceOnUse"><polygon points="10,5 5,15 15,15" fill="none" stroke="rgba(255,255,255,0.1)" stroke-width="1"/></pattern></defs><rect width="100" height="100" fill="url(%23mountains)"/></svg>');
                opacity: 0.3;
            }

            .map-content {
                position: relative;
                z-index: 2;
            }

            .map-container h3 {
                font-family: 'Playfair Display', serif;
                font-size: 2rem;
                margin-bottom: 1rem;
            }

            /* CTA Section */
            .cta-section {
                background: linear-gradient(135deg, var(--honey-gold), var(--honey-amber));
                border-radius: 20px;
                padding: 4rem 2rem;
                text-align: center;
                color: white;
                margin-top: 4rem;
            }

            .cta-section h2 {
                font-family: 'Playfair Display', serif;
                font-size: 2.5rem;
                margin-bottom: 1rem;
            }

            .btn-group {
                display: flex;
                gap: 1rem;
                justify-content: center;
                margin-top: 2rem;
                flex-wrap: wrap;
            }

            .btn {
                padding: 0.75rem 2rem;
                border-radius: 50px;
                font-weight: 600;
                text-decoration: none;
                transition: all 0.3s ease;
                display: inline-block;
            }

            .btn-white {
                background: white;
                color: var(--forest-green);
            }

            .btn-white:hover {
                transform: translateY(-2px);
                box-shadow: 0 8px 20px rgba(0,0,0,0.1);
            }

            .btn-outline {
                background: transparent;
                color: white;
                border: 2px solid white;
            }

            .btn-outline:hover {
                background: white;
                color: var(--honey-amber);
            }

            /* Social Links */
            .social-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 1rem;
                margin-top: 1.5rem;
            }

            .social-item {
                display: flex;
                align-items: center;
                gap: 0.75rem;
                padding: 0.75rem;
                border-radius: 12px;
                background: rgba(212, 165, 116, 0.1);
                transition: all 0.3s ease;
            }

            .social-item:hover {
                background: rgba(212, 165, 116, 0.2);
                transform: translateX(4px);
            }

            .social-icon {
                font-size: 1.2rem;
            }

            /* Responsive */
            @media (max-width: 768px) {
                .hero-content {
                    grid-template-columns: 1fr;
                    gap: 2rem;
                }
                .hero-text h1 { font-size: 3rem; }
                .contact-grid { grid-template-columns: 1fr; }
                .nav-links { display: none; }
                .btn-group { flex-direction: column; align-items: center; }
            }
        </style>
    </head>
    <body>
        <header class="header">
            <div class="nav-container">
                <a href="/" class="logo">Alpine <span class="honey-text">Gold</span></a>
                <nav class="nav-links">
                    <a href="/">Home</a>
                    <a href="/about">About</a>
                    <a href="/contact">Contact</a>
                    <a href="/api/products">Products</a>
                </nav>
            </div>
        </header>

        <section class="hero">
            <div class="floating-elements">
                <div class="honeycomb-bg"></div>
                <div class="mountain-bg"></div>
            </div>
            <div class="hero-content">
                <div class="hero-text">
                    <h1>Get in <span class="honey-text">Touch</span></h1>
                    <p>Visit our mountain farm, schedule educational tours, or connect with our honey experts. We're here to share our passion for alpine beekeeping and premium honey.</p>
                </div>
                <div class="quick-contact">
                    <h3>Quick Contact</h3>
                    <div class="contact-item">
                        <div class="contact-icon">📞</div>
                        <div>
                            <strong>(555) 123-HONEY</strong><br>
                            <small>Main Line</small>
                        </div>
                    </div>
                    <div class="contact-item">
                        <div class="contact-icon">📧</div>
                        <div>
                            <strong>info@ecomomhoney.com</strong><br>
                            <small>General Inquiries</small>
                        </div>
                    </div>
                    <div class="contact-item">
                        <div class="contact-icon">🏔️</div>
                        <div>
                            <strong>1234 Mountain View Road</strong><br>
                            <small>Honey Creek, CO 80424</small>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <main class="main-content">
            <div class="container">
                <section class="section">
                    <h2 class="section-title">Visit Our Mountain Farm</h2>
                    <div class="contact-grid">
                        <div class="contact-card">
                            <div class="card-header">
                                <div class="card-icon">🏪</div>
                                <h3>Farm Store & Visitor Center</h3>
                            </div>
                            <div class="contact-details">
                                <div class="detail-item">
                                    <span class="detail-label">Address:</span>
                                    <span class="detail-value">1234 Mountain View Road<br>Honey Creek, Colorado 80424</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Phone:</span>
                                    <span class="detail-value">(555) 123-HONEY</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Email:</span>
                                    <span class="detail-value">visit@ecomomhoney.com</span>
                                </div>
                            </div>
                            <table class="hours-table">
                                <tr><th>Day</th><th>Hours</th></tr>
                                <tr><td>Monday - Friday</td><td>9:00 AM - 6:00 PM</td></tr>
                                <tr><td>Saturday</td><td>8:00 AM - 7:00 PM</td></tr>
                                <tr><td>Sunday</td><td>10:00 AM - 5:00 PM</td></tr>
                            </table>
                        </div>

                        <div class="contact-card">
                            <div class="card-header">
                                <div class="card-icon">🚚</div>
                                <h3>Orders & Shipping</h3>
                            </div>
                            <div class="contact-details">
                                <div class="detail-item">
                                    <span class="detail-label">Orders:</span>
                                    <span class="detail-value">orders@ecomomhoney.com<br>(555) 123-4567</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Shipping:</span>
                                    <span class="detail-value">shipping@ecomomhoney.com</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Wholesale:</span>
                                    <span class="detail-value">wholesale@ecomomhoney.com<br>(555) 123-BULK</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Returns:</span>
                                    <span class="detail-value">support@ecomomhoney.com</span>
                                </div>
                            </div>
                        </div>

                        <div class="contact-card">
                            <div class="card-header">
                                <div class="card-icon">🐝</div>
                                <h3>Educational Programs</h3>
                            </div>
                            <div class="contact-details">
                                <div class="detail-item">
                                    <span class="detail-label">Coordinator:</span>
                                    <span class="detail-value">Sarah Mountain<br>tours@ecomomhoney.com</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Bookings:</span>
                                    <span class="detail-value">(555) 123-TOUR</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Programs:</span>
                                    <span class="detail-value">
                                        • Honey Production Tours<br>
                                        • Beekeeping Workshops<br>
                                        • Family Educational Tours<br>
                                        • School Group Programs
                                    </span>
                                </div>
                            </div>
                        </div>

                        <div class="contact-card">
                            <div class="card-header">
                                <div class="card-icon">💬</div>
                                <h3>Connect With Us</h3>
                            </div>
                            <div class="social-grid">
                                <div class="social-item">
                                    <span class="social-icon">📘</span>
                                    <span>@AlpineGoldHoney</span>
                                </div>
                                <div class="social-item">
                                    <span class="social-icon">📸</span>
                                    <span>@ecomomhoney</span>
                                </div>
                                <div class="social-item">
                                    <span class="social-icon">🐦</span>
                                    <span>@AlpineHoney</span>
                                </div>
                                <div class="social-item">
                                    <span class="social-icon">📺</span>
                                    <span>Ecomom Honey Farm</span>
                                </div>
                            </div>
                            <div class="detail-item" style="margin-top: 1.5rem;">
                                <span class="detail-label">Newsletter:</span>
                                <span class="detail-value">newsletter@ecomomhoney.com<br><small>Monthly updates & seasonal specials</small></span>
                            </div>
                        </div>
                    </div>
                </section>

                <div class="map-container">
                    <div class="map-content">
                        <h3>🗺️ Find Us in the Rockies</h3>
                        <p>Located in the heart of the Colorado Rockies at 8,000 feet elevation</p>
                        <p><strong>GPS Coordinates:</strong> 39.7392° N, 104.9903° W</p>
                        <p>Scenic 45-minute drive from Denver through breathtaking mountain landscapes</p>
                    </div>
                </div>

                <div class="cta-section">
                    <h2>Plan Your Visit</h2>
                    <p>Experience the magic of mountain beekeeping and taste honey straight from our alpine hives.</p>
                    <div class="btn-group">
                        <a href="/api/products" class="btn btn-white">Shop Our Honey</a>
                        <a href="/about" class="btn btn-outline">Learn Our Story</a>
                    </div>
                </div>
            </div>
        </main>
    </body>
    </html>
    """

# =============================================================================
# API ROUTES
# =============================================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0.0'
    })

# -----------------------------------------------------------------------------
# Authentication Routes
# -----------------------------------------------------------------------------

@app.route('/api/auth/register', methods=['POST'])
@limiter.limit("5 per minute")
def register_user():
    """Register a new user"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['email', 'password', 'first_name', 'last_name']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Check if user already exists
        existing_user = User.query.filter_by(email=data['email'].lower()).first()
        if existing_user:
            return jsonify({'error': 'User already exists with this email'}), 409
        
        # Validate password strength
        password = data['password']
        if len(password) < 8:
            return jsonify({'error': 'Password must be at least 8 characters long'}), 400
        
        # Create new user
        user = User(
            email=data['email'].lower(),
            first_name=data['first_name'],
            last_name=data['last_name'],
            phone=data.get('phone', '')
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        # Set session
        session['user_id'] = user.id
        session['user_email'] = user.email
        
        return jsonify({
            'success': True,
            'message': 'User registered successfully',
            'user': user.to_dict(),
            'token': generate_auth_token(user.id)
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Registration error: {str(e)}")
        return jsonify({'error': 'Registration failed'}), 500

@app.route('/api/auth/login', methods=['POST'])
@limiter.limit("10 per minute")
def login_user():
    """Login user"""
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('email') or not data.get('password'):
            return jsonify({'error': 'Email and password are required'}), 400
        
        # Find user
        user = User.query.filter_by(email=data['email'].lower()).first()
        
        # Check credentials
        if not user or not user.check_password(data['password']):
            return jsonify({'error': 'Invalid email or password'}), 401
        
        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 403
        
        # Set session
        session['user_id'] = user.id
        session['user_email'] = user.email
        
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'user': user.to_dict(),
            'token': generate_auth_token(user.id)
        })
        
    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        return jsonify({'error': 'Login failed'}), 500

@app.route('/api/auth/logout', methods=['POST'])
def logout_user():
    """Logout user"""
    try:
        session.clear()
        return jsonify({'success': True, 'message': 'Logged out successfully'})
    except Exception as e:
        logger.error(f"Logout error: {str(e)}")
        return jsonify({'error': 'Logout failed'}), 500

@app.route('/api/auth/verify', methods=['GET'])
def verify_auth():
    """Verify authentication token/session"""
    try:
        user_id = session.get('user_id')
        # If no session, check for Bearer token
        if not user_id:
            auth_header = request.headers.get('Authorization')
            if auth_header and auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]
                user_id = verify_token(token)
                if user_id:
                    # Restore session
                    session['user_id'] = user_id
                    user = User.query.get(user_id)
                    if user:
                        session['user_email'] = user.email

        if not user_id:
            return jsonify({'valid': False, 'error': 'No active session'}), 401

        user = User.query.get(user_id)
        if not user or not user.is_active:
            session.clear()
            return jsonify({'valid': False, 'error': 'Invalid user'}), 401

        return jsonify({
            'valid': True,
            'user': user.to_dict()
        })
    except Exception as e:
        logger.error(f"Auth verification error: {str(e)}")
        return jsonify({'valid': False, 'error': 'Verification failed'}), 500


# Certification upload endpoint
@app.route('/api/certification/upload', methods=['POST'])
@admin_required
def upload_certification():
    """Upload a certification PDF (admin-only/signed-in users)"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Unauthorized'}), 401

        if 'pdf' not in request.files:
            return jsonify({'error': 'No file part'}), 400

        file = request.files['pdf']
        if not file or file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        filename = secure_filename(file.filename)
        if not filename.lower().endswith('.pdf'):
            return jsonify({'error': 'Only PDF files are allowed'}), 400

        # Ensure uploads folder exists
        upload_root = app.config.get('UPLOAD_FOLDER') or os.path.join('..', 'uploads')
        cert_dir = os.path.join(upload_root, 'certifications')
        os.makedirs(cert_dir, exist_ok=True)

        # Create unique filename to avoid collisions
        unique_name = f"{uuid.uuid4().hex}_{filename}"
        save_path = os.path.join(cert_dir, unique_name)
        file.save(save_path)

        # Build accessible URL (served by static route)
        file_url = f"/uploads/certifications/{unique_name}"

        # Persist a `latest.json` record
        try:
            latest = {
                'file_url': file_url,
                'uploaded_by': user_id,
                'created_at': datetime.utcnow().isoformat()
            }
            cert_meta_path = os.path.join(cert_dir, 'latest.json')
            with open(cert_meta_path, 'w') as f:
                import json
                json.dump(latest, f)
        except Exception as e:
            logger.error(f"Failed to write latest certification metadata: {e}")

        logger.info(f"User {user_id} uploaded certification: {file_url}")
        return jsonify({'success': True, 'file_url': file_url}), 200

    except Exception as e:
        logger.error(f"Certification upload error: {str(e)}")
        return jsonify({'error': 'Upload failed'}), 500

@app.route('/api/auth/profile', methods=['GET'])
def get_user_profile():
    """Get current user profile"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Not authenticated'}), 401
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        return jsonify({'user': user.to_dict()})
        
    except Exception as e:
        logger.error(f"Profile fetch error: {str(e)}")
        return jsonify({'error': 'Failed to fetch profile'}), 500

@app.route('/api/auth/profile', methods=['PUT'])
def update_user_profile():
    """Update user profile"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Not authenticated'}), 401
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        allowed_fields = ['first_name', 'last_name', 'phone']
        for field in allowed_fields:
            if field in data:
                setattr(user, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Profile updated successfully',
            'user': user.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Profile update error: {str(e)}")
        return jsonify({'error': 'Failed to update profile'}), 500


@app.route('/api/certification/latest', methods=['GET'])
def get_latest_certification():
    """Return the latest certification record (from latest.json)"""
    try:
        upload_root = app.config.get('UPLOAD_FOLDER') or os.path.join('..', 'uploads')
        cert_dir = os.path.join(upload_root, 'certifications')
        cert_meta_path = os.path.join(cert_dir, 'latest.json')
        if not os.path.exists(cert_meta_path):
            return jsonify({'found': False, 'message': 'No certification available'}), 404
        import json
        with open(cert_meta_path, 'r') as f:
            latest = json.load(f)
        return jsonify({'found': True, 'certification': latest}), 200
    except Exception as e:
        logger.error(f"Failed to fetch latest certification: {e}")
        return jsonify({'found': False, 'error': 'Failed to fetch certification'}), 500

@app.route('/api/auth/google', methods=['POST'])
@limiter.limit("10 per minute")
def google_oauth_login():
    """Handle Google OAuth login"""
    try:
        data = request.get_json()
        
        # Handle nested user_info structure from frontend
        if 'user_info' in data:
            user_data = data['user_info']
        else:
            user_data = data
            
        # Validate required fields from Google
        if not user_data.get('email'):
            return jsonify({'error': 'Email is required'}), 400
        
        email = user_data['email'].lower()
        
        # Check if user exists
        user = User.query.filter_by(email=email).first()
        
        if not user:
            # Create new user from Google data
            user = User(
                email=email,
                first_name=user_data.get('given_name', ''),
                last_name=user_data.get('family_name', ''),
                phone='',
                google_id=user_data.get('sub', '')
            )
            # Set a random password (won't be used for Google login)
            import secrets
            user.set_password(secrets.token_urlsafe(32))
            
            db.session.add(user)
            db.session.commit()
            
            logger.info(f"Created new user from Google OAuth: {email}")
        else:
            # Update Google ID if not set
            if not user.google_id and user_data.get('sub'):
                user.google_id = user_data.get('sub')
                db.session.commit()
        
        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 403
        
        # Set session
        session['user_id'] = user.id
        session['user_email'] = user.email
        
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'user': user.to_dict(),
            'token': generate_auth_token(user.id)
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Google OAuth error: {str(e)}")
        return jsonify({'error': 'Google authentication failed'}), 500

# -----------------------------------------------------------------------------
# Product Routes
# -----------------------------------------------------------------------------

@app.route('/api/products', methods=['GET'])
def get_products():
    """Get products with filtering and pagination"""
    try:
        # Get query parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 12, type=int), 100)
        category_id = request.args.get('category_id', type=int)
        search = request.args.get('search', '').strip()
        sort_by = request.args.get('sort', 'name')
        featured = request.args.get('featured', type=bool)
        min_price = request.args.get('min_price', type=float)
        max_price = request.args.get('max_price', type=float)
        
        # Build query
        query = Product.query.filter_by(is_active=True)
        
        # Apply filters
        if category_id:
            query = query.filter(Product.category_id == category_id)
        
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                db.or_(
                    Product.name.ilike(search_term),
                    Product.description.ilike(search_term),
                    Product.short_description.ilike(search_term)
                )
            )
        
        if featured is not None:
            query = query.filter(Product.is_featured == featured)
        
        if min_price is not None:
            query = query.filter(Product.price >= min_price)
        
        if max_price is not None:
            query = query.filter(Product.price <= max_price)
        
        # Apply sorting
        sort_options = {
            'name': Product.name,
            'price_asc': Product.price,
            'price_desc': Product.price.desc(),
            'created': Product.created_at.desc(),
            'featured': Product.is_featured.desc()
        }
        
        if sort_by in sort_options:
            query = query.order_by(sort_options[sort_by])
        
        # Paginate
        products = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        return jsonify({
            'products': [product.to_dict() for product in products.items],
            'pagination': {
                'page': products.page,
                'pages': products.pages,
                'per_page': products.per_page,
                'total': products.total,
                'has_next': products.has_next,
                'has_prev': products.has_prev
            }
        })
        
    except Exception as e:
        logger.error(f"Error fetching products: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'error': f'Failed to fetch products: {str(e)}'}), 500

@app.route('/api/products/<slug>', methods=['GET'])
def get_product_by_slug(slug):
    """Get single product by slug"""
    try:
        product = Product.query.filter_by(slug=slug, is_active=True).first()
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        return jsonify({
            'product': product.to_dict(include_reviews=True)
        })
        
    except Exception as e:
        logger.error(f"Error fetching product {slug}: {str(e)}")
        return jsonify({'error': 'Failed to fetch product'}), 500

@app.route('/api/products/<int:product_id>/reviews', methods=['POST'])
def add_product_review(product_id):
    """Add review for a product"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['rating', 'title', 'comment']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Validate rating
        rating = data.get('rating')
        if not isinstance(rating, int) or rating < 1 or rating > 5:
            return jsonify({'error': 'Rating must be between 1 and 5'}), 400
        
        # Check if product exists
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        # For now, create anonymous review (later integrate with user auth)
        review = Review(
            product_id=product_id,
            user_id=1,  # Default user ID for anonymous reviews
            rating=rating,
            title=data.get('title'),
            comment=data.get('comment')
        )
        
        db.session.add(review)
        db.session.commit()
        
        return jsonify({
            'message': 'Review added successfully',
            'review': review.to_dict()
        }), 201
        
    except Exception as e:
        logger.error(f"Error adding review: {str(e)}")
        return jsonify({'error': 'Failed to add review'}), 500

# -----------------------------------------------------------------------------
# Wishlist Routes
# -----------------------------------------------------------------------------

@app.route('/api/wishlist', methods=['GET'])
@login_required
def get_wishlist():
    """Get the current user's wishlist"""
    try:
        items = WishlistItem.query.filter_by(user_id=g.current_user.id).order_by(WishlistItem.created_at.desc()).all()
        return jsonify({'wishlist': [item.to_dict() for item in items]})
    except Exception as e:
        logger.error(f"Error fetching wishlist: {str(e)}")
        return jsonify({'error': 'Failed to fetch wishlist'}), 500

@app.route('/api/wishlist/add', methods=['POST'])
@login_required
def add_to_wishlist():
    """Add a product to the current user's wishlist"""
    try:
        data = request.get_json() or {}
        product_id = data.get('product_id')
        if not product_id:
            return jsonify({'error': 'product_id is required'}), 400

        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404

        existing = WishlistItem.query.filter_by(user_id=g.current_user.id, product_id=product_id).first()
        if existing:
            return jsonify({'message': 'Product already in wishlist', 'item': existing.to_dict()}), 200

        item = WishlistItem(user_id=g.current_user.id, product_id=product_id)
        db.session.add(item)
        db.session.commit()

        return jsonify({'message': 'Added to wishlist', 'item': item.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error adding to wishlist: {str(e)}")
        return jsonify({'error': 'Failed to add to wishlist'}), 500

@app.route('/api/wishlist/remove/<int:item_id>', methods=['DELETE'])
@login_required
def remove_from_wishlist(item_id):
    """Remove an item from the current user's wishlist"""
    try:
        item = WishlistItem.query.filter_by(id=item_id, user_id=g.current_user.id).first()
        if not item:
            return jsonify({'error': 'Wishlist item not found'}), 404

        db.session.delete(item)
        db.session.commit()

        return jsonify({'message': 'Removed from wishlist'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error removing from wishlist: {str(e)}")
        return jsonify({'error': 'Failed to remove from wishlist'}), 500

# -----------------------------------------------------------------------------
# Category Routes
# -----------------------------------------------------------------------------

@app.route('/api/categories', methods=['GET'])
def get_categories():
    """Get all product categories"""
    try:
        categories = Category.query.filter_by(is_active=True).order_by(Category.sort_order, Category.name).all()
        
        return jsonify({
            'categories': [category.to_dict() for category in categories]
        })
        
    except Exception as e:
        logger.error(f"Error fetching categories: {str(e)}")
        return jsonify({'error': 'Failed to fetch categories'}), 500

# -----------------------------------------------------------------------------
# Cart Routes
# -----------------------------------------------------------------------------

@app.route('/api/cart', methods=['GET'])
def get_cart():
    """Get current cart"""
    try:
        session_id = session.get('session_id', str(uuid.uuid4()))
        session['session_id'] = session_id
        
        cart = get_or_create_cart(session_id)
        
        return jsonify({
            'cart': cart.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error fetching cart: {str(e)}")
        return jsonify({'error': 'Failed to fetch cart'}), 500

@app.route('/api/cart/add', methods=['POST'])
def add_to_cart():
    """Add item to cart"""
    try:
        data = request.get_json()
        
        # Validate required fields
        if 'product_id' not in data or 'quantity' not in data:
            return jsonify({'error': 'Missing product_id or quantity'}), 400
        
        product_id = data['product_id']
        quantity = data['quantity']
        
        # Validate quantity
        if not isinstance(quantity, int) or quantity < 1:
            return jsonify({'error': 'Quantity must be a positive integer'}), 400
        
        # Check if product exists and is active
        product = Product.query.filter_by(id=product_id, is_active=True).first()
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        # Get variant information from request
        variant_sku = data.get('variant_sku')
        variant_name = data.get('variant_name')
        
        # Determine the correct price and stock based on variant
        item_price = product.price  # Default to product price
        available_stock = product.stock_quantity  # Default to product stock
        
        if (variant_sku or variant_name) and product.variants:
            # Find the matching variant and use its price and stock.
            # Primary match: sku. Fallback: weight/name (for legacy/bad data where sku is missing).
            matched_variant = None

            if variant_sku:
                for variant in product.variants:
                    if variant.get('sku') == variant_sku:
                        matched_variant = variant
                        break

            if not matched_variant and variant_name:
                wanted = str(variant_name).strip().lower()
                for variant in product.variants:
                    if str(variant.get('weight', '')).strip().lower() == wanted:
                        matched_variant = variant
                        break

            if not matched_variant:
                return jsonify({'error': 'Variant not found'}), 404

            item_price = matched_variant.get('price', product.price)
            available_stock = matched_variant.get('stock_quantity', product.stock_quantity)

            # Ensure we have some stable identifier for the cart item even if the variant lacks sku.
            if not variant_sku:
                variant_sku = matched_variant.get('sku')
            if not variant_sku:
                weight_part = str(matched_variant.get('weight') or variant_name or '').strip()
                variant_sku = f"{product.sku}-{weight_part}".replace(' ', '').upper()
        
        # Check stock availability
        if available_stock < quantity:
            return jsonify({'error': 'Insufficient stock'}), 400
        
        # Get or create cart
        session_id = session.get('session_id', str(uuid.uuid4()))
        session['session_id'] = session_id
        cart = get_or_create_cart(session_id)
        
        # Check if item already exists in cart (same product AND same variant)
        if variant_sku:
            existing_item = CartItem.query.filter_by(
                cart_id=cart.id, 
                product_id=product_id,
                variant_sku=variant_sku
            ).first()
        else:
            existing_item = CartItem.query.filter_by(cart_id=cart.id, product_id=product_id).first()
        
        if existing_item:
            # Update quantity
            new_quantity = existing_item.quantity + quantity
            if available_stock < new_quantity:
                return jsonify({'error': 'Insufficient stock'}), 400
            existing_item.quantity = new_quantity
        else:
            # Add new item
            cart_item = CartItem(
                cart_id=cart.id,
                product_id=product_id,
                quantity=quantity,
                price=item_price,
                variant_sku=variant_sku,
                variant_name=variant_name
            )
            db.session.add(cart_item)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Item added to cart',
            'cart': cart.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error adding to cart: {str(e)}")
        return jsonify({'error': 'Failed to add item to cart'}), 500

@app.route('/api/cart/update', methods=['PUT'])
def update_cart_item():
    """Update cart item quantity"""
    try:
        data = request.get_json()
        
        if 'item_id' not in data or 'quantity' not in data:
            return jsonify({'error': 'Missing item_id or quantity'}), 400
        
        item_id = data['item_id']
        quantity = data['quantity']
        
        # Validate quantity
        if not isinstance(quantity, int) or quantity < 0:
            return jsonify({'error': 'Quantity must be a non-negative integer'}), 400
        
        # Get cart item
        session_id = session.get('session_id')
        if not session_id:
            return jsonify({'error': 'No active cart session'}), 400
        
        cart = Cart.query.filter_by(session_id=session_id).first()
        if not cart:
            return jsonify({'error': 'Cart not found'}), 404
        
        cart_item = CartItem.query.filter_by(id=item_id, cart_id=cart.id).first()
        if not cart_item:
            return jsonify({'error': 'Cart item not found'}), 404
        
        if quantity == 0:
            # Remove item from cart
            db.session.delete(cart_item)
        else:
            # Check stock availability (respect variant stock if present)
            product = cart_item.product
            available_stock = product.stock_quantity

            if cart_item.variant_sku and getattr(product, 'variants', None):
                matched = False
                for variant in (product.variants or []):
                    if variant.get('sku') == cart_item.variant_sku:
                        available_stock = variant.get('stock_quantity', product.stock_quantity)
                        matched = True
                        break

                # Fallback for legacy/bad data (variants missing sku): match by stored variant_name/weight
                if (not matched) and cart_item.variant_name:
                    wanted = str(cart_item.variant_name).strip().lower()
                    for variant in (product.variants or []):
                        if str(variant.get('weight', '')).strip().lower() == wanted:
                            available_stock = variant.get('stock_quantity', product.stock_quantity)
                            break

            if available_stock < quantity:
                return jsonify({'error': 'Insufficient stock', 'available_stock': available_stock}), 400
            
            # Update quantity
            cart_item.quantity = quantity
        
        db.session.commit()
        
        return jsonify({
            'message': 'Cart updated successfully',
            'cart': cart.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error updating cart: {str(e)}")
        return jsonify({'error': 'Failed to update cart'}), 500

@app.route('/api/cart/remove/<int:item_id>', methods=['DELETE'])
def remove_from_cart(item_id):
    """Remove item from cart"""
    try:
        session_id = session.get('session_id')
        if not session_id:
            return jsonify({'error': 'No active cart session'}), 400
        
        cart = Cart.query.filter_by(session_id=session_id).first()
        if not cart:
            return jsonify({'error': 'Cart not found'}), 404
        
        cart_item = CartItem.query.filter_by(id=item_id, cart_id=cart.id).first()
        if not cart_item:
            return jsonify({'error': 'Cart item not found'}), 404
        
        db.session.delete(cart_item)
        db.session.commit()
        
        return jsonify({
            'message': 'Item removed from cart',
            'cart': cart.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error removing from cart: {str(e)}")
        return jsonify({'error': 'Failed to remove item from cart'}), 500

@app.route('/api/cart/clear', methods=['DELETE'])
def clear_cart():
    """Clear entire cart"""
    try:
        session_id = session.get('session_id')
        if not session_id:
            return jsonify({'error': 'No active cart session'}), 400
        
        cart = Cart.query.filter_by(session_id=session_id).first()
        if not cart:
            return jsonify({'error': 'Cart not found'}), 404
        
        CartItem.query.filter_by(cart_id=cart.id).delete()
        db.session.commit()
        
        return jsonify({
            'message': 'Cart cleared successfully',
            'cart': cart.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error clearing cart: {str(e)}")
        return jsonify({'error': 'Failed to clear cart'}), 500

# -----------------------------------------------------------------------------
# Promo Code Routes
# -----------------------------------------------------------------------------

@app.route('/api/promo/validate', methods=['POST'])
def validate_promo_code():
    """Validate promo code"""
    try:
        data = request.get_json()
        logger.info(f"Promo validation request: {data}")
        
        if 'code' not in data:
            return jsonify({'error': 'Missing promo code'}), 400
        
        code = data['code'].upper().strip()
        order_amount = data.get('order_amount', 0)
        
        logger.info(f"Looking for promo code: {code}, order amount: {order_amount}")
        
        promo = PromoCode.query.filter_by(code=code).first()
        
        if not promo:
            logger.warning(f"Promo code not found: {code}")
            # List all promo codes for debugging
            all_codes = PromoCode.query.all()
            logger.info(f"Available promo codes: {[p.code for p in all_codes]}")
            return jsonify({'error': 'Invalid promo code'}), 404
        
        logger.info(f"Found promo: {promo.code}, active: {promo.is_active}, expires: {promo.valid_until}")
        
        if not promo.is_valid(order_amount):
            logger.warning(f"Promo code validation failed for {code}")
            return jsonify({'error': 'Promo code is not valid or has expired'}), 400
        
        discount_amount = promo.calculate_discount(order_amount)
        logger.info(f"Promo code {code} validated successfully, discount: {discount_amount}")
        
        return jsonify({
            'valid': True,
            'promo': promo.to_dict(),
            'discount_amount': discount_amount
        })
        
    except Exception as e:
        logger.error(f"Error validating promo code: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'error': 'Failed to validate promo code'}), 500

# -----------------------------------------------------------------------------
# Carousel Routes
# -----------------------------------------------------------------------------

@app.route('/api/carousel', methods=['GET'])
def get_carousel_images():
    """Get all active carousel images"""
    try:
        images = CarouselImage.query.filter_by(is_active=True).order_by(CarouselImage.display_order).all()
        return jsonify({
            'success': True,
            'images': [img.to_dict() for img in images]
        })
    except Exception as e:
        logger.error(f"Error getting carousel images: {str(e)}")
        return jsonify({'error': 'Failed to get carousel images'}), 500

@app.route('/api/carousel', methods=['POST'])
@admin_required
def add_carousel_image():
    """Add new carousel image"""
    try:
        data = request.get_json()
        
        if 'image_url' not in data:
            return jsonify({'error': 'Missing image_url'}), 400
        
        # Get the highest display_order and add 1
        max_order = db.session.query(db.func.max(CarouselImage.display_order)).scalar() or 0
        
        carousel_image = CarouselImage(
            image_url=data['image_url'],
            alt_text=data.get('alt_text', ''),
            display_order=max_order + 1,
            is_active=True
        )
        
        db.session.add(carousel_image)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'image': carousel_image.to_dict()
        }), 201
        
    except Exception as e:
        logger.error(f"Error adding carousel image: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to add carousel image'}), 500

@app.route('/api/carousel/<int:image_id>', methods=['DELETE'])
@admin_required
def delete_carousel_image(image_id):
    """Delete carousel image"""
    try:
        carousel_image = CarouselImage.query.get(image_id)
        
        if not carousel_image:
            return jsonify({'error': 'Carousel image not found'}), 404
        
        db.session.delete(carousel_image)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Carousel image deleted successfully'
        })
        
    except Exception as e:
        logger.error(f"Error deleting carousel image: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to delete carousel image'}), 500

@app.route('/api/carousel/<int:image_id>', methods=['PUT'])
@admin_required
def update_carousel_image(image_id):
    """Update carousel image"""
    try:
        carousel_image = CarouselImage.query.get(image_id)
        
        if not carousel_image:
            return jsonify({'error': 'Carousel image not found'}), 404
        
        data = request.get_json()
        
        if 'image_url' in data:
            carousel_image.image_url = data['image_url']
        if 'alt_text' in data:
            carousel_image.alt_text = data['alt_text']
        if 'display_order' in data:
            carousel_image.display_order = data['display_order']
        if 'is_active' in data:
            carousel_image.is_active = data['is_active']
        
        carousel_image.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'image': carousel_image.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error updating carousel image: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to update carousel image'}), 500

@app.route('/api/carousel/upload', methods=['POST'])
@admin_required
def upload_carousel_image():
    """Upload carousel image file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Check file extension
        allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in allowed_extensions:
            return jsonify({'error': 'Invalid file type. Allowed: png, jpg, jpeg, gif, webp'}), 400
        
        # Secure the filename and save
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"carousel_{timestamp}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        file.save(filepath)
        
        # Create URL for the uploaded file
        image_url = f"/uploads/{filename}"
        
        return jsonify({
            'success': True,
            'image_url': image_url,
            'filename': filename
        }), 201
        
    except Exception as e:
        logger.error(f"Error uploading carousel image: {str(e)}")
        return jsonify({'error': 'Failed to upload image'}), 500

@app.route('/api/blog/upload', methods=['POST'])
@admin_required
def upload_blog_image():
    """Upload blog post image file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Check file extension
        allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in allowed_extensions:
            return jsonify({'error': 'Invalid file type. Allowed: png, jpg, jpeg, gif, webp'}), 400
        
        # Secure the filename and save
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"blog_{timestamp}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        file.save(filepath)
        
        # Create URL for the uploaded file
        image_url = f"/uploads/{filename}"
        
        return jsonify({
            'success': True,
            'image_url': image_url,
            'filename': filename
        }), 201
        
    except Exception as e:
        logger.error(f"Error uploading blog image: {str(e)}")
        return jsonify({'error': 'Failed to upload image'}), 500

@app.route('/api/product/upload', methods=['POST'])
@app.route('/api/admin/upload-image', methods=['POST'])
@admin_required
def upload_product_image():
    """Upload product image file"""
    try:
        # Accept both 'file' and 'image' form field names
        file = request.files.get('file') or request.files.get('image')
        
        if not file:
            return jsonify({'error': 'No file provided'}), 400
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Check file extension
        allowed_extensions = {'png', 'jpg', 'jpeg', 'webp'}
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in allowed_extensions:
            return jsonify({'error': 'Invalid file type. Allowed: png, jpg, jpeg, webp'}), 400
        
        # Check file size (max 5MB)
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > 5 * 1024 * 1024:  # 5MB in bytes
            return jsonify({'error': 'File size must be less than 5MB'}), 400
        
        # Secure the filename and save
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"product_{timestamp}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        file.save(filepath)
        
        # Create URL for the uploaded file
        image_url = f"/uploads/{filename}"
        
        logger.info(f"Product image uploaded: {filename}")
        
        return jsonify({
            'success': True,
            'url': image_url,
            'image_url': image_url,  # Support both field names
            'filename': filename
        }), 201
        
    except Exception as e:
        logger.error(f"Error uploading product image: {str(e)}")
        return jsonify({'error': 'Failed to upload image'}), 500

# -----------------------------------------------------------------------------
# Order Routes
# -----------------------------------------------------------------------------

@app.route('/api/orders', methods=['POST'])
def create_order():
    """Create new order from cart"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['email', 'shipping_address', 'payment_method']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Get cart
        session_id = session.get('session_id')
        if not session_id:
            return jsonify({'error': 'No active cart session'}), 400
        
        cart = Cart.query.filter_by(session_id=session_id).first()
        if not cart or not cart.items:
            return jsonify({'error': 'Cart is empty'}), 400
        
        # Validate stock availability
        for item in cart.items:
            if item.product.stock_quantity < item.quantity:
                return jsonify({'error': f'Insufficient stock for {item.product.name}'}), 400
        
        # Calculate totals
        subtotal = cart.subtotal
        shipping_method = data.get('shipping_method', 'standard')
        shipping_amount = calculate_shipping(subtotal, shipping_method)
        
        # Apply promo code if provided
        discount_amount = 0
        if 'promo_code' in data:
            promo = PromoCode.query.filter_by(code=data['promo_code'].upper()).first()
            if promo and promo.is_valid(subtotal):
                discount_amount = promo.calculate_discount(subtotal)
                promo.used_count += 1
        
        # Calculate tax (after discount)
        taxable_amount = subtotal - discount_amount
        tax_amount = calculate_tax(taxable_amount, data['shipping_address'].get('state', 'CA'))
        
        total_amount = taxable_amount + tax_amount + shipping_amount
        
        # Create order
        order = Order(
            order_number=Order.generate_order_number(),
            user_id=cart.user_id,
            email=data['email'],
            subtotal=subtotal,
            tax_amount=tax_amount,
            shipping_amount=shipping_amount,
            discount_amount=discount_amount,
            total_amount=total_amount,
            shipping_address=data['shipping_address'],
            billing_address=data.get('billing_address', data['shipping_address']),
            shipping_method=shipping_method,
            payment_method=data['payment_method']
        )
        
        db.session.add(order)
        db.session.flush()  # Get order ID
        
        # Create order items and update stock
        for cart_item in cart.items:
            order_item = OrderItem(
                order_id=order.id,
                product_id=cart_item.product_id,
                quantity=cart_item.quantity,
                price=cart_item.price,
                product_name=cart_item.product.name,
                product_sku=cart_item.product.sku
            )
            db.session.add(order_item)
            
            # Update stock
            cart_item.product.stock_quantity -= cart_item.quantity
        
        # Clear cart
        CartItem.query.filter_by(cart_id=cart.id).delete()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Order created successfully',
            'order': order.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating order: {str(e)}")
        return jsonify({'error': 'Failed to create order'}), 500

@app.route('/api/orders/<order_number>', methods=['GET'])
def get_order(order_number):
    """Get order by order number"""
    try:
        order = Order.query.filter_by(order_number=order_number).first()
        
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        return jsonify({
            'order': order.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error fetching order {order_number}: {str(e)}")
        return jsonify({'error': 'Failed to fetch order'}), 500

# -----------------------------------------------------------------------------
# Blog Routes
# -----------------------------------------------------------------------------

@app.route('/api/blog/posts', methods=['GET'])
def get_blog_posts():
    """Get blog posts with pagination"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 12, type=int), 50)
        tag = request.args.get('tag', '').strip()
        search = request.args.get('search', '').strip()
        
        # Build query
        query = BlogPost.query.filter_by(is_published=True)
        
        # Apply filters
        if tag:
            query = query.filter(BlogPost.tags.contains([tag]))
        
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                db.or_(
                    BlogPost.title.ilike(search_term),
                    BlogPost.content.ilike(search_term),
                    BlogPost.excerpt.ilike(search_term)
                )
            )
        
        # Order by published date
        query = query.order_by(BlogPost.published_at.desc())
        
        # Paginate
        posts = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        return jsonify({
            'posts': [post.to_dict() for post in posts.items],
            'pagination': {
                'page': posts.page,
                'pages': posts.pages,
                'per_page': posts.per_page,
                'total': posts.total,
                'has_next': posts.has_next,
                'has_prev': posts.has_prev
            }
        })
        
    except Exception as e:
        logger.error(f"Error fetching blog posts: {str(e)}")
        return jsonify({'error': 'Failed to fetch blog posts'}), 500

@app.route('/api/blog/posts/<slug>', methods=['GET'])
def get_blog_post(slug):
    """Get single blog post by slug"""
    try:
        post = BlogPost.query.filter_by(slug=slug, is_published=True).first()
        
        if not post:
            return jsonify({'error': 'Blog post not found'}), 404
        
        return jsonify({
            'post': post.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error fetching blog post {slug}: {str(e)}")
        return jsonify({'error': 'Failed to fetch blog post'}), 500

# -----------------------------------------------------------------------------
# Admin Blog Routes
# -----------------------------------------------------------------------------

@app.route('/api/admin/blog/posts', methods=['GET'])
@admin_required
def get_admin_blog_posts():
    """Get all blog posts for admin (including drafts)"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        status = request.args.get('status', 'all')  # 'all', 'published', 'draft'
        
        # Build query
        query = BlogPost.query
        
        if status == 'published':
            query = query.filter_by(is_published=True)
        elif status == 'draft':
            query = query.filter_by(is_published=False)
        
        # Order by creation date (newest first)
        query = query.order_by(BlogPost.created_at.desc())
        
        # Paginate
        posts = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        return jsonify({
            'posts': [post.to_dict() for post in posts.items],
            'pagination': {
                'page': posts.page,
                'pages': posts.pages,
                'per_page': posts.per_page,
                'total': posts.total,
                'has_next': posts.has_next,
                'has_prev': posts.has_prev
            }
        })
        
    except Exception as e:
        logger.error(f"Error fetching admin blog posts: {str(e)}")
        return jsonify({'error': 'Failed to fetch blog posts'}), 500

@app.route('/api/admin/blog/posts', methods=['POST'])
@admin_required
def create_blog_post():
    """Create a new blog post"""
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('title'):
            return jsonify({'error': 'Title is required'}), 400
        if not data.get('content'):
            return jsonify({'error': 'Content is required'}), 400
        
        # Generate slug from title
        from slugify import slugify
        slug = slugify(data['title'])
        
        # Ensure unique slug
        original_slug = slug
        counter = 1
        while BlogPost.query.filter_by(slug=slug).first():
            slug = f"{original_slug}-{counter}"
            counter += 1
        
        # Create post
        post = BlogPost(
            title=data['title'],
            slug=slug,
            excerpt=data.get('excerpt', ''),
            content=data['content'],
            author=data.get('author', 'Admin'),
            featured_image=data.get('featured_image'),
            tags=data.get('tags', []),
            is_published=data.get('is_published', False),
            published_at=datetime.utcnow() if data.get('is_published') else None,
            meta_title=data.get('meta_title'),
            meta_description=data.get('meta_description')
        )
        
        db.session.add(post)
        db.session.commit()
        
        return jsonify({
            'message': 'Blog post created successfully',
            'post': post.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating blog post: {str(e)}")
        return jsonify({'error': 'Failed to create blog post'}), 500

@app.route('/api/admin/blog/posts/<slug>', methods=['PUT'])
@admin_required
def update_blog_post(slug):
    """Update an existing blog post"""
    try:
        post = BlogPost.query.filter_by(slug=slug).first()
        if not post:
            return jsonify({'error': 'Blog post not found'}), 404
        
        data = request.get_json()
        
        # Update fields
        if 'title' in data:
            post.title = data['title']
            # Regenerate slug if title changed
            from slugify import slugify
            new_slug = slugify(data['title'])
            if new_slug != post.slug:
                original_slug = new_slug
                counter = 1
                while BlogPost.query.filter(BlogPost.slug == new_slug, BlogPost.id != post.id).first():
                    new_slug = f"{original_slug}-{counter}"
                    counter += 1
                post.slug = new_slug
        
        if 'excerpt' in data:
            post.excerpt = data['excerpt']
        if 'content' in data:
            post.content = data['content']
        if 'author' in data:
            post.author = data['author']
        if 'featured_image' in data:
            post.featured_image = data['featured_image']
        if 'tags' in data:
            post.tags = data['tags']
        if 'is_published' in data:
            post.is_published = data['is_published']
            if data['is_published'] and not post.published_at:
                post.published_at = datetime.utcnow()
        if 'meta_title' in data:
            post.meta_title = data['meta_title']
        if 'meta_description' in data:
            post.meta_description = data['meta_description']
        
        post.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'message': 'Blog post updated successfully',
            'post': post.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating blog post {slug}: {str(e)}")
        return jsonify({'error': 'Failed to update blog post'}), 500

@app.route('/api/admin/blog/posts/<slug>', methods=['DELETE'])
@admin_required
def delete_blog_post(slug):
    """Delete a blog post"""
    try:
        post = BlogPost.query.filter_by(slug=slug).first()
        if not post:
            return jsonify({'error': 'Blog post not found'}), 404
        
        db.session.delete(post)
        db.session.commit()
        
        return jsonify({
            'message': 'Blog post deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting blog post {slug}: {str(e)}")
        return jsonify({'error': 'Failed to delete blog post'}), 500

# -----------------------------------------------------------------------------
# Admin Routes
# -----------------------------------------------------------------------------

@app.route('/api/admin/stats', methods=['GET'])
@admin_required
def get_admin_stats():
    """Get admin dashboard statistics"""
    try:
        
        # Calculate statistics
        total_products = Product.query.filter_by(is_active=True).count()
        total_orders = Order.query.count()
        total_users = User.query.filter_by(is_active=True).count()
        
        # Revenue statistics
        total_revenue = db.session.query(db.func.sum(Order.total_amount)).scalar() or 0
        
        # Recent orders
        recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
        
        # Low stock products
        low_stock_products = Product.query.filter(
            Product.stock_quantity <= Product.low_stock_threshold,
            Product.is_active == True
        ).all()
        
        # Monthly revenue (last 12 months)
        monthly_revenue = []
        for i in range(12):
            month_start = datetime.utcnow().replace(day=1) - timedelta(days=30*i)
            month_end = month_start + timedelta(days=30)
            
            revenue = db.session.query(db.func.sum(Order.total_amount)).filter(
                Order.created_at >= month_start,
                Order.created_at < month_end
            ).scalar() or 0
            
            monthly_revenue.append({
                'month': month_start.strftime('%B %Y'),
                'revenue': float(revenue)
            })
        
        return jsonify({
            'stats': {
                'total_products': total_products,
                'total_orders': total_orders,
                'total_users': total_users,
                'total_revenue': float(total_revenue),
                'avg_order_value': float(total_revenue / total_orders) if total_orders > 0 else 0
            },
            'recent_orders': [order.to_dict() for order in recent_orders],
            'low_stock_products': [product.to_dict() for product in low_stock_products],
            'monthly_revenue': monthly_revenue
        })
        
    except Exception as e:
        logger.error(f"Admin stats error: {str(e)}")
        return jsonify({'error': 'Failed to fetch admin statistics'}), 500

@app.route('/api/transactions', methods=['GET', 'POST'])
@admin_required
def handle_transactions():
    """Handle transactions (orders) for admin dashboard"""
    if request.method == 'GET':
        try:
            start_date_str = request.args.get('start_date')
            end_date_str = request.args.get('end_date')
            
            query = Order.query.filter(
                ~Order.status.in_(['payment_pending', 'payment_failed'])
            )
            
            if start_date_str:
                # Handle JS toISOString() which might include Z
                start_date_str = start_date_str.replace('Z', '+00:00')
                try:
                    start_date = datetime.fromisoformat(start_date_str)
                    query = query.filter(Order.created_at >= start_date)
                except ValueError:
                    pass # Ignore invalid date
            
            if end_date_str:
                end_date_str = end_date_str.replace('Z', '+00:00')
                try:
                    end_date = datetime.fromisoformat(end_date_str)
                    query = query.filter(Order.created_at <= end_date)
                except ValueError:
                    pass
                
            # Sort by date desc
            orders = query.order_by(Order.created_at.desc()).all()
            
            transactions = []
            for order in orders:
                # Determine customer name
                customer_name = "Guest"
                if order.shipping_address and isinstance(order.shipping_address, dict):
                    # Cart sends 'name'; manual entries use 'first_name'/'last_name'
                    full_name = order.shipping_address.get('name', '')
                    if full_name:
                        customer_name = full_name.strip()
                    else:
                        fname = order.shipping_address.get('first_name', '')
                        lname = order.shipping_address.get('last_name', '')
                        if fname or lname:
                            customer_name = f"{fname} {lname}".strip()
                elif order.user:
                    customer_name = f"{order.user.first_name} {order.user.last_name}"
                
                # Determine items string
                items_list = []
                if order.items:
                    for item in order.items:
                        items_list.append(f"{item.quantity}x {item.product_name}")
                items_str = ", ".join(items_list)
                
                # Determine type (manual vs online)
                t_type = 'online'
                if order.payment_method in ['Cash', 'Manual', 'POS']:
                    t_type = 'manual'
                
                # Determine status for frontend
                status = 'pending'
                if order.status in ['delivered', 'shipped', 'completed', 'attended']:
                    status = 'attended'
                
                # Format address
                address_str = ""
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
                    address_str = ", ".join([p for p in addr_parts if p])

                # Extract phone number (from cart shipping info or manual entry)
                phone_str = ""
                if order.shipping_address and isinstance(order.shipping_address, dict):
                    phone_str = (
                        order.shipping_address.get('phone')
                        or order.shipping_address.get('mobile')
                        or order.shipping_address.get('phone_number')
                        or ""
                    )
                if not phone_str and getattr(order, 'user', None) is not None:
                    phone_str = getattr(order.user, 'phone', '') or phone_str
                
                # Determine weight class
                weight_class = "—"
                if t_type == 'manual':
                    # For manual transactions, we stored weight class in the first item's SKU
                    if order.items and order.items[0].product_sku:
                        weight_class = order.items[0].product_sku
                        if weight_class == 'MANUAL': # Fallback if not set
                            weight_class = "—"
                else:
                    # For online orders, first check stored shipping_weight_grams
                    stored_weight = None
                    if order.shipping_address and isinstance(order.shipping_address, dict):
                        stored_weight = order.shipping_address.get('shipping_weight_grams')
                    if stored_weight and float(stored_weight) > 0:
                        w = float(stored_weight)
                        if w >= 1000:
                            weight_class = f"{w/1000:g}KG"
                        else:
                            weight_class = f"{w:g}G"
                    else:
                        # Fallback: derive from products
                        weights = []
                        if order.items:
                            for item in order.items:
                                prod = Product.query.get(item.product_id)
                                if prod and prod.weight:
                                    w = prod.weight
                                    if w >= 1000:
                                        weights.append(f"{w/1000:g}KG")
                                    else:
                                        weights.append(f"{w:g}G")
                        if weights:
                            weight_class = ", ".join(set(weights))
                
                transactions.append({
                    'id': order.order_number,
                    'customerName': customer_name,
                    'customerEmail': order.email,
                    'phone': phone_str,
                    'items': items_str,
                    'weightClass': weight_class,
                    'total': float(order.total_amount),
                    'date': order.created_at.isoformat() + 'Z',
                    'status': status,
                    'type': t_type,
                    'paymentMethod': order.payment_method,
                    'attendedDate': (order.updated_at.isoformat() + 'Z') if status == 'attended' else None,
                    'address': address_str
                })
                
            return jsonify({'transactions': transactions})
            
        except Exception as e:
            logger.error(f"Error fetching transactions: {str(e)}")
            return jsonify({'error': str(e)}), 500

    elif request.method == 'POST':
        try:
            data = request.get_json()
            
            # Create new order - use current IST time as default
            order_date = datetime.now()  # Use local server time (IST)
            if data.get('date'):
                try:
                    # Parse date string without timezone conversion
                    date_str = data.get('date')
                    # Remove timezone info if present
                    date_str = date_str.replace('Z', '').replace('+00:00', '')
                    
                    # If date doesn't have time component, add current time
                    if 'T' not in date_str:
                        # Date only (e.g., "2026-01-02"), add current time
                        current_time = datetime.now().strftime('%H:%M:%S')
                        date_str = f"{date_str}T{current_time}"
                        logger.info(f"Date without time detected, adding current time: {date_str}")
                    elif date_str.endswith('T00:00:00') or date_str.endswith('T00:00'):
                        # Midnight time, replace with current time
                        current_time = datetime.now().strftime('%H:%M:%S')
                        date_str = date_str.split('T')[0] + f'T{current_time}'
                        logger.info(f"Midnight time detected, replacing with current time: {date_str}")
                    
                    # Parse as naive datetime (local time)
                    order_date = datetime.fromisoformat(date_str)
                except ValueError as e:
                    logger.error(f"Error parsing date: {e}")
                    pass

            order = Order(
                order_number=data.get('id') or Order.generate_order_number(),
                email=data.get('customerEmail') or 'manual@transaction.local',
                status='pending', # Manual transactions start as pending (Unattended)
                subtotal=data.get('total', 0),
                total_amount=data.get('total', 0),
                payment_method=data.get('paymentMethod', 'Cash'),
                created_at=order_date,
                payment_reference=data.get('notes'),
                shipping_address={
                    'first_name': data.get('customerName', 'Guest'),
                    'last_name': '',
                    'email': data.get('customerEmail'),
                    'phone': data.get('phone') or '',
                    'address_line_1': data.get('address', '')
                }
            )
            
            db.session.add(order)
            db.session.flush() # Get ID
            
            # Add item
            if data.get('items'):
                # Use weight class as SKU for manual transactions
                weight_sku = data.get('weightClass') or 'MANUAL'
                
                item = OrderItem(
                    order_id=order.id,
                    product_name=data.get('items'),
                    quantity=1,
                    price=data.get('total', 0),
                    # total=data.get('total', 0), # Removed invalid argument
                    product_id=1, # Placeholder product ID for manual transactions
                    product_sku=weight_sku # Store weight class here
                )
                db.session.add(item)
            
            db.session.commit()
            
            return jsonify({'message': 'Transaction created successfully', 'id': order.order_number}), 201
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error creating transaction: {str(e)}")
            return jsonify({'error': str(e)}), 500

@app.route('/api/transactions/<order_id>/attend', methods=['PUT'])
@admin_required
def mark_transaction_attended(order_id):
    """Mark a transaction as attended"""
    try:
            
        order = Order.query.filter_by(order_number=order_id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
            
        order.status = 'attended'
        order.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Transaction marked as attended'})
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error marking transaction as attended: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/transactions/<order_id>/status', methods=['PUT'])
@admin_required
def update_transaction_status(order_id):
    """Update a transaction between pending and attended for the admin dashboard."""
    try:
        data = request.get_json(silent=True) or {}
        status = (data.get('status') or '').strip().lower()

        if status not in ['pending', 'attended']:
            return jsonify({'error': 'Invalid transaction status'}), 400

        order = Order.query.filter_by(order_number=order_id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404

        order.status = status
        order.updated_at = datetime.utcnow()

        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'Transaction marked as {status}',
            'status': status
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating transaction status: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/transactions/<order_id>', methods=['DELETE'])
@admin_required
def delete_transaction(order_id):
    """Delete a transaction by order ID"""
    try:
            
        order = Order.query.filter_by(order_number=order_id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        # Delete associated order items first
        for item in order.items:
            db.session.delete(item)
        
        # Delete the order
        db.session.delete(order)
        db.session.commit()
        
        logger.info(f"Transaction {order_id} deleted successfully")
        return jsonify({'success': True, 'message': 'Transaction deleted successfully'})
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting transaction: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/transactions/stats', methods=['GET'])
@admin_required
def get_transaction_stats():
    """Get transaction statistics for date range"""
    try:
            
        start_date_str = request.args.get('start_date')
        end_date_str = request.args.get('end_date')
        
        query = Order.query
        
        if start_date_str:
            start_date_str = start_date_str.replace('Z', '+00:00')
            try:
                start_date = datetime.fromisoformat(start_date_str)
                query = query.filter(Order.created_at >= start_date)
            except ValueError:
                pass
        
        if end_date_str:
            end_date_str = end_date_str.replace('Z', '+00:00')
            try:
                end_date = datetime.fromisoformat(end_date_str)
                query = query.filter(Order.created_at <= end_date)
            except ValueError:
                pass
                
        orders = query.all()
        
        total_orders = len(orders)
        total_revenue = sum(float(o.total_amount) for o in orders)
        pending_orders = sum(1 for o in orders if o.status == 'pending')
        attended_orders = sum(1 for o in orders if o.status in ['delivered', 'shipped', 'completed', 'attended'])
        
        return jsonify({
            'total_orders': total_orders,
            'total_revenue': total_revenue,
            'pending_orders': pending_orders,
            'attended_orders': attended_orders
        })
        
    except Exception as e:
        logger.error(f"Error fetching transaction stats: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/transactions/send-unattended-notification', methods=['POST'])
@admin_required
def send_unattended_notification():
    """Send email notification for unattended orders"""
    try:
        data = request.get_json() or {}

        if 'orders' not in data:
            return jsonify({'error': 'Orders data required'}), 400

        orders = data.get('orders') or []
        if not isinstance(orders, list):
            return jsonify({'error': 'Orders must be a list'}), 400

        if not orders:
            return jsonify({'message': 'No unattended orders to notify', 'sent': False}), 200

        email = _build_unattended_orders_email(
            orders,
            subject=f"🔔 Ecomom Honey - {len(orders)} Unattended Order(s) Alert"
        )
        # Collect order numbers from the batch
        order_nums = ', '.join(str(o.get('id', o.get('order_number', ''))) for o in orders if o.get('id') or o.get('order_number'))
        success = send_email_notification(email['subject'], email['html'], order_number=order_nums or None)

        if success:
            logger.info(f"Unattended orders notification sent successfully for {len(orders)} orders")
            return jsonify({
                'success': True,
                'message': f'Email notification sent successfully for {len(orders)} unattended orders',
                'sent': True,
                'count': len(orders)
            })

        return jsonify({
            'success': False,
            'message': 'Failed to send email notification',
            'sent': False
        }), 500

    except Exception as e:
        logger.error(f"Error sending unattended notification: {str(e)}")
        return jsonify({'error': str(e), 'sent': False}), 500


@app.route('/api/email-history', methods=['GET'])
def get_email_history():
    """Return logged email history, newest first — only for confirmed orders"""
    try:
        # Get order numbers visible on transactions page (not payment_pending/failed)
        visible_orders = {o.order_number for o in Order.query.filter(
            ~Order.status.in_(['payment_pending', 'payment_failed'])
        ).all()}

        logs = EmailLog.query.order_by(EmailLog.sent_at.desc()).limit(200).all()
        filtered = []
        for l in logs:
            if not l.order_number:
                # Skip entries with no order_number (can't verify)
                continue
            # Check if ANY order number in the (possibly comma-separated) list is visible
            nums = [n.strip() for n in l.order_number.split(',')]
            if any(n in visible_orders for n in nums):
                filtered.append(l.to_dict())
        return jsonify({'emails': filtered})
    except Exception as e:
        logger.error(f"Error fetching email history: {str(e)}")
        return jsonify({'emails': [], 'error': str(e)}), 500


@app.route('/api/health/email', methods=['GET'])
def get_email_health():
    """Report the health of the outbound email pipeline based on EmailLog history.

    Intended to be polled by an external uptime checker (UptimeRobot,
    healthchecks.io, etc.) so a broken SMTP credential pages a human instead
    of only ever showing up in this DB table.
    """
    try:
        last_sent = EmailLog.query.filter_by(status='sent').order_by(EmailLog.sent_at.desc()).first()
        last_attempt = EmailLog.query.order_by(EmailLog.sent_at.desc()).first()

        cutoff = datetime.utcnow() - timedelta(hours=24)
        recent_logs = EmailLog.query.filter(EmailLog.sent_at >= cutoff).order_by(EmailLog.sent_at.desc()).all()
        failures_last_24h = sum(1 for l in recent_logs if l.status == 'failed')
        attempts_last_24h = len(recent_logs)

        # Unhealthy if: no attempts ever, OR there were attempts in the last 24h
        # and every single one of them failed.
        healthy = last_attempt is not None and not (
            attempts_last_24h > 0 and failures_last_24h == attempts_last_24h
        )

        return jsonify({
            'healthy': healthy,
            'last_sent_at': last_sent.sent_at.isoformat() + 'Z' if last_sent and last_sent.sent_at else None,
            'last_status': last_attempt.status if last_attempt else None,
            'last_attempt_at': last_attempt.sent_at.isoformat() + 'Z' if last_attempt and last_attempt.sent_at else None,
            'failures_last_24h': failures_last_24h,
            'attempts_last_24h': attempts_last_24h,
        })
    except Exception as e:
        logger.error(f"Error computing email health: {str(e)}")
        return jsonify({'healthy': False, 'error': str(e)}), 500


@app.route('/api/admin/orders', methods=['GET'])
@admin_required
def get_admin_orders():
    """Get orders for admin management"""
    try:
        
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        status = request.args.get('status')
        search = request.args.get('search', '').strip()
        
        # Build query
        query = Order.query
        
        # Apply filters
        if status:
            query = query.filter(Order.status == status)
        
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                db.or_(
                    Order.order_number.ilike(search_term),
                    Order.email.ilike(search_term)
                )
            )
        
        # Order by creation date
        query = query.order_by(Order.created_at.desc())
        
        # Paginate
        orders = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        return jsonify({
            'orders': [order.to_dict() for order in orders.items],
            'pagination': {
                'page': orders.page,
                'pages': orders.pages,
                'per_page': orders.per_page,
                'total': orders.total,
                'has_next': orders.has_next,
                'has_prev': orders.has_prev
            }
        })
        
    except Exception as e:
        logger.error(f"Admin orders error: {str(e)}")
        return jsonify({'error': 'Failed to fetch orders'}), 500

@app.route('/api/admin/orders/<int:order_id>/status', methods=['PUT'])
@admin_required
def update_order_status(order_id):
    """Update order status"""
    try:
        
        data = request.get_json()
        status = data.get('status')
        
        if status not in ['pending', 'processing', 'shipped', 'delivered', 'cancelled']:
            return jsonify({'error': 'Invalid status'}), 400
        
        order = Order.query.get(order_id)
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        order.status = status
        order.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Order status updated to {status}',
            'order': order.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Order status update error: {str(e)}")
        return jsonify({'error': 'Failed to update order status'}), 500

@app.route('/api/admin/orders/<int:order_id>/refund', methods=['POST'])
@admin_required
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
            'order': order.to_dict()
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

def _derive_customer_name(order):
    """Determine a display name for an order's customer (same logic as /api/transactions)"""
    if order.shipping_address and isinstance(order.shipping_address, dict):
        full_name = order.shipping_address.get('name', '')
        if full_name:
            return full_name.strip()
        fname = order.shipping_address.get('first_name', '')
        lname = order.shipping_address.get('last_name', '')
        if fname or lname:
            return f"{fname} {lname}".strip()
    if order.user:
        return f"{order.user.first_name} {order.user.last_name}"
    return "Guest"

@app.route('/api/admin/customers', methods=['GET'])
@admin_required
def get_admin_customers():
    """Get customer purchase history aggregated by email"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        search = request.args.get('search', '').strip().lower()

        orders = Order.query.order_by(Order.created_at.desc()).all()

        customers = {}
        for order in orders:
            key = (order.email or '').strip().lower()
            if not key:
                continue
            if search and search not in key:
                continue
            if key not in customers:
                customers[key] = {
                    'email': order.email,
                    'display_name': _derive_customer_name(order),
                    'total_orders': 0,
                    'completed_orders': 0,
                    'total_spent': 0.0,
                    'incomplete_count': 0,
                    'failed_count': 0,
                    'first_order_at': order.created_at,
                    'last_order_at': order.created_at,
                }
            c = customers[key]
            c['total_orders'] += 1
            if order.status == 'payment_pending':
                c['incomplete_count'] += 1
            elif order.status == 'payment_failed':
                c['failed_count'] += 1
            else:
                c['completed_orders'] += 1
                c['total_spent'] += float(order.total_amount)
            if order.created_at < c['first_order_at']:
                c['first_order_at'] = order.created_at
            if order.created_at > c['last_order_at']:
                c['last_order_at'] = order.created_at

        result = sorted(customers.values(), key=lambda c: c['last_order_at'], reverse=True)

        total = len(result)
        start = (page - 1) * per_page
        page_items = result[start:start + per_page]

        total_orders_all = sum(c['total_orders'] for c in result)
        stats = {
            'total_customers': total,
            'total_revenue': round(sum(c['total_spent'] for c in result), 2),
            'customers_with_incomplete': sum(1 for c in result if c['incomplete_count'] > 0),
            'avg_orders_per_customer': round(total_orders_all / total, 2) if total else 0
        }

        return jsonify({
            'stats': stats,
            'customers': [
                {
                    **c,
                    'total_spent': round(c['total_spent'], 2),
                    'first_order_at': c['first_order_at'].isoformat(),
                    'last_order_at': c['last_order_at'].isoformat()
                }
                for c in page_items
            ],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'pages': (total + per_page - 1) // per_page if total else 0,
                'has_next': start + per_page < total,
                'has_prev': page > 1
            }
        })

    except Exception as e:
        logger.error(f"Admin customers error: {str(e)}")
        return jsonify({'error': 'Failed to fetch customers'}), 500

@app.route('/api/admin/customers/detail', methods=['GET'])
@admin_required
def get_admin_customer_detail():
    """Get one customer's full purchase history by email"""
    try:
        email = request.args.get('email', '').strip()
        if not email:
            return jsonify({'error': 'email query parameter is required'}), 400

        orders = Order.query.filter(
            db.func.lower(Order.email) == email.lower()
        ).order_by(Order.created_at.desc()).all()

        if not orders:
            return jsonify({'error': 'Customer not found'}), 404

        completed_orders = [o for o in orders if o.status not in ('payment_pending', 'payment_failed')]
        incomplete_orders = [o for o in orders if o.status == 'payment_pending']
        failed_orders = [o for o in orders if o.status == 'payment_failed']

        total_spent = sum(float(o.total_amount) for o in completed_orders)

        return jsonify({
            'email': orders[0].email,
            'display_name': _derive_customer_name(orders[0]),
            'summary': {
                'total_orders': len(orders),
                'completed_count': len(completed_orders),
                'incomplete_count': len(incomplete_orders),
                'failed_count': len(failed_orders),
                'total_spent': round(total_spent, 2),
                'first_order_at': orders[-1].created_at.isoformat(),
                'last_order_at': orders[0].created_at.isoformat()
            },
            'completed_orders': [o.to_dict() for o in completed_orders],
            'incomplete_orders': [o.to_dict() for o in incomplete_orders],
            'failed_orders': [o.to_dict() for o in failed_orders]
        })

    except Exception as e:
        logger.error(f"Admin customer detail error: {str(e)}")
        return jsonify({'error': 'Failed to fetch customer detail'}), 500

@app.route('/api/admin/products', methods=['GET'])
@admin_required
def get_admin_products():
    """Get products for admin management"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        search = request.args.get('search', '').strip()
        
        # Build query (include inactive products for admin)
        query = Product.query
        
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                db.or_(
                    Product.name.ilike(search_term),
                    Product.sku.ilike(search_term)
                )
            )
        
        # Order by creation date
        query = query.order_by(Product.created_at.desc())
        
        # Paginate
        products = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        return jsonify({
            'products': [product.to_dict() for product in products.items],
            'pagination': {
                'page': products.page,
                'pages': products.pages,
                'per_page': products.per_page,
                'total': products.total,
                'has_next': products.has_next,
                'has_prev': products.has_prev
            }
        })
        
    except Exception as e:
        logger.error(f"Admin products error: {str(e)}")
        return jsonify({'error': 'Failed to fetch products'}), 500

@app.route('/api/admin/promo-codes/stats', methods=['GET'])
@admin_required
def get_promo_code_stats():
    """Get promo code statistics"""
    try:
        
        # Get all promo codes with usage stats
        promo_codes = PromoCode.query.all()
        
        total_codes = len(promo_codes)
        active_codes = sum(1 for code in promo_codes if code.is_active)
        total_uses = sum(code.used_count for code in promo_codes)
        
        # Calculate total discount given
        total_discount = 0
        for code in promo_codes:
            if code.discount_type == 'percentage':
                # This is a rough calculation - in a real system you'd track actual discount amounts
                avg_order_value = 50  # Assume average order value
                discount_per_use = (avg_order_value * code.discount_value / 100)
            else:
                discount_per_use = code.discount_value
            
            total_discount += discount_per_use * code.used_count
        
        return jsonify({
            'stats': {
                'total_codes': total_codes,
                'active_codes': active_codes,
                'total_uses': total_uses,
                'total_discount_given': round(total_discount, 2)
            },
            'promo_codes': [code.to_dict() for code in promo_codes]
        })
        
    except Exception as e:
        logger.error(f"Promo code stats error: {str(e)}")
        return jsonify({'error': 'Failed to fetch promo code statistics'}), 500

@app.route('/api/admin/promo-codes', methods=['POST'])
@admin_required
def create_promo_code():
    """Create new promo code"""
    try:
        
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['code', 'discount_type', 'discount_value']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Check if code already exists
        existing_code = PromoCode.query.filter_by(code=data['code'].upper()).first()
        if existing_code:
            return jsonify({'error': 'Promo code already exists'}), 409
        
        # Create promo code
        promo_code = PromoCode(
            code=data['code'].upper(),
            discount_type=data['discount_type'],
            discount_value=data['discount_value'],
            discount_cap=data.get('discount_cap'),
            minimum_order_amount=data.get('minimum_order_amount', 0),
            usage_limit=data.get('usage_limit'),
            is_active=data.get('is_active', True),
            valid_until=datetime.fromisoformat(data['expires_at']) if data.get('expires_at') else None
        )
        
        db.session.add(promo_code)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Promo code created successfully',
            'promo_code': promo_code.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Promo code creation error: {str(e)}")
        return jsonify({'error': 'Failed to create promo code'}), 500

@app.route('/api/admin/promo-codes/<int:promo_id>', methods=['PUT'])
@admin_required
def update_promo_code(promo_id):
    """Update existing promo code"""
    try:
        
        promo = PromoCode.query.get(promo_id)
        if not promo:
            return jsonify({'error': 'Promo code not found'}), 404
        
        data = request.get_json()
        
        # Check if code is being changed and if new code already exists
        if 'code' in data and data['code'].upper() != promo.code:
            existing_code = PromoCode.query.filter_by(code=data['code'].upper()).first()
            if existing_code:
                return jsonify({'error': 'Promo code already exists'}), 409
            promo.code = data['code'].upper()
        
        # Update fields
        if 'description' in data:
            promo.description = data['description']
        if 'discount_type' in data:
            promo.discount_type = data['discount_type']
        if 'discount_value' in data:
            promo.discount_value = data['discount_value']
        if 'discount_cap' in data:
            promo.discount_cap = data['discount_cap']
        if 'minimum_order_amount' in data:
            promo.minimum_order_amount = data['minimum_order_amount']
        if 'usage_limit' in data:
            promo.usage_limit = data['usage_limit']
        if 'is_active' in data:
            promo.is_active = data['is_active']
        if 'valid_until' in data:
            promo.valid_until = datetime.fromisoformat(data['valid_until']) if data['valid_until'] else None
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Promo code updated successfully',
            'promo_code': promo.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Promo code update error: {str(e)}")
        return jsonify({'error': 'Failed to update promo code'}), 500

@app.route('/api/admin/promo-codes/<int:promo_id>', methods=['DELETE'])
@admin_required
def delete_promo_code(promo_id):
    """Delete promo code"""
    try:
        
        promo = PromoCode.query.get(promo_id)
        if not promo:
            return jsonify({'error': 'Promo code not found'}), 404
        
        db.session.delete(promo)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Promo code deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Promo code deletion error: {str(e)}")
        return jsonify({'error': 'Failed to delete promo code'}), 500

@app.route('/api/admin/promo-codes', methods=['GET'])
@admin_required
def get_promo_codes():
    """Get all promo codes"""
    try:
        
        promo_codes = PromoCode.query.order_by(PromoCode.created_at.desc()).all()
        return jsonify({
            'promo_codes': [code.to_dict() for code in promo_codes]
        })
    except Exception as e:
        logger.error(f"Get promo codes error: {str(e)}")
        return jsonify({'error': 'Failed to fetch promo codes'}), 500


# =============================================================================
# GST (Site-wide setting)
# =============================================================================

@app.route('/api/gst', methods=['GET'])
def get_gst_rate_api():
    """Get the current GST rate (percentage)."""
    try:
        raw = get_site_setting('gst_rate', '0')
        try:
            rate = float(raw) if raw is not None else 0.0
        except Exception:
            rate = 0.0

        # Clamp to sane range
        if rate < 0:
            rate = 0.0
        if rate > 100:
            rate = 100.0

        return jsonify({'gst_rate': rate})
    except Exception as e:
        logger.error(f"Get GST rate error: {str(e)}")
        return jsonify({'error': 'Failed to fetch GST rate'}), 500


@app.route('/api/admin/gst', methods=['PUT'])
@admin_required
def update_gst_rate_api():
    """Update the GST rate (percentage)."""
    try:
        # Keep consistent with other admin endpoints (auth currently disabled in this backend).
        data = request.get_json() or {}
        if 'gst_rate' not in data:
            return jsonify({'error': 'gst_rate is required'}), 400

        try:
            rate = float(data.get('gst_rate'))
        except Exception:
            return jsonify({'error': 'gst_rate must be a number'}), 400

        if rate < 0 or rate > 100:
            return jsonify({'error': 'gst_rate must be between 0 and 100'}), 400

        set_site_setting('gst_rate', str(rate))
        return jsonify({'success': True, 'gst_rate': rate})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Update GST rate error: {str(e)}")
        return jsonify({'error': 'Failed to update GST rate'}), 500


# =============================================================================
# Shipping settings (Site-wide setting)
# =============================================================================

SHIPPING_REGIONS_SETTING_KEY = 'shipping_regions'
SHIPPING_COSTS_SETTING_KEY = 'shipping_costs'


def _parse_shipping_regions(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except Exception:
        return []
    if not isinstance(parsed, list):
        return []

    regions: List[str] = []
    seen = set()
    for item in parsed:
        if not isinstance(item, str):
            continue
        name = item.strip()
        if not name:
            continue
        if name in seen:
            continue
        seen.add(name)
        regions.append(name)
    return regions


def _parse_shipping_costs(raw: Optional[str]) -> Dict[str, float]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except Exception:
        return {}
    if not isinstance(parsed, dict):
        return {}

    cleaned: Dict[str, float] = {}
    for k, v in parsed.items():
        try:
            grams = int(k)
        except Exception:
            continue
        try:
            cost = float(v)
        except Exception:
            continue
        if grams <= 0:
            continue
        if grams % 250 != 0:
            continue
        if grams > 5000:
            continue
        if cost < 0:
            continue
        cleaned[str(grams)] = cost
    return cleaned


@app.route('/api/shipping-settings', methods=['GET'])
def get_shipping_settings_api():
    """Get shipping settings: enabled regions and weight slab costs."""
    try:
        regions_raw = get_site_setting(SHIPPING_REGIONS_SETTING_KEY, '[]')
        costs_raw = get_site_setting(SHIPPING_COSTS_SETTING_KEY, '{}')

        regions = _parse_shipping_regions(regions_raw)
        costs = _parse_shipping_costs(costs_raw)

        return jsonify({
            'regions': regions,
            'costs': costs
        })
    except Exception as e:
        logger.error(f"Get shipping settings error: {str(e)}")
        return jsonify({'error': 'Failed to fetch shipping settings'}), 500


@app.route('/api/admin/shipping-settings', methods=['PUT'])
@admin_required
def update_shipping_settings_api():
    """Update shipping settings: enabled regions and weight slab costs."""
    try:
        # Keep consistent with other admin endpoints (auth currently disabled in this backend).
        data = request.get_json() or {}

        regions_in = data.get('regions', [])
        costs_in = data.get('costs', {})

        if not isinstance(regions_in, list):
            return jsonify({'error': 'regions must be a list of strings'}), 400
        if not isinstance(costs_in, dict):
            return jsonify({'error': 'costs must be an object mapping grams to cost'}), 400

        # Validate and normalize regions
        regions: List[str] = []
        seen = set()
        for item in regions_in:
            if not isinstance(item, str):
                continue
            name = item.strip()
            if not name or name in seen:
                continue
            seen.add(name)
            regions.append(name)

        # Validate and normalize costs
        costs: Dict[str, float] = {}
        for k, v in costs_in.items():
            try:
                grams = int(k)
            except Exception:
                return jsonify({'error': 'cost keys must be integers (grams)'}), 400
            if grams <= 0 or grams % 250 != 0 or grams > 5000:
                return jsonify({'error': 'cost weight must be a multiple of 250g up to 5000g'}), 400

            try:
                cost = float(v)
            except Exception:
                return jsonify({'error': 'cost values must be numbers'}), 400
            if cost < 0:
                return jsonify({'error': 'cost values must be >= 0'}), 400
            costs[str(grams)] = cost

        set_site_setting(SHIPPING_REGIONS_SETTING_KEY, json.dumps(regions))
        set_site_setting(SHIPPING_COSTS_SETTING_KEY, json.dumps(costs))

        return jsonify({'success': True, 'regions': regions, 'costs': costs})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Update shipping settings error: {str(e)}")
        return jsonify({'error': 'Failed to update shipping settings'}), 500

@app.route('/api/admin/products', methods=['POST'])
@admin_required
def create_admin_product():
    """Create a new product"""
    try:
        data = request.get_json()
        app.logger.info(f"Received product data: {data}")
        
        # Validate required fields (SKU is now optional)
        required_fields = ['name', 'price']
        for field in required_fields:
            if field not in data or not data[field]:
                app.logger.error(f"Missing required field: {field}, data: {data}")
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Auto-generate SKU if not provided
        if not data.get('sku'):
            # Generate SKU from product name
            sku_base = data['name'].upper().replace(' ', '-').replace('•', '').replace('/', '-')
            sku_base = ''.join(c if c.isalnum() or c == '-' else '-' for c in sku_base)
            sku_base = '-'.join(filter(None, sku_base.split('-')))[:20]  # Limit to 20 chars
            
            # Ensure SKU is unique
            sku = sku_base
            counter = 1
            while Product.query.filter_by(sku=sku).first():
                sku = f"{sku_base}-{counter}"
                counter += 1
            data['sku'] = sku
        else:
            # Check if provided SKU already exists
            existing_product = Product.query.filter_by(sku=data['sku']).first()
            if existing_product:
                return jsonify({'error': 'Product with this SKU already exists'}), 409
        
        # Create slug from name and ensure uniqueness
        base_slug = data.get('slug', data['name'].lower().replace(' ', '-').replace('•', '').replace('/', '-'))
        # Remove any special characters and multiple dashes
        base_slug = ''.join(c if c.isalnum() or c == '-' else '-' for c in base_slug)
        base_slug = '-'.join(filter(None, base_slug.split('-')))  # Remove multiple dashes
        
        slug = base_slug
        counter = 1
        # Check if slug exists and increment until we find a unique one
        while Product.query.filter_by(slug=slug).first():
            slug = f"{base_slug}-{counter}"
            counter += 1
        
        # Create product
        product = Product(
            sku=data['sku'],
            name=data['name'],
            slug=slug,
            description=data.get('description', ''),
            short_description=data.get('short_description', ''),
            price=float(data['price']),
            compare_at_price=float(data.get('compare_at_price')) if data.get('compare_at_price') else None,
            category_id=int(data['category_id']) if data.get('category_id') else None,
            stock_quantity=int(data.get('stock_quantity')) if data.get('stock_quantity') else 0,
            weight=float(data.get('weight')) if data.get('weight') else None,
            image_url=data.get('image_url', ''),  # Add image_url support
            is_active=True,
            is_featured=data.get('is_featured', False),
            ingredients=data.get('ingredients', ''),
            shipping=data.get('shipping', ''),
            how_to_use_title=data.get('how_to_use_title', ''),
            how_to_use=data.get('how_to_use', ''),
            benefits_title=data.get('benefits_title', ''),
            thumbnails=data.get('thumbnails', []),
            feature_image=data.get('feature_image', ''),
            youtube_url=data.get('youtube_url', ''),
            youtube_title=data.get('youtube_title', ''),
            youtube_description=data.get('youtube_description', ''),
            benefits=data.get('benefits', []),
            faq=data.get('faq', []),
            variants=data.get('variants', [])  # Add variants support
        )
        
        db.session.add(product)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Product created successfully',
            'product': product.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Product creation error: {str(e)}")
        return jsonify({'error': f'Failed to create product: {str(e)}'}), 500

@app.route('/api/admin/products/<int:product_id>', methods=['PUT'])
@admin_required
def update_admin_product(product_id):
    """Update an existing product"""
    try:
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        data = request.get_json()
        
        # Update fields if provided
        if 'name' in data:
            product.name = data['name']
        if 'description' in data:
            product.description = data['description']
        if 'short_description' in data:
            product.short_description = data['short_description']
        if 'price' in data:
            product.price = float(data['price'])
        if 'compare_at_price' in data:
            product.compare_at_price = float(data['compare_at_price']) if data['compare_at_price'] else None
        if 'category_id' in data:
            product.category_id = int(data['category_id']) if data['category_id'] else None
        if 'stock_quantity' in data:
            product.stock_quantity = int(data['stock_quantity'])
        if 'weight' in data:
            product.weight = float(data['weight']) if data['weight'] else None
        if 'image_url' in data:
            product.image_url = data['image_url']
        if 'is_active' in data:
            product.is_active = bool(data['is_active'])
        if 'is_featured' in data:
            product.is_featured = bool(data['is_featured'])
        if 'variants' in data:
            product.variants = data['variants']  # Update variants
        
        # Product detail page fields
        if 'ingredients' in data:
            product.ingredients = data['ingredients']
        if 'shipping' in data:
            product.shipping = data['shipping']
        if 'how_to_use_title' in data:
            product.how_to_use_title = data['how_to_use_title']
        if 'how_to_use' in data:
            product.how_to_use = data['how_to_use']
        if 'benefits_title' in data:
            product.benefits_title = data['benefits_title']
        if 'thumbnails' in data:
            product.thumbnails = data['thumbnails']
        if 'feature_image' in data:
            product.feature_image = data['feature_image']
        if 'youtube_url' in data:
            product.youtube_url = data['youtube_url']
        if 'youtube_title' in data:
            product.youtube_title = data['youtube_title']
        if 'youtube_description' in data:
            product.youtube_description = data['youtube_description']
        if 'benefits' in data:
            product.benefits = data['benefits']
        if 'faq' in data:
            product.faq = data['faq']
        
        product.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Product updated successfully',
            'product': product.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Product update error: {str(e)}")
        return jsonify({'error': f'Failed to update product: {str(e)}'}), 500

@app.route('/api/admin/products/<int:product_id>', methods=['DELETE'])
@admin_required
def delete_admin_product(product_id):
    """Delete a product"""
    try:
        logger.info(f"DELETE request for product {product_id}")
        
        product = Product.query.get(product_id)
        if not product:
            logger.warning(f"Product {product_id} not found")
            return jsonify({'error': 'Product not found'}), 404
        
        # Soft delete - just mark as inactive
        product.is_active = False
        db.session.commit()
        
        logger.info(f"Product {product_id} ({product.name}) successfully deleted (soft delete)")
        
        return jsonify({
            'success': True,
            'message': 'Product deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Product deletion error: {str(e)}")
        return jsonify({'error': f'Failed to delete product: {str(e)}'}), 500
    """Adjust product stock quantity (admin only)"""
    try:
        
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        data = request.get_json()
        
        if 'stock_quantity' not in data:
            return jsonify({'error': 'stock_quantity is required'}), 400
        
        new_quantity = int(data['stock_quantity'])
        if new_quantity < 0:
            return jsonify({'error': 'Stock quantity cannot be negative'}), 400
        
        old_quantity = product.stock_quantity
        product.stock_quantity = new_quantity
        product.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Stock adjusted from {old_quantity} to {new_quantity}',
            'product': product.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Stock adjustment error: {str(e)}")
        return jsonify({'error': f'Failed to adjust stock: {str(e)}'}), 500

@app.route('/api/admin/categories', methods=['GET'])
@admin_required
def get_admin_categories():
    """Get all categories for admin management, including inactive ones"""
    try:
        categories = Category.query.order_by(Category.sort_order, Category.name).all()

        return jsonify({
            'categories': [category.to_dict() for category in categories]
        })

    except Exception as e:
        logger.error(f"Error fetching admin categories: {str(e)}")
        return jsonify({'error': 'Failed to fetch categories'}), 500

@app.route('/api/admin/categories', methods=['POST'])
@admin_required
def create_admin_category():
    """Create a new category"""
    try:
        data = request.get_json()
        
        if 'name' not in data or not data['name']:
            return jsonify({'error': 'Category name is required'}), 400
        
        # Create slug from name
        slug = data.get('slug', data['name'].lower().replace(' ', '-'))
        
        # Check if slug already exists
        existing_category = Category.query.filter_by(slug=slug).first()
        if existing_category:
            return jsonify({'error': 'Category with this name already exists'}), 409
        
        # Create category
        category = Category(
            name=data['name'],
            slug=slug,
            description=data.get('description', ''),
            is_active=data.get('is_active', True),
            sort_order=data.get('sort_order', 0)
        )
        
        db.session.add(category)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Category created successfully',
            'category': category.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Category creation error: {str(e)}")
        return jsonify({'error': f'Failed to create category: {str(e)}'}), 500

@app.route('/api/admin/categories/<int:category_id>', methods=['PUT'])
@admin_required
def update_admin_category(category_id):
    """Update an existing category"""
    try:
        category = Category.query.get(category_id)
        if not category:
            return jsonify({'error': 'Category not found'}), 404
        
        data = request.get_json()
        
        # Update fields if provided
        if 'name' in data:
            category.name = data['name']
        if 'description' in data:
            category.description = data['description']
        if 'is_active' in data:
            category.is_active = bool(data['is_active'])
        if 'sort_order' in data:
            category.sort_order = int(data['sort_order'])
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Category updated successfully',
            'category': category.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Category update error: {str(e)}")
        return jsonify({'error': f'Failed to update category: {str(e)}'}), 500

@app.route('/api/admin/categories/<int:category_id>', methods=['DELETE'])
@admin_required
def delete_admin_category(category_id):
    """Delete a category"""
    try:
        category = Category.query.get(category_id)
        if not category:
            return jsonify({'error': 'Category not found'}), 404
        
        # Check if category has products
        product_count = Product.query.filter_by(category_id=category_id, is_active=True).count()
        if product_count > 0:
            return jsonify({'error': f'Cannot delete category with {product_count} active products'}), 400
        
        # Soft delete - just mark as inactive
        category.is_active = False
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Category deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Category deletion error: {str(e)}")
        return jsonify({'error': f'Failed to delete category: {str(e)}'}), 500

# -----------------------------------------------------------------------------
# Contact Routes
# -----------------------------------------------------------------------------

@app.route('/api/contact', methods=['POST'])
@limiter.limit("5 per minute")
def submit_contact_message():
    """Handle contact form submissions by emailing the admin inbox"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Request body is required'}), 400

        required_fields = ['name', 'email', 'message']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field.capitalize()} is required'}), 400

        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, data['email']):
            return jsonify({'error': 'Invalid email format'}), 400

        email = _build_contact_message_email(data)
        sent = send_email_notification(email['subject'], email['html'])

        if sent:
            return jsonify({
                'success': True,
                'message': 'Thank you for your message! We will get back to you soon.'
            })
        return jsonify({'error': 'Failed to send message. Please try again later.'}), 500

    except Exception as e:
        logger.error(f"Contact form submission error: {str(e)}")
        return jsonify({'error': 'Failed to send message. Please try again later.'}), 500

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
            return jsonify({'error': 'Email is required'}), 400

        # Basic email validation
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return jsonify({'error': 'Invalid email format'}), 400

        logger.info(f"Newsletter subscription: {email}")

        return jsonify({
            'success': True,
            'message': 'Successfully subscribed to newsletter!'
        })

    except Exception as e:
        logger.error(f"Newsletter subscription error: {str(e)}")
        return jsonify({'error': 'Subscription failed'}), 500

# =============================================================================
# DATABASE INITIALIZATION AND SAMPLE DATA
# =============================================================================

def init_sample_data():
    """Initialize database with sample data"""
    
    # Create categories
    categories_data = [
        {
            'name': 'Wildflower Honey',
            'slug': 'wildflower-honey',
            'description': 'Pure wildflower honey from alpine meadows',
            'sort_order': 1
        },
        {
            'name': 'Single Blossom',
            'slug': 'single-blossom',
            'description': 'Honey from specific flower sources',
            'sort_order': 2
        },
        {
            'name': 'Raw Honey',
            'slug': 'raw-honey',
            'description': 'Unprocessed, pure raw honey',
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
            'name': 'Wildflower Honey',
            'slug': 'wildflower-honey-500g',
            'description': 'Pure, raw wildflower honey harvested from high-altitude alpine meadows. This golden treasure captures the essence of mountain wildflowers in every drop.',
            'short_description': 'Pure wildflower honey from alpine meadows.',
            'price': 64.99,
            'compare_at_price': 74.99,
            'weight': 500,
            'category': categories['wildflower-honey'],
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
            'description': 'Convenient squeeze bottle of our premium alpine honey. Perfect for tea, toast, and cooking.',
            'short_description': 'Convenient squeeze bottle honey.',
            'price': 24.99,
            'weight': 340,
            'volume': 355,
            'category': categories['wildflower-honey'],
            'stock_quantity': 75,
            'floral_notes': ['Mountain flowers', 'Herbs'],
            'harvest_location': 'Rocky Mountains',
            'harvest_altitude': 2000,
            'harvest_season': 'Late Summer',
            'certifications': ['Raw', 'Pure']
        },
        {
            'sku': 'clover-blossom-16oz',
            'name': 'Clover Blossom Honey',
            'slug': 'clover-blossom-honey-16oz',
            'description': 'Single-source clover blossom honey with a mild, sweet flavor profile. Perfect for everyday use.',
            'short_description': 'Mild, sweet clover honey.',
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
            'sku': 'lavender-honey-8oz',
            'name': 'Lavender Honey',
            'slug': 'lavender-honey-8oz',
            'description': 'Delicate lavender honey with floral notes and calming properties. A gourmet treat.',
            'short_description': 'Delicate lavender honey.',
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
            'sku': 'raw-honeycomb-12oz',
            'name': 'Raw Honeycomb',
            'slug': 'raw-honeycomb-12oz',
            'description': 'Pure honeycomb straight from the hive. Includes natural beeswax for the complete honey experience.',
            'short_description': 'Pure honeycomb with natural beeswax.',
            'price': 89.99,
            'weight': 340,
            'category': categories['raw-honey'],
            'stock_quantity': 20,
            'is_featured': True,
            'floral_notes': ['Pure honey', 'Beeswax', 'Natural'],
            'harvest_location': 'Mountain Apiaries',
            'harvest_season': 'Late Summer',
            'certifications': ['Raw', 'Unfiltered', 'Natural']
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
            'title': 'The Art of Beekeeping in Alpine Meadows',
            'slug': 'art-of-beekeeping-alpine-meadows',
            'excerpt': 'Discover the ancient craft of mountain beekeeping and how altitude affects honey quality.',
            'content': 'Beekeeping in alpine environments presents unique challenges and rewards...',
            'author': 'Sarah Mountain',
            'tags': ['beekeeping', 'alpine', 'craft'],
            'is_published': True,
            'published_at': datetime.utcnow() - timedelta(days=7)
        },
        {
            'title': 'Understanding Honey Crystallization',
            'slug': 'understanding-honey-crystallization',
            'excerpt': 'Why does honey crystallize and what does it mean for quality?',
            'content': 'Honey crystallization is a natural process that occurs when...',
            'author': 'Dr. Bee Expert',
            'tags': ['honey', 'science', 'education'],
            'is_published': True,
            'published_at': datetime.utcnow() - timedelta(days=14)
        },
        {
            'title': 'Seasonal Floral Notes in Mountain Honey',
            'slug': 'seasonal-floral-notes-mountain-honey',
            'excerpt': 'How different seasons create unique flavor profiles in our honey.',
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
            last_name='Customer'
        )
        default_user.set_password('password123')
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

@app.route('/static/<path:filename>')
def serve_static_files(filename):
    """Serve static files from the main project directory"""
    try:
        return send_from_directory('..', filename)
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

@app.route('/honeyCart.html')
def serve_cart_page():
    """Serve the shopping cart page (legacy)"""
    try:
        return send_from_directory('../frontend', 'honeyCart.html')
    except Exception as e:
        logger.error(f"Error serving cart page: {str(e)}")
        return jsonify({'error': 'Cart page not found'}), 404

@app.route('/honeyBlog.html')
def serve_blog_page():
    """Serve the blog page"""
    try:
        return send_from_directory('../frontend', 'honeyBlog.html')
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
# PHONEPE PAYMENT GATEWAY INTEGRATION (V2 API with OAuth)
# =============================================================================

# PhonePe Configuration - V2 API (OAuth-based)
PHONEPE_CLIENT_ID = os.environ.get('PHONEPE_CLIENT_ID')
PHONEPE_CLIENT_SECRET = os.environ.get('PHONEPE_CLIENT_SECRET')
PHONEPE_CLIENT_VERSION = os.environ.get('PHONEPE_CLIENT_VERSION', '1')

# Legacy V1 API Configuration (for backward compatibility)
PHONEPE_MERCHANT_ID = os.environ.get('PHONEPE_MERCHANT_ID')
PHONEPE_SALT_KEY = os.environ.get('PHONEPE_SALT_KEY')
PHONEPE_SALT_INDEX = os.environ.get('PHONEPE_SALT_INDEX', '1')

# PhonePe API URLs
# V2 API (OAuth): https://api.phonepe.com/apis/pg/checkout/v2/pay
# V1 API (legacy): https://api.phonepe.com/apis/pg/pg/v1/pay
PHONEPE_ENV = os.environ.get('PHONEPE_ENV', 'production')

if PHONEPE_ENV == 'sandbox':
    PHONEPE_BASE_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox'
    PHONEPE_AUTH_URL = 'https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token'
else:
    PHONEPE_BASE_URL = 'https://api.phonepe.com/apis/pg'
    PHONEPE_AUTH_URL = 'https://api.phonepe.com/apis/identity-manager/v1/oauth/token'

PHONEPE_WEBHOOK_USER = os.environ.get('PHONEPE_WEBHOOK_USER', 'ecomomadmin')
PHONEPE_WEBHOOK_PASS = os.environ.get('PHONEPE_WEBHOOK_PASS')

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
    'Handle Cash on Delivery order creation.'
    try:
        # Generate order ID
        transaction_id = order_id or f"COD{uuid.uuid4().hex[:12].upper()}"
        
        # Get order details from request
        order_details = data.get('order_details', {}) or {}
        items = order_details.get('items', [])
        email = data.get('email', 'guest@ecomom.in')

        # Get shipping info (cart.html sends it under order_details.shipping)
        shipping_info = data.get('shipping_info') or order_details.get('shipping') or {}

        # Preserve shipping_weight_grams inside shipping_address JSON
        swg = order_details.get('shipping_weight_grams')
        if swg and isinstance(shipping_info, dict):
            shipping_info['shipping_weight_grams'] = swg

        # Amounts (cart.html sends gst_amount + shipping_fee)
        try:
            gst_amount = float(order_details.get('gst_amount', 0) or 0)
        except Exception:
            gst_amount = 0.0
        try:
            shipping_fee = float(order_details.get('shipping_fee', 0) or 0)
        except Exception:
            shipping_fee = 0.0
        
        # Create order with COD payment method
        order = Order(
            order_number=transaction_id,
            email=email,
            status='confirmed',  # COD orders are confirmed immediately
            subtotal=order_details.get('subtotal', float(amount)),
            tax_amount=gst_amount,
            shipping_amount=shipping_fee,
            total_amount=float(order_details.get('total', float(amount))),
            payment_method='COD',
            payment_status='pending',  # Will be paid on delivery
            payment_reference=transaction_id,
            discount_amount=order_details.get('discount', 0),
            shipping_address=shipping_info if shipping_info else None
        )
        
        db.session.add(order)
        
        # Add order items
        for item in items:
            # Extract product details handling both flat and nested structures
            product_data = item.get('product')
            
            if product_data:
                # Nested structure (from CartItem)
                target_product_id = product_data.get('id')
                product_name = product_data.get('name', 'Product')
                # Use variant SKU if available, else product SKU
                product_sku = item.get('variant_sku') or product_data.get('sku', 'N/A')
            else:
                # Flat structure
                target_product_id = item.get('product_id') or item.get('id')
                product_name = item.get('name', 'Product')
                product_sku = item.get('sku', 'N/A')

            # Verify product exists in DB
            product = Product.query.get(target_product_id) if target_product_id else None
            final_product_id = product.id if product else None
            
            if not final_product_id:
                logger.warning(f"Product not found for item: {item}")
                # Skip this item or handle error? 
                # If we skip, the order total might be wrong.
                # But better than crashing.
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
        
        db.session.commit()
        
        logger.info(f"COD order created: {transaction_id} for ₹{amount}")
        
        return jsonify({
            'success': True,
            'payment_method': 'COD',
            'transactionId': transaction_id,
            'order_number': transaction_id,
            'message': 'Order placed successfully! Pay cash on delivery.'
        }), 200
        
    except Exception as e:
        logger.error(f"COD order creation error: {str(e)}")
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Failed to create COD order'}), 500

@app.route('/api/orders/cod', methods=['POST'])
def create_cod_order():
    'Create a Cash on Delivery order directly.'
    try:
        data = request.get_json()
        amount = data.get('amount')
        user_id = data.get('user_id', 'guest')
        order_id = data.get('order_id')
        
        if not amount:
            return jsonify({'success': False, 'error': 'Amount is required'}), 400
            
        return handle_cod_order(data, amount, user_id, order_id)
    except Exception as e:
        logger.error(f"COD endpoint error: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/payment/initiate', methods=['POST'])
@limiter.limit("20 per minute")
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
                "message": "Payment for Ecomom Honey Order",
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


@app.route('/api/payment/callback', methods=['GET', 'POST'])
def phonepe_callback():
    'Handle redirect callback from PhonePe after payment.'
    # User is redirected here after completing/canceling payment on PhonePe.
    try:
        transaction_id = request.args.get('txnId') or request.form.get('transactionId')
        
        if not transaction_id:
            logger.warning("Payment callback received without transaction ID")
            return redirect('https://ecomom.in/cart.html?status=error&message=missing_transaction')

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
            
            return redirect(f'https://ecomom.in/order-confirmation.html?order={transaction_id}&status=success')
        
        elif status_response.get('payment_status') == 'PAYMENT_PENDING':
            # Payment still pending
            if order:
                order.payment_status = 'pending'
                db.session.commit()
            return redirect(f'https://ecomom.in/cart.html?status=pending&txnId={transaction_id}')
        
        else:
            # Payment failed or cancelled
            if order:
                order.status = 'payment_failed'
                order.payment_status = 'failed'
                db.session.commit()
            
            error_code = status_response.get('code', 'UNKNOWN')
            return redirect(f'https://ecomom.in/cart.html?status=failed&error={error_code}')

    except Exception as e:
        logger.error(f"Payment callback error: {str(e)}")
        db.session.rollback()
        return redirect('https://ecomom.in/cart.html?status=error')

@app.route('/api/payment/webhook', methods=['POST'])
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
                        subject=f"🔔 Ecomom Honey - New Order Confirmed ({order.order_number})"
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

@app.route('/api/payment/status/<transaction_id>', methods=['GET'])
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
                        subject=f"🔔 Ecomom Honey - New Order Confirmed ({order.order_number})"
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
            response = send_from_directory(base_dir, filename)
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

if __name__ == '__main__':
    # Create database tables
    with app.app_context():
        db.create_all()
        init_sample_data()
    
    # Run the application
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_ENV') == 'development'
    
    logger.info(f"Starting Ecomom Honey Backend on port {port}")
    app.run(host='0.0.0.0', port=port, debug=debug)
