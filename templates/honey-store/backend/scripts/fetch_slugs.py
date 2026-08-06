from app import app, db, Product

def get_product_slugs():
    with app.app_context():
        products = Product.query.filter_by(is_active=True).all()
        print(f"Found {len(products)} active products:")
        for p in products:
            print(f"ID: {p.id} | Name: {p.name} | Slug: {p.slug}")

if __name__ == "__main__":
    get_product_slugs()
