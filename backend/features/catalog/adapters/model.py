"""Response shapes. No Pydantic (Flask, not FastAPI, per the refactor plan's
YAGNI decision) -- replaces what Category/Product/Review.to_dict() used to do
on the models themselves (moved here to keep domains/model.py anemic per
architecture-new.md SS6)."""
from features.catalog.domains import product as product_ops


def category_to_dict(category) -> dict:
    return {
        'id': category.id,
        'name': category.name,
        'slug': category.slug,
        'description': category.description,
        'image_url': category.image_url,
        'sort_order': category.sort_order,
        'is_active': category.is_active,
        'product_count': len(category.products) if category.products else 0,
    }


def review_to_dict(review, author_name: str = "Anonymous") -> dict:
    # author_name is resolved cross-feature by the caller's usecase (§11) --
    # see product_usecase.get_review_author_names -- rather than reached here
    # via review.user, which would make Review non-anemic.
    return {
        'id': review.id,
        'user_name': author_name,
        'rating': review.rating,
        'title': review.title,
        'comment': review.comment,
        'is_verified_purchase': review.is_verified_purchase,
        'created_at': review.created_at.isoformat(),
    }


def product_to_dict(product, include_reviews: bool = False, review_author_names: dict = None) -> dict:
    effective_stock = product_ops.compute_effective_stock_quantity(product)
    result = {
        'id': product.id,
        'sku': product.sku,
        'name': product.name,
        'slug': product.slug,
        'description': product.description,
        'short_description': product.short_description,
        'price': float(product.price),
        'compare_at_price': float(product.compare_at_price) if product.compare_at_price else None,
        'weight': product.weight,
        'volume': product.volume,
        'category_id': product.category_id,
        'category_name': product.category.name if product.category else None,
        'category': category_to_dict(product.category) if product.category else None,
        'image_url': product.image_url,
        'gallery_images': product.gallery_images or [],
        'is_active': product.is_active,
        'stock_quantity': effective_stock,
        'is_in_stock': effective_stock > 0,
        'is_low_stock': 0 < effective_stock <= product.low_stock_threshold,
        'is_featured': product.is_featured,
        'floral_notes': product.floral_notes or [],
        'harvest_location': product.harvest_location,
        'harvest_altitude': product.harvest_altitude,
        'harvest_season': product.harvest_season,
        'certifications': product.certifications or [],
        'nutritional_info': product.nutritional_info or {},
        'average_rating': product_ops.compute_average_rating(product),
        'review_count': product_ops.compute_review_count(product),
        'created_at': product.created_at.isoformat(),

        # Product detail page fields
        'ingredients': product.ingredients,
        'shipping': product.shipping,
        'how_to_use_title': product.how_to_use_title,
        'how_to_use': product.how_to_use,
        'benefits_title': product.benefits_title,
        'thumbnails': product.thumbnails or [],
        'feature_image': product.feature_image,
        'youtube_url': product.youtube_url,
        'youtube_title': product.youtube_title,
        'youtube_description': product.youtube_description,
        'benefits': product.benefits or [],
        'faq': product.faq or [],

        # Variants
        'variants': product_ops.normalize_variants_list(product),
        'default_variant': product_ops.compute_default_variant(product),
    }

    if include_reviews:
        review_author_names = review_author_names or {}
        result['reviews'] = [
            review_to_dict(review, review_author_names.get(review.id, "Anonymous"))
            for review in product.reviews
        ]

    return result
