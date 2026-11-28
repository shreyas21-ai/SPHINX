"""
Idempotent Migration Script:
Migrates active INSURANCE_OFFICER user accounts to the RECEPTIONIST role
while preserving user IDs, emails, password hashes, names, active status,
and all historical audit_logs and billing_records unchanged.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.extensions import db
from app.models.role import Role
from app.models.user import User


def migrate_insurance_officers(app_env: str = None) -> int:
    env = app_env or os.environ.get('FLASK_ENV', 'development')
    app = create_app(env)
    with app.app_context():
        ins_role = Role.query.filter_by(name='INSURANCE_OFFICER').first()
        rec_role = Role.query.filter_by(name='RECEPTIONIST').first()

        if not ins_role or not rec_role:
            print("Required roles ('INSURANCE_OFFICER', 'RECEPTIONIST') not found. Nothing to migrate.")
            return 0

        active_ins_users = User.query.filter_by(role_id=ins_role.id, is_active=True).all()
        if not active_ins_users:
            print("No active INSURANCE_OFFICER accounts found. Already migrated (idempotent).")
            return 0

        migrated_emails = []
        for u in active_ins_users:
            u.role_id = rec_role.id
            migrated_emails.append((u.id, u.email))

        db.session.commit()
        print(f"Successfully migrated {len(migrated_emails)} active INSURANCE_OFFICER account(s) to RECEPTIONIST:")
        for uid, email in migrated_emails:
            print(f"  - User ID {uid}: {email}")
        return len(migrated_emails)


if __name__ == '__main__':
    migrate_insurance_officers()
