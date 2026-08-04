import os
from datetime import datetime

from werkzeug.utils import secure_filename

from extensions import db
from errors import NotFoundError

from features.site_content.domains.model import CarouselImage


def list_active():
    'SELECT (collection): active carousel images, ordered for display.'
    return CarouselImage.query.filter_by(is_active=True).order_by(CarouselImage.display_order).all()


def find_by_id(*, image_id: int):
    'SELECT (single, optional): a carousel image by id, or None.'
    return CarouselImage.query.get(image_id)


def _next_display_order() -> int:
    return (db.session.query(db.func.max(CarouselImage.display_order)).scalar() or 0) + 1


def create_image(*, image_url: str, alt_text: str = '') -> CarouselImage:
    'INSERT (new aggregate): add a carousel image at the end of the display order.'
    image = CarouselImage(image_url=image_url, alt_text=alt_text, display_order=_next_display_order(), is_active=True)
    db.session.add(image)
    db.session.flush()
    return image


def update_image(*, image_id: int, fields: dict) -> CarouselImage:
    'UPDATE: apply a partial field update to a carousel image.'
    image = find_by_id(image_id=image_id)
    if not image:
        raise NotFoundError(code='carousel_image_not_found', message='Carousel image not found')
    if 'image_url' in fields:
        image.image_url = fields['image_url']
    if 'alt_text' in fields:
        image.alt_text = fields['alt_text']
    if 'display_order' in fields:
        image.display_order = fields['display_order']
    if 'is_active' in fields:
        image.is_active = fields['is_active']
    image.updated_at = datetime.utcnow()
    return image


def delete_image(*, image_id: int) -> None:
    'DELETE: remove a carousel image by id.'
    image = find_by_id(image_id=image_id)
    if not image:
        raise NotFoundError(code='carousel_image_not_found', message='Carousel image not found')
    db.session.delete(image)


def store_uploaded_image(file, *, upload_folder: str) -> str:
    'Cache/IO (store): save an uploaded carousel image to disk, return its filename.'
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"carousel_{timestamp}_{filename}"
    file.save(os.path.join(upload_folder, filename))
    return filename
