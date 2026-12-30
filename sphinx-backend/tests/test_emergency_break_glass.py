from datetime import timedelta
from app.extensions import db
from app.models.patient import Patient
from app.models.medical_record import MedicalRecord
from app.models.audit_log import AuditLog
from app.models.emergency_access import EmergencyAccessGrant
from app.crypto.aes_cipher import AESCipher
from app.crypto.hmac_indexer import HMACSearchIndexer
from app.repositories.search_repository import SearchRepository
from app.utils.timezone import utcnow_naive


def _create_patient_with_record(assigned_doctor_id=None, record_doctor_id=None, first_name="Aarav", disease="Anaphylaxis"):
    patient = Patient(
        first_name_enc=AESCipher.encrypt(first_name),
        last_name_enc=AESCipher.encrypt("Sharma"),
        dob_enc=AESCipher.encrypt("1990-05-12"),
        gender_enc=AESCipher.encrypt("Male"),
        phone_enc=AESCipher.encrypt("9876543210"),
        email_enc=AESCipher.encrypt(f"{first_name.lower()}@example.com"),
        address_enc=AESCipher.encrypt("12 MG Road, Bengaluru"),
        insurance_provider_enc=AESCipher.encrypt("Star Health"),
        policy_number_enc=AESCipher.encrypt("POL-998877"),
        blood_group_enc=AESCipher.encrypt("O+"),
        assigned_doctor_id=assigned_doctor_id,
    )
    db.session.add(patient)
    db.session.flush()

    record = MedicalRecord(
        patient_id=patient.id,
        doctor_id=record_doctor_id or assigned_doctor_id,
        disease_enc=AESCipher.encrypt(disease),
        diagnosis_enc=AESCipher.encrypt("Severe acute allergic reaction"),
        medical_history_enc=AESCipher.encrypt("Prior peanut allergy"),
        prescription_enc=AESCipher.encrypt("Epinephrine 0.3mg IM"),
        lab_reports_enc=AESCipher.encrypt("IgE elevated"),
        doctor_notes_enc=AESCipher.encrypt("Monitor airway closely"),
        insurance_details_enc=AESCipher.encrypt("Claimable under Emergency Rider"),
        treatment_plan_enc=AESCipher.encrypt("Immediate epinephrine + observation"),
        allergies_enc=AESCipher.encrypt("Peanuts"),
        vitals_enc=AESCipher.encrypt("BP 90/60, HR 118"),
    )
    db.session.add(record)
    db.session.commit()

    tokens = []
    for t, tt in HMACSearchIndexer.generate_all_index_entries('first_name', first_name):
        tokens.append(('first_name', t, tt, patient.id, None))
    for t, tt in HMACSearchIndexer.generate_all_index_entries('disease', disease):
        tokens.append(('disease', t, tt, patient.id, record.id))
    SearchRepository.add_tokens(tokens)

    return patient, record


def test_normal_access_works_without_purpose_selection(
    client, admin_token, doctor_token, nurse_token, receptionist_token, insurance_officer_token, doctor_user
):
    """Normal workflows work via RBAC and patient authorization without X-Access-Purpose headers."""
    p_assigned, _ = _create_patient_with_record(assigned_doctor_id=doctor_user.id, first_name="Kiran")

    # Doctor lists and views assigned patient + searches without purpose header
    res = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {doctor_token}'})
    assert res.status_code == 200

    res = client.get(f'/api/v1/patients/{p_assigned.public_id}', headers={'Authorization': f'Bearer {doctor_token}'})
    assert res.status_code == 200

    res = client.get(f'/api/v1/medical-records/patient/{p_assigned.public_id}', headers={'Authorization': f'Bearer {doctor_token}'})
    assert res.status_code == 200

    res = client.post('/api/v1/search', json={'query': 'Anaphylaxis'}, headers={'Authorization': f'Bearer {doctor_token}'})
    assert res.status_code == 200
    assert res.get_json()['data']['total_matching_medical_records'] >= 1

    # Nurse, Receptionist, Admin, Insurance Officer work without purpose header
    assert client.get('/api/v1/patients', headers={'Authorization': f'Bearer {nurse_token}'}).status_code == 200
    assert client.get('/api/v1/patients', headers={'Authorization': f'Bearer {receptionist_token}'}).status_code == 200
    assert client.get('/api/v1/patients', headers={'Authorization': f'Bearer {admin_token}'}).status_code == 200
    assert client.get(f'/api/v1/billing/patient/{p_assigned.public_id}', headers={'Authorization': f'Bearer {receptionist_token}'}).status_code == 200


def test_header_spoofing_cannot_bypass_patient_authorization(client, doctor_token, admin_user):
    """Sending X-Access-Purpose: EMERGENCY header without an active Break-Glass grant is rejected."""
    p_unassigned, _ = _create_patient_with_record(assigned_doctor_id=None, record_doctor_id=admin_user.id, first_name="Meera")

    res = client.get(
        f'/api/v1/patients/{p_unassigned.public_id}',
        headers={'Authorization': f'Bearer {doctor_token}', 'X-Access-Purpose': 'EMERGENCY'}
    )
    assert res.status_code == 403

    res = client.get(
        f'/api/v1/medical-records/patient/{p_unassigned.public_id}',
        headers={'Authorization': f'Bearer {doctor_token}', 'X-Access-Purpose': 'EMERGENCY'}
    )
    assert res.status_code == 403


def test_emergency_break_glass_eligibility_restrictions(
    client, admin_user, admin_token, receptionist_token, insurance_officer_token, patient_token, doctor_token, nurse_token
):
    """Only DOCTOR and NURSE can activate Emergency Break-Glass Access."""
    p, _ = _create_patient_with_record(assigned_doctor_id=None, record_doctor_id=admin_user.id, first_name="Rohan")

    for tok in (admin_token, receptionist_token, insurance_officer_token, patient_token):
        res = client.post(
            '/api/v1/emergency-access/activate',
            json={'patient_public_id': p.public_id},
            headers={'Authorization': f'Bearer {tok}'}
        )
        assert res.status_code == 403

    # Doctor and Nurse are eligible and require NO justification/reason/comment
    res_doc = client.post(
        '/api/v1/emergency-access/activate',
        json={'patient_public_id': p.public_id},
        headers={'Authorization': f'Bearer {doctor_token}'}
    )
    assert res_doc.status_code == 201
    assert res_doc.get_json()['data']['active'] is True

    res_nurse = client.post(
        '/api/v1/emergency-access/activate',
        json={'patient_public_id': p.public_id},
        headers={'Authorization': f'Bearer {nurse_token}'}
    )
    assert res_nurse.status_code == 201
    assert res_nurse.get_json()['data']['active'] is True


def test_emergency_break_glass_scoped_clinical_access_and_audit(client, doctor_token, admin_token, doctor_user, admin_user):
    """
    Emergency Break-Glass grants immediate clinical access ONLY to the target patient,
    redacts unrelated billing/insurance info, logs immutably, and triggers a HIGH admin alert.
    """
    p_target, _ = _create_patient_with_record(assigned_doctor_id=None, record_doctor_id=admin_user.id, first_name="TargetEmg", disease="Cardiac Arrest")
    p_other, _ = _create_patient_with_record(assigned_doctor_id=None, record_doctor_id=admin_user.id, first_name="OtherPatient", disease="Migraine")

    # Activate break-glass for p_target (no justification form)
    act_res = client.post(
        '/api/v1/emergency-access/activate',
        json={'patient_public_id': p_target.public_id},
        headers={'Authorization': f'Bearer {doctor_token}'}
    )
    assert act_res.status_code == 201

    # Can access p_target demographics & records, with billing/insurance redacted
    pat_res = client.get(f'/api/v1/patients/{p_target.public_id}', headers={'Authorization': f'Bearer {doctor_token}'})
    assert pat_res.status_code == 200
    pat_data = pat_res.get_json()['data']
    assert pat_data['first_name'] == 'TargetEmg'
    assert pat_data['blood_group'] == 'O+'
    assert pat_data['insurance_provider'] == '[REDACTED_EMERGENCY_SCOPE]'
    assert pat_data['policy_number'] == '[REDACTED_EMERGENCY_SCOPE]'
    assert pat_data['emergency_access']['active'] is True

    rec_res = client.get(f'/api/v1/medical-records/patient/{p_target.public_id}', headers={'Authorization': f'Bearer {doctor_token}'})
    assert rec_res.status_code == 200
    rec_data = rec_res.get_json()['data'][0]
    assert rec_data['disease'] == 'Cardiac Arrest'
    assert rec_data['allergies'] == 'Peanuts'
    assert rec_data['insurance_details'] == '[REDACTED_EMERGENCY_SCOPE]'

    # Still blocked from accessing unrelated unassigned patient p_other
    other_res = client.get(f'/api/v1/patients/{p_other.public_id}', headers={'Authorization': f'Bearer {doctor_token}'})
    assert other_res.status_code == 403

    # Verify immutable AuditLog entry recorded
    audit_entry = AuditLog.query.filter_by(
        user_id=doctor_user.id,
        patient_id=p_target.id,
        action='EMERGENCY_BREAK_GLASS_ACTIVATED'
    ).first()
    assert audit_entry is not None
    assert audit_entry.purpose == 'EMERGENCY'
    assert audit_entry.user_role == 'DOCTOR'
    assert 'status=ACTIVE' in (audit_entry.details or '')

    # Verify Admin receives HIGH-priority security alert
    alerts_res = client.get('/api/v1/dashboard/alerts', headers={'Authorization': f'Bearer {admin_token}'})
    assert alerts_res.status_code == 200
    alerts = alerts_res.get_json()['data']['alerts']
    emg_alerts = [a for a in alerts if a.get('alert_type') == 'EMERGENCY_BREAK_GLASS']
    assert len(emg_alerts) >= 1
    target_alerts = [a for a in emg_alerts if a.get('patient_public_id') == p_target.public_id]
    assert len(target_alerts) >= 1
    assert target_alerts[0]['severity'] == 'HIGH'


def test_emergency_break_glass_automatic_expiry(client, doctor_token, doctor_user, admin_user):
    """Expired Emergency Break-Glass grants are automatically rejected by the backend."""
    p_exp, _ = _create_patient_with_record(assigned_doctor_id=None, record_doctor_id=admin_user.id, first_name="ExpiredPat")

    act_res = client.post(
        '/api/v1/emergency-access/activate',
        json={'patient_public_id': p_exp.public_id},
        headers={'Authorization': f'Bearer {doctor_token}'}
    )
    assert act_res.status_code == 201
    grant_pub_id = act_res.get_json()['data']['public_id']

    # Force expiry in DB
    grant = EmergencyAccessGrant.query.filter_by(public_id=grant_pub_id).first()
    grant.expires_at = utcnow_naive() - timedelta(minutes=1)
    db.session.commit()

    # Backend must automatically deny access and mark grant EXPIRED
    pat_res = client.get(f'/api/v1/patients/{p_exp.public_id}', headers={'Authorization': f'Bearer {doctor_token}'})
    assert pat_res.status_code == 403

    rec_res = client.get(f'/api/v1/medical-records/patient/{p_exp.public_id}', headers={'Authorization': f'Bearer {doctor_token}'})
    assert rec_res.status_code == 403

    db.session.refresh(grant)
    assert grant.status == 'EXPIRED'
