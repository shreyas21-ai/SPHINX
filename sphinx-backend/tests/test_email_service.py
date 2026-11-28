import os
import smtplib
from unittest.mock import patch, MagicMock
import pytest
from app.services.email_service import EmailService
from app.services.auth_service import AuthService
from app.models.user import User


def test_smtp_delivery_success_tls(app, monkeypatch):
    """Verifies successful SMTP dispatch with STARTTLS on port 587."""
    monkeypatch.setenv('SMTP_HOST', 'smtp.example.com')
    monkeypatch.setenv('SMTP_PORT', '587')
    monkeypatch.setenv('SMTP_USER', 'mailer@example.com')
    monkeypatch.setenv('SMTP_PASSWORD', 'supersecret123')
    monkeypatch.setenv('SMTP_USE_TLS', 'true')
    monkeypatch.setenv('SMTP_USE_SSL', 'false')
    monkeypatch.setenv('MAIL_FROM', 'support@sphinxhealth.com')
    monkeypatch.setenv('FRONTEND_URL', 'http://localhost:3000')
    monkeypatch.setenv('MAIL_BACKEND', 'smtp')
    monkeypatch.setenv('SMTP_TIMEOUT', '10')

    with patch('smtplib.SMTP') as mock_smtp_class:
        mock_server = MagicMock()
        mock_smtp_class.return_value = mock_server

        delivered = EmailService.send_password_reset_email('patient.alice@example.com', 'raw-token-abc-123')

        assert delivered is True
        mock_smtp_class.assert_called_once_with('smtp.example.com', 587, timeout=10)
        assert mock_server.ehlo.call_count >= 1
        assert mock_server.starttls.call_count == 1
        mock_server.login.assert_called_once_with('mailer@example.com', 'supersecret123')
        assert mock_server.sendmail.call_count == 1

        args, _ = mock_server.sendmail.call_args
        assert args[0] == 'support@sphinxhealth.com'
        assert args[1] == ['patient.alice@example.com']
        raw_msg = args[2]
        import email as email_pkg
        parsed_msg = email_pkg.message_from_string(raw_msg)
        assert 'Password Reset Request' in parsed_msg['Subject']
        # Decode text payload
        payload_text = ""
        for part in parsed_msg.walk():
            if part.get_content_type() == 'text/plain':
                payload_text += part.get_payload(decode=True).decode('utf-8')
        assert 'reset-password?token=raw-token-abc-123' in payload_text
        mock_server.quit.assert_called_once()


def test_smtp_delivery_success_ssl(app, monkeypatch):
    """Verifies successful direct SSL dispatch on port 465."""
    monkeypatch.setenv('SMTP_HOST', 'smtp.example.com')
    monkeypatch.setenv('SMTP_PORT', '465')
    monkeypatch.setenv('SMTP_USER', 'mailer@example.com')
    monkeypatch.setenv('SMTP_PASSWORD', 'supersecret123')
    monkeypatch.setenv('SMTP_USE_TLS', 'false')
    monkeypatch.setenv('SMTP_USE_SSL', 'true')
    monkeypatch.setenv('MAIL_BACKEND', 'smtp')

    with patch('smtplib.SMTP_SSL') as mock_smtp_ssl_class:
        mock_server = MagicMock()
        mock_smtp_ssl_class.return_value = mock_server

        delivered = EmailService.send_password_reset_email('patient.bob@example.com', 'raw-token-def-456')

        assert delivered is True
        assert mock_smtp_ssl_class.call_count == 1
        mock_server.login.assert_called_once_with('mailer@example.com', 'supersecret123')
        assert mock_server.sendmail.call_count == 1
        mock_server.quit.assert_called_once()


def test_smtp_failure_does_not_fall_back_to_dev_spool(app, monkeypatch):
    """
    CRITICAL: When real SMTP is configured and fails, it must report failure (False)
    and NEVER silently fall back to instance/dev_emails.log.
    """
    monkeypatch.setenv('SMTP_HOST', 'smtp.example.com')
    monkeypatch.setenv('SMTP_PORT', '587')
    monkeypatch.setenv('SMTP_USER', 'mailer@example.com')
    monkeypatch.setenv('SMTP_PASSWORD', 'supersecret123')
    monkeypatch.setenv('MAIL_BACKEND', 'smtp')

    # Read current length of dev_emails.log if exists
    dev_log = os.path.join(app.root_path, '..', 'instance', 'dev_emails.log')
    initial_content = ""
    if os.path.exists(dev_log):
        with open(dev_log, 'r', encoding='utf-8') as f:
            initial_content = f.read()

    import uuid
    unique_token = f"unique-unspooled-token-{uuid.uuid4().hex}"

    with patch('smtplib.SMTP') as mock_smtp_class:
        mock_smtp_class.side_effect = smtplib.SMTPAuthenticationError(535, b'Authentication credentials invalid')

        delivered = EmailService.send_password_reset_email('patient.charlie@example.com', unique_token)

        # Must report delivery failure
        assert delivered is False

    # Verify token was NOT written to dev_emails.log
    if os.path.exists(dev_log):
        with open(dev_log, 'r', encoding='utf-8') as f:
            current_content = f.read()
            assert unique_token not in current_content
            assert len(current_content) == len(initial_content)


def test_dev_fallback_when_smtp_unconfigured(app, monkeypatch):
    """When SMTP is not configured, development mode explicitly spools to dev_emails.log."""
    monkeypatch.delenv('SMTP_HOST', raising=False)
    monkeypatch.delenv('MAIL_BACKEND', raising=False)
    monkeypatch.setenv('EMAIL_DEV_FALLBACK', 'true')
    monkeypatch.setenv('FLASK_ENV', 'development')
    app.config['SMTP_HOST'] = None
    app.config['MAIL_BACKEND'] = None

    unique_token = "spooled-token-dev-mode-777"
    delivered = EmailService.send_password_reset_email('patient.dana@example.com', unique_token)

    assert delivered is True

    dev_log = os.path.join(app.root_path, '..', 'instance', 'dev_emails.log')
    assert os.path.exists(dev_log)
    with open(dev_log, 'r', encoding='utf-8') as f:
        content = f.read()
        assert unique_token in content
        assert 'To: patient.dana@example.com' in content


def test_dev_fallback_disabled_fails_safely(app, monkeypatch):
    """When SMTP is unconfigured and dev fallback is disabled, delivery fails safe."""
    monkeypatch.delenv('SMTP_HOST', raising=False)
    monkeypatch.delenv('MAIL_BACKEND', raising=False)
    monkeypatch.setenv('EMAIL_DEV_FALLBACK', 'false')
    app.config['SMTP_HOST'] = None
    app.config['MAIL_BACKEND'] = None

    delivered = EmailService.send_password_reset_email('patient.eve@example.com', 'token-should-fail')
    assert delivered is False


def test_api_forgot_password_reports_error_when_email_fails(client, app, doctor_user):
    """
    When sending fails for an existing user, the forgot-password API returns 500
    with an error status, and does not leave an active reset token in the database.
    """
    with patch.object(EmailService, 'send_password_reset_email', return_value=False):
        res = client.post('/api/v1/auth/forgot-password', json={
            'email': doctor_user.email
        })

        assert res.status_code == 500
        data = res.get_json()
        assert data['status'] == 'error'
        assert 'Failed to deliver' in data['message']

    # Verify no active token was left in database
    with app.app_context():
        user = User.query.filter_by(email=doctor_user.email).first()
        assert user.reset_token is None
        assert user.reset_token_expires is None


def test_api_forgot_password_success_flow(client, app, doctor_user):
    """When sending succeeds, returns 200 with standard instructions."""
    with patch.object(EmailService, 'send_password_reset_email', return_value=True):
        res = client.post('/api/v1/auth/forgot-password', json={
            'email': doctor_user.email
        })

        assert res.status_code == 200
        data = res.get_json()
        assert data['status'] == 'success'
        assert 'instructions have been sent' in data['message']
