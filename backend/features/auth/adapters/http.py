"""build_auth_blueprint(generate_auth_token, verify_token, login_required) is
a factory, not a module-level self-import back to app.py -- see
features/blog/adapters/http.py's docstring for why (Flask CLI multi-import
quirk). Session cookie writes (session['user_id'] = ...) stay here, not in
usecases -- usecases hold no framework context per architecture-new.md SS9.

/api/auth/verify keeps its own hand-rolled session/Bearer-token resolution
rather than using login_required: on a successful Bearer-token verification it
deliberately persists session['user_id']/['user_email'] as a side effect
(so a client that authenticates once via Bearer gets a working session cookie
for subsequent requests) -- login_required has no equivalent, so swapping it
in here would silently drop that behavior. /api/auth/profile has no such
side effect, so it uses login_required like every other protected route."""
import logging

from flask import Blueprint, request, jsonify, session, g

from extensions import limiter
from features.auth.usecases import user as user_usecase
from features.auth.adapters.model import user_to_dict

logger = logging.getLogger(__name__)

_CODE_BY_STATUS = {400: 'validation', 401: 'unauthorized', 403: 'forbidden', 409: 'conflict'}


def build_auth_blueprint(generate_auth_token, verify_token, login_required) -> Blueprint:
    auth_bp = Blueprint('auth', __name__)

    def _set_session(user):
        session['user_id'] = user.id
        session['user_email'] = user.email

    @auth_bp.route('/api/auth/register', methods=['POST'])
    @limiter.limit("5 per minute")
    def http_register_user():
        try:
            data = request.get_json()
            for field in ('email', 'password', 'first_name', 'last_name'):
                if field not in data or not data[field]:
                    return jsonify({'success': False, 'error': f'Missing required field: {field}',
                                     'code': 'validation'}), 400

            user, error = user_usecase.process_register(
                email=data['email'], password=data['password'],
                first_name=data['first_name'], last_name=data['last_name'], phone=data.get('phone', ''),
            )
            if error:
                code = error.get('code') or _CODE_BY_STATUS.get(error['status'], 'internal_error')
                return jsonify({'success': False, 'error': error['message'], 'code': code}), error['status']

            _set_session(user)
            return jsonify({
                'success': True, 'message': 'User registered successfully',
                'user': user_to_dict(user), 'token': generate_auth_token(user.id),
            }), 201
        except Exception as e:
            logger.error(f"Registration error: {str(e)}")
            return jsonify({'success': False, 'error': 'Registration failed', 'code': 'internal_error'}), 500

    @auth_bp.route('/api/auth/login', methods=['POST'])
    @limiter.limit("10 per minute")
    def http_login_user():
        try:
            data = request.get_json()
            if not data.get('email') or not data.get('password'):
                return jsonify({'success': False, 'error': 'Email and password are required',
                                 'code': 'validation'}), 400

            user, error = user_usecase.process_login(email=data['email'], password=data['password'])
            if error:
                code = error.get('code') or _CODE_BY_STATUS.get(error['status'], 'internal_error')
                return jsonify({'success': False, 'error': error['message'], 'code': code}), error['status']

            _set_session(user)
            return jsonify({
                'success': True, 'message': 'Login successful',
                'user': user_to_dict(user), 'token': generate_auth_token(user.id),
            })
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            return jsonify({'success': False, 'error': 'Login failed', 'code': 'internal_error'}), 500

    @auth_bp.route('/api/auth/logout', methods=['POST'])
    def http_logout_user():
        try:
            session.clear()
            return jsonify({'success': True, 'message': 'Logged out successfully'})
        except Exception as e:
            logger.error(f"Logout error: {str(e)}")
            return jsonify({'success': False, 'error': 'Logout failed', 'code': 'internal_error'}), 500

    @auth_bp.route('/api/auth/verify', methods=['GET'])
    def http_verify_auth():
        try:
            user_id = session.get('user_id')
            if not user_id:
                auth_header = request.headers.get('Authorization')
                if auth_header and auth_header.startswith('Bearer '):
                    token = auth_header.split(' ')[1]
                    user_id = verify_token(token)
                    if user_id:
                        session['user_id'] = user_id
                        user = user_usecase.get_profile(user_id=user_id)
                        if user:
                            session['user_email'] = user.email

            if not user_id:
                return jsonify({'success': False, 'valid': False, 'error': 'No active session',
                                 'code': 'unauthorized'}), 401

            user = user_usecase.get_profile(user_id=user_id)
            if not user or not user.is_active:
                session.clear()
                return jsonify({'success': False, 'valid': False, 'error': 'Invalid user',
                                 'code': 'unauthorized'}), 401

            return jsonify({'success': True, 'valid': True, 'user': user_to_dict(user)})
        except Exception as e:
            logger.error(f"Auth verification error: {str(e)}")
            return jsonify({'success': False, 'valid': False, 'error': 'Verification failed',
                             'code': 'internal_error'}), 500

    @auth_bp.route('/api/auth/profile', methods=['GET'])
    @login_required
    def http_get_user_profile():
        try:
            user = user_usecase.get_profile(user_id=g.current_user.id)
            if not user:
                return jsonify({'success': False, 'error': 'User not found', 'code': 'not_found'}), 404

            return jsonify({'success': True, 'user': user_to_dict(user)})
        except Exception as e:
            logger.error(f"Profile fetch error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to fetch profile',
                             'code': 'internal_error'}), 500

    @auth_bp.route('/api/auth/profile', methods=['PUT'])
    @login_required
    def http_update_user_profile():
        try:
            if not user_usecase.get_profile(user_id=g.current_user.id):
                return jsonify({'success': False, 'error': 'User not found', 'code': 'not_found'}), 404

            user = user_usecase.process_update_profile(user_id=g.current_user.id, fields=request.get_json())
            return jsonify({'success': True, 'message': 'Profile updated successfully',
                             'user': user_to_dict(user)})
        except Exception as e:
            logger.error(f"Profile update error: {str(e)}")
            return jsonify({'success': False, 'error': 'Failed to update profile',
                             'code': 'internal_error'}), 500

    @auth_bp.route('/api/auth/google', methods=['POST'])
    @limiter.limit("10 per minute")
    def http_google_oauth_login():
        try:
            data = request.get_json()
            user_data = data['user_info'] if 'user_info' in data else data

            if not user_data.get('email'):
                return jsonify({'success': False, 'error': 'Email is required', 'code': 'validation'}), 400

            user, error = user_usecase.process_google_login(
                email=user_data['email'], given_name=user_data.get('given_name', ''),
                family_name=user_data.get('family_name', ''), sub=user_data.get('sub', ''),
            )
            if error:
                code = error.get('code') or _CODE_BY_STATUS.get(error['status'], 'internal_error')
                return jsonify({'success': False, 'error': error['message'], 'code': code}), error['status']

            _set_session(user)
            return jsonify({
                'success': True, 'message': 'Login successful',
                'user': user_to_dict(user), 'token': generate_auth_token(user.id),
            })
        except Exception as e:
            logger.error(f"Google OAuth error: {str(e)}")
            return jsonify({'success': False, 'error': 'Google authentication failed',
                             'code': 'internal_error'}), 500

    return auth_bp
