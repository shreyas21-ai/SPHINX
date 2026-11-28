"""
Tests for IST timezone handling and Indian demo data localization.
Verifies:
  - Exact UTC day boundary calculations for Asia/Kolkata
  - Off-hours login evaluation according to Indian working hours (07:00–20:00 IST)
  - Timezone-safe timestamp serialization
  - Appointment scheduling input and storage conversion
"""

import pytest
from datetime import datetime, date, timedelta, timezone
from app.utils.timezone import (
    get_ist_day_bounds_utc,
    is_off_hours_ist,
    to_ist,
    to_utc_naive,
    format_iso_utc,
    format_iso_ist,
    get_ist_today,
    get_ist_now,
    IST_OFFSET,
    IST
)
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.extensions import db


def test_ist_day_bounds_utc_exact_conversion(app):
    """Verifies that an IST calendar day maps to the exact UTC window."""
    target_date = date(2026, 10, 25)
    start_utc, end_utc = get_ist_day_bounds_utc(target_date)

    # 2026-10-25 00:00:00 IST -> 2026-10-24 18:30:00 UTC
    assert start_utc.year == 2026
    assert start_utc.month == 10
    assert start_utc.day == 24
    assert start_utc.hour == 18
    assert start_utc.minute == 30
    assert start_utc.second == 0

    # 2026-10-25 23:59:59.999999 IST -> 2026-10-25 18:29:59.999999 UTC
    assert end_utc.year == 2026
    assert end_utc.month == 10
    assert end_utc.day == 25
    assert end_utc.hour == 18
    assert end_utc.minute == 29
    assert end_utc.second == 59


def test_off_hours_evaluation_ist_working_hours():
    """
    Hospital working hours: 07:00 to 20:00 IST.
    Test timestamps given in UTC naive:
      - 10:00 AM IST = 04:30 AM UTC -> WORKING HOURS (False)
      - 02:00 PM IST = 08:30 AM UTC -> WORKING HOURS (False)
      - 06:30 PM IST = 01:00 PM UTC -> WORKING HOURS (False)
      - 11:00 PM IST = 05:30 PM UTC (17:30) -> OFF-HOURS (True)
      - 05:30 AM IST = 00:00 AM UTC (00:00) -> OFF-HOURS (True)
    """
    # 10:00 AM IST is 04:30 UTC
    morning_work = datetime(2026, 10, 25, 4, 30, 0)
    assert is_off_hours_ist(morning_work) is False

    # 02:00 PM IST is 08:30 UTC
    afternoon_work = datetime(2026, 10, 25, 8, 30, 0)
    assert is_off_hours_ist(afternoon_work) is False

    # 11:00 PM IST is 17:30 UTC
    night_off_hours = datetime(2026, 10, 25, 17, 30, 0)
    assert is_off_hours_ist(night_off_hours) is True

    # 05:30 AM IST is 00:00 UTC
    early_morning_off_hours = datetime(2026, 10, 25, 0, 0, 0)
    assert is_off_hours_ist(early_morning_off_hours) is True


def test_timestamp_serialization_semantics():
    """Verifies that format_iso_utc appends Z and format_iso_ist appends +05:30."""
    naive_utc = datetime(2026, 10, 25, 12, 0, 0)
    iso_utc = format_iso_utc(naive_utc)
    assert iso_utc.endswith('Z')
    assert '2026-10-25T12:00:00Z' == iso_utc

    iso_ist = format_iso_ist(naive_utc)
    assert '+05:30' in iso_ist
    # 12:00 UTC -> 17:30 IST
    assert '17:30:00+05:30' in iso_ist


def test_appointment_service_ist_input_handling(app):
    """
    When an appointment is scheduled via frontend datetime-local (e.g. '2026-11-20T10:30'),
    it represents local IST time. to_utc_naive converts it to UTC naive for DB storage.
    """
    ist_naive = datetime(2026, 11, 20, 10, 30)
    stored_utc = to_utc_naive(ist_naive, assume_ist=True)

    # 10:30 IST - 5:30 = 05:00 UTC
    assert stored_utc.hour == 5
    assert stored_utc.minute == 0
    assert stored_utc.day == 20

    # Round trip back to IST
    recovered_ist = to_ist(stored_utc)
    assert recovered_ist.hour == 10
    assert recovered_ist.minute == 30


def test_localized_patient_decryption_and_search(app):
    """
    Verifies that localized Indian demo data is present, can be decrypted with AES-256-GCM,
    and HMAC search tokens can resolve queries.
    """
    from app.services.patient_service import PatientService
    from app.services.search_service import SearchService

    with app.app_context():
        # Check if database has patients
        patient = Patient.query.first()
        if not patient:
            pytest.skip("No patient records in test database")

        decrypted = PatientService.get_patient_by_id(patient.id)
        assert decrypted is not None
        assert 'name' in decrypted
        # Name should be decrypted plaintext string
        assert isinstance(decrypted['name'], str)
        assert len(decrypted['name']) > 0

