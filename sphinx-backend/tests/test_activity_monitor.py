"""
Focused tests for Activity Monitoring (Requirement 8).

Tests:
  1. Failed login counter increments on bad password.
  2. Counter resets on successful login.
  3. Repeated-failure alert fires at threshold.
  4. Excessive-search alert fires above threshold (threshold-rule path).
  5. Off-hours login alert fires for an event logged at an off-hours timestamp.
  6. Alert endpoint returns 403 for non-admin users.
  7. Alert endpoint returns 200 with expected structure for admin users.
  8. Download alerts stub returns empty list and limitation notice.

No patient medical content, passwords, or encryption keys appear in assertions.
"""
import pytest
from datetime import datetime, timedelta, timezone
from flask_jwt_extended import create_access_token
from app.models.role import Role
from app.models.user import User
from app.models.audit_log import AuditLog
from app.extensions import db
from app.services.activity_monitor_service import ActivityMonitorService
from app.services.auth_service import AuthService


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope='module')
def monitor_users(app):
    """Create an admin, a doctor, and a nurse used across all monitoring tests."""
    with app.app_context():
        roles = {r.name: r.id for r in Role.query.all()}
        users = {}
        specs = [
            ('mon_admin@sphinx.test', 'Admin', Role.ADMIN),
            ('mon_doctor@sphinx.test', 'Doctor', Role.DOCTOR),
            ('mon_nurse@sphinx.test', 'Nurse', Role.NURSE),
        ]
        for email, fname, rname in specs:
            u = User.query.filter_by(email=email).first()
            if not u:
                u = User(email=email, first_name=fname, last_name='Monitor',
                         role_id=roles[rname])
                u.set_password('MonPass123!')
                db.session.add(u)
            db.session.commit()
            users[rname] = User.query.filter_by(email=email).first().id
        return users


@pytest.fixture(scope='module')
def admin_token_monitor(app, monitor_users):
    with app.app_context():
        return create_access_token(identity=str(monitor_users[Role.ADMIN]))


@pytest.fixture(scope='module')
def doctor_token_monitor(app, monitor_users):
    with app.app_context():
        return create_access_token(identity=str(monitor_users[Role.DOCTOR]))


# ---------------------------------------------------------------------------
# 1. Failed login counter increments on wrong password
# ---------------------------------------------------------------------------

def test_failed_login_increments_counter(app, monitor_users):
    with app.app_context():
        user = db.session.get(User, monitor_users[Role.DOCTOR])
        initial = user.failed_login_count or 0

        # Attempt login with wrong password — expect UnauthorizedException
        from app.utils.exceptions import UnauthorizedException
        try:
            AuthService.authenticate_user(user.email, 'WRONG_PASSWORD_XYZ')
        except UnauthorizedException:
            pass  # expected

        # Re-fetch from DB to see committed value
        db.session.expire_all()
        user_after = db.session.get(User, monitor_users[Role.DOCTOR])
        assert user_after.failed_login_count == initial + 1, (
            f"Expected {initial + 1}, got {user_after.failed_login_count}"
        )


# ---------------------------------------------------------------------------
# 2. Counter resets on successful login
# ---------------------------------------------------------------------------

def test_successful_login_resets_counter(app, monitor_users):
    with app.app_context():
        user = db.session.get(User, monitor_users[Role.DOCTOR])
        # Manually set a non-zero counter
        user.failed_login_count = 4
        db.session.commit()

        # Successful login
        AuthService.authenticate_user(user.email, 'MonPass123!')

        db.session.expire_all()
        user_after = db.session.get(User, monitor_users[Role.DOCTOR])
        assert user_after.failed_login_count == 0
        assert user_after.last_login_at is not None


# ---------------------------------------------------------------------------
# 3. Repeated-failure alert fires when counter >= threshold
# ---------------------------------------------------------------------------

def test_repeated_failure_alert_at_threshold(app, monitor_users):
    with app.app_context():
        user = db.session.get(User, monitor_users[Role.DOCTOR])
        user.failed_login_count = 5        # exactly at default threshold
        db.session.commit()

        alerts = ActivityMonitorService.get_repeated_failure_alerts(threshold=5)
        matching = [a for a in alerts if a['user_email'] == user.email]
        assert len(matching) == 1, f"Expected 1 alert, got {len(matching)}"
        alert = matching[0]
        assert alert['alert_type'] == 'REPEATED_FAILED_LOGINS'
        assert alert['severity'] == 'HIGH'
        assert alert['detection_method'] == 'THRESHOLD_RULE'
        # Must not expose internal DB id or passwords
        assert 'password' not in str(alert).lower()
        # Clean up
        user.failed_login_count = 0
        db.session.commit()


# ---------------------------------------------------------------------------
# 4. Excessive-search alert fires above threshold (threshold-rule path)
# ---------------------------------------------------------------------------

def test_excessive_search_alert_threshold(app, monitor_users):
    with app.app_context():
        doctor_id = monitor_users[Role.DOCTOR]
        # Inject fake SEARCH audit entries for today
        for _ in range(25):
            log = AuditLog(
                user_id=doctor_id,
                user_role=Role.DOCTOR,
                action='HMAC_SEARCH',
                purpose='TREATMENT',
                ip_address='127.0.0.1',
                user_agent='pytest'
            )
            db.session.add(log)
        db.session.commit()

        alerts = ActivityMonitorService.get_excessive_search_alerts(threshold=20)
        doctor_user = db.session.get(User, doctor_id)
        matching = [a for a in alerts if a['user_email'] == doctor_user.email]
        assert len(matching) >= 1, f"Expected >=1 alert, got {len(matching)}"
        assert matching[0]['alert_type'] == 'EXCESSIVE_SEARCHES'
        assert matching[0]['severity'] == 'MEDIUM'
        assert matching[0]['detection_method'] in ('THRESHOLD_RULE', 'ISOLATION_FOREST')


# ---------------------------------------------------------------------------
# 5. Off-hours login alert fires for events at unusual hours
# ---------------------------------------------------------------------------

def test_off_hours_login_alert(app, monitor_users):
    with app.app_context():
        nurse_id = monitor_users[Role.NURSE]
        # Inject a LOGIN audit event timestamped at 03:00 UTC (off-hours)
        off_hours_ts = datetime.now(timezone.utc).replace(tzinfo=None).replace(hour=3, minute=0, second=0, microsecond=0)
        log = AuditLog(
            user_id=nurse_id,
            user_role=Role.NURSE,
            action='LOGIN',
            purpose='GENERAL',
            ip_address='10.0.0.5',
            user_agent='pytest',
            timestamp=off_hours_ts
        )
        db.session.add(log)
        db.session.commit()

        alerts = ActivityMonitorService.get_off_hours_login_alerts()
        nurse_user = db.session.get(User, nurse_id)
        matching = [a for a in alerts if a['user_email'] == nurse_user.email]
        assert len(matching) >= 1, f"Expected >=1 off-hours alert, got {len(matching)}"
        assert matching[0]['alert_type'] == 'OFF_HOURS_LOGIN'
        assert matching[0]['severity'] == 'LOW'


# ---------------------------------------------------------------------------
# 6. Alert endpoint: non-admin receives 403
# ---------------------------------------------------------------------------

def test_alerts_endpoint_blocks_non_admin(client, doctor_token_monitor):
    res = client.get(
        '/api/v1/dashboard/alerts',
        headers={'Authorization': f'Bearer {doctor_token_monitor}'}
    )
    assert res.status_code == 403, f"Expected 403, got {res.status_code}"


# ---------------------------------------------------------------------------
# 7. Alert endpoint: admin receives 200 with expected structure
# ---------------------------------------------------------------------------

def test_alerts_endpoint_admin_success(client, admin_token_monitor):
    res = client.get(
        '/api/v1/dashboard/alerts',
        headers={'Authorization': f'Bearer {admin_token_monitor}'}
    )
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    data = res.get_json()
    assert data['status'] == 'success'
    payload = data['data']
    assert 'total_alerts' in payload
    assert 'alerts' in payload
    assert 'summary' in payload
    assert 'limitations' in payload
    assert 'generated_at' in payload
    # Verify large_downloads stub is present with zero count
    assert payload['summary']['large_downloads'] == 0


# ---------------------------------------------------------------------------
# 8. Download alert stub returns empty list and limitation notice
# ---------------------------------------------------------------------------

def test_download_alerts_stub(app):
    with app.app_context():
        alerts = ActivityMonitorService.get_download_alerts()
        assert alerts == [], "Expected empty list when no users exceed extraction threshold"

    # Verify get_all_alerts reports the limitation / monitoring status
    with app.app_context():
        result = ActivityMonitorService.get_all_alerts()
        assert any('download' in lim.lower() for lim in result['limitations'])


def test_mass_record_extraction_and_download_alert(app, monitor_users):
    """
    Verifies that when a user accesses or retrieves an excessive number of records
    (>= threshold) in the lookback window, ActivityMonitorService flags them with
    a HIGH severity LARGE_DOWNLOAD_HARVESTING alert.
    """
    with app.app_context():
        doctor_id = monitor_users[Role.DOCTOR]
        # Inject 16 record access events for doctor in the last 2 hours
        now_ts = datetime.now(timezone.utc).replace(tzinfo=None)
        for i in range(16):
            log = AuditLog(
                user_id=doctor_id,
                user_role=Role.DOCTOR,
                action='VIEW_MEDICAL_RECORD',
                purpose='TREATMENT',
                patient_id=None,
                ip_address='10.0.0.12',
                user_agent='pytest',
                timestamp=now_ts - timedelta(minutes=i * 2)
            )
            db.session.add(log)
        db.session.commit()

        alerts = ActivityMonitorService.get_download_alerts(threshold=15, lookback_hours=24)
        doc_alerts = [a for a in alerts if a['user_email'] == 'mon_doctor@sphinx.test']
        assert len(doc_alerts) == 1
        alert = doc_alerts[0]
        assert alert['alert_type'] == 'LARGE_DOWNLOAD_HARVESTING'
        assert alert['severity'] == 'HIGH'
        assert alert['detection_method'] == 'THRESHOLD_RULE'
        assert 'High-volume record access detected' in alert['detail']
        assert '0 distinct' not in alert['detail']


def test_patient_self_view_excluded_from_mass_harvesting(app, monitor_users):
    """Patient viewing own records repeatedly must not trigger staff mass-harvesting alerts."""
    with app.app_context():
        roles = {r.name: r.id for r in Role.query.all()}
        p_user = User.query.filter_by(email='mon_patient@sphinx.test').first()
        if not p_user:
            p_user = User(email='mon_patient@sphinx.test', first_name='Pat', last_name='Monitor',
                          role_id=roles[Role.PATIENT])
            p_user.set_password('MonPass123!')
            db.session.add(p_user)
            db.session.commit()
        now_ts = datetime.now(timezone.utc).replace(tzinfo=None)
        for i in range(20):
            db.session.add(AuditLog(
                user_id=p_user.id,
                user_role=Role.PATIENT,
                action='PATIENT_VIEW_OWN_MEDICAL_RECORDS',
                purpose='STANDARD',
                patient_id=None,
                ip_address='10.0.0.15',
                user_agent='pytest',
                timestamp=now_ts - timedelta(minutes=i)
            ))
        db.session.commit()
        alerts = ActivityMonitorService.get_download_alerts(threshold=15, lookback_hours=24)
        assert not any(a['user_email'] == 'mon_patient@sphinx.test' for a in alerts)


def test_audit_summary_excludes_retired_roles_and_separates_emergency(app, monitor_users):
    """Audit summary excludes retired INSURANCE_OFFICER from active roles while preserving DB rows."""
    from app.repositories.audit_repository import AuditRepository
    with app.app_context():
        db.session.add(AuditLog(
            user_id=monitor_users[Role.DOCTOR],
            user_role='INSURANCE_OFFICER',
            action='VIEW_BILLING',
            purpose='BILLING',
            ip_address='10.0.0.20',
            user_agent='pytest',
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None)
        ))
        db.session.commit()
        summary = AuditRepository.get_audit_summary()
        assert 'INSURANCE_OFFICER' not in summary['events_by_role']
        assert summary['retired_role_events'] >= 1
        assert 'EMERGENCY' not in summary['historical_events_by_purpose']


# ---------------------------------------------------------------------------
# 9. Duplicate alert prevention on repeated dashboard refreshes
# ---------------------------------------------------------------------------

def test_duplicate_prevention_on_repeated_refreshes(client, admin_token_monitor, app, monitor_users):
    """
    Verify that repeated calls/refreshes do not create duplicate alerts
    or inflate counts. Multiple events from the same user are deduplicated.
    """
    with app.app_context():
        # Inject multiple off-hours logins for the same user
        nurse_id = monitor_users[Role.NURSE]
        for hour in [1, 2, 3]:
            off_ts = datetime.now(timezone.utc).replace(tzinfo=None).replace(hour=hour, minute=0, second=0, microsecond=0)
            db.session.add(AuditLog(
                user_id=nurse_id,
                user_role=Role.NURSE,
                action='LOGIN',
                purpose='GENERAL',
                ip_address='10.0.0.5',
                user_agent='pytest',
                timestamp=off_ts
            ))
        db.session.commit()

        # Call get_off_hours_login_alerts directly
        off_alerts = ActivityMonitorService.get_off_hours_login_alerts()
        nurse_user = db.session.get(User, nurse_id)
        nurse_alerts = [a for a in off_alerts if a['user_email'] == nurse_user.email]
        assert len(nurse_alerts) == 1, (
            f"Expected exactly 1 deduplicated alert for nurse, got {len(nurse_alerts)}"
        )

    # First fetch via admin endpoint
    res1 = client.get('/api/v1/dashboard/alerts', headers={'Authorization': f'Bearer {admin_token_monitor}'})
    assert res1.status_code == 200
    data1 = res1.get_json()['data']

    # Second fetch (refresh) via admin endpoint
    res2 = client.get('/api/v1/dashboard/alerts', headers={'Authorization': f'Bearer {admin_token_monitor}'})
    assert res2.status_code == 200
    data2 = res2.get_json()['data']

    # Counts must remain identical across refreshes
    assert data1['total_alerts'] == data2['total_alerts']
    assert data1['summary'] == data2['summary']
    assert len(data1['alerts']) == len(data2['alerts'])


# ---------------------------------------------------------------------------
# 10. Genuine Isolation Forest anomaly detection on synthetic activity
# ---------------------------------------------------------------------------

def test_genuine_isolation_forest_synthetic_data():
    """
    Verify that _try_isolation_forest uses genuine scikit-learn IsolationForest
    to detect statistical outliers on synthetic activity data (>=5 users).
    """
    from app.services.activity_monitor_service import _try_isolation_forest

    # Synthetic per-user search volume: 9 normal users (1-5 searches) and 1 high-volume outlier (250 searches)
    synthetic_counts = {
        101: 2,
        102: 3,
        103: 1,
        104: 4,
        105: 2,
        106: 5,
        107: 3,
        108: 2,
        109: 4,
        999: 250,  # Extreme outlier
    }

    flagged = _try_isolation_forest(synthetic_counts)
    assert 999 in flagged, f"Isolation Forest failed to flag extreme outlier 999. Flagged: {flagged}"
    # The normal users with ~2 searches should not all be flagged
    assert len(flagged) < len(synthetic_counts)


# ---------------------------------------------------------------------------
# 11. Feature extraction from actual AuditLog records
# ---------------------------------------------------------------------------

def test_feature_extraction_from_audit_logs(app, monitor_users):
    """
    Verify extract_user_features aggregates real audit records into the 5 supported dimensions:
    search_count, access_frequency, distinct_patients, off_hours_count, emergency_count.
    Verifies realistic off-hours timestamps (e.g. 05:00 UTC, 22:00 UTC vs 14:00 UTC)
    and safe handling of null patient IDs.
    """
    with app.app_context():
        from app.models.patient import Patient
        doc_id = monitor_users[Role.DOCTOR]
        existing_patient = Patient.query.first()
        p_id = existing_patient.id if existing_patient else None

        base_dt = datetime.now(timezone.utc).replace(tzinfo=None).replace(minute=0, second=0, microsecond=0)
        t_off_morning = base_dt.replace(hour=5)    # 05:00 UTC (off-hours)
        t_work_midday = base_dt.replace(hour=14)   # 14:00 UTC (normal hours)
        t_off_night = base_dt.replace(hour=22)     # 22:00 UTC (off-hours)

        logs = [
            # Off-hours search with null patient_id
            AuditLog(user_id=doc_id, user_role=Role.DOCTOR, action='HMAC_SEARCH_GENERIC', patient_id=None, purpose='TREATMENT', timestamp=t_off_morning),
            # Normal-hours read with patient_id
            AuditLog(user_id=doc_id, user_role=Role.DOCTOR, action='RECORD_READ', patient_id=p_id, purpose='TREATMENT', timestamp=t_work_midday),
            # Off-hours emergency override
            AuditLog(user_id=doc_id, user_role=Role.DOCTOR, action='RECORD_READ', patient_id=p_id, purpose='EMERGENCY', timestamp=t_off_night),
        ]
        db.session.add_all(logs)
        db.session.commit()

        features = ActivityMonitorService.extract_user_features(lookback_days=14)
        assert doc_id in features
        doc_f = features[doc_id]
        assert doc_f['search_count'] >= 1
        assert doc_f['access_frequency'] >= 3
        assert doc_f['off_hours_count'] >= 2       # 05:00 and 22:00
        assert doc_f['emergency_count'] >= 1       # purpose EMERGENCY
        if p_id is not None:
            assert doc_f['distinct_patients'] >= 1


# ---------------------------------------------------------------------------
# 12. Insufficient history handling (< 5 users)
# ---------------------------------------------------------------------------

def test_isolation_forest_insufficient_history(app):
    """
    Verify that when fewer than 5 active users exist in audit history,
    the model safely returns empty alerts and reports transparent status/reason
    without inventing scores.
    """
    with app.app_context():
        # Clear cached model
        ActivityMonitorService._cached_model = None
        ActivityMonitorService._model_trained_at = None
        ActivityMonitorService._cached_alerts = None

        # Temporarily mock extract_user_features to return only 2 users
        original_extract = ActivityMonitorService.extract_user_features
        try:
            ActivityMonitorService.extract_user_features = classmethod(lambda cls, lookback_days=14: {
                1: {'search_count': 1, 'access_frequency': 2, 'distinct_patients': 1, 'off_hours_count': 0, 'emergency_count': 0},
                2: {'search_count': 0, 'access_frequency': 1, 'distinct_patients': 1, 'off_hours_count': 0, 'emergency_count': 0},
            })

            alerts, meta = ActivityMonitorService.train_and_score_isolation_forest(force_retrain=True)
            assert alerts == []
            assert meta['model_trained'] is False
            assert meta['is_small_cohort'] is False
            assert 'requires >= 5 active user profiles' in meta['reason']
        finally:
            ActivityMonitorService.extract_user_features = original_extract


# ---------------------------------------------------------------------------
# 13. Synthetic multi-feature anomaly detection & explanation quality
# ---------------------------------------------------------------------------

def test_isolation_forest_multifeature_synthetic_detection(app, monitor_users):
    """
    Verify that Isolation Forest flags multi-feature statistical anomalies,
    generates consistent feature comparisons against cohort averages,
    identifies primary contributing differences, clarifies the score is not a probability,
    and includes small-cohort advisory when N < 20.
    """
    with app.app_context():
        ActivityMonitorService._cached_model = None
        ActivityMonitorService._model_trained_at = None
        ActivityMonitorService._cached_alerts = None

        # Create synthetic user features: 6 normal baseline users + 1 anomalous user
        target_uid = monitor_users[Role.DOCTOR]
        synthetic_features = {
            101: {'search_count': 2, 'access_frequency': 5, 'distinct_patients': 2, 'off_hours_count': 0, 'emergency_count': 0},
            102: {'search_count': 3, 'access_frequency': 6, 'distinct_patients': 3, 'off_hours_count': 0, 'emergency_count': 0},
            103: {'search_count': 1, 'access_frequency': 4, 'distinct_patients': 1, 'off_hours_count': 1, 'emergency_count': 0},
            104: {'search_count': 2, 'access_frequency': 5, 'distinct_patients': 2, 'off_hours_count': 0, 'emergency_count': 0},
            105: {'search_count': 4, 'access_frequency': 8, 'distinct_patients': 3, 'off_hours_count': 0, 'emergency_count': 0},
            106: {'search_count': 2, 'access_frequency': 6, 'distinct_patients': 2, 'off_hours_count': 0, 'emergency_count': 0},
            target_uid: {'search_count': 95, 'access_frequency': 250, 'distinct_patients': 80, 'off_hours_count': 45, 'emergency_count': 12},
        }

        original_extract = ActivityMonitorService.extract_user_features
        try:
            ActivityMonitorService.extract_user_features = classmethod(lambda cls, lookback_days=14: synthetic_features)

            alerts, meta = ActivityMonitorService.train_and_score_isolation_forest(force_retrain=True)
            assert meta['model_trained'] is True
            assert meta['sample_count'] == 7
            assert meta['is_small_cohort'] is True  # N=7 < 20

            flagged_ids = [a['user_id'] for a in alerts]
            doc_user = db.session.get(User, target_uid)
            assert doc_user.public_id in flagged_ids, "Expected target outlier to be flagged by Isolation Forest"

            outlier_alert = next(a for a in alerts if a['user_id'] == doc_user.public_id)
            assert outlier_alert['alert_type'] == 'ISOLATION_FOREST_ANOMALY'
            assert outlier_alert['detection_method'] == 'ISOLATION_FOREST'
            assert 'anomaly_score' in outlier_alert
            assert outlier_alert['anomaly_score'] > 0
            assert isinstance(outlier_alert['anomaly_score'], float)

            detail = outlier_alert['detail']
            # Verify explanation quality
            assert 'Primary contributing differences' in detail
            assert 'searches' in detail and '95 observed' in detail
            assert 'cohort avg' in detail
            # Verify non-probability clarification
            assert 'not a probability of malicious activity' in detail
            # Verify small-cohort advisory
            assert 'Small-cohort advisory' in detail
        finally:
            ActivityMonitorService.extract_user_features = original_extract


# ---------------------------------------------------------------------------
# 14. Model caching lifecycle (no retraining on every request)
# ---------------------------------------------------------------------------

def test_isolation_forest_caching_lifecycle(app):
    """
    Verify that subsequent calls within MODEL_CACHE_TTL_SECONDS reuse the cached model
    and do not retrain.
    """
    with app.app_context():
        # Setup synthetic population of 6 users
        synthetic_features = {
            201 + i: {'search_count': i + 1, 'access_frequency': (i + 1) * 3, 'distinct_patients': i + 1, 'off_hours_count': 0, 'emergency_count': 0}
            for i in range(6)
        }
        original_extract = ActivityMonitorService.extract_user_features
        try:
            ActivityMonitorService.extract_user_features = classmethod(lambda cls, lookback_days=14: synthetic_features)

            # First call: trains model
            alerts1, meta1 = ActivityMonitorService.train_and_score_isolation_forest(force_retrain=True)
            assert meta1['model_trained'] is True
            assert meta1['cached'] is False
            trained_at_1 = meta1['trained_at']

            # Second call: uses cache
            alerts2, meta2 = ActivityMonitorService.train_and_score_isolation_forest(force_retrain=False)
            assert meta2['model_trained'] is True
            assert meta2['cached'] is True
            assert meta2['trained_at'] == trained_at_1
        finally:
            ActivityMonitorService.extract_user_features = original_extract


# ---------------------------------------------------------------------------
# 15. Alert endpoint returns ML model metadata & proper summary
# ---------------------------------------------------------------------------

def test_alerts_endpoint_includes_isolation_forest_metadata(client, admin_token_monitor):
    """
    Verify GET /api/v1/dashboard/alerts returns ml_model schema, small-cohort advisory,
    and isolation_forest_anomalies count.
    """
    res = client.get('/api/v1/dashboard/alerts', headers={'Authorization': f'Bearer {admin_token_monitor}'})
    assert res.status_code == 200
    data = res.get_json()['data']
    assert 'ml_model' in data
    assert data['ml_model']['algorithm'] == 'IsolationForest'
    assert 'features' in data['ml_model']
    assert 'isolation_forest_anomalies' in data['summary']
    assert 'is_small_cohort' in data['ml_model']
    # If trained on small cohort in test db, advisory is listed in limitations
    if data['ml_model'].get('model_trained') and data['ml_model'].get('is_small_cohort'):
        assert any('Small-cohort advisory' in lim for lim in data['limitations'])


# ---------------------------------------------------------------------------
# 16. Rule-based alerts continue to work independently of ML model
# ---------------------------------------------------------------------------

def test_rule_alerts_independent_of_isolation_forest(app, monitor_users):
    """
    Verify deterministic threshold rules continue operating even if
    Isolation Forest is unavailable or has insufficient history.
    """
    with app.app_context():
        # 1. Failed login rule
        doc = db.session.get(User, monitor_users[Role.DOCTOR])
        doc.failed_login_count = 6
        db.session.commit()

        failed_alerts = ActivityMonitorService.get_repeated_failure_alerts(threshold=5)
        doc_failed = [a for a in failed_alerts if a['user_email'] == doc.email]
        assert len(doc_failed) >= 1
        assert doc_failed[0]['detection_method'] == 'THRESHOLD_RULE'

        # 2. Even when Isolation Forest returns empty due to insufficient history:
        original_extract = ActivityMonitorService.extract_user_features
        try:
            ActivityMonitorService.extract_user_features = classmethod(lambda cls, lookback_days=14: {})
            combined = ActivityMonitorService.get_all_alerts()
            assert combined['summary']['repeated_failed_logins'] >= 1
            assert combined['summary']['isolation_forest_anomalies'] == 0
            assert any(a['alert_type'] == 'REPEATED_FAILED_LOGINS' for a in combined['alerts'])
        finally:
            ActivityMonitorService.extract_user_features = original_extract
            doc.failed_login_count = 0
            db.session.commit()


def test_audit_decorator_resolves_patient_public_id(client, app, monitor_users):
    """Verify @audit_log resolves patient_public_id / public_id to internal AuditLog.patient_id."""
    from app.models.patient import Patient
    from app.crypto.aes_cipher import AESCipher

    with app.app_context():
        p = Patient(
            first_name_enc=AESCipher.encrypt('Map'),
            last_name_enc=AESCipher.encrypt('Test'),
            assigned_doctor_id=monitor_users[Role.DOCTOR],
        )
        db.session.add(p)
        db.session.commit()
        p_id = p.id
        p_pub = p.public_id
        doc_token = create_access_token(identity=str(monitor_users[Role.DOCTOR]))

    res = client.get(f'/api/v1/patients/{p_pub}', headers={'Authorization': f'Bearer {doc_token}'})
    assert res.status_code == 200

    with app.app_context():
        log = AuditLog.query.filter_by(
            user_id=monitor_users[Role.DOCTOR],
            action='VIEW_PATIENT_DEMOGRAPHICS',
            patient_id=p_id
        ).order_by(AuditLog.id.desc()).first()
        assert log is not None


def test_daily_activity_windows_and_cache_preserves_small_cohort(app, monitor_users):
    """Verify daily activity windows extraction, lookback_days cache key, and is_small_cohort preservation."""
    from app.repositories.audit_repository import AuditRepository

    with app.app_context():
        ActivityMonitorService._alert_cache.clear()
        ActivityMonitorService._cached_alerts = None
        ActivityMonitorService._model_trained_at = None

        windows = AuditRepository.get_user_daily_activity_windows(lookback_days=30)
        assert isinstance(windows, list)
        if windows:
            assert {'user_id', 'user_role', 'window_date', 'search_count', 'access_frequency', 'distinct_patients', 'off_hours_count', 'emergency_count'}.issubset(windows[0].keys())

        synthetic_features = {
            301 + i: {'search_count': i + 1, 'access_frequency': (i + 1) * 4, 'distinct_patients': i + 1, 'off_hours_count': 0, 'emergency_count': 0}
            for i in range(6)
        }
        original_extract = ActivityMonitorService.extract_user_features
        try:
            ActivityMonitorService.extract_user_features = classmethod(lambda cls, lookback_days=30: synthetic_features)
            _, meta1 = ActivityMonitorService.train_and_score_isolation_forest(force_retrain=True, lookback_days=30)
            assert meta1['is_small_cohort'] is True
            assert meta1['cached'] is False

            _, meta2 = ActivityMonitorService.train_and_score_isolation_forest(force_retrain=False, lookback_days=30)
            assert meta2['cached'] is True
            assert meta2['is_small_cohort'] is True

            _, meta_other_window = ActivityMonitorService.train_and_score_isolation_forest(force_retrain=False, lookback_days=7)
            assert meta_other_window['cached'] is False
            assert meta_other_window['lookback_days'] == 7
        finally:
            ActivityMonitorService.extract_user_features = original_extract


def test_persistent_security_alerts_acknowledge_resolve_and_rbac(client, app, monitor_users, admin_token_monitor, doctor_token_monitor):
    """Verify DB persistence, no duplicates on refresh, acknowledge, resolve, and ADMIN-only RBAC."""
    from app.models.security_alert import SecurityAlert

    with app.app_context():
        doc = db.session.get(User, monitor_users[Role.DOCTOR])
        doc.failed_login_count = 6
        db.session.commit()

    headers_admin = {'Authorization': f'Bearer {admin_token_monitor}'}
    headers_doc = {'Authorization': f'Bearer {doctor_token_monitor}'}

    res1 = client.get('/api/v1/dashboard/alerts', headers=headers_admin)
    assert res1.status_code == 200
    data1 = res1.get_json()['data']
    failed_alerts = [a for a in data1['alerts'] if a['alert_type'] == 'REPEATED_FAILED_LOGINS']
    assert len(failed_alerts) >= 1
    target_pub_id = failed_alerts[0]['public_id']

    # Second refresh must NOT create duplicate SecurityAlert row
    res2 = client.get('/api/v1/dashboard/alerts', headers=headers_admin)
    assert res2.status_code == 200
    with app.app_context():
        count_active = SecurityAlert.query.filter_by(public_id=target_pub_id).count()
        assert count_active == 1

    # Non-ADMIN blocked from acknowledge/resolve
    assert client.patch(f'/api/v1/dashboard/alerts/{target_pub_id}/acknowledge', headers=headers_doc).status_code == 403
    assert client.patch(f'/api/v1/dashboard/alerts/{target_pub_id}/resolve', headers=headers_doc).status_code == 403

    # ADMIN acknowledges alert
    ack_res = client.patch(f'/api/v1/dashboard/alerts/{target_pub_id}/acknowledge', json={'notes': 'Investigating'}, headers=headers_admin)
    assert ack_res.status_code == 200
    assert ack_res.get_json()['data']['status'] == 'ACKNOWLEDGED'

    # ADMIN resolves alert
    res_res = client.patch(f'/api/v1/dashboard/alerts/{target_pub_id}/resolve', json={'notes': 'Password reset verified'}, headers=headers_admin)
    assert res_res.status_code == 200
    assert res_res.get_json()['data']['status'] == 'RESOLVED'

    with app.app_context():
        doc = db.session.get(User, monitor_users[Role.DOCTOR])
        doc.failed_login_count = 0
        db.session.commit()



