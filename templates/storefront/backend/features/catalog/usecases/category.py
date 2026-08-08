from extensions import db
from features.catalog.domains import category as category_ops


def list_active():
    return category_ops.list_active()


def list_all():
    return category_ops.list_all()


def process_create(*, name, slug=None, description='', is_active=True, sort_order=0):
    category = category_ops.create_category(
        name=name, slug=slug, description=description, is_active=is_active, sort_order=sort_order,
    )
    db.session.commit()
    return category


def process_update(*, category_id, fields):
    category = category_ops.update_category(category_id=category_id, fields=fields)
    db.session.commit()
    return category


def process_delete(*, category_id):
    category_ops.delete_category(category_id=category_id)
    db.session.commit()
