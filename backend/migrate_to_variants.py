#!/usr/bin/env python3
"""
Migration script to add variants support to products
Adds variants JSON column and migrates existing products
"""

import sys
import os

# Add backend to path
sys.path.insert(0, '/root/honey/backend')

from app import app, db, Product
from decimal import Decimal
import json

def migrate_to_variants():
    """Add variants column and migrate existing products"""
    
    print("🚀 Starting variants migration...")
    
    with app.app_context():
        # Step 1: Add variants column if it doesn't exist
        print("\n📊 Step 1: Adding variants column...")
        try:
            with db.engine.connect() as conn:
                # Check if column exists
                result = conn.execute(db.text("PRAGMA table_info(product)")).fetchall()
                columns = [row[1] for row in result]
                
                if 'variants' not in columns:
                    conn.execute(db.text("ALTER TABLE product ADD COLUMN variants JSON"))
                    conn.commit()
                    print("✅ Added variants column")
                else:
                    print("ℹ️  Variants column already exists")
        except Exception as e:
            print(f"⚠️  Error adding column: {e}")
            # Continue anyway - column might already exist
        
        # Step 2: Migrate existing products
        print("\n📦 Step 2: Migrating existing products...")
        products = Product.query.all()
        
        migrated = 0
        skipped = 0
        
        for product in products:
            # Skip if already has variants
            if product.variants and len(product.variants) > 0:
                print(f"⏭️  Skipping {product.name} - already has variants")
                skipped += 1
                continue
            
            base_price = float(product.price) if product.price else 500.0
            stock = product.stock_quantity if product.stock_quantity else 0
            compare_price = float(product.compare_at_price) if product.compare_at_price else None
            
            # Create 3 default variants
            variants = [
                {
                    "weight": "250g",
                    "weight_grams": 250,
                    "price": round(base_price * 0.55, 2),
                    "compare_at_price": round(compare_price * 0.55, 2) if compare_price else None,
                    "stock_quantity": stock,
                    "sku": f"{product.sku}-250G",
                    "is_default": False,
                    "sort_order": 1
                },
                {
                    "weight": "500g",
                    "weight_grams": 500,
                    "price": base_price,
                    "compare_at_price": compare_price,
                    "stock_quantity": stock,
                    "sku": f"{product.sku}-500G",
                    "is_default": True,
                    "sort_order": 2
                },
                {
                    "weight": "1Kg",
                    "weight_grams": 1000,
                    "price": round(base_price * 1.9, 2),
                    "compare_at_price": round(compare_price * 1.9, 2) if compare_price else None,
                    "stock_quantity": stock,
                    "sku": f"{product.sku}-1KG",
                    "is_default": False,
                    "sort_order": 3
                }
            ]
            
            product.variants = variants
            migrated += 1
            print(f"✅ Migrated: {product.name} (ID: {product.id})")
            print(f"   - 250g: ₹{variants[0]['price']}")
            print(f"   - 500g: ₹{variants[1]['price']} [Default]")
            print(f"   - 1Kg: ₹{variants[2]['price']}")
        
        # Commit all changes
        try:
            db.session.commit()
            print(f"\n✅ Migration complete!")
            print(f"📊 Summary:")
            print(f"   - Migrated: {migrated} products")
            print(f"   - Skipped: {skipped} products")
            print(f"   - Total: {len(products)} products")
        except Exception as e:
            db.session.rollback()
            print(f"\n❌ Error committing changes: {e}")
            return False
    
    return True

if __name__ == '__main__':
    print("=" * 60)
    print("🍯 PRODUCT VARIANTS MIGRATION")
    print("=" * 60)
    
    success = migrate_to_variants()
    
    if success:
        print("\n" + "=" * 60)
        print("🎉 SUCCESS! All products now have variants!")
        print("=" * 60)
        print("\nNext steps:")
        print("1. Update backend/app.py Product model")
        print("2. Update ProductsAdmin.html")
        print("3. Update Product_Listing_Page.html")
        print("4. Test in admin panel")
    else:
        print("\n" + "=" * 60)
        print("❌ MIGRATION FAILED")
        print("=" * 60)
        sys.exit(1)
