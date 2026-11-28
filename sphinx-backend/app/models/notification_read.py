from app.extensions import db
from app.utils.timezone import utcnow_naive


class NotificationReadState(db.Model):
    """
    Persistent per-user read state for patient portal notifications.
    Enforces ownership via user_id tied to JWT identity.
    """
    __tablename__ = 'patient_notification_reads'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    notification_key = db.Column(db.String(120), nullable=False, index=True)
    read_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'notification_key', name='uq_user_notification_key'),
    )
