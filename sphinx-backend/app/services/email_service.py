"""
EmailService — SPHINX Transactional Email Provider.

Handles outgoing password reset and notification emails.
Reads configuration from environment variables or Flask configuration:
  SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_USE_TLS, SMTP_USE_SSL,
  MAIL_FROM, FRONTEND_URL, MAIL_BACKEND, EMAIL_DEV_FALLBACK, SMTP_TIMEOUT.

Security rules:
  1. Never hardcodes credentials or secrets.
  2. Supports secure TLS (STARTTLS on port 587) and direct SSL (port 465).
  3. Never logs raw passwords or reset tokens in error traces.
  4. Real SMTP is expected whenever SMTP_HOST is configured or MAIL_BACKEND='smtp'.
     If real SMTP fails, it reports failure (returns False) rather than silently
     falling back to local file storage.
  5. Local dev spooling to instance/dev_emails.log is available ONLY as an explicit
     fallback for development/testing when SMTP_HOST is deliberately unconfigured.
"""
import os
import ssl
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from flask import current_app

logger = logging.getLogger('sphinx.email')


class EmailService:
    @classmethod
    def get_smtp_config(cls) -> dict:
        def get_val(key, default=None):
            env_val = os.environ.get(key)
            if env_val is not None:
                stripped = str(env_val).strip()
                if stripped != '':
                    return stripped
                # Explicit empty string in environment
                return default

            if current_app:
                try:
                    val = current_app.config.get(key)
                    if val is not None:
                        stripped = str(val).strip()
                        if stripped != '':
                            return val
                except Exception:
                    pass
            return default

        port_val = get_val('SMTP_PORT', 587)
        try:
            port = int(port_val)
        except (ValueError, TypeError):
            port = 587

        use_tls_val = get_val('SMTP_USE_TLS', 'true')
        if isinstance(use_tls_val, bool):
            use_tls = use_tls_val
        else:
            use_tls = str(use_tls_val).lower() in ('true', '1', 'yes')

        use_ssl_val = get_val('SMTP_USE_SSL', 'false')
        if isinstance(use_ssl_val, bool):
            use_ssl = use_ssl_val
        else:
            use_ssl = str(use_ssl_val).lower() in ('true', '1', 'yes')

        dev_fallback_val = get_val('EMAIL_DEV_FALLBACK', 'true')
        if isinstance(dev_fallback_val, bool):
            dev_fallback = dev_fallback_val
        else:
            dev_fallback = str(dev_fallback_val).lower() in ('true', '1', 'yes')

        timeout_val = get_val('SMTP_TIMEOUT', 25)
        try:
            timeout = int(timeout_val)
        except (ValueError, TypeError):
            timeout = 25

        mail_backend = get_val('MAIL_BACKEND')
        if mail_backend:
            mail_backend = mail_backend.strip().lower()

        return {
            'host': get_val('SMTP_HOST'),
            'port': port,
            'user': get_val('SMTP_USER'),
            'password': get_val('SMTP_PASSWORD'),
            'use_tls': use_tls,
            'use_ssl': use_ssl,
            'mail_from': get_val('MAIL_FROM', 'noreply@sphinxhealth.com'),
            'frontend_url': str(get_val('FRONTEND_URL', 'http://localhost:3000')).rstrip('/'),
            'mail_backend': mail_backend,
            'dev_fallback': dev_fallback,
            'timeout': timeout,
        }

    @classmethod
    def send_password_reset_email(cls, to_email: str, raw_reset_token: str) -> bool:
        """
        Dispatches a secure password reset link to the recipient.
        Returns True if delivered (or explicitly spooled in dev), False if failed.
        """
        if not to_email or not raw_reset_token:
            cls._log_warning("Password reset email dispatch aborted: missing recipient or token.")
            return False

        cfg = cls.get_smtp_config()
        reset_url = f"{cfg['frontend_url']}/reset-password?token={raw_reset_token}"
        subject = "SPHINX Healthcare - Password Reset Request"

        text_body = (
            f"Hello,\n\n"
            f"A password reset request was received for your SPHINX healthcare account.\n\n"
            f"To reset your password, visit the following secure link (valid for 20 minutes):\n"
            f"{reset_url}\n\n"
            f"If you did not request this reset, please ignore this email or notify your system administrator.\n"
            f"For security, this link can only be used once.\n\n"
            f"Project SPHINX Security Team"
        )

        html_body = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; color: #0f172a; margin: 0; padding: 24px; }}
    .container {{ max-width: 580px; margin: 0 auto; background: #ffffff; border-radius: 8px; border: 1px solid #e2e8f0; padding: 32px; }}
    .header {{ font-size: 20px; font-weight: 700; color: #0284c7; margin-bottom: 20px; }}
    .btn {{ display: inline-block; background-color: #0284c7; color: #ffffff !important; font-weight: 600; text-decoration: none; padding: 12px 24px; border-radius: 6px; margin: 20px 0; }}
    .footer {{ font-size: 12px; color: #64748b; margin-top: 24px; border-top: 1px solid #e2e8f0; padding-top: 16px; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">SPHINX Healthcare Security</div>
    <p>Hello,</p>
    <p>A password reset request was received for your registered SPHINX healthcare account.</p>
    <p>Please click the button below to reset your password. This link is valid for <strong>20 minutes</strong> and can only be used once:</p>
    <p><a href="{reset_url}" class="btn">Reset My Password</a></p>
    <p style="font-size: 13px; color: #64748b;">Or paste this secure link into your browser:<br>{reset_url}</p>
    <p>If you did not make this request, you may safely disregard this message or contact clinic security.</p>
    <div class="footer">
      SPHINX Secure Patient Healthcare Information Network eXchange<br>
      Automated Security Notification &bull; Do Not Reply
    </div>
  </div>
</body>
</html>"""

        # 1. Mode A: Explicit dev/file spool backend requested
        if cfg['mail_backend'] in ('file', 'spool', 'dev', 'local'):
            cls._log_info(f"Delivery mode selected: EXPLICIT DEV SPOOL ({cfg['mail_backend']}). Spooling password reset link for {to_email} to instance/dev_emails.log.")
            return cls._write_to_dev_spool(to_email, subject, reset_url)

        # 2. Mode B: Real SMTP delivery expected
        # Expected if SMTP_HOST is provided, or if MAIL_BACKEND is set to 'smtp'
        if cfg['host'] or cfg['mail_backend'] == 'smtp':
            if not cfg['host']:
                cls._log_error(f"Cannot dispatch password reset email to {to_email}: MAIL_BACKEND is set to 'smtp' but SMTP_HOST is not configured.")
                return False

            cls._log_info(
                f"Delivery mode selected: REAL SMTP. Recipient: {to_email} | Server: {cfg['host']}:{cfg['port']} | "
                f"AuthUser: {cfg['user']} | TLS: {cfg['use_tls']} | SSL: {cfg['use_ssl']}"
            )

            try:
                msg = MIMEMultipart('alternative')
                msg['Subject'] = subject
                msg['From'] = cfg['mail_from']
                msg['To'] = to_email
                msg.attach(MIMEText(text_body, 'plain', 'utf-8'))
                msg.attach(MIMEText(html_body, 'html', 'utf-8'))

                timeout = cfg['timeout']
                # Port 465 or use_ssl explicitly True uses SMTP_SSL
                if cfg['use_ssl'] or cfg['port'] == 465:
                    ssl_context = ssl.create_default_context()
                    server = smtplib.SMTP_SSL(cfg['host'], cfg['port'], timeout=timeout, context=ssl_context)
                else:
                    server = smtplib.SMTP(cfg['host'], cfg['port'], timeout=timeout)
                    server.ehlo()
                    if cfg['use_tls']:
                        ssl_context = ssl.create_default_context()
                        server.starttls(context=ssl_context)
                        server.ehlo()

                if cfg['user'] and cfg['password']:
                    server.login(cfg['user'], cfg['password'])
                    cls._log_info(f"SMTP authentication successful with {cfg['host']}:{cfg['port']} for account {cfg['user']}.")

                server.sendmail(cfg['mail_from'], [to_email], msg.as_string())
                server.quit()

                cls._log_info(f"SMTP dispatch successful: password reset email delivered to {to_email} via {cfg['host']}:{cfg['port']}.")
                return True
            except Exception as e:
                # Log safe diagnostic details without exposing passwords or tokens
                safe_err = cls._sanitize_error(str(e), cfg.get('password'))
                cls._log_error(f"SMTP dispatch failed to {to_email} via {cfg['host']}:{cfg['port']} — Exception: {type(e).__name__}: {safe_err}")
                if cfg['host'] == 'smtp.gmail.com' and cfg['port'] == 587 and ('Connection unexpectedly closed' in str(e) or isinstance(e, smtplib.SMTPServerDisconnected)):
                    cls._log_warning("Notice: Google SMTP port 587 was disconnected by the network/firewall. Setting SMTP_PORT=465 and SMTP_USE_SSL=true is recommended.")
                # CRITICAL: Do NOT fall back to local dev spool when real SMTP was expected and failed
                return False

        # 3. Mode C: SMTP is unconfigured (no host and not explicit 'smtp')
        flask_env = os.environ.get('FLASK_ENV', 'development')
        if flask_env in ('development', 'testing') and cfg['dev_fallback']:
            cls._log_info(f"Delivery mode selected: UNCONFIGURED FALLBACK (SMTP_HOST is empty in {flask_env}). Spooling password reset link for {to_email} to instance/dev_emails.log.")
            return cls._write_to_dev_spool(to_email, subject, reset_url)

        # In production or when dev fallback is disabled, fail safely
        cls._log_warning(f"SMTP host unconfigured and development fallback disabled in {flask_env}. Password reset email not sent to {to_email}.")
        return False

    @classmethod
    def _write_to_dev_spool(cls, to_email: str, subject: str, reset_url: str) -> bool:
        """Writes to isolated local dev spool instance/dev_emails.log."""
        try:
            instance_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'instance'))
            os.makedirs(instance_dir, exist_ok=True)
            spool_file = os.path.join(instance_dir, 'dev_emails.log')
            timestamp = datetime.now(timezone.utc).isoformat()
            with open(spool_file, 'a', encoding='utf-8') as f:
                f.write(
                    f"[{timestamp}] [LOCAL DEV SPOOL]\n"
                    f"To: {to_email}\n"
                    f"Subject: {subject}\n"
                    f"Reset URL: {reset_url}\n"
                    f"--------------------------------------------------\n"
                )
            return True
        except Exception as e:
            cls._log_error(f"Failed writing to local dev spool: {type(e).__name__}: {str(e)}")
            return False

    @staticmethod
    def _sanitize_error(err_str: str, password: str = None) -> str:
        """Redacts password if it appears in exception message."""
        if not err_str:
            return ""
        if password and password in err_str:
            return err_str.replace(password, "[REDACTED]")
        return err_str

    @staticmethod
    def _log_info(msg: str):
        try:
            current_app.logger.info(msg)
        except Exception:
            logger.info(msg)

    @staticmethod
    def _log_warning(msg: str):
        try:
            current_app.logger.warning(msg)
        except Exception:
            logger.warning(msg)

    @staticmethod
    def _log_error(msg: str):
        try:
            current_app.logger.error(msg)
        except Exception:
            logger.error(msg)
