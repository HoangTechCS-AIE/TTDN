import importlib.util
from datetime import date
from pathlib import Path

from app.models.schemas import AttendanceORM, LeaveBalanceORM

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "seed_demo_data.py"
spec = importlib.util.spec_from_file_location("seed_demo_data", SCRIPT)
seed_demo_data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed_demo_data)


def rows_of(deps, code, kind):
    return [row for row in deps[code] if isinstance(row, kind)]


def test_used_days_count_only_approved_paid_leave():
    _, deps = seed_demo_data.build_rows()

    used = {code: rows_of(deps, code, LeaveBalanceORM)[0].used_days for code in deps}

    assert used["NV001"] == 2  # approved 2 days; the submitted request does not count
    assert used["NV004"] == 0  # rejected
    assert used["NV008"] == 0  # approved but unpaid


def test_attendance_matches_leave_and_missing_checkin_tickets():
    _, deps = seed_demo_data.build_rows()
    by_day = lambda code: {row.date: row for row in rows_of(deps, code, AttendanceORM)}

    assert date(2026, 10, 12) not in by_day("NV006")  # approved leave
    assert by_day("NV003")[date(2026, 10, 6)].check_in is None
    assert by_day("NV004")[date(2026, 10, 26)].check_out is None
    assert not rows_of(deps, "ADMIN01", AttendanceORM)


def test_build_rows_is_deterministic():
    _, first = seed_demo_data.build_rows()
    _, second = seed_demo_data.build_rows()

    times = lambda deps: [(r.date, r.check_in, r.check_out) for r in rows_of(deps, "NV001", AttendanceORM)]
    assert times(first) == times(second)
