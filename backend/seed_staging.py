#!/usr/bin/env python3
"""Create deterministic synthetic staging data without production information."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta
from decimal import Decimal

if os.getenv("APP_ENV") != "staging":
    raise SystemExit("REFUSED: APP_ENV must be staging")
if os.getenv("CONFIRM_SYNTHETIC_SEED") != "SEED_EMPTY_STAGING_DATABASE":
    raise SystemExit("REFUSED: set the explicit synthetic-seed confirmation token")

from runtime_safety import assert_safe_nonproduction

assert_safe_nonproduction("staging")

from app import (  # noqa: E402
    Address,
    BlogPost,
    Cart,
    CartItem,
    Category,
    Order,
    OrderItem,
    Product,
    PromoCode,
    Review,
    SiteSetting,
    User,
    app,
    db,
)
from werkzeug.security import generate_password_hash  # noqa: E402


def ensure_empty() -> None:
    populated = {
        "users": User.query.count(),
        "products": Product.query.count(),
        "orders": Order.query.count(),
    }
    if any(populated.values()):
        details = ", ".join(f"{name}={count}" for name, count in populated.items())
        raise RuntimeError(f"REFUSED: staging database is not empty ({details})")


def seed() -> None:
    db.create_all()
    ensure_empty()

    category = Category(
        name="Synthetic Honey",
        slug="synthetic-honey",
        description="Non-production staging category",
        is_active=True,
    )
    db.session.add(category)
    db.session.flush()

    product = Product(
        sku="STAGING-HONEY-500",
        name="Staging Raw Honey 500g",
        slug="staging-raw-honey-500g",
        description="Synthetic product for staging journeys.",
        short_description="Synthetic test product",
        price=Decimal("499.00"),
        compare_at_price=Decimal("549.00"),
        weight=500,
        category_id=category.id,
        stock_quantity=25,
        is_active=True,
        is_featured=True,
        variants=[
            {"sku": "STAGING-HONEY-250", "name": "250g", "price": 279, "stock": 10},
            {"sku": "STAGING-HONEY-500", "name": "500g", "price": 499, "stock": 25},
        ],
    )
    zero_stock = Product(
        sku="STAGING-ZERO-STOCK",
        name="Staging Out-of-Stock Honey",
        slug="staging-out-of-stock-honey",
        description="Synthetic zero-stock boundary fixture.",
        price=Decimal("199.00"),
        category_id=category.id,
        stock_quantity=0,
        is_active=True,
    )
    db.session.add_all([product, zero_stock])

    user = User(
        email="customer@invalid.example",
        password_hash=generate_password_hash("Staging-Customer-Only-2026!"),
        first_name="Synthetic",
        last_name="Customer",
        phone="+10000000000",
        is_active=True,
    )
    admin = User(
        email="admin@invalid.example",
        password_hash=generate_password_hash("Staging-Admin-Only-2026!"),
        first_name="Synthetic",
        last_name="Operator",
        is_active=True,
    )
    db.session.add_all([user, admin])
    db.session.flush()

    db.session.add(
        Address(
            user_id=user.id,
            type="shipping",
            first_name="Synthetic",
            last_name="Customer",
            address_line_1="1 Example Test Road",
            city="Test City",
            state="Test State",
            postal_code="000000",
            country="IN",
            is_default=True,
        )
    )

    cart = Cart(session_id="synthetic-staging-cart", user_id=user.id)
    db.session.add(cart)
    db.session.flush()
    db.session.add(
        CartItem(
            cart_id=cart.id,
            product_id=product.id,
            quantity=2,
            price=product.price,
            variant_sku="STAGING-HONEY-500",
            variant_name="500g",
        )
    )

    order = Order(
        order_number="STAGING-COD-0001",
        user_id=user.id,
        email=user.email,
        status="confirmed",
        subtotal=Decimal("998.00"),
        tax_amount=Decimal("49.90"),
        shipping_amount=Decimal("0.00"),
        discount_amount=Decimal("0.00"),
        total_amount=Decimal("1047.90"),
        shipping_address={
            "first_name": "Synthetic",
            "last_name": "Customer",
            "address_line_1": "1 Example Test Road",
            "city": "Test City",
            "state": "Test State",
            "postal_code": "000000",
            "country": "IN",
        },
        payment_method="COD",
        payment_status="pending",
        payment_reference="STAGING-COD-0001",
    )
    db.session.add(order)
    db.session.flush()
    db.session.add(
        OrderItem(
            order_id=order.id,
            product_id=product.id,
            quantity=2,
            price=product.price,
            product_name=product.name,
            product_sku=product.sku,
        )
    )

    now = datetime.utcnow()
    db.session.add_all(
        [
            PromoCode(
                code="STAGING10",
                description="Synthetic active promotion",
                discount_type="percentage",
                discount_value=Decimal("10.00"),
                minimum_order_amount=Decimal("100.00"),
                is_active=True,
                valid_until=now + timedelta(days=30),
            ),
            PromoCode(
                code="STAGINGEXPIRED",
                description="Synthetic expired promotion",
                discount_type="fixed",
                discount_value=Decimal("50.00"),
                is_active=True,
                valid_until=now - timedelta(days=1),
            ),
            BlogPost(
                title="Synthetic Staging Article",
                slug="synthetic-staging-article",
                excerpt="Non-production article fixture.",
                content="Synthetic content used only for staging validation.",
                author="Ecomom Staging",
                is_published=True,
                published_at=now,
            ),
            Review(
                product_id=product.id,
                user_id=user.id,
                rating=5,
                title="Synthetic verified review",
                comment="Non-production review fixture.",
                is_verified_purchase=True,
                is_approved=True,
            ),
            SiteSetting(key="gst_rate", value="5"),
            SiteSetting(key="shipping_costs", value='{"standard": 50, "free_over": 999}'),
        ]
    )

    db.session.commit()
    print(
        "PASS: synthetic staging data created "
        f"(users={User.query.count()}, products={Product.query.count()}, "
        f"orders={Order.query.count()})"
    )


if __name__ == "__main__":
    with app.app_context():
        try:
            seed()
        except Exception as exc:
            db.session.rollback()
            print(f"Staging seed failed: {exc}", file=sys.stderr)
            raise
