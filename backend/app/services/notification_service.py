"""In-app and SMTP email notification service."""

from email.message import EmailMessage
import logging
import smtplib
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.platform import Notification
from app.models.user import User

logger = logging.getLogger(__name__)


def send_email_notification(to_email: str, subject: str, body: str) -> bool:
    """Send an email via configured SMTP server. Returns False if SMTP is not configured."""
    if not settings.SMTP_HOST or not to_email:
        return False

    msg = EmailMessage()
    msg["Subject"] = f"[AppTestHub] {subject}"
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Failed to send SMTP email to %s: %s", to_email, exc)
        return False


def create_notification(
    db: Session,
    *,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    link_url: Optional[str] = None,
    send_email: bool = False,
) -> Notification:
    """Create an in-app notification and optionally dispatch an email."""
    email_sent = False
    if send_email:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            email_sent = send_email_notification(user.email, title, message)

    notif = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title,
        message=message,
        link_url=link_url,
        email_sent=email_sent,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif
