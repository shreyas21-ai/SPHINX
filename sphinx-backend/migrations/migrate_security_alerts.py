"""
Idempotent migration script to create the security_alerts table.
Usage:
    .\venv\Scripts\python.exe migrations\migrate_security_alerts.py --dry-run
    .\venv\Scripts\python.exe migrations\migrate_security_alerts.py
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from sqlalchemy import inspect
from app import create_app
from app.extensions import db
import app.models  # noqa: F401


def run_migration(dry_run: bool = False) -> None:
    app = create_app()
    with app.app_context():
        inspector = inspect(db.engine)
        existing = set(inspector.get_table_names())
        if 'security_alerts' not in existing:
            print(f"[{'DRY-RUN' if dry_run else 'CREATE'}] Table 'security_alerts' will be created.")
            if not dry_run:
                db.create_all()
        else:
            print("[SKIP] Table 'security_alerts' already exists.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Create security_alerts table.')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    run_migration(dry_run=args.dry_run)
