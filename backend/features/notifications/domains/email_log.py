from extensions import db
from features.notifications.domains.model import EmailLog


def record_sent(*, subject: str, recipient: str, order_number: str = None) -> EmailLog:
    'INSERT: record a successfully sent email.'
    log = EmailLog(subject=subject, recipient=recipient, status='sent', order_number=order_number)
    db.session.add(log)
    db.session.flush()
    return log


def record_failed(*, subject: str, recipient: str, error_message: str, order_number: str = None) -> EmailLog:
    'INSERT: record a failed email attempt.'
    log = EmailLog(subject=subject, recipient=recipient, status='failed',
                    error_message=error_message, order_number=order_number)
    db.session.add(log)
    db.session.flush()
    return log


def list_recent(*, limit: int = 200):
    'SELECT (multi): the most recent email log entries, newest first.'
    return EmailLog.query.order_by(EmailLog.sent_at.desc()).limit(limit).all()


def find_last_sent():
    'SELECT (single, optional): the most recent successfully sent email log entry.'
    return EmailLog.query.filter_by(status='sent').order_by(EmailLog.sent_at.desc()).first()


def find_last_attempt():
    'SELECT (single, optional): the most recent email log entry of any status.'
    return EmailLog.query.order_by(EmailLog.sent_at.desc()).first()


def list_since(*, cutoff):
    'SELECT (multi): email log entries sent at or after cutoff, newest first.'
    return EmailLog.query.filter(EmailLog.sent_at >= cutoff).order_by(EmailLog.sent_at.desc()).all()
