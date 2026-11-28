"""
Idempotent migration script for Cashless Health Insurance & Encrypted Billing.
Supports --dry-run to preview schema & backfill actions without mutating the database.
Usage:
    .\venv\Scripts\python.exe migrations\migrate_cashless_billing.py --dry-run
    .\venv\Scripts\python.exe migrations\migrate_cashless_billing.py
"""
import argparse
import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from sqlalchemy import text, inspect
from app import create_app
from app.extensions import db
from app.models.billing import BillingRecord
from app.crypto.aes_cipher import AESCipher


BILLING_NEW_COLUMNS = [
    ("bill_number", "VARCHAR(40) NULL UNIQUE"),
    ("appointment_id", "INT NULL"),
    ("pre_auth_id", "INT NULL"),
    ("idempotency_key", "VARCHAR(64) NULL UNIQUE"),
    ("items_json_enc", "TEXT NULL"),
    ("total_bill_enc", "TEXT NULL"),
    ("approved_amount_enc", "TEXT NULL"),
    ("patient_payable_enc", "TEXT NULL"),
    ("insurer_settled_amount_enc", "TEXT NULL"),
    ("patient_settled_amount_enc", "TEXT NULL"),
    ("insurer_txn_ref_enc", "TEXT NULL"),
    ("patient_txn_ref_enc", "TEXT NULL"),
    ("policy_number_enc", "TEXT NULL"),
    ("payment_method", "VARCHAR(30) NOT NULL DEFAULT 'CASH'"),
    ("payment_status", "VARCHAR(30) NOT NULL DEFAULT 'PENDING'"),
    ("claim_reference", "VARCHAR(64) NULL"),
    ("verification_status", "VARCHAR(30) NOT NULL DEFAULT 'UNVERIFIED'"),
    ("pre_auth_status", "VARCHAR(30) NOT NULL DEFAULT 'NOT_REQUESTED'"),
    ("claim_submission_status", "VARCHAR(30) NOT NULL DEFAULT 'NOT_SUBMITTED'"),
    ("claim_approval_status", "VARCHAR(30) NOT NULL DEFAULT 'PENDING'"),
    ("insurer_settlement_status", "VARCHAR(30) NOT NULL DEFAULT 'UNPAID'"),
    ("patient_settlement_status", "VARCHAR(30) NOT NULL DEFAULT 'UNPAID'"),
    ("insurer_settled_at", "DATETIME NULL"),
    ("patient_settled_at", "DATETIME NULL"),
]


def run_migration(dry_run: bool = False) -> None:
    app = create_app()
    with app.app_context():
        inspector = inspect(db.engine)
        existing_tables = set(inspector.get_table_names())

        for tbl in ("patient_insurance_policies", "insurance_pre_authorizations"):
            if tbl not in existing_tables:
                print(f"[{'DRY-RUN' if dry_run else 'CREATE'}] Table '{tbl}' will be created.")
            else:
                print(f"[SKIP] Table '{tbl}' already exists.")

        if not dry_run:
            db.create_all()

        existing_cols = {c["name"] for c in inspector.get_columns("billing_records")}
        for col_name, col_def in BILLING_NEW_COLUMNS:
            if col_name not in existing_cols:
                print(f"[{'DRY-RUN' if dry_run else 'ALTER'}] Adding column billing_records.{col_name}")
                if not dry_run:
                    db.session.execute(text(f"ALTER TABLE billing_records ADD COLUMN {col_name} {col_def}"))
            else:
                print(f"[SKIP] Column billing_records.{col_name} already exists.")

        if not dry_run:
            db.session.commit()

        # Backfill existing billing_records safely without overwriting existing values
        refreshed_cols = {c["name"] for c in inspect(db.engine).get_columns("billing_records")}
        if all(col in refreshed_cols for col, _ in BILLING_NEW_COLUMNS):
            records = BillingRecord.query.all()
            backfill_count = 0
            for r in records:
                changed = False
                if not r.bill_number:
                    year = r.created_at.year if r.created_at else 2026
                    r.bill_number = f"SPH-BILL-{year}-{r.id:05d}"
                    changed = True
                if not r.total_bill_enc:
                    r.total_bill_enc = AESCipher.encrypt(f"{Decimal(str(r.total_bill or 0)):.2f}")
                    changed = True
                if not r.approved_amount_enc:
                    r.approved_amount_enc = AESCipher.encrypt(f"{Decimal(str(r.approved_amount or 0)):.2f}")
                    changed = True
                if not r.patient_payable_enc:
                    r.patient_payable_enc = AESCipher.encrypt(f"{Decimal(str(r.patient_payable or 0)):.2f}")
                    changed = True
                if not r.insurer_settled_amount_enc:
                    r.insurer_settled_amount_enc = AESCipher.encrypt("0.00")
                    changed = True
                if not r.patient_settled_amount_enc:
                    r.patient_settled_amount_enc = AESCipher.encrypt("0.00")
                    changed = True
                if not r.items_json_enc and r.items_json:
                    r.items_json_enc = AESCipher.encrypt(r.items_json)
                    changed = True
                if not r.policy_number_enc and r.policy_number:
                    r.policy_number_enc = AESCipher.encrypt(r.policy_number)
                    changed = True
                if changed:
                    backfill_count += 1

            print(f"[{'DRY-RUN' if dry_run else 'BACKFILL'}] {backfill_count} existing billing_records rows to encrypt/backfill.")
            if dry_run:
                db.session.rollback()
            else:
                db.session.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate cashless insurance & encrypted billing schema.")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying DB.")
    args = parser.parse_args()
    run_migration(dry_run=args.dry_run)
