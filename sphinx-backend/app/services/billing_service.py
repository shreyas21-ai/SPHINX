import json
import uuid
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Dict, Any, List, Optional
from app.extensions import db
from app.models.billing import BillingRecord, PatientInsurancePolicy, InsurancePreAuthorization
from app.models.role import Role
from app.repositories.billing_repository import BillingRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.appointment_repository import AppointmentRepository
from app.crypto.aes_cipher import AESCipher
from app.utils.exceptions import NotFoundException, BadRequestException, ForbiddenException
from app.utils.timezone import utcnow_naive


def _to_decimal(value: Any, default: str = '0.00') -> Decimal:
    if value is None or value == '':
        return Decimal(default)
    try:
        return Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise BadRequestException("Invalid monetary amount provided.")


def _enc_decimal(val: Decimal) -> str:
    return AESCipher.encrypt(f"{val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}")


def _dec_decimal(enc_val: Optional[str], fallback: Optional[float] = 0.0) -> Decimal:
    if enc_val:
        try:
            return _to_decimal(AESCipher.decrypt(enc_val))
        except Exception:
            pass
    return _to_decimal(fallback if fallback is not None else 0.0)


def _settlement_status(settled: Decimal, due: Decimal) -> str:
    if due <= Decimal('0.00'):
        return 'NOT_APPLICABLE'
    if settled <= Decimal('0.00'):
        return 'UNPAID'
    if settled < due:
        return 'PARTIALLY_SETTLED'
    return 'SETTLED'


def _mask_txn(ref: Optional[str]) -> Optional[str]:
    if not ref:
        return None
    if len(ref) <= 4:
        return '****'
    return f"{'*' * (len(ref) - 4)}{ref[-4:]}"


class BillingService:
    # ------------------------------------------------------------------
    # Phase 1: Patient Insurance & Verification
    # ------------------------------------------------------------------
    @staticmethod
    def get_patient_insurance(patient_public_id: str) -> Dict[str, Any]:
        patient = PatientRepository.get_by_public_id(patient_public_id)
        if not patient:
            raise NotFoundException("Patient record not found.")

        policy = BillingRepository.get_policy_by_patient_id(patient.id)
        if policy:
            provider = AESCipher.decrypt(policy.insurance_provider_enc) if policy.insurance_provider_enc else None
            policy_num = AESCipher.decrypt(policy.policy_number_enc) if policy.policy_number_enc else None
            coverage_limit = float(_dec_decimal(policy.coverage_limit_enc)) if policy.coverage_limit_enc else None
            coverage_notes = AESCipher.decrypt(policy.coverage_notes_enc) if policy.coverage_notes_enc else None
            return {
                'public_id': policy.public_id,
                'patient_public_id': patient.public_id,
                'insurance_provider': provider,
                'policy_number': policy_num,
                'coverage_limit': coverage_limit,
                'coverage_notes': coverage_notes,
                'policy_valid_from': policy.policy_valid_from.isoformat() if policy.policy_valid_from else None,
                'policy_valid_until': policy.policy_valid_until.isoformat() if policy.policy_valid_until else None,
                'verification_status': policy.verification_status,
                'verification_notes': policy.verification_notes,
                'verified_at': policy.verified_at.isoformat() if policy.verified_at else None,
                'updated_at': policy.updated_at.isoformat() if policy.updated_at else None,
            }

        # Fallback to existing Patient encrypted fields
        provider = AESCipher.decrypt(patient.insurance_provider_enc) if patient.insurance_provider_enc else None
        policy_num = AESCipher.decrypt(patient.policy_number_enc) if patient.policy_number_enc else None
        return {
            'public_id': None,
            'patient_public_id': patient.public_id,
            'insurance_provider': provider,
            'policy_number': policy_num,
            'coverage_limit': None,
            'coverage_notes': None,
            'policy_valid_from': None,
            'policy_valid_until': None,
            'verification_status': PatientInsurancePolicy.VERIFICATION_UNVERIFIED,
            'verification_notes': None,
            'verified_at': None,
            'updated_at': None,
        }

    @staticmethod
    def upsert_patient_insurance(patient_public_id: str, data: Dict[str, Any], actor_id: int) -> Dict[str, Any]:
        patient = PatientRepository.get_by_public_id(patient_public_id)
        if not patient:
            raise NotFoundException("Patient record not found.")

        provider = (data.get('insurance_provider') or '').strip()
        policy_num = (data.get('policy_number') or '').strip()
        if not provider or not policy_num:
            raise BadRequestException("Insurance provider and policy number are required.")

        valid_from = data.get('policy_valid_from')
        valid_until = data.get('policy_valid_until')
        if valid_from and valid_until and valid_until < valid_from:
            raise BadRequestException("Policy valid-until date cannot precede valid-from date.")

        policy = BillingRepository.get_policy_by_patient_id(patient.id)
        if not policy:
            policy = PatientInsurancePolicy(patient_id=patient.id)

        policy.updated_by_id = actor_id
        policy.insurance_provider_enc = AESCipher.encrypt(provider)
        policy.policy_number_enc = AESCipher.encrypt(policy_num)
        if data.get('coverage_limit') is not None:
            cov = _to_decimal(data['coverage_limit'])
            if cov < Decimal('0.00'):
                raise BadRequestException("Coverage limit cannot be negative.")
            policy.coverage_limit_enc = _enc_decimal(cov)
        if 'coverage_notes' in data:
            notes = (data.get('coverage_notes') or '').strip()
            policy.coverage_notes_enc = AESCipher.encrypt(notes) if notes else None
        if 'policy_valid_from' in data:
            policy.policy_valid_from = valid_from
        if 'policy_valid_until' in data:
            policy.policy_valid_until = valid_until

        ver_status = data.get('verification_status') or policy.verification_status or PatientInsurancePolicy.VERIFICATION_UNVERIFIED
        policy.verification_status = ver_status
        if 'verification_notes' in data:
            policy.verification_notes = (data.get('verification_notes') or '').strip() or None
        if ver_status == PatientInsurancePolicy.VERIFICATION_VERIFIED and not policy.verified_at:
            policy.verified_at = utcnow_naive()

        # Sync Patient encrypted insurance columns for Patient Directory consistency
        patient.insurance_provider_enc = AESCipher.encrypt(provider)
        patient.policy_number_enc = AESCipher.encrypt(policy_num)

        BillingRepository.save_policy(policy)
        return BillingService.get_patient_insurance(patient_public_id)

    # ------------------------------------------------------------------
    # Phase 1: Simulated / Manual Pre-Authorization
    # ------------------------------------------------------------------
    @staticmethod
    def format_pre_auth(pa: InsurancePreAuthorization) -> Dict[str, Any]:
        req_amt = float(_dec_decimal(pa.requested_amount_enc))
        app_amt = float(_dec_decimal(pa.approved_amount_enc)) if pa.approved_amount_enc else 0.0
        return {
            'public_id': pa.public_id,
            'auth_reference': pa.auth_reference,
            'patient_public_id': pa.patient.public_id if pa.patient else None,
            'policy_public_id': pa.policy.public_id if pa.policy else None,
            'appointment_public_id': pa.appointment.public_id if pa.appointment else None,
            'requested_amount': req_amt,
            'approved_amount': app_amt,
            'status': pa.status,
            'is_simulated': bool(pa.is_simulated),
            'insurer_mode_label': 'Simulated / Manual Insurer Record',
            'remarks': pa.remarks,
            'requested_at': pa.requested_at.isoformat() if pa.requested_at else None,
            'authorization_date': pa.authorization_date.isoformat() if pa.authorization_date else None,
            'created_at': pa.created_at.isoformat() if pa.created_at else None,
        }

    @staticmethod
    def create_pre_authorization(data: Dict[str, Any], actor_id: int) -> Dict[str, Any]:
        patient = PatientRepository.get_by_public_id(data.get('patient_public_id'))
        if not patient:
            raise NotFoundException("Patient record not found.")

        req_amt = _to_decimal(data.get('requested_amount'))
        if req_amt <= Decimal('0.00'):
            raise BadRequestException("Requested pre-authorization amount must be greater than zero.")

        policy = None
        if data.get('policy_public_id'):
            policy = BillingRepository.get_policy_by_public_id(data['policy_public_id'])
        else:
            policy = BillingRepository.get_policy_by_patient_id(patient.id)

        appointment = None
        if data.get('appointment_public_id'):
            appointment = AppointmentRepository.get_by_public_id(data['appointment_public_id'])
            if not appointment or appointment.patient_id != patient.id:
                raise BadRequestException("Selected appointment does not belong to this patient.")

        auth_ref = f"PA-{utcnow_naive().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        pa = InsurancePreAuthorization(
            patient_id=patient.id,
            policy_id=policy.id if policy else None,
            appointment_id=appointment.id if appointment else None,
            created_by_id=actor_id,
            auth_reference=auth_ref,
            requested_amount_enc=_enc_decimal(req_amt),
            approved_amount_enc=_enc_decimal(Decimal('0.00')),
            status=InsurancePreAuthorization.STATUS_PENDING,
            is_simulated=True,
            remarks=(data.get('remarks') or '').strip() or None,
        )
        saved = BillingRepository.create_pre_auth(pa)
        return BillingService.format_pre_auth(saved)

    @staticmethod
    def get_patient_pre_authorizations(patient_public_id: str) -> List[Dict[str, Any]]:
        patient = PatientRepository.get_by_public_id(patient_public_id)
        if not patient:
            raise NotFoundException("Patient record not found.")
        rows = BillingRepository.get_pre_auths_by_patient_id(patient.id)
        return [BillingService.format_pre_auth(r) for r in rows]

    @staticmethod
    def update_pre_authorization(public_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        pa = BillingRepository.get_pre_auth_by_public_id(public_id)
        if not pa:
            raise NotFoundException("Pre-authorization record not found.")

        status = data.get('status')
        req_amt = _dec_decimal(pa.requested_amount_enc)
        app_amt = _to_decimal(data.get('approved_amount'), '0.00') if data.get('approved_amount') is not None else _dec_decimal(pa.approved_amount_enc)

        if app_amt < Decimal('0.00') or app_amt > req_amt:
            raise BadRequestException("Approved amount must be between 0 and requested amount.")

        if status == InsurancePreAuthorization.STATUS_REJECTED:
            app_amt = Decimal('0.00')
        elif status == InsurancePreAuthorization.STATUS_APPROVED and app_amt <= Decimal('0.00'):
            raise BadRequestException("Approved pre-authorization requires a positive approved amount.")
        elif status == InsurancePreAuthorization.STATUS_PARTIALLY_APPROVED and (app_amt <= Decimal('0.00') or app_amt >= req_amt):
            raise BadRequestException("Partial approval requires an approved amount strictly between 0 and requested amount.")

        pa.status = status
        pa.approved_amount_enc = _enc_decimal(app_amt)
        if 'remarks' in data:
            pa.remarks = (data.get('remarks') or '').strip() or pa.remarks
        if status in (
            InsurancePreAuthorization.STATUS_APPROVED,
            InsurancePreAuthorization.STATUS_PARTIALLY_APPROVED,
            InsurancePreAuthorization.STATUS_REJECTED,
        ):
            pa.authorization_date = data.get('authorization_date') or pa.authorization_date or utcnow_naive()

        saved = BillingRepository.update_pre_auth(pa)
        return BillingService.format_pre_auth(saved)

    # ------------------------------------------------------------------
    # Phase 2, 3, 5: Final Hospital Bill Generation & Settlement Tracking
    # ------------------------------------------------------------------
    @staticmethod
    def get_decrypted_amounts(record: BillingRecord) -> Dict[str, float]:
        total = float(_dec_decimal(record.total_bill_enc, record.total_bill))
        approved = float(_dec_decimal(record.approved_amount_enc, record.approved_amount))
        payable = float(_dec_decimal(record.patient_payable_enc, record.patient_payable))
        ins_settled = float(_dec_decimal(record.insurer_settled_amount_enc, 0.0))
        pat_settled = float(_dec_decimal(record.patient_settled_amount_enc, 0.0))
        return {
            'total_bill': total,
            'approved_amount': approved,
            'patient_payable': payable,
            'insurer_settled_amount': ins_settled,
            'patient_settled_amount': pat_settled,
        }

    @staticmethod
    def create_billing_claim(data: Dict[str, Any], officer_id: int) -> Dict[str, Any]:
        idempotency_key = (data.get('idempotency_key') or '').strip() or None
        if idempotency_key:
            existing = BillingRepository.get_by_idempotency_key(idempotency_key)
            if existing:
                pat_pub = existing.patient.public_id if existing.patient else data.get('patient_public_id', '')
                return BillingService.format_billing_record(existing, pat_pub)

        patient_public_id = data.get('patient_public_id')
        patient = PatientRepository.get_by_public_id(patient_public_id)
        if not patient:
            raise NotFoundException("Patient record not found.")

        raw_items = data.get('items') or []
        if not raw_items:
            raise BadRequestException("At least one billing item is required.")

        appointment = None
        if data.get('appointment_public_id'):
            appointment = AppointmentRepository.get_by_public_id(data['appointment_public_id'])
            if not appointment or appointment.patient_id != patient.id:
                raise BadRequestException("Selected appointment does not belong to this patient.")

        pre_auth = None
        if data.get('pre_auth_public_id'):
            pre_auth = BillingRepository.get_pre_auth_by_public_id(data['pre_auth_public_id'])
            if not pre_auth or pre_auth.patient_id != patient.id:
                raise BadRequestException("Selected pre-authorization does not belong to this patient.")

        calculated_items = []
        total_bill = Decimal('0.00')

        for item in raw_items:
            name = (item.get('item_name') or '').strip()
            if not name:
                raise BadRequestException("Each billing item must have a description.")
            qty = int(item.get('quantity', 1))
            if qty < 1:
                raise BadRequestException("Item quantity must be at least 1.")
            unit_price = _to_decimal(item.get('unit_price', 0))
            if unit_price < Decimal('0.00'):
                raise BadRequestException("Item unit price cannot be negative.")
            amount = (unit_price * Decimal(qty)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            total_bill += amount

            calculated_items.append({
                'category': (item.get('category') or 'General').strip(),
                'item_name': name,
                'quantity': qty,
                'unit_price': float(unit_price),
                'amount': float(amount),
            })

        total_bill = total_bill.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        has_insurance = data.get('has_insurance')
        if has_insurance is False:
            approved_amount = Decimal('0.00')
            ins_provider = None
            pol_num = None
        else:
            approved_amount = _to_decimal(data.get('approved_amount', 0))
            ins_provider = (data.get('insurance_provider') or '').strip() or None
            pol_num = (data.get('policy_number') or '').strip() or None

        if approved_amount < Decimal('0.00'):
            raise BadRequestException("Approved amount cannot be negative.")
        if approved_amount > total_bill:
            raise BadRequestException("Insurer-approved amount cannot exceed total bill amount.")

        patient_payable = (total_bill - approved_amount).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        policy = BillingRepository.get_policy_by_patient_id(patient.id)
        verification_status = policy.verification_status if policy else 'UNVERIFIED'
        pre_auth_status = pre_auth.status if pre_auth else 'NOT_REQUESTED'

        if approved_amount == Decimal('0.00'):
            approval_status = 'PENDING' if (has_insurance or ins_provider) else 'SELF_PAY'
            claim_status = 'PROCESSED'
            submission_status = 'NOT_SUBMITTED'
        elif approved_amount < total_bill:
            approval_status = 'PARTIALLY_APPROVED'
            claim_status = 'PARTIALLY_APPROVED'
            submission_status = 'SUBMITTED'
        else:
            approval_status = 'APPROVED'
            claim_status = 'APPROVED'
            submission_status = 'SUBMITTED'

        now = utcnow_naive()
        bill_number = f"SPH-BILL-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        claim_ref = (data.get('claim_reference') or '').strip() or (
            f"CLM-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}" if approved_amount > Decimal('0.00') else None
        )

        payment_method = (data.get('payment_method') or 'CASH').upper()
        payment_status = (data.get('payment_status') or 'PENDING').upper()
        txn_ref = (data.get('transaction_ref') or '').strip() or None
        pat_settled_amt = patient_payable if payment_status == 'PAID' else Decimal('0.00')

        # Store encrypted financial & policy fields; store '[]' / 0.0 / None in legacy plaintext columns
        record = BillingRecord(
            bill_number=bill_number,
            patient_id=patient.id,
            appointment_id=appointment.id if appointment else None,
            pre_auth_id=pre_auth.id if pre_auth else None,
            created_by_id=officer_id,
            idempotency_key=idempotency_key,
            items_json='[]',
            total_bill=0.0,
            approved_amount=0.0,
            patient_payable=0.0,
            items_json_enc=AESCipher.encrypt(json.dumps(calculated_items)),
            total_bill_enc=_enc_decimal(total_bill),
            approved_amount_enc=_enc_decimal(approved_amount),
            patient_payable_enc=_enc_decimal(patient_payable),
            insurer_settled_amount_enc=_enc_decimal(Decimal('0.00')),
            patient_settled_amount_enc=_enc_decimal(pat_settled_amt),
            patient_txn_ref_enc=AESCipher.encrypt(txn_ref) if txn_ref else None,
            insurance_provider=ins_provider,
            policy_number=None,
            policy_number_enc=AESCipher.encrypt(pol_num) if pol_num else None,
            payment_method=payment_method,
            payment_status=payment_status,
            claim_reference=claim_ref,
            claim_notes=(data.get('claim_notes') or '').strip() or None,
            claim_status=claim_status,
            verification_status=verification_status,
            pre_auth_status=pre_auth_status,
            claim_submission_status=submission_status,
            claim_approval_status=approval_status,
            insurer_settlement_status=_settlement_status(Decimal('0.00'), approved_amount),
            patient_settlement_status='SETTLED' if payment_status == 'PAID' else _settlement_status(pat_settled_amt, patient_payable),
            patient_settled_at=now if payment_status == 'PAID' else None,
        )

        saved = BillingRepository.create(record)
        return BillingService.format_billing_record(saved, patient_public_id)

    @staticmethod
    def update_payment_status(public_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        record = BillingRepository.get_by_public_id(public_id)
        if not record:
            raise NotFoundException("Billing statement record not found.")

        payment_status = (data.get('payment_status') or 'PENDING').upper()
        record.payment_status = payment_status
        if data.get('payment_method'):
            record.payment_method = data['payment_method'].upper()
        if data.get('transaction_ref'):
            record.patient_txn_ref_enc = AESCipher.encrypt(data['transaction_ref'].strip())

        patient_payable = _dec_decimal(record.patient_payable_enc, record.patient_payable)
        if payment_status == 'PAID':
            record.patient_settled_amount_enc = _enc_decimal(patient_payable)
            record.patient_settlement_status = 'SETTLED'
            record.patient_settled_at = utcnow_naive()
        elif payment_status == 'PENDING':
            record.patient_settled_amount_enc = _enc_decimal(Decimal('0.00'))
            record.patient_settlement_status = 'UNPAID'
        else:
            record.patient_settlement_status = 'PARTIALLY_SETTLED'

        saved = BillingRepository.update(record)
        pat_pub = saved.patient.public_id if saved.patient else ''
        return BillingService.format_billing_record(saved, pat_pub)

    @staticmethod
    def update_settlement(public_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        record = BillingRepository.get_by_public_id(public_id)
        if not record:
            raise NotFoundException("Billing statement record not found.")

        total_bill = _dec_decimal(record.total_bill_enc, record.total_bill)
        approved_amount = _dec_decimal(record.approved_amount_enc, record.approved_amount)
        ins_settled = _dec_decimal(record.insurer_settled_amount_enc, 0.0)
        pat_settled = _dec_decimal(record.patient_settled_amount_enc, 0.0)

        if 'approved_amount' in data and data['approved_amount'] is not None:
            new_app = _to_decimal(data['approved_amount'])
            if new_app < Decimal('0.00') or new_app > total_bill:
                raise BadRequestException("Approved amount must be between 0 and total bill amount.")
            approved_amount = new_app
            record.approved_amount_enc = _enc_decimal(approved_amount)

        patient_payable = (total_bill - approved_amount).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        record.patient_payable_enc = _enc_decimal(patient_payable)

        if data.get('claim_submission_status'):
            record.claim_submission_status = data['claim_submission_status']
        if data.get('claim_approval_status'):
            record.claim_approval_status = data['claim_approval_status']
            if data['claim_approval_status'] == 'REJECTED':
                approved_amount = Decimal('0.00')
                patient_payable = total_bill
                record.approved_amount_enc = _enc_decimal(approved_amount)
                record.patient_payable_enc = _enc_decimal(patient_payable)
            record.claim_status = data['claim_approval_status']

        if 'insurer_settled_amount' in data and data['insurer_settled_amount'] is not None:
            new_ins_settled = _to_decimal(data['insurer_settled_amount'])
            if new_ins_settled < Decimal('0.00') or new_ins_settled > approved_amount:
                raise BadRequestException("Insurer settled amount cannot exceed approved amount.")
            ins_settled = new_ins_settled
            record.insurer_settled_amount_enc = _enc_decimal(ins_settled)
            if ins_settled > Decimal('0.00'):
                record.insurer_settled_at = utcnow_naive()

        if 'insurer_txn_ref' in data and data['insurer_txn_ref']:
            record.insurer_txn_ref_enc = AESCipher.encrypt(data['insurer_txn_ref'].strip())

        if 'patient_settled_amount' in data and data['patient_settled_amount'] is not None:
            new_pat_settled = _to_decimal(data['patient_settled_amount'])
            if new_pat_settled < Decimal('0.00') or new_pat_settled > patient_payable:
                raise BadRequestException("Patient settled amount cannot exceed patient payable amount.")
            pat_settled = new_pat_settled
            record.patient_settled_amount_enc = _enc_decimal(pat_settled)
            if pat_settled > Decimal('0.00'):
                record.patient_settled_at = utcnow_naive()

        if 'patient_txn_ref' in data and data['patient_txn_ref']:
            record.patient_txn_ref_enc = AESCipher.encrypt(data['patient_txn_ref'].strip())

        if 'claim_notes' in data:
            record.claim_notes = (data.get('claim_notes') or '').strip() or record.claim_notes

        record.insurer_settlement_status = _settlement_status(ins_settled, approved_amount)
        record.patient_settlement_status = _settlement_status(pat_settled, patient_payable)

        saved = BillingRepository.update(record)
        pat_pub = saved.patient.public_id if saved.patient else ''
        return BillingService.format_billing_record(saved, pat_pub)

    @staticmethod
    def get_patient_billing_records(patient_public_id: str, caller_role: Optional[str] = None, caller_user_id: Optional[int] = None) -> List[Dict[str, Any]]:
        patient = PatientRepository.get_by_public_id(patient_public_id)
        if not patient:
            raise NotFoundException("Patient record not found.")

        if caller_role == Role.DOCTOR and caller_user_id:
            authorized_ids = PatientRepository.get_authorized_patient_ids_for_doctor(caller_user_id)
            if patient.id not in authorized_ids:
                raise ForbiddenException("Doctor is not authorized to view billing for this patient.")

        records = BillingRepository.get_by_patient_id(patient.id)
        return [BillingService.format_billing_record(r, patient_public_id) for r in records]

    @staticmethod
    def get_patient_own_bills(user_id: int) -> List[Dict[str, Any]]:
        from app.repositories.user_repository import UserRepository
        user = UserRepository.get_by_id(user_id)
        if not user or not user.is_active or not user.patient_id:
            return []
        patient = PatientRepository.get_by_id(user.patient_id)
        if not patient:
            return []
        records = BillingRepository.get_by_patient_id(patient.id)
        return [BillingService.format_billing_record(r, patient.public_id) for r in records]

    @staticmethod
    def get_billing_record_by_public_id(public_id: str, caller_role: Optional[str] = None, caller_user_id: Optional[int] = None) -> Dict[str, Any]:
        record = BillingRepository.get_by_public_id(public_id)
        if not record:
            raise NotFoundException("Billing statement record not found.")

        if caller_role == Role.DOCTOR and caller_user_id:
            authorized_ids = PatientRepository.get_authorized_patient_ids_for_doctor(caller_user_id)
            if record.patient_id not in authorized_ids:
                raise ForbiddenException("Doctor is not authorized to view this billing record.")
        elif caller_role == Role.PATIENT and caller_user_id:
            from app.repositories.user_repository import UserRepository
            user = UserRepository.get_by_id(caller_user_id)
            if not user or user.patient_id != record.patient_id:
                raise ForbiddenException("Patients may only view their own billing statements.")

        patient_public_id = record.patient.public_id if record.patient else ''
        return BillingService.format_billing_record(record, patient_public_id)

    @staticmethod
    def get_admin_billing_overview() -> Dict[str, Any]:
        """Operational monitoring for ADMIN without decrypted financial amounts or transaction refs."""
        records = BillingRecord.query.order_by(BillingRecord.created_at.desc()).limit(50).all()
        by_claim = {}
        by_insurer_settlement = {}
        for r in records:
            cs = r.claim_approval_status or r.claim_status or 'PENDING'
            by_claim[cs] = by_claim.get(cs, 0) + 1
            ist = r.insurer_settlement_status or 'UNPAID'
            by_insurer_settlement[ist] = by_insurer_settlement.get(ist, 0) + 1

        return {
            'total_bills': BillingRecord.query.count(),
            'total_pre_authorizations': InsurancePreAuthorization.query.count(),
            'claim_status_counts': by_claim,
            'insurer_settlement_counts': by_insurer_settlement,
            'recent_operations': [
                {
                    'public_id': r.public_id,
                    'bill_number': r.bill_number or f"SPH-{r.public_id[:8].upper()}",
                    'claim_status': r.claim_approval_status or r.claim_status,
                    'insurer_settlement_status': r.insurer_settlement_status,
                    'patient_settlement_status': r.patient_settlement_status,
                    'created_at': r.created_at.isoformat() if r.created_at else None,
                }
                for r in records[:15]
            ],
        }

    @staticmethod
    def format_billing_record(record: BillingRecord, patient_public_id: str) -> Dict[str, Any]:
        items = []
        if record.items_json_enc:
            try:
                items = json.loads(AESCipher.decrypt(record.items_json_enc))
            except Exception:
                items = []
        elif record.items_json:
            try:
                items = json.loads(record.items_json)
            except Exception:
                items = []

        patient = record.patient
        if not patient and patient_public_id:
            patient = PatientRepository.get_by_public_id(patient_public_id)

        patient_name = 'Patient'
        pat_insurance_provider = None
        pat_policy_number = None
        doctor_name = None
        if patient:
            first = AESCipher.decrypt(patient.first_name_enc) if patient.first_name_enc else ''
            last = AESCipher.decrypt(patient.last_name_enc) if patient.last_name_enc else ''
            full = f"{first} {last}".strip()
            if full:
                patient_name = full
            pat_insurance_provider = AESCipher.decrypt(patient.insurance_provider_enc) if patient.insurance_provider_enc else None
            pat_policy_number = AESCipher.decrypt(patient.policy_number_enc) if patient.policy_number_enc else None
            if patient.assigned_doctor:
                doctor_name = f"Dr. {patient.assigned_doctor.first_name} {patient.assigned_doctor.last_name}"

        apt_ref = None
        if record.appointment:
            apt_ref = f"APT-{record.appointment.public_id[:8].upper()}"
            if record.appointment.doctor:
                doctor_name = f"Dr. {record.appointment.doctor.first_name} {record.appointment.doctor.last_name}"

        amounts = BillingService.get_decrypted_amounts(record)
        ins_txn_ref = AESCipher.decrypt(record.insurer_txn_ref_enc) if record.insurer_txn_ref_enc else None
        pat_txn_ref = AESCipher.decrypt(record.patient_txn_ref_enc) if record.patient_txn_ref_enc else None
        dec_policy = AESCipher.decrypt(record.policy_number_enc) if record.policy_number_enc else record.policy_number
        effective_provider = record.insurance_provider
        effective_policy = dec_policy
        has_insurance = bool(effective_provider or effective_policy or amounts['approved_amount'] > 0)

        return {
            'public_id': record.public_id,
            'bill_number': record.bill_number or f"SPH-BILL-{record.id:05d}",
            'patient_public_id': patient_public_id,
            'patient_name': patient_name,
            'doctor_name': doctor_name,
            'appointment_public_id': record.appointment.public_id if record.appointment else None,
            'appointment_reference': apt_ref,
            'pre_auth_public_id': record.pre_auth.public_id if record.pre_auth else None,
            'pre_auth_reference': record.pre_auth.auth_reference if record.pre_auth else None,
            'items': items,
            'total_bill': amounts['total_bill'],
            'approved_amount': amounts['approved_amount'],
            'patient_payable': amounts['patient_payable'],
            'insurer_settled_amount': amounts['insurer_settled_amount'],
            'patient_settled_amount': amounts['patient_settled_amount'],
            'insurer_txn_ref': ins_txn_ref,
            'insurer_txn_ref_masked': _mask_txn(ins_txn_ref),
            'patient_txn_ref': pat_txn_ref,
            'patient_txn_ref_masked': _mask_txn(pat_txn_ref),
            'transaction_ref': pat_txn_ref or ins_txn_ref,
            'transaction_ref_masked': _mask_txn(pat_txn_ref or ins_txn_ref),
            'has_insurance': has_insurance,
            'insurance_provider': effective_provider or (pat_insurance_provider if has_insurance else None),
            'policy_number': effective_policy or (pat_policy_number if has_insurance else None),
            'payment_method': record.payment_method or 'CASH',
            'payment_status': record.payment_status or 'PENDING',
            'claim_reference': record.claim_reference,
            'claim_status': record.claim_status,
            'claim_notes': record.claim_notes,
            'verification_status': record.verification_status,
            'pre_auth_status': record.pre_auth_status,
            'claim_submission_status': record.claim_submission_status,
            'claim_approval_status': record.claim_approval_status,
            'insurer_settlement_status': record.insurer_settlement_status,
            'patient_settlement_status': record.patient_settlement_status,
            'insurer_settled_at': record.insurer_settled_at.isoformat() if record.insurer_settled_at else None,
            'patient_settled_at': record.patient_settled_at.isoformat() if record.patient_settled_at else None,
            'created_at': record.created_at.isoformat() if record.created_at else None,
        }
