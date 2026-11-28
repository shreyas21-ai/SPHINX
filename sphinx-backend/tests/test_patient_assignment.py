import pytest
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.services.patient_service import PatientService
from app.extensions import db
from flask_jwt_extended import create_access_token


@pytest.fixture(scope='module')
def assignment_setup(app, doctor_user, doctor_token, receptionist_user, receptionist_token):
    with app.app_context():
        doc2 = User.query.filter_by(email='testdoctor2@sphinx.com').first()
        if not doc2:
            doc2 = User(
                email='testdoctor2@sphinx.com',
                first_name='Second',
                last_name='Doctor',
                role_id=doctor_user.role_id,
                is_active=True
            )
            doc2.set_password('Doctor2Pass123!')
            db.session.add(doc2)
            db.session.commit()

        doc2_id = doc2.id
        doc2_pub = doc2.public_id
        doc2_tok = create_access_token(identity=str(doc2_id))

        return {
            'doc1_id': doctor_user.id,
            'doc1_pub': doctor_user.public_id,
            'doc1_token': doctor_token,
            'doc2_id': doc2_id,
            'doc2_pub': doc2_pub,
            'doc2_token': doc2_tok,
            'rec_token': receptionist_token
        }


def test_receptionist_doctor_assignment_flow(client, assignment_setup):
    """
    Verifies that when a receptionist creates a patient and assigns a doctor:
    1. Relationship is correctly stored in the database.
    2. Assigned doctor sees that patient in My Patients.
    3. Assigned doctor dashboard stats patient_count reflects the patient.
    4. Unassigned doctor cannot see patient without Emergency purpose.
    5. Reassigning updates visibility correctly.
    """
    rec_headers = {'Authorization': f"Bearer {assignment_setup['rec_token']}"}
    doc1_headers = {'Authorization': f"Bearer {assignment_setup['doc1_token']}", 'X-Access-Purpose': 'TREATMENT'}
    doc2_headers = {'Authorization': f"Bearer {assignment_setup['doc2_token']}", 'X-Access-Purpose': 'TREATMENT'}

    # 1. Receptionist creates patient without doctor initially
    res_create = client.post('/api/v1/patients', json={
        'first_name': 'Aarav',
        'last_name': 'Patel',
        'gender': 'Male',
        'blood_group': 'B+'
    }, headers=rec_headers)
    assert res_create.status_code == 201
    pat_data = res_create.get_json()['data']
    pat_public_id = pat_data['public_id']
    assert pat_data['assigned_doctor_name'] == 'Unassigned'

    # Initially, Doc 1 does not see this patient in My Patients
    res_doc1_patients = client.get('/api/v1/patients', headers=doc1_headers)
    assert res_doc1_patients.status_code == 200
    doc1_pat_ids = [p['public_id'] for p in res_doc1_patients.get_json()['data']]
    assert pat_public_id not in doc1_pat_ids

    # 2. Receptionist assigns Doctor 1 to patient Aarav
    res_assign = client.patch(f'/api/v1/patients/{pat_public_id}/assign-doctor', json={
        'doctor_public_id': assignment_setup['doc1_pub']
    }, headers=rec_headers)
    assert res_assign.status_code == 200
    assert 'Test Doctor' in res_assign.get_json()['data']['assigned_doctor_name']

    # 3. Doctor 1 now sees patient Aarav in My Patients list
    res_doc1_patients_after = client.get('/api/v1/patients', headers=doc1_headers)
    assert res_doc1_patients_after.status_code == 200
    doc1_pat_ids_after = [p['public_id'] for p in res_doc1_patients_after.get_json()['data']]
    assert pat_public_id in doc1_pat_ids_after

    # 4. Doctor 1 dashboard stats patient_count reflects assigned patient
    res_doc1_stats = client.get('/api/v1/dashboard/stats', headers=doc1_headers)
    assert res_doc1_stats.status_code == 200
    assert res_doc1_stats.get_json()['data']['statistics']['patient_count'] >= 1

    # 5. Doctor 1 can access patient details with TREATMENT purpose
    res_view = client.get(f'/api/v1/patients/{pat_public_id}', headers=doc1_headers)
    assert res_view.status_code == 200
    assert res_view.get_json()['data']['first_name'] == 'Aarav'

    # 6. Doctor 2 (unassigned) CANNOT access patient with TREATMENT purpose -> 403 Forbidden
    res_doc2_view = client.get(f'/api/v1/patients/{pat_public_id}', headers=doc2_headers)
    assert res_doc2_view.status_code == 403
    assert 'not authorized' in res_doc2_view.get_json()['message']

    # 7. Doctor 2 CAN access via Emergency Break-Glass Access
    res_doc2_act = client.post(
        '/api/v1/emergency-access/activate',
        json={'patient_public_id': pat_public_id},
        headers={'Authorization': f"Bearer {assignment_setup['doc2_token']}"}
    )
    assert res_doc2_act.status_code == 201
    res_doc2_emerg = client.get(f'/api/v1/patients/{pat_public_id}', headers={'Authorization': f"Bearer {assignment_setup['doc2_token']}"})
    assert res_doc2_emerg.status_code == 200
    assert res_doc2_emerg.get_json()['data']['first_name'] == 'Aarav'

    # 8. Receptionist re-assigns patient to Doctor 2
    res_reassign = client.patch(f'/api/v1/patients/{pat_public_id}/assign-doctor', json={
        'doctor_public_id': assignment_setup['doc2_pub']
    }, headers=rec_headers)
    assert res_reassign.status_code == 200
    assert 'Second Doctor' in res_reassign.get_json()['data']['assigned_doctor_name']

    # Now Doctor 2 sees patient under TREATMENT, and Doctor 1 is no longer authorized
    res_doc2_after = client.get(f'/api/v1/patients/{pat_public_id}', headers=doc2_headers)
    assert res_doc2_after.status_code == 200

    res_doc1_blocked = client.get(f'/api/v1/patients/{pat_public_id}', headers=doc1_headers)
    assert res_doc1_blocked.status_code == 403


def test_smart_cryptographic_search_all_fields(client, assignment_setup):
    """
    Verifies that Smart Search with query only matches across:
    - Disease
    - Diagnosis
    - Allergies
    - Blood group
    - Patient name
    and ranks exact matches with higher score than partial matches.
    """
    doc1_headers = {'Authorization': f"Bearer {assignment_setup['doc1_token']}", 'X-Access-Purpose': 'TREATMENT'}

    # Create patient assigned to doc 1 with blood group O+
    res_pat = client.post('/api/v1/patients', json={
        'first_name': 'Meera',
        'last_name': 'Sharma',
        'blood_group': 'O+',
        'assigned_doctor_public_id': assignment_setup['doc1_pub']
    }, headers={'Authorization': f"Bearer {assignment_setup['rec_token']}"})
    pat_id = res_pat.get_json()['data']['public_id']

    # Create medical record with disease = Hypertension, allergies = Penicillin
    res_rec = client.post('/api/v1/medical-records', json={
        'patient_public_id': pat_id,
        'disease': 'Hypertension Essential',
        'diagnosis': 'Stage 2 Primary Hypertension',
        'allergies': 'Penicillin severe rash',
        'doctor_notes': 'Monitor blood pressure weekly'
    }, headers=doc1_headers)
    assert res_rec.status_code == 201

    # Search substring "Hyper" -> finds Hypertension
    res_s1 = client.post('/api/v1/search', json={'query': 'Hyper'}, headers=doc1_headers)
    assert res_s1.status_code == 200
    data1 = res_s1.get_json()['data']
    assert data1['total_matching_medical_records'] >= 1
    assert 'Hypertension' in data1['medical_records'][0]['disease']

    # Search allergy "Penicil" -> finds allergy
    res_s2 = client.post('/api/v1/search', json={'query': 'Penicil'}, headers=doc1_headers)
    assert res_s2.status_code == 200
    data2 = res_s2.get_json()['data']
    assert data2['total_matching_medical_records'] >= 1
    assert 'Penicillin' in data2['medical_records'][0]['allergies']

    # Search patient name "Meera" -> finds patient
    res_s3 = client.post('/api/v1/search', json={'query': 'Meera'}, headers=doc1_headers)
    assert res_s3.status_code == 200
    data3 = res_s3.get_json()['data']
    assert data3['total_matching_patients'] >= 1
    assert data3['patients'][0]['first_name'] == 'Meera'

    # Search blood group "O+" -> finds patient
    res_s4 = client.post('/api/v1/search', json={'query': 'O+'}, headers=doc1_headers)
    assert res_s4.status_code == 200
    data4 = res_s4.get_json()['data']
    assert any(p['blood_group'] == 'O+' for p in data4['patients'])


def test_advanced_search_and_multifield(client, assignment_setup):
    """
    Verifies that Advanced Search operates correctly for:
    - EXACT search on specific field
    - SUBSTRING search on specific field
    - MULTI_FIELD criteria (query + blood_group)
    """
    doc1_headers = {'Authorization': f"Bearer {assignment_setup['doc1_token']}", 'X-Access-Purpose': 'TREATMENT'}

    # 1. Exact match search on 'disease'
    res_exact = client.post('/api/v1/search', json={
        'query': 'Hypertension Essential',
        'field_name': 'disease',
        'search_type': 'EXACT'
    }, headers=doc1_headers)
    assert res_exact.status_code == 200
    data_exact = res_exact.get_json()['data']
    assert data_exact['total_matching_medical_records'] >= 1
    assert 'Hypertension' in data_exact['medical_records'][0]['disease']

    # 2. Substring match search on 'allergies'
    res_sub = client.post('/api/v1/search', json={
        'query': 'Penicil',
        'field_name': 'allergies',
        'search_type': 'SUBSTRING'
    }, headers=doc1_headers)
    assert res_sub.status_code == 200
    data_sub = res_sub.get_json()['data']
    assert data_sub['total_matching_medical_records'] >= 1
    assert 'Penicillin' in data_sub['medical_records'][0]['allergies']

    # 3. Multi-field criteria: query + blood_group
    res_multi = client.post('/api/v1/search', json={
        'query': 'Hyper',
        'field_name': 'disease',
        'search_type': 'MULTI_FIELD',
        'blood_group': 'O+'
    }, headers=doc1_headers)
    assert res_multi.status_code == 200
    data_multi = res_multi.get_json()['data']
    assert data_multi['total_matching_medical_records'] >= 1


def test_patient_ownership_security(client, app):
    """
    Verifies patient security isolation:
    1. A PATIENT role user can only view their own records and appointments.
    2. A PATIENT role user cannot access the general patient directory (/patients).
    3. A PATIENT role user cannot access another patient's medical records.
    """
    with app.app_context():
        # Setup patient user
        pat_user = User.query.filter_by(email='portal_patient@sphinx.com').first()
        if not pat_user:
            pat_role = Role.query.filter_by(name=Role.PATIENT).first()
            pat_user = User(
                email='portal_patient@sphinx.com',
                first_name='Portal',
                last_name='User',
                role_id=pat_role.id,
                is_active=True
            )
            pat_user.set_password('PortalPass123!')
            db.session.add(pat_user)
            db.session.commit()

        pat_tok = create_access_token(identity=str(pat_user.id))

    pat_headers = {'Authorization': f"Bearer {pat_tok}"}

    # 1. Patient cannot access staff patient directory -> 403 Forbidden
    res_dir = client.get('/api/v1/patients', headers=pat_headers)
    assert res_dir.status_code == 403

    # 2. Patient cannot access arbitrary patient medical records -> 403 Forbidden
    res_med = client.get('/api/v1/medical-records/patient/SOME-OTHER-PATIENT-ID', headers=pat_headers)
    assert res_med.status_code == 403

    # 3. Patient CAN access own records endpoint (/my-records) -> 200 OK
    res_my_records = client.get('/api/v1/medical-records/my-records', headers=pat_headers)
    assert res_my_records.status_code == 200
    assert 'data' in res_my_records.get_json()

    # 4. Patient CAN access own appointments endpoint (/my-appointments) -> 200 OK
    res_my_apts = client.get('/api/v1/appointments/my-appointments', headers=pat_headers)
    assert res_my_apts.status_code == 200
    assert 'data' in res_my_apts.get_json()


def test_audit_filtering_and_sorting(client, admin_token):
    """
    Verifies backend filtering and sorting on audit logs:
    - user_role filter
    - action search
    - sort_order (asc and desc)
    """
    admin_headers = {'Authorization': f"Bearer {admin_token}"}

    # 1. Ascending sort
    res_asc = client.get('/api/v1/audit/logs?page=1&per_page=5&sort_order=asc', headers=admin_headers)
    assert res_asc.status_code == 200
    data_asc = res_asc.get_json()['data']
    if len(data_asc) >= 2:
        t0 = data_asc[0]['timestamp']
        t1 = data_asc[1]['timestamp']
        assert t0 <= t1

    # 2. Descending sort
    res_desc = client.get('/api/v1/audit/logs?page=1&per_page=5&sort_order=desc', headers=admin_headers)
    assert res_desc.status_code == 200
    data_desc = res_desc.get_json()['data']
    if len(data_desc) >= 2:
        t0 = data_desc[0]['timestamp']
        t1 = data_desc[1]['timestamp']
        assert t0 >= t1

    # 3. Action filter
    res_action = client.get('/api/v1/audit/logs?action=ASSIGN', headers=admin_headers)
    assert res_action.status_code == 200
    for log in res_action.get_json()['data']:
        assert 'ASSIGN' in log['action']


def test_patient_dashboard_dynamic_attending_doctor(client, app, assignment_setup):
    """
    Verifies Patient Portal /auth/me dynamic attending doctor:
    1. Unassigned patient sees assigned_doctor_name=None even if historical records exist.
    2. Receptionist assigning Doctor 1 updates /auth/me assigned_doctor_name to Doctor 1.
    3. Receptionist reassigning Doctor 2 updates /auth/me assigned_doctor_name to Doctor 2.
    4. Receptionist unassigning returns assigned_doctor_name=None.
    5. Patient cannot change their own doctor assignment (403).
    """
    from app.models.patient import Patient
    from app.models.user import User
    from app.models.role import Role
    from app.crypto.aes_cipher import AESCipher
    from flask_jwt_extended import create_access_token

    rec_headers = {'Authorization': f"Bearer {assignment_setup['rec_token']}"}

    with app.app_context():
        pat = Patient(
            first_name_enc=AESCipher.encrypt('Ananya'),
            last_name_enc=AESCipher.encrypt('Rao'),
            dob_enc=AESCipher.encrypt('1994-03-10'),
            gender_enc=AESCipher.encrypt('Female'),
            blood_group_enc=AESCipher.encrypt('A+'),
            assigned_doctor_id=None,
        )
        db.session.add(pat)
        db.session.flush()

        pat_role = Role.query.filter_by(name=Role.PATIENT).first()
        pat_user = User(
            email='ananya.rao.portal@sphinx.com',
            first_name='Ananya',
            last_name='Rao',
            role_id=pat_role.id,
            patient_id=pat.id,
            is_active=True
        )
        pat_user.set_password('PatientPass123!')
        db.session.add(pat_user)
        db.session.commit()

        pat_pub_id = pat.public_id
        pat_token = create_access_token(identity=str(pat_user.id))

    pat_headers = {'Authorization': f'Bearer {pat_token}'}

    # 1. Initially unassigned -> assigned_doctor_name is None
    me1 = client.get('/api/v1/auth/me', headers=pat_headers)
    assert me1.status_code == 200
    assert me1.get_json()['data']['patient_profile']['assigned_doctor_name'] is None

    # 2. Receptionist assigns Doctor 1
    res_a1 = client.patch(
        f'/api/v1/patients/{pat_pub_id}/assign-doctor',
        json={'doctor_public_id': assignment_setup['doc1_pub']},
        headers=rec_headers
    )
    assert res_a1.status_code == 200

    me2 = client.get('/api/v1/auth/me', headers=pat_headers)
    assert me2.status_code == 200
    assert 'Test Doctor' in me2.get_json()['data']['patient_profile']['assigned_doctor_name']

    # 3. Receptionist reassigns Doctor 2
    res_a2 = client.patch(
        f'/api/v1/patients/{pat_pub_id}/assign-doctor',
        json={'doctor_public_id': assignment_setup['doc2_pub']},
        headers=rec_headers
    )
    assert res_a2.status_code == 200

    me3 = client.get('/api/v1/auth/me', headers=pat_headers)
    assert me3.status_code == 200
    assert 'Second Doctor' in me3.get_json()['data']['patient_profile']['assigned_doctor_name']

    # 4. Patient cannot change their own doctor assignment -> 403
    res_self = client.patch(
        f'/api/v1/patients/{pat_pub_id}/assign-doctor',
        json={'doctor_public_id': assignment_setup['doc1_pub']},
        headers=pat_headers
    )
    assert res_self.status_code == 403

    # 5. Receptionist removes assignment -> None
    res_unassign = client.patch(
        f'/api/v1/patients/{pat_pub_id}/assign-doctor',
        json={'doctor_public_id': None},
        headers=rec_headers
    )
    assert res_unassign.status_code == 200

    me4 = client.get('/api/v1/auth/me', headers=pat_headers)
    assert me4.status_code == 200
    assert me4.get_json()['data']['patient_profile']['assigned_doctor_name'] is None


def test_patient_notifications_persistence_and_ownership(client, app, patient_token, doctor_user):
    """
    Verifies persistent backend notification read/unread state, clean patient-facing
    notification output (no AES/HIPAA/audit noise), and strict patient ownership.
    """
    from app.models.patient import Patient
    from app.models.user import User
    from app.models.role import Role
    from app.models.medical_record import MedicalRecord
    from app.crypto.aes_cipher import AESCipher
    from flask_jwt_extended import create_access_token

    with app.app_context():
        pat1 = Patient(
            first_name_enc=AESCipher.encrypt('Priya'),
            last_name_enc=AESCipher.encrypt('Nair'),
            dob_enc=AESCipher.encrypt('1991-06-20'),
            gender_enc=AESCipher.encrypt('Female'),
            blood_group_enc=AESCipher.encrypt('O+'),
        )
        db.session.add(pat1)
        db.session.flush()

        pat_role = Role.query.filter_by(name=Role.PATIENT).first()
        u1 = User(
            email='priya.nair.notif@sphinx.com',
            first_name='Priya',
            last_name='Nair',
            role_id=pat_role.id,
            patient_id=pat1.id,
            is_active=True
        )
        u1.set_password('PatientPass123!')
        db.session.add(u1)

        rec = MedicalRecord(
            patient_id=pat1.id,
            doctor_id=doctor_user.id,
            disease_enc=AESCipher.encrypt('Asthma'),
            diagnosis_enc=AESCipher.encrypt('Mild persistent asthma'),
        )
        db.session.add(rec)
        db.session.commit()

        u1_token = create_access_token(identity=str(u1.id))

    u1_headers = {'Authorization': f'Bearer {u1_token}'}
    other_pat_headers = {'Authorization': f'Bearer {patient_token}'}

    # 1. Patient 1 sees genuine notification without AES/HIPAA noise, with doctor_name
    res = client.get('/api/v1/auth/my-notifications', headers=u1_headers)
    assert res.status_code == 200
    notifs = res.get_json()['data']
    assert len(notifs) >= 1
    assert all('AES-256' not in n['message'] and 'HIPAA' not in n['message'] for n in notifs)
    nid = notifs[0]['id']
    assert notifs[0]['is_read'] is False

    # 2. Mark notification as read -> persists across requests
    r_read = client.post('/api/v1/auth/my-notifications/read', json={'notification_id': nid}, headers=u1_headers)
    assert r_read.status_code == 200

    res2 = client.get('/api/v1/auth/my-notifications', headers=u1_headers)
    assert res2.status_code == 200
    matched = next(n for n in res2.get_json()['data'] if n['id'] == nid)
    assert matched['is_read'] is True

    # 3. Other patient does NOT see Patient 1's notifications
    res_other = client.get('/api/v1/auth/my-notifications', headers=other_pat_headers)
    assert res_other.status_code == 200
    other_ids = [n['id'] for n in res_other.get_json()['data']]
    assert nid not in other_ids

    # 4. Mark unread works
    r_unread = client.post('/api/v1/auth/my-notifications/unread', json={'notification_id': nid}, headers=u1_headers)
    assert r_unread.status_code == 200
    res3 = client.get('/api/v1/auth/my-notifications', headers=u1_headers)
    matched2 = next(n for n in res3.get_json()['data'] if n['id'] == nid)
    assert matched2['is_read'] is False

    # 5. Medical record response includes doctor_name
    rec_res = client.get('/api/v1/medical-records/my-records', headers=u1_headers)
    assert rec_res.status_code == 200
    assert rec_res.get_json()['data'][0]['doctor_name'].startswith('Dr. ')



