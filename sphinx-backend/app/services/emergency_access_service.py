from datetime import timedelta
from typing import Optional, Set, Dict, Any, List
from app.extensions import db
from app.models.emergency_access import EmergencyAccessGrant
from app.models.audit_log import AuditLog
from app.models.role import Role
from app.repositories.patient_repository import PatientRepository
from app.utils.exceptions import ForbiddenException, NotFoundException
from app.utils.timezone import utcnow_naive


class EmergencyAccessService:
    """
    Emergency Break-Glass Access Service.
    Provides immediate, time-limited, patient-scoped clinical emergency access
    exclusively for eligible clinical roles (DOCTOR, NURSE) without requiring
    a justification form, with automatic expiry and immutable audit logging.
    """

    ELIGIBLE_ROLES = {Role.DOCTOR, Role.NURSE}
    DEFAULT_DURATION_MINUTES = EmergencyAccessGrant.DEFAULT_DURATION_MINUTES

    @classmethod
    def _expire_stale_grants(cls, user_id: Optional[int] = None, patient_id: Optional[int] = None) -> None:
        now = utcnow_naive()
        query = EmergencyAccessGrant.query.filter(
            EmergencyAccessGrant.status == 'ACTIVE',
            EmergencyAccessGrant.expires_at <= now
        )
        if user_id is not None:
            query = query.filter(EmergencyAccessGrant.user_id == user_id)
        if patient_id is not None:
            query = query.filter(EmergencyAccessGrant.patient_id == patient_id)

        stale = query.all()
        if stale:
            for g in stale:
                g.status = 'EXPIRED'
                audit_entry = AuditLog(
                    user_id=g.user_id,
                    user_role=g.user_role,
                    action='EMERGENCY_BREAK_GLASS_EXPIRED',
                    patient_id=g.patient_id,
                    purpose='EMERGENCY',
                    details=f"status=EXPIRED; expired_at={g.expires_at.isoformat()}Z",
                    ip_address='127.0.0.1',
                    user_agent='SYSTEM_EXPIRY_ENFORCER'
                )
                db.session.add(audit_entry)
            db.session.commit()

    @classmethod
    def activate(
        cls,
        user_id: int,
        role_name: str,
        patient_public_id: str,
        duration_minutes: int = DEFAULT_DURATION_MINUTES,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        if role_name not in cls.ELIGIBLE_ROLES:
            raise ForbiddenException(
                "Emergency Break-Glass Access is restricted to eligible clinical roles (DOCTOR, NURSE)."
            )

        patient = PatientRepository.get_by_public_id(patient_public_id)
        if not patient:
            raise NotFoundException("Patient record not found.")

        cls._expire_stale_grants(user_id=user_id, patient_id=patient.id)

        existing = EmergencyAccessGrant.query.filter_by(
            user_id=user_id,
            patient_id=patient.id,
            status='ACTIVE'
        ).first()

        now = utcnow_naive()
        if existing and existing.expires_at > now:
            return existing.to_dict()

        expires_at = now + timedelta(minutes=duration_minutes)
        grant = EmergencyAccessGrant(
            user_id=user_id,
            user_role=role_name,
            patient_id=patient.id,
            status='ACTIVE',
            granted_at=now,
            expires_at=expires_at
        )
        db.session.add(grant)

        audit_entry = AuditLog(
            user_id=user_id,
            user_role=role_name,
            action='EMERGENCY_BREAK_GLASS_ACTIVATED',
            patient_id=patient.id,
            purpose='EMERGENCY',
            details=f"status=ACTIVE; expires_at={expires_at.isoformat()}Z",
            ip_address=ip_address or '127.0.0.1',
            user_agent=(user_agent[:250] if user_agent else 'Unknown')
        )
        db.session.add(audit_entry)
        db.session.commit()

        # Invalidate cached admin alerts so high-priority emergency alert surfaces immediately
        try:
            from app.services.activity_monitor_service import ActivityMonitorService
            ActivityMonitorService._cached_alerts = None
        except Exception:
            pass

        return grant.to_dict()

    @classmethod
    def get_active_grant(cls, user_id: int, patient_id: int) -> Optional[EmergencyAccessGrant]:
        cls._expire_stale_grants(user_id=user_id, patient_id=patient_id)
        now = utcnow_naive()
        grant = EmergencyAccessGrant.query.filter(
            EmergencyAccessGrant.user_id == user_id,
            EmergencyAccessGrant.patient_id == patient_id,
            EmergencyAccessGrant.status == 'ACTIVE',
            EmergencyAccessGrant.expires_at > now
        ).first()
        return grant

    @classmethod
    def has_active_grant(cls, user_id: int, patient_id: int) -> bool:
        return cls.get_active_grant(user_id, patient_id) is not None

    @classmethod
    def list_active_patient_ids_for_user(cls, user_id: int) -> Set[int]:
        cls._expire_stale_grants(user_id=user_id)
        now = utcnow_naive()
        grants = EmergencyAccessGrant.query.filter(
            EmergencyAccessGrant.user_id == user_id,
            EmergencyAccessGrant.status == 'ACTIVE',
            EmergencyAccessGrant.expires_at > now
        ).all()
        return {g.patient_id for g in grants}

    @classmethod
    def get_status(cls, user_id: int, role_name: str, patient_public_id: str) -> Dict[str, Any]:
        eligible = role_name in cls.ELIGIBLE_ROLES
        patient = PatientRepository.get_by_public_id(patient_public_id)
        if not patient:
            raise NotFoundException("Patient record not found.")

        if not eligible:
            return {'eligible': False, 'active': False, 'patient_public_id': patient_public_id}

        grant = cls.get_active_grant(user_id, patient.id)
        if not grant:
            return {'eligible': True, 'active': False, 'patient_public_id': patient_public_id}

        data = grant.to_dict()
        data['eligible'] = True
        return data

    @classmethod
    def list_active_grants_for_user(cls, user_id: int, role_name: str) -> List[Dict[str, Any]]:
        if role_name not in cls.ELIGIBLE_ROLES:
            return []
        cls._expire_stale_grants(user_id=user_id)
        now = utcnow_naive()
        grants = EmergencyAccessGrant.query.filter(
            EmergencyAccessGrant.user_id == user_id,
            EmergencyAccessGrant.status == 'ACTIVE',
            EmergencyAccessGrant.expires_at > now
        ).all()
        return [g.to_dict() for g in grants]
