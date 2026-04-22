"""HR data service: employee lookups, attendance, leave balance queries."""

from datetime import date as date_type
from typing import Optional, List
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import EmployeeORM, AttendanceORM, LeaveBalanceORM


async def get_employee_by_code(db: AsyncSession, employee_code: str) -> Optional[EmployeeORM]:
    """Fetch a single employee by their code."""
    result = await db.execute(
        select(EmployeeORM).where(EmployeeORM.employee_code == employee_code)
    )
    return result.scalar_one_or_none()


async def get_employee_by_id(db: AsyncSession, employee_id: int) -> Optional[EmployeeORM]:
    """Fetch a single employee by ID."""
    result = await db.execute(
        select(EmployeeORM).where(EmployeeORM.id == employee_id)
    )
    return result.scalar_one_or_none()


async def resolve_employee_reference(
    db: AsyncSession,
    *,
    employee_id: Optional[int] = None,
    employee_name: Optional[str] = None,
) -> tuple[Optional[EmployeeORM], Optional[str], Optional[str]]:
    """Resolve an employee by ID, code, or name for admin-targeted queries."""
    if employee_id is not None:
        employee = await get_employee_by_id(db, employee_id)
        if employee:
            return employee, None, None
        return (
            None,
            f"Không tìm thấy nhân viên có ID {employee_id}.",
            f"Could not find an employee with ID {employee_id}.",
        )

    normalized_name = (employee_name or "").strip().lower()
    if not normalized_name:
        return None, None, None

    exact_matches = (
        await db.execute(
            select(EmployeeORM)
            .where(
                or_(
                    func.lower(EmployeeORM.full_name) == normalized_name,
                    func.lower(EmployeeORM.employee_code) == normalized_name,
                )
            )
            .order_by(EmployeeORM.full_name.asc(), EmployeeORM.id.asc())
        )
    ).scalars().all()

    if len(exact_matches) == 1:
        return exact_matches[0], None, None

    if len(exact_matches) > 1:
        candidate_names = ", ".join(emp.full_name for emp in exact_matches[:3])
        return (
            None,
            f"Tên nhân viên `{employee_name}` đang khớp với nhiều người: {candidate_names}. Vui lòng chỉ rõ hơn bằng mã nhân viên hoặc tên đầy đủ.",
            f"The employee name `{employee_name}` matches multiple people: {candidate_names}. Please be more specific with an employee code or full name.",
        )

    partial_matches = (
        await db.execute(
            select(EmployeeORM)
            .where(func.lower(EmployeeORM.full_name).like(f"%{normalized_name}%"))
            .order_by(EmployeeORM.full_name.asc(), EmployeeORM.id.asc())
        )
    ).scalars().all()

    if len(partial_matches) == 1:
        return partial_matches[0], None, None

    if not partial_matches:
        return (
            None,
            f"Tôi chưa tìm thấy nhân viên nào khớp với `{employee_name}`.",
            f"I could not find any employee matching `{employee_name}`.",
        )

    candidate_names = ", ".join(emp.full_name for emp in partial_matches[:3])
    return (
        None,
        f"Tên nhân viên `{employee_name}` đang khớp với nhiều người: {candidate_names}. Vui lòng chỉ rõ hơn bằng mã nhân viên hoặc tên đầy đủ.",
        f"The employee name `{employee_name}` matches multiple people: {candidate_names}. Please be more specific with an employee code or full name.",
    )


async def get_all_employees(db: AsyncSession) -> List[EmployeeORM]:
    """Get all employees (Admin only)."""
    result = await db.execute(select(EmployeeORM).order_by(EmployeeORM.full_name))
    return result.scalars().all()


async def get_leave_balance_record(
    db: AsyncSession,
    employee_id: int,
) -> Optional[LeaveBalanceORM]:
    """Return the current-year leave balance, or the latest available record."""
    current_year = date_type.today().year

    leave_result = await db.execute(
        select(LeaveBalanceORM).where(
            LeaveBalanceORM.employee_id == employee_id,
            LeaveBalanceORM.year == current_year,
        )
    )
    leave = leave_result.scalar_one_or_none()

    if leave:
        return leave

    fallback_leave_result = await db.execute(
        select(LeaveBalanceORM)
        .where(LeaveBalanceORM.employee_id == employee_id)
        .order_by(LeaveBalanceORM.year.desc())
        .limit(1)
    )
    return fallback_leave_result.scalar_one_or_none()


async def get_employee_info_text(db: AsyncSession, employee_id: int) -> str:
    """Build a natural-language summary of an employee's info for the LLM."""
    emp = await get_employee_by_id(db, employee_id)
    if not emp:
        return "Không tìm thấy thông tin nhân viên."

    leave = await get_leave_balance_record(db, employee_id)

    # Recent attendance (last 7 records)
    att_result = await db.execute(
        select(AttendanceORM)
        .where(AttendanceORM.employee_id == employee_id)
        .order_by(AttendanceORM.date.desc())
        .limit(7)
    )
    attendances = att_result.scalars().all()

    info_lines = [
        f"📋 Thông tin nhân viên:",
        f"- Họ tên: {emp.full_name}",
        f"- Mã NV: {emp.employee_code}",
        f"- Phòng ban: {emp.department or 'N/A'}",
        f"- Chức vụ: {emp.position or 'N/A'}",
        f"- Cấp bậc: {emp.level or 'N/A'}",
    ]

    if leave:
        remaining = leave.total_days - leave.used_days
        info_lines.append(f"\n📅 Phép năm {leave.year}:")
        info_lines.append(f"- Tổng: {leave.total_days} ngày | Đã dùng: {leave.used_days} | Còn lại: {remaining}")

    if attendances:
        info_lines.append(f"\n⏰ Chấm công gần đây:")
        for att in attendances:
            ci = att.check_in.strftime("%H:%M") if att.check_in else "---"
            co = att.check_out.strftime("%H:%M") if att.check_out else "---"
            info_lines.append(f"- {att.date}: Vào {ci} | Ra {co}")

    return "\n".join(info_lines)
