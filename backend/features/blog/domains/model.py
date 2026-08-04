from datetime import datetime

from extensions import db


class BlogPost(db.Model):
    """Blog post row -- anemic, no methods (see architecture-new.md SS6).
    Wire-shape serialization lives in adapters/model.py, not here."""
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
