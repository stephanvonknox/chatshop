"""build_wishlist_blueprint(login_required) is a factory, not a module-level
self-import back to app.py -- see features/blog/adapters/http.py's docstring
for why (Flask CLI multi-import quirk)."""
import logging

from flask import Blueprint, request, jsonify, g

from errors import NotFoundError
from features.wishlist.usecases import wishlist_item as wishlist_usecase
from features.wishlist.adapters.model import wishlist_item_to_dict

logger = logging.getLogger(__name__)


def build_wishlist_blueprint(login_required) -> Blueprint:
    wishlist_bp = Blueprint('wishlist', __name__)

    @wishlist_bp.route('/api/wishlist', methods=['GET'])
    @login_required
    def http_list_wishlist():
        try:
            items = wishlist_usecase.list_for_user(user_id=g.current_user.id)
            return jsonify({'success': True, 'wishlist': [wishlist_item_to_dict(i) for i in items]})
        except Exception as e:
            logger.error(f"Error fetching wishlist: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch wishlist', 'code': 'internal_error'}), 500

    @wishlist_bp.route('/api/wishlist/add', methods=['POST'])
    @login_required
    def http_add_to_wishlist():
        try:
            data = request.get_json() or {}
            product_id = data.get('product_id')
            if not product_id:
                return jsonify({'success': False, 'error': 'product_id is required', 'code': 'validation'}), 400

            item, created = wishlist_usecase.process_add(user_id=g.current_user.id, product_id=product_id)
            if item is None:
                return jsonify({'success': False, 'error': 'Product not found', 'code': 'not_found'}), 404
            if not created:
                return jsonify({'success': True, 'message': 'Product already in wishlist',
                                 'item': wishlist_item_to_dict(item)}), 200
            return jsonify({'success': True, 'message': 'Added to wishlist',
                             'item': wishlist_item_to_dict(item)}), 201
        except Exception as e:
            logger.error(f"Error adding to wishlist: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to add to wishlist',
                             'code': 'internal_error'}), 500

    @wishlist_bp.route('/api/wishlist/remove/<int:item_id>', methods=['DELETE'])
    @login_required
    def http_remove_from_wishlist(item_id):
        try:
            wishlist_usecase.process_remove(item_id=item_id, user_id=g.current_user.id)
            return jsonify({'success': True, 'message': 'Removed from wishlist'})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Wishlist item not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Error removing from wishlist: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to remove from wishlist',
                             'code': 'internal_error'}), 500

    return wishlist_bp
