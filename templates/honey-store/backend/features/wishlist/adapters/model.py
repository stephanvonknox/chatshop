"""Response shapes. No Pydantic (Flask, not FastAPI, per the refactor plan's
YAGNI decision).

wishlist_item_to_dict reuses catalog's product_to_dict (a pure, side-effect-
free response-formatter, not a DB call) rather than reimplementing ~40 lines
of product serialization here -- the same thing the original monolith did via
WishlistItem.to_dict() -> Product.to_dict(), just now crossing a feature
boundary at the adapter layer instead of an ORM method call."""
from features.catalog.adapters.model import product_to_dict


def wishlist_item_to_dict(item) -> dict:
    return {
        'id': item.id,
        'product': product_to_dict(item.product) if item.product else None,
        'created_at': item.created_at.isoformat(),
    }
