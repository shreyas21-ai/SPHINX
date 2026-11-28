from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.schemas.auth_schema import (
    LoginSchema, RegisterSchema, RefreshTokenSchema,
    ForgotPasswordSchema, ResetPasswordSchema, PatientRegisterSchema
)
from app.services.auth_service import AuthService
from app.services.user_service import UserService
from app.utils.rbac import roles_allowed
from app.utils.audit_decorator import audit_log
from app.utils.rate_limiter import login_ip_limiter, forgot_pw_ip_limiter, register_ip_limiter
from app.models.role import Role

auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')

login_schema = LoginSchema()
register_schema = RegisterSchema()
forgot_schema = ForgotPasswordSchema()
reset_schema = ResetPasswordSchema()
patient_register_schema = PatientRegisterSchema()


@auth_bp.route('/login', methods=['POST'])
def login():
    # Per-IP rate limiting: 25 attempts per 60 seconds
    ip = request.remote_addr or 'unknown'
    allowed, retry_after = login_ip_limiter.is_allowed(ip, max_requests=25, window_seconds=60)
    if not allowed:
        return jsonify({
            'status': 'error',
            'message': f'Too many login attempts from this network. Please wait {retry_after} seconds before trying again.'
        }), 429

    data = request.get_json() or {}
    errors = login_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400

    result = AuthService.authenticate_user(data['email'], data['password'])
    return jsonify({'status': 'success', 'data': result}), 200


@auth_bp.route('/register', methods=['POST'])
@jwt_required()
@roles_allowed(Role.ADMIN)
def register():
    """Admin-only staff account registration."""
    data = request.get_json() or {}
    errors = register_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400

    user = AuthService.register_user(
        email=data['email'],
        password=data['password'],
        first_name=data['first_name'],
        last_name=data['last_name'],
        role_name=data['role_name']
    )
    return jsonify({
        'status': 'success',
        'message': 'User account created successfully.',
        'data': {
            'public_id': user.public_id,
            'email': user.email,
            'role': user.role.name
        }
    }), 201


@auth_bp.route('/register-patient', methods=['POST'])
def register_patient():
    """
    Public patient self-registration endpoint.
    Strictly assigns PATIENT role on server; ignores any client role parameter.
    """
    # Rate limit: 15 registrations per 15 minutes per IP
    ip = request.remote_addr or 'unknown'
    allowed, retry_after = register_ip_limiter.is_allowed(ip, max_requests=15, window_seconds=900)
    if not allowed:
        return jsonify({
            'status': 'error',
            'message': f'Too many registration attempts from this network. Please wait {retry_after} seconds.'
        }), 429

    data = request.get_json() or {}
    errors = patient_register_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400

    validated_data = patient_register_schema.load(data)
    result = AuthService.register_patient(validated_data)
    return jsonify({
        'status': 'success',
        'message': 'Patient account registered successfully. You may now sign in.',
        'data': {
            'user': result,
            **result
        }
    }), 201


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    user_id = int(get_jwt_identity())
    result = AuthService.refresh_access_token(user_id)
    return jsonify({'status': 'success', 'data': result}), 200


@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    """
    Public forgot password endpoint.
    Returns generic response regardless of whether account exists to prevent user enumeration.
    Never exposes reset tokens in public API responses.
    """
    # Rate limit: 10 requests per 10 minutes per IP
    ip = request.remote_addr or 'unknown'
    allowed, retry_after = forgot_pw_ip_limiter.is_allowed(ip, max_requests=10, window_seconds=600)
    if not allowed:
        return jsonify({
            'status': 'error',
            'message': f'Too many password recovery requests. Please wait {retry_after} seconds.'
        }), 429

    data = request.get_json() or {}
    errors = forgot_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400

    delivered = AuthService.initiate_forgot_password(data['email'])
    if not delivered:
        return jsonify({
            'status': 'error',
            'message': 'Failed to deliver password reset email. Please verify mail server configuration or contact system administrator.'
        }), 500

    return jsonify({
        'status': 'success',
        'message': 'If an account is associated with this email address, password reset instructions have been sent.'
    }), 200


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    data = request.get_json() or {}
    errors = reset_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400

    AuthService.reset_password(data['token'], data['new_password'])
    return jsonify({
        'status': 'success',
        'message': 'Password has been reset successfully. You may now sign in with your new password.'
    }), 200


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_me():
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    if not user:
        return jsonify({'status': 'error', 'message': 'User not found.'}), 404

    patient_profile = None
    if user.patient_id:
        from app.repositories.patient_repository import PatientRepository
        from app.crypto.aes_cipher import AESCipher
        patient = PatientRepository.get_by_id(user.patient_id)
        if patient:
            assigned_doc = patient.assigned_doctor
            if not assigned_doc and patient.assigned_doctor_id:
                assigned_doc = UserRepository.get_by_id(patient.assigned_doctor_id)
            patient_profile = {
                'public_id': patient.public_id,
                'first_name': AESCipher.decrypt(patient.first_name_enc),
                'last_name': AESCipher.decrypt(patient.last_name_enc),
                'dob': AESCipher.decrypt(patient.dob_enc),
                'gender': AESCipher.decrypt(patient.gender_enc),
                'phone': AESCipher.decrypt(patient.phone_enc),
                'email': AESCipher.decrypt(patient.email_enc),
                'address': AESCipher.decrypt(patient.address_enc),
                'insurance_provider': AESCipher.decrypt(patient.insurance_provider_enc),
                'policy_number': AESCipher.decrypt(patient.policy_number_enc),
                'blood_group': AESCipher.decrypt(patient.blood_group_enc),
                'assigned_doctor_id': assigned_doc.public_id if assigned_doc else None,
                'assigned_doctor_name': f"Dr. {assigned_doc.first_name} {assigned_doc.last_name}" if assigned_doc else None,
                'created_at': patient.created_at.isoformat() if patient.created_at else None,
            }

    return jsonify({
        'status': 'success',
        'data': {
            'public_id': user.public_id,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'role': user.role.name if user.role else None,
            'is_active': user.is_active,
            'patient_profile': patient_profile
        }
    }), 200


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    if not user or not user.is_active:
        return jsonify({'status': 'error', 'message': 'User account is inactive or not found.'}), 401

    data = request.get_json() or {}
    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')

    if not current_password or not new_password:
        return jsonify({'status': 'error', 'message': 'Current password and new password are required.'}), 400

    if len(new_password) < 8:
        return jsonify({'status': 'error', 'message': 'New password must be at least 8 characters long.'}), 400

    if not user.check_password(current_password):
        return jsonify({'status': 'error', 'message': 'Current password does not match.'}), 400

    user.set_password(new_password)
    from app.extensions import db
    db.session.commit()

    return jsonify({
        'status': 'success',
        'message': 'Password has been updated successfully.'
    }), 200


@auth_bp.route('/my-profile', methods=['PUT'])
@jwt_required()
def update_my_profile():
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    from app.repositories.patient_repository import PatientRepository
    from app.crypto.aes_cipher import AESCipher
    from app.extensions import db

    user = UserRepository.get_by_id(user_id)
    if not user or not user.is_active:
        return jsonify({'status': 'error', 'message': 'User account is inactive or not found.'}), 401

    if not user.patient_id:
        return jsonify({'status': 'error', 'message': 'No patient demographic profile linked to this account.'}), 400

    patient = PatientRepository.get_by_id(user.patient_id)
    if not patient:
        return jsonify({'status': 'error', 'message': 'Linked patient record could not be found.'}), 404

    data = request.get_json() or {}
    if 'phone' in data:
        patient.phone_enc = AESCipher.encrypt(data['phone'])
    if 'address' in data:
        patient.address_enc = AESCipher.encrypt(data['address'])

    db.session.commit()

    return jsonify({
        'status': 'success',
        'message': 'Contact information updated securely.'
    }), 200


@auth_bp.route('/my-notifications', methods=['GET'])
@jwt_required()
def get_my_notifications():
    """
    Returns genuine patient-facing notifications derived from the authenticated
    patient's own appointments and health records, with persistent database read state.
    """
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    from app.models.appointment import Appointment
    from app.models.medical_record import MedicalRecord
    from app.models.notification_read import NotificationReadState
    from app.crypto.aes_cipher import AESCipher

    user = UserRepository.get_by_id(user_id)
    if not user or not user.is_active:
        return jsonify({'status': 'error', 'message': 'User not found.'}), 404

    read_keys = {
        r.notification_key
        for r in NotificationReadState.query.filter_by(user_id=user_id).all()
    }

    notifications = []
    seen_ids = set()

    if user.patient_id:
        patient_id = user.patient_id

        # 1. Appointment Events
        apts = Appointment.query.filter_by(patient_id=patient_id).order_by(Appointment.created_at.desc()).all()
        for apt in apts:
            doc = UserRepository.get_by_id(apt.doctor_id)
            doc_name = f"Dr. {doc.first_name} {doc.last_name}" if doc else "your doctor"
            date_str = apt.appointment_date.strftime("%b %d, %Y") if apt.appointment_date else "your scheduled date"

            if apt.status == Appointment.STATUS_SCHEDULED:
                nid = f"apt-sched-{apt.public_id}"
                title = 'Appointment Scheduled'
                msg = f"You have an upcoming appointment with {doc_name} on {date_str}."
                ts = apt.created_at.isoformat() if apt.created_at else None
                sev = 'info'
            elif apt.status == Appointment.STATUS_CANCELLED:
                nid = f"apt-canc-{apt.public_id}"
                title = 'Appointment Cancelled'
                msg = f"Your appointment with {doc_name} for {date_str} was cancelled."
                ts = apt.updated_at.isoformat() if apt.updated_at else (apt.created_at.isoformat() if apt.created_at else None)
                sev = 'warning'
            elif apt.status == Appointment.STATUS_COMPLETED:
                nid = f"apt-comp-{apt.public_id}"
                title = 'Appointment Completed'
                msg = f"Your appointment with {doc_name} on {date_str} has been completed."
                ts = apt.updated_at.isoformat() if apt.updated_at else (apt.created_at.isoformat() if apt.created_at else None)
                sev = 'success'
            else:
                continue

            if nid not in seen_ids:
                seen_ids.add(nid)
                notifications.append({
                    'id': nid,
                    'category': 'APPOINTMENT',
                    'type': apt.status,
                    'title': title,
                    'message': msg,
                    'timestamp': ts,
                    'severity': sev,
                    'is_read': nid in read_keys,
                    'link': '/patient-portal/appointments'
                })

        # 2. Health Record Events
        recs = MedicalRecord.query.filter_by(patient_id=patient_id).order_by(MedicalRecord.created_at.desc()).all()
        for rec in recs:
            nid = f"rec-{rec.public_id}"
            if nid in seen_ids:
                continue
            seen_ids.add(nid)
            doc = UserRepository.get_by_id(rec.doctor_id)
            doc_name = f"Dr. {doc.first_name} {doc.last_name}" if doc else "your clinician"
            disease = AESCipher.decrypt(rec.disease_enc) if rec.disease_enc else "Health Record"
            notifications.append({
                'id': nid,
                'category': 'CLINICAL',
                'type': 'NEW_RECORD',
                'title': 'New Health Record Added',
                'message': f"A health record for {disease} was added by {doc_name}.",
                'timestamp': rec.created_at.isoformat() if rec.created_at else None,
                'severity': 'primary',
                'is_read': nid in read_keys,
                'link': '/patient-portal/records'
            })

    # Sort notifications chronologically descending
    notifications.sort(key=lambda n: n.get('timestamp') or '', reverse=True)

    return jsonify({
        'status': 'success',
        'total': len(notifications),
        'data': notifications
    }), 200


@auth_bp.route('/my-notifications/read', methods=['POST'])
@jwt_required()
def mark_my_notifications_read():
    """Marks one or more notifications as read for the authenticated user."""
    user_id = int(get_jwt_identity())
    from app.extensions import db
    from app.models.notification_read import NotificationReadState

    data = request.get_json(silent=True) or {}
    ids = data.get('notification_ids') or []
    if data.get('notification_id'):
        ids = [data['notification_id']]

    if not ids:
        return jsonify({'status': 'error', 'message': 'notification_id or notification_ids is required.'}), 400

    existing = {
        r.notification_key
        for r in NotificationReadState.query.filter(
            NotificationReadState.user_id == user_id,
            NotificationReadState.notification_key.in_(ids)
        ).all()
    }
    for nid in set(ids):
        if nid and nid not in existing:
            db.session.add(NotificationReadState(user_id=user_id, notification_key=str(nid)[:120]))
    db.session.commit()

    return jsonify({'status': 'success', 'message': 'Notifications marked as read.'}), 200


@auth_bp.route('/my-notifications/unread', methods=['POST'])
@jwt_required()
def mark_my_notification_unread():
    """Marks a notification as unread for the authenticated user."""
    user_id = int(get_jwt_identity())
    from app.extensions import db
    from app.models.notification_read import NotificationReadState

    data = request.get_json(silent=True) or {}
    nid = data.get('notification_id')
    if not nid:
        return jsonify({'status': 'error', 'message': 'notification_id is required.'}), 400

    NotificationReadState.query.filter_by(user_id=user_id, notification_key=str(nid)[:120]).delete()
    db.session.commit()

    return jsonify({'status': 'success', 'message': 'Notification marked as unread.'}), 200
