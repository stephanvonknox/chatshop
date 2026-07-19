#!/usr/bin/env python3
"""One-off, idempotent setup for the 3 default product categories.

Creates 'Honey Varieties', 'Hair care', and 'Skin care' if they don't already
exist, then assigns every product with no category to 'Honey Varieties' (this
preserves the current Product_Listing_Page.html contents under that category).

Safe to run more than once - every step checks before writing.

Usage:
    cd backend && python scripts/seed_default_categories.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db, Category, Product  # noqa: E402

DEFAULT_CATEGORIES = [
    {'name': 'Honey Varieties', 'slug': 'honey-varieties', 'sort_order': 1},
    {'name': 'Hair care', 'slug': 'hair-care', 'sort_order': 2},
    {'name': 'Skin care', 'slug': 'skin-care', 'sort_order': 3},
]


def run():
    with app.app_context():
        honey_varieties = None
        for cat_data in DEFAULT_CATEGORIES:
            category = Category.query.filter_by(slug=cat_data['slug']).first()
            if not category:
                category = Category(**cat_data)
                db.session.add(category)
                db.session.flush()
                print(f"Created category: {cat_data['name']}")
            else:
                print(f"Category already exists: {cat_data['name']}")
            if cat_data['slug'] == 'honey-varieties':
                honey_varieties = category

        backfilled = Product.query.filter_by(category_id=None).update(
            {'category_id': honey_varieties.id}
        )
        db.session.commit()
        print(f"Assigned {backfilled} uncategorized product(s) to Honey Varieties")


if __name__ == '__main__':
    run()
