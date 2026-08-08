def email_log_to_dict(log) -> dict:
    return {
        'id': log.id,
        'subject': log.subject,
        'recipient': log.recipient,
        'order_number': log.order_number,
        'status': log.status,
        'error_message': log.error_message,
        'sent_at': (log.sent_at.isoformat() + 'Z') if log.sent_at else None,
    }
