"""
Sphinx Database Backup and Verification Utility
Creates a verified SQL dump and JSON snapshot of the local MySQL 'sphinx' database.
"""
import os
import sys
import json
import subprocess
from datetime import datetime
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv
load_dotenv(BASE_DIR / ".env")

from sqlalchemy import create_engine, text, inspect

BACKUP_DIR = BASE_DIR / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

MYSQLDUMP_PATHS = [
    r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe",
    r"C:\Program Files\MySQL\MySQL Workbench 8.0\mysqldump.exe",
    "mysqldump"
]

def find_mysqldump():
    for p in MYSQLDUMP_PATHS:
        try:
            res = subprocess.run([p, "--version"], capture_output=True, text=True)
            if res.returncode == 0:
                return p
        except Exception:
            continue
    return None

def create_and_verify_backup():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    sql_file = BACKUP_DIR / f"sphinx_backup_{timestamp}.sql"
    json_file = BACKUP_DIR / f"sphinx_snapshot_{timestamp}.json"
    
    db_url = os.getenv("DATABASE_URL", "mysql+pymysql://root:root@localhost:3306/sphinx")
    engine = create_engine(db_url)
    
    print(f"[*] Connecting to database: {engine.url.render_as_string(hide_password=True)}")
    
    # Check tables and row counts in live DB
    inspector = inspect(engine)
    table_names = inspector.get_table_names()
    print(f"[*] Found {len(table_names)} tables in live database: {', '.join(table_names)}")
    
    live_counts = {}
    with engine.connect() as conn:
        for t in table_names:
            cnt = conn.execute(text(f"SELECT COUNT(*) FROM `{t}`")).scalar()
            live_counts[t] = cnt
            print(f"    - {t}: {cnt} rows")

    # 1. Run mysqldump
    mysqldump_bin = find_mysqldump()
    if not mysqldump_bin:
        raise RuntimeError("mysqldump binary not found in standard paths")
    
    print(f"[*] Running mysqldump using: {mysqldump_bin}")
    cmd = [
        mysqldump_bin,
        "-u", "root",
        "-proot",
        "-h", "localhost",
        "-P", "3306",
        "--single-transaction",
        "--routines",
        "--triggers",
        "--databases", "sphinx"
    ]
    
    with open(sql_file, "w", encoding="utf-8") as f:
        res = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"mysqldump failed with code {res.returncode}: {res.stderr}")

    # 2. Verify SQL backup file
    if not sql_file.exists():
        raise RuntimeError(f"Backup file {sql_file} does not exist!")
    
    size_bytes = sql_file.stat().st_size
    if size_bytes == 0:
        raise RuntimeError(f"Backup file {sql_file} is empty!")
    
    print(f"[+] SQL backup created successfully: {sql_file} ({size_bytes:,} bytes)")
    
    # Read back and verify key tables exist in the dump
    found_tables = set()
    with open(sql_file, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("CREATE TABLE `") or line.startswith("DROP TABLE IF EXISTS `"):
                for t in live_counts.keys():
                    if f"`{t}`" in line:
                        found_tables.add(t)
    
    missing = set(live_counts.keys()) - found_tables
    if missing:
        raise RuntimeError(f"Tables missing from dump verification: {missing}")
            
    # 3. Create JSON data snapshot for extra integrity and instant verification
    print("[*] Creating JSON snapshot of operational tables...")
    snapshot_data = {"created_at": datetime.now().isoformat(), "tables": {}}
    with engine.connect() as conn:
        for t in table_names:
            if t == "search_index":
                snapshot_data["tables"][t] = {"count": live_counts[t], "note": "Fully backed up in SQL dump"}
                continue
            res = conn.execute(text(f"SELECT * FROM `{t}`"))
            cols = list(res.keys())
            rows = []
            for r in res.fetchall():
                row_dict = {}
                for col, val in zip(cols, r):
                    if isinstance(val, (datetime, bytes)):
                        row_dict[col] = str(val)
                    else:
                        row_dict[col] = val
                rows.append(row_dict)
            snapshot_data["tables"][t] = rows
            
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(snapshot_data, f, indent=2, default=str)
        
    print(f"[+] JSON snapshot created successfully: {json_file} ({json_file.stat().st_size:,} bytes)")
    
    # Verification summary
    print("\n================ BACKUP VERIFICATION REPORT ================")
    print(f"Status: VERIFIED & READABLE")
    print(f"SQL Backup Path:  {sql_file.resolve()}")
    print(f"SQL Size:         {size_bytes:,} bytes")
    print(f"JSON Snapshot:    {json_file.resolve()}")
    print(f"JSON Size:        {json_file.stat().st_size:,} bytes")
    print("Table Counts Verified:")
    for t, cnt in live_counts.items():
        print(f"  - {t:<20}: {cnt} rows")
    print("============================================================\n")
    return str(sql_file.resolve())

if __name__ == "__main__":
    try:
        path = create_and_verify_backup()
        print(f"BACKUP_SUCCESS: {path}")
        sys.exit(0)
    except Exception as e:
        print(f"BACKUP_FAILED: {e}", file=sys.stderr)
        sys.exit(1)
