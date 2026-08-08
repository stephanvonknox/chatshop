import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Settings:
    """Centralizes every os.environ.get() call app.py used to make inline.
    Field values and defaults are unchanged from the original scattered reads
    -- this only moves where they're read from, not what they resolve to."""

    # Core Flask
    flask_env: str
    secret_key: str
    database_url: str
    upload_folder: str
    port: int

    # SMTP / email
    email_sender: str
    email_recipient: str
    smtp_server: str
    smtp_port: int
    smtp_username: str
    smtp_password: str

    # PhonePe V2 API (OAuth-based)
    phonepe_client_id: Optional[str]
    phonepe_client_secret: Optional[str]
    phonepe_client_version: str

    # PhonePe legacy V1 API (for backward compatibility)
    phonepe_merchant_id: Optional[str]
    phonepe_salt_key: Optional[str]
    phonepe_salt_index: str

    phonepe_env: str
    phonepe_webhook_user: str
    phonepe_webhook_pass: Optional[str]

    @classmethod
    def from_env(cls) -> "Settings":
        is_production = os.environ.get('FLASK_ENV') != 'development'
        secret_key = os.environ.get('SECRET_KEY')
        if not secret_key:
            if is_production:
                raise RuntimeError(
                    'SECRET_KEY environment variable is not set. Refusing to start with an '
                    'insecure default in production (set FLASK_ENV=development to bypass locally).'
                )
            secret_key = 'acme-storefront-secret-key-2024'  # dev-only fallback

        email_sender = os.environ.get('EMAIL_SENDER', 'noreply@acme-storefront.in')

        return cls(
            flask_env=os.environ.get('FLASK_ENV', 'production'),
            secret_key=secret_key,
            database_url=os.environ.get('DATABASE_URL', 'sqlite:///acme_storefront.db'),
            upload_folder=os.environ.get('UPLOAD_FOLDER', os.path.join('/var/www/html', 'uploads')),
            port=int(os.environ.get('PORT', 5000)),
            email_sender=email_sender,
            email_recipient=os.environ.get('EMAIL_RECIPIENT', 'acmestorefront@gmail.com'),
            smtp_server=os.environ.get('SMTP_SERVER', 'smtp.gmail.com'),
            smtp_port=int(os.environ.get('SMTP_PORT', '587')),
            smtp_username=os.environ.get('SMTP_USERNAME', email_sender),
            smtp_password=os.environ.get('SMTP_PASSWORD', ''),
            phonepe_client_id=os.environ.get('PHONEPE_CLIENT_ID'),
            phonepe_client_secret=os.environ.get('PHONEPE_CLIENT_SECRET'),
            phonepe_client_version=os.environ.get('PHONEPE_CLIENT_VERSION', '1'),
            phonepe_merchant_id=os.environ.get('PHONEPE_MERCHANT_ID'),
            phonepe_salt_key=os.environ.get('PHONEPE_SALT_KEY'),
            phonepe_salt_index=os.environ.get('PHONEPE_SALT_INDEX', '1'),
            phonepe_env=os.environ.get('PHONEPE_ENV', 'production'),
            phonepe_webhook_user=os.environ.get('PHONEPE_WEBHOOK_USER', 'acme-storefrontadmin'),
            phonepe_webhook_pass=os.environ.get('PHONEPE_WEBHOOK_PASS'),
        )
