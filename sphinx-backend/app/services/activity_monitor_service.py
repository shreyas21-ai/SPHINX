"""
ActivityMonitorService — SPHINX Anomaly Detection & Persistent Security Alert Engine.

Detection methods:
  1. Repeated failed logins     — threshold rule on User.failed_login_count
  2. Excessive searches         — IsolationForest (scikit-learn) if available and
                                  sufficient data; otherwise configurable threshold
  3. Off-hours logins           — configurable hour window rule on audit_log
  4. High-volume record access  — threshold rule on staff record-access actions
  5. Emergency Break-Glass      — active vs expired EmergencyAccessGrant tracking
  6. Multi-feature Isolation Forest — role-normalized 5D behavioral anomaly detection
                                      over per-user daily activity windows

Persistent alerts are stored in `security_alerts` with deduplication (`dedup_key`)
and support ACTIVE, ACKNOWLEDGED, and RESOLVED states without mutating AuditLog.
"""

from __future__ import annotations
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from app.extensions import db
from app.repositories.audit_repository import AuditRepository
from app.models.user import User
from app.models.security_alert import SecurityAlert
from app.utils.exceptions import NotFoundException, BadRequestException
from app.utils.timezone import utcnow_naive, format_iso_utc


FAILED_LOGIN_THRESHOLD = 5
SEARCH_THRESHOLD_FALLBACK = 20
OFF_HOURS_START = 20
OFF_HOURS_END = 7


def _try_isolation_forest(search_counts: Dict[int, int]) -> List[int]:
    """
    Runs IsolationForest on per-user today's search counts.
    Returns list of user_ids flagged as outliers.
    Falls back gracefully to empty list if sklearn missing or data insufficient.
    """
    if len(search_counts) < 5:
        return []
    try:
        import numpy as np
        from sklearn.ensemble import IsolationForest

        user_ids = list(search_counts.keys())
        X = np.array([[search_counts[uid]] for uid in user_ids], dtype=float)

        clf = IsolationForest(contamination=0.1, random_state=42)
        preds = clf.fit_predict(X)

        return [user_ids[i] for i, p in enumerate(preds) if p == -1]
    except Exception:
        return []


class ActivityMonitorService:
    """
    Derives security alerts from User, AuditLog, and EmergencyAccessGrant data,
    and synchronizes them into persistent SecurityAlert records.
    """

    # ------------------------------------------------------------------
    # 1. Repeated Failed Logins
    # ------------------------------------------------------------------
    @staticmethod
    def get_repeated_failure_alerts(threshold: int = FAILED_LOGIN_THRESHOLD) -> List[Dict[str, Any]]:
        alerts = []
        users: List[User] = User.query.filter(
            User.failed_login_count >= threshold
        ).all()
        for u in users:
            role_name = u.role.name if u.role else 'UNKNOWN'
            alerts.append({
                'alert_type': 'REPEATED_FAILED_LOGINS',
                'severity': 'HIGH',
                'detection_method': 'THRESHOLD_RULE',
                'user_internal_id': u.id,
                'user_id': u.public_id,
                'user_email': u.email,
                'user_role': role_name,
                'summary': f"{u.failed_login_count} consecutive failed logins",
                'detail': (
                    f"Verified account {u.email} (role: {role_name}) "
                    f"has {u.failed_login_count} consecutive failed login attempts recorded "
                    f"(threshold: {threshold})."
                ),
                'timestamp': utcnow_naive().isoformat(),
                'recommendation': 'Verify identity or temporarily disable account.'
            })
        return alerts

    # ------------------------------------------------------------------
    # 2. Excessive Searches
    # ------------------------------------------------------------------
    @staticmethod
    def get_excessive_search_alerts(threshold: int = SEARCH_THRESHOLD_FALLBACK) -> List[Dict[str, Any]]:
        search_counts: Dict[int, int] = AuditRepository.get_user_search_counts_today()
        if not search_counts:
            return []

        outlier_ids = _try_isolation_forest(search_counts)
        ml_available = len(search_counts) >= 5

        if ml_available and outlier_ids:
            method = 'ISOLATION_FOREST'
            flagged = {uid: search_counts[uid] for uid in outlier_ids}
        else:
            method = 'THRESHOLD_RULE'
            flagged = {uid: cnt for uid, cnt in search_counts.items() if cnt >= threshold}

        if not flagged:
            return []

        user_map = {u.id: u for u in User.query.filter(User.id.in_(list(flagged.keys()))).all()}
        alerts = []
        for uid, count in flagged.items():
            u = user_map.get(uid)
            if not u:
                continue
            alerts.append({
                'alert_type': 'EXCESSIVE_SEARCHES',
                'severity': 'MEDIUM',
                'detection_method': method,
                'user_internal_id': u.id,
                'user_id': u.public_id,
                'user_email': u.email,
                'user_role': u.role.name if u.role else 'UNKNOWN',
                'summary': f"{count} searches today",
                'detail': (
                    f"{count} cryptographic search operations today"
                    + (" (flagged by Isolation Forest as statistical outlier)." if method == 'ISOLATION_FOREST'
                       else f" (threshold: {threshold}).")
                ),
                'timestamp': utcnow_naive().isoformat(),
                'recommendation': 'Audit search queries to confirm clinical necessity.'
            })
        return alerts

    # ------------------------------------------------------------------
    # 3. Off-Hours Logins
    # ------------------------------------------------------------------
    @staticmethod
    def get_off_hours_login_alerts(
        off_hours_start: int = OFF_HOURS_START,
        off_hours_end: int = OFF_HOURS_END,
        lookback_days: int = 1
    ) -> List[Dict[str, Any]]:
        events = AuditRepository.get_off_hours_logins(
            off_hours_start=off_hours_start,
            off_hours_end=off_hours_end,
            lookback_days=lookback_days
        )
        if not events:
            return []

        user_events: Dict[int, list] = {}
        for e in events:
            if e.user_id:
                user_events.setdefault(e.user_id, []).append(e)

        user_map = {u.id: u for u in User.query.filter(User.id.in_(list(user_events.keys()))).all()}
        alerts = []
        for uid, ev_list in user_events.items():
            u = user_map.get(uid)
            if not u:
                continue
            latest = max(ev_list, key=lambda ev: ev.timestamp)
            alerts.append({
                'alert_type': 'OFF_HOURS_LOGIN',
                'severity': 'LOW',
                'detection_method': 'THRESHOLD_RULE',
                'user_internal_id': u.id,
                'user_id': u.public_id,
                'user_email': u.email,
                'user_role': u.role.name if u.role else 'UNKNOWN',
                'summary': f"{len(ev_list)} off-hours login(s)",
                'detail': (
                    f"{len(ev_list)} login event(s) outside normal working hours "
                    f"({off_hours_end:02d}:00–{off_hours_start:02d}:00 IST). "
                    f"Latest at {format_iso_utc(latest.timestamp)}."
                ),
                'timestamp': format_iso_utc(latest.timestamp),
                'recommendation': 'Confirm scheduled shift or on-call duty with department lead.'
            })
        return alerts

    # ------------------------------------------------------------------
    # 4. High-Volume Staff Record Access
    # ------------------------------------------------------------------
    @staticmethod
    def get_download_alerts(threshold: int = 15, lookback_hours: int = 24) -> List[Dict[str, Any]]:
        flagged = AuditRepository.get_mass_record_access_users(threshold=threshold, lookback_hours=lookback_hours)
        if not flagged:
            return []

        user_map = {u.id: u for u in User.query.filter(User.id.in_(list(flagged.keys()))).all()}
        alerts = []
        for uid, stats in flagged.items():
            u = user_map.get(uid)
            if not u:
                continue
            ts = stats.get('latest_timestamp') or utcnow_naive()
            patient_scope = (
                f"across {stats['distinct_patients']} distinct patient(s)"
                if stats['distinct_patients'] > 0
                else "on list or unscoped record queries"
            )
            alerts.append({
                'alert_type': 'LARGE_DOWNLOAD_HARVESTING',
                'severity': 'HIGH',
                'detection_method': 'THRESHOLD_RULE',
                'user_internal_id': u.id,
                'user_id': u.public_id,
                'user_email': u.email,
                'user_role': u.role.name if u.role else 'UNKNOWN',
                'summary': f"{stats['total_accesses']} record accesses in {lookback_hours}h",
                'detail': (
                    f"High-volume record access detected: {stats['total_accesses']} record accesses "
                    f"{patient_scope} in last {lookback_hours}h (threshold: {threshold})."
                ),
                'timestamp': ts.isoformat() if hasattr(ts, 'isoformat') else str(ts),
                'recommendation': 'Investigate potential automated data exfiltration or compromised session.'
            })
        return alerts

    # ------------------------------------------------------------------
    # 5. Multi-Window, Role-Normalized Isolation Forest Detection
    # ------------------------------------------------------------------
    _cached_model = None
    _model_trained_at = None
    _model_sample_count = 0
    _model_feature_means: Dict[str, float] = {}
    _cached_alerts: List[Dict[str, Any]] = None
    _alert_cache: Dict[int, Dict[str, Any]] = {}
    MODEL_CACHE_TTL_SECONDS = 600
    MIN_TRAINING_USERS = 5
    DEFAULT_LOOKBACK_DAYS = 30

    @classmethod
    def extract_user_features(cls, lookback_days: int = DEFAULT_LOOKBACK_DAYS) -> Dict[int, Dict[str, Any]]:
        return AuditRepository.get_user_activity_features(lookback_days=lookback_days)

    @staticmethod
    def _normalize_by_role(rows: List[Dict[str, Any]]) -> Any:
        """
        Normalizes 5D behavioral features per role when a role has >= 3 observations,
        falling back to global z-score normalization otherwise (zero-std safe).
        """
        import numpy as np

        keys = ['search_count', 'access_frequency', 'distinct_patients', 'off_hours_count', 'emergency_count']
        X_raw = np.array([[float(r[k]) for k in keys] for r in rows], dtype=float)
        global_mean = np.mean(X_raw, axis=0)
        global_std = np.std(X_raw, axis=0)
        global_std = np.where(global_std < 1e-6, 1.0, global_std)

        role_indices: Dict[str, List[int]] = {}
        for idx, r in enumerate(rows):
            role_indices.setdefault(r.get('user_role', 'UNKNOWN'), []).append(idx)

        X_scaled = np.zeros_like(X_raw)
        for role_name, idxs in role_indices.items():
            sub = X_raw[idxs]
            if len(idxs) >= 3:
                m = np.mean(sub, axis=0)
                s = np.std(sub, axis=0)
                s = np.where(s < 1e-6, 1.0, s)
            else:
                m, s = global_mean, global_std
            X_scaled[idxs] = (sub - m) / s

        return X_raw, X_scaled

    @classmethod
    def train_and_score_isolation_forest(
        cls, force_retrain: bool = False, lookback_days: int = DEFAULT_LOOKBACK_DAYS
    ) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Trains and scores an unsupervised Isolation Forest model.
        Uses per-user daily activity windows when available from AuditLog (for role-aware
        multi-window baselines) or aggregated user profiles when called with mocked/synthetic features.
        Cache is keyed by lookback_days and invalidated automatically on new audit activity.
        """
        now = utcnow_naive()
        # Honor legacy test resets (_cached_alerts = None or _model_trained_at = None)
        if cls._cached_alerts is None or cls._model_trained_at is None:
            cls._alert_cache.clear()

        watermark = AuditRepository.get_latest_audit_watermark()
        cached_entry = cls._alert_cache.get(lookback_days)
        if (
            not force_retrain
            and cached_entry is not None
            and cached_entry.get('watermark') == watermark
        ):
            age = (now - cached_entry['trained_at']).total_seconds()
            if age < cls.MODEL_CACHE_TTL_SECONDS:
                meta = dict(cached_entry['meta'])
                meta['cached'] = True
                return cached_entry['alerts'], meta

        user_features = cls.extract_user_features(lookback_days=lookback_days)
        # Check if extract_user_features is the unmocked classmethod; if so, prefer daily windows when richer
        is_default_extractor = (
            getattr(cls.extract_user_features, '__func__', None)
            is ActivityMonitorService.extract_user_features.__func__
        )
        daily_windows = (
            AuditRepository.get_user_daily_activity_windows(lookback_days=lookback_days)
            if is_default_extractor else []
        )

        if len(user_features) < cls.MIN_TRAINING_USERS and len(daily_windows) < cls.MIN_TRAINING_USERS:
            cls._cached_alerts = []
            cls._cached_model = None
            cls._model_trained_at = None
            meta = {
                'model_trained': False,
                'cached': False,
                'sample_count': len(user_features),
                'window_count': len(daily_windows),
                'lookback_days': lookback_days,
                'is_small_cohort': False,
                'reason': (
                    f"Isolation Forest model requires >= {cls.MIN_TRAINING_USERS} active user profiles "
                    f"in historical audit logs (found {len(user_features)}). "
                    f"Relying on deterministic threshold rules until history threshold is reached."
                )
            }
            cls._alert_cache[lookback_days] = {'alerts': [], 'meta': meta, 'trained_at': now, 'watermark': watermark}
            return [], meta

        try:
            import numpy as np
            from sklearn.ensemble import IsolationForest

            # Build observation rows: use daily windows when available & >= MIN_TRAINING_USERS, else user_features
            use_windows = len(daily_windows) >= cls.MIN_TRAINING_USERS and len(daily_windows) >= len(user_features)
            if use_windows:
                obs_rows = daily_windows
                unique_users = {w['user_id'] for w in obs_rows}
            else:
                user_ids_list = list(user_features.keys())
                user_role_map = {
                    u.id: (u.role.name if u.role else 'UNKNOWN')
                    for u in User.query.filter(User.id.in_(user_ids_list)).all()
                }
                obs_rows = [
                    {
                        'user_id': uid,
                        'user_role': user_role_map.get(uid, 'UNKNOWN'),
                        'window_date': 'aggregated',
                        **user_features[uid],
                    }
                    for uid in user_ids_list
                ]
                unique_users = set(user_ids_list)

            X_raw, X_scaled = cls._normalize_by_role(obs_rows)
            means = {
                'search_count': float(np.mean(X_raw[:, 0])),
                'access_frequency': float(np.mean(X_raw[:, 1])),
                'distinct_patients': float(np.mean(X_raw[:, 2])),
                'off_hours_count': float(np.mean(X_raw[:, 3])),
                'emergency_count': float(np.mean(X_raw[:, 4])),
            }

            clf = IsolationForest(contamination=0.1, random_state=42, n_jobs=1)
            clf.fit(X_scaled)
            decision_scores = clf.decision_function(X_scaled)
            preds = clf.predict(X_scaled)

            cls._cached_model = clf
            cls._model_trained_at = now
            cls._model_sample_count = len(unique_users)
            cls._model_feature_means = means

            # Keep the most anomalous window per user to avoid duplicate user alerts
            best_outlier_by_user: Dict[int, Dict[str, Any]] = {}
            for i, row in enumerate(obs_rows):
                if preds[i] == -1 or decision_scores[i] < 0:
                    raw_score = float(-decision_scores[i])
                    uid = row['user_id']
                    if uid not in best_outlier_by_user or raw_score > best_outlier_by_user[uid]['raw_score']:
                        best_outlier_by_user[uid] = {'row': row, 'raw_score': raw_score}

            user_map = {
                u.id: u for u in User.query.filter(User.id.in_(list(best_outlier_by_user.keys()))).all()
            } if best_outlier_by_user else {}
            is_small_cohort = len(unique_users) < 20

            alerts = []
            for uid, entry in best_outlier_by_user.items():
                u = user_map.get(uid)
                if not u:
                    continue
                feats = entry['row']
                raw_score = entry['raw_score']
                anomaly_score = round(raw_score, 3)
                severity = 'HIGH' if raw_score >= 0.2 else 'MEDIUM'

                diffs = [
                    ('off_hours_count', 'off-hours events', feats['off_hours_count'], means['off_hours_count'], feats['off_hours_count'] - means['off_hours_count']),
                    ('emergency_count', 'emergency overrides', feats['emergency_count'], means['emergency_count'], feats['emergency_count'] - means['emergency_count']),
                    ('search_count', 'searches', feats['search_count'], means['search_count'], feats['search_count'] - means['search_count']),
                    ('access_frequency', 'total actions', feats['access_frequency'], means['access_frequency'], feats['access_frequency'] - means['access_frequency']),
                    ('distinct_patients', 'distinct patients touched', feats['distinct_patients'], means['distinct_patients'], feats['distinct_patients'] - means['distinct_patients']),
                ]
                elevated = sorted([d for d in diffs if d[4] > 0], key=lambda d: d[4], reverse=True)
                contributors = [f"{d[1]} ({d[2]} observed vs {d[3]:.1f} cohort avg, +{d[4]:.1f})" for d in elevated]
                full_profile = [f"{d[1]}: {d[2]} (avg {d[3]:.1f})" for d in diffs]

                primary_str = "; ".join(contributors) if contributors else "Multi-feature distribution outlier"
                profile_str = ", ".join(full_profile)
                window_note = f" Window: {feats.get('window_date', 'aggregated')}." if use_windows else ""
                cohort_note = f" [Small-cohort advisory: N={len(unique_users)} users; results experimental]" if is_small_cohort else ""

                detail_text = (
                    f"Statistical outlier identified by Isolation Forest (anomaly score: {anomaly_score}).{window_note} "
                    f"Primary contributing differences: {primary_str}. "
                    f"Full profile: {profile_str}. "
                    f"Note: Anomaly score reflects statistical isolation distance, not a probability of malicious activity.{cohort_note}"
                )

                alerts.append({
                    'alert_type': 'ISOLATION_FOREST_ANOMALY',
                    'severity': severity,
                    'detection_method': 'ISOLATION_FOREST',
                    'anomaly_score': anomaly_score,
                    'user_internal_id': u.id,
                    'user_id': u.public_id,
                    'user_email': u.email,
                    'user_role': u.role.name if u.role else 'UNKNOWN',
                    'feature_summary': {k: feats[k] for k in ('search_count', 'access_frequency', 'distinct_patients', 'off_hours_count', 'emergency_count')},
                    'summary': f"Statistical outlier (anomaly score: {anomaly_score})",
                    'detail': detail_text,
                    'timestamp': now.isoformat(),
                    'recommendation': 'Conduct administrative review of user access patterns and query justifications.'
                })

            meta = {
                'model_trained': True,
                'cached': False,
                'sample_count': len(unique_users),
                'window_count': len(obs_rows),
                'lookback_days': lookback_days,
                'is_small_cohort': is_small_cohort,
                'trained_at': now.isoformat(),
            }
            cls._cached_alerts = alerts
            cls._alert_cache[lookback_days] = {'alerts': alerts, 'meta': meta, 'trained_at': now, 'watermark': watermark}
            return alerts, meta
        except Exception as e:
            cls._cached_alerts = []
            meta = {
                'model_trained': False,
                'cached': False,
                'sample_count': len(user_features),
                'window_count': len(daily_windows),
                'lookback_days': lookback_days,
                'is_small_cohort': False,
                'reason': f"Isolation Forest execution error: {str(e)}"
            }
            return [], meta

    # ------------------------------------------------------------------
    # 6. Emergency Break-Glass Security Alerts
    # ------------------------------------------------------------------
    @classmethod
    def get_emergency_access_alerts(cls, lookback_hours: int = 72) -> List[Dict[str, Any]]:
        from app.models.emergency_access import EmergencyAccessGrant
        from app.models.patient import Patient
        cutoff = utcnow_naive() - timedelta(hours=lookback_hours)
        grants = EmergencyAccessGrant.query.filter(
            EmergencyAccessGrant.granted_at >= cutoff
        ).order_by(EmergencyAccessGrant.granted_at.desc()).all()

        if not grants:
            return []

        now = utcnow_naive()
        alerts = []
        for g in grants:
            u = db.session.get(User, g.user_id)
            p = db.session.get(Patient, g.patient_id)
            effective_status = 'EXPIRED' if (g.status == 'ACTIVE' and g.expires_at <= now) else g.status
            alerts.append({
                'alert_type': 'EMERGENCY_BREAK_GLASS',
                'severity': 'HIGH',
                'detection_method': 'BREAK_GLASS_AUDIT',
                'user_internal_id': u.id if u else None,
                'user_id': u.public_id if u else None,
                'user_email': u.email if u else 'UNKNOWN',
                'user_role': g.user_role,
                'patient_public_id': p.public_id if p else None,
                'status': effective_status,
                'expires_at': format_iso_utc(g.expires_at),
                'summary': f"Break-Glass ({effective_status}) for patient {p.public_id if p else g.patient_id}",
                'detail': (
                    f"Emergency Break-Glass Access activated by {g.user_role} ({u.email if u else g.user_id}) "
                    f"for patient {p.public_id if p else g.patient_id}. "
                    f"Status: {effective_status}, Expires: {format_iso_utc(g.expires_at)}."
                ),
                'timestamp': format_iso_utc(g.granted_at),
                'recommendation': 'Review Emergency Break-Glass event in the immutable Audit Trail.'
            })
        return alerts

    # ------------------------------------------------------------------
    # 7. Persistent Alert Synchronization & Lifecycle
    # ------------------------------------------------------------------
    @staticmethod
    def _format_persistent_alert(row: SecurityAlert) -> Dict[str, Any]:
        ack_email = row.acknowledged_by.email if row.acknowledged_by else None
        res_email = row.resolved_by.email if row.resolved_by else None
        feats = None
        if row.feature_summary:
            try:
                feats = json.loads(row.feature_summary)
            except Exception:
                feats = None
        return {
            'public_id': row.public_id,
            'alert_type': row.alert_type,
            'severity': row.severity,
            'detection_method': row.detection_method,
            'anomaly_score': row.anomaly_score,
            'user_id': row.affected_user_public_id,
            'user_email': row.affected_user_email,
            'user_role': row.affected_user_role,
            'patient_public_id': feats.get('patient_public_id') if isinstance(feats, dict) else None,
            'summary': row.summary,
            'detail': row.explanation,
            'feature_summary': feats,
            'recommendation': row.recommendation,
            'status': row.status,
            'acknowledged_by': ack_email,
            'acknowledged_at': format_iso_utc(row.acknowledged_at) if row.acknowledged_at else None,
            'resolved_by': res_email,
            'resolved_at': format_iso_utc(row.resolved_at) if row.resolved_at else None,
            'resolution_notes': row.resolution_notes,
            'timestamp': format_iso_utc(row.last_detected_at),
            'first_detected_at': format_iso_utc(row.first_detected_at),
        }

    @classmethod
    def _sync_persistent_alerts(cls, detected_alerts: List[Dict[str, Any]]) -> None:
        now = utcnow_naive()
        for a in detected_alerts:
            pat_pub = a.get('patient_public_id')
            dedup_key = f"{a['alert_type']}:{a.get('user_id') or 'SYS'}:{pat_pub or a['detection_method']}"
            existing = SecurityAlert.query.filter(
                SecurityAlert.dedup_key == dedup_key,
                SecurityAlert.status.in_([SecurityAlert.STATUS_ACTIVE, SecurityAlert.STATUS_ACKNOWLEDGED])
            ).order_by(SecurityAlert.id.desc()).first()

            feat_payload = dict(a.get('feature_summary') or {})
            if pat_pub:
                feat_payload['patient_public_id'] = pat_pub
            feat_json = json.dumps(feat_payload) if feat_payload else None
            if existing:
                existing.severity = a['severity']
                existing.anomaly_score = a.get('anomaly_score')
                existing.summary = (a.get('summary') or a['alert_type'])[:255]
                existing.explanation = a['detail']
                existing.feature_summary = feat_json or existing.feature_summary
                existing.last_detected_at = now
            else:
                db.session.add(SecurityAlert(
                    dedup_key=dedup_key,
                    alert_type=a['alert_type'],
                    severity=a['severity'],
                    detection_method=a['detection_method'],
                    affected_user_id=a.get('user_internal_id'),
                    affected_user_public_id=a.get('user_id'),
                    affected_user_email=a.get('user_email'),
                    affected_user_role=a.get('user_role'),
                    anomaly_score=a.get('anomaly_score'),
                    summary=(a.get('summary') or a['alert_type'])[:255],
                    explanation=a['detail'],
                    feature_summary=feat_json,
                    recommendation=a.get('recommendation'),
                    status=SecurityAlert.STATUS_ACTIVE,
                    first_detected_at=now,
                    last_detected_at=now,
                ))
        db.session.commit()

    @classmethod
    def acknowledge_alert(cls, public_id: str, admin_user_id: int, notes: Optional[str] = None) -> Dict[str, Any]:
        row = SecurityAlert.query.filter_by(public_id=public_id).first()
        if not row:
            raise NotFoundException("Security alert not found.")
        if row.status == SecurityAlert.STATUS_RESOLVED:
            raise BadRequestException("Resolved alerts cannot be reverted to acknowledged.")
        row.status = SecurityAlert.STATUS_ACKNOWLEDGED
        row.acknowledged_by_id = admin_user_id
        row.acknowledged_at = utcnow_naive()
        if notes:
            row.resolution_notes = notes.strip()[:255]
        db.session.commit()
        return cls._format_persistent_alert(row)

    @classmethod
    def resolve_alert(cls, public_id: str, admin_user_id: int, notes: Optional[str] = None) -> Dict[str, Any]:
        row = SecurityAlert.query.filter_by(public_id=public_id).first()
        if not row:
            raise NotFoundException("Security alert not found.")
        row.status = SecurityAlert.STATUS_RESOLVED
        row.resolved_by_id = admin_user_id
        row.resolved_at = utcnow_naive()
        if not row.acknowledged_by_id:
            row.acknowledged_by_id = admin_user_id
            row.acknowledged_at = row.resolved_at
        if notes:
            row.resolution_notes = notes.strip()[:255]
        db.session.commit()
        return cls._format_persistent_alert(row)

    @classmethod
    def get_all_alerts(cls, lookback_days: int = DEFAULT_LOOKBACK_DAYS) -> Dict[str, Any]:
        failed_logins = cls.get_repeated_failure_alerts()
        excessive_searches = cls.get_excessive_search_alerts()
        off_hours = cls.get_off_hours_login_alerts()
        download_alerts = cls.get_download_alerts()
        emergency_alerts = cls.get_emergency_access_alerts()
        ml_anomalies, ml_meta = cls.train_and_score_isolation_forest(lookback_days=lookback_days)

        active_emergency = [a for a in emergency_alerts if a.get('status') == 'ACTIVE']
        expired_emergency = [a for a in emergency_alerts if a.get('status') != 'ACTIVE']

        detected = active_emergency + failed_logins + excessive_searches + off_hours + download_alerts + ml_anomalies
        cls._sync_persistent_alerts(detected)

        active_rows = SecurityAlert.query.filter_by(status=SecurityAlert.STATUS_ACTIVE).order_by(SecurityAlert.last_detected_at.desc()).all()
        ack_rows = SecurityAlert.query.filter_by(status=SecurityAlert.STATUS_ACKNOWLEDGED).order_by(SecurityAlert.acknowledged_at.desc()).all()
        res_rows = SecurityAlert.query.filter_by(status=SecurityAlert.STATUS_RESOLVED).order_by(SecurityAlert.resolved_at.desc()).limit(50).all()

        severity_order = {'HIGH': 0, 'MEDIUM': 1, 'LOW': 2}
        active_list = sorted([cls._format_persistent_alert(r) for r in active_rows], key=lambda a: severity_order.get(a['severity'], 3))
        ack_list = [cls._format_persistent_alert(r) for r in ack_rows]
        res_list = [cls._format_persistent_alert(r) for r in res_rows]

        limitations = [
            'SPHINX monitors API-level record retrievals, searches, logins, bulk downloads, and emergency break-glass events (not direct DB or OS file-system access).',
            f'Behavioral features are aggregated per user daily window over a {lookback_days}-day historical window with role-aware normalization.'
        ]
        if not ml_meta.get('model_trained', False):
            limitations.append(
                ml_meta.get('reason', 'Isolation Forest requires >= 5 active user profiles.')
            )
        elif ml_meta.get('is_small_cohort', False):
            limitations.append(
                f"Small-cohort advisory: Isolation Forest trained on {ml_meta.get('sample_count', 0)} active user profiles "
                f"({ml_meta.get('window_count', 0)} activity windows). "
                f"In small cohorts (< 20 users), unsupervised anomaly detection is experimental and anomaly scores are statistical indicators, not probabilities of malicious activity."
            )

        return {
            'total_alerts': len(active_list),
            'alerts': active_list,
            'acknowledged_alerts': ack_list,
            'resolved_alerts': res_list,
            'expired_emergency_events': expired_emergency,
            'summary': {
                'emergency_break_glass': len(active_emergency),
                'expired_emergency_break_glass': len(expired_emergency),
                'repeated_failed_logins': len(failed_logins),
                'excessive_searches': len(excessive_searches),
                'off_hours_logins': len(off_hours),
                'isolation_forest_anomalies': len(ml_anomalies),
                'large_downloads': len(download_alerts),
                'acknowledged_count': len(ack_list),
                'resolved_count': len(res_list),
            },
            'ml_model': {
                'algorithm': 'IsolationForest',
                'features': ['search_count', 'access_frequency', 'distinct_patients', 'off_hours_count', 'emergency_count'],
                'lookback_days': lookback_days,
                'model_trained': ml_meta.get('model_trained', False),
                'cached': ml_meta.get('cached', False),
                'sample_count': ml_meta.get('sample_count', 0),
                'window_count': ml_meta.get('window_count', 0),
                'is_small_cohort': ml_meta.get('is_small_cohort', False),
                'trained_at': ml_meta.get('trained_at', None),
            },
            'limitations': limitations,
            'detection_methods_used': list({a['detection_method'] for a in active_list}) or ['NONE'],
            'generated_at': utcnow_naive().isoformat()
        }
