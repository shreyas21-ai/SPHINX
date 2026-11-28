from typing import List, Dict, Any, Tuple
from datetime import datetime, date, timedelta, timezone
from sqlalchemy import func, or_
from app.extensions import db
from app.models.audit_log import AuditLog
from app.utils.timezone import get_ist_day_bounds_utc, utcnow_naive, is_off_hours_ist


class AuditRepository:
    EMERGENCY_ACTIONS = {
        'EMERGENCY_BREAK_GLASS_ACTIVATED',
        'EMERGENCY_BREAK_GLASS_EXPIRED',
    }

    ACCESS_TYPE_ACTIONS = {
        'PATIENT_RECORDS': {
            'CREATE_MEDICAL_RECORD',
            'VIEW_MEDICAL_RECORD',
            'VIEW_PATIENT_MEDICAL_HISTORY',
            'DELETE_MEDICAL_RECORD',
            'PATIENT_VIEW_OWN_MEDICAL_RECORDS',
            'PATIENT_VIEW_OWN_RECORD_DETAIL',
            'SEARCHABLE_ENCRYPTION_QUERY',
            'SEARCH_MEDICAL_RECORDS',
            'DOWNLOAD_RECORDS',
            'EXPORT_RECORDS',
        },
        'PATIENT_INFORMATION': {
            'CREATE_PATIENT',
            'LIST_PATIENTS',
            'VIEW_PATIENT_DEMOGRAPHICS',
            'VIEW_PATIENT',
            'ASSIGN_DOCTOR_TO_PATIENT',
            'UPDATE_PATIENT',
            'DELETE_PATIENT',
        },
        'APPOINTMENTS': {
            'CREATE_APPOINTMENT',
            'PATIENT_VIEW_OWN_APPOINTMENTS',
            'PATIENT_CANCEL_OWN_APPOINTMENT',
            'UPDATE_APPOINTMENT_STATUS',
        },
        'BILLING': {
            'CREATE_BILLING_CLAIM',
            'VIEW_PATIENT_BILLING_CLAIMS',
            'VIEW_BILLING_CLAIM_DETAIL',
            'VIEW_PATIENT_INSURANCE',
            'UPSERT_PATIENT_INSURANCE',
            'CREATE_PRE_AUTHORIZATION',
            'UPDATE_PRE_AUTHORIZATION',
            'UPDATE_CLAIM_SETTLEMENT',
            'UPDATE_BILL_PAYMENT_STATUS',
            'PRINT_BILLING_STATEMENT',
            'PATIENT_VIEW_OWN_BILLS',
            'ADMIN_VIEW_BILLING_OVERVIEW',
        },
        'AUTHENTICATION': {
            'LOGIN',
            'LOGOUT',
            'LOGIN_FAILED',
            'LOGIN_FAILURE',
            'PASSWORD_RESET',
            'PASSWORD_CHANGE',
            'REGISTER',
        },
        'USER_MANAGEMENT': {
            'CREATE_USER',
            'UPDATE_USER',
            'UPDATE_USER_STATUS',
            'ACTIVATE_USER',
            'DEACTIVATE_USER',
        },
        'SECURITY_EVENTS': {
            'ACCESS_DENIED',
            'FORBIDDEN',
            'ACCOUNT_LOCKED',
            'SUSPICIOUS_ACTIVITY',
            'UNAUTHORIZED_ACCESS',
            'ACKNOWLEDGE_SECURITY_ALERT',
            'RESOLVE_SECURITY_ALERT',
        },
    }

    ACCESS_TYPE_LABELS = {
        'EMERGENCY_ACCESS': 'Emergency Access (Break-Glass)',
        'PATIENT_RECORDS': 'Patient Records',
        'PATIENT_INFORMATION': 'Patient Information',
        'APPOINTMENTS': 'Appointments',
        'BILLING': 'Billing',
        'AUTHENTICATION': 'Authentication',
        'USER_MANAGEMENT': 'User Management',
        'SECURITY_EVENTS': 'Security Events',
        'HISTORICAL_UNCLASSIFIED': 'Historical / Unclassified',
    }

    @classmethod
    def classify_access_type(cls, log: AuditLog) -> Tuple[str, str]:
        """Classifies an AuditLog entry into an operational Access Type without mutating history."""
        action = (log.action or '').upper()
        purpose = (log.purpose or '').upper()
        if purpose == 'EMERGENCY' or action in cls.EMERGENCY_ACTIONS:
            return 'EMERGENCY_ACCESS', cls.ACCESS_TYPE_LABELS['EMERGENCY_ACCESS']
        for code, actions in cls.ACCESS_TYPE_ACTIONS.items():
            if action in actions:
                return code, cls.ACCESS_TYPE_LABELS[code]
        return 'HISTORICAL_UNCLASSIFIED', cls.ACCESS_TYPE_LABELS['HISTORICAL_UNCLASSIFIED']

    @staticmethod
    def _parse_date_bound(date_str: str, is_end: bool = False) -> datetime:
        if not date_str:
            return None
        date_str = str(date_str).strip()
        if not date_str or date_str in ('null', 'undefined', 'ALL'):
            return None
        try:
            if 'T' in date_str:
                return datetime.fromisoformat(date_str)
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            return datetime.combine(dt.date(), datetime.max.time() if is_end else datetime.min.time())
        except Exception:
            return None

    @classmethod
    def _apply_filters(cls, query, user_role: str = None, purpose: str = None, access_type: str = None,
                       start_date: str = None, end_date: str = None, action: str = None):
        if user_role and user_role != 'ALL':
            query = query.filter(AuditLog.user_role == user_role)
        if purpose and purpose != 'ALL':
            query = query.filter(AuditLog.purpose == purpose)
        if access_type and access_type != 'ALL':
            if access_type == 'EMERGENCY_ACCESS':
                query = query.filter(or_(
                    AuditLog.purpose == 'EMERGENCY',
                    AuditLog.action.in_(cls.EMERGENCY_ACTIONS)
                ))
            elif access_type == 'NORMAL_ACCESS':
                query = query.filter(
                    or_(AuditLog.purpose.is_(None), AuditLog.purpose != 'EMERGENCY'),
                    AuditLog.action.notin_(cls.EMERGENCY_ACTIONS),
                    AuditLog.action.notin_(cls.ACCESS_TYPE_ACTIONS['SECURITY_EVENTS'])
                )
            elif access_type in cls.ACCESS_TYPE_ACTIONS:
                query = query.filter(AuditLog.action.in_(cls.ACCESS_TYPE_ACTIONS[access_type]))
        if action and action != 'ALL':
            query = query.filter(AuditLog.action.ilike(f'%{action}%'))
        start_dt = cls._parse_date_bound(start_date, is_end=False)
        if start_dt:
            query = query.filter(AuditLog.timestamp >= start_dt)
        end_dt = cls._parse_date_bound(end_date, is_end=True)
        if end_dt:
            query = query.filter(AuditLog.timestamp <= end_dt)
        return query

    @classmethod
    def get_logs(cls, page: int = 1, per_page: int = 50, user_role: str = None, purpose: str = None,
                 access_type: str = None, start_date: str = None, end_date: str = None,
                 action: str = None, sort_order: str = 'desc') -> List[AuditLog]:
        query = cls._apply_filters(
            AuditLog.query, user_role=user_role, purpose=purpose, access_type=access_type,
            start_date=start_date, end_date=end_date, action=action
        )
        if sort_order == 'asc':
            query = query.order_by(AuditLog.timestamp.asc())
        else:
            query = query.order_by(AuditLog.timestamp.desc())
        return query.paginate(page=page, per_page=per_page, error_out=False).items

    @classmethod
    def count_logs(cls, user_role: str = None, purpose: str = None, access_type: str = None,
                   start_date: str = None, end_date: str = None, action: str = None) -> int:
        query = cls._apply_filters(
            AuditLog.query, user_role=user_role, purpose=purpose, access_type=access_type,
            start_date=start_date, end_date=end_date, action=action
        )
        return query.count()

    @staticmethod
    def get_logs_by_user(user_id: int) -> List[AuditLog]:
        return AuditLog.query.filter_by(user_id=user_id).order_by(AuditLog.timestamp.desc()).all()

    @staticmethod
    def get_logs_by_patient(patient_id: int) -> List[AuditLog]:
        return AuditLog.query.filter_by(patient_id=patient_id).order_by(AuditLog.timestamp.desc()).all()

    @staticmethod
    def count_today_searches() -> int:
        start_utc, end_utc = get_ist_day_bounds_utc()
        return AuditLog.query.filter(
            AuditLog.action.like('%SEARCH%'),
            AuditLog.timestamp >= start_utc,
            AuditLog.timestamp <= end_utc
        ).count()

    @staticmethod
    def count_today_searches_for_user(user_id: int) -> int:
        start_utc, end_utc = get_ist_day_bounds_utc()
        return AuditLog.query.filter(
            AuditLog.user_id == user_id,
            AuditLog.action.like('%SEARCH%'),
            AuditLog.timestamp >= start_utc,
            AuditLog.timestamp <= end_utc
        ).count()

    @staticmethod
    def get_audit_summary() -> Dict[str, Any]:
        total_logs = AuditLog.query.count()
        start_utc, end_utc = get_ist_day_bounds_utc()
        today_logs = AuditLog.query.filter(
            AuditLog.timestamp >= start_utc,
            AuditLog.timestamp <= end_utc
        ).count()

        purpose_counts = db.session.query(
            AuditLog.purpose, func.count(AuditLog.id)
        ).group_by(AuditLog.purpose).all()

        role_counts = db.session.query(
            AuditLog.user_role, func.count(AuditLog.id)
        ).group_by(AuditLog.user_role).all()

        active_roles = {'ADMIN', 'DOCTOR', 'NURSE', 'RECEPTIONIST', 'PATIENT'}
        events_by_role = {}
        retired_role_events = 0
        for r, c in role_counts:
            if not c:
                continue
            role_name = str(r or 'ANONYMOUS')
            if role_name in active_roles:
                events_by_role[role_name] = int(c)
            else:
                retired_role_events += int(c)

        events_by_purpose = {str(p or 'UNSPECIFIED'): int(c) for p, c in purpose_counts if c > 0}
        emergency_access_events = events_by_purpose.get('EMERGENCY', 0)
        historical_events_by_purpose = {
            k: v for k, v in events_by_purpose.items() if k != 'EMERGENCY'
        }

        return {
            'total_audit_events': total_logs,
            'today_audit_events': today_logs,
            'events_by_purpose': events_by_purpose,
            'historical_events_by_purpose': historical_events_by_purpose,
            'emergency_access_events': emergency_access_events,
            'events_by_role': events_by_role,
            'retired_role_events': retired_role_events,
        }

    @staticmethod
    def get_off_hours_logins(off_hours_start: int = 20, off_hours_end: int = 7,
                             lookback_days: int = 1) -> List[AuditLog]:
        """
        Returns LOGIN audit events that occurred outside normal working hours in IST.
        Normal hours are off_hours_end (07:00 IST) to off_hours_start (20:00 IST).
        Events evaluated in Indian Standard Time (Asia/Kolkata).
        """
        cutoff = utcnow_naive() - timedelta(days=lookback_days)
        events = AuditLog.query.filter(
            AuditLog.action == 'LOGIN',
            AuditLog.timestamp >= cutoff
        ).all()
        flagged = []
        for e in events:
            h_utc = e.timestamp.hour
            is_off_utc = (h_utc >= off_hours_start or h_utc < off_hours_end)
            is_off_ist = is_off_hours_ist(e.timestamp, work_start_hour=off_hours_end, work_end_hour=off_hours_start)
            if is_off_utc or is_off_ist:
                flagged.append(e)
        return flagged

    @staticmethod
    def get_user_search_counts_today() -> dict:
        """Returns {user_id: search_count} for all users with searches today."""
        start_utc, end_utc = get_ist_day_bounds_utc()
        rows = db.session.query(
            AuditLog.user_id,
            func.count(AuditLog.id).label('cnt')
        ).filter(
            AuditLog.action.like('%SEARCH%'),
            AuditLog.timestamp >= start_utc,
            AuditLog.timestamp <= end_utc,
            AuditLog.user_id.isnot(None)
        ).group_by(AuditLog.user_id).all()
        return {row.user_id: row.cnt for row in rows}

    @staticmethod
    def get_user_activity_features(lookback_days: int = 30) -> Dict[int, Dict[str, Any]]:
        """
        Extracts multi-dimensional behavioral features per user from historical audit logs.
        Features genuinely supported by schema:
          - search_count: queries containing 'SEARCH'
          - access_frequency: total audit events in window
          - distinct_patients: count of unique patient_id touched
          - off_hours_count: events outside 07:00-20:00 IST
          - emergency_count: events with purpose == 'EMERGENCY'
        """
        cutoff = utcnow_naive() - timedelta(days=lookback_days)
        logs = AuditLog.query.filter(
            AuditLog.timestamp >= cutoff,
            AuditLog.user_id.isnot(None)
        ).all()

        features: Dict[int, Dict[str, Any]] = {}
        patient_sets: Dict[int, set] = {}

        for log in logs:
            uid = log.user_id
            if uid not in features:
                features[uid] = {
                    'search_count': 0,
                    'access_frequency': 0,
                    'distinct_patients': 0,
                    'off_hours_count': 0,
                    'emergency_count': 0,
                }
                patient_sets[uid] = set()

            feats = features[uid]
            feats['access_frequency'] += 1

            if log.action and 'SEARCH' in log.action.upper():
                feats['search_count'] += 1

            if log.patient_id is not None:
                patient_sets[uid].add(log.patient_id)

            h_utc = log.timestamp.hour
            is_off_utc = (h_utc >= 20 or h_utc < 7)
            if is_off_utc or is_off_hours_ist(log.timestamp):
                feats['off_hours_count'] += 1

            if log.purpose == 'EMERGENCY':
                feats['emergency_count'] += 1

        for uid, p_set in patient_sets.items():
            features[uid]['distinct_patients'] = len(p_set)

        return features

    @staticmethod
    def get_user_daily_activity_windows(lookback_days: int = 30) -> List[Dict[str, Any]]:
        """
        Extracts per-user daily behavioral windows from AuditLog records.
        Each (user_id, UTC date) is a distinct non-overlapping window with user_role
        for role-aware normalization and historical baseline modeling.
        """
        cutoff = utcnow_naive() - timedelta(days=lookback_days)
        logs = AuditLog.query.filter(
            AuditLog.timestamp >= cutoff,
            AuditLog.user_id.isnot(None)
        ).order_by(AuditLog.timestamp.asc()).all()

        windows: Dict[tuple, Dict[str, Any]] = {}
        patient_sets: Dict[tuple, set] = {}

        for log in logs:
            day_str = log.timestamp.strftime('%Y-%m-%d') if log.timestamp else 'unknown'
            key = (log.user_id, day_str)
            if key not in windows:
                windows[key] = {
                    'user_id': log.user_id,
                    'user_role': log.user_role or 'UNKNOWN',
                    'window_date': day_str,
                    'search_count': 0,
                    'access_frequency': 0,
                    'distinct_patients': 0,
                    'off_hours_count': 0,
                    'emergency_count': 0,
                }
                patient_sets[key] = set()

            w = windows[key]
            w['access_frequency'] += 1
            if log.action and 'SEARCH' in log.action.upper():
                w['search_count'] += 1
            if log.patient_id is not None:
                patient_sets[key].add(log.patient_id)
            h_utc = log.timestamp.hour
            if (h_utc >= 20 or h_utc < 7) or is_off_hours_ist(log.timestamp):
                w['off_hours_count'] += 1
            if log.purpose == 'EMERGENCY':
                w['emergency_count'] += 1

        for key, p_set in patient_sets.items():
            windows[key]['distinct_patients'] = len(p_set)

        return list(windows.values())

    @staticmethod
    def get_latest_audit_watermark() -> tuple:
        """Returns (max_audit_id, total_failed_logins) for cache invalidation."""
        from app.models.user import User
        max_id = db.session.query(func.max(AuditLog.id)).scalar() or 0
        failed_sum = db.session.query(func.coalesce(func.sum(User.failed_login_count), 0)).scalar() or 0
        return int(max_id), int(failed_sum)

    @staticmethod
    def get_mass_record_access_users(threshold: int = 15, lookback_hours: int = 24) -> Dict[int, Dict[str, Any]]:
        """
        Detects potential mass data extraction / harvesting by querying AuditLog for record
        and patient access events within lookback_hours.
        Returns a dict mapping user_id -> stats for users whose total_accesses >= threshold
        or distinct_patients >= threshold.
        """
        cutoff = utcnow_naive() - timedelta(hours=lookback_hours)
        record_actions = [
            'VIEW_MEDICAL_RECORD',
            'VIEW_PATIENT_MEDICAL_HISTORY',
            'SEARCH_MEDICAL_RECORDS',
            'VIEW_PATIENT',
            'DOWNLOAD_RECORDS',
            'EXPORT_RECORDS'
        ]
        logs = AuditLog.query.filter(
            AuditLog.timestamp >= cutoff,
            AuditLog.user_id.isnot(None),
            AuditLog.user_role != 'PATIENT',
            AuditLog.action.in_(record_actions)
        ).all()

        user_stats: Dict[int, Dict[str, Any]] = {}
        patient_sets: Dict[int, set] = {}

        for log in logs:
            uid = log.user_id
            if uid not in user_stats:
                user_stats[uid] = {
                    'total_accesses': 0,
                    'latest_timestamp': log.timestamp
                }
                patient_sets[uid] = set()

            user_stats[uid]['total_accesses'] += 1
            if log.patient_id is not None:
                patient_sets[uid].add(log.patient_id)
            if log.timestamp and log.timestamp > user_stats[uid]['latest_timestamp']:
                user_stats[uid]['latest_timestamp'] = log.timestamp

        flagged: Dict[int, Dict[str, Any]] = {}
        for uid, stats in user_stats.items():
            distinct_count = len(patient_sets.get(uid, set()))
            stats['distinct_patients'] = distinct_count
            if stats['total_accesses'] >= threshold or distinct_count >= threshold:
                flagged[uid] = stats

        return flagged

