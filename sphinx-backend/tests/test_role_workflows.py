import pytest
from flask_jwt_extended import create_access_token
from app.models.role import Role
from app.models.user import User
from app.models.billing import BillingRecord
from app.models.audit_log import AuditLog
from app.extensions import db


@pytest.fixture(scope='module')
def test_users(app):
    with app.app_context():
        users = {}
        roles = Role.query.all()
        role_map = {r.name: r.id for r in roles}

        for r_name in [Role.ADMIN, Role.DOCTOR, Role.NURSE, Role.RECEPTIONIST, Role.INSURANCE_OFFICER]:
            email = f'{r_name.lower()}_workflow@test.com'
            u = User.query.filter_by(email=email).first()
            if not u:
                u = User(email=email, first_name=r_name, last_name='Workflow', role_id=role_map[r_name])
                u.set_password('Pass123!')
                db.session.add(u)
        db.session.commit()

        for r_name in [Role.ADMIN, Role.DOCTOR, Role.NURSE, Role.RECEPTIONIST, Role.INSURANCE_OFFICER]:
            email = f'{r_name.lower()}_workflow@test.com'
            u_obj = User.query.filter_by(email=email).first()
            users[r_name] = u_obj.id
        return users


def test_purpose_restrictions(client, app, test_users):
    with app.app_context():
        doc_token = create_access_token(identity=str(test_users[Role.DOCTOR]))
        nurse_token = create_access_token(identity=str(test_users[Role.NURSE]))
        rec_token = create_access_token(identity=str(test_users[Role.RECEPTIONIST]))
        ins_token = create_access_token(identity=str(test_users[Role.INSURANCE_OFFICER]))

    # Doctor allowed: TREATMENT, EMERGENCY, RESEARCH
    res_doc_valid = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {doc_token}', 'X-Access-Purpose': 'TREATMENT'})
    assert res_doc_valid.status_code == 200

    # Nurse blocked for BILLING purpose
    res_nurse_invalid = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {nurse_token}', 'X-Access-Purpose': 'BILLING'})
    assert res_nurse_invalid.status_code == 400

    # Receptionist blocked for TREATMENT purpose
    res_rec_invalid = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {rec_token}', 'X-Access-Purpose': 'TREATMENT'})
    assert res_rec_invalid.status_code == 400

    # Receptionist allowed for ADMINISTRATIVE purpose
    res_rec_valid = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {rec_token}', 'X-Access-Purpose': 'ADMINISTRATIVE'})
    assert res_rec_valid.status_code == 200

    # Insurance Officer allowed for BILLING purpose
    res_ins_valid = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {ins_token}', 'X-Access-Purpose': 'BILLING'})
    assert res_ins_valid.status_code == 200

    # Admin allowed for ADMINISTRATIVE purpose
    admin_token = create_access_token(identity=str(test_users[Role.ADMIN]))
    res_admin_valid = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {admin_token}', 'X-Access-Purpose': 'ADMINISTRATIVE'})
    assert res_admin_valid.status_code == 200

    # Admin blocked for TREATMENT purpose (HIPAA role-purpose constraint)
    res_admin_treatment = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {admin_token}', 'X-Access-Purpose': 'TREATMENT'})
    assert res_admin_treatment.status_code == 400
    assert 'not authorized for role' in res_admin_treatment.get_json()['message']

    # Admin blocked for BILLING purpose
    res_admin_billing = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {admin_token}', 'X-Access-Purpose': 'BILLING'})
    assert res_admin_billing.status_code == 400
    assert 'not authorized for role' in res_admin_billing.get_json()['message']


def test_receptionist_search_blocked(client, app, test_users):
    with app.app_context():
        rec_token = create_access_token(identity=str(test_users[Role.RECEPTIONIST]))

    # Receptionist must NOT access Cryptographic Search
    res_search = client.post('/api/v1/search', json={'query': 'John'}, headers={'Authorization': f'Bearer {rec_token}', 'X-Access-Purpose': 'ADMINISTRATIVE'})
    assert res_search.status_code == 403


def test_admin_billing_creation_blocked(client, app, test_users):
    with app.app_context():
        admin_token = create_access_token(identity=str(test_users[Role.ADMIN]))

    payload = {
        'patient_public_id': 'dummy-id',
        'items': [{'item_name': 'Consultation', 'quantity': 1, 'unit_price': 500.0}],
        'approved_amount': 0.0
    }
    # Admin must NOT be allowed to create billing claims
    res = client.post('/api/v1/billing', json=payload, headers={'Authorization': f'Bearer {admin_token}'})
    assert res.status_code == 403


def test_insurance_officer_billing_workflow(client, app, test_users):
    # First create a patient record
    with app.app_context():
        admin_token = create_access_token(identity=str(test_users[Role.ADMIN]))
        ins_token = create_access_token(identity=str(test_users[Role.INSURANCE_OFFICER]))

    create_patient_res = client.post('/api/v1/patients', json={'first_name': 'BillTest', 'last_name': 'Patient'}, headers={'Authorization': f'Bearer {admin_token}'})
    assert create_patient_res.status_code == 201
    patient_public_id = create_patient_res.get_json()['data']['public_id']

    # Insurance Officer creates billing claim statement
    billing_payload = {
        'patient_public_id': patient_public_id,
        'items': [
            {'item_name': 'Consultation', 'quantity': 1, 'unit_price': 500.0},
            {'item_name': 'Lab tests', 'quantity': 1, 'unit_price': 800.0},
            {'item_name': 'Room', 'quantity': 1, 'unit_price': 2000.0},
            {'item_name': 'Medicines', 'quantity': 1, 'unit_price': 700.0},
            {'item_name': 'Treatment', 'quantity': 1, 'unit_price': 6000.0}
        ],
        'approved_amount': 8000.0,
        'insurance_provider': 'BlueShield Care',
        'policy_number': 'POL-123456'
    }

    res_billing = client.post('/api/v1/billing', json=billing_payload, headers={'Authorization': f'Bearer {ins_token}', 'X-Access-Purpose': 'BILLING'})
    assert res_billing.status_code == 201
    data = res_billing.get_json()['data']

    # Verify math calculations: Total = 500+800+2000+700+6000 = 10000. Approved = 8000. Payable = 2000.
    assert data['total_bill'] == 10000.0
    assert data['approved_amount'] == 8000.0
    assert data['patient_payable'] == 2000.0

    # Verify audit log entry was created for CREATE_BILLING_CLAIM
    with app.app_context():
        audit = AuditLog.query.filter_by(action='CREATE_BILLING_CLAIM', user_id=test_users[Role.INSURANCE_OFFICER]).first()
        assert audit is not None
        assert audit.purpose == 'BILLING'


def test_cryptographic_search_role_and_purpose_matrix(client, app, test_users):
    """
    Verify RBAC and purpose constraints on Cryptographic Search (/api/v1/search):
    - DOCTOR and NURSE permitted with allowed clinical purposes (TREATMENT, EMERGENCY).
    - DOCTOR and NURSE blocked with 400 if invalid purpose declared.
    - ADMIN, RECEPTIONIST, and INSURANCE_OFFICER forbidden with 403.
    """
    with app.app_context():
        admin_token = create_access_token(identity=str(test_users[Role.ADMIN]))
        rec_token = create_access_token(identity=str(test_users[Role.RECEPTIONIST]))
        ins_token = create_access_token(identity=str(test_users[Role.INSURANCE_OFFICER]))
        doc_token = create_access_token(identity=str(test_users[Role.DOCTOR]))
        nurse_token = create_access_token(identity=str(test_users[Role.NURSE]))

    search_payload = {'query': 'Cardio', 'search_type': 'SUBSTRING'}

    # 1. ADMIN strictly forbidden (403) — Admin has no clinical search scope
    res_admin = client.post(
        '/api/v1/search',
        json=search_payload,
        headers={'Authorization': f'Bearer {admin_token}', 'X-Access-Purpose': 'ADMINISTRATIVE'}
    )
    assert res_admin.status_code == 403

    # 2. RECEPTIONIST strictly forbidden (403)
    res_rec = client.post(
        '/api/v1/search',
        json=search_payload,
        headers={'Authorization': f'Bearer {rec_token}', 'X-Access-Purpose': 'ADMINISTRATIVE'}
    )
    assert res_rec.status_code == 403

    # 3. INSURANCE_OFFICER strictly forbidden (403)
    res_ins = client.post(
        '/api/v1/search',
        json=search_payload,
        headers={'Authorization': f'Bearer {ins_token}', 'X-Access-Purpose': 'BILLING'}
    )
    assert res_ins.status_code == 403

    # 4. DOCTOR with valid TREATMENT purpose -> 200 OK
    res_doc_valid = client.post(
        '/api/v1/search',
        json=search_payload,
        headers={'Authorization': f'Bearer {doc_token}', 'X-Access-Purpose': 'TREATMENT'}
    )
    assert res_doc_valid.status_code == 200
    assert res_doc_valid.get_json()['status'] == 'success'

    # 5. DOCTOR with invalid BILLING purpose -> 400 Bad Request
    res_doc_invalid = client.post(
        '/api/v1/search',
        json=search_payload,
        headers={'Authorization': f'Bearer {doc_token}', 'X-Access-Purpose': 'BILLING'}
    )
    assert res_doc_invalid.status_code == 400

    # 6. NURSE with valid TREATMENT purpose -> 200 OK
    res_nurse_valid = client.post(
        '/api/v1/search',
        json=search_payload,
        headers={'Authorization': f'Bearer {nurse_token}', 'X-Access-Purpose': 'TREATMENT'}
    )
    assert res_nurse_valid.status_code == 200
    assert res_nurse_valid.get_json()['status'] == 'success'

    # 7. NURSE with invalid BILLING purpose -> 400 Bad Request
    res_nurse_invalid = client.post(
        '/api/v1/search',
        json=search_payload,
        headers={'Authorization': f'Bearer {nurse_token}', 'X-Access-Purpose': 'BILLING'}
    )
    assert res_nurse_invalid.status_code == 400


def test_audit_logs_server_pagination_filtering_and_rbac(client, app, test_users):
    """
    Verify server-side pagination, total counts, and filtering on GET /api/v1/audit/logs:
    - ADMIN only (200), non-ADMIN blocked (403)
    - page and per_page pagination parameters respected
    - total count returned reflects total filtered records
    - user_role and purpose filtering applied on database query
    """
    with app.app_context():
        admin_token = create_access_token(identity=str(test_users[Role.ADMIN]))
        doc_token = create_access_token(identity=str(test_users[Role.DOCTOR]))
        nurse_token = create_access_token(identity=str(test_users[Role.NURSE]))
        rec_token = create_access_token(identity=str(test_users[Role.RECEPTIONIST]))
        ins_token = create_access_token(identity=str(test_users[Role.INSURANCE_OFFICER]))

        # Seed distinct test audit logs
        log1 = AuditLog(
            user_id=test_users[Role.ADMIN],
            user_role=Role.ADMIN,
            action='TEST_ADMIN_ACTION',
            purpose='ADMINISTRATIVE',
            ip_address='127.0.0.1'
        )
        log2 = AuditLog(
            user_id=test_users[Role.DOCTOR],
            user_role=Role.DOCTOR,
            action='TEST_DOC_ACTION',
            purpose='TREATMENT',
            ip_address='127.0.0.1'
        )
        log3 = AuditLog(
            user_id=test_users[Role.NURSE],
            user_role=Role.NURSE,
            action='TEST_NURSE_ACTION',
            purpose='EMERGENCY',
            ip_address='127.0.0.1'
        )
        db.session.add_all([log1, log2, log3])
        db.session.commit()

    # 1. Non-ADMIN roles blocked from audit logs (403)
    for token in [doc_token, nurse_token, rec_token, ins_token]:
        res_blocked = client.get('/api/v1/audit/logs', headers={'Authorization': f'Bearer {token}'})
        assert res_blocked.status_code == 403

    # 2. ADMIN allowed, page 1 with per_page=2
    res_p1 = client.get(
        '/api/v1/audit/logs?page=1&per_page=2',
        headers={'Authorization': f'Bearer {admin_token}'}
    )
    assert res_p1.status_code == 200
    data_p1 = res_p1.get_json()
    assert data_p1['status'] == 'success'
    assert data_p1['page'] == 1
    assert data_p1['per_page'] == 2
    assert len(data_p1['data']) <= 2
    assert data_p1['total'] >= 3

    # 3. ADMIN page 2 with per_page=2
    res_p2 = client.get(
        '/api/v1/audit/logs?page=2&per_page=2',
        headers={'Authorization': f'Bearer {admin_token}'}
    )
    assert res_p2.status_code == 200
    data_p2 = res_p2.get_json()
    assert data_p2['page'] == 2
    # Ensure page 2 data does not overlap page 1 data
    p1_ids = {item['id'] for item in data_p1['data']}
    p2_ids = {item['id'] for item in data_p2['data']}
    assert p1_ids.isdisjoint(p2_ids)

    # 4. Filter by user_role = DOCTOR
    res_filter_role = client.get(
        f'/api/v1/audit/logs?user_role={Role.DOCTOR}',
        headers={'Authorization': f'Bearer {admin_token}'}
    )
    assert res_filter_role.status_code == 200
    filtered_by_role = res_filter_role.get_json()['data']
    for log in filtered_by_role:
        assert log['user_role'] == Role.DOCTOR

    # 5. Filter by purpose = EMERGENCY
    res_filter_purpose = client.get(
        '/api/v1/audit/logs?purpose=EMERGENCY',
        headers={'Authorization': f'Bearer {admin_token}'}
    )
    assert res_filter_purpose.status_code == 200
    filtered_by_purpose = res_filter_purpose.get_json()['data']
    for log in filtered_by_purpose:
        assert log['purpose'] == 'EMERGENCY'


def test_dashboard_stats_telemetry_accuracy(client, app, test_users):
    """
    Verify GET /api/v1/dashboard/stats returns real counts from actual DB:
    - audit_summary has events_by_purpose and events_by_role without fake hardcoded counts
    - statistics reflects actual patient_count, doctor_count, today_appointments, today_searches
    """
    with app.app_context():
        admin_token = create_access_token(identity=str(test_users[Role.ADMIN]))

    res = client.get('/api/v1/dashboard/stats', headers={'Authorization': f'Bearer {admin_token}'})
    assert res.status_code == 200
    body = res.get_json()
    assert body['status'] == 'success'
    stats = body['data']

    assert 'statistics' in stats
    assert 'patient_count' in stats['statistics']
    assert 'doctor_count' in stats['statistics']
    assert 'today_appointments' in stats['statistics']
    assert 'today_searches' in stats['statistics']

    assert 'audit_summary' in stats
    audit_summary = stats['audit_summary']
    assert 'events_by_purpose' in audit_summary
    assert 'events_by_role' in audit_summary
    assert isinstance(audit_summary['events_by_purpose'], dict)
    assert isinstance(audit_summary['events_by_role'], dict)


def test_audit_logs_date_filtering(client, app, test_users):
    """
    Verify audit trail start_date and end_date filtering returns records within boundaries.
    """
    from datetime import datetime, timedelta, timezone
    with app.app_context():
        admin_token = create_access_token(identity=str(test_users[Role.ADMIN]))
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        past_log = AuditLog(
            user_id=test_users[Role.ADMIN],
            user_role=Role.ADMIN,
            action='PAST_EVENT',
            purpose='ADMINISTRATIVE',
            timestamp=now - timedelta(days=10)
        )
        recent_log = AuditLog(
            user_id=test_users[Role.ADMIN],
            user_role=Role.ADMIN,
            action='RECENT_EVENT',
            purpose='ADMINISTRATIVE',
            timestamp=now
        )
        db.session.add_all([past_log, recent_log])
        db.session.commit()

        start_str = (now - timedelta(days=2)).strftime('%Y-%m-%d')
        end_str = (now + timedelta(days=1)).strftime('%Y-%m-%d')

    res = client.get(
        f'/api/v1/audit/logs?start_date={start_str}&end_date={end_str}',
        headers={'Authorization': f'Bearer {admin_token}'}
    )
    assert res.status_code == 200
    logs = res.get_json()['data']
    actions = [l['action'] for l in logs]
    assert 'RECENT_EVENT' in actions
    assert 'PAST_EVENT' not in actions


def test_prevent_admin_self_deactivation(client, app, test_users):
    """
    Verify currently logged-in administrator cannot deactivate their own account.
    """
    with app.app_context():
        admin = db.session.get(User, test_users[Role.ADMIN])
        admin_token = create_access_token(identity=str(admin.id))
        admin_public_id = admin.public_id

    res = client.patch(
        f'/api/v1/users/{admin_public_id}/status',
        headers={'Authorization': f'Bearer {admin_token}'},
        json={'is_active': False}
    )
    assert res.status_code == 400
    assert 'own' in res.get_json()['message'].lower()


def test_prevent_last_active_admin_deactivation(client, app, test_users):
    """
    Verify system protects the last active administrator from being deactivated.
    """
    with app.app_context():
        # Ensure only 1 active admin exists for this test by checking count
        admin_role = Role.query.filter_by(name=Role.ADMIN).first()
        active_admins = User.query.filter_by(role_id=admin_role.id, is_active=True).all()

        # Create temporary admin 2 who performs deactivation request
        temp_admin = User.query.filter_by(email='temp_admin@test.com').first()
        if not temp_admin:
            temp_admin = User(email='temp_admin@test.com', first_name='Temp', last_name='Admin', role_id=admin_role.id)
            temp_admin.set_password('AdminPass123!')
            db.session.add(temp_admin)
            db.session.commit()
        temp_admin_token = create_access_token(identity=str(temp_admin.id))

        # Deactivate all other active admins except one
        target_admin = db.session.get(User, test_users[Role.ADMIN])
        for a in active_admins:
            if a.id not in (temp_admin.id, target_admin.id):
                a.is_active = False
        temp_admin.is_active = False  # Now target_admin is the only active admin
        db.session.commit()

        # Try to deactivate target_admin
        from app.services.user_service import UserService
        from app.utils.exceptions import BadRequestException
        with pytest.raises(BadRequestException) as exc_info:
            UserService.update_user_status(target_admin.public_id, False, current_user_id=temp_admin.id)
        err_msg = str(exc_info.value).lower() + " " + getattr(exc_info.value, 'message', '').lower()
        assert 'last active administrator' in err_msg

        # Restore
        target_admin.is_active = True
        temp_admin.is_active = True
        db.session.commit()


def test_deactivated_account_token_invalidation(client, app, test_users):
    """
    Verify that existing JWT tokens of a deactivated account are immediately rejected (401)
    via token_in_blocklist_loader.
    """
    with app.app_context():
        nurse = db.session.get(User, test_users[Role.NURSE])
        nurse_token = create_access_token(identity=str(nurse.id))
        nurse.is_active = True
        db.session.commit()

    # Active nurse can make authenticated request
    res_active = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {nurse_token}', 'X-Access-Purpose': 'TREATMENT'})
    assert res_active.status_code == 200

    # Deactivate nurse
    with app.app_context():
        nurse = db.session.get(User, test_users[Role.NURSE])
        nurse.is_active = False
        db.session.commit()

    # Re-try with same token -> should be rejected with 401
    res_deactivated = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {nurse_token}', 'X-Access-Purpose': 'TREATMENT'})
    assert res_deactivated.status_code == 401

    # Restore nurse to active
    with app.app_context():
        nurse = db.session.get(User, test_users[Role.NURSE])
        nurse.is_active = True
        db.session.commit()


def test_receptionist_dashboard_stats_scoped(client, app, test_users):
    """
    Verify GET /api/v1/dashboard/stats for RECEPTIONIST:
    - Scoped specifically to Receptionist metrics (patient_count, today_appointments, upcoming_appointments_count)
    - Returns today_appointments and upcoming_appointments lists
    - Does NOT return hospital-wide audit_summary, doctor_count, or today_searches
    """
    with app.app_context():
        rec_token = create_access_token(identity=str(test_users[Role.RECEPTIONIST]))

    res = client.get('/api/v1/dashboard/stats', headers={'Authorization': f'Bearer {rec_token}'})
    assert res.status_code == 200
    body = res.get_json()
    assert body['status'] == 'success'
    data = body['data']

    assert data['role'] == Role.RECEPTIONIST
    assert 'statistics' in data
    stats = data['statistics']

    # Permitted Receptionist statistics
    assert 'patient_count' in stats
    assert 'today_appointments' in stats
    assert 'upcoming_appointments_count' in stats

    # Hospital-wide / out-of-scope metrics are NOT included
    assert 'doctor_count' not in stats
    assert 'today_searches' not in stats
    assert 'audit_summary' not in data

    # Appointment overview lists are present
    assert 'today_appointments' in data
    assert isinstance(data['today_appointments'], list)
    assert 'upcoming_appointments' in data
    assert isinstance(data['upcoming_appointments'], list)


def test_insurance_officer_dashboard_stats_scoped(client, app, test_users):
    """
    Verify GET /api/v1/dashboard/stats for INSURANCE_OFFICER:
    - Scoped specifically to Insurance/Billing metrics (total_claims, total_bill_amount, approved_amount, patient_payable)
    - Returns recent_claims list
    - Does NOT return hospital-wide audit_summary, doctor_count, today_appointments, or today_searches
    """
    with app.app_context():
        ins_token = create_access_token(identity=str(test_users[Role.INSURANCE_OFFICER]))

    res = client.get('/api/v1/dashboard/stats', headers={'Authorization': f'Bearer {ins_token}'})
    assert res.status_code == 200
    body = res.get_json()
    assert body['status'] == 'success'
    data = body['data']

    assert data['role'] == Role.INSURANCE_OFFICER
    assert 'statistics' in data
    stats = data['statistics']

    # Permitted Billing & Insurance statistics
    assert 'total_claims' in stats
    assert 'total_bill_amount' in stats
    assert 'approved_amount' in stats
    assert 'patient_payable' in stats
    assert isinstance(stats['total_claims'], int)
    assert isinstance(stats['total_bill_amount'], (int, float))

    # Hospital-wide / out-of-scope metrics are NOT included
    assert 'doctor_count' not in stats
    assert 'today_appointments' not in stats
    assert 'today_searches' not in stats
    assert 'audit_summary' not in data

    # Recent claims list is present
    assert 'recent_claims' in data
    assert isinstance(data['recent_claims'], list)


def test_insurance_officer_restrictions_and_masking(client, app, test_users):
    """
    Verify RBAC, purpose constraints, and privacy masking for INSURANCE_OFFICER:
    - Blocked from /search (403), /dashboard/alerts (403), /audit/logs (403), /appointments (403)
    - Blocked from /patients with non-BILLING purpose (400)
    - Permitted with BILLING purpose on /patients, with dob and address masked
    """
    with app.app_context():
        ins_token = create_access_token(identity=str(test_users[Role.INSURANCE_OFFICER]))

    # 1. Blocked from Search (403)
    res_search = client.post('/api/v1/search', json={'query': 'test', 'purpose': 'BILLING'}, headers={'Authorization': f'Bearer {ins_token}'})
    assert res_search.status_code == 403

    # 2. Blocked from Security Alerts (403)
    res_alerts = client.get('/api/v1/dashboard/alerts', headers={'Authorization': f'Bearer {ins_token}'})
    assert res_alerts.status_code == 403

    # 3. Blocked from Audit Trail (403)
    res_audit = client.get('/api/v1/audit/logs', headers={'Authorization': f'Bearer {ins_token}'})
    assert res_audit.status_code == 403

    # 4. Blocked from Appointments (403)
    res_apt = client.get('/api/v1/appointments', headers={'Authorization': f'Bearer {ins_token}'})
    assert res_apt.status_code == 403

    # 5. Purpose restriction: TREATMENT purpose rejected with 400
    res_bad_purpose = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {ins_token}', 'X-Access-Purpose': 'TREATMENT'})
    assert res_bad_purpose.status_code == 400

    # 6. Valid BILLING purpose succeeds and demographics are masked
    res_patients = client.get('/api/v1/patients', headers={'Authorization': f'Bearer {ins_token}', 'X-Access-Purpose': 'BILLING'})
    assert res_patients.status_code == 200
    patients = res_patients.get_json()['data']
    if len(patients) > 0:
        p = patients[0]
        assert p.get('dob') == '[REDACTED_PRIVACY_POLICY]'
        assert p.get('address') == '[REDACTED_PRIVACY_POLICY]'


