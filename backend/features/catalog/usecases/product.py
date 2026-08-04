from extensions import db
from features.catalog.domains import product as product_ops


def list_active(*, category_id=None, search='', featured=None, min_price=None,
                 max_price=None, sort_by='name', page=1, per_page=12):
    return product_ops.list_active(
        category_id=category_id, search=search, featured=featured, min_price=min_price,
        max_price=max_price, sort_by=sort_by, page=page, per_page=per_page,
    )


def list_for_admin(*, search='', page=1, per_page=20):
    return product_ops.list_for_admin(search=search, page=page, per_page=per_page)


def find_active_by_slug(*, slug):
    return product_ops.find_active_by_slug(slug=slug)


def process_create(*, data):
    product = product_ops.create_product(data=data)
    db.session.commit()
    return product


def process_update(*, product_id, fields):
    product = product_ops.update_product(product_id=product_id, fields=fields)
    db.session.commit()
    return product


def process_delete(*, product_id):
    product = product_ops.delete_product(product_id=product_id)
    db.session.commit()
    return product


def process_add_review(*, product_id, user_id, rating, title, comment):
    review = product_ops.create_review(
        product_id=product_id, user_id=user_id, rating=rating, title=title, comment=comment,
    )
    db.session.commit()
    return review


def get_review_author_names(*, reviews) -> dict:
    """Cross-feature composition (§11): reviews only store user_id, so resolve
    each to a display name via auth's own domain op rather than reaching
    across the ORM relationship, which would make Review non-anemic."""
    from features.auth.domains import user as user_ops
    names = {}
    for review in reviews:
        user = user_ops.find_by_id(user_id=review.user_id)
        names[review.id] = f"{user.first_name} {user.last_name[0]}." if user else "Anonymous"
    return names


def process_upload(file, *, upload_folder):
    return product_ops.store_uploaded_image(file, upload_folder=upload_folder)
