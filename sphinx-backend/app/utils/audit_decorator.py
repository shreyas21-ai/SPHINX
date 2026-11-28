from functools import wraps
from flask import request
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.models.user import User
from app.models.audit_log import AuditLog
from app.extensions import db


def audit_log(action: str, require_purpose: bool = False):
    """
    Decorator that logs access telemetry to the immutable AuditLogs table.
    Normal access relies strictly on RBAC, user roles, and patient-level authorization
    without requiring purpose declarations. Emergency Break-Glass events are
    independently logged and flagged as 'EMERGENCY'.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            user = db.session.get(User, user_id)
            user_role = user.role.name if user and user.role else 'UNKNOWN'

            # Extract internal patient_id from integer ID or patient_public_id / public_id UUID
            patient_id = kwargs.get('patient_id') or kwargs.get('id')
            if not patient_id and request.is_json and request.json:
                patient_id = request.json.get('patient_id')

            resolved_patient_id = int(patient_id) if patient_id and str(patient_id).isdigit() else None
            if resolved_patient_id is None:
                pub_id = kwargs.get('patient_public_id') or kwargs.get('public_id')
                if not pub_id and request.is_json and request.json:
                    pub_id = request.json.get('patient_public_id')
                if pub_id and isinstance(pub_id, str):
                    try:
                        from app.models.patient import Patient
                        pat = Patient.query.filter_by(public_id=pub_id).first()
                        if pat:
                            resolved_patient_id = pat.id
                    except Exception:
                        pass

            # Check if an active Emergency Break-Glass grant exists for this user + patient
            purpose = 'STANDARD'
            if resolved_patient_id and user_id:
                try:
                    from app.services.emergency_access_service import EmergencyAccessService
                    if EmergencyAccessService.has_active_grant(int(user_id), resolved_patient_id):
                        purpose = 'EMERGENCY'
                except Exception:
                    pass

            # Log to DB
            log_entry = AuditLog(
                user_id=user_id,
                user_role=user_role,
                action=action,
                patient_id=resolved_patient_id,
                purpose=purpose,
                ip_address=request.remote_addr or request.headers.get('X-Forwarded-For', '127.0.0.1'),
                user_agent=request.user_agent.string[:250] if request.user_agent else 'Unknown'
            )
            try:
                db.session.add(log_entry)
                db.session.commit()
            except Exception:
                db.session.rollback()

            return fn(*args, **kwargs)
        return wrapper
    return decorator
