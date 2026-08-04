from datetime import datetime

from extensions import db


class Category(db.Model):
    """Product category -- peer aggregate to Product in this feature (see
    architecture-new.md SS3.4). Anemic -- no methods."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    image_url = db.Column(db.String(255))
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)

    products = db.relationship('Product', backref='category', lazy=True)


class Product(db.Model):
    """Product -- peer aggregate to Category; Review is a 1:N child (cascade
    delete) owned here per SS12.1. Anemic -- no methods/properties; computed
    values (average_rating, stock flags, default_variant, ...) live in
    domains/product.py."""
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

    reviews = db.relationship('Review', backref='product', lazy=True, cascade='all, delete-orphan')
    cart_items = db.relationship('CartItem', backref='product', lazy=True)
    order_items = db.relationship('OrderItem', backref='product', lazy=True)
    wishlist_items = db.relationship('WishlistItem', backref='product', lazy=True, cascade='all, delete-orphan')


class Review(db.Model):
    """Product review -- 1:N child of Product (cascade delete), owned here
    per SS12.1. Anemic -- no methods."""
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    title = db.Column(db.String(200))
    comment = db.Column(db.Text)
    is_verified_purchase = db.Column(db.Boolean, default=False)
    is_approved = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
