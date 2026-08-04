"""build_certification_blueprint(admin_required) is a factory, not a module-
level self-import back to app.py -- see features/blog/adapters/http.py's
docstring for why (Flask CLI multi-import quirk)."""
import logging
import os

from flask import Blueprint, request, jsonify, g, current_app

from features.certification.usecases import certification as certification_usecase

logger = logging.getLogger(__name__)


def build_certification_blueprint(admin_required) -> Blueprint:
    certification_bp = Blueprint('certification', __name__)

    @certification_bp.route('/api/certification/upload', methods=['POST'])
    @admin_required
    def http_upload_certification():
        try:
            # g.current_user is set by admin_required (session cookie or
            # Bearer token) -- previously this re-checked session.get('user_id')
            # directly, which wrongly 401'd Bearer-token admins who'd already
            # passed the decorator above.
            user_id = g.current_user.id

            if 'pdf' not in request.files:
                return jsonify({'success': False, 'error': 'No file part', 'code': 'validation'}), 400
            file = request.files['pdf']
            if not file or file.filename == '':
                return jsonify({'success': False, 'error': 'No file selected', 'code': 'validation'}), 400
            if not file.filename.lower().endswith('.pdf'):
                return jsonify({'success': False, 'error': 'Only PDF files are allowed',
                                 'code': 'validation'}), 400

            upload_root = current_app.config.get('UPLOAD_FOLDER') or os.path.join('..', 'uploads')
            file_url, metadata_write_ok = certification_usecase.process_upload(
                file, upload_root=upload_root, uploaded_by=user_id,
            )
            if not metadata_write_ok:
                logger.error("Failed to write latest certification metadata")

            logger.info(f"User {user_id} uploaded certification: {file_url}")
            return jsonify({'success': True, 'file_url': file_url}), 200
        except Exception as e:
            logger.error(f"Certification upload error: {str(e)}")
            return jsonify({'success': False, 'error': 'Upload failed', 'code': 'internal_error'}), 500

    @certification_bp.route('/api/certification/latest', methods=['GET'])
    def http_get_latest_certification():
        try:
            upload_root = current_app.config.get('UPLOAD_FOLDER') or os.path.join('..', 'uploads')
            latest = certification_usecase.find_latest(upload_root=upload_root)
            if latest is None:
                return jsonify({'success': False, 'found': False, 'message': 'No certification available',
                                 'code': 'not_found'}), 404
            return jsonify({'success': True, 'found': True, 'certification': latest}), 200
        except Exception as e:
            logger.error(f"Failed to fetch latest certification: {e}")
            return jsonify({'success': False, 'found': False, 'error': 'Failed to fetch certification',
                             'code': 'internal_error'}), 500

    return certification_bp
