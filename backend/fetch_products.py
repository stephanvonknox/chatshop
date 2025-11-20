from app import app, db, Product

def get_active_products():
    with app.app_context():
        products = Product.query.filter_by(is_active=True).all()
        print(f"Found {len(products)} active products:")
        for p in products:
            print(f"ID: {p.id}")
            print(f"Name: {p.name}")
            print(f"Price: {p.price}")
            print(f"Rating: {p.average_rating}")
            print(f"Image: {p.image_url}")
            print(f"Description: {p.short_description}")
            print("-" * 20)

if __name__ == "__main__":
    get_active_products()
