"""Response shapes. No Pydantic (Flask, not FastAPI, per the refactor plan's
YAGNI decision)."""


def carousel_image_to_dict(image) -> dict:
    return {
        'id': image.id,
        'image_url': image.image_url,
        'alt_text': image.alt_text,
        'display_order': image.display_order,
        'is_active': image.is_active,
        'created_at': image.created_at.isoformat(),
        'updated_at': image.updated_at.isoformat(),
    }
