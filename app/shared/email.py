import logging

import aiosmtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


async def send_email(to: str, subject: str, html_body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(html_body, subtype="html")

    try:
        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER or None,
            password=settings.SMTP_PASSWORD or None,
            start_tls=settings.SMTP_STARTTLS,
            use_tls=settings.SMTP_USE_TLS,
        )
    except Exception:
        logger.exception("Failed to send email to %s", to)


async def send_welcome_email(to: str, full_name: str, temp_password: str) -> None:
    subject = "Your account has been created"
    body = f"""
        <p>Hi {full_name},</p>
        <p>An account has been created for you with the email <b>{to}</b>.</p>
        <p>Your temporary password is: <b>{temp_password}</b></p>
        <p>You will be required to change it on first login.</p>
    """
    await send_email(to, subject, body)


async def send_password_reset_email(to: str, reset_url: str) -> None:
    subject = "Password reset request"
    body = f"""
        <p>We received a request to reset your password.</p>
        <p><a href="{reset_url}">Click here to reset your password</a></p>
        <p>If you did not request this, you can safely ignore this email.</p>
    """
    await send_email(to, subject, body)


async def send_password_changed_email(to: str) -> None:
    subject = "Your password was changed"
    body = """
        <p>This is a confirmation that your password was just changed.</p>
        <p>If you did not make this change, please contact your administrator immediately.</p>
    """
    await send_email(to, subject, body)
