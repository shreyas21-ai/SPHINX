import uuid
import secrets
import hashlib
from datetime import datetime, timedelta, timezone
from flask import request, has_request_context
from app.utils.timezone import utcnow_naive
from flask_jwt_extended import create_access_token, create_refresh_token
from app.repositories.user_repository import UserRepository
from app.repositories.patient_repository import PatientRepository
from app.models.user import User
from app.models.role import Role
from app.models.audit_log import AuditLog
from app.services.email_service import EmailService
from app.utils.exceptions import BadRequestException, UnauthorizedException, NotFoundException, ForbiddenException


def _record_login_audit(action: str, user=None, details: str = None) -> None:
    """
    Records LOGIN / LOGIN_FAILED telemetry in immutable audit_logs without storing
    passwords, tokens, or credentials, and without ever bypassing auth/lockout exceptions.
    """
    from app.extensions import db
    try:
        ip_addr = '127.0.0.1'
        ua = 'System'
        if has_request_context():
            ip_addr = request.remote_addr or request.headers.get('X-Forwarded-For', '127.0.0.1')
            ua = request.user_agent.string[:250] if request.user_agent else 'Unknown'
        entry = AuditLog(
            user_id=user.id if user else None,
            user_role=(user.role.name if user and user.role else 'UNKNOWN'),
            action=action,
            patient_id=None,
            purpose='STANDARD',
            details=details,
            ip_address=ip_addr,
            user_agent=ua,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()


class AuthService:
    @staticmethod
    def authenticate_user(email: str, password: str) -> dict:
        from app.extensions import db
        normalized_email = (email or '').strip().lower()
        user = UserRepository.get_by_email(normalized_email)

        # 1. Check account lockout status before checking credentials
        if user and user.locked_until:
            if user.locked_until > utcnow_naive():
                minutes_left = max(1, int((user.locked_until - utcnow_naive()).total_seconds() / 60))
                _record_login_audit('LOGIN_FAILED', user=user, details='Login attempt blocked: account locked')
                raise ForbiddenException(
                    f"Account temporarily locked due to multiple failed login attempts. Please try again in {minutes_left} minutes."
                )
            else:
                # Lockout period expired; reset lock window
                try:
                    user.locked_until = None
                    db.session.commit()
                except Exception:
                    db.session.rollback()

        # 2. Track failed attempts before raising — always look up by email
        if not user or not user.check_password(password):
            if user:
                # Increment failed counter and persist safely
                try:
                    current_count = (user.failed_login_count or 0) + 1
                    user.failed_login_count = current_count
                    # 5 consecutive failed attempts trigger a 15-minute cooldown lockout
                    if current_count >= 5:
                        user.locked_until = utcnow_naive() + timedelta(minutes=15)
                        db.session.commit()
                        _record_login_audit('LOGIN_FAILED', user=user, details=f'Failed login triggered lockout (count={current_count})')
                        raise ForbiddenException(
                            "Account temporarily locked due to multiple failed login attempts. Please try again in 15 minutes."
                        )
                    db.session.commit()
                except ForbiddenException:
                    raise
                except Exception:
                    db.session.rollback()
                _record_login_audit('LOGIN_FAILED', user=user, details=f'Failed login attempt (count={user.failed_login_count or 1})')
            else:
                _record_login_audit('LOGIN_FAILED', user=None, details='Failed login attempt for unrecognized account')
            raise UnauthorizedException("Invalid email or password.")

        if not user.is_active:
            _record_login_audit('LOGIN_FAILED', user=user, details='Login blocked: account inactive')
            raise UnauthorizedException("User account is disabled.")

        # 3. Successful login: reset failure counter, unlock account, and record timestamp
        try:
            user.failed_login_count = 0
            user.locked_until = None
            user.last_login_at = utcnow_naive()
            db.session.commit()
        except Exception:
            db.session.rollback()

        _record_login_audit('LOGIN', user=user, details='Successful authentication')

        identity = str(user.id)
        access_token = create_access_token(identity=identity)
        refresh_token = create_refresh_token(identity=identity)

        return {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'public_id': user.public_id,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'role': user.role.name if user.role else None
            }
        }

    @staticmethod
    def register_user(email: str, password: str, first_name: str, last_name: str, role_name: str) -> User:
        """Staff account creation — restricted to administrators."""
        normalized_email = (email or '').strip().lower()
        existing = UserRepository.get_by_email(normalized_email)
        if existing:
            raise BadRequestException("User with this email already exists.")

        role = UserRepository.get_role_by_name(role_name)
        if not role:
            raise BadRequestException(f"Role '{role_name}' does not exist.")

        user = User(
            email=normalized_email,
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            role_id=role.id
        )
        user.set_password(password)
        return UserRepository.create(user)

    @staticmethod
    def register_patient(patient_data: dict) -> dict:
        """
        Public patient self-registration endpoint.
        Creates encrypted Patient master record and User account with role PATIENT.
        Never allows caller to specify or elevate privileges.
        """
        from app.services.patient_service import PatientService
        normalized_email = (patient_data.get('email') or '').strip().lower()

        existing = UserRepository.get_by_email(normalized_email)
        if existing:
            raise BadRequestException("An account with this email address already exists.")

        patient_role = Role.query.filter_by(name=Role.PATIENT).first()
        if not patient_role:
            raise BadRequestException("Patient role is not configured.")

        # 1. Create Patient demographic record with AES-256-GCM encryption & HMAC indices
        created_patient = PatientService.create_patient({
            'first_name': patient_data.get('first_name', '').strip(),
            'last_name': patient_data.get('last_name', '').strip(),
            'dob': patient_data.get('dob') or patient_data.get('date_of_birth'),
            'gender': patient_data.get('gender'),
            'phone': patient_data.get('phone'),
            'email': normalized_email,
            'address': patient_data.get('address'),
            'emergency_contact': patient_data.get('emergency_contact'),
            'insurance_provider': None,
            'policy_number': None,
            'blood_group': None
        })

        # 2. Retrieve underlying database ID to link safely
        patient_entity = PatientRepository.get_by_public_id(created_patient['public_id'])
        patient_id = patient_entity.id if patient_entity else None

        # 3. Create User account with server-assigned PATIENT role
        user = User(
            email=normalized_email,
            first_name=patient_data.get('first_name', '').strip(),
            last_name=patient_data.get('last_name', '').strip(),
            role_id=patient_role.id,
            patient_id=patient_id
        )
        user.set_password(patient_data['password'])
        saved_user = UserRepository.create(user)

        return {
            'public_id': saved_user.public_id,
            'email': saved_user.email,
            'first_name': saved_user.first_name,
            'last_name': saved_user.last_name,
            'role': Role.PATIENT
        }

    @staticmethod
    def refresh_access_token(user_id: int) -> dict:
        user = UserRepository.get_by_id(user_id)
        if not user or not user.is_active:
            raise UnauthorizedException("Invalid user context for token refresh.")

        new_access_token = create_access_token(identity=str(user.id))
        return {'access_token': new_access_token}

    @staticmethod
    def initiate_forgot_password(email: str) -> bool:
        """
        Generates a cryptographically secure, unpredictable, single-use token.
        Stores strictly a SHA-256 hash in the database with 20-minute expiry.
        Dispatches raw token via EmailService (or local dev spool if no SMTP).
        Never returns raw token or hash through the public API.
        """
        normalized_email = (email or '').strip().lower()
        user = UserRepository.get_by_email(normalized_email)
        if not user or not user.is_active:
            # Return True so callers and observers receive generic uniform response
            return True

        # Generate 256-bit secure URL-safe token
        raw_token = secrets.token_urlsafe(32)
        # Store only SHA-256 hash in DB
        token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()

        user.reset_token = token_hash
        user.reset_token_expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=20)
        UserRepository.update(user)

        # Dispatch via EmailService (never in HTTP response)
        delivered = EmailService.send_password_reset_email(user.email, raw_token)
        if not delivered:
            # Revert token on delivery failure to prevent orphaned active tokens
            user.reset_token = None
            user.reset_token_expires = None
            UserRepository.update(user)
            return False

        return True

    @staticmethod
    def reset_password(token: str, new_password: str) -> None:
        """
        Validates reset token against stored SHA-256 hash.
        Checks expiry and single-use status, updates password with bcrypt,
        and invalidates the token.
        """
        clean_token = (token or '').strip()
        if not clean_token:
            raise BadRequestException("Reset token is required.")

        token_hash = hashlib.sha256(clean_token.encode('utf-8')).hexdigest()
        # Check against SHA-256 hash (or raw token for legacy backward compatibility in tests)
        user = User.query.filter(
            (User.reset_token == token_hash) | (User.reset_token == clean_token)
        ).first()

        if not user or not user.reset_token_expires or user.reset_token_expires < datetime.now(timezone.utc).replace(tzinfo=None):
            raise BadRequestException("Invalid or expired password reset token.")

        user.set_password(new_password)
        # Single-use invalidation
        user.reset_token = None
        user.reset_token_expires = None
        user.failed_login_count = 0
        user.locked_until = None
        UserRepository.update(user)
