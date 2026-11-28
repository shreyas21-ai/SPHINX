from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.activity_monitor_service import ActivityMonitorService
from app.utils.rbac import roles_allowed
from app.utils.audit_decorator import audit_log
from app.models.role import Role

activity_bp = Blueprint('activity', __name__, url_prefix='/api/v1/dashboard')


@activity_bp.route('/alerts', methods=['GET'])
@jwt_required()
@roles_allowed(Role.ADMIN)
def get_alerts():
    """
    Returns persistent & active security alerts derived from audit and user data.
    Accessible only to ADMIN role.
    Alerts contain no patient medical content, passwords, or encryption keys.
    """
    lookback_days = request.args.get('lookback_days', 30, type=int)
    lookback_days = max(1, min(lookback_days, 365))
    result = ActivityMonitorService.get_all_alerts(lookback_days=lookback_days)
    return jsonify({
        'status': 'success',
        'data': result
    }), 200


@activity_bp.route('/alerts/<public_id>/acknowledge', methods=['PATCH'])
@jwt_required()
@roles_allowed(Role.ADMIN)
@audit_log(action='ACKNOWLEDGE_SECURITY_ALERT', require_purpose=False)
def acknowledge_alert(public_id):
    admin_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    updated = ActivityMonitorService.acknowledge_alert(
        public_id, admin_user_id=admin_id, notes=data.get('notes')
    )
    return jsonify({
        'status': 'success',
        'message': 'Security alert acknowledged.',
        'data': updated
    }), 200


@activity_bp.route('/alerts/<public_id>/resolve', methods=['PATCH'])
@jwt_required()
@roles_allowed(Role.ADMIN)
@audit_log(action='RESOLVE_SECURITY_ALERT', require_purpose=False)
def resolve_alert(public_id):
    admin_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    updated = ActivityMonitorService.resolve_alert(
        public_id, admin_user_id=admin_id, notes=data.get('notes')
    )
    return jsonify({
        'status': 'success',
        'message': 'Security alert resolved.',
        'data': updated
    }), 200
