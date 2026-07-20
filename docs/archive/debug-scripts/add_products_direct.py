#!/usr/bin/env python3
"""
Script to add products directly to the Ecomom database
"""

import sys
sys.path.insert(0, '/root/honey/backend')

from app import app, db, Product
from datetime import datetime

# Products to add
products_data = [
    {
        "name": "Moringa Hill Honey • 500g",
        "sku": "MORINGA-500",
        "slug": "moringa-hill-honey-500g",
        "price": 29.99,
        "compare_at_price": 34.99,
        "weight": 500,
        "stock_quantity": 150,
        "short_description": "Moringa Hill Honey மூரங்கை மலைத்தேன். Naturally rich in antioxidants and anti-inflammatory compounds.",
        "description": "Our Moringa Hill Honey is sourced during the annual flowering season of Moringa trees in the foothills of Kodaikanal, between February and March. Naturally rich in antioxidants and anti-inflammatory compounds, this honey is a wholesome superfood for daily wellness. Helps resolve fertility issues in both genders, treats arthritis and rheumatism, increases calcium level to strengthen bones. Suitable for children between ages 5 years and adults.",
        "category_id": 1,
        "is_featured": True,
        "is_active": True
    },
    {
        "name": "Jamun Honey • 500g",
        "sku": "JAMUN-500",
        "slug": "jamun-honey-500g",
        "price": 27.99,
        "compare_at_price": 32.99,
        "weight": 500,
        "stock_quantity": 120,
        "short_description": "Jamun honey is one of the rarest varieties, known for its uniquely mild bitter-sweet taste.",
        "description": "Jamun honey is one of the rarest varieties of honey in India, known for its uniquely mild bitter-sweet taste. Rich in iron and beneficial for diabetes management. Sourced from Jamun (Indian Blackberry) flowers, this dark amber honey has medicinal properties that support digestive health and boost immunity.",
        "category_id": 1,
        "is_featured": False,
        "is_active": True
    },
    {
        "name": "Bajra Hill Honey • 500g",
        "sku": "BAJRA-500",
        "slug": "bajra-hill-honey-500g",
        "price": 31.99,
        "compare_at_price": 36.99,
        "weight": 500,
        "stock_quantity": 140,
        "short_description": "Bajra Honey is carefully sourced from the Western Ghats. Boosts energy, supports digestion, rich in minerals.",
        "description": "Bajra Honey is carefully sourced from the Western Ghats where Bajra (Pearl Millet) flowers bloom. This unique honey variety boosts energy levels, supports healthy digestion, and is exceptionally rich in essential minerals. Known for its smooth texture and mild sweetness, it's perfect for those seeking heart-healthy natural sweeteners.",
        "category_id": 1,
        "is_featured": False,
        "is_active": True
    },
    {
        "name": "Small Bee Honey • 350g",
        "sku": "SMALLBEE-350",
        "slug": "small-bee-honey-350g",
        "price": 34.99,
        "compare_at_price": 39.99,
        "weight": 350,
        "stock_quantity": 100,
        "short_description": "Special honey for children 1-5. Rich in natural enzymes and antioxidants. Boosts immunity, prevents cold/cough.",
        "description": "Small Bee Honey is a special variety carefully harvested for children aged 1-5 years. Produced by smaller indigenous bee species, this honey is naturally rich in enzymes and antioxidants that are gentle on young digestive systems. It effectively boosts immunity, helps prevent cold and cough, and provides natural energy. Recommended by pediatricians for its mild taste and health benefits.",
        "category_id": 1,
        "is_featured": True,
        "is_active": True
    }
]

def add_products():
    """Add products directly to database"""
    print("🍯 Adding products to Ecomom database...\n")
    
    with app.app_context():
        created_count = 0
        skipped_count = 0
        
        for idx, product_data in enumerate(products_data, 1):
            print(f"[{idx}/{len(products_data)}] Creating: {product_data['name']}")
            
            # Check if product with this SKU already exists
            existing = Product.query.filter_by(sku=product_data['sku']).first()
            
            if existing:
                print(f"  ⚠️  Product already exists (SKU: {product_data['sku']})")
                print(f"     ID: {existing.id}, Name: {existing.name}")
                skipped_count += 1
                print()
                continue
            
            try:
                product = Product(
                    name=product_data['name'],
                    sku=product_data['sku'],
                    slug=product_data['slug'],
                    price=product_data['price'],
                    compare_at_price=product_data['compare_at_price'],
                    weight=product_data['weight'],
                    stock_quantity=product_data['stock_quantity'],
                    low_stock_threshold=10,
                    short_description=product_data['short_description'],
                    description=product_data['description'],
                    category_id=product_data['category_id'],
                    is_featured=product_data['is_featured'],
                    is_active=product_data['is_active'],
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                
                db.session.add(product)
                db.session.commit()
                
                savings = round((1 - product_data['price'] / product_data['compare_at_price']) * 100)
                
                print(f"  ✅ Success! Product ID: {product.id}")
                print(f"     SKU: {product_data['sku']}")
                print(f"     Price: ₹{product_data['price']} (was ₹{product_data['compare_at_price']}) - Save {savings}%")
                print(f"     Stock: {product_data['stock_quantity']} units")
                print(f"     Featured: {'Yes' if product_data['is_featured'] else 'No'}")
                created_count += 1
                
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")
                db.session.rollback()
            
            print()
        
        print("=" * 70)
        print(f"📊 Summary:")
        print(f"   ✅ Created: {created_count}")
        print(f"   ⏭️  Skipped: {skipped_count}")
        print(f"   📦 Total: {len(products_data)}")
        print("=" * 70)
        
        # Get total products count
        total_products = Product.query.count()
        print(f"\n📈 Total products in database: {total_products}")
        print("\n🎉 Done! Check your products at: https://ecomom.in/admin.html#products")
        print("🛍️  View them live at: https://ecomom.in/Product_Listing_Page.html")

if __name__ == "__main__":
    add_products()
