
import sys
sys.path.append('/root/honey/backend')
from app import app, db, Product

with app.app_context():
    # Check if it exists first (maybe I missed it?)
    existing = Product.query.filter_by(slug='desi-cow-ghee').first()
    if existing:
        print(f"Product already exists: {existing.name}")
        # Ensure it's active
        existing.is_active = True
        db.session.commit()
        print("Set to active.")
    else:
        print("Creating Desi Cow Ghee...")
        p = Product(
            name='Desi Cow Ghee',
            slug='desi-cow-ghee',
            sku='GHEE-500',
            description='Pure, traditional Desi Cow Ghee made from A2 milk.',
            price=1500.00,
            stock_quantity=50,
            category_id=3, # Raw Honey (closest match for now)
            is_active=True,
            image_url='/static/images/ghee_placeholder.jpg' # Placeholder
        )
        db.session.add(p)
        db.session.commit()
        print(f"Created product with ID: {p.id}")
