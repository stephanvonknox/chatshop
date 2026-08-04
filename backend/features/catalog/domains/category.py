from extensions import db
from errors import NotFoundError, ConflictError, ValidationError

from features.catalog.domains.model import Category, Product


def list_active():
    'SELECT (collection): active categories, ordered for display.'
    return Category.query.filter_by(is_active=True).order_by(Category.sort_order, Category.name).all()


def list_all():
    'SELECT (collection): all categories (admin -- includes inactive).'
    return Category.query.order_by(Category.sort_order, Category.name).all()


def find_by_id(*, category_id: int):
    'SELECT (single, optional): a category by id, or None.'
    return Category.query.get(category_id)


def find_by_slug(*, slug: str):
    'SELECT (single, optional): a category by slug, or None.'
    return Category.query.filter_by(slug=slug).first()


def count_active_products(*, category_id: int) -> int:
    'SELECT COUNT: active products currently in a category.'
    return Product.query.filter_by(category_id=category_id, is_active=True).count()


def create_category(*, name: str, slug: str = None, description: str = '',
                     is_active: bool = True, sort_order: int = 0) -> Category:
    'INSERT (new aggregate): create a category with a unique slug.'
    if not name:
        raise ValidationError(code='category_name_required', message='Category name is required')
    slug = slug or name.lower().replace(' ', '-')
    if find_by_slug(slug=slug):
        raise ConflictError(code='category_already_exists', message='Category with this name already exists')
    category = Category(name=name, slug=slug, description=description, is_active=is_active, sort_order=sort_order)
    db.session.add(category)
    db.session.flush()
    return category


def update_category(*, category_id: int, fields: dict) -> Category:
    'UPDATE: apply a partial field update to a category by id.'
    category = find_by_id(category_id=category_id)
    if not category:
        raise NotFoundError(code='category_not_found', message='Category not found')
    if 'name' in fields:
        category.name = fields['name']
    if 'description' in fields:
        category.description = fields['description']
    if 'is_active' in fields:
        category.is_active = bool(fields['is_active'])
    if 'sort_order' in fields:
        category.sort_order = int(fields['sort_order'])
    return category


def delete_category(*, category_id: int) -> None:
    'DELETE (soft): mark a category inactive, unless it has active products.'
    category = find_by_id(category_id=category_id)
    if not category:
        raise NotFoundError(code='category_not_found', message='Category not found')
    product_count = count_active_products(category_id=category_id)
    if product_count > 0:
        # Original route returns 400 (not 409) for this -- ValidationError to match.
        raise ValidationError(
            code='category_has_active_products',
            message=f'Cannot delete category with {product_count} active products',
        )
    category.is_active = False
