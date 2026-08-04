from extensions import db
from features.site_content.domains import carousel_image as carousel_ops


def list_active():
    return carousel_ops.list_active()


def process_create(*, image_url, alt_text=''):
    image = carousel_ops.create_image(image_url=image_url, alt_text=alt_text)
    db.session.commit()
    return image


def process_update(*, image_id, fields):
    image = carousel_ops.update_image(image_id=image_id, fields=fields)
    db.session.commit()
    return image


def process_delete(*, image_id):
    carousel_ops.delete_image(image_id=image_id)
    db.session.commit()


def process_upload(file, *, upload_folder):
    return carousel_ops.store_uploaded_image(file, upload_folder=upload_folder)
