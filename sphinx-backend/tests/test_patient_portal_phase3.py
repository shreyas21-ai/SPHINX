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
from app.models.audit_log import AuditLog
from app.crypto.aes_cipher import AESCipher
from flask_jwt_extended import create_access_token


@pytest.fixture(scope='module')
def phase3_setup(app, doctor_user):
    """Sets up two patients with real events to verify notification ownership isolation."""
    with app.app_context():
        role_patient = Role.query.filter_by(name=Role.PATIENT).first()

        # Patient Charlie
        pat_c = Patient(
            first_name_enc=AESCipher.encrypt('Charlie'),
            last_name_enc=AESCipher.encrypt('Cole'),
            dob_enc=AESCipher.encrypt('1992-03-10'),
            gender_enc=AESCipher.encrypt('Male'),
            phone_enc=AESCipher.encrypt('555-0303'),
            email_enc=AESCipher.encrypt('charlie.cole@test.com'),
            address_enc=AESCipher.encrypt('300 Cole Ave')
        )
        db.session.add(pat_c)
        db.session.flush()

        user_c = User(
            email='charlie.cole@test.com',
            first_name='Charlie',
            last_name='Cole',
            role_id=role_patient.id,
            patient_id=pat_c.id,
            is_active=True
        )
        user_c.set_password('CharliePass123!')
        db.session.add(user_c)

        # Patient Dana
        pat_d = Patient(
            first_name_enc=AESCipher.encrypt('Dana'),
            last_name_enc=AESCipher.encrypt('Davis'),
            dob_enc=AESCipher.encrypt('1988-11-25'),
            gender_enc=AESCipher.encrypt('Female'),
            phone_enc=AESCipher.encrypt('555-0404'),
            email_enc=AESCipher.encrypt('dana.davis@test.com'),
            address_enc=AESCipher.encrypt('400 Davis Blvd')
        )
        db.session.add(pat_d)
        db.session.flush()

        user_d = User(
            email='dana.davis@test.com',
            first_name='Dana',
            last_name='Davis',
            role_id=role_patient.id,
            patient_id=pat_d.id,
            is_active=True
        )
        user_d.set_password('DanaPass123!')
        db.session.add(user_d)

        # Appointment for Charlie
        apt_c = Appointment(
            patient_id=pat_c.id,
            doctor_id=doctor_user.id,
            appointment_date=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=5),
            status=Appointment.STATUS_SCHEDULED,
            reason='Cardiology general evaluation'
        )
        db.session.add(apt_c)

        # Medical record for Charlie
        rec_c = MedicalRecord(
            patient_id=pat_c.id,
            doctor_id=doctor_user.id,
            disease_enc=AESCipher.encrypt('Sinus Bradycardia'),
            diagnosis_enc=AESCipher.encrypt('Asymptomatic Sinus Bradycardia'),
            prescription_enc=AESCipher.encrypt('No medication required')
        )
        db.session.add(rec_c)

        # Audit log disclosure for Charlie
        audit_c = AuditLog(
            user_id=doctor_user.id,
            user_role='DOCTOR',
            action='VIEW_MEDICAL_RECORD',
            patient_id=pat_c.id,
            purpose='TREATMENT',
            ip_address='127.0.0.1'
        )
        db.session.add(audit_c)

        # Appointment and Medical Record for Dana (Patient D)
        apt_d = Appointment(
            patient_id=pat_d.id,
            doctor_id=doctor_user.id,
            appointment_date=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=2),
            status=Appointment.STATUS_SCHEDULED,
            reason='Dermatology mole check'
        )
        db.session.add(apt_d)

        rec_d = MedicalRecord(
            patient_id=pat_d.id,
            doctor_id=doctor_user.id,
            disease_enc=AESCipher.encrypt('Eczema'),
            diagnosis_enc=AESCipher.encrypt('Atopic Dermatitis')
        )
        db.session.add(rec_d)

        db.session.commit()

        user_c_id = user_c.id
        user_d_id = user_d.id
        apt_c_pub = apt_c.public_id
        rec_c_pub = rec_c.public_id
        apt_d_pub = apt_d.public_id
        rec_d_pub = rec_d.public_id

    return {
        'user_c_id': user_c_id,
        'user_d_id': user_d_id,
        'apt_c_pub': apt_c_pub,
        'rec_c_pub': rec_c_pub,
        'apt_d_pub': apt_d_pub,
        'rec_d_pub': rec_d_pub,
    }


def test_patient_receives_only_own_notifications(client, app, phase3_setup):
    """Verifies Charlie receives notifications derived exclusively from Charlie's events."""
    with app.app_context():
        token_c = create_access_token(identity=str(phase3_setup['user_c_id']))

    headers = {'Authorization': f'Bearer {token_c}'}
    res = client.get('/api/v1/auth/my-notifications', headers=headers)
    assert res.status_code == 200

    data = res.get_json()
    assert data['status'] == 'success'
    notifications = data['data']
    assert len(notifications) >= 2

    # Check Charlie's appointment notification
    charlie_apt_notif = next((n for n in notifications if phase3_setup['apt_c_pub'] in n['id']), None)
    assert charlie_apt_notif is not None
    assert charlie_apt_notif['category'] == 'APPOINTMENT'

    # Check Charlie's medical record notification
    charlie_rec_notif = next((n for n in notifications if phase3_setup['rec_c_pub'] in n['id']), None)
    assert charlie_rec_notif is not None
    assert 'Sinus Bradycardia' in charlie_rec_notif['message']

    # Verify raw internal audit / HIPAA disclosure noise is NOT exposed
    audit_notif = next((n for n in notifications if n['category'] == 'PRIVACY_AUDIT'), None)
    assert audit_notif is None

    # CRITICAL: Verify Dana's events are NOT present
    dana_apt_notif = next((n for n in notifications if phase3_setup['apt_d_pub'] in n['id']), None)
    assert dana_apt_notif is None
    dana_rec_notif = next((n for n in notifications if phase3_setup['rec_d_pub'] in n['id']), None)
    assert dana_rec_notif is None


def test_unauthenticated_notifications_access_rejected(client):
    """Verifies calling /my-notifications without token is rejected with 401."""
    res = client.get('/api/v1/auth/my-notifications')
    assert res.status_code == 401
