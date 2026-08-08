"""build_blog_blueprint(admin_required) is a factory, not a module-level
`from app import admin_required` self-reference: that pattern works under
pytest (which enters app.py under one consistent module name) but breaks
under the Flask CLI's multi-level command resolution (`flask db migrate`
calls locate_app()'s __import__ more than once, re-executing app.py from
scratch and colliding on already-registered SQLAlchemy tables). See
backend/security/auth_guard.py's docstring for the same lesson learned first
there. app.py calls this factory once, after admin_required is built."""
import logging

from flask import Blueprint, request, jsonify, current_app

from errors import NotFoundError
from features.blog.usecases import blog_post as blog_post_usecase
from features.blog.adapters.model import blog_post_to_dict

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def _pagination_response(posts, meta):
    return jsonify({'success': True, 'posts': [blog_post_to_dict(p) for p in posts], 'pagination': meta})


def _create_fields(data):
    return dict(
        title=data['title'], content=data['content'], excerpt=data.get('excerpt', ''),
        author=data.get('author', 'Admin'), featured_image=data.get('featured_image'),
        tags=data.get('tags', []), is_published=data.get('is_published', False),
        meta_title=data.get('meta_title'), meta_description=data.get('meta_description'),
    )


def build_blog_blueprint(admin_required) -> Blueprint:
    blog_bp = Blueprint('blog', __name__)

    @blog_bp.route('/api/blog/posts', methods=['GET'])
    def http_list_published_posts():
        try:
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 12, type=int), 50)
            tag = request.args.get('tag', '').strip()
            search = request.args.get('search', '').strip()
            posts, meta = blog_post_usecase.list_published(page=page, per_page=per_page, tag=tag, search=search)
            return _pagination_response(posts, meta)
        except Exception as e:
            logger.error(f"Error fetching blog posts: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch blog posts', 'code': 'internal_error'}), 500

    @blog_bp.route('/api/blog/posts/<slug>', methods=['GET'])
    def http_get_published_post(slug):
        try:
            post = blog_post_usecase.find_published(slug=slug)
            if not post:
                return jsonify({'success': False, 'error': 'Blog post not found', 'code': 'not_found'}), 404
            return jsonify({'success': True, 'post': blog_post_to_dict(post)})
        except Exception as e:
            logger.error(f"Error fetching blog post {slug}: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch blog post', 'code': 'internal_error'}), 500

    @blog_bp.route('/api/admin/blog/posts', methods=['GET'])
    @admin_required
    def http_list_admin_posts():
        try:
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 20, type=int), 100)
            status = request.args.get('status', 'all')
            posts, meta = blog_post_usecase.list_for_admin(page=page, per_page=per_page, status=status)
            return _pagination_response(posts, meta)
        except Exception as e:
            logger.error(f"Error fetching admin blog posts: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch blog posts', 'code': 'internal_error'}), 500

    @blog_bp.route('/api/admin/blog/posts', methods=['POST'])
    @admin_required
    def http_create_post():
        data = request.get_json()
        if not data.get('title'):
            return jsonify({'success': False, 'error': 'Title is required', 'code': 'validation'}), 400
        if not data.get('content'):
            return jsonify({'success': False, 'error': 'Content is required', 'code': 'validation'}), 400
        try:
            post = blog_post_usecase.process_create(**_create_fields(data))
            return jsonify({'success': True, 'message': 'Blog post created successfully',
                             'post': blog_post_to_dict(post)}), 201
        except Exception as e:
            logger.error(f"Error creating blog post: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to create blog post', 'code': 'internal_error'}), 500

    @blog_bp.route('/api/admin/blog/posts/<slug>', methods=['PUT'])
    @admin_required
    def http_update_post(slug):
        try:
            post = blog_post_usecase.process_update(slug=slug, fields=request.get_json())
            return jsonify({'success': True, 'message': 'Blog post updated successfully',
                             'post': blog_post_to_dict(post)})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Blog post not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Error updating blog post {slug}: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to update blog post', 'code': 'internal_error'}), 500

    @blog_bp.route('/api/admin/blog/posts/<slug>', methods=['DELETE'])
    @admin_required
    def http_delete_post(slug):
        try:
            blog_post_usecase.process_delete(slug=slug)
            return jsonify({'success': True, 'message': 'Blog post deleted successfully'})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Blog post not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Error deleting blog post {slug}: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to delete blog post', 'code': 'internal_error'}), 500

    @blog_bp.route('/api/blog/upload', methods=['POST'])
    @admin_required
    def http_upload_blog_image():
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'No file provided', 'code': 'validation'}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected', 'code': 'validation'}), 400
        ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            return jsonify({'success': False, 'error': 'Invalid file type. Allowed: png, jpg, jpeg, gif, webp',
                             'code': 'validation'}), 400
        try:
            filename = blog_post_usecase.process_upload(file, upload_folder=current_app.config['UPLOAD_FOLDER'])
            return jsonify({'success': True, 'image_url': f'/uploads/{filename}', 'filename': filename}), 201
        except Exception as e:
            logger.error(f"Error uploading blog image: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to upload image', 'code': 'internal_error'}), 500

    return blog_bp
