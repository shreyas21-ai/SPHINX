from datetime import datetime
import uuid
from app.extensions import db
from app.utils.timezone import utcnow_naive


class PatientInsurancePolicy(db.Model):
    """Patient Cashless Insurance Policy & Verification Record."""
    __tablename__ = 'patient_insurance_policies'

    VERIFICATION_UNVERIFIED = 'UNVERIFIED'
    VERIFICATION_VERIFIED = 'VERIFIED'
    VERIFICATION_EXPIRED = 'EXPIRED'
    VERIFICATION_REJECTED = 'REJECTED'

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False, index=True)
    updated_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # AES-256-GCM encrypted policy & coverage fields
    insurance_provider_enc = db.Column(db.Text, nullable=True)
    policy_number_enc = db.Column(db.Text, nullable=True)
    coverage_limit_enc = db.Column(db.Text, nullable=True)
    coverage_notes_enc = db.Column(db.Text, nullable=True)

    policy_valid_from = db.Column(db.Date, nullable=True)
    policy_valid_until = db.Column(db.Date, nullable=True)

    verification_status = db.Column(db.String(30), nullable=False, default=VERIFICATION_UNVERIFIED)
    verification_notes = db.Column(db.String(255), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)

    patient = db.relationship('Patient', backref=db.backref('insurance_policies', lazy=True))
    updated_by = db.relationship('User', foreign_keys=[updated_by_id])

    def __repr__(self):
        return f"<PatientInsurancePolicy #{self.public_id} Patient={self.patient_id} Status={self.verification_status}>"


class InsurancePreAuthorization(db.Model):
    """Simulated / Manual Hospital Cashless Pre-Authorization Request."""
    __tablename__ = 'insurance_pre_authorizations'

    STATUS_PENDING = 'PENDING'
    STATUS_APPROVED = 'APPROVED'
    STATUS_PARTIALLY_APPROVED = 'PARTIALLY_APPROVED'
    STATUS_REJECTED = 'REJECTED'

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False, index=True)
    policy_id = db.Column(db.Integer, db.ForeignKey('patient_insurance_policies.id'), nullable=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    auth_reference = db.Column(db.String(64), unique=True, nullable=False, index=True)

    # AES-256-GCM encrypted monetary fields
    requested_amount_enc = db.Column(db.Text, nullable=False)
    approved_amount_enc = db.Column(db.Text, nullable=True)

    status = db.Column(db.String(30), nullable=False, default=STATUS_PENDING)
    is_simulated = db.Column(db.Boolean, nullable=False, default=True)
    remarks = db.Column(db.String(255), nullable=True)

    requested_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    authorization_date = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)

    patient = db.relationship('Patient', backref=db.backref('pre_authorizations', lazy=True))
    policy = db.relationship('PatientInsurancePolicy', backref=db.backref('pre_authorizations', lazy=True))
    appointment = db.relationship('Appointment', backref=db.backref('pre_authorizations', lazy=True))
    created_by = db.relationship('User', foreign_keys=[created_by_id])

    def __repr__(self):
        return f"<InsurancePreAuthorization {self.auth_reference} Status={self.status}>"


class BillingRecord(db.Model):
    """Hospital Billing, Cashless Claim & Settlement Model (AES-256-GCM encrypted financials)."""
    __tablename__ = 'billing_records'

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    bill_number = db.Column(db.String(40), unique=True, nullable=True, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'), nullable=True)
    pre_auth_id = db.Column(db.Integer, db.ForeignKey('insurance_pre_authorizations.id'), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    idempotency_key = db.Column(db.String(64), unique=True, nullable=True, index=True)

    # Legacy plaintext JSON/float columns kept for historical rows; new rows store '[]' / 0.0
    items_json = db.Column(db.Text, nullable=False, default='[]')
    total_bill = db.Column(db.Float, nullable=False, default=0.0)
    approved_amount = db.Column(db.Float, nullable=False, default=0.0)
    patient_payable = db.Column(db.Float, nullable=False, default=0.0)

    # AES-256-GCM encrypted itemized charges, monetary amounts & transaction references
    items_json_enc = db.Column(db.Text, nullable=True)
    total_bill_enc = db.Column(db.Text, nullable=True)
    approved_amount_enc = db.Column(db.Text, nullable=True)
    patient_payable_enc = db.Column(db.Text, nullable=True)
    insurer_settled_amount_enc = db.Column(db.Text, nullable=True)
    patient_settled_amount_enc = db.Column(db.Text, nullable=True)
    insurer_txn_ref_enc = db.Column(db.Text, nullable=True)
    patient_txn_ref_enc = db.Column(db.Text, nullable=True)

    # Non-sensitive queryable operational & workflow statuses
    insurance_provider = db.Column(db.String(100), nullable=True)
    policy_number = db.Column(db.String(100), nullable=True)
    policy_number_enc = db.Column(db.Text, nullable=True)
    payment_method = db.Column(db.String(30), nullable=False, default='CASH')
    payment_status = db.Column(db.String(30), nullable=False, default='PENDING')
    claim_reference = db.Column(db.String(64), nullable=True)
    claim_status = db.Column(db.String(50), default='PROCESSED')
    claim_notes = db.Column(db.String(255), nullable=True)

    verification_status = db.Column(db.String(30), nullable=False, default='UNVERIFIED')
    pre_auth_status = db.Column(db.String(30), nullable=False, default='NOT_REQUESTED')
    claim_submission_status = db.Column(db.String(30), nullable=False, default='NOT_SUBMITTED')
    claim_approval_status = db.Column(db.String(30), nullable=False, default='PENDING')
    insurer_settlement_status = db.Column(db.String(30), nullable=False, default='UNPAID')
    patient_settlement_status = db.Column(db.String(30), nullable=False, default='UNPAID')

    insurer_settled_at = db.Column(db.DateTime, nullable=True)
    patient_settled_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=utcnow_naive, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)

    patient = db.relationship('Patient', backref=db.backref('billing_records', lazy=True))
    appointment = db.relationship('Appointment', backref=db.backref('billing_records', lazy=True))
    pre_auth = db.relationship('InsurancePreAuthorization', backref=db.backref('billing_records', lazy=True))
    created_by = db.relationship('User', backref=db.backref('created_billing_records', lazy=True))

    def __repr__(self):
        return f"<BillingRecord #{self.bill_number or self.public_id} Status={self.claim_status}>"
