import os
import re
import json
import pytest
from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.services.auth_service import AuthService
from flask_jwt_extended import create_access_token


def test_login_brute_force_lockout(client, app):
    """5 consecutive failed attempts on an existing user triggers 15-min account lockout."""
    email = 'lockout_isolated_test@sphinx.com'

    # Create dedicated user for brute-force lockout testing
    with app.app_context():
        doctor_role = Role.query.filter_by(name=Role.DOCTOR).first()
        u = User.query.filter_by(email=email).first()
        if not u:
            u = User(email=email, first_name='Lock', last_name='Target', role_id=doctor_role.id, is_active=True)
            db.session.add(u)
        u.set_password('CorrectPass123!')
        u.failed_login_count = 0
        u.locked_until = None
        db.session.commit()





    # Perform 4 failed logins (should return 401 Unauthorized)
    for i in range(4):
        res = client.post('/api/v1/auth/login', json={
            'email': email,
            'password': f'WrongPass{i}!'
        })
        assert res.status_code == 401
        data = res.get_json()
        assert data['status'] == 'error'

    # 5th failed attempt should trigger lockout (403 Forbidden)
    res5 = client.post('/api/v1/auth/login', json={
        'email': email,
        'password': 'WrongPass5!'
    })
    assert res5.status_code == 403
    assert 'locked' in res5.get_json()['message'].lower()

    # 6th attempt even with CORRECT password should remain locked out (403 Forbidden)
    res6 = client.post('/api/v1/auth/login', json={
        'email': email,
        'password': 'CorrectPass123!'
    })
    assert res6.status_code == 403
    assert 'locked' in res6.get_json()['message'].lower()


def test_forgot_password_safe_response_and_hashing(client, app, doctor_user):
    """Forgot password must not leak raw reset token in HTTP response and must store SHA-256 hash."""
    email = doctor_user.email

    res = client.post('/api/v1/auth/forgot-password', json={
        'email': email
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data['status'] == 'success'
    # CRITICAL: Verify no reset token is leaked in JSON response
    assert 'reset_token' not in json.dumps(data)
    assert 'token' not in data.get('data', {})

    # Check database: reset_token must be a 64-char SHA-256 hex string, not plaintext
    with app.app_context():
        db.session.expire_all()
        u = db.session.get(User, doctor_user.id)
        assert u.reset_token is not None
        assert len(u.reset_token) == 64  # SHA-256 hex length
        assert u.reset_token_expires is not None
        assert u.reset_token_expires > datetime.now(timezone.utc).replace(tzinfo=None)


def test_forgot_password_nonexistent_email_safe_response(client):
    """Forgot password for non-existent email returns generic success to prevent email enumeration."""
    res = client.post('/api/v1/auth/forgot-password', json={
        'email': 'nonexistent_user_xyz@sphinx.com'
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data['status'] == 'success'
    assert 'instructions have been sent' in data['message'].lower()


def test_reset_password_flow(client, app, nurse_user):
    """Test full reset password flow with token extraction and single-use invalidation."""
    email = nurse_user.email

    # Trigger forgot-password
    res = client.post('/api/v1/auth/forgot-password', json={'email': email})
    assert res.status_code == 200

    # Read token from dev spool file instance/dev_emails.log
    dev_log = os.path.join(app.root_path, '..', 'instance', 'dev_emails.log')
    raw_token = None
    if os.path.exists(dev_log):
        with open(dev_log, 'r', encoding='utf-8') as f:
            content = f.read()
            matches = re.findall(rf'To:\s*{re.escape(email)}.*?token=([A-Za-z0-9_\-]+)', content, re.DOTALL)
            if matches:
                raw_token = matches[-1]

    assert raw_token is not None, f"Raw token for {email} should have been spooled to dev_emails.log"

    # Reset password with valid token
    res_reset = client.post('/api/v1/auth/reset-password', json={
        'token': raw_token,
        'new_password': 'NewNursePass123!'
    })
    assert res_reset.status_code == 200
    assert res_reset.get_json()['status'] == 'success'

    # Verify single-use: repeating with the same token must fail
    res_reuse = client.post('/api/v1/auth/reset-password', json={
        'token': raw_token,
        'new_password': 'AnotherPassword123!'
    })
    assert res_reuse.status_code == 400

    # Verify login works with new password and fails with old
    res_old = client.post('/api/v1/auth/login', json={
        'email': email,
        'password': 'NursePass123!'
    })
    assert res_old.status_code == 401

    res_new = client.post('/api/v1/auth/login', json={
        'email': email,
        'password': 'NewNursePass123!'
    })
    assert res_new.status_code == 200
    assert 'access_token' in res_new.get_json()['data']


def test_public_patient_registration_enforces_patient_role(client, app):
    """Registering via /register-patient must force PATIENT role even if client passes ADMIN."""
    res = client.post('/api/v1/auth/register-patient', json={
        'email': 'alice.patient.unique@test.com',
        'password': 'PatientSecure123!',
        'first_name': 'Alice',
        'last_name': 'Wonderland',
        'date_of_birth': '1995-04-12',
        'gender': 'Female',
        'phone': '555-0199',
        'address': '123 Wonderland Ave',
        'emergency_contact': 'Bob Wonderland 555-0198',
        'role': 'ADMIN'  # Attacker attempt to escalate
    })
    assert res.status_code == 201
    data = res.get_json()
    assert data['status'] == 'success'
    user_data = data['data']['user']
    assert user_data['role'] == Role.PATIENT

    # Verify database record
    with app.app_context():
        u = User.query.filter_by(email='alice.patient.unique@test.com').first()
        assert u is not None
        assert u.role.name == Role.PATIENT
        assert u.patient_id is not None
        p = db.session.get(Patient, u.patient_id)
        assert p is not None
        assert p.public_id is not None
        # Verify AES-256-GCM ciphertext columns are populated
        assert p.first_name_enc is not None
        assert p.last_name_enc is not None


def test_patient_role_blocked_from_staff_endpoints(client, patient_token):
    """A user with PATIENT role must be forbidden from accessing staff-only endpoints."""
    headers = {'Authorization': f'Bearer {patient_token}'}

    # 1. Staff dashboard stats -> 403 Forbidden
    res_dash = client.get('/api/v1/dashboard/stats', headers=headers)
    assert res_dash.status_code == 403, f"Expected 403 but got {res_dash.status_code}: {res_dash.get_json()}"

    # 2. Patients list -> 403 Forbidden
    res_patients = client.get('/api/v1/patients', headers=headers)
    assert res_patients.status_code == 403

    # 3. Patient search -> 403 Forbidden
    res_search = client.post('/api/v1/search', headers=headers, json={'query': 'Alice'})
    assert res_search.status_code == 403

    # 4. Audit logs -> 403 Forbidden
    res_audit = client.get('/api/v1/audit/logs', headers=headers)
    assert res_audit.status_code == 403


def test_all_five_active_roles_login_successfully(client, app, admin_user, doctor_user, nurse_user, receptionist_user, patient_user):
    """Verify ADMIN, DOCTOR, NURSE, RECEPTIONIST, and PATIENT can all login."""
    # Ensure all test users are unlocked and active
    with app.app_context():
        for u_obj in [admin_user, doctor_user, nurse_user, receptionist_user, patient_user]:
            u = db.session.get(User, u_obj.id)
            u.failed_login_count = 0
            u.locked_until = None
            u.is_active = True
        db.session.commit()

    credentials = [
        ('testadmin@sphinx.com', 'AdminPass123!', Role.ADMIN),
        ('testdoctor@sphinx.com', 'DoctorPass123!', Role.DOCTOR),
        ('testnurse@sphinx.com', 'NewNursePass123!', Role.NURSE),
        ('testreceptionist@sphinx.com', 'RecepPass123!', Role.RECEPTIONIST),
        ('testpatient@sphinx.com', 'PatientPass123!', Role.PATIENT),
    ]

    for email, password, expected_role in credentials:
        res = client.post('/api/v1/auth/login', json={
            'email': email,
            'password': password
        })
        assert res.status_code == 200, f"Failed for {expected_role}: {res.get_json()}"
        data = res.get_json()
        assert data['status'] == 'success'
        assert data['data']['user']['role'] == expected_role
        assert 'access_token' in data['data']


def test_public_registration_ignores_all_client_role_tampering(client, app):
    """
    Ensure public registration strictly creates PATIENT accounts regardless of submitted
    role, role_name, role_id, is_admin, or other elevation parameters.
    """
    payload = {
        'email': 'tamper.tester@test.com',
        'password': 'PatientSecure123!',
        'first_name': 'Tamper',
        'last_name': 'Tester',
        'dob': '1990-01-01',
        'role': 'ADMIN',
        'role_name': 'ADMIN',
        'role_id': 1,
        'is_admin': True,
        'is_active': True
    }
    res = client.post('/api/v1/auth/register-patient', json=payload)
    assert res.status_code == 201
    res_data = res.get_json()
    assert res_data['status'] == 'success'
    assert res_data['data']['role'] == Role.PATIENT
    assert res_data['data']['user']['role'] == Role.PATIENT

    with app.app_context():
        u = User.query.filter_by(email='tamper.tester@test.com').first()
        assert u is not None
        assert u.role.name == Role.PATIENT
        assert u.role_id != 1 or db.session.get(Role, u.role_id).name == Role.PATIENT


def test_login_and_failed_login_audit_logging(client, app):
    """
    Verify:
    - Successful login records a single LOGIN audit event with user_id, role, timestamp, IP, and no secrets.
    - Failed login for known user records LOGIN_FAILED without password/token.
    - Unknown email login records LOGIN_FAILED with user_id=None and generic error message.
    """
    from app.models.audit_log import AuditLog

    email = 'login_audit_doc@sphinx.test'
    secret_pw = 'AuditLoginPass123!'
    wrong_pw = 'WrongSecretPass999!'

    with app.app_context():
        doc_role = Role.query.filter_by(name=Role.DOCTOR).first()
        u = User.query.filter_by(email=email).first()
        if not u:
            u = User(email=email, first_name='Login', last_name='Audit', role_id=doc_role.id, is_active=True)
            db.session.add(u)
        u.set_password(secret_pw)
        u.failed_login_count = 0
        u.locked_until = None
        db.session.commit()
        uid = u.id

    # 1. Unknown email attempt -> generic 401 + LOGIN_FAILED with user_id=None
    unknown_res = client.post('/api/v1/auth/login', json={
        'email': 'definitely_unknown_email@sphinx.test',
        'password': wrong_pw
    })
    assert unknown_res.status_code == 401
    assert unknown_res.get_json()['message'] == 'Invalid email or password.'

    # 2. Known user wrong password -> generic 401 + LOGIN_FAILED associated with uid
    fail_res = client.post('/api/v1/auth/login', json={'email': email, 'password': wrong_pw})
    assert fail_res.status_code == 401
    assert fail_res.get_json()['message'] == 'Invalid email or password.'

    # 3. Successful login -> 200 + LOGIN associated with uid
    ok_res = client.post('/api/v1/auth/login', json={'email': email, 'password': secret_pw})
    assert ok_res.status_code == 200

    with app.app_context():
        ok_logs = AuditLog.query.filter_by(user_id=uid, action='LOGIN').all()
        assert len(ok_logs) >= 1
        latest_ok = ok_logs[-1]
        assert latest_ok.user_role == Role.DOCTOR
        assert latest_ok.timestamp is not None
        assert secret_pw not in (latest_ok.details or '')
        assert 'eyJ' not in (latest_ok.details or '')

        fail_logs = AuditLog.query.filter_by(user_id=uid, action='LOGIN_FAILED').all()
        assert len(fail_logs) >= 1
        assert wrong_pw not in (fail_logs[-1].details or '')

        unk_logs = AuditLog.query.filter_by(user_id=None, action='LOGIN_FAILED').all()
        assert len(unk_logs) >= 1
        assert 'definitely_unknown_email' not in (unk_logs[-1].details or '')
        assert wrong_pw not in (unk_logs[-1].details or '')

