from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.schemas.appointment_schema import AppointmentCreateSchema
from app.services.appointment_service import AppointmentService
from app.utils.rbac import roles_allowed
from app.utils.audit_decorator import audit_log
from app.models.role import Role
from app.models.appointment import Appointment

appointments_bp = Blueprint('appointments', __name__, url_prefix='/api/v1/appointments')
appointment_create_schema = AppointmentCreateSchema()


@appointments_bp.route('', methods=['POST'])
@jwt_required()
@roles_allowed(Role.ADMIN, Role.DOCTOR, Role.RECEPTIONIST)
@audit_log(action='CREATE_APPOINTMENT', require_purpose=False)
def create_appointment():
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    role_name = user.role.name if user and user.role else ''

    data = request.get_json() or {}
    errors = appointment_create_schema.validate(data)
    if errors:
        return jsonify({'status': 'error', 'errors': errors}), 400

    validated_data = appointment_create_schema.load(data)
    # If the creator is a DOCTOR, enforce appointment is for their own clinical schedule
    if role_name == Role.DOCTOR and user:
        if validated_data.get('doctor_public_id') and validated_data['doctor_public_id'] != user.public_id:
            return jsonify({'status': 'error', 'message': 'Doctors may only schedule appointments for their own clinical schedule.'}), 403
        validated_data['doctor_public_id'] = user.public_id

    apt = AppointmentService.create_appointment(validated_data)
    return jsonify({
        'status': 'success',
        'message': 'Appointment scheduled successfully.',
        'data': apt
    }), 201


@appointments_bp.route('', methods=['GET'])
@jwt_required()
@roles_allowed(Role.ADMIN, Role.DOCTOR, Role.NURSE, Role.RECEPTIONIST)
def list_appointments():
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    role_name = user.role.name if user and user.role else 'RECEPTIONIST'

    apts = AppointmentService.list_appointments(role_name=role_name, user_id=user_id)
    return jsonify({
        'status': 'success',
        'total': len(apts),
        'data': apts
    }), 200


@appointments_bp.route('/my-appointments', methods=['GET'])
@jwt_required()
@roles_allowed(Role.PATIENT)
@audit_log(action='PATIENT_VIEW_OWN_APPOINTMENTS', require_purpose=False)
def get_my_appointments():
    """
    Retrieves the authenticated patient's own scheduled and past appointments.
    Identity is derived strictly from get_jwt_identity() -> user.patient_id.
    """
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    if not user or not user.is_active or not user.patient_id:
        return jsonify({'status': 'success', 'total': 0, 'data': []}), 200

    from app.repositories.appointment_repository import AppointmentRepository
    apts = AppointmentRepository.get_by_patient_id(user.patient_id)
    formatted = [AppointmentService.format_appointment(a) for a in apts]
    return jsonify({
        'status': 'success',
        'total': len(formatted),
        'data': formatted
    }), 200


@appointments_bp.route('/my-appointments/<public_id>/cancel', methods=['PATCH'])
@jwt_required()
@roles_allowed(Role.PATIENT)
@audit_log(action='PATIENT_CANCEL_OWN_APPOINTMENT', require_purpose=False)
def cancel_my_appointment(public_id):
    """
    Allows a patient to cancel their own upcoming scheduled appointment.
    Verifies that the appointment belongs to the authenticated patient.
    """
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    if not user or not user.is_active or not user.patient_id:
        return jsonify({'status': 'error', 'message': 'Patient account not found.'}), 404

    from app.repositories.appointment_repository import AppointmentRepository
    apt = AppointmentRepository.get_by_public_id(public_id)
    if not apt or apt.patient_id != user.patient_id:
        return jsonify({'status': 'error', 'message': 'Appointment not found.'}), 404

    if apt.status == Appointment.STATUS_COMPLETED:
        return jsonify({'status': 'error', 'message': 'Completed appointments cannot be cancelled.'}), 400

    if apt.status == Appointment.STATUS_CANCELLED:
        return jsonify({'status': 'error', 'message': 'This appointment is already cancelled.'}), 400

    apt.status = Appointment.STATUS_CANCELLED
    from app.extensions import db
    db.session.commit()

    return jsonify({
        'status': 'success',
        'message': 'Appointment cancelled successfully.',
        'data': AppointmentService.format_appointment(apt)
    }), 200


@appointments_bp.route('/<public_id>', methods=['GET'])
@jwt_required()
@roles_allowed(Role.ADMIN, Role.DOCTOR, Role.NURSE, Role.RECEPTIONIST)
def get_appointment(public_id):
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    role_name = user.role.name if user and user.role else 'RECEPTIONIST'

    apt = AppointmentService.get_appointment_by_public_id(public_id, role_name=role_name, user_id=user_id)
    return jsonify({
        'status': 'success',
        'data': apt
    }), 200


@appointments_bp.route('/<public_id>/status', methods=['PATCH'])
@jwt_required()
@roles_allowed(Role.ADMIN, Role.DOCTOR, Role.RECEPTIONIST)
@audit_log(action='UPDATE_APPOINTMENT_STATUS', require_purpose=False)
def update_appointment_status(public_id):
    user_id = int(get_jwt_identity())
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(user_id)
    role_name = user.role.name if user and user.role else ''

    data = request.get_json() or {}
    status = data.get('status')
    if not status:
        return jsonify({'status': 'error', 'message': 'Status field is required.'}), 400

    if role_name == Role.RECEPTIONIST and status == 'COMPLETED':
        return jsonify({'status': 'error', 'message': 'Receptionists are not authorized to mark appointments as COMPLETED.'}), 403

    updated = AppointmentService.update_status(public_id, status, role_name=role_name, user_id=user_id)
    return jsonify({
        'status': 'success',
        'message': 'Appointment status updated.',
        'data': updated
    }), 200
