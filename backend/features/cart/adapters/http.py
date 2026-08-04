import logging
import uuid

from flask import Blueprint, request, jsonify, session

from features.cart.usecases import cart as cart_usecase
from features.cart.adapters.model import cart_to_dict

logger = logging.getLogger(__name__)

cart_bp = Blueprint('cart', __name__)

_CODE_BY_STATUS = {400: 'validation', 404: 'not_found'}


def _error_response(error: dict):
    body = {'success': False, 'error': error['message'],
            'code': error.get('code') or _CODE_BY_STATUS.get(error['status'], 'internal_error')}
    if 'available_stock' in error:
        body['available_stock'] = error['available_stock']
    return jsonify(body), error['status']


@cart_bp.route('/api/cart', methods=['GET'])
def http_get_cart():
    try:
        session_id = session.get('session_id', str(uuid.uuid4()))
        session['session_id'] = session_id
        cart = cart_usecase.get_cart(session_id=session_id)
        return jsonify({'success': True, 'cart': cart_to_dict(cart)})
    except Exception as e:
        logger.error(f"Error fetching cart: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to fetch cart', 'code': 'internal_error'}), 500


@cart_bp.route('/api/cart/add', methods=['POST'])
def http_add_to_cart():
    try:
        data = request.get_json()
        if 'product_id' not in data or 'quantity' not in data:
            return jsonify({'success': False, 'error': 'Missing product_id or quantity',
                             'code': 'validation'}), 400
        quantity = data['quantity']
        if not isinstance(quantity, int) or quantity < 1:
            return jsonify({'success': False, 'error': 'Quantity must be a positive integer',
                             'code': 'validation'}), 400

        session_id = session.get('session_id', str(uuid.uuid4()))
        session['session_id'] = session_id

        cart, error = cart_usecase.process_add(
            session_id=session_id, product_id=data['product_id'], quantity=quantity,
            variant_sku=data.get('variant_sku'), variant_name=data.get('variant_name'),
        )
        if error:
            return _error_response(error)
        return jsonify({'success': True, 'message': 'Item added to cart', 'cart': cart_to_dict(cart)})
    except Exception as e:
        logger.error(f"Error adding to cart: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to add item to cart', 'code': 'internal_error'}), 500


@cart_bp.route('/api/cart/update', methods=['PUT'])
def http_update_cart_item():
    try:
        data = request.get_json()
        if 'item_id' not in data or 'quantity' not in data:
            return jsonify({'success': False, 'error': 'Missing item_id or quantity', 'code': 'validation'}), 400
        quantity = data['quantity']
        if not isinstance(quantity, int) or quantity < 0:
            return jsonify({'success': False, 'error': 'Quantity must be a non-negative integer',
                             'code': 'validation'}), 400

        cart, error = cart_usecase.process_update_quantity(
            session_id=session.get('session_id'), item_id=data['item_id'], quantity=quantity,
        )
        if error:
            return _error_response(error)
        return jsonify({'success': True, 'message': 'Cart updated successfully', 'cart': cart_to_dict(cart)})
    except Exception as e:
        logger.error(f"Error updating cart: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to update cart', 'code': 'internal_error'}), 500


@cart_bp.route('/api/cart/remove/<int:item_id>', methods=['DELETE'])
def http_remove_from_cart(item_id):
    try:
        cart, error = cart_usecase.process_remove(session_id=session.get('session_id'), item_id=item_id)
        if error:
            return _error_response(error)
        return jsonify({'success': True, 'message': 'Item removed from cart', 'cart': cart_to_dict(cart)})
    except Exception as e:
        logger.error(f"Error removing from cart: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to remove item from cart',
                         'code': 'internal_error'}), 500


@cart_bp.route('/api/cart/clear', methods=['DELETE'])
def http_clear_cart():
    try:
        cart, error = cart_usecase.process_clear(session_id=session.get('session_id'))
        if error:
            return _error_response(error)
        return jsonify({'success': True, 'message': 'Cart cleared successfully', 'cart': cart_to_dict(cart)})
    except Exception as e:
        logger.error(f"Error clearing cart: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to clear cart', 'code': 'internal_error'}), 500
