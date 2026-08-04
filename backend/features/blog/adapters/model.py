"""Response shapes. No Pydantic (Flask, not FastAPI, per the refactor plan's
YAGNI decision) -- plain functions building the wire dict, replacing what
BlogPost.to_dict() used to do on the model itself (moved here to keep
domains/model.py anemic per architecture-new.md SS6)."""


def blog_post_to_dict(post) -> dict:
    return {
        'id': post.id,
        'title': post.title,
        'slug': post.slug,
        'excerpt': post.excerpt,
        'content': post.content,
        'author': post.author,
        'featured_image': post.featured_image,
        'tags': post.tags or [],
        'is_published': post.is_published,
        'published_at': post.published_at.isoformat() if post.published_at else None,
        'created_at': post.created_at.isoformat(),
        'updated_at': post.updated_at.isoformat(),
    }
