"""
Idempotent Patient-to-Doctor Assignment Repair Script
======================================================
Backfills `patients.assigned_doctor_id` for existing patients whose
`assigned_doctor_id IS NULL` when they have a single, unambiguous active DOCTOR
relationship in `medical_records` or `appointments`.

Rules:
- Preserves all existing non-null `assigned_doctor_id` values.
- If a patient has exactly 1 distinct active doctor across medical_records/appointments,
  assigns that doctor as `assigned_doctor_id`.
- If a patient has >1 distinct doctors and no primary assignment, leaves NULL
  (does not invent a primary doctor).
- If a patient has 0 associated doctors, leaves NULL (genuinely unassigned).
- Supports `--dry-run` mode.
"""
import os
import sys
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.extensions import db
from app.models.patient import Patient
from app.models.medical_record import MedicalRecord
from app.models.appointment import Appointment
from app.models.user import User
from app.models.role import Role


def repair_assignments(dry_run: bool = False, app_env: str = None) -> dict:
    env = app_env or os.environ.get('FLASK_ENV', 'development')
    app = create_app(env)
    with app.app_context():
        doctor_role = Role.query.filter_by(name=Role.DOCTOR).first()
        active_doctor_ids = set()
        if doctor_role:
            active_doctor_ids = {
                u.id for u in User.query.filter_by(role_id=doctor_role.id, is_active=True).all()
            }

        patients = Patient.query.all()
        already_assigned = 0
        repaired = 0
        skipped_multi_doctor = 0
        genuinely_unassigned = 0

        for p in patients:
            if p.assigned_doctor_id is not None:
                already_assigned += 1
                continue

            mr_docs = {
                m.doctor_id for m in MedicalRecord.query.filter_by(patient_id=p.id).all()
                if m.doctor_id in active_doctor_ids
            }
            apt_docs = {
                a.doctor_id for a in Appointment.query.filter_by(patient_id=p.id).all()
                if a.doctor_id in active_doctor_ids
            }
            candidate_docs = mr_docs.union(apt_docs)

            if len(candidate_docs) == 1:
                target_doc_id = next(iter(candidate_docs))
                repaired += 1
                if not dry_run:
                    p.assigned_doctor_id = target_doc_id
            elif len(candidate_docs) > 1:
                skipped_multi_doctor += 1
            else:
                genuinely_unassigned += 1

        if not dry_run and repaired > 0:
            db.session.commit()

        summary = {
            'dry_run': dry_run,
            'total_patients': len(patients),
            'already_assigned': already_assigned,
            'repaired': repaired,
            'skipped_multi_doctor': skipped_multi_doctor,
            'genuinely_unassigned': genuinely_unassigned,
        }
        print(f"Repair summary ({'DRY RUN' if dry_run else 'APPLIED'}): {summary}")
        return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Repair patients.assigned_doctor_id from existing records/appointments.')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without committing to DB.')
    args = parser.parse_args()
    repair_assignments(dry_run=args.dry_run)
