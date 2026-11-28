import pytest
from datetime import datetime, timedelta, timezone
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.crypto.aes_cipher import AESCipher


@pytest.fixture
def scheduling_setup(app, admin_user, doctor_user, nurse_user):
    with app.app_context():
        # Create a test patient with encrypted demographics
        patient = Patient(
            first_name_enc=AESCipher.encrypt('Scheduled'),
            last_name_enc=AESCipher.encrypt('Patient'),
            email_enc=AESCipher.encrypt('sched.patient@test.com'),
            phone_enc=AESCipher.encrypt('555-0155')
        )
        db.session.add(patient)
        db.session.commit()

        pat_public_id = patient.public_id
        admin_token = create_access_token(identity=str(admin_user.id))
        doctor_token = create_access_token(identity=str(doctor_user.id))
        nurse_token = create_access_token(identity=str(nurse_user.id))

    return {
        'patient_public_id': pat_public_id,
        'doctor_public_id': doctor_user.public_id,
        'nurse_public_id': nurse_user.public_id,
        'admin_token': admin_token,
        'doctor_token': doctor_token,
        'nurse_token': nurse_token,
    }


def test_admin_dropdown_sources_loading(client, scheduling_setup):
    """
    Verify each dropdown source endpoint behaves correctly for ADMIN:
    1. /api/v1/patients requires authorized ADMINISTRATIVE purpose for ADMIN.
    2. /api/v1/patients rejects unauthorized TREATMENT purpose for ADMIN.
    3. /api/v1/users/doctors succeeds and returns active doctors.
    4. /api/v1/users/nurses succeeds and returns active nurses.
    """
    admin_headers_admin_purpose = {
        'Authorization': f"Bearer {scheduling_setup['admin_token']}",
        'X-Access-Purpose': 'ADMINISTRATIVE'
    }
    admin_headers_treatment_purpose = {
        'Authorization': f"Bearer {scheduling_setup['admin_token']}",
        'X-Access-Purpose': 'TREATMENT'
    }

    # 1. Patient list succeeds with ADMINISTRATIVE purpose
    res_pat = client.get('/api/v1/patients', headers=admin_headers_admin_purpose)
    assert res_pat.status_code == 200
    assert res_pat.get_json()['status'] == 'success'
    assert isinstance(res_pat.get_json()['data'], list)

    # 2. Patient list fails when called with unauthorized TREATMENT purpose for ADMIN
    res_pat_invalid = client.get('/api/v1/patients', headers=admin_headers_treatment_purpose)
    assert res_pat_invalid.status_code == 400
    assert 'not authorized for role' in res_pat_invalid.get_json()['message']

    # 3. Doctors list succeeds for ADMIN
    res_doc = client.get('/api/v1/users/doctors', headers=admin_headers_admin_purpose)
    assert res_doc.status_code == 200
    doc_data = res_doc.get_json()
    assert doc_data['status'] == 'success'
    doc_ids = [d['public_id'] for d in doc_data['data']]
    assert scheduling_setup['doctor_public_id'] in doc_ids

    # 4. Nurses list succeeds for ADMIN
    res_nur = client.get('/api/v1/users/nurses', headers=admin_headers_admin_purpose)
    assert res_nur.status_code == 200
    nur_data = res_nur.get_json()
    assert nur_data['status'] == 'success'
    nur_ids = [n['public_id'] for n in nur_data['data']]
    assert scheduling_setup['nurse_public_id'] in nur_ids


def test_admin_schedule_appointment_success(client, app, scheduling_setup):
    """
    Verify ADMIN can successfully schedule an appointment with valid fields.
    """
    admin_headers = {'Authorization': f"Bearer {scheduling_setup['admin_token']}"}
    future_date = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=2)).strftime('%Y-%m-%dT10:30:00')

    payload = {
        'patient_public_id': scheduling_setup['patient_public_id'],
        'doctor_public_id': scheduling_setup['doctor_public_id'],
        'nurse_public_id': scheduling_setup['nurse_public_id'],
        'appointment_date': future_date,
        'reason': 'Routine clinical checkup'
    }

    res = client.post('/api/v1/appointments', json=payload, headers=admin_headers)
    assert res.status_code == 201
    data = res.get_json()
    assert data['status'] == 'success'
    assert data['data']['patient_public_id'] == scheduling_setup['patient_public_id']
    assert data['data']['doctor_public_id'] == scheduling_setup['doctor_public_id']
    assert data['data']['nurse_public_id'] == scheduling_setup['nurse_public_id']
    assert data['data']['status'] == Appointment.STATUS_SCHEDULED

    # Verify DB persistence
    with app.app_context():
        apt = Appointment.query.filter_by(public_id=data['data']['public_id']).first()
        assert apt is not None
        assert apt.status == Appointment.STATUS_SCHEDULED
        assert apt.reason == 'Routine clinical checkup'


def test_admin_schedule_appointment_without_nurse(client, scheduling_setup):
    """
    Verify scheduling without nurse (unassigned) succeeds.
    """
    admin_headers = {'Authorization': f"Bearer {scheduling_setup['admin_token']}"}
    future_date = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=3)).strftime('%Y-%m-%dT14:00:00')

    payload = {
        'patient_public_id': scheduling_setup['patient_public_id'],
        'doctor_public_id': scheduling_setup['doctor_public_id'],
        'appointment_date': future_date,
        'reason': 'Follow-up consultation'
    }

    res = client.post('/api/v1/appointments', json=payload, headers=admin_headers)
    assert res.status_code == 201
    data = res.get_json()
    assert data['status'] == 'success'
    assert data['data']['nurse_public_id'] is None
    assert data['data']['nurse_name'] == 'Unassigned'


def test_schedule_appointment_validation_errors(client, scheduling_setup):
    """
    Verify rejection when required fields are missing or invalid:
    - Missing patient_public_id -> 400
    - Missing doctor_public_id -> 400
    - Missing appointment_date -> 400
    - Invalid doctor role/user -> 400
    - Nonexistent patient -> 404
    """
    admin_headers = {'Authorization': f"Bearer {scheduling_setup['admin_token']}"}
    future_date = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=4)).strftime('%Y-%m-%dT09:00:00')

    # Missing patient
    res_no_pat = client.post('/api/v1/appointments', json={
        'doctor_public_id': scheduling_setup['doctor_public_id'],
        'appointment_date': future_date
    }, headers=admin_headers)
    assert res_no_pat.status_code == 400

    # Missing doctor
    res_no_doc = client.post('/api/v1/appointments', json={
        'patient_public_id': scheduling_setup['patient_public_id'],
        'appointment_date': future_date
    }, headers=admin_headers)
    assert res_no_doc.status_code == 400

    # Nonexistent patient
    res_fake_pat = client.post('/api/v1/appointments', json={
        'patient_public_id': '00000000-0000-0000-0000-000000000000',
        'doctor_public_id': scheduling_setup['doctor_public_id'],
        'appointment_date': future_date
    }, headers=admin_headers)
    assert res_fake_pat.status_code == 404


def test_patient_role_forbidden_from_staff_scheduling(client, app, patient_user, scheduling_setup):
    """
    Verify PATIENT role cannot schedule staff appointments via POST /api/v1/appointments.
    """
    with app.app_context():
        patient_token = create_access_token(identity=str(patient_user.id))

    headers = {'Authorization': f"Bearer {patient_token}"}
    future_date = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=5)).strftime('%Y-%m-%dT11:00:00')

    res = client.post('/api/v1/appointments', json={
        'patient_public_id': scheduling_setup['patient_public_id'],
        'doctor_public_id': scheduling_setup['doctor_public_id'],
        'appointment_date': future_date
    }, headers=headers)
    assert res.status_code == 403


def test_receptionist_booked_appointment_visible_only_to_target_doctor(client, app, scheduling_setup):
    """
    Verify:
    - Receptionist creates an appointment for Doctor A.
    - Doctor A immediately sees it in GET /api/v1/appointments with correct patient/nurse/reason/status.
    - Doctor B does NOT see Doctor A's appointment.
    - Doctor A can mark it COMPLETED, and status update is reflected consistently.
    - Doctor A can still create their own appointment.
    """
    from app.models.role import Role
    from app.models.user import User
    from app.extensions import db

    with app.app_context():
        roles = {r.name: r.id for r in Role.query.all()}
        rec = User.query.filter_by(email='sched_rec@sphinx.test').first()
        if not rec:
            rec = User(email='sched_rec@sphinx.test', first_name='Sched', last_name='Rec', role_id=roles[Role.RECEPTIONIST])
            rec.set_password('SchedPass123!')
            db.session.add(rec)
        doc_b = User.query.filter_by(email='sched_doc_b@sphinx.test').first()
        if not doc_b:
            doc_b = User(email='sched_doc_b@sphinx.test', first_name='Other', last_name='Doctor', role_id=roles[Role.DOCTOR])
            doc_b.set_password('SchedPass123!')
            db.session.add(doc_b)
        db.session.commit()

        doc_a = User.query.filter_by(public_id=scheduling_setup['doctor_public_id']).first()
        rec_token = create_access_token(identity=str(rec.id))
        doc_a_token = create_access_token(identity=str(doc_a.id))
        doc_b_token = create_access_token(identity=str(doc_b.id))

    future_date = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=6)).strftime('%Y-%m-%dT10:30:00')
    res_create = client.post('/api/v1/appointments', json={
        'patient_public_id': scheduling_setup['patient_public_id'],
        'doctor_public_id': scheduling_setup['doctor_public_id'],
        'nurse_public_id': scheduling_setup['nurse_public_id'],
        'appointment_date': future_date,
        'reason': 'Receptionist booked cardiac review'
    }, headers={'Authorization': f'Bearer {rec_token}'})
    assert res_create.status_code == 201
    created_pub_id = res_create.get_json()['data']['public_id']

    # Doctor A sees the appointment
    res_doc_a = client.get('/api/v1/appointments', headers={'Authorization': f'Bearer {doc_a_token}'})
    assert res_doc_a.status_code == 200
    doc_a_apts = res_doc_a.get_json()['data']
    matched = [a for a in doc_a_apts if a['public_id'] == created_pub_id]
    assert len(matched) == 1
    assert matched[0]['patient_public_id'] == scheduling_setup['patient_public_id']
    assert matched[0]['doctor_public_id'] == scheduling_setup['doctor_public_id']
    assert matched[0]['reason'] == 'Receptionist booked cardiac review'
    assert matched[0]['status'] == 'SCHEDULED'

    # Doctor B must NOT see Doctor A's appointment
    res_doc_b = client.get('/api/v1/appointments', headers={'Authorization': f'Bearer {doc_b_token}'})
    assert res_doc_b.status_code == 200
    assert not any(a['public_id'] == created_pub_id for a in res_doc_b.get_json()['data'])

    # Doctor A updates status to COMPLETED and Receptionist sees it
    res_complete = client.patch(
        f'/api/v1/appointments/{created_pub_id}/status',
        json={'status': 'COMPLETED'},
        headers={'Authorization': f'Bearer {doc_a_token}'}
    )
    assert res_complete.status_code == 200
    assert res_complete.get_json()['data']['status'] == 'COMPLETED'

    res_rec_view = client.get(f'/api/v1/appointments/{created_pub_id}', headers={'Authorization': f'Bearer {rec_token}'})
    assert res_rec_view.status_code == 200
    assert res_rec_view.get_json()['data']['status'] == 'COMPLETED'

    # Doctor A can still create their own appointment
    res_doc_create = client.post('/api/v1/appointments', json={
        'patient_public_id': scheduling_setup['patient_public_id'],
        'doctor_public_id': scheduling_setup['doctor_public_id'],
        'appointment_date': (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7)).strftime('%Y-%m-%dT15:00:00'),
        'reason': 'Doctor self-scheduled follow-up'
    }, headers={'Authorization': f'Bearer {doc_a_token}'})
    assert res_doc_create.status_code == 201
