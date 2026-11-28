import uuid
from datetime import timedelta
from app.extensions import db
from app.utils.timezone import utcnow_naive


class EmergencyAccessGrant(db.Model):
    """
    Time-limited Emergency Break-Glass Access Grant.
    Grants immediate, patient-scoped emergency clinical access to eligible clinical roles
    (DOCTOR, NURSE) with automatic expiry enforced on the backend.
    """
    __tablename__ = 'emergency_access_grants'

    DEFAULT_DURATION_MINUTES = 30

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(
        db.String(50),
        unique=True,
        nullable=False,
        default=lambda: f"emg_{uuid.uuid4().hex[:16]}"
    )
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    user_role = db.Column(db.String(50), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE', index=True)  # ACTIVE, EXPIRED, REVOKED
    granted_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)

    user = db.relationship('User', foreign_keys=[user_id])
    patient = db.relationship('Patient', foreign_keys=[patient_id])

    def is_active(self) -> bool:
        return self.status == 'ACTIVE' and self.expires_at > utcnow_naive()

    def to_dict(self) -> dict:
        now = utcnow_naive()
        active = self.status == 'ACTIVE' and self.expires_at > now
        remaining_seconds = max(0, int((self.expires_at - now).total_seconds())) if active else 0
        return {
            'public_id': self.public_id,
            'user_public_id': self.user.public_id if self.user else None,
            'user_role': self.user_role,
            'patient_public_id': self.patient.public_id if self.patient else None,
            'status': 'EXPIRED' if (self.status == 'ACTIVE' and self.expires_at <= now) else self.status,
            'active': active,
            'granted_at': self.granted_at.isoformat() + 'Z' if self.granted_at else None,
            'expires_at': self.expires_at.isoformat() + 'Z' if self.expires_at else None,
            'remaining_seconds': remaining_seconds,
        }
