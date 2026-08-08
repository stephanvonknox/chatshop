"""
Google OAuth Authentication Service
Self-hosted implementation for acme-storefront.in
"""

import logging
from datetime import datetime
from google.oauth2 import id_token
from google.auth.transport import requests
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class GoogleAuthService:
    """Service for handling Google OAuth authentication on self-hosted server"""
    
    @staticmethod
    def verify_token(token: str, client_id: str) -> Dict:
        """
        Verify Google ID token with Google's servers
        
        Args:
            token (str): Google ID token from frontend
            client_id (str): Your Google OAuth Client ID
            
        Returns:
            dict: User information from Google
            
        Raises:
            ValueError: If token is invalid
        """
        try:
            # Verify token with Google's servers (they handle the crypto)
            idinfo = id_token.verify_oauth2_token(
                token, 
                requests.Request(), 
                client_id
            )
            
            # Verify token issuer
            if idinfo['iss'] not in ['accounts.google.com', 'https://accounts.google.com']:
                raise ValueError('Invalid token issuer')
            
            # Verify email is present
            if not idinfo.get('email'):
                raise ValueError('No email in token')
            
            # Verify email is verified by Google
            if not idinfo.get('email_verified', False):
                raise ValueError('Email not verified by Google')
            
            logger.info(f"✅ Google token verified for: {idinfo['email']}")
            
            return idinfo
            
        except ValueError as e:
            logger.warning(f"❌ Google token verification failed: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"💥 Unexpected error verifying Google token: {str(e)}", exc_info=True)
            raise ValueError('Token verification failed')
    
    @staticmethod
    def find_or_create_user(google_user_info: Dict, User, db) -> 'User':
        """
        Find existing user or create new user from Google info
        
        Args:
            google_user_info (dict): User info from Google token
            User: User model class
            db: Database session
            
        Returns:
            User: User object
        """
        email = google_user_info['email']
        google_id = google_user_info['sub']
        
        # Try to find user by Google ID first
        user = User.query.filter_by(google_id=google_id).first()
        
        if user:
            # Update existing Google user
            logger.info(f"🔄 Existing Google user found: {email}")
            GoogleAuthService._update_user_from_google(user, google_user_info, db)
            return user
        
        # Try to find user by email (might have registered with email/password)
        user = User.query.filter_by(email=email).first()
        
        if user:
            # Link existing email/password account with Google
            logger.info(f"🔗 Linking existing email account with Google: {email}")
            user.google_id = google_id
            user.auth_provider = 'google'
            GoogleAuthService._update_user_from_google(user, google_user_info, db)
            return user
        
        # Create new user
        logger.info(f"✨ Creating new Google user: {email}")
        user = GoogleAuthService._create_user_from_google(google_user_info, User, db)
        return user
    
    @staticmethod
    def _create_user_from_google(google_user_info: Dict, User, db) -> 'User':
        """Create new user from Google info"""
        name_parts = google_user_info.get('name', '').split(' ', 1)
        
        user = User(
            email=google_user_info['email'],
            google_id=google_user_info['sub'],
            first_name=name_parts[0] if name_parts else 'User',
            last_name=name_parts[1] if len(name_parts) > 1 else '',
            profile_picture=google_user_info.get('picture', ''),
            email_verified=True,  # Google verifies emails
            auth_provider='google',
            last_login=datetime.utcnow()
        )
        
        db.session.add(user)
        db.session.commit()
        
        logger.info(f"👤 New Google user created: {user.email} (ID: {user.id})")
        return user
    
    @staticmethod
    def _update_user_from_google(user, google_user_info: Dict, db) -> None:
        """Update existing user with latest Google info"""
        user.profile_picture = google_user_info.get('picture', user.profile_picture)
        user.email_verified = True
        user.last_login = datetime.utcnow()
        
        # Reset failed login attempts on successful OAuth
        user.failed_login_attempts = 0
        user.locked_until = None
        
        db.session.commit()
        
        logger.info(f"🔄 User updated from Google: {user.email}")
