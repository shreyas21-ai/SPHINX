"""
End-to-End Workflow Verification 1:
Patient Registration -> Receptionist Assignment -> Appointment Booking -> Doctor Dashboard.
Runs against sphinx_test without modifying dev/prod data.
"""
from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.models.appointment import Appointment


def test_e2e_patient_registration_assignment_booking_and_doctor_dashboard(client, app):
    with app.app_context():
        roles = {r.name: r.id for r in Role.query.all()}

        def _ensure_staff(email, fname, lname, role_name, pw):
            u = User.query.filter_by(email=email).first()
            if not u:
                u = User(email=email, first_name=fname, last_name=lname, role_id=roles[role_name], is_active=True)
                db.session.add(u)
            u.set_password(pw)
            u.failed_login_count = 0
            u.locked_until = None
            db.session.commit()
            return u

        rec = _ensure_staff('e2e_rec@sphinx.test', 'E2E', 'Receptionist', Role.RECEPTIONIST, 'E2ePass123!')
        doc_a = _ensure_staff('e2e_doc_a@sphinx.test', 'Aarav', 'Sharma', Role.DOCTOR, 'E2ePass123!')
        doc_b = _ensure_staff('e2e_doc_b@sphinx.test', 'Meera', 'Nair', Role.DOCTOR, 'E2ePass123!')
        admin = _ensure_staff('e2e_admin@sphinx.test', 'E2E', 'Admin', Role.ADMIN, 'E2ePass123!')

        doc_a_id = doc_a.id
        doc_a_pub = doc_a.public_id

    # Step 2: Patient Registration + Duplicate Handling
    pat_email = 'e2e.patient.workflow1@sphinx.test'
    reg_payload = {
        'first_name': 'Kavya',
        'last_name': 'Kulkarni',
        'email': pat_email,
        'password': 'PatientPass123!',
        'dob': '1994-06-15',
        'gender': 'Female',
        'phone': '9845011223',
        'address': '10 MG Road, Bengaluru',
    }
    reg_res = client.post('/api/v1/auth/register-patient', json=reg_payload)
    assert reg_res.status_code == 201
    reg_data = reg_res.get_json()['data']
    assert reg_data['role'] == Role.PATIENT

    # Duplicate registration must be rejected safely (400)
    dup_res = client.post('/api/v1/auth/register-patient', json=reg_payload)
    assert dup_res.status_code == 400

    with app.app_context():
        pat_user = User.query.filter_by(email=pat_email).first()
        assert pat_user is not None
        assert pat_user.role.name == Role.PATIENT
        assert pat_user.patient_id is not None
        pat_row = db.session.get(Patient, pat_user.patient_id)
        assert pat_row is not None
        pat_id = pat_row.id
        pat_pub = pat_row.public_id

    # Patient logs in and verifies persisted profile on /auth/me
    pat_login = client.post('/api/v1/auth/login', json={'email': pat_email, 'password': 'PatientPass123!'})
    assert pat_login.status_code == 200
    pat_token = pat_login.get_json()['data']['access_token']
    me_res = client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {pat_token}'})
    assert me_res.status_code == 200
    assert me_res.get_json()['data']['patient_profile']['public_id'] == pat_pub

    # Step 3: Receptionist logs in, finds patient, assigns Doctor A
    rec_login = client.post('/api/v1/auth/login', json={'email': 'e2e_rec@sphinx.test', 'password': 'E2ePass123!'})
    assert rec_login.status_code == 200
    rec_headers = {'Authorization': f"Bearer {rec_login.get_json()['data']['access_token']}"}

    list_res = client.get('/api/v1/patients', headers=rec_headers)
    assert list_res.status_code == 200
    assert any(p['public_id'] == pat_pub for p in list_res.get_json()['data'])

    assign_res = client.patch(
        f'/api/v1/patients/{pat_pub}/assign-doctor',
        json={'doctor_public_id': doc_a_pub},
        headers=rec_headers,
    )
    assert assign_res.status_code == 200
    assert assign_res.get_json()['data']['assigned_doctor_public_id'] == doc_a_pub

    with app.app_context():
        db.session.expire_all()
        pat_after = db.session.get(Patient, pat_id)
        assert pat_after.assigned_doctor_id == doc_a_id

    # Admin directory also reflects the assignment
    adm_login = client.post('/api/v1/auth/login', json={'email': 'e2e_admin@sphinx.test', 'password': 'E2ePass123!'})
    adm_pat = client.get(f'/api/v1/patients/{pat_pub}', headers={'Authorization': f"Bearer {adm_login.get_json()['data']['access_token']}"})
    assert adm_pat.status_code == 200
    assert adm_pat.get_json()['data']['assigned_doctor_public_id'] == doc_a_pub

    # Step 4: Receptionist books appointment for this patient with Doctor A
    apt_dt = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=3)).strftime('%Y-%m-%dT11:00:00')
    book_res = client.post('/api/v1/appointments', json={
        'patient_public_id': pat_pub,
        'doctor_public_id': doc_a_pub,
        'appointment_date': apt_dt,
        'reason': 'E2E initial consultation',
    }, headers=rec_headers)
    assert book_res.status_code == 201
    apt_pub = book_res.get_json()['data']['public_id']

    with app.app_context():
        apt_row = Appointment.query.filter_by(public_id=apt_pub).first()
        assert apt_row is not None
        assert apt_row.patient_id == pat_id
        assert apt_row.doctor_id == doc_a_id
        assert apt_row.status == Appointment.STATUS_SCHEDULED

    # Step 5 & 6: Doctor A sees appointment & patient; Doctor B is blocked; refresh persists
    doc_a_login = client.post('/api/v1/auth/login', json={'email': 'e2e_doc_a@sphinx.test', 'password': 'E2ePass123!'})
    doc_a_headers = {'Authorization': f"Bearer {doc_a_login.get_json()['data']['access_token']}"}

    doc_a_apts = client.get('/api/v1/appointments', headers=doc_a_headers)
    assert doc_a_apts.status_code == 200
    matched = [a for a in doc_a_apts.get_json()['data'] if a['public_id'] == apt_pub]
    assert len(matched) == 1
    assert matched[0]['patient_name'] == 'Kavya Kulkarni'
    assert matched[0]['status'] == 'SCHEDULED'

    doc_a_dash = client.get('/api/v1/dashboard/stats', headers=doc_a_headers)
    assert doc_a_dash.status_code == 200
    assert any(a['public_id'] == apt_pub for a in doc_a_dash.get_json()['data']['upcoming_appointments'])

    # Doctor B cannot see the appointment or unassigned patient
    doc_b_login = client.post('/api/v1/auth/login', json={'email': 'e2e_doc_b@sphinx.test', 'password': 'E2ePass123!'})
    doc_b_headers = {'Authorization': f"Bearer {doc_b_login.get_json()['data']['access_token']}"}
    doc_b_apts = client.get('/api/v1/appointments', headers=doc_b_headers)
    assert doc_b_apts.status_code == 200
    assert not any(a['public_id'] == apt_pub for a in doc_b_apts.get_json()['data'])
    assert client.get(f'/api/v1/appointments/{apt_pub}', headers=doc_b_headers).status_code == 403
    assert client.get(f'/api/v1/patients/{pat_pub}', headers=doc_b_headers).status_code == 403

    # Simulated page refresh for Doctor A still returns the persisted appointment
    refresh_res = client.get('/api/v1/appointments', headers=doc_a_headers)
    assert refresh_res.status_code == 200
    assert any(a['public_id'] == apt_pub for a in refresh_res.get_json()['data'])
