import uuid
from app.extensions import db
from app.utils.timezone import utcnow_naive


class SecurityAlert(db.Model):
    """Persistent Security Alert entity for Admin triage (ACTIVE / ACKNOWLEDGED / RESOLVED)."""
    __tablename__ = 'security_alerts'

    STATUS_ACTIVE = 'ACTIVE'
    STATUS_ACKNOWLEDGED = 'ACKNOWLEDGED'
    STATUS_RESOLVED = 'RESOLVED'

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), index=True)
    dedup_key = db.Column(db.String(128), nullable=False, index=True)

    alert_type = db.Column(db.String(64), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default='MEDIUM')
    detection_method = db.Column(db.String(40), nullable=False)

    affected_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    affected_user_public_id = db.Column(db.String(36), nullable=True)
    affected_user_email = db.Column(db.String(150), nullable=True)
    affected_user_role = db.Column(db.String(50), nullable=True)

    anomaly_score = db.Column(db.Float, nullable=True)
    summary = db.Column(db.String(255), nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    feature_summary = db.Column(db.Text, nullable=True)
    recommendation = db.Column(db.String(255), nullable=True)

    status = db.Column(db.String(20), nullable=False, default=STATUS_ACTIVE, index=True)
    acknowledged_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    acknowledged_at = db.Column(db.DateTime, nullable=True)
    resolved_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolution_notes = db.Column(db.String(255), nullable=True)

    first_detected_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    last_detected_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)

    affected_user = db.relationship('User', foreign_keys=[affected_user_id])
    acknowledged_by = db.relationship('User', foreign_keys=[acknowledged_by_id])
    resolved_by = db.relationship('User', foreign_keys=[resolved_by_id])

    def __repr__(self):
        return f"<SecurityAlert {self.alert_type} User={self.affected_user_email} Status={self.status}>"
