"""build_catalog_blueprint(admin_required) is a factory, not a module-level
self-import back to app.py -- see features/blog/adapters/http.py's docstring
for why (Flask CLI multi-import quirk)."""
import logging

from flask import Blueprint, request, jsonify, session, current_app, g

from errors import NotFoundError, ConflictError, ValidationError
from features.catalog.usecases import category as category_usecase
from features.catalog.usecases import product as product_usecase
from features.catalog.adapters.model import category_to_dict, product_to_dict, review_to_dict

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}


def _pagination_meta(paginated):
    return {
        'page': paginated.page, 'pages': paginated.pages, 'per_page': paginated.per_page,
        'total': paginated.total, 'has_next': paginated.has_next, 'has_prev': paginated.has_prev,
    }


def build_catalog_blueprint(admin_required, login_required) -> Blueprint:
    catalog_bp = Blueprint('catalog', __name__)

    # --- Public products ----------------------------------------------------

    @catalog_bp.route('/api/products', methods=['GET'])
    def http_list_products():
        try:
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 12, type=int), 100)
            products = product_usecase.list_active(
                category_id=request.args.get('category_id', type=int),
                search=request.args.get('search', '').strip(),
                featured=request.args.get('featured', type=bool),
                min_price=request.args.get('min_price', type=float),
                max_price=request.args.get('max_price', type=float),
                sort_by=request.args.get('sort', 'name'),
                page=page, per_page=per_page,
            )
            return jsonify({
                'success': True,
                'products': [product_to_dict(p) for p in products.items],
                'pagination': _pagination_meta(products),
            })
        except Exception as e:
            logger.error(f"Error fetching products: {str(e)}")
            return jsonify({'success': False, 'error': f'Failed to fetch products: {str(e)}',
                             'code': 'internal_error'}), 500

    @catalog_bp.route('/api/products/<slug>', methods=['GET'])
    def http_get_product_by_slug(slug):
        try:
            product = product_usecase.find_active_by_slug(slug=slug)
            if not product:
                return jsonify({'success': False, 'error': 'Product not found', 'code': 'not_found'}), 404
            review_names = product_usecase.get_review_author_names(reviews=product.reviews)
            return jsonify({'success': True, 'product': product_to_dict(product, include_reviews=True,
                                                                          review_author_names=review_names)})
        except Exception as e:
            logger.error(f"Error fetching product {slug}: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch product',
                             'code': 'internal_error'}), 500

    # Previously unauthenticated -- every review was attributed to
    # user_id=1 regardless of who actually posted it (a real bug, not an
    # intentional anonymous-review feature). Nothing in frontend/ calls this
    # route (grepped, confirmed), so gating it is a pure correctness fix
    # with no live-site impact. See docs/API.md "Known gaps" for the
    # disclosure this replaces.
    @catalog_bp.route('/api/products/<int:product_id>/reviews', methods=['POST'])
    @login_required
    def http_add_product_review(product_id):
        try:
            data = request.get_json()
            for field in ('rating', 'title', 'comment'):
                if field not in data:
                    return jsonify({'success': False, 'error': f'Missing required field: {field}',
                                     'code': 'validation'}), 400

            rating = data.get('rating')
            if not isinstance(rating, int) or rating < 1 or rating > 5:
                return jsonify({'success': False, 'error': 'Rating must be between 1 and 5',
                                 'code': 'validation'}), 400

            review = product_usecase.process_add_review(
                product_id=product_id, user_id=g.current_user.id,
                rating=rating, title=data.get('title'), comment=data.get('comment'),
            )
            author_name = product_usecase.get_review_author_names(reviews=[review]).get(review.id, "Anonymous")
            return jsonify({'success': True, 'message': 'Review added successfully',
                             'review': review_to_dict(review, author_name)}), 201
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Product not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Error adding review: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to add review', 'code': 'internal_error'}), 500

    # --- Public categories ----------------------------------------------------

    @catalog_bp.route('/api/categories', methods=['GET'])
    def http_list_categories():
        try:
            categories = category_usecase.list_active()
            return jsonify({'success': True, 'categories': [category_to_dict(c) for c in categories]})
        except Exception as e:
            logger.error(f"Error fetching categories: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch categories',
                             'code': 'internal_error'}), 500

    # --- Admin products ----------------------------------------------------

    @catalog_bp.route('/api/admin/products', methods=['GET'])
    @admin_required
    def http_list_admin_products():
        try:
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 20, type=int), 100)
            products = product_usecase.list_for_admin(
                search=request.args.get('search', '').strip(), page=page, per_page=per_page,
            )
            return jsonify({
                'success': True,
                'products': [product_to_dict(p) for p in products.items],
                'pagination': _pagination_meta(products),
            })
        except Exception as e:
            logger.error(f"Admin products error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch products',
                             'code': 'internal_error'}), 500

    @catalog_bp.route('/api/admin/products', methods=['POST'])
    @admin_required
    def http_create_admin_product():
        data = request.get_json()
        logger.info(f"Received product data: {data}")
        for field in ('name', 'price'):
            if field not in data or not data[field]:
                logger.error(f"Missing required field: {field}, data: {data}")
                return jsonify({'success': False, 'error': f'Missing required field: {field}',
                                 'code': 'validation'}), 400
        try:
            product = product_usecase.process_create(data=data)
            return jsonify({'success': True, 'message': 'Product created successfully',
                             'product': product_to_dict(product)}), 201
        except ConflictError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 409
        except Exception as e:
            logger.error(f"Product creation error: {str(e)}")
            return jsonify({'success': False, 'error': f'Failed to create product: {str(e)}',
                             'code': 'internal_error'}), 500

    @catalog_bp.route('/api/admin/products/<int:product_id>', methods=['PUT'])
    @admin_required
    def http_update_admin_product(product_id):
        try:
            product = product_usecase.process_update(product_id=product_id, fields=request.get_json())
            return jsonify({'success': True, 'message': 'Product updated successfully',
                             'product': product_to_dict(product)})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Product not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Product update error: {str(e)}")
            return jsonify({'success': False, 'error': f'Failed to update product: {str(e)}',
                             'code': 'internal_error'}), 500

    @catalog_bp.route('/api/admin/products/<int:product_id>', methods=['DELETE'])
    @admin_required
    def http_delete_admin_product(product_id):
        try:
            logger.info(f"DELETE request for product {product_id}")
            product = product_usecase.process_delete(product_id=product_id)
            logger.info(f"Product {product_id} ({product.name}) successfully deleted (soft delete)")
            return jsonify({'success': True, 'message': 'Product deleted successfully'})
        except NotFoundError:
            logger.warning(f"Product {product_id} not found")
            return jsonify({'success': False, 'error': 'Product not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Product deletion error: {str(e)}")
            return jsonify({'success': False, 'error': f'Failed to delete product: {str(e)}',
                             'code': 'internal_error'}), 500

    # Dual-registered intentionally -- catalog's own upload UI calls
    # /api/product/upload, the shared admin upload widget calls
    # /api/admin/upload-image; both hit this one handler. See docs/API.md
    # "Dual-concern endpoints".
    @catalog_bp.route('/api/product/upload', methods=['POST'])
    @catalog_bp.route('/api/admin/upload-image', methods=['POST'])
    @admin_required
    def http_upload_product_image():
        try:
            file = request.files.get('file') or request.files.get('image')
            if not file:
                return jsonify({'success': False, 'error': 'No file provided', 'code': 'validation'}), 400
            if file.filename == '':
                return jsonify({'success': False, 'error': 'No file selected', 'code': 'validation'}), 400
            ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                return jsonify({'success': False, 'error': 'Invalid file type. Allowed: png, jpg, jpeg, webp',
                                 'code': 'validation'}), 400

            file.seek(0, 2)  # SEEK_END
            file_size = file.tell()
            file.seek(0)
            if file_size > 5 * 1024 * 1024:
                return jsonify({'success': False, 'error': 'File size must be less than 5MB',
                                 'code': 'validation'}), 400

            filename = product_usecase.process_upload(file, upload_folder=current_app.config['UPLOAD_FOLDER'])
            image_url = f"/uploads/{filename}"
            logger.info(f"Product image uploaded: {filename}")
            return jsonify({'success': True, 'url': image_url, 'image_url': image_url, 'filename': filename}), 201
        except Exception as e:
            logger.error(f"Error uploading product image: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to upload image', 'code': 'internal_error'}), 500

    # --- Admin categories ----------------------------------------------------

    @catalog_bp.route('/api/admin/categories', methods=['GET'])
    @admin_required
    def http_list_admin_categories():
        try:
            categories = category_usecase.list_all()
            return jsonify({'success': True, 'categories': [category_to_dict(c) for c in categories]})
        except Exception as e:
            logger.error(f"Error fetching admin categories: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch categories',
                             'code': 'internal_error'}), 500

    @catalog_bp.route('/api/admin/categories', methods=['POST'])
    @admin_required
    def http_create_admin_category():
        data = request.get_json()
        try:
            category = category_usecase.process_create(
                name=data.get('name'), slug=data.get('slug'), description=data.get('description', ''),
                is_active=data.get('is_active', True), sort_order=data.get('sort_order', 0),
            )
            return jsonify({'success': True, 'message': 'Category created successfully',
                             'category': category_to_dict(category)}), 201
        except ValidationError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
        except ConflictError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 409
        except Exception as e:
            logger.error(f"Category creation error: {str(e)}")
            return jsonify({'success': False, 'error': f'Failed to create category: {str(e)}',
                             'code': 'internal_error'}), 500

    @catalog_bp.route('/api/admin/categories/<int:category_id>', methods=['PUT'])
    @admin_required
    def http_update_admin_category(category_id):
        try:
            category = category_usecase.process_update(category_id=category_id, fields=request.get_json())
            return jsonify({'success': True, 'message': 'Category updated successfully',
                             'category': category_to_dict(category)})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Category not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Category update error: {str(e)}")
            return jsonify({'success': False, 'error': f'Failed to update category: {str(e)}',
                             'code': 'internal_error'}), 500

    @catalog_bp.route('/api/admin/categories/<int:category_id>', methods=['DELETE'])
    @admin_required
    def http_delete_admin_category(category_id):
        try:
            category_usecase.process_delete(category_id=category_id)
            return jsonify({'success': True, 'message': 'Category deleted successfully'})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Category not found', 'code': 'not_found'}), 404
        except ValidationError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
        except Exception as e:
            logger.error(f"Category deletion error: {str(e)}")
            return jsonify({'success': False, 'error': f'Failed to delete category: {str(e)}',
                             'code': 'internal_error'}), 500

    return catalog_bp
