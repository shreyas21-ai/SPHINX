from typing import List, Dict, Any
from app.repositories.audit_repository import AuditRepository
from app.models.user import User
from app.models.patient import Patient


class AuditService:
    @staticmethod
    def list_logs(page: int = 1, per_page: int = 50, user_role: str = None, purpose: str = None,
                  access_type: str = None, start_date: str = None, end_date: str = None,
                  action: str = None, sort_order: str = 'desc') -> Dict[str, Any]:
        logs = AuditRepository.get_logs(page=page, per_page=per_page, user_role=user_role, purpose=purpose,
                                        access_type=access_type, start_date=start_date, end_date=end_date,
                                        action=action, sort_order=sort_order)
        total = AuditRepository.count_logs(user_role=user_role, purpose=purpose, access_type=access_type,
                                           start_date=start_date, end_date=end_date, action=action)
        user_ids = {log.user_id for log in logs if log.user_id}
        users_map = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}
        patient_ids = {log.patient_id for log in logs if log.patient_id}
        patients_map = {p.id: p for p in Patient.query.filter(Patient.id.in_(patient_ids)).all()} if patient_ids else {}

        res = []
        for log in logs:
            user = users_map.get(log.user_id) if log.user_id else None
            user_name = f"{user.first_name} {user.last_name}".strip() if user else (f"User #{log.user_id}" if log.user_id else "System")
            patient = patients_map.get(log.patient_id) if log.patient_id else None
            access_type_code, access_type_label = AuditRepository.classify_access_type(log)
            res.append({
                'id': log.id,
                'user_id': log.user_id,
                'user_name': user_name,
                'user_role': log.user_role,
                'action': log.action,
                'patient_id': log.patient_id,
                'patient_public_id': patient.public_id if patient else None,
                'purpose': log.purpose,
                'access_type': access_type_code,
                'access_type_label': access_type_label,
                'ip_address': log.ip_address,
                'user_agent': log.user_agent,
                'timestamp': log.timestamp.isoformat()
            })
        return {
            'total': total,
            'page': page,
            'per_page': per_page,
            'data': res
        }

    @staticmethod
    def get_summary() -> Dict[str, Any]:
        return AuditRepository.get_audit_summary()
