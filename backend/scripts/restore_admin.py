"""Recovery script to recreate a bootstrap admin account (and set its password) when access is lost.

Usage (from backend/): python scripts/restore_admin.py   # prompts for the new password
"""

from __future__ import annotations

import argparse
import getpass
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth.passwords import hash_password  # noqa: E402


DB_PATH = Path(__file__).resolve().parents[1] / "data" / "chathrms.db"
DEFAULT_ADMIN = {
    "employee_code": "ADMIN01",
    "full_name": "System Administrator",
    "department": "Management",
    "position": "Admin",
    "level": "System",
    "base_salary": 0.0,
    "role": "admin",
}


def ensure_admin(password_hash: str) -> tuple[int, bool]:
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        # The DB may predate passwords if the app has not restarted since the upgrade.
        columns = {row[1] for row in cursor.execute("PRAGMA table_info(employees)")}
        if "password_hash" not in columns:
            cursor.execute("ALTER TABLE employees ADD COLUMN password_hash VARCHAR")
        cursor.execute(
            """
            SELECT id
            FROM employees
            WHERE employee_code = ?
            """,
            (DEFAULT_ADMIN["employee_code"],),
        )
        existing = cursor.fetchone()

        if existing:
            employee_id = int(existing[0])
            cursor.execute(
                """
                UPDATE employees
                SET full_name = ?,
                    department = ?,
                    position = ?,
                    level = ?,
                    base_salary = ?,
                    role = ?,
                    password_hash = ?
                WHERE id = ?
                """,
                (
                    DEFAULT_ADMIN["full_name"],
                    DEFAULT_ADMIN["department"],
                    DEFAULT_ADMIN["position"],
                    DEFAULT_ADMIN["level"],
                    DEFAULT_ADMIN["base_salary"],
                    DEFAULT_ADMIN["role"],
                    password_hash,
                    employee_id,
                ),
            )
            created = False
        else:
            cursor.execute(
                """
                INSERT INTO employees (
                    employee_code,
                    full_name,
                    department,
                    position,
                    level,
                    base_salary,
                    role,
                    password_hash,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    DEFAULT_ADMIN["employee_code"],
                    DEFAULT_ADMIN["full_name"],
                    DEFAULT_ADMIN["department"],
                    DEFAULT_ADMIN["position"],
                    DEFAULT_ADMIN["level"],
                    DEFAULT_ADMIN["base_salary"],
                    DEFAULT_ADMIN["role"],
                    password_hash,
                    datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            employee_id = int(cursor.lastrowid)
            created = True

        conn.commit()
        return employee_id, created
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recreate ADMIN01 and set its password.")
    parser.add_argument("--password", help="new password (prompted without echo if omitted)")
    password = parser.parse_args().password or getpass.getpass("New ADMIN01 password (min 8 chars): ")
    if len(password) < 8:
        sys.exit("Password must be at least 8 characters.")
    employee_id, created = ensure_admin(hash_password(password))
    action = "created" if created else "updated"
    print(
        f"Bootstrap admin {action}: id={employee_id}, "
        f"employee_code={DEFAULT_ADMIN['employee_code']}"
    )
