
import sys
import os

# Add backend to path
sys.path.append('/root/honey/backend')

from app import app, db, Product

with app.app_context():
    print("Searching for products with 'Ghee' in name...")
    products = Product.query.filter(Product.name.ilike('%Ghee%')).all()
    
    if not products:
        print("No products found matching 'Ghee'")
    
    for p in products:
        print(f"ID: {p.id}")
        print(f"Name: {p.name}")
        print(f"Slug: {p.slug}")
        print(f"Is Active: {p.is_active}")
        print("-" * 20)
