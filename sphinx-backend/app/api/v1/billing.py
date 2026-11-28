from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.schemas.billing_schema import (
    BillingCreateSchema,
    PatientInsuranceUpsertSchema,
    PreAuthCreateSchema,
    PreAuthUpdateSchema,
    SettlementUpdateSchema,
    PaymentStatusUpdateSchema,
)
from app.services.billing_service import BillingService
from app.utils.rbac import roles_allowed
from app.utils.audit_decorator import audit_log
from app.models.role import Role
from app.repositories.user_repository import UserRepository

billing_bp = Blueprint('billing', __name__, url_prefix='/api/v1/billing')
billing_create_schema = BillingCreateSchema()
insurance_upsert_schema = PatientInsuranceUpsertSchema()
pre_auth_create_schema = PreAuthCreateSchema()
pre_auth_update_schema = PreAuthUpdateSchema()
settlement_update_schema = SettlementUpdateSchema()
payment_status_update_schema = PaymentStatusUpdateSchema()


def _caller_context():
    user_id = int(get_jwt_identity())
    user = UserRepository.get_by_id(user_id)
    role_name = user.role.name if user and user.role else ''
    return user_id, role_name


@billing_bp.route('/insurance/<patient_public_id>', methods=['GET'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST, Role.DOCTOR)
@audit_log(action='VIEW_PATIENT_INSURANCE', require_purpose=False)
def get_patient_insurance(patient_public_id):
    data = BillingService.get_patient_insurance(patient_public_id)
    return jsonify({'status': 'success', 'data': data}), 200


@billing_bp.route('/insurance/<patient_public_id>', methods=['PUT'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST)
@audit_log(action='UPSERT_PATIENT_INSURANCE', require_purpose=False)
def upsert_patient_insurance(patient_public_id):
    user_id, _ = _caller_context()
    data = request.get_json() or {}
    errors = insurance_upsert_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400
    loaded = insurance_upsert_schema.load(data)
    result = BillingService.upsert_patient_insurance(patient_public_id, loaded, actor_id=user_id)
    return jsonify({
        'status': 'success',
        'message': 'Patient insurance details and verification updated.',
        'data': result
    }), 200


@billing_bp.route('/pre-auth/patient/<patient_public_id>', methods=['GET'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST, Role.DOCTOR)
def get_patient_pre_auths(patient_public_id):
    rows = BillingService.get_patient_pre_authorizations(patient_public_id)
    return jsonify({'status': 'success', 'total': len(rows), 'data': rows}), 200


@billing_bp.route('/pre-auth', methods=['POST'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST)
@audit_log(action='CREATE_PRE_AUTHORIZATION', require_purpose=False)
def create_pre_auth():
    user_id, _ = _caller_context()
    data = request.get_json() or {}
    errors = pre_auth_create_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400
    loaded = pre_auth_create_schema.load(data)
    result = BillingService.create_pre_authorization(loaded, actor_id=user_id)
    return jsonify({
        'status': 'success',
        'message': 'Simulated pre-authorization request recorded.',
        'data': result
    }), 201


@billing_bp.route('/pre-auth/<public_id>', methods=['PATCH'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST)
@audit_log(action='UPDATE_PRE_AUTHORIZATION', require_purpose=False)
def update_pre_auth(public_id):
    data = request.get_json() or {}
    errors = pre_auth_update_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400
    loaded = pre_auth_update_schema.load(data)
    result = BillingService.update_pre_authorization(public_id, loaded)
    return jsonify({
        'status': 'success',
        'message': 'Pre-authorization status updated.',
        'data': result
    }), 200


@billing_bp.route('', methods=['POST'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST)
@audit_log(action='CREATE_BILLING_CLAIM', require_purpose=False)
def create_billing_claim():
    user_id, _ = _caller_context()
    data = request.get_json() or {}

    errors = billing_create_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400

    result = BillingService.create_billing_claim(data, officer_id=user_id)
    return jsonify({
        'status': 'success',
        'message': 'Billing statement and cashless claim recorded successfully.',
        'data': result
    }), 201


@billing_bp.route('/<public_id>/payment-status', methods=['PATCH'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST)
@audit_log(action='UPDATE_BILL_PAYMENT_STATUS', require_purpose=False)
def update_payment_status(public_id):
    data = request.get_json() or {}
    errors = payment_status_update_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400
    loaded = payment_status_update_schema.load(data)
    result = BillingService.update_payment_status(public_id, loaded)
    return jsonify({
        'status': 'success',
        'message': 'Payment status updated.',
        'data': result
    }), 200


@billing_bp.route('/<public_id>/settlement', methods=['PATCH'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST)
@audit_log(action='UPDATE_CLAIM_SETTLEMENT', require_purpose=False)
def update_settlement(public_id):
    data = request.get_json() or {}
    errors = settlement_update_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400
    loaded = settlement_update_schema.load(data)
    result = BillingService.update_settlement(public_id, loaded)
    return jsonify({
        'status': 'success',
        'message': 'Claim and settlement status updated.',
        'data': result
    }), 200


@billing_bp.route('/<public_id>/print-audit', methods=['POST'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST, Role.DOCTOR, Role.PATIENT)
@audit_log(action='PRINT_BILLING_STATEMENT', require_purpose=False)
def log_print_bill(public_id):
    user_id, role_name = _caller_context()
    record = BillingService.get_billing_record_by_public_id(
        public_id, caller_role=role_name, caller_user_id=user_id
    )
    return jsonify({
        'status': 'success',
        'message': 'Bill print action recorded in audit trail.',
        'data': {'bill_number': record['bill_number']}
    }), 200


@billing_bp.route('/patient/<patient_public_id>', methods=['GET'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST, Role.DOCTOR)
@audit_log(action='VIEW_PATIENT_BILLING_CLAIMS', require_purpose=False)
def get_patient_billing_records(patient_public_id):
    user_id, role_name = _caller_context()
    records = BillingService.get_patient_billing_records(
        patient_public_id, caller_role=role_name, caller_user_id=user_id
    )
    return jsonify({
        'status': 'success',
        'total': len(records),
        'data': records
    }), 200


@billing_bp.route('/my-bills', methods=['GET'])
@jwt_required()
@roles_allowed(Role.PATIENT)
@audit_log(action='PATIENT_VIEW_OWN_BILLS', require_purpose=False)
def get_my_bills():
    user_id, _ = _caller_context()
    records = BillingService.get_patient_own_bills(user_id)
    return jsonify({
        'status': 'success',
        'total': len(records),
        'data': records
    }), 200


@billing_bp.route('/admin/overview', methods=['GET'])
@jwt_required()
@roles_allowed(Role.ADMIN)
@audit_log(action='ADMIN_VIEW_BILLING_OVERVIEW', require_purpose=False)
def get_admin_overview():
    overview = BillingService.get_admin_billing_overview()
    return jsonify({'status': 'success', 'data': overview}), 200


@billing_bp.route('/<public_id>', methods=['GET'])
@jwt_required()
@roles_allowed(Role.RECEPTIONIST, Role.DOCTOR, Role.PATIENT)
@audit_log(action='VIEW_BILLING_CLAIM_DETAIL', require_purpose=False)
def get_billing_record(public_id):
    user_id, role_name = _caller_context()
    record = BillingService.get_billing_record_by_public_id(
        public_id, caller_role=role_name, caller_user_id=user_id
    )
    return jsonify({
        'status': 'success',
        'data': record
    }), 200
