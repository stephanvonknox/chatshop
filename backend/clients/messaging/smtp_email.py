"""Pure SMTP transport -- sends an email, raises on failure. Owns no
persistence (EmailLog writes stay with whichever feature triggers the send;
see architecture-new.md SS18: clients never touch the DB). Kept as a plain
function rather than the doc's `build(settings) -> Client` class shape --
there's exactly one vendor/method here, so a class would add ceremony with
no polymorphism to justify it."""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def send_email(
    subject: str,
    html_content: str,
    to_email: str,
    *,
    sender: str,
    smtp_server: str,
    smtp_port: int,
    smtp_username: str,
    smtp_password: str,
) -> None:
    """Send an HTML email via SMTP. Raises on failure; callers decide how to
    log/handle it."""
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = sender
    msg['To'] = to_email
    msg.attach(MIMEText(html_content, 'html'))

    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        if smtp_password:
            server.login(smtp_username, smtp_password)
        server.send_message(msg)
