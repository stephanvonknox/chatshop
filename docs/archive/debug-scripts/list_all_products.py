
import sys
sys.path.append('/root/honey/backend')
from app import app, db, Product

with app.app_context():
    products = Product.query.all()
    print(f"Total products: {len(products)}")
    for p in products:
        print(f"'{p.name}' (slug: {p.slug}, active: {p.is_active})")
