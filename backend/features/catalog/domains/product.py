import json
import os
from datetime import datetime
from typing import Optional

from werkzeug.utils import secure_filename

from extensions import db
from errors import NotFoundError, ConflictError

from features.catalog.domains.model import Product, Review

# --- Computed values (were properties/methods on the old non-anemic model) ---


def compute_average_rating(product: Product) -> float:
    'Computation: average rating across a product\'s reviews.'
    if not product.reviews:
        return 0.0
    return sum(r.rating for r in product.reviews) / len(product.reviews)


def compute_review_count(product: Product) -> int:
    'Computation: number of reviews on a product.'
    return len(product.reviews) if product.reviews else 0


def normalize_variants_list(product: Product) -> list:
    'Computation (normalize): a product\'s variants as a list of dicts, defensively handling stringified JSON.'
    if not product.variants:
        return []
    if isinstance(product.variants, list):
        return product.variants
    if isinstance(product.variants, str):
        try:
            return json.loads(product.variants) or []
        except Exception:
            return []
    return []


def compute_effective_stock_quantity(product: Product) -> int:
    'Computation: stock quantity for storefront display -- sums variant stock if variants exist, else the column.'
    variants_list = normalize_variants_list(product)
    if variants_list:
        total = 0
        for variant in variants_list:
            if not isinstance(variant, dict):
                continue
            try:
                qty = int(variant.get('stock_quantity') or 0)
            except (TypeError, ValueError):
                qty = 0
            if qty > 0:
                total += qty
        return int(total)
    try:
        return int(product.stock_quantity or 0)
    except (TypeError, ValueError):
        return 0


def compute_is_in_stock(product: Product) -> bool:
    'Computation: whether a product has any effective stock.'
    return compute_effective_stock_quantity(product) > 0


def compute_is_low_stock(product: Product) -> bool:
    'Computation: whether effective stock is positive but at/below the low-stock threshold.'
    effective = compute_effective_stock_quantity(product)
    return 0 < effective <= product.low_stock_threshold


def compute_default_variant(product: Product) -> Optional[dict]:
    'Computation: the variant flagged is_default, or the first variant, or None.'
    variants_list = normalize_variants_list(product)
    if not variants_list:
        return None
    for variant in variants_list:
        if isinstance(variant, dict) and variant.get('is_default'):
            return variant
    return variants_list[0]


# --- Product operations ---------------------------------------------------


def list_active(*, category_id=None, search='', featured=None, min_price=None,
                 max_price=None, sort_by='name', page=1, per_page=12):
    'SELECT (collection): active products, filtered/sorted/paginated for the storefront.'
    query = Product.query.filter_by(is_active=True)
    if category_id:
        query = query.filter(Product.category_id == category_id)
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            db.or_(
                Product.name.ilike(search_term),
                Product.description.ilike(search_term),
                Product.short_description.ilike(search_term),
            )
        )
    if featured is not None:
        query = query.filter(Product.is_featured == featured)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    sort_options = {
        'name': Product.name,
        'price_asc': Product.price,
        'price_desc': Product.price.desc(),
        'created': Product.created_at.desc(),
        'featured': Product.is_featured.desc(),
    }
    if sort_by in sort_options:
        query = query.order_by(sort_options[sort_by])

    return query.paginate(page=page, per_page=per_page, error_out=False)


def list_for_admin(*, search='', page=1, per_page=20):
    'SELECT (collection): all products for admin management (includes inactive).'
    query = Product.query
    if search:
        search_term = f"%{search}%"
        query = query.filter(db.or_(Product.name.ilike(search_term), Product.sku.ilike(search_term)))
    query = query.order_by(Product.created_at.desc())
    return query.paginate(page=page, per_page=per_page, error_out=False)


def count_active() -> int:
    'Computation (count): number of active products.'
    return Product.query.filter_by(is_active=True).count()


def list_low_stock():
    'SELECT (collection): active products at or below their low-stock threshold.'
    return Product.query.filter(
        Product.stock_quantity <= Product.low_stock_threshold,
        Product.is_active == True,  # noqa: E712
    ).all()


def find_active_by_slug(*, slug: str):
    'SELECT (single, optional): an active product by slug, or None.'
    return Product.query.filter_by(slug=slug, is_active=True).first()


def find_by_id(*, product_id: int):
    'SELECT (single, optional): a product by id, or None.'
    return Product.query.get(product_id)


def update_stock_quantity(*, product_id: int, delta: int) -> None:
    'UPDATE: adjust a product\'s flat stock_quantity column by delta (checkout side-effect).'
    product = find_by_id(product_id=product_id)
    if product:
        product.stock_quantity += delta


def _unique_sku(base_name: str) -> str:
    sku_base = base_name.upper().replace(' ', '-').replace('•', '').replace('/', '-')
    sku_base = ''.join(c if c.isalnum() or c == '-' else '-' for c in sku_base)
    sku_base = '-'.join(filter(None, sku_base.split('-')))[:20]
    sku = sku_base
    counter = 1
    while Product.query.filter_by(sku=sku).first():
        sku = f"{sku_base}-{counter}"
        counter += 1
    return sku


def _unique_slug(base_name: str, provided_slug: str = None) -> str:
    base_slug = provided_slug or base_name.lower().replace(' ', '-').replace('•', '').replace('/', '-')
    base_slug = ''.join(c if c.isalnum() or c == '-' else '-' for c in base_slug)
    base_slug = '-'.join(filter(None, base_slug.split('-')))
    slug = base_slug
    counter = 1
    while Product.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1
    return slug


def create_product(*, data: dict) -> Product:
    'INSERT (new aggregate): create a product, auto-generating SKU/slug if not provided.'
    if not data.get('sku'):
        sku = _unique_sku(data['name'])
    else:
        if Product.query.filter_by(sku=data['sku']).first():
            raise ConflictError(code='product_sku_already_exists', message='Product with this SKU already exists')
        sku = data['sku']

    slug = _unique_slug(data['name'], data.get('slug'))

    product = Product(
        sku=sku,
        name=data['name'],
        slug=slug,
        description=data.get('description', ''),
        short_description=data.get('short_description', ''),
        price=float(data['price']),
        compare_at_price=float(data.get('compare_at_price')) if data.get('compare_at_price') else None,
        category_id=int(data['category_id']) if data.get('category_id') else None,
        stock_quantity=int(data.get('stock_quantity')) if data.get('stock_quantity') else 0,
        weight=float(data.get('weight')) if data.get('weight') else None,
        image_url=data.get('image_url', ''),
        is_active=True,
        is_featured=data.get('is_featured', False),
        ingredients=data.get('ingredients', ''),
        shipping=data.get('shipping', ''),
        how_to_use_title=data.get('how_to_use_title', ''),
        how_to_use=data.get('how_to_use', ''),
        benefits_title=data.get('benefits_title', ''),
        thumbnails=data.get('thumbnails', []),
        feature_image=data.get('feature_image', ''),
        youtube_url=data.get('youtube_url', ''),
        youtube_title=data.get('youtube_title', ''),
        youtube_description=data.get('youtube_description', ''),
        benefits=data.get('benefits', []),
        faq=data.get('faq', []),
        variants=data.get('variants', []),
    )
    db.session.add(product)
    db.session.flush()
    return product


_UPDATE_FIELDS = (
    'name', 'description', 'short_description', 'image_url', 'variants',
    'ingredients', 'shipping', 'how_to_use_title', 'how_to_use', 'benefits_title',
    'thumbnails', 'feature_image', 'youtube_url', 'youtube_title', 'youtube_description',
    'benefits', 'faq',
)


def update_product(*, product_id: int, fields: dict) -> Product:
    'UPDATE: apply a partial field update to a product by id.'
    product = find_by_id(product_id=product_id)
    if not product:
        raise NotFoundError(code='product_not_found', message='Product not found')

    for field in _UPDATE_FIELDS:
        if field in fields:
            setattr(product, field, fields[field])
    if 'price' in fields:
        product.price = float(fields['price'])
    if 'compare_at_price' in fields:
        product.compare_at_price = float(fields['compare_at_price']) if fields['compare_at_price'] else None
    if 'category_id' in fields:
        product.category_id = int(fields['category_id']) if fields['category_id'] else None
    if 'stock_quantity' in fields:
        product.stock_quantity = int(fields['stock_quantity'])
    if 'weight' in fields:
        product.weight = float(fields['weight']) if fields['weight'] else None
    if 'is_active' in fields:
        product.is_active = bool(fields['is_active'])
    if 'is_featured' in fields:
        product.is_featured = bool(fields['is_featured'])

    product.updated_at = datetime.utcnow()
    return product


def delete_product(*, product_id: int) -> Product:
    'DELETE (soft): mark a product inactive.'
    product = find_by_id(product_id=product_id)
    if not product:
        raise NotFoundError(code='product_not_found', message='Product not found')
    product.is_active = False
    return product


# --- Review operations (1:N child of Product, per SS12.1) -----------------


def create_review(*, product_id: int, user_id: int, rating: int, title: str, comment: str) -> Review:
    'INSERT (append-only child of product): add a review to an existing product.'
    if not find_by_id(product_id=product_id):
        raise NotFoundError(code='product_not_found', message='Product not found')
    review = Review(product_id=product_id, user_id=user_id, rating=rating, title=title, comment=comment)
    db.session.add(review)
    db.session.flush()
    return review


def store_uploaded_image(file, *, upload_folder: str) -> str:
    'Cache/IO (store): save an uploaded product image to disk, return its filename.'
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"product_{timestamp}_{filename}"
    file.save(os.path.join(upload_folder, filename))
    return filename
