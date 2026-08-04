from datetime import datetime

from extensions import db


class EmailLog(db.Model):
    """Log of all emails sent by the application. Anemic -- no methods."""
    __tablename__ = 'email_log'
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(500), nullable=False)
    recipient = db.Column(db.String(255), nullable=False)
    order_number = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(20), nullable=False)  # 'sent' or 'failed'
    error_message = db.Column(db.Text, nullable=True)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)
