"""build_promotions_blueprint(admin_required) is a factory, not a module-
level self-import back to app.py -- see features/blog/adapters/http.py's
docstring for why (Flask CLI multi-import quirk)."""
import logging

from flask import Blueprint, request, jsonify

from errors import NotFoundError, ConflictError
from features.promotions.usecases import promo_code as promo_usecase
from features.promotions.adapters.model import promo_code_to_dict

logger = logging.getLogger(__name__)


def _create_fields(data):
    return dict(
        code=data['code'], discount_type=data['discount_type'], discount_value=data['discount_value'],
        discount_cap=data.get('discount_cap'), minimum_order_amount=data.get('minimum_order_amount', 0),
        usage_limit=data.get('usage_limit'), is_active=data.get('is_active', True),
        valid_until=data.get('expires_at'),
    )


def build_promotions_blueprint(admin_required) -> Blueprint:
    promotions_bp = Blueprint('promotions', __name__)

    @promotions_bp.route('/api/promo/validate', methods=['POST'])
    def http_validate_promo_code():
        try:
            data = request.get_json()
            logger.info(f"Promo validation request: {data}")
            if 'code' not in data:
                return jsonify({'success': False, 'error': 'Missing promo code', 'code': 'validation'}), 400

            code = data['code'].upper().strip()
            order_amount = data.get('order_amount', 0)
            logger.info(f"Looking for promo code: {code}, order amount: {order_amount}")

            promo = promo_usecase.find_by_code(code=code)
            if not promo:
                logger.warning(f"Promo code not found: {code}")
                all_codes = promo_usecase.list_all()
                logger.info(f"Available promo codes: {[p.code for p in all_codes]}")
                return jsonify({'success': False, 'error': 'Invalid promo code', 'code': 'not_found'}), 404

            logger.info(f"Found promo: {promo.code}, active: {promo.is_active}, expires: {promo.valid_until}")
            if not promo_usecase.check_promo_validity(promo, order_amount=order_amount):
                logger.warning(f"Promo code validation failed for {code}")
                return jsonify({'success': False, 'error': 'Promo code is not valid or has expired',
                                 'code': 'validation'}), 400

            discount_amount = promo_usecase.calculate_discount(promo, order_amount=order_amount)
            logger.info(f"Promo code {code} validated successfully, discount: {discount_amount}")
            return jsonify({'success': True, 'valid': True, 'promo': promo_code_to_dict(promo),
                             'discount_amount': discount_amount})
        except Exception as e:
            logger.error(f"Error validating promo code: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to validate promo code',
                             'code': 'internal_error'}), 500

    @promotions_bp.route('/api/admin/promo-codes/stats', methods=['GET'])
    @admin_required
    def http_get_promo_code_stats():
        try:
            stats, promos = promo_usecase.compute_stats()
            return jsonify({'success': True, 'stats': stats, 'promo_codes': [promo_code_to_dict(p) for p in promos]})
        except Exception as e:
            logger.error(f"Promo code stats error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch promo code statistics',
                             'code': 'internal_error'}), 500

    @promotions_bp.route('/api/admin/promo-codes', methods=['POST'])
    @admin_required
    def http_create_promo_code():
        data = request.get_json()
        for field in ('code', 'discount_type', 'discount_value'):
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}',
                                 'code': 'validation'}), 400
        try:
            promo = promo_usecase.process_create(**_create_fields(data))
            return jsonify({'success': True, 'message': 'Promo code created successfully',
                             'promo_code': promo_code_to_dict(promo)}), 201
        except ConflictError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 409
        except Exception as e:
            logger.error(f"Promo code creation error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to create promo code',
                             'code': 'internal_error'}), 500

    @promotions_bp.route('/api/admin/promo-codes/<int:promo_id>', methods=['PUT'])
    @admin_required
    def http_update_promo_code(promo_id):
        try:
            promo = promo_usecase.process_update(promo_id=promo_id, fields=request.get_json())
            return jsonify({'success': True, 'message': 'Promo code updated successfully',
                             'promo_code': promo_code_to_dict(promo)})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Promo code not found', 'code': 'not_found'}), 404
        except ConflictError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 409
        except Exception as e:
            logger.error(f"Promo code update error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to update promo code',
                             'code': 'internal_error'}), 500

    @promotions_bp.route('/api/admin/promo-codes/<int:promo_id>', methods=['DELETE'])
    @admin_required
    def http_delete_promo_code(promo_id):
        try:
            promo_usecase.process_delete(promo_id=promo_id)
            return jsonify({'success': True, 'message': 'Promo code deleted successfully'})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Promo code not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Promo code deletion error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to delete promo code',
                             'code': 'internal_error'}), 500

    @promotions_bp.route('/api/admin/promo-codes', methods=['GET'])
    @admin_required
    def http_list_promo_codes():
        try:
            promos = promo_usecase.list_all(order_by_created_desc=True)
            return jsonify({'success': True, 'promo_codes': [promo_code_to_dict(p) for p in promos]})
        except Exception as e:
            logger.error(f"Get promo codes error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch promo codes',
                             'code': 'internal_error'}), 500

    return promotions_bp
