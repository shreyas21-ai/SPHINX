"""
Tests for Audit Trail operational Access Type classification and filtering.
Runs against sphinx_test without modifying production/dev data.
"""
import pytest
from datetime import datetime, timezone
from flask_jwt_extended import create_access_token
from app.models.role import Role
from app.models.user import User
from app.models.audit_log import AuditLog
from app.extensions import db


@pytest.fixture(scope='module')
def audit_filter_setup(app):
    with app.app_context():
        roles = {r.name: r.id for r in Role.query.all()}
        admin = User.query.filter_by(email='audit_filter_admin@sphinx.test').first()
        if not admin:
            admin = User(email='audit_filter_admin@sphinx.test', first_name='Audit', last_name='Admin',
                         role_id=roles[Role.ADMIN])
            admin.set_password('AuditPass123!')
            db.session.add(admin)
        doc = User.query.filter_by(email='audit_filter_doc@sphinx.test').first()
        if not doc:
            doc = User(email='audit_filter_doc@sphinx.test', first_name='Audit', last_name='Doc',
                       role_id=roles[Role.DOCTOR])
            doc.set_password('AuditPass123!')
            db.session.add(doc)
        db.session.commit()

        now_ts = datetime.now(timezone.utc).replace(tzinfo=None)
        sample_logs = [
            AuditLog(user_id=doc.id, user_role=Role.DOCTOR, action='VIEW_MEDICAL_RECORD', purpose='STANDARD', timestamp=now_ts),
            AuditLog(user_id=doc.id, user_role=Role.DOCTOR, action='VIEW_PATIENT_DEMOGRAPHICS', purpose='STANDARD', timestamp=now_ts),
            AuditLog(user_id=doc.id, user_role=Role.DOCTOR, action='CREATE_APPOINTMENT', purpose='STANDARD', timestamp=now_ts),
            AuditLog(user_id=admin.id, user_role='INSURANCE_OFFICER', action='LIST_PATIENTS', purpose='BILLING', timestamp=now_ts),
            AuditLog(user_id=admin.id, user_role=Role.RECEPTIONIST, action='CREATE_BILLING_CLAIM', purpose='BILLING', timestamp=now_ts),
            AuditLog(user_id=doc.id, user_role=Role.DOCTOR, action='VIEW_MEDICAL_RECORD', purpose='EMERGENCY', timestamp=now_ts),
            AuditLog(user_id=admin.id, user_role=Role.ADMIN, action='LEGACY_UNKNOWN_ACTION', purpose='STANDARD', timestamp=now_ts),
        ]
        db.session.add_all(sample_logs)
        db.session.commit()

        return {
            'admin_token': create_access_token(identity=str(admin.id)),
            'doc_token': create_access_token(identity=str(doc.id)),
        }


def test_audit_trail_rbac_blocks_non_admin(client, audit_filter_setup):
    res = client.get('/api/v1/audit/logs', headers={'Authorization': f"Bearer {audit_filter_setup['doc_token']}"})
    assert res.status_code == 403


def test_normal_vs_emergency_access_filters(client, audit_filter_setup):
    headers = {'Authorization': f"Bearer {audit_filter_setup['admin_token']}"}

    res_normal = client.get('/api/v1/audit/logs?access_type=NORMAL_ACCESS&per_page=100', headers=headers)
    assert res_normal.status_code == 200
    normal_logs = res_normal.get_json()['data']
    assert len(normal_logs) >= 1
    assert all(l['access_type'] != 'EMERGENCY_ACCESS' and l['purpose'] != 'EMERGENCY' for l in normal_logs)

    res_emerg = client.get('/api/v1/audit/logs?access_type=EMERGENCY_ACCESS&per_page=100', headers=headers)
    assert res_emerg.status_code == 200
    emerg_logs = res_emerg.get_json()['data']
    assert len(emerg_logs) >= 1
    assert all(l['access_type'] == 'EMERGENCY_ACCESS' for l in emerg_logs)


def test_billing_filter_excludes_list_patients_with_billing_purpose(client, audit_filter_setup):
    headers = {'Authorization': f"Bearer {audit_filter_setup['admin_token']}"}
    res = client.get('/api/v1/audit/logs?access_type=BILLING&per_page=100', headers=headers)
    assert res.status_code == 200
    logs = res.get_json()['data']
    assert any(l['action'] == 'CREATE_BILLING_CLAIM' for l in logs)
    assert all(l['access_type'] == 'BILLING' for l in logs)
    assert not any(l['action'] == 'LIST_PATIENTS' for l in logs)


def test_patient_records_vs_patient_information_and_appointments(client, audit_filter_setup):
    headers = {'Authorization': f"Bearer {audit_filter_setup['admin_token']}"}

    res_rec = client.get('/api/v1/audit/logs?access_type=PATIENT_RECORDS&per_page=100', headers=headers)
    assert res_rec.status_code == 200
    assert all(l['access_type'] in ('PATIENT_RECORDS', 'EMERGENCY_ACCESS') for l in res_rec.get_json()['data'])
    assert any(l['action'] == 'VIEW_MEDICAL_RECORD' for l in res_rec.get_json()['data'])

    res_info = client.get('/api/v1/audit/logs?access_type=PATIENT_INFORMATION&per_page=100', headers=headers)
    assert res_info.status_code == 200
    assert any(l['action'] == 'VIEW_PATIENT_DEMOGRAPHICS' for l in res_info.get_json()['data'])
    assert not any(l['action'] == 'VIEW_MEDICAL_RECORD' for l in res_info.get_json()['data'])

    res_apt = client.get('/api/v1/audit/logs?access_type=APPOINTMENTS&per_page=100', headers=headers)
    assert res_apt.status_code == 200
    assert any(l['action'] == 'CREATE_APPOINTMENT' for l in res_apt.get_json()['data'])


def test_historical_insurance_officer_and_unclassified_preserved(client, audit_filter_setup):
    headers = {'Authorization': f"Bearer {audit_filter_setup['admin_token']}"}
    res = client.get('/api/v1/audit/logs?per_page=100', headers=headers)
    assert res.status_code == 200
    logs = res.get_json()['data']
    assert any(l['user_role'] == 'INSURANCE_OFFICER' for l in logs)
    unclassified = [l for l in logs if l['action'] == 'LEGACY_UNKNOWN_ACTION']
    assert len(unclassified) >= 1
    assert unclassified[0]['access_type'] == 'HISTORICAL_UNCLASSIFIED'
    assert unclassified[0]['access_type_label'] == 'Historical / Unclassified'
