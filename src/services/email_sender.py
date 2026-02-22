"""Fire-and-forget async email sender for vendor notifications."""

import logging

from src.config import get_settings

logger = logging.getLogger(__name__)

_STATUS_SUBJECTS = {
    "probation": "Performance Review Notice",
    "blocked": "Service Suspension Notice",
    "active": "Status Restored",
}

_STATUS_TEMPLATES = {
    "probation": """
<p>Dear {vendor_name},</p>
<p>This notice is to inform you that your vendor account with <strong>{org_name}</strong>
has been placed on <strong>probation</strong>.</p>
{reason_block}
<p>While on probation, your work will be monitored more closely. Please address the
identified concerns to avoid further action.</p>
<p>If you have questions, please contact your property management team.</p>
<p>Best regards,<br>The Baukweli Team</p>
""",
    "blocked": """
<p>Dear {vendor_name},</p>
<p>This notice is to inform you that your vendor account with <strong>{org_name}</strong>
has been <strong>suspended</strong>.</p>
{reason_block}
{categories_block}
<p>While suspended, no new work orders will be assigned to your company.
Please contact your property management team to discuss next steps.</p>
<p>Best regards,<br>The Baukweli Team</p>
""",
    "active": """
<p>Dear {vendor_name},</p>
<p>Good news — your vendor account with <strong>{org_name}</strong> has been
<strong>restored to active status</strong>.</p>
{reason_block}
<p>You are now eligible to receive work orders again.</p>
<p>Best regards,<br>The Baukweli Team</p>
""",
}


def _build_html(vendor_name: str, new_status: str, reason: str | None, org_name: str, blocked_categories: list[str] | None = None) -> str:
    template = _STATUS_TEMPLATES.get(new_status, _STATUS_TEMPLATES["active"])
    reason_block = f"<p><strong>Reason:</strong> {reason}</p>" if reason else ""
    categories_block = ""
    if blocked_categories:
        cats = ", ".join(blocked_categories)
        categories_block = f"<p><strong>Affected categories:</strong> {cats}</p>"

    return template.format(
        vendor_name=vendor_name,
        org_name=org_name,
        reason_block=reason_block,
        categories_block=categories_block,
    )


async def send_email(to: str, subject: str, html_body: str) -> bool:
    """Fire-and-forget email sender. Returns False on failure."""
    settings = get_settings()
    if not settings.smtp_enabled:
        return False

    try:
        import aiosmtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        msg = MIMEMultipart("alternative")
        msg["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(html_body, "html"))

        await aiosmtplib.send(
            msg,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user or None,
            password=settings.smtp_password or None,
            start_tls=True,
        )
        logger.info("Email sent to %s: %s", to, subject)
        return True
    except Exception:
        logger.exception("Failed to send email to %s", to)
        return False


async def send_vendor_status_email(
    vendor_name: str,
    vendor_email: str,
    new_status: str,
    reason: str | None,
    org_name: str,
    blocked_categories: list[str] | None = None,
) -> bool:
    """Send vendor status change notification email."""
    subject = f"[Baukweli] {_STATUS_SUBJECTS.get(new_status, 'Status Update')} — {vendor_name}"
    html_body = _build_html(vendor_name, new_status, reason, org_name, blocked_categories)
    return await send_email(vendor_email, subject, html_body)
