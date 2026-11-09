"""Seed a fixed demo dataset so testers have accounts and HR data to chat about.

Usage (from backend/):
    python scripts/seed_demo_data.py          # refuses if employees already exist
    python scripts/seed_demo_data.py --reset  # DROPS ALL TABLES (chat history too), then seeds

Docker: docker compose exec backend python scripts/seed_demo_data.py --reset

Passwords: admins (ADMIN01, HR01) get the admin password, everyone else the employee password.
Pass --password/--admin-password, or omit them to be prompted without echo (keeps them out of
shell history; needs a TTY, so use `docker compose exec` without -T).

Data is deterministic (fixed dates in Sep-Nov 2026, fixed RNG seed) so test cases can
assert exact answers.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402

from app.auth.passwords import hash_password  # noqa: E402
from app.models.database import Base, add_missing_columns, async_session, engine  # noqa: E402
from app.models.schemas import (  # noqa: E402
    AttendanceORM,
    EmployeeORM,
    LeaveBalanceORM,
    TicketORM,
)
from app.services.ticket_service import build_leave_date_set, validate_ticket_payload  # noqa: E402

LEAVE_YEAR = 2026
ATTENDANCE_FROM = date(2026, 10, 1)
ATTENDANCE_TO = date(2026, 11, 6)
RNG_SEED = 20261109

# code, full_name, department, position, level, base_salary, role, total_leave_days
EMPLOYEES = [
    ("ADMIN01", "System Administrator", "Management", "Admin", "System", 0.0, "admin", 12),
    ("HR01", "Nguyễn Thị Lan", "HR", "HR Manager", "Manager", 35_000_000, "admin", 14),
    ("NV001", "Trần Văn An", "Engineering", "Backend Developer", "Senior", 32_000_000, "employee", 12),
    ("NV002", "Lê Thị Bình", "Engineering", "Frontend Developer", "Junior", 15_000_000, "employee", 12),
    ("NV003", "Phạm Minh Cường", "Engineering", "QA Engineer", "Middle", 20_000_000, "employee", 12),
    ("NV004", "Hoàng Thu Dung", "Sales", "Sales Executive", "Junior", 14_000_000, "employee", 12),
    ("NV005", "Vũ Quốc Huy", "Sales", "Sales Manager", "Manager", 30_000_000, "employee", 14),
    ("NV006", "Đặng Thị Hoa", "Marketing", "Content Specialist", "Middle", 18_000_000, "employee", 12),
    ("NV007", "Bùi Văn Khoa", "Finance", "Accountant", "Senior", 25_000_000, "employee", 12),
    ("NV008", "Ngô Thị Mai", "HR", "HR Executive", "Junior", 13_000_000, "employee", 12),
]


def leave(date_from: str, date_to: str, leave_type: str, reason: str) -> tuple[str, dict]:
    return "leave", {"date_from": date_from, "date_to": date_to, "leave_type": leave_type, "reason": reason}


def missing(day: str, expected_time: str, check_type: str, reason: str) -> tuple[str, dict]:
    return "missing_checkin", {"date": day, "expected_time": expected_time, "check_type": check_type, "reason": reason}


# code, status, created_on, (ticket_type, payload)
TICKETS = [
    ("NV001", "approved", "2026-09-03", leave("2026-09-10", "2026-09-11", "paid", "Nghỉ phép năm về quê")),
    ("HR01", "approved", "2026-09-08", leave("2026-09-14", "2026-09-15", "paid", "Nghỉ phép năm")),
    ("NV002", "approved", "2026-09-15", leave("2026-09-21", "2026-09-21", "paid", "Bị ốm, sốt cao")),
    ("NV004", "rejected", "2026-09-22", leave("2026-09-28", "2026-09-30", "paid", "Đi du lịch cùng gia đình")),
    ("NV002", "rejected", "2026-09-25", missing("2026-09-24", "18:00", "check_out", "Về sớm quên chấm công")),
    ("NV006", "approved", "2026-10-01", leave("2026-10-12", "2026-10-13", "paid", "Việc gia đình")),
    ("NV003", "approved", "2026-10-05", leave("2026-10-16", "2026-10-16", "paid", "Đi khám bệnh định kỳ")),
    ("NV003", "approved", "2026-10-07", missing("2026-10-06", "08:30", "check_in", "Quên chấm công vào")),
    ("NV007", "submitted", "2026-10-20", leave("2026-11-16", "2026-11-20", "paid", "Nghỉ phép năm")),
    ("NV008", "approved", "2026-10-22", leave("2026-10-29", "2026-10-30", "unpaid", "Khám thai định kỳ")),
    ("NV004", "submitted", "2026-10-27", missing("2026-10-26", "17:30", "check_out", "Máy chấm công lỗi")),
    ("NV001", "submitted", "2026-11-02", leave("2026-11-12", "2026-11-13", "paid", "Đám cưới bạn thân")),
    ("NV005", "approved", "2026-11-03", leave("2026-11-05", "2026-11-05", "paid", "Không thể đi làm vì việc cá nhân")),
    ("NV006", "approved", "2026-11-03", missing("2026-11-02", "08:25", "check_in", "Quên thẻ nhân viên")),
    ("NV002", "rejected", "2026-11-04", leave("2026-11-09", "2026-11-10", "unpaid", "Nghỉ để học thêm")),
    ("NV007", "submitted", "2026-11-06", missing("2026-11-05", "08:30", "check_in", "Đi gặp khách hàng buổi sáng")),
]


def build_rows() -> tuple[list[EmployeeORM], dict[str, list]]:
    """Return employees plus per-code dependent rows (balances, tickets, attendance)."""
    employees = [
        EmployeeORM(employee_code=code, full_name=name, department=dept, position=pos,
                    level=level, base_salary=salary, role=role)
        for code, name, dept, pos, level, salary, role, _ in EMPLOYEES
    ]
    deps: dict[str, list] = {code: [] for code, *_ in EMPLOYEES}

    leave_days: dict[str, set[date]] = {code: set() for code in deps}  # approved, any leave type
    paid_days: dict[str, int] = {code: 0 for code in deps}
    missing_punch: dict[tuple[str, date], str] = {}

    for code, status, created_on, (ticket_type, payload) in TICKETS:
        payload = validate_ticket_payload(ticket_type, payload)
        deps[code].append(TicketORM(
            ticket_type=ticket_type, status=status, payload=payload,
            created_at=datetime.combine(date.fromisoformat(created_on), time(9, 0)),
        ))
        if ticket_type == "leave" and status == "approved":
            days = build_leave_date_set(payload)
            leave_days[code] |= days
            if payload["leave_type"] == "paid":
                paid_days[code] += len(days)
        if ticket_type == "missing_checkin":
            missing_punch[(code, date.fromisoformat(payload["date"]))] = payload["check_type"]

    for code, *_, total in EMPLOYEES:
        deps[code].append(LeaveBalanceORM(year=LEAVE_YEAR, total_days=total, used_days=paid_days[code]))

    rng = random.Random(RNG_SEED)
    day = ATTENDANCE_FROM
    while day <= ATTENDANCE_TO:
        if day.weekday() < 5:
            for code in deps:
                if code == "ADMIN01" or day in leave_days[code]:
                    continue
                late = rng.random() < 0.1
                check_in = time(9, rng.randint(5, 40)) if late else time(8, rng.randint(0, 45))
                check_out = time(17, 15) if rng.random() < 0.5 else time(rng.randint(17, 18), rng.randint(16, 59))
                punch = missing_punch.get((code, day))
                deps[code].append(AttendanceORM(
                    date=day,
                    check_in=None if punch == "check_in" else check_in,
                    check_out=None if punch == "check_out" else check_out,
                ))
        day += timedelta(days=1)

    return employees, deps


async def seed(reset: bool, employee_password: str, admin_password: str) -> None:
    if engine.url.get_backend_name() == "sqlite" and engine.url.database:
        Path(engine.url.database).parent.mkdir(parents=True, exist_ok=True)

    async with engine.begin() as conn:
        if reset:
            await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(add_missing_columns)

    async with async_session() as db:
        existing = (await db.execute(select(func.count()).select_from(EmployeeORM))).scalar_one()
        if existing:
            sys.exit(f"Database already has {existing} employees. Re-run with --reset to wipe and reseed.")

        employees, deps = build_rows()
        hashes = {"admin": hash_password(admin_password), "employee": hash_password(employee_password)}
        for employee in employees:
            employee.password_hash = hashes[employee.role]
        db.add_all(employees)
        await db.flush()
        for employee in employees:
            for row in deps[employee.employee_code]:
                row.employee_id = employee.id
                db.add(row)
        await db.commit()

    counts = {kind.__name__: sum(isinstance(r, kind) for rows in deps.values() for r in rows)
              for kind in (TicketORM, LeaveBalanceORM, AttendanceORM)}
    print(f"Seeded {len(employees)} employees, {counts} into {engine.url}")
    for code, name, dept, _, _, _, role, _ in EMPLOYEES:
        print(f"  {code:<8} {role:<8} {dept:<12} {name}")


def ask_password(label: str, given: str | None) -> str:
    password = given if given is not None else getpass.getpass(f"{label} password (min 8 chars): ")
    if len(password) < 8:
        sys.exit(f"{label} password must be at least 8 characters.")
    return password


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reset", action="store_true", help="drop all tables (including chat history) before seeding")
    parser.add_argument("--password", help="password for NV001-NV008 (prompted if omitted)")
    parser.add_argument("--admin-password", help="password for ADMIN01 and HR01 (prompted if omitted)")
    args = parser.parse_args()
    asyncio.run(seed(
        args.reset,
        employee_password=ask_password("Employee", args.password),
        admin_password=ask_password("Admin", args.admin_password),
    ))
