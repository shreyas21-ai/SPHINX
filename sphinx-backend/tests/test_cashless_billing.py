"""
Comprehensive tests for Cashless Health Insurance & Encrypted Billing Workflow.
Runs against sphinx_test without modifying dev/prod data.
"""
import uuid
from datetime import date, datetime, timedelta, timezone
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.billing import BillingRecord, PatientInsurancePolicy, InsurancePreAuthorization
from app.crypto.aes_cipher import AESCipher


def _setup_cashless_actors():
    roles = {r.name: r.id for r in Role.query.all()}

    def _get_or_create_user(email, fname, lname, role_name, patient_id=None):
        u = User.query.filter_by(email=email).first()
        if not u:
            u = User(email=email, first_name=fname, last_name=lname, role_id=roles[role_name], patient_id=patient_id)
            u.set_password('CashlessPass123!')
            db.session.add(u)
            db.session.commit()
        return u

    p1 = Patient(
        first_name_enc=AESCipher.encrypt('Ananya'),
        last_name_enc=AESCipher.encrypt('Rao'),
        dob_enc=AESCipher.encrypt('1990-05-12'),
        gender_enc=AESCipher.encrypt('Female'),
        phone_enc=AESCipher.encrypt('9845012345'),
    )
    p2 = Patient(
        first_name_enc=AESCipher.encrypt('Vikram'),
        last_name_enc=AESCipher.encrypt('Menon'),
        dob_enc=AESCipher.encrypt('1985-03-20'),
        gender_enc=AESCipher.encrypt('Male'),
        phone_enc=AESCipher.encrypt('9845099999'),
    )
    db.session.add_all([p1, p2])
    db.session.commit()

    rec = _get_or_create_user('cb_rec@sphinx.test', 'Cashless', 'Rec', Role.RECEPTIONIST)
    doc_auth = _get_or_create_user('cb_doc_auth@sphinx.test', 'Auth', 'Doc', Role.DOCTOR)
    doc_other = _get_or_create_user('cb_doc_other@sphinx.test', 'Other', 'Doc', Role.DOCTOR)
    nurse = _get_or_create_user('cb_nurse@sphinx.test', 'Cashless', 'Nurse', Role.NURSE)
    admin = _get_or_create_user('cb_admin@sphinx.test', 'Cashless', 'Admin', Role.ADMIN)
    pat1_user = _get_or_create_user('cb_pat1@sphinx.test', 'Ananya', 'Rao', Role.PATIENT, patient_id=p1.id)
    pat2_user = _get_or_create_user('cb_pat2@sphinx.test', 'Vikram', 'Menon', Role.PATIENT, patient_id=p2.id)

    p1.assigned_doctor_id = doc_auth.id
    apt = Appointment(
        patient_id=p1.id,
        doctor_id=doc_auth.id,
        appointment_date=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=1),
        reason='Cashless surgical consultation',
        status=Appointment.STATUS_SCHEDULED,
    )
    db.session.add(apt)
    db.session.commit()

    return {
        'p1': p1,
        'p2': p2,
        'apt': apt,
        'rec_token': create_access_token(identity=str(rec.id)),
        'doc_auth_token': create_access_token(identity=str(doc_auth.id)),
        'doc_other_token': create_access_token(identity=str(doc_other.id)),
        'nurse_token': create_access_token(identity=str(nurse.id)),
        'admin_token': create_access_token(identity=str(admin.id)),
        'pat1_token': create_access_token(identity=str(pat1_user.id)),
        'pat2_token': create_access_token(identity=str(pat2_user.id)),
    }


def test_full_cashless_insurance_billing_encryption_and_settlement(client, app):
    with app.app_context():
        ctx = _setup_cashless_actors()
        p1_pub = ctx['p1'].public_id
        apt_pub = ctx['apt'].public_id
        rec_headers = {'Authorization': f"Bearer {ctx['rec_token']}"}

    # 1. Create insurance policy & verification status
    ins_res = client.put(f'/api/v1/billing/insurance/{p1_pub}', json={
        'insurance_provider': 'Star Health Cashless',
        'policy_number': 'STAR-998877',
        'coverage_limit': 500000.0,
        'policy_valid_from': '2026-01-01',
        'policy_valid_until': '2026-12-31',
        'verification_status': 'VERIFIED',
        'verification_notes': 'Verified via policy card',
    }, headers=rec_headers)
    assert ins_res.status_code == 200
    ins_data = ins_res.get_json()['data']
    assert ins_data['insurance_provider'] == 'Star Health Cashless'
    assert ins_data['verification_status'] == 'VERIFIED'

    # 2. Submit & partially approve simulated pre-authorization
    pa_res = client.post('/api/v1/billing/pre-auth', json={
        'patient_public_id': p1_pub,
        'appointment_public_id': apt_pub,
        'requested_amount': 12000.0,
        'remarks': 'Estimated inpatient care',
    }, headers=rec_headers)
    assert pa_res.status_code == 201
    pa_data = pa_res.get_json()['data']
    assert pa_data['status'] == 'PENDING'
    assert pa_data['is_simulated'] is True

    pa_upd = client.patch(f"/api/v1/billing/pre-auth/{pa_data['public_id']}", json={
        'status': 'PARTIALLY_APPROVED',
        'approved_amount': 8000.0,
        'remarks': 'Room cap applied',
    }, headers=rec_headers)
    assert pa_upd.status_code == 200
    assert pa_upd.get_json()['data']['status'] == 'PARTIALLY_APPROVED'
    assert pa_upd.get_json()['data']['approved_amount'] == 8000.0

    # 3. Validation rejects approved_amount > total_bill
    bad_bill = client.post('/api/v1/billing', json={
        'patient_public_id': p1_pub,
        'items': [{'category': 'Consultation', 'item_name': 'Consult', 'quantity': 1, 'unit_price': 1000}],
        'approved_amount': 5000.0,
    }, headers=rec_headers)
    assert bad_bill.status_code == 400

    # 4. Generate final bill with idempotency_key (partial approval)
    idem_key = str(uuid.uuid4())
    bill_payload = {
        'patient_public_id': p1_pub,
        'appointment_public_id': apt_pub,
        'pre_auth_public_id': pa_data['public_id'],
        'idempotency_key': idem_key,
        'items': [
            {'category': 'Consultation', 'item_name': 'Consultation', 'quantity': 1, 'unit_price': 1000},
            {'category': 'Treatment', 'item_name': 'Procedure', 'quantity': 1, 'unit_price': 9000},
        ],
        'approved_amount': 7500.0,
        'insurance_provider': 'Star Health Cashless',
        'policy_number': 'STAR-998877',
    }
    b_res1 = client.post('/api/v1/billing', json=bill_payload, headers=rec_headers)
    assert b_res1.status_code == 201
    b_data = b_res1.get_json()['data']
    assert b_data['bill_number'].startswith('SPH-BILL-')
    assert b_data['total_bill'] == 10000.0
    assert b_data['approved_amount'] == 7500.0
    assert b_data['patient_payable'] == 2500.0
    assert b_data['claim_approval_status'] == 'PARTIALLY_APPROVED'
    # Approving claim must NOT auto-mark insurer settlement as SETTLED
    assert b_data['insurer_settlement_status'] == 'UNPAID'
    assert b_data['patient_settlement_status'] == 'UNPAID'

    # 5. Duplicate submission with same idempotency_key returns existing bill without duplicate row
    b_res2 = client.post('/api/v1/billing', json=bill_payload, headers=rec_headers)
    assert b_res2.status_code == 201
    assert b_res2.get_json()['data']['public_id'] == b_data['public_id']

    # 6. Verify sensitive financial fields are encrypted in DB (no plaintext amounts on new record)
    with app.app_context():
        rec_row = BillingRecord.query.filter_by(public_id=b_data['public_id']).first()
        assert rec_row is not None
        assert rec_row.total_bill == 0.0
        assert rec_row.approved_amount == 0.0
        assert rec_row.patient_payable == 0.0
        assert rec_row.items_json == '[]'
        assert rec_row.total_bill_enc and rec_row.total_bill_enc != '10000.00'
        assert AESCipher.decrypt(rec_row.total_bill_enc) == '10000.00'
        assert AESCipher.decrypt(rec_row.approved_amount_enc) == '7500.00'
        assert AESCipher.decrypt(rec_row.patient_payable_enc) == '2500.00'

    # 7. Partial insurer & patient settlement with encrypted transaction references
    set_res = client.patch(f"/api/v1/billing/{b_data['public_id']}/settlement", json={
        'insurer_settled_amount': 5000.0,
        'insurer_txn_ref': 'NEFT-INS-908172',
        'patient_settled_amount': 1000.0,
        'patient_txn_ref': 'UPI-PAT-554433',
    }, headers=rec_headers)
    assert set_res.status_code == 200
    s_data = set_res.get_json()['data']
    assert s_data['insurer_settlement_status'] == 'PARTIALLY_SETTLED'
    assert s_data['patient_settlement_status'] == 'PARTIALLY_SETTLED'
    assert s_data['insurer_txn_ref_masked'] == '***********8172'

    with app.app_context():
        rec_row = BillingRecord.query.filter_by(public_id=b_data['public_id']).first()
        assert rec_row.insurer_txn_ref_enc and 'NEFT-INS' not in rec_row.insurer_txn_ref_enc
        assert AESCipher.decrypt(rec_row.insurer_txn_ref_enc) == 'NEFT-INS-908172'

    # 8. Print audit endpoint logs PRINT_BILLING_STATEMENT
    print_res = client.post(f"/api/v1/billing/{b_data['public_id']}/print-audit", headers=rec_headers)
    assert print_res.status_code == 200
    with app.app_context():
        assert AuditLog.query.filter_by(action='PRINT_BILLING_STATEMENT').count() >= 1

    # 9. Authorization & ownership checks
    # Authorized doctor and owning patient can view
    assert client.get(f"/api/v1/billing/{b_data['public_id']}", headers={'Authorization': f"Bearer {ctx['doc_auth_token']}"}).status_code == 200
    assert client.get(f"/api/v1/billing/{b_data['public_id']}", headers={'Authorization': f"Bearer {ctx['pat1_token']}"}).status_code == 200
    my_bills = client.get('/api/v1/billing/my-bills', headers={'Authorization': f"Bearer {ctx['pat1_token']}"})
    assert my_bills.status_code == 200
    assert any(b['public_id'] == b_data['public_id'] for b in my_bills.get_json()['data'])

    # Unauthorized doctor, nurse, other patient, and admin cannot view decrypted detail
    for tok in (ctx['doc_other_token'], ctx['nurse_token'], ctx['pat2_token'], ctx['admin_token']):
        assert client.get(f"/api/v1/billing/{b_data['public_id']}", headers={'Authorization': f"Bearer {tok}"}).status_code == 403

    # Admin overview returns counts/statuses only (no decrypted amounts)
    adm_res = client.get('/api/v1/billing/admin/overview', headers={'Authorization': f"Bearer {ctx['admin_token']}"})
    assert adm_res.status_code == 200
    adm_data = adm_res.get_json()['data']
    assert adm_data['total_bills'] >= 1
    assert 'total_bill' not in adm_data['recent_operations'][0]

    # Verify policy_number is encrypted on the new cashless bill (plaintext column is None)
    with app.app_context():
        rec_row = BillingRecord.query.filter_by(public_id=b_data['public_id']).first()
        assert rec_row.policy_number is None
        assert rec_row.policy_number_enc and 'STAR-998877' not in rec_row.policy_number_enc
        assert AESCipher.decrypt(rec_row.policy_number_enc) == 'STAR-998877'


def test_self_pay_bill_without_insurance_and_payment_status_update(client, app):
    with app.app_context():
        ctx = _setup_cashless_actors()
        p2_pub = ctx['p2'].public_id
        rec_headers = {'Authorization': f"Bearer {ctx['rec_token']}"}

    # 1. Generate normal bill without insurance
    res = client.post('/api/v1/billing', json={
        'patient_public_id': p2_pub,
        'items': [
            {'category': 'Consultation', 'item_name': 'General Consultation', 'quantity': 1, 'unit_price': 600},
            {'category': 'Medication', 'item_name': 'Prescription Meds', 'quantity': 2, 'unit_price': 200},
        ],
        'has_insurance': False,
        'payment_method': 'UPI',
        'payment_status': 'PENDING',
        'transaction_ref': 'UPI-99881122',
    }, headers=rec_headers)
    assert res.status_code == 201
    bill = res.get_json()['data']
    assert bill['has_insurance'] is False
    assert bill['total_bill'] == 1000.0
    assert bill['approved_amount'] == 0.0
    assert bill['patient_payable'] == 1000.0
    assert bill['payment_method'] == 'UPI'
    assert bill['payment_status'] == 'PENDING'

    # 2. Update payment status to PAID
    upd = client.patch(f"/api/v1/billing/{bill['public_id']}/payment-status", json={
        'payment_status': 'PAID',
        'payment_method': 'UPI',
        'transaction_ref': 'UPI-99881122-CONFIRMED',
    }, headers=rec_headers)
    assert upd.status_code == 200
    assert upd.get_json()['data']['payment_status'] == 'PAID'

    with app.app_context():
        row = BillingRecord.query.filter_by(public_id=bill['public_id']).first()
        assert row.total_bill == 0.0
        assert AESCipher.decrypt(row.patient_txn_ref_enc) == 'UPI-99881122-CONFIRMED'
        assert AuditLog.query.filter_by(action='UPDATE_BILL_PAYMENT_STATUS').count() >= 1
