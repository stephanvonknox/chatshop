
import sys
sys.path.append('/root/honey/backend')
from app import app, db, Category

with app.app_context():
    cats = Category.query.all()
    for c in cats:
        print(f"ID: {c.id}, Name: {c.name}")
