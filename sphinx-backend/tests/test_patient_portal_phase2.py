import os
import json
import pytest
from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.models.medical_record import MedicalRecord
from app.models.appointment import Appointment
from app.crypto.aes_cipher import AESCipher
from flask_jwt_extended import create_access_token


@pytest.fixture(scope='module')
def phase2_setup(app, doctor_user):
    """Sets up two distinct patients and records for testing ownership and authorization."""
    with app.app_context():
        role_patient = Role.query.filter_by(name=Role.PATIENT).first()

        # Patient Alpha
        pat_a = Patient(
            first_name_enc=AESCipher.encrypt('Alice'),
            last_name_enc=AESCipher.encrypt('Alpha'),
            dob_enc=AESCipher.encrypt('1990-05-15'),
            gender_enc=AESCipher.encrypt('Female'),
            phone_enc=AESCipher.encrypt('555-0101'),
            email_enc=AESCipher.encrypt('alice.alpha@test.com'),
            address_enc=AESCipher.encrypt('100 Alpha Way'),
            blood_group_enc=AESCipher.encrypt('O+'),
            insurance_provider_enc=AESCipher.encrypt('BlueCross'),
            policy_number_enc=AESCipher.encrypt('BC-1001')
        )
        db.session.add(pat_a)
        db.session.flush()

        user_a = User(
            email='alice.alpha@test.com',
            first_name='Alice',
            last_name='Alpha',
            role_id=role_patient.id,
            patient_id=pat_a.id,
            is_active=True
        )
        user_a.set_password('AlicePass123!')
        db.session.add(user_a)

        # Patient Beta
        pat_b = Patient(
            first_name_enc=AESCipher.encrypt('Bob'),
            last_name_enc=AESCipher.encrypt('Beta'),
            dob_enc=AESCipher.encrypt('1985-08-20'),
            gender_enc=AESCipher.encrypt('Male'),
            phone_enc=AESCipher.encrypt('555-0202'),
            email_enc=AESCipher.encrypt('bob.beta@test.com'),
            address_enc=AESCipher.encrypt('200 Beta St'),
            blood_group_enc=AESCipher.encrypt('A-'),
            insurance_provider_enc=AESCipher.encrypt('Aetna'),
            policy_number_enc=AESCipher.encrypt('AET-2002')
        )
        db.session.add(pat_b)
        db.session.flush()

        user_b = User(
            email='bob.beta@test.com',
            first_name='Bob',
            last_name='Beta',
            role_id=role_patient.id,
            patient_id=pat_b.id,
            is_active=True
        )
        user_b.set_password('BobPass123!')
        db.session.add(user_b)

        # Medical record for Alice (Patient Alpha)
        rec_a = MedicalRecord(
            patient_id=pat_a.id,
            doctor_id=doctor_user.id,
            disease_enc=AESCipher.encrypt('Hypertension'),
            diagnosis_enc=AESCipher.encrypt('Stage 1 Essential Hypertension'),
            prescription_enc=AESCipher.encrypt('Lisinopril 10mg daily'),
            lab_reports_enc=AESCipher.encrypt('Lipid Panel normal, BP 138/88'),
            doctor_notes_enc=AESCipher.encrypt('Patient advised 30 min daily walking.'),
            treatment_plan_enc=AESCipher.encrypt('Dietary modification, recheck in 3 months.'),
            allergies_enc=AESCipher.encrypt('Penicillin'),
            vitals_enc=AESCipher.encrypt('BP: 138/88, HR: 72, Temp: 98.6F')
        )
        db.session.add(rec_a)

        # Medical record for Bob (Patient Beta)
        rec_b = MedicalRecord(
            patient_id=pat_b.id,
            doctor_id=doctor_user.id,
            disease_enc=AESCipher.encrypt('Type 2 Diabetes'),
            diagnosis_enc=AESCipher.encrypt('Uncontrolled T2D'),
            prescription_enc=AESCipher.encrypt('Metformin 500mg BID'),
            lab_reports_enc=AESCipher.encrypt('HbA1c 8.2%'),
            doctor_notes_enc=AESCipher.encrypt('Strict glycemic monitoring required.'),
            treatment_plan_enc=AESCipher.encrypt('Metformin titration and endocrine consult.'),
            allergies_enc=AESCipher.encrypt('Sulfa drugs'),
            vitals_enc=AESCipher.encrypt('BP: 124/80, HR: 78, Temp: 98.4F')
        )
        db.session.add(rec_b)

        # Appointment for Alice (Patient Alpha)
        apt_a = Appointment(
            patient_id=pat_a.id,
            doctor_id=doctor_user.id,
            appointment_date=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7),
            status=Appointment.STATUS_SCHEDULED,
            reason='Hypertension 3-month follow-up'
        )
        db.session.add(apt_a)

        # Appointment for Bob (Patient Beta)
        apt_b = Appointment(
            patient_id=pat_b.id,
            doctor_id=doctor_user.id,
            appointment_date=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=3),
            status=Appointment.STATUS_SCHEDULED,
            reason='Diabetic retinal exam consultation'
        )
        db.session.add(apt_b)

        db.session.commit()

        user_a_id = user_a.id
        user_b_id = user_b.id
        rec_a_pub = rec_a.public_id
        rec_b_pub = rec_b.public_id
        pat_b_pub = pat_b.public_id
        apt_a_pub = apt_a.public_id
        apt_b_pub = apt_b.public_id

    return {
        'user_a_id': user_a_id,
        'user_b_id': user_b_id,
        'rec_a_public_id': rec_a_pub,
        'rec_b_public_id': rec_b_pub,
        'pat_b_public_id': pat_b_pub,
        'apt_a_public_id': apt_a_pub,
        'apt_b_public_id': apt_b_pub,
    }


def test_patient_view_own_medical_records(client, app, phase2_setup):
    """Verifies patient can retrieve their own decrypted health records via /my-records."""
    with app.app_context():
        token_a = create_access_token(identity=str(phase2_setup['user_a_id']))

    headers = {'Authorization': f'Bearer {token_a}'}
    res = client.get('/api/v1/medical-records/my-records', headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data['status'] == 'success'
    assert data['total'] >= 1

    records = data['data']
    alice_record = next((r for r in records if r['public_id'] == phase2_setup['rec_a_public_id']), None)
    assert alice_record is not None
    assert alice_record['disease'] == 'Hypertension'
    assert alice_record['diagnosis'] == 'Stage 1 Essential Hypertension'
    assert alice_record['prescription'] == 'Lisinopril 10mg daily'
    assert alice_record['allergies'] == 'Penicillin'

    # Ensure patient B's record is NOT present in Alice's record list
    b_records = [r for r in records if r['public_id'] == phase2_setup['rec_b_public_id']]
    assert len(b_records) == 0


def test_patient_view_single_own_record_detail(client, app, phase2_setup):
    """Verifies patient can view detail of their own record."""
    with app.app_context():
        token_a = create_access_token(identity=str(phase2_setup['user_a_id']))

    headers = {'Authorization': f'Bearer {token_a}'}
    res = client.get(f"/api/v1/medical-records/my-records/{phase2_setup['rec_a_public_id']}", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data['status'] == 'success'
    assert data['data']['disease'] == 'Hypertension'


def test_patient_cannot_view_other_patient_medical_record(client, app, phase2_setup):
    """Verifies patient Alice cannot access patient Bob's records through any endpoint."""
    with app.app_context():
        token_a = create_access_token(identity=str(phase2_setup['user_a_id']))

    headers = {'Authorization': f'Bearer {token_a}'}

    # 1. Attempting /my-records/<bob_record_id> returns 404 (ownership check)
    res1 = client.get(f"/api/v1/medical-records/my-records/{phase2_setup['rec_b_public_id']}", headers=headers)
    assert res1.status_code == 404

    # 2. Attempting staff endpoint /medical-records/<bob_record_id> returns 403 Forbidden
    res2 = client.get(f"/api/v1/medical-records/{phase2_setup['rec_b_public_id']}", headers=headers)
    assert res2.status_code == 403

    # 3. Attempting staff patient history endpoint returns 403 Forbidden
    res3 = client.get(f"/api/v1/medical-records/patient/{phase2_setup['pat_b_public_id']}", headers=headers)
    assert res3.status_code == 403


def test_patient_view_own_appointments(client, app, phase2_setup):
    """Verifies patient can retrieve their own appointments."""
    with app.app_context():
        token_a = create_access_token(identity=str(phase2_setup['user_a_id']))

    headers = {'Authorization': f'Bearer {token_a}'}
    res = client.get('/api/v1/appointments/my-appointments', headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data['status'] == 'success'

    apts = data['data']
    alice_apt = next((a for a in apts if a['public_id'] == phase2_setup['apt_a_public_id']), None)
    assert alice_apt is not None
    assert alice_apt['status'] == 'SCHEDULED'
    assert alice_apt['reason'] == 'Hypertension 3-month follow-up'

    # Bob's appointment must not appear
    bob_apts = [a for a in apts if a['public_id'] == phase2_setup['apt_b_public_id']]
    assert len(bob_apts) == 0


def test_patient_cancel_own_scheduled_appointment(client, app, phase2_setup):
    """Verifies patient can cancel their own scheduled appointment."""
    with app.app_context():
        token_a = create_access_token(identity=str(phase2_setup['user_a_id']))

    headers = {'Authorization': f'Bearer {token_a}'}
    res = client.patch(f"/api/v1/appointments/my-appointments/{phase2_setup['apt_a_public_id']}/cancel", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data['status'] == 'success'
    assert data['data']['status'] == 'CANCELLED'

    # Cancelling again should return 400
    res_repeat = client.patch(f"/api/v1/appointments/my-appointments/{phase2_setup['apt_a_public_id']}/cancel", headers=headers)
    assert res_repeat.status_code == 400


def test_patient_cannot_cancel_or_access_other_patient_appointment(client, app, phase2_setup):
    """Verifies patient cannot cancel or access another patient's appointment."""
    with app.app_context():
        token_a = create_access_token(identity=str(phase2_setup['user_a_id']))

    headers = {'Authorization': f'Bearer {token_a}'}

    # Attempting to cancel Bob's appointment returns 404
    res_cancel = client.patch(f"/api/v1/appointments/my-appointments/{phase2_setup['apt_b_public_id']}/cancel", headers=headers)
    assert res_cancel.status_code == 404

    # Attempting to access staff appointment list returns 403 Forbidden
    res_staff = client.get('/api/v1/appointments', headers=headers)
    assert res_staff.status_code == 403
