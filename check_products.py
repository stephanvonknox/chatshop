
from app import app, db, Product
import sys

sys.path.insert(0, '/root/honey/backend')

with app.app_context():
    products = Product.query.filter(Product.name.like('%Moringa%')).all()
    print("Found products:")
    for p in products:
        print(f"ID: {p.id}, Name: {p.name}, SKU: {p.sku}, Weight: {p.weight}, Stock: {p.stock_quantity}")
