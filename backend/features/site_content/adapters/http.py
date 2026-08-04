"""build_site_content_blueprint(admin_required) is a factory, not a module-
level self-import back to app.py -- see features/blog/adapters/http.py's
docstring for why (Flask CLI multi-import quirk)."""
import logging

from flask import Blueprint, request, jsonify, current_app

from errors import ValidationError, NotFoundError
from features.site_content.usecases import site_setting as site_setting_usecase
from features.site_content.usecases import carousel_image as carousel_usecase
from features.site_content.adapters.model import carousel_image_to_dict

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def build_site_content_blueprint(admin_required) -> Blueprint:
    site_content_bp = Blueprint('site_content', __name__)

    # --- Carousel ---------------------------------------------------------

    @site_content_bp.route('/api/carousel', methods=['GET'])
    def http_list_carousel_images():
        try:
            images = carousel_usecase.list_active()
            return jsonify({'success': True, 'images': [carousel_image_to_dict(i) for i in images]})
        except Exception as e:
            logger.error(f"Error getting carousel images: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to get carousel images',
                             'code': 'internal_error'}), 500

    @site_content_bp.route('/api/carousel', methods=['POST'])
    @admin_required
    def http_create_carousel_image():
        data = request.get_json()
        if 'image_url' not in data:
            return jsonify({'success': False, 'error': 'Missing image_url', 'code': 'validation'}), 400
        try:
            image = carousel_usecase.process_create(image_url=data['image_url'], alt_text=data.get('alt_text', ''))
            return jsonify({'success': True, 'image': carousel_image_to_dict(image)}), 201
        except Exception as e:
            logger.error(f"Error adding carousel image: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to add carousel image',
                             'code': 'internal_error'}), 500

    @site_content_bp.route('/api/carousel/<int:image_id>', methods=['DELETE'])
    @admin_required
    def http_delete_carousel_image(image_id):
        try:
            carousel_usecase.process_delete(image_id=image_id)
            return jsonify({'success': True, 'message': 'Carousel image deleted successfully'})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Carousel image not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Error deleting carousel image: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to delete carousel image',
                             'code': 'internal_error'}), 500

    @site_content_bp.route('/api/carousel/<int:image_id>', methods=['PUT'])
    @admin_required
    def http_update_carousel_image(image_id):
        try:
            image = carousel_usecase.process_update(image_id=image_id, fields=request.get_json())
            return jsonify({'success': True, 'image': carousel_image_to_dict(image)})
        except NotFoundError:
            return jsonify({'success': False, 'error': 'Carousel image not found', 'code': 'not_found'}), 404
        except Exception as e:
            logger.error(f"Error updating carousel image: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to update carousel image',
                             'code': 'internal_error'}), 500

    @site_content_bp.route('/api/carousel/upload', methods=['POST'])
    @admin_required
    def http_upload_carousel_image():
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
            filename = carousel_usecase.process_upload(file, upload_folder=current_app.config['UPLOAD_FOLDER'])
            return jsonify({'success': True, 'image_url': f'/uploads/{filename}', 'filename': filename}), 201
        except Exception as e:
            logger.error(f"Error uploading carousel image: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to upload image', 'code': 'internal_error'}), 500

    # --- GST ----------------------------------------------------------------

    @site_content_bp.route('/api/gst', methods=['GET'])
    def http_get_gst_rate():
        try:
            return jsonify({'success': True, 'gst_rate': site_setting_usecase.get_gst_rate()})
        except Exception as e:
            logger.error(f"Get GST rate error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch GST rate', 'code': 'internal_error'}), 500

    @site_content_bp.route('/api/admin/gst', methods=['PUT'])
    @admin_required
    def http_update_gst_rate():
        data = request.get_json() or {}
        if 'gst_rate' not in data:
            return jsonify({'success': False, 'error': 'gst_rate is required', 'code': 'validation'}), 400
        try:
            rate = site_setting_usecase.process_gst_rate_update(raw_rate=data.get('gst_rate'))
            return jsonify({'success': True, 'gst_rate': rate})
        except ValidationError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
        except Exception as e:
            logger.error(f"Update GST rate error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to update GST rate', 'code': 'internal_error'}), 500

    # --- Shipping settings ----------------------------------------------------

    @site_content_bp.route('/api/shipping-settings', methods=['GET'])
    def http_get_shipping_settings():
        try:
            regions, costs = site_setting_usecase.get_shipping_settings()
            return jsonify({'success': True, 'regions': regions, 'costs': costs})
        except Exception as e:
            logger.error(f"Get shipping settings error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch shipping settings',
                             'code': 'internal_error'}), 500

    @site_content_bp.route('/api/admin/shipping-settings', methods=['PUT'])
    @admin_required
    def http_update_shipping_settings():
        data = request.get_json() or {}
        try:
            regions, costs = site_setting_usecase.process_shipping_settings_update(
                regions_in=data.get('regions', []), costs_in=data.get('costs', {}),
            )
            return jsonify({'success': True, 'regions': regions, 'costs': costs})
        except ValidationError as e:
            return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
        except Exception as e:
            logger.error(f"Update shipping settings error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to update shipping settings',
                             'code': 'internal_error'}), 500

    return site_content_bp
