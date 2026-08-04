import logging
from datetime import datetime, timedelta

from extensions import db
from settings import Settings
from clients.messaging.smtp_email import send_email
from features.notifications.domains import email_log as email_log_ops

logger = logging.getLogger(__name__)
settings = Settings.from_env()


def send_and_log(subject: str, html_content: str, to_email: str = None, order_number: str = None) -> bool:
    to_email = to_email or settings.email_recipient
    try:
        send_email(
            subject, html_content, to_email,
            sender=settings.email_sender, smtp_server=settings.smtp_server, smtp_port=settings.smtp_port,
            smtp_username=settings.smtp_username, smtp_password=settings.smtp_password,
        )
        logger.info(f"Email sent successfully to {to_email}")
        try:
            email_log_ops.record_sent(subject=subject, recipient=to_email, order_number=order_number)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return True
    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        try:
            email_log_ops.record_failed(subject=subject, recipient=to_email, error_message=str(e),
                                         order_number=order_number)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return False


def list_history(*, limit: int = 200):
    return email_log_ops.list_recent(limit=limit)


def get_health_snapshot() -> dict:
    last_sent = email_log_ops.find_last_sent()
    last_attempt = email_log_ops.find_last_attempt()

    cutoff = datetime.utcnow() - timedelta(hours=24)
    recent_logs = email_log_ops.list_since(cutoff=cutoff)
    failures_last_24h = sum(1 for l in recent_logs if l.status == 'failed')
    attempts_last_24h = len(recent_logs)

    healthy = last_attempt is not None and not (
        attempts_last_24h > 0 and failures_last_24h == attempts_last_24h
    )

    return {
        'healthy': healthy,
        'last_sent_at': last_sent.sent_at.isoformat() + 'Z' if last_sent and last_sent.sent_at else None,
        'last_status': last_attempt.status if last_attempt else None,
        'last_attempt_at': last_attempt.sent_at.isoformat() + 'Z' if last_attempt and last_attempt.sent_at else None,
        'failures_last_24h': failures_last_24h,
        'attempts_last_24h': attempts_last_24h,
    }
