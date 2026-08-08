"""Orchestrators for blog posts. Currently thin pass-throughs to domains/ --
blog has no cross-feature composition or external clients yet -- but the
layer stays so every adapter route goes through exactly one usecase per
architecture-new.md SS10.1, and so future orchestration (e.g. notifying
subscribers on publish) has a stable seam without reshaping the adapter."""
from extensions import db
from features.blog.domains import blog_post as blog_post_ops


def list_published(*, page, per_page, tag='', search=''):
    return blog_post_ops.list_published_posts(page=page, per_page=per_page, tag=tag, search=search)


def find_published(*, slug):
    return blog_post_ops.find_published_by_slug(slug=slug)


def list_for_admin(*, page, per_page, status='all'):
    return blog_post_ops.list_posts_for_admin(page=page, per_page=per_page, status=status)


def process_create(*, title, content, excerpt='', author='Admin', featured_image=None,
                    tags=None, is_published=False, meta_title=None, meta_description=None):
    post = blog_post_ops.create_post(
        title=title, content=content, excerpt=excerpt, author=author,
        featured_image=featured_image, tags=tags, is_published=is_published,
        meta_title=meta_title, meta_description=meta_description,
    )
    db.session.commit()
    return post


def process_update(*, slug, fields):
    post = blog_post_ops.update_post(slug=slug, fields=fields)
    db.session.commit()
    return post


def process_delete(*, slug):
    blog_post_ops.delete_post(slug=slug)
    db.session.commit()


def process_upload(file, *, upload_folder):
    return blog_post_ops.store_uploaded_image(file, upload_folder=upload_folder)
