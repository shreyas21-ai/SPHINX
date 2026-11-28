import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from app import create_app
from app.extensions import db
from app.models.role import Role
from app.models.user import User
from flask_jwt_extended import create_access_token


def _drop_all_tables_raw():
    try:
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 0;'))
        tables = [
            'patient_notification_reads', 'emergency_access_grants', 'search_index', 'search_indexes',
            'billing_statements', 'billing_records', 'audit_logs', 'appointments', 'medical_records',
            'login_activities', 'anomaly_alerts', 'notifications', 'patients', 'users', 'roles'
        ]
        for t in tables:
            db.session.execute(db.text(f'DROP TABLE IF EXISTS `{t}`;'))
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 1;'))
        db.session.commit()
    except Exception:
        pass


@pytest.fixture(scope='module')
def app():
    _app = create_app('testing')
    with _app.app_context():
        _drop_all_tables_raw()
        db.create_all()
        # Seed roles
        for r_name in Role.ROLES_LIST:
            if not Role.query.filter_by(name=r_name).first():
                db.session.add(Role(name=r_name, description=f"Test {r_name}"))
        db.session.commit()
        yield _app
        db.session.remove()
        _drop_all_tables_raw()


@pytest.fixture(scope='module')
def client(app):
    return app.test_client()


def _get_or_create_user(email, first_name, last_name, role_name, password):
    u = User.query.filter_by(email=email).first()
    if not u:
        role = Role.query.filter_by(name=role_name).first()
        u = User(email=email, first_name=first_name, last_name=last_name, role_id=role.id, is_active=True)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
    return u


@pytest.fixture(scope='module')
def admin_user(app):
    with app.app_context():
        u = _get_or_create_user('testadmin@sphinx.com', 'Test', 'Admin', Role.ADMIN, 'AdminPass123!')
        uid = u.id
    with app.app_context():
        return db.session.get(User, uid)


@pytest.fixture(scope='module')
def admin_token(app, admin_user):
    with app.app_context():
        return create_access_token(identity=str(admin_user.id))


@pytest.fixture(scope='module')
def doctor_user(app):
    with app.app_context():
        u = _get_or_create_user('testdoctor@sphinx.com', 'Test', 'Doctor', Role.DOCTOR, 'DoctorPass123!')
        uid = u.id
    with app.app_context():
        return db.session.get(User, uid)


@pytest.fixture(scope='module')
def doctor_token(app, doctor_user):
    with app.app_context():
        return create_access_token(identity=str(doctor_user.id))


@pytest.fixture(scope='module')
def nurse_user(app):
    with app.app_context():
        u = _get_or_create_user('testnurse@sphinx.com', 'Test', 'Nurse', Role.NURSE, 'NursePass123!')
        uid = u.id
    with app.app_context():
        return db.session.get(User, uid)


@pytest.fixture(scope='module')
def nurse_token(app, nurse_user):
    with app.app_context():
        return create_access_token(identity=str(nurse_user.id))


@pytest.fixture(scope='module')
def receptionist_user(app):
    with app.app_context():
        u = _get_or_create_user('testreceptionist@sphinx.com', 'Test', 'Receptionist', Role.RECEPTIONIST, 'RecepPass123!')
        uid = u.id
    with app.app_context():
        return db.session.get(User, uid)


@pytest.fixture(scope='module')
def receptionist_token(app, receptionist_user):
    with app.app_context():
        return create_access_token(identity=str(receptionist_user.id))


@pytest.fixture(scope='module')
def patient_user(app):
    with app.app_context():
        u = _get_or_create_user('testpatient@sphinx.com', 'Test', 'Patient', Role.PATIENT, 'PatientPass123!')
        uid = u.id
    with app.app_context():
        return db.session.get(User, uid)


@pytest.fixture(scope='module')
def patient_token(app, patient_user):
    with app.app_context():
        return create_access_token(identity=str(patient_user.id))


@pytest.fixture(scope='module')
def insurance_officer_user(app):
    with app.app_context():
        u = _get_or_create_user('testinsurance@sphinx.com', 'Test', 'Insurance', Role.INSURANCE_OFFICER, 'InsurancePass123!')
        uid = u.id
    with app.app_context():
        return db.session.get(User, uid)


@pytest.fixture(scope='module')
def insurance_officer_token(app, insurance_officer_user):
    with app.app_context():
        return create_access_token(identity=str(insurance_officer_user.id))


@pytest.fixture(scope='module')
def researcher_user(app):
    with app.app_context():
        u = _get_or_create_user('testresearcher@sphinx.com', 'Test', 'Researcher', Role.RESEARCHER, 'ResearcherPass123!')
        uid = u.id
    with app.app_context():
        return db.session.get(User, uid)


@pytest.fixture(scope='module')
def researcher_token(app, researcher_user):
    with app.app_context():
        return create_access_token(identity=str(researcher_user.id))
