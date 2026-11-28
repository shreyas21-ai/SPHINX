from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.user import User
from app.models.role import Role
from app.services.emergency_access_service import EmergencyAccessService
from app.utils.rbac import roles_allowed
from app.utils.exceptions import BadRequestException

emergency_access_bp = Blueprint('emergency_access', __name__, url_prefix='/api/v1/emergency-access')


@emergency_access_bp.route('/activate', methods=['POST'])
@jwt_required()
@roles_allowed(Role.DOCTOR, Role.NURSE)
def activate_emergency_access():
    """
    Immediate Emergency Break-Glass Access activation for eligible clinical roles (DOCTOR, NURSE).
    Does NOT require justification, reason, or comment. Automatically records immutable audit log
    and triggers high-priority administrator security alert.
    """
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    role_name = user.role.name if user and user.role else 'UNKNOWN'

    data = request.get_json(silent=True) or {}
    patient_public_id = data.get('patient_public_id')
    if not patient_public_id:
        raise BadRequestException("patient_public_id is required to activate Emergency Break-Glass Access.")

    grant = EmergencyAccessService.activate(
        user_id=user_id,
        role_name=role_name,
        patient_public_id=patient_public_id,
        ip_address=request.remote_addr or request.headers.get('X-Forwarded-For', '127.0.0.1'),
        user_agent=request.user_agent.string if request.user_agent else 'Unknown'
    )
    return jsonify({
        'status': 'success',
        'message': 'Emergency Break-Glass Access activated. Automatic expiry enforced.',
        'data': grant
    }), 201


@emergency_access_bp.route('/status/<patient_public_id>', methods=['GET'])
@jwt_required()
def get_emergency_access_status(patient_public_id):
    """Returns whether the current user has an active Emergency Break-Glass grant for the given patient."""
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    role_name = user.role.name if user and user.role else 'UNKNOWN'

    status_data = EmergencyAccessService.get_status(user_id, role_name, patient_public_id)
    return jsonify({
        'status': 'success',
        'data': status_data
    }), 200


@emergency_access_bp.route('/active', methods=['GET'])
@jwt_required()
def list_active_emergency_access():
    """Lists all active non-expired Emergency Break-Glass grants for the current user."""
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    role_name = user.role.name if user and user.role else 'UNKNOWN'

    grants = EmergencyAccessService.list_active_grants_for_user(user_id, role_name)
    return jsonify({
        'status': 'success',
        'data': grants
    }), 200
