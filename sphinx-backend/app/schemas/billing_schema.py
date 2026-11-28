from marshmallow import Schema, fields, validate


class BillingItemSchema(Schema):
    category = fields.Str(required=False, allow_none=True, validate=validate.Length(max=50))
    item_name = fields.Str(required=True, validate=validate.Length(min=1, max=150))
    quantity = fields.Int(required=True, validate=validate.Range(min=1))
    unit_price = fields.Float(required=True, validate=validate.Range(min=0.0))
    amount = fields.Float(dump_only=True)


class PatientInsuranceUpsertSchema(Schema):
    insurance_provider = fields.Str(required=True, validate=validate.Length(min=1, max=120))
    policy_number = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    coverage_limit = fields.Float(required=False, allow_none=True, validate=validate.Range(min=0.0))
    coverage_notes = fields.Str(required=False, allow_none=True, validate=validate.Length(max=255))
    policy_valid_from = fields.Date(required=False, allow_none=True)
    policy_valid_until = fields.Date(required=False, allow_none=True)
    verification_status = fields.Str(
        required=False,
        validate=validate.OneOf(['UNVERIFIED', 'VERIFIED', 'EXPIRED', 'REJECTED'])
    )
    verification_notes = fields.Str(required=False, allow_none=True, validate=validate.Length(max=255))


class PreAuthCreateSchema(Schema):
    patient_public_id = fields.Str(required=True)
    policy_public_id = fields.Str(required=False, allow_none=True)
    appointment_public_id = fields.Str(required=False, allow_none=True)
    requested_amount = fields.Float(required=True, validate=validate.Range(min=0.01))
    remarks = fields.Str(required=False, allow_none=True, validate=validate.Length(max=255))


class PreAuthUpdateSchema(Schema):
    status = fields.Str(
        required=True,
        validate=validate.OneOf(['PENDING', 'APPROVED', 'PARTIALLY_APPROVED', 'REJECTED'])
    )
    approved_amount = fields.Float(required=False, allow_none=True, validate=validate.Range(min=0.0))
    authorization_date = fields.DateTime(required=False, allow_none=True)
    remarks = fields.Str(required=False, allow_none=True, validate=validate.Length(max=255))


class BillingCreateSchema(Schema):
    patient_public_id = fields.Str(required=True)
    appointment_public_id = fields.Str(required=False, allow_none=True)
    pre_auth_public_id = fields.Str(required=False, allow_none=True)
    idempotency_key = fields.Str(required=False, allow_none=True, validate=validate.Length(max=64))
    items = fields.List(fields.Nested(BillingItemSchema), required=True, validate=validate.Length(min=1))
    has_insurance = fields.Bool(required=False, load_default=None, allow_none=True)
    approved_amount = fields.Float(required=False, load_default=0.0, validate=validate.Range(min=0.0))
    insurance_provider = fields.Str(required=False, allow_none=True)
    policy_number = fields.Str(required=False, allow_none=True)
    claim_reference = fields.Str(required=False, allow_none=True, validate=validate.Length(max=64))
    payment_method = fields.Str(
        required=False,
        load_default='CASH',
        validate=validate.OneOf(['CASH', 'UPI', 'CARD', 'INSURANCE'])
    )
    payment_status = fields.Str(
        required=False,
        load_default='PENDING',
        validate=validate.OneOf(['PAID', 'PARTIAL', 'PENDING'])
    )
    transaction_ref = fields.Str(required=False, allow_none=True, validate=validate.Length(max=100))
    claim_notes = fields.Str(required=False, allow_none=True, validate=validate.Length(max=255))


class PaymentStatusUpdateSchema(Schema):
    payment_status = fields.Str(
        required=True,
        validate=validate.OneOf(['PAID', 'PARTIAL', 'PENDING'])
    )
    payment_method = fields.Str(
        required=False,
        validate=validate.OneOf(['CASH', 'UPI', 'CARD', 'INSURANCE'])
    )
    transaction_ref = fields.Str(required=False, allow_none=True, validate=validate.Length(max=100))


class SettlementUpdateSchema(Schema):
    claim_submission_status = fields.Str(
        required=False,
        validate=validate.OneOf(['NOT_SUBMITTED', 'SUBMITTED', 'UNDER_REVIEW'])
    )
    claim_approval_status = fields.Str(
        required=False,
        validate=validate.OneOf(['PENDING', 'APPROVED', 'PARTIALLY_APPROVED', 'REJECTED'])
    )
    approved_amount = fields.Float(required=False, allow_none=True, validate=validate.Range(min=0.0))
    insurer_settled_amount = fields.Float(required=False, allow_none=True, validate=validate.Range(min=0.0))
    insurer_txn_ref = fields.Str(required=False, allow_none=True, validate=validate.Length(max=100))
    patient_settled_amount = fields.Float(required=False, allow_none=True, validate=validate.Range(min=0.0))
    patient_txn_ref = fields.Str(required=False, allow_none=True, validate=validate.Length(max=100))
    claim_notes = fields.Str(required=False, allow_none=True, validate=validate.Length(max=255))


class BillingResponseSchema(Schema):
    public_id = fields.Str(dump_only=True)
    bill_number = fields.Str(dump_only=True)
    patient_public_id = fields.Str(dump_only=True)
    items = fields.List(fields.Nested(BillingItemSchema))
    total_bill = fields.Float()
    approved_amount = fields.Float()
    patient_payable = fields.Float()
    insurance_provider = fields.Str()
    policy_number = fields.Str()
    claim_status = fields.Str()
    claim_notes = fields.Str()
    created_at = fields.DateTime(dump_only=True)
