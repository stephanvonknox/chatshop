import os
from datetime import datetime

from slugify import slugify
from werkzeug.utils import secure_filename

from extensions import db
from errors import NotFoundError

from features.blog.domains.model import BlogPost

_PAGE_KEYS = ('page', 'pages', 'per_page', 'total', 'has_next', 'has_prev')


def _pagination_meta(paginated) -> dict:
    return {key: getattr(paginated, key) for key in _PAGE_KEYS}


def list_published_posts(*, page: int, per_page: int, tag: str = '', search: str = ''):
    'SELECT (collection): published posts, optionally filtered by tag/search.'
    query = BlogPost.query.filter_by(is_published=True)
    if tag:
        query = query.filter(BlogPost.tags.contains([tag]))
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            db.or_(
                BlogPost.title.ilike(search_term),
                BlogPost.content.ilike(search_term),
                BlogPost.excerpt.ilike(search_term),
            )
        )
    query = query.order_by(BlogPost.published_at.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    return list(paginated.items), _pagination_meta(paginated)


def list_posts_for_admin(*, page: int, per_page: int, status: str = 'all'):
    'SELECT (collection): all posts for admin, optionally filtered by status.'
    query = BlogPost.query
    if status == 'published':
        query = query.filter_by(is_published=True)
    elif status == 'draft':
        query = query.filter_by(is_published=False)
    query = query.order_by(BlogPost.created_at.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    return list(paginated.items), _pagination_meta(paginated)


def find_published_by_slug(*, slug: str):
    'SELECT (single, optional): a published post by slug, or None.'
    return BlogPost.query.filter_by(slug=slug, is_published=True).first()


def find_by_slug(*, slug: str):
    'SELECT (single, optional): a post by slug regardless of status, or None.'
    return BlogPost.query.filter_by(slug=slug).first()


def _unique_slug(base_slug: str, *, exclude_id: int = None) -> str:
    slug = base_slug
    counter = 1
    while True:
        query = BlogPost.query.filter_by(slug=slug)
        if exclude_id is not None:
            query = query.filter(BlogPost.id != exclude_id)
        if not query.first():
            return slug
        slug = f"{base_slug}-{counter}"
        counter += 1


def create_post(*, title: str, content: str, excerpt: str = '', author: str = 'Admin',
                 featured_image: str = None, tags=None, is_published: bool = False,
                 meta_title: str = None, meta_description: str = None) -> BlogPost:
    'INSERT (new aggregate): create a blog post with a unique slug.'
    post = BlogPost(
        title=title,
        slug=_unique_slug(slugify(title)),
        excerpt=excerpt,
        content=content,
        author=author,
        featured_image=featured_image,
        tags=tags or [],
        is_published=is_published,
        published_at=datetime.utcnow() if is_published else None,
        meta_title=meta_title,
        meta_description=meta_description,
    )
    db.session.add(post)
    db.session.flush()
    return post


def update_post(*, slug: str, fields: dict) -> BlogPost:
    'UPDATE: apply a partial field update to a post by slug.'
    post = find_by_slug(slug=slug)
    if not post:
        raise NotFoundError(code='blog_post_not_found', message='Blog post not found')

    if 'title' in fields:
        post.title = fields['title']
        new_slug = slugify(fields['title'])
        if new_slug != post.slug:
            post.slug = _unique_slug(new_slug, exclude_id=post.id)
    if 'excerpt' in fields:
        post.excerpt = fields['excerpt']
    if 'content' in fields:
        post.content = fields['content']
    if 'author' in fields:
        post.author = fields['author']
    if 'featured_image' in fields:
        post.featured_image = fields['featured_image']
    if 'tags' in fields:
        post.tags = fields['tags']
    if 'is_published' in fields:
        post.is_published = fields['is_published']
        if fields['is_published'] and not post.published_at:
            post.published_at = datetime.utcnow()
    if 'meta_title' in fields:
        post.meta_title = fields['meta_title']
    if 'meta_description' in fields:
        post.meta_description = fields['meta_description']

    post.updated_at = datetime.utcnow()
    return post


def delete_post(*, slug: str) -> None:
    'DELETE: remove a post by slug.'
    post = find_by_slug(slug=slug)
    if not post:
        raise NotFoundError(code='blog_post_not_found', message='Blog post not found')
    db.session.delete(post)


def store_uploaded_image(file, *, upload_folder: str) -> str:
    'Cache/IO (store): save an uploaded blog image to disk, return its filename.'
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"blog_{timestamp}_{filename}"
    file.save(os.path.join(upload_folder, filename))
    return filename
