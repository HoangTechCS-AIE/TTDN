"""Recovery script to recreate a bootstrap admin account when access is lost."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path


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


def ensure_admin() -> tuple[int, bool]:
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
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
                    role = ?
                WHERE id = ?
                """,
                (
                    DEFAULT_ADMIN["full_name"],
                    DEFAULT_ADMIN["department"],
                    DEFAULT_ADMIN["position"],
                    DEFAULT_ADMIN["level"],
                    DEFAULT_ADMIN["base_salary"],
                    DEFAULT_ADMIN["role"],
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
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    DEFAULT_ADMIN["employee_code"],
                    DEFAULT_ADMIN["full_name"],
                    DEFAULT_ADMIN["department"],
                    DEFAULT_ADMIN["position"],
                    DEFAULT_ADMIN["level"],
                    DEFAULT_ADMIN["base_salary"],
                    DEFAULT_ADMIN["role"],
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
    employee_id, created = ensure_admin()
    action = "created" if created else "updated"
    print(
        f"Bootstrap admin {action}: id={employee_id}, "
        f"employee_code={DEFAULT_ADMIN['employee_code']}"
    )
