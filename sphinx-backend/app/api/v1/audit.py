from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.services.audit_service import AuditService
from app.utils.rbac import roles_allowed
from app.models.role import Role

audit_bp = Blueprint('audit', __name__, url_prefix='/api/v1/audit')


@audit_bp.route('/logs', methods=['GET'])
@jwt_required()
@roles_allowed(Role.ADMIN)
def get_audit_logs():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    user_role = request.args.get('user_role', None)
    purpose = request.args.get('purpose', None)
    access_type = request.args.get('access_type', None)
    action = request.args.get('action', None)
    sort_order = request.args.get('sort_order', 'desc')
    start_date = request.args.get('start_date') or request.args.get('date_from', None)
    end_date = request.args.get('end_date') or request.args.get('date_to', None)

    # Sanitize 'ALL' or blank string to None
    if user_role in ('ALL', '', 'null', 'undefined'):
        user_role = None
    if purpose in ('ALL', '', 'null', 'undefined'):
        purpose = None
    if access_type in ('ALL', '', 'null', 'undefined'):
        access_type = None
    if action in ('ALL', '', 'null', 'undefined'):
        action = None
    if sort_order not in ('asc', 'desc'):
        sort_order = 'desc'
    if start_date in ('', 'null', 'undefined'):
        start_date = None
    if end_date in ('', 'null', 'undefined'):
        end_date = None

    result = AuditService.list_logs(page=page, per_page=per_page, user_role=user_role, purpose=purpose,
                                    access_type=access_type, start_date=start_date, end_date=end_date,
                                    action=action, sort_order=sort_order)
    return jsonify({
        'status': 'success',
        'total': result['total'],
        'page': result['page'],
        'per_page': result['per_page'],
        'data': result['data']
    }), 200


@audit_bp.route('/summary', methods=['GET'])
@jwt_required()
@roles_allowed(Role.ADMIN)
def get_audit_summary():
    summary = AuditService.get_summary()
    return jsonify({
        'status': 'success',
        'data': summary
    }), 200
