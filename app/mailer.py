"""app/mailer.py — SMTP email sender (OTP, contact form & support alerts)

Uses Python's built-in smtplib — no extra dependency needed. Reads
MAIL_* settings from app config (sourced from .env). Every call is
wrapped so a mail outage never crashes a request; failures are logged
and surfaced to the caller as a boolean so the controller can decide
how to respond to the user.
"""
import smtplib
import ssl
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from flask import current_app

logger = logging.getLogger(__name__)


def _build_message(to_email: str, subject: str, html_body: str, text_body: str = None) -> MIMEMultipart:
    sender = current_app.config.get('MAIL_DEFAULT_SENDER') or current_app.config.get('MAIL_USERNAME')
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = f"VitaPulse <{sender}>"
    msg['To'] = to_email
    msg.attach(MIMEText(text_body or _strip_tags(html_body), 'plain'))
    msg.attach(MIMEText(html_body, 'html'))
    return msg


def _strip_tags(html: str) -> str:
    import re
    return re.sub('<[^<]+?>', '', html)


def send_email(to_email: str, subject: str, html_body: str, text_body: str = None) -> bool:
    """Send one email. Returns True on success, False on any failure (logged)."""
    cfg = current_app.config
    host = cfg.get('MAIL_SERVER')
    port = cfg.get('MAIL_PORT')
    username = cfg.get('MAIL_USERNAME')
    password = cfg.get('MAIL_PASSWORD')
    use_tls = cfg.get('MAIL_USE_TLS', True)

    if not username or not password:
        logger.warning('Mailer: MAIL_USERNAME/MAIL_PASSWORD not configured — email NOT sent (to=%s, subject=%s)',
                        to_email, subject)
        return False
    if not to_email:
        logger.warning('Mailer: no recipient address given — email NOT sent (subject=%s)', subject)
        return False

    msg = _build_message(to_email, subject, html_body, text_body)

    try:
        if port == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=10, context=context) as server:
                server.login(username, password)
                server.sendmail(username, [to_email], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=10) as server:
                server.ehlo()
                if use_tls:
                    server.starttls(context=ssl.create_default_context())
                    server.ehlo()
                server.login(username, password)
                server.sendmail(username, [to_email], msg.as_string())
        logger.info('Mailer: email sent OK (to=%s, subject=%s)', to_email, subject)
        return True
    except Exception as e:
        logger.error('Mailer: FAILED to send email (to=%s, subject=%s): %s', to_email, subject, e)
        return False


# ── Templated emails ─────────────────────────────────────────────────────

def _wrapper(inner_html: str) -> str:
    """Shared premium email shell — matches the VitaPulse brand (teal/navy)."""
    return f"""
<div style="background:#0a0e1a;padding:40px 16px;font-family:'Segoe UI',Helvetica,Arial,sans-serif;">
  <div style="max-width:480px;margin:0 auto;background:#0f1629;border:1px solid rgba(0,200,151,0.25);
              border-radius:18px;overflow:hidden;">
    <div style="background:linear-gradient(135deg,#00C897,#00917a);padding:22px 28px;">
      <span style="color:#06140f;font-weight:800;font-size:18px;letter-spacing:.06em;">VITAPULSE</span>
    </div>
    <div style="padding:32px 28px;color:#e6edf3;">
      {inner_html}
    </div>
    <div style="padding:18px 28px;border-top:1px solid rgba(255,255,255,.08);
                color:#64748b;font-size:12px;">
      © VitaPulse — Your Journey to Wellness. This is an automated message.
    </div>
  </div>
</div>
"""


def send_otp_email(to_email: str, full_name: str, otp_code: str, expiry_minutes: int = 2) -> bool:
    inner = f"""
      <h2 style="margin:0 0 6px;color:#fff;font-size:20px;">Reset your password</h2>
      <p style="margin:0 0 22px;color:#94a3b8;font-size:14px;">Hi {full_name or 'there'}, use the code below to verify it's you.</p>
      <div style="background:#141e32;border:1px solid rgba(0,200,151,.3);border-radius:12px;
                  padding:20px;text-align:center;margin-bottom:20px;">
        <span style="font-size:34px;font-weight:800;letter-spacing:10px;color:#00C897;">{otp_code}</span>
      </div>
      <p style="margin:0 0 8px;color:#94a3b8;font-size:13px;">This code expires in <b style="color:#fff;">{expiry_minutes} minutes</b>.</p>
      <p style="margin:0;color:#64748b;font-size:12px;">If you didn't request this, you can safely ignore this email — your password won't change.</p>
    """
    return send_email(to_email, 'Your VitaPulse password reset code', _wrapper(inner))


def send_password_changed_email(to_email: str, full_name: str) -> bool:
    inner = f"""
      <h2 style="margin:0 0 10px;color:#fff;font-size:20px;">Your password was changed</h2>
      <p style="margin:0;color:#94a3b8;font-size:14px;">
        Hi {full_name or 'there'}, this confirms your VitaPulse password was just changed.
        If this wasn't you, please contact support immediately.
      </p>
    """
    return send_email(to_email, 'Your VitaPulse password was changed', _wrapper(inner))


def send_admin_new_message_email(admin_email: str, sender_name: str, sender_email: str, subject: str, message: str) -> bool:
    safe_msg = message.replace('\n', '<br>')
    inner = f"""
      <h2 style="margin:0 0 14px;color:#fff;font-size:19px;">📩 New message received</h2>
      <p style="margin:0 0 4px;color:#94a3b8;font-size:13px;">From</p>
      <p style="margin:0 0 14px;color:#fff;font-size:14px;font-weight:600;">{sender_name} &lt;{sender_email}&gt;</p>
      <p style="margin:0 0 4px;color:#94a3b8;font-size:13px;">Subject</p>
      <p style="margin:0 0 14px;color:#fff;font-size:14px;font-weight:600;">{subject}</p>
      <div style="background:#141e32;border:1px solid rgba(255,255,255,.08);border-radius:10px;
                  padding:16px;color:#cbd5e1;font-size:13.5px;line-height:1.6;">
        {safe_msg}
      </div>
      <p style="margin:18px 0 0;color:#64748b;font-size:12px;">Reply from the VitaPulse Admin → Messages panel.</p>
    """
    return send_email(admin_email, f'VitaPulse — New message: {subject}', _wrapper(inner))
