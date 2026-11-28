from app.extensions import db
from app.models.patient import Patient
from app.crypto.aes_cipher import AESCipher


def _create_patient_with_insurance():
    p = Patient(
        first_name_enc=AESCipher.encrypt("Neha"),
        last_name_enc=AESCipher.encrypt("Kapoor"),
        dob_enc=AESCipher.encrypt("1992-08-15"),
        gender_enc=AESCipher.encrypt("Female"),
        phone_enc=AESCipher.encrypt("9811122233"),
        email_enc=AESCipher.encrypt("neha@example.com"),
        address_enc=AESCipher.encrypt("42 Indiranagar, Bengaluru"),
        insurance_provider_enc=AESCipher.encrypt("HDFC Ergo"),
        policy_number_enc=AESCipher.encrypt("HDFC-556677"),
        blood_group_enc=AESCipher.encrypt("B+"),
    )
    db.session.add(p)
    db.session.commit()
    return p


def test_receptionist_integrated_insurance_and_billing_dashboard(
    client, receptionist_token, doctor_token, nurse_token, patient_token, admin_token
):
    """
    Verifies that RECEPTIONIST has integrated Insurance & Billing capabilities in dashboard
    and billing APIs while clinical record access remains restricted.
    """
    pat = _create_patient_with_insurance()
    rec_headers = {'Authorization': f'Bearer {receptionist_token}'}

    # 1. Receptionist views patient insurance info via Patient Directory
    pat_res = client.get(f'/api/v1/patients/{pat.public_id}', headers=rec_headers)
    assert pat_res.status_code == 200
    pat_data = pat_res.get_json()['data']
    assert pat_data['insurance_provider'] == 'HDFC Ergo'
    assert pat_data['policy_number'] == 'HDFC-556677'

    # 2. Receptionist creates a billing & insurance claim
    bill_payload = {
        'patient_public_id': pat.public_id,
        'items': [
            {'item_name': 'Consultation', 'quantity': 1, 'unit_price': 1000},
            {'item_name': 'Lab tests', 'quantity': 1, 'unit_price': 1500}
        ],
        'approved_amount': 2000.0
    }
    create_res = client.post('/api/v1/billing', json=bill_payload, headers=rec_headers)
    assert create_res.status_code == 201
    claim_data = create_res.get_json()['data']
    assert claim_data['total_bill'] == 2500.0
    assert claim_data['approved_amount'] == 2000.0
    assert claim_data['patient_payable'] == 500.0

    # 3. Receptionist views patient billing history and claim detail
    hist_res = client.get(f'/api/v1/billing/patient/{pat.public_id}', headers=rec_headers)
    assert hist_res.status_code == 200
    assert hist_res.get_json()['total'] >= 1

    detail_res = client.get(f"/api/v1/billing/{claim_data['public_id']}", headers=rec_headers)
    assert detail_res.status_code == 200

    # 4. Receptionist dashboard stats include integrated Insurance & Billing section
    dash_res = client.get('/api/v1/dashboard/stats', headers=rec_headers)
    assert dash_res.status_code == 200
    dash_data = dash_res.get_json()['data']
    assert dash_data['role'] == 'RECEPTIONIST'
    assert dash_data['statistics']['total_claims'] >= 1
    assert dash_data['statistics']['total_bill_amount'] >= 2500.0
    assert len(dash_data['recent_claims']) >= 1

    # 5. Receptionist remains blocked from clinical medical records and cryptographic search
    med_res = client.get(f'/api/v1/medical-records/patient/{pat.public_id}', headers=rec_headers)
    assert med_res.status_code == 403

    search_res = client.post('/api/v1/search', json={'query': 'Neha'}, headers=rec_headers)
    assert search_res.status_code == 403

    # 6. Unauthorized roles cannot create billing claims
    for tok in (doctor_token, nurse_token, patient_token, admin_token):
        unauth_res = client.post('/api/v1/billing', json=bill_payload, headers={'Authorization': f'Bearer {tok}'})
        assert unauth_res.status_code == 403


def test_insurance_officer_migration_and_jwt_revocation(client, app, admin_token):
    """
    Verifies migration of active INSURANCE_OFFICER account to RECEPTIONIST:
    - Preserves user ID, email, password hash, name, active status, and historical audit logs.
    - Old JWT token with INSURANCE_OFFICER claim is revoked (401).
    - Re-login returns RECEPTIONIST role and Receptionist dashboard + Insurance & Billing access.
    - Registering new INSURANCE_OFFICER accounts is rejected.
    """
    from flask_jwt_extended import create_access_token
    from app.models.user import User
    from app.models.role import Role
    from app.models.audit_log import AuditLog

    ins_role = Role.query.filter_by(name='INSURANCE_OFFICER').first()
    rec_role = Role.query.filter_by(name='RECEPTIONIST').first()
    assert ins_role is not None and rec_role is not None

    legacy_user = User(
        email='legacy.ins@example.com',
        first_name='Ganesh',
        last_name='Acharya',
        role_id=ins_role.id,
        is_active=True
    )
    legacy_user.set_password('SecurePass123!')
    db.session.add(legacy_user)
    db.session.commit()

    original_id = legacy_user.id
    original_pw_hash = legacy_user.password_hash

    # Create a historical audit log with INSURANCE_OFFICER role
    hist_log = AuditLog(
        user_id=legacy_user.id,
        user_role='INSURANCE_OFFICER',
        action='VIEW_PATIENT_BILLING_CLAIMS',
        purpose='STANDARD',
        ip_address='127.0.0.1',
        user_agent='pytest'
    )
    db.session.add(hist_log)
    db.session.commit()

    # Issue a token BEFORE migration with old role claim
    old_token = create_access_token(identity=str(legacy_user.id), additional_claims={'role': 'INSURANCE_OFFICER'})

    # Perform migration to RECEPTIONIST
    legacy_user.role_id = rec_role.id
    db.session.commit()

    # Preserved attributes
    db.session.refresh(legacy_user)
    assert legacy_user.id == original_id
    assert legacy_user.email == 'legacy.ins@example.com'
    assert legacy_user.password_hash == original_pw_hash
    assert legacy_user.is_active is True
    assert legacy_user.role.name == 'RECEPTIONIST'

    # Historical audit log remains unchanged
    db.session.refresh(hist_log)
    assert hist_log.user_role == 'INSURANCE_OFFICER'

    # Old JWT with INSURANCE_OFFICER claim must be rejected (401)
    stale_res = client.get('/api/v1/dashboard/stats', headers={'Authorization': f'Bearer {old_token}'})
    assert stale_res.status_code == 401

    # Re-login with same credentials returns RECEPTIONIST role
    login_res = client.post('/api/v1/auth/login', json={
        'email': 'legacy.ins@example.com',
        'password': 'SecurePass123!'
    })
    assert login_res.status_code == 200
    login_data = login_res.get_json()['data']
    assert login_data['user']['role'] == 'RECEPTIONIST'
    new_token = login_data['access_token']

    # Dashboard opens Receptionist dashboard with Insurance & Billing
    dash_res = client.get('/api/v1/dashboard/stats', headers={'Authorization': f'Bearer {new_token}'})
    assert dash_res.status_code == 200
    assert dash_res.get_json()['data']['role'] == 'RECEPTIONIST'
    assert 'recent_claims' in dash_res.get_json()['data']

    # Creating a new INSURANCE_OFFICER account is rejected
    reg_res = client.post('/api/v1/auth/register', json={
        'email': 'new.ins@example.com',
        'password': 'Password123!',
        'first_name': 'New',
        'last_name': 'Ins',
        'role_name': 'INSURANCE_OFFICER'
    }, headers={'Authorization': f'Bearer {admin_token}'})
    assert reg_res.status_code == 400
